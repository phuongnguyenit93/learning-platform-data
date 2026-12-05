# Parameter schemas for provisioning, updating instances, and creating bindings

In the Open Service Broker API (OSB API), the platform sends service-specific configuration via the `parameters` field in the JSON body of provision, update, and binding requests. Because each service plan can accept a different set of parameters, the broker needs to publish the structure and rules of those parameters in the catalog so the platform can generate forms, guide users, and validate input before sending requests.

OSB uses JSON Schema to describe input parameters. A schema helps the platform and broker share the same contract: field names, data types, required fields, valid values, and limits. The broker must still validate data on the server side before modifying resources, because data coming from a client must never be treated as trustworthy solely because the platform rendered a form based on a schema.

## 1. What are `parameters`?

`parameters` is a JSON object containing service instance- or service binding-specific configuration. This is data defined by the service broker per service and plan, not a fixed set of fields mandated by OSB for all brokers.

For example, a PostgreSQL service might accept the following parameters during provisioning:

```json
{
  "service_id": "postgresql",
  "plan_id": "standard",
  "parameters": {
    "storage_gb": 100,
    "region": "ap-southeast-1",
    "high_availability": true
  }
}
```

In this example:

- `service_id` and `plan_id` are OSB protocol fields identifying the offering and plan.
- `parameters` is the business configuration object defined by the broker.
- `storage_gb`, `region`, and `high_availability` are fields specific to the hypothetical PostgreSQL service.

Do not place protocol fields such as `service_id`, `plan_id`, `context`, or `bind_resource` inside the `parameters` schema. They have their own locations and semantics in an OSB request.

## 2. Where are schemas published in the catalog?

OSB places `schemas` inside each **Service Plan**, because different plans may accept different sets of parameters. The overall structure is as follows:

```text
Service Offering
└── plans[]
    └── schemas
        ├── service_instance
        │   ├── create
        │   │   └── parameters: JSON Schema
        │   └── update
        │       └── parameters: JSON Schema
        └── service_binding
            └── create
                └── parameters: JSON Schema
```

| Schema branch | Applies to request | Purpose |
|---|---|---|
| `schemas.service_instance.create.parameters` | `PUT /v2/service_instances/{instance_id}` | Describes configuration when provisioning an instance |
| `schemas.service_instance.update.parameters` | `PATCH /v2/service_instances/{instance_id}` | Describes configuration when updating an instance |
| `schemas.service_binding.create.parameters` | `PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id}` | Describes options when creating a binding |

Schema branches are optional. A broker may publish only the create schema if it does not support updates, or only publish the binding schema when the plan allows binding. Omitting a schema does not mean `parameters` are forbidden; it simply means the catalog does not provide a JSON Schema description for that branch.

Schemas belong to a plan, not as a shared schema across the entire service definition. For example, a `standard` plan might limit storage to 10–200 GB, while an `enterprise` plan allows 100–5000 GB and adds high-availability configuration.

## 3. JSON Schema in OSB

In each branch, the `parameters` object contains a JSON Schema describing the exact parameter object the platform will send. OSB requires:

- If the catalog declares a schema for parameters, the platform **MUST** support at least JSON Schema Draft 4.
- Platforms **SHOULD** be prepared to support newer versions of JSON Schema.
- The `$schema` key **MUST** be present to identify the JSON Schema version.
- The schema **MUST NOT** contain external references (`$ref` pointing outside the schema).
- The schema must not exceed 64 KB.

Example header of a Draft 4 schema:

```json
{
  "$schema": "http://json-schema.org/draft-04/schema#",
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer",
      "minimum": 10,
      "maximum": 500
    }
  },
  "required": ["storage_gb"],
  "additionalProperties": false
}
```

The schema above specifies that `parameters` must be an object, contain an integer `storage_gb` field between 10 and 500, require this field, and disallow any fields outside the `properties` list.

### 3.1. Commonly used keywords

