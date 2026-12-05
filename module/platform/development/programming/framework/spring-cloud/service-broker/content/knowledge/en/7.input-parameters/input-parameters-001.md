# Distinguishing parameters, context, metadata, and protocol attributes

When a platform calls a service broker via the Open Service Broker API (OSB API), the request can contain several different groups of data. Some values describe the configuration the user wants for the resource, some describe the platform environment, some are used only for displaying the catalog, and some are mandatory parts of the protocol contract. Mixing these groups up makes it easy for the broker to validate data incorrectly, provision the wrong resource, or accidentally treat a client-supplied value as proof of access rights.

In the `SPRING_CLOUD_SERVICE_BROKER` module, it is necessary to clearly distinguish `parameters`, `context`, `metadata`, and protocol attributes when implementing catalog, provision, update, bind, and other lifecycle operations. This lesson helps you read an OSB API request, identify the actor that creates each value, know where to publish schemas, and understand how to map data into broker logic with Spring.

## Learning objectives

After this lesson, you can:

- Explain that `parameters` are service-specific configuration data supplied by the client.
- Distinguish platform-supplied `context` from configuration data and authentication credentials.
- Recognize `metadata` describing a service/plan in the catalog and understand its display purpose.
- Distinguish protocol fields such as `service_id`, `plan_id`, `instance_id`, `binding_id`, `accepts_incomplete`, and `operation`.
- Determine which data groups need to be validated, stored, published in the catalog, or used to route requests.
- Design safe, consistent data handling in a Spring Cloud Service Broker.

## 1. Four groups of data in a broker call

Imagine a user requests a PostgreSQL instance with 20 GB of storage for a testing environment. The platform sends a request to the broker. The request may simultaneously carry the service and plan IDs, database configuration parameters, organization/environment context, and API version information.

The data groups serve different purposes:

| Group | Who provides it? | Purpose | Example |
|---|---|---|---|
| `parameters` | User or client via the platform | Describes the custom configuration the user wants to apply to a service instance or binding. | `storage_gb: 20`, `database_name: orders` |
| `context` | Platform | Provides deployment context and environment information known by the platform. | Platform, organization, space, or namespace |
| `metadata` | Broker publishes in the catalog | Adds descriptive service/plan information for the platform to display or categorize. | Display name, documentation URL, provider |
| Protocol attributes | Platform sends per the OSB API contract; some are placed in the URL/header/query | Routing, identification, service/plan selection, versioning, and controlling how the request is processed. | `service_id`, `plan_id`, `instance_id`, `accepts_incomplete` |

A helpful mnemonic is: `parameters` tell how the user wants to configure the resource; `context` tells in which environment the platform is making the request; `metadata` helps describe the service offering; protocol attributes help both sides execute the OSB API contract properly.

```mermaid
flowchart TD
    R[OSB API request] --> P[parameters<br/>Service configuration]
    R --> C[context<br/>Platform context]
    R --> A[Protocol attributes<br/>Identification and control]
    Cat[Broker catalog] --> M[metadata<br/>Descriptive information]
    P --> V[Validate and process business logic]
    C --> V
    A --> H[Routing and contract verification]
    M --> UI[Platform displays catalog]
    H --> V
```

`metadata` usually resides in the catalog data returned by the broker, whereas the remaining three groups can appear in lifecycle requests. Not every endpoint carries all data groups; the broker must rely on each endpoint's schema and the supported OSB API version.

## 2. `parameters`: service-specific configuration

`parameters` is an object containing service- or plan-specific options that the user wants to apply. The OSB API provides a slot to pass this object, while the exact meaning of each key is defined by the broker and the service provider.

For example, a user chooses PostgreSQL and wants a database named `orders`, 20 GB of storage, and daily backups enabled:

```json
{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 20,
    "backup_enabled": true
  }
}
```

In this example:

- `service_id` and `plan_id` are protocol attributes to select the right service and plan.
- `parameters` is the configuration object intended for the service broker.
- `database_name`, `storage_gb`, and `backup_enabled` are service-defined keys, not standard common fields that every broker must understand.

The platform can forward `parameters` to the broker without needing to understand the full meaning of every key. The broker must validate the structure, data types, allowed values, quotas, and plan capabilities before calling the backing service.

### 2.1. Parameters in lifecycle operations

Depending on the operation and service capabilities, `parameters` may appear in provision, update, or bind requests:

| Operation | Purpose of `parameters` | Example |
|---|---|---|
| Provision | Configures the instance upon initial creation. | Database name, storage size, deployment region. |
| Update | Configuration changes allowed by the broker. | Increasing storage or changing the backup policy. |
| Bind | Specific options for a binding if the service supports them. | Consumer access role or permission scope. |

Not every service supports parameters for all three operations. The broker should publish the corresponding schemas and reject unsupported keys according to its defined policy. During an update, the broker must also consider the current configuration, the new values, and plan limits.

### 2.2. Publishing parameter schemas in the catalog

The OSB API allows brokers to publish schemas for parameters in the catalog. Schemas tell the platform which fields can be requested, along with their data types, default values, or valid constraints. An illustrative catalog snippet:

```json
{
  "services": [
    {
      "id": "postgres-service",
      "name": "postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plans": [
        {
          "id": "standard-plan",
          "name": "standard",
          "description": "Standard database",
          "schemas": {
            "service_instance": {
              "create": {
                "parameters": {
                  "type": "object",
                  "properties": {
                    "database_name": { "type": "string" },
                    "storage_gb": {
                      "type": "integer",
                      "minimum": 1,
                      "maximum": 500
                    },
                    "backup_enabled": { "type": "boolean" }
                  },
                  "required": ["database_name", "storage_gb"]
                }
              }
            }
          }
        }
      ]
    }
  ]
}
```

This is a simplified example of a JSON Schema attached to a plan. In an actual catalog, schemas can be declared for `service_instance.create`, `service_instance.update`, and `service_binding.create` when the corresponding operations are supported. The broker must ensure the published schemas accurately reflect what the handler actually accepts.

Schemas help the platform build forms or perform early input checks, but they do not replace broker-side validation. Clients can bypass schemas or send requests directly. Therefore, the broker must always revalidate before creating or modifying resources.

### 2.3. Parameter design rules

- Use clear, consistent, and well-documented key names.
- Choose concrete data types; avoid using strings for every value.
- Define required fields, default values, value ranges, and size limits.
- Separate creation parameters from parameters allowed for updates.
- Do not use `parameters` to replace protocol fields such as `service_id`, `plan_id`, or `accepts_incomplete`.
- Do not silently ignore misspelled or unsupported keys if doing so misleads the user into thinking the configuration was applied.
- Avoid putting secrets into parameters if a dedicated, safer secret-passing mechanism exists; if receiving secrets is unavoidable, mask logs and control storage.

For example, `storage_gb` must be a positive integer and not exceed the plan limit. `database_name` needs length and valid-character validation. `backup_enabled` must be a real boolean, not the string `"true"`.

## 3. `context`: platform-provided context

`context` is an object carrying information about the environment or platform managing the service instance or binding. This information helps the broker understand which ecosystem the resource is being requested in, which organization or workspace it belongs to, and can assist in mapping to the corresponding tenant, project, or namespace.

Illustrative example:

```json
{
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-42",
    "space_guid": "space-dev"
  }
}
```

The keys in the example only illustrate the information that may appear in context; the actual structure depends on the platform and the contract supported by the broker. The platform may send context in provision requests and related requests when the corresponding information is available. Do not assume every platform sends the exact same object or the exact same set of keys.

### 3.1. What is context used for?

A broker can use context to:

- Associate a service instance with the right organization, project, space, or namespace.
- Select a backing service account, region, or cluster matching the environment.
- Apply quotas, storage policies, network policies, or naming conventions per tenant.
- Record audit logs and support tracing resources back to the requesting platform.
- Provide environment details to adapters when calling provider APIs.

Context describes the request environment. It does not by itself prove that the caller has permissions in that environment. The broker must authenticate the client and check authorization independently, then cross-check context against the authenticated identity and stored ownership data.

### 3.2. Context and compatibility GUIDs

The OSB API previously had top-level fields `organization_guid` and `space_guid` in provision requests. These fields were deprecated in favor of the `context` object, where platforms can send environment details using their own structure. They may still appear in legacy integrations to maintain compatibility; the broker should support them appropriately according to the API version and target platform, and clearly define how to handle requests where both legacy fields and context are sent.