| Keyword | Meaning | Example |
|---|---|---|
| `$schema` | Declares the JSON Schema version | `http://json-schema.org/draft-04/schema#` |
| `type` | Data type of the object or property | `object`, `string`, `integer`, `number`, `boolean`, `array` |
| `properties` | Defines valid fields | `storage_gb`, `region` |
| `required` | List of required fields | `["storage_gb", "region"]` |
| `additionalProperties` | Whether undeclared fields are accepted | `false` |
| `enum` | Set of allowed values | `["read-only", "read-write"]` |
| `minimum`, `maximum` | Numeric limits | `minimum: 10` |
| `minLength`, `maxLength` | String length limits | `minLength: 3` |
| `pattern` | Regular expression for strings | `^[a-z][a-z0-9-]*$` |
| `items` | Schema for each element in an array | `items: {"type":"string"}` |
| `minItems`, `maxItems` | Array element count limits | `maxItems: 5` |
| `minimum`, `maximum` | Numeric value bounds; `exclusiveMinimum` and `exclusiveMaximum` use booleans in Draft 4 to exclude bounds | `minimum: 1`, `exclusiveMinimum: true` |

Describe schemas well enough for the platform to build intuitive forms and validate static constraints. Conditions that depend on current state, quotas, user permissions, or provider capabilities must still be validated in the broker's business logic.

### 3.2. `required` and `additionalProperties`

`required` is an array of mandatory property names. If `storage_gb` is in `required`, a request missing this field must be rejected when the broker validates against the schema.

`additionalProperties: false` prevents users from sending misspelled or unsupported fields. However, if the broker needs extensibility or backward compatibility, you can omit this setting or design the schema to allow extension fields. When tightening a schema, evaluate existing requests that platforms or users may still be sending.

### 3.3. Default, format, and dynamic validation

In JSON Schema Draft 4, `default` is metadata suggesting a default value to clients; simply declaring `default` does not guarantee a validator will automatically inject that value into the object. If the broker wants to use default values, it must apply them explicitly in business logic and persist the actual chosen value.

`format` checks such as email or hostname may be implemented differently across validators. For critical constraints, perform additional validation in application logic. JSON Schema also cannot determine on its own whether a region still has quota or whether a plan can be upgraded from its current state; these conditions require querying runtime data.

## 4. Schema for instance provisioning

`service_instance.create.parameters` describes the configuration sent in a provision request. For example, a PostgreSQL plan requires a deployment region and storage capacity while allowing high availability to be enabled:

```json
{
  "$schema": "http://json-schema.org/draft-04/schema#",
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer",
      "title": "Storage (GB)",
      "description": "Database storage capacity to provision.",
      "minimum": 10,
      "maximum": 500
    },
    "region": {
      "type": "string",
      "title": "Region",
      "enum": ["ap-southeast-1", "ap-northeast-1", "eu-west-1"]
    },
    "high_availability": {
      "type": "boolean",
      "default": false
    }
  },
  "required": ["storage_gb", "region"],
  "additionalProperties": false
}
```

When a platform supports rendering schemas, users can see a storage input field, a region selector list, and a high-availability checkbox. The broker must still verify whether the storage fits the tenant's quota, whether the region is active, and whether the plan permits high availability.

Corresponding request:

```http
PUT /v2/service_instances/pg-orders-01
Content-Type: application/json
X-Broker-API-Version: 2.16

{
  "service_id": "postgresql",
  "plan_id": "standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-82",
    "space_guid": "space-31"
  },
  "organization_guid": "org-82",
  "space_guid": "space-31",
  "parameters": {
    "storage_gb": 100,
    "region": "ap-southeast-1",
    "high_availability": true
  }
}
```

If `parameters` is absent from the request, the broker has no user-supplied configuration via this field and must apply the service's default policy. If the object is present but missing a schema-required field, the broker should return a validation error before starting resource provisioning.

## 5. Schema for instance update

`service_instance.update.parameters` describes parameters allowed when updating an instance. This is a separate schema and can differ from the create schema. Some parameters can only be chosen at resource creation time; others can be changed after the instance is running.

Example update schema allowing storage resizing and toggling backups:

```json
{
  "$schema": "http://json-schema.org/draft-04/schema#",
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer",
      "minimum": 10,
      "maximum": 1000
    },
    "backup_enabled": {
      "type": "boolean"
    }
  },
  "additionalProperties": false
}
```