When implementing, follow the API version and request structure the broker declares support for. If both context and legacy compatibility fields are present, clearly determine which data source takes precedence, how to handle conflicts between the two sources, and how to preserve compatibility. Do not automatically assume a value in context can always replace a dedicated protocol field.

### 3.3. Context is not credentials

Do not use `context.platform`, `organization_guid`, `space_guid`, or a project name as authentication proof. A client can send a structurally valid JSON object and still lack permission to operate on the corresponding tenant.

A secure workflow requires:

1. Authenticating the platform or client according to the broker's security mechanism.
2. Retrieving the authenticated identity from the security context.
3. Checking whether the client is authorized to perform the operation.
4. Cross-checking context against the instance's tenant/owner in the data store.
5. Passing only verified values to the backing service adapter.

## 4. `metadata`: descriptive information in the catalog

`metadata` in the catalog is an object containing supplemental information about a service or plan so the platform can display, categorize, or link to documentation. This is descriptive data published by the broker, not configuration entered by the user for each provision.

Example metadata of a service:

```json
{
  "id": "postgres-service",
  "name": "postgresql",
  "description": "Managed PostgreSQL",
  "metadata": {
    "displayName": "PostgreSQL Database",
    "imageUrl": "https://example.com/images/postgresql.png",
    "longDescription": "Managed relational database",
    "providerDisplayName": "Example Platform",
    "documentationUrl": "https://docs.example.com/postgresql",
    "supportUrl": "https://support.example.com"
  },
  "bindable": true,
  "plans": []
}
```

The keys in `metadata` are examples of descriptive information commonly consumed by platforms; not every platform displays or requires all keys. The broker should keep metadata concise and stable, avoid secrets, and avoid putting resource-provisioning logic into metadata.

Metadata can also be published at the plan level to describe differences between service tiers, such as display labels or additional feature details. The platform can use metadata to help users choose a plan, but the decision to allow provisioning must still rely on service/plan IDs, policies, and business validation.

### 4.1. Metadata is not parameters

Compare the two objects:

```json
{
  "metadata": {
    "displayName": "PostgreSQL Standard",
    "documentationUrl": "https://docs.example.com/postgresql"
  },
  "parameters": {
    "storage_gb": 20,
    "backup_enabled": true
  }
}
```

`metadata` helps users understand what a service/plan is. `parameters` asks the broker to apply specific configuration to an instance or binding. Changing `displayName` should not change database storage capacity. Changing `storage_gb` is a resource configuration change and may require a provision or update operation.

Do not put confidential information such as passwords, tokens, private endpoints, or sensitive identifiers into metadata. The catalog is typically read by multiple platform components and may be cached or displayed to users.

## 5. Protocol attributes: identifying and controlling requests

The OSB API defines fields and data locations so both sides understand the same operation. These attributes are not arbitrary parameters.

| Attribute | Common location | Meaning |
|---|---|---|
| `service_id` | Request body or query depending on endpoint | ID of the catalog service selected by the client. |
| `plan_id` | Request body or query depending on endpoint | ID of the plan belonging to the selected service. |
| `instance_id` | Path of the service instance endpoint | Instance identifier provided by the platform. |
| `binding_id` | Path of the service binding endpoint | Binding identifier provided by the platform. |
| `accepts_incomplete` | Query parameter of lifecycle requests supporting async | Indicates the platform accepts asynchronous processing. |
| `operation` | Query parameter of `last_operation` | Operation identifier returned by the broker in an async response. |
| `X-Broker-API-Version` | HTTP header | OSB API version used by the client. |
| `bind_resource` | Bind request body, when present | Information about the resource the binding attaches to, such as application or route details. |
| `previous_values` | Update request body, when present | Prior values before the update so the broker understands the change. |

The exact location and presence of each attribute depend on the endpoint and OSB API version. For example, `instance_id` is not a user-chosen key inside `parameters`; it lives in the URL so the platform and broker can identify the resource being operated on.

### 5.1. Service, plan, instance, and binding IDs

`service_id` and `plan_id` reference the catalog. They answer the question "which service type and plan did the user choose?". `instance_id` identifies a specific provisioned instance. `binding_id` identifies a specific access relationship between a consumer and an instance.

Example:

```http
PUT /v2/service_instances/instance-123/service_bindings/binding-456
```

In the URL above, `instance-123` is the instance ID and `binding-456` is the binding ID. If binding-specific permission options are needed, those options can live in the body's `parameters` according to the supported binding schema. Do not place the binding ID inside the parameters object just to replace its standard location in the URL.

### 5.2. Asynchronous control attributes

`accepts_incomplete=true` is the platform's signal that it accepts the broker accepting a long-running operation and returning `202 Accepted`. If the broker returns a response containing `operation`, the platform sends that value in subsequent `last_operation` requests.

`operation` is a tracking token issued by the broker. It is neither a state nor parameters. The state of the operation is returned via the `state` field, typically `in progress`, `succeeded`, or `failed`.

### 5.3. `bind_resource` and `previous_values`

In a bind request, `bind_resource` can provide information about the resource the binding serves, such as application or route information depending on the service type. This is part of the bind contract data; it should not be merged into user-defined parameters.

In an update request, `previous_values` can carry pre-update values such as service, plan, or environment information according to the OSB API schema. The broker can use this data to validate plan transitions, but must cross-check it against stored state rather than blindly trusting client-supplied data.

## 6. Example of reading a complete provision request

Examine the illustrative request:

```http
PUT /v2/service_instances/instance-123?accepts_incomplete=true HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.17
Content-Type: application/json
Authorization: Basic <credentials>

{
  "service_id": "postgres-service",
  "plan_id": "standard-plan",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-42",
    "space_guid": "space-dev"
  },
  "parameters": {
    "database_name": "orders",
    "storage_gb": 20,
    "backup_enabled": true
  }
}
```

Data classification:

| Value | Group | What does the broker use it for? |
|---|---|---|
| `instance-123` in URL | Protocol attribute | Look up and manage the service instance. |
| `accepts_incomplete=true` | Protocol attribute | Decide whether an async response can be returned. |
| `X-Broker-API-Version` | Protocol attribute | Verify the supported API version. |
| `service_id`, `plan_id` | Protocol attribute | Identify the service and plan published in the catalog. |
| `context` (may contain `organization_guid`, `space_guid`) | Contract-defined platform context | Map tenant and environment after authentication/cross-checking. |
| `database_name`, `storage_gb`, `backup_enabled` | `parameters` | Validate and translate into database creation configuration. |
| Service/plan metadata in catalog | `metadata` | Help the platform display and describe choices. |

Metadata is not present in the provision request in this example because the broker already published metadata earlier in the catalog. The platform reads the catalog to display choices; after the user makes a selection, the platform sends the service/plan IDs along with parameters and context in the lifecycle request.

## 7. Handling data groups in Spring Cloud Service Broker

When implementing a broker with Spring, keep each data group within its proper boundary. Spring Cloud Open Service Broker provides models and extension points corresponding to OSB API requests/responses. Class names and handler signatures may vary across library versions; rely on the API of the dependency your project uses.

One way to organize business logic is:

1. The protocol layer receives the request and maps OSB API fields into the corresponding models.
2. The handler verifies `service_id`, `plan_id`, `instance_id`, and operation capability.
3. The validation component checks `parameters` against the service/plan schema and business rules.
4. The tenant/context component authenticates permissions, cross-checks context against the instance owner, and selects the appropriate provider environment.
5. The catalog service publishes metadata and parameter schemas to the platform.
6. The provider adapter receives a validated internal command to call the backing service.

For example, an internal command after validation might have a structure like this:

```java
public record ProvisionCommand(
        String instanceId,
        String serviceId,
        String planId,
        String tenantId,
        String databaseName,
        int storageGb,
        boolean backupEnabled
) {}
```

This is an illustrative application-defined model, not a standard library request type. It demonstrates a useful architectural decision: converting protocol data and dynamic JSON into a strongly typed internal command after authentication and validation.

### 7.1. Validating parameters

Example validation logic:

```java
public void validate(ProvisionInput input, ServicePlan plan) {
    if (input.storageGb() < 1 || input.storageGb() > plan.maxStorageGb()) {
        throw new InvalidParametersException("storage_gb is outside plan limits");
    }

    if (input.databaseName() == null || input.databaseName().isBlank()) {
        throw new InvalidParametersException("database_name is required");
    }
}
```