Here `required` is omitted because a user may only want to change one of the two parameters. Example request to only increase storage:

```http
PATCH /v2/service_instances/pg-orders-01?accepts_incomplete=true
Content-Type: application/json
X-Broker-API-Version: 2.16

{
  "service_id": "postgresql",
  "parameters": {
    "storage_gb": 200
  },
  "previous_values": {
    "plan_id": "standard"
  }
}
```

OSB specifies that if the `parameters` field is completely absent from an update request, the broker **MUST NOT** modify the instance's parameters as a result of that request. If `parameters` is present, the platform sends the values the user requested to change; the platform should not automatically resend all current parameters if the user did not choose to change them. Therefore, the broker needs to clearly define the semantics of each parameter, such as partial updates versus replacing a configuration group, and keep behavior consistent.

`previous_values` provides pre-update information, which is often useful when switching plans. It is not the new `parameters` object and does not replace the update schema. The broker must verify whether the change is valid given the current instance state, quota, target plan, and any in-progress operations.

If the update may take time, the broker must follow OSB asynchronous rules: only return `202 Accepted` when the request allows async via `accepts_incomplete=true`, persist the operation, and expose status via the `last_operation` endpoint.

## 6. Schema for binding creation

`service_binding.create.parameters` describes options when creating a binding. These parameters typically adjust permissions or how an application uses the instance, rather than the underlying database provisioning configuration.

For example, an application can select `read-only` or `read-write` permissions and a connection pool limit:

```json
{
  "$schema": "http://json-schema.org/draft-04/schema#",
  "type": "object",
  "properties": {
    "access_mode": {
      "type": "string",
      "enum": ["read-only", "read-write"],
      "default": "read-only"
    },
    "connection_pool": {
      "type": "integer",
      "minimum": 1,
      "maximum": 50
    }
  },
  "required": ["access_mode"],
  "additionalProperties": false
}
```

Binding request:

```http
PUT /v2/service_instances/pg-orders-01/service_bindings/bind-orders-api
Content-Type: application/json
X-Broker-API-Version: 2.16

{
  "service_id": "postgresql",
  "plan_id": "standard",
  "context": {
    "platform": "cloudfoundry",
    "organization_guid": "org-82",
    "space_guid": "space-31"
  },
  "bind_resource": {
    "app_guid": "app-orders-api"
  },
  "parameters": {
    "access_mode": "read-write",
    "connection_pool": 20
  }
}
```

`bind_resource` provides platform information about the consumer or route; `parameters` contains user-selected options specific to the binding. The broker must validate both data sources according to security policies. Clients should not be allowed to pass arbitrary passwords or tokens if the broker can generate credentials itself and manage revocation lifecycles.

If a plan is not bindable, the platform must not send binding requests. If the plan is bindable, the broker handles the binding create schema separately from provision and update schemas.

## 7. Complete JSON catalog for a plan

The following example places all three schemas in the `schemas` object of the `standard` plan:

```json
{
  "services": [
    {
      "id": "postgresql",
      "name": "PostgreSQL",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "standard",
          "name": "standard",
          "description": "PostgreSQL for standard workloads",
          "free": false,
          "schemas": {
            "service_instance": {
              "create": {
                "parameters": {
                  "$schema": "http://json-schema.org/draft-04/schema#",
                  "type": "object",
                  "properties": {
                    "storage_gb": {
                      "type": "integer",
                      "minimum": 10,
                      "maximum": 500
                    },
                    "region": {
                      "type": "string",
                      "enum": ["ap-southeast-1", "eu-west-1"]
                    }
                  },
                  "required": ["storage_gb", "region"],
                  "additionalProperties": false
                }
              },
              "update": {
                "parameters": {
                  "$schema": "http://json-schema.org/draft-04/schema#",
                  "type": "object",
                  "properties": {
                    "storage_gb": {
                      "type": "integer",
                      "minimum": 10,
                      "maximum": 1000
                    },
                    "backup_enabled": {
                      "type": "boolean"
                    }
                  },
                  "additionalProperties": false
                }
              }
            },
            "service_binding": {
              "create": {
                "parameters": {
                  "$schema": "http://json-schema.org/draft-04/schema#",
                  "type": "object",
                  "properties": {
                    "access_mode": {
                      "type": "string",
                      "enum": ["read-only", "read-write"]
                    },
                    "connection_pool": {
                      "type": "integer",
                      "minimum": 1,
                      "maximum": 50
                    }
                  },
                  "required": ["access_mode"],
                  "additionalProperties": false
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

A schema-aware platform can read the corresponding branch for the selected operation and plan. Do not reuse the create schema to validate updates or bindings; each operation has its own schema.

## 8. Declaring schemas with Spring Cloud Open Service Broker

Spring Cloud Open Service Broker represents schemas using models in the `org.springframework.cloud.servicebroker.model.catalog` package:

| Model | Responsibility |
|---|---|
| `MethodSchema` | Holds the JSON Schema for an operation's parameters |
| `ServiceInstanceSchema` | Contains instance create and update schemas |
| `ServiceBindingSchema` | Contains the binding create schema |
| `Schemas` | Groups instance and binding schemas for a plan |
| `Plan` | Attaches `Schemas` to a plan published in the catalog |

Example using the Spring Cloud Open Service Broker 4.4.1 model API:

```java
import java.util.List;
import java.util.Map;

import org.springframework.cloud.servicebroker.model.catalog.MethodSchema;
import org.springframework.cloud.servicebroker.model.catalog.Plan;
import org.springframework.cloud.servicebroker.model.catalog.Schemas;
import org.springframework.cloud.servicebroker.model.catalog.ServiceBindingSchema;
import org.springframework.cloud.servicebroker.model.catalog.ServiceInstanceSchema;

Map<String, Object> createParametersSchema = Map.of(
        "$schema", "http://json-schema.org/draft-04/schema#",
        "type", "object",
        "properties", Map.of(
                "storage_gb", Map.of(
                        "type", "integer",
                        "minimum", 10,
                        "maximum", 500),
                "region", Map.of(
                        "type", "string",
                        "enum", List.of("ap-southeast-1", "eu-west-1"))),
        "required", List.of("storage_gb", "region"),
        "additionalProperties", false);

Map<String, Object> updateParametersSchema = Map.of(
        "$schema", "http://json-schema.org/draft-04/schema#",
        "type", "object",
        "properties", Map.of(
                "storage_gb", Map.of(
                        "type", "integer",
                        "minimum", 10,
                        "maximum", 1000),
                "backup_enabled", Map.of("type", "boolean")),
        "additionalProperties", false);

Map<String, Object> bindingParametersSchema = Map.of(
        "$schema", "http://json-schema.org/draft-04/schema#",
        "type", "object",
        "properties", Map.of(
                "access_mode", Map.of(
                        "type", "string",
                        "enum", List.of("read-only", "read-write")),
                "connection_pool", Map.of(
                        "type", "integer",
                        "minimum", 1,
                        "maximum", 50)),
        "required", List.of("access_mode"),
        "additionalProperties", false);

MethodSchema createSchema = new MethodSchema(createParametersSchema);
MethodSchema updateSchema = new MethodSchema(updateParametersSchema);
MethodSchema bindingSchema = new MethodSchema(bindingParametersSchema);

Schemas schemas = new Schemas(
        new ServiceInstanceSchema(createSchema, updateSchema),
        new ServiceBindingSchema(bindingSchema));

Plan standardPlan = Plan.builder()
        .id("standard")
        .name("standard")
        .description("PostgreSQL for standard workloads")
        .free(false)
        .schemas(schemas)
        .build();
```

The snippet demonstrates how to instantiate catalog models and attach schemas to a `Plan`. The inner maps represent standard JSON Schema structures, so they can be built from configuration, JSON files, or code. When using a library version other than 4.4.1, verify the corresponding constructors and builders in that version's API docs.

## 9. Reading and validating parameters in the service implementation

Spring Cloud Open Service Broker deserializes the JSON body into request models and passes them to the service interface. For parameterized requests, `AsyncParameterizedServiceInstanceRequest.getParameters()` provides a `Map<String, Object>` converted from the JSON object. The framework's API documentation explicitly states that the broker is responsible for validating parameter contents for correctness and applicability; the fact that a platform used the schema to build a form does not replace this check.

Example provisioning flow:

```java
@Service
public class PostgreSqlInstanceService implements ServiceInstanceService {