This snippet only illustrates how to validate. In real implementations, you can use Bean Validation, a JSON Schema validator, or a dedicated validation service. Validation must reflect the selected plan; the same `storage_gb` may be valid for a large plan yet exceed the limit on a smaller plan.

### 7.2. Handling context and ownership

Do not convert `organization_guid` directly from the request into a trusted `tenantId`. First authenticate the caller, then determine which tenants the caller is allowed to operate on. Context data is cross-checked against stored ownership relationships or a trusted identity source. If context conflicts with an existing instance, the broker must reject it or handle it according to the defined compatibility policy.

### 7.3. Publishing metadata and schemas

Metadata and schemas are configured in the catalog service/plan definition. They inform the platform of available options, how to display them, and which parameters are supported. When modifying schemas or metadata, consider compatibility with existing users and instances already provisioned under older configurations.

## 8. Data storage and security

Not all received data should be stored the same way:

| Data | Recommended handling |
|---|---|
| `parameters` needed to reproduce instance configuration | Store normalized form or necessary business attributes; control sensitive data. |
| `context` needed for audit or tenant routing | Store only necessary parts, define the source of truth and retention period. |
| Catalog `metadata` | Manage as broker's published configuration; can be versioned alongside the catalog. |
| Protocol IDs | Store relationships between service/plan/instance/binding/operation to support idempotency and lifecycle. |
| Secrets in parameters or credentials | Do not log; encrypt at rest; restrict read access; support rotation and revocation. |

Some key principles:

- Do not log the entire request body if the body may contain secrets.
- Do not trust `context` or GUIDs solely because they come from the platform; authenticate the caller and check authorization first.
- Do not use metadata to store secrets or continuously changing resource state.
- Do not blindly store every parameter key; store only necessary fields with a clear retention policy.
- Keep instance and binding IDs stable so retries do not create duplicate resources.
- Attach operation IDs or correlation IDs to logs for tracing, but do not use them as a substitute for authorization.

## 9. Common mistakes

- **Putting `service_id` into parameters:** breaks protocol boundaries; the service ID must be read from the standard request field.
- **Treating context as user-configured data:** context is provided by the platform to describe the environment; parameters are the service configuration options.
- **Treating context as proof of authorization:** a GUID or organization name does not prove the caller is allowed to operate on that tenant.
- **Putting display name into parameters:** the display name belongs to catalog metadata; it is not resource-creation configuration.
- **Using metadata to control provisioning:** metadata describes the service/plan; provisioning logic must rely on the request, catalog definition, and business policies.
- **Publishing a schema without broker-side validation:** clients can send requests directly or bypass the UI, so the server still has to validate.
- **Allowing all parameters in all operations:** provision, update, and bind may support different key sets.
- **Trusting `previous_values` or `bind_resource` without cross-checking:** these fields belong to the request contract but still need to be checked against stored state and permissions.

## 10. Checklist for reading and processing requests

When receiving an OSB API request, ask yourself:

- [ ] Which operation do the endpoint and HTTP method identify?
- [ ] Where are `service_id`, `plan_id`, `instance_id`, or `binding_id` located, and are they valid?
- [ ] Does the request have `parameters`? Which keys does the operation/plan schema specify?
- [ ] Have parameters been validated for type, value range, quota, and plan capabilities?
- [ ] Does the request have `context` or legacy compatibility environment fields?
- [ ] Does context match the authenticated caller and instance owner?
- [ ] Is the metadata being read broker-published catalog metadata or something else?
- [ ] Does `accepts_incomplete` allow async, and does the broker have an operation store?
- [ ] Are fields like `previous_values` or `bind_resource` relevant to the current endpoint?
- [ ] Which data needs to be stored, which needs to be masked from logs, and which should not be stored?

## Conclusion

`parameters`, `context`, `metadata`, and protocol attributes serve four distinct purposes in the OSB API. Parameters describe client-requested service-specific configuration; context carries platform-supplied environment information; metadata describes the service/plan in the catalog; protocol attributes identify resources and control requests. By maintaining clear boundaries, a Spring Cloud broker can validate data properly, enforce tenant policies safely, publish a consistent catalog, and perform provision/update/bind operations that are traceable, retryable, and reliably operable.