    private final ProvisioningUseCase provisioning;
    private final ParameterValidator parameterValidator;

    public PostgreSqlInstanceService(
            ProvisioningUseCase provisioning,
            ParameterValidator parameterValidator) {
        this.provisioning = provisioning;
        this.parameterValidator = parameterValidator;
    }

    @Override
    public Mono<CreateServiceInstanceResponse> createServiceInstance(
            CreateServiceInstanceRequest request) {
        Map<String, Object> parameters = request.getParameters();

        return parameterValidator.validateCreate(
                        request.getPlanId(), parameters)
                .then(provisioning.provision(request, parameters));
    }
}
```

`ParameterValidator` and `ProvisioningUseCase` are application-defined abstractions, not default Spring Cloud Open Service Broker classes. This is an illustrative skeleton showing the processing flow; imports and other interface methods are omitted. The example focuses on extracting parameters, validating them against the plan, and only then invoking the provisioning use case. For update and binding requests, use separate validators matching those operations' schemas.

### 9.1. Layers of validation to perform

1. **JSON structure:** `parameters` must be an object if provided; verify data types and nested structures.
2. **Plan- and operation-specific schema:** check required fields, enums, numeric bounds, lengths, and disallowed fields.
3. **Business rules:** check quotas, regions, provider capabilities, user permissions, and plan limits.
4. **Resource state:** verify the instance is in a state that allows updates or bindings; avoid conflicts with in-progress operations.
5. **Data safety:** filter logs, limit payload sizes, prevent injection in adapters, and protect secrets.

JSON Schema helps verify whether data has the expected shape. It does not replace authorization checks, quota checks, or resource state checks.

### 9.2. Handling validation errors

If a request is malformed or missing required data, the broker should return `400 Bad Request` with a clear description and not start provisioning/updating/binding. If the structure is valid but the request cannot be fulfilled given the current state or exceeds business limits, the broker can return an appropriate error per the specification, such as `422 Unprocessable Entity` for an unsupported change.

When returning a `4xx` error, broker resources must remain semantically unchanged by the rejected request. Therefore, validate before side effects; if a provider must be called first to verify a dynamic condition, design appropriate transactions, compensation, or reconciliation mechanisms.

## 10. Differences between create, update, and binding

| Criterion | Provision | Update | Binding |
|---|---|---|---|
| Schema | `service_instance.create` | `service_instance.update` | `service_binding.create` |
| Endpoint | `PUT /v2/service_instances/{id}` | `PATCH /v2/service_instances/{id}` | `PUT /v2/service_instances/{id}/service_bindings/{binding_id}` |
| Goal | Configure a new resource | Modify configuration of an existing instance | Configure permissions or usage details for a consumer |
| Example parameters | `storage_gb`, `region`, `high_availability` | `storage_gb`, `backup_enabled` | `access_mode`, `connection_pool` |
| Affected state | Instance does not exist yet or ID already exists | Instance must be in an updatable state | Instance must exist and allow binding |
| Async handling | May require `accepts_incomplete=true` | May require `accepts_incomplete=true` | May require `accepts_incomplete=true` |

Do not reuse a single schema across all three operations merely because they share a few overlapping fields. Separating schemas lets the broker clearly express which fields only make sense during provisioning, which fields can be updated, and which fields only control consumer permissions.

## 11. Schema compatibility and API evolution

Schemas are fetched by the platform from the catalog and may be cached. When changing a schema, treat it as a contract change with clients:

- Adding optional properties is generally less breaking than adding required properties.
- Narrowing an `enum`, lowering `maximum`, raising `minimum`, or enabling `additionalProperties: false` can render previously valid requests invalid.
- Changing a property's data type can break forms, clients, and automation generated from an earlier catalog.
- Removing a property currently in use can prevent users from updating or creating bindings with their existing configuration.
- Schemas must remain within size limits and must not use external `$ref`.

When major changes are needed, consider introducing a new plan or offering version instead of abruptly making the current schema incompatible. Keep service IDs and plan IDs stable for existing resources so the platform can continue managing older instances.

## 12. Security when handling parameters

Parameters may contain sensitive data such as usernames, billing details, or connection configuration. Apply the following principles:

- Do not write full `parameters` to logs or traces without filtering sensitive data.
- Do not return sensitive values when fetching an instance if unnecessary; OSB allows brokers to omit some or all parameters on fetch for security reasons.
- Do not use schemas as an authorization mechanism. Users can modify requests directly even if the platform hides a field in the UI.
- Limit request size, object nesting depth, and array element counts to prevent excessive resource consumption.
- Sanitize and validate every value before interpolating it into SQL statements, shell commands, or requests sent to providers.
- Separate instance configuration parameters from binding credentials; credentials should be generated by the broker and managed through a revocation lifecycle whenever possible.

## 13. Common errors

| Error | Consequence | Remedy |
|---|---|---|
| Placing `schemas` at the service level instead of the plan level | Catalog does not conform to OSB structure | Place schemas inside the corresponding plan object |
| Reusing the create schema for update and binding | Platform displays or validates the wrong fields | Declare each operation branch separately |
| Missing `$schema` | Catalog fails OSB JSON Schema requirements | Declare Draft 4 URI or a supported version |
| Using external `$ref` | Schema violates OSB constraints | Inline the required schema directly inside the object |
| Assuming platform validation means the broker need not validate | Direct requests can bypass UI validation | Validate on the broker side before side effects |
| Setting `required` on every update field | Users cannot submit partial updates | Only require fields strictly needed in updates |
| Assuming `default` is automatically applied | Actual value differs from what the schema author expected | Apply defaults explicitly in business logic |
| Using JSON Schema to check runtime quotas | Structurally valid data cannot be provisioned | Check quotas and state in the use case |
| Logging secrets from parameters | Leaks access credentials or billing data | Redact logs and manage secrets securely |

## 14. Implementation checklist

- [ ] Each schema is placed inside `schemas` of the appropriate Service Plan.
- [ ] `service_instance.create`, `service_instance.update`, and `service_binding.create` are separated.
- [ ] Every JSON Schema includes `$schema` and conforms to Draft 4 or higher per platform support.
- [ ] No external `$ref`; schema size does not exceed 64 KB.
- [ ] `properties`, `required`, `enum`, numeric bounds, and `additionalProperties` accurately reflect the contract.
- [ ] The broker validates parameters per operation and plan on the server side.
- [ ] The broker also verifies quotas, permissions, instance state, and provider preconditions.
- [ ] Update requests without a `parameters` field leave existing parameters unchanged.
- [ ] Default values are applied explicitly in code when needed.
- [ ] Logs and responses do not expose sensitive data.
- [ ] Tests cover valid requests, missing fields, wrong types, invalid enums, out-of-range values, and disallowed fields.

## 15. References

- [Open Service Broker API Specification v2.16 — Catalog, Service Plan and Schemas](https://github.com/cloudfoundry/servicebroker/blob/v2.16/spec.md)
- [JSON Schema Draft 4](https://json-schema.org/draft-04/schema)
- [Spring Cloud Open Service Broker 4.4.1 — Plan API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/catalog/Plan.html)
- [Spring Cloud Open Service Broker 4.4.1 — MethodSchema API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/catalog/MethodSchema.html)
- [Spring Cloud Open Service Broker 4.4.1 — Schemas API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/catalog/Schemas.html)
- [Spring Cloud Open Service Broker 4.4.1 — AsyncParameterizedServiceInstanceRequest API](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/org/springframework/cloud/servicebroker/model/instance/AsyncParameterizedServiceInstanceRequest.html)

JSON Schema examples in this lesson use Draft 4, and Java examples are based on the Spring Cloud Open Service Broker 4.4.1 catalog models. When implementing, select library versions compatible with your project's Spring Boot and dependency management setup.
