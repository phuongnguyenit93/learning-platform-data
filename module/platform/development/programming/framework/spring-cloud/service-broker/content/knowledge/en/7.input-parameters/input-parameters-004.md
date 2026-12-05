# Required parameters, default values, data types, and value ranges

## Goals and context

When a platform calls a service broker to create or update a service instance, the request may carry a parameters object. This object lets users customize the service's configuration according to the chosen service plan, such as storage capacity, deployment region, backup mode, connection count, or data retention period.

In the Spring Cloud Service Broker module, parameters are part of the contract between the platform, the broker, and the resource provisioning backend. The broker must publish supported inputs, validate requests on the server side, apply default values per policy, and forward valid configurations to the backend. Relying solely on platform UI forms still leaves room for another client to send mismatched types, missing required fields, or out-of-range values.

This lesson focuses on four aspects of input parameters:

- **Required parameters:** which fields must be present for the broker to fulfill the request.
- **Default values:** values the broker applies when the user omits an optional field.
- **Data types:** string, integer, number, boolean, object, or array.
- **Value ranges:** valid numeric intervals, allowed value sets, string lengths, format patterns, and business constraints.

After this lesson, you will be able to read parameter schemas in an OSB catalog, design schemas per service plan and operation, distinguish missing fields from null values, normalize and validate parameters in a Spring application, and test both valid and invalid cases.

## 1. Where do parameters appear in the OSB API?

Parameters are typically sent in requests for lifecycle operations. Depending on the operation, they may be used to create an instance, update an instance, or create a binding.

| Operation | Typical endpoint | Meaning of parameters |
|---|---|---|
| Provision | PUT /v2/service_instances/{instance_id} | Initial configuration of the resource |
| Update | PATCH /v2/service_instances/{instance_id} | Changes the user wants to apply |
| Bind | PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} | Specific options for the consumer or access permissions |
| Deprovision | DELETE /v2/service_instances/{instance_id} | Not a place for creation configuration; the broker uses identifiers and stored data to deprovision |

A simplified provision request might look like this:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "organization_guid": "org-100",
  "space_guid": "space-200",
  "parameters": {
    "storage_gb": 50,
    "region": "ap-southeast-1",
    "backup_enabled": true
  },
  "context": {
    "platform": "cloud-foundry"
  }
}
~~~

In this example:

- service_id identifies the service type published by the broker.
- plan_id identifies the selected service tier.
- parameters contains user-supplied options for the service.
- context contains platform or environment information used by the broker to process the request.

Parameters and context serve different purposes. Parameters are user-chosen product configuration inputs; context is environment context supplied by the platform per the integration contract. Do not use a field inside parameters as the source of tenant authentication when tenant identity must be determined from authenticated platform information.

### 1.1. Schemas published in the catalog

The OSB API allows a broker to describe parameter schemas in the schemas section of a service plan. Schemas can be declared separately for:

- service_instance.create: parameters during provisioning.
- service_instance.update: parameters during updating.
- service_binding.create: parameters during binding.

Separating schemas by operation helps the broker publish the exact fields allowed at each stage. For example, storage_gb may be used during provision and update, while role may appear only during binding.

Schemas help platforms render forms and validate data before sending requests. However, the broker must still validate on the server because not every client uses the platform UI or performs client-side validation.

## 2. Distinguishing required, optional, and default

These three concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Required | Field must be present in the request | engine_version |
| Optional | Field may be omitted | maintenance_window |
| Default | Value chosen by the broker when the field is not sent | backup_enabled defaults to true |

Suppose a database service requires engine_version, allows users to choose storage_gb, and defaults backup_enabled=true.

| Parameter | Required | Default | Meaning |
|---|---:|---|---|
| engine_version | Yes | None | Engine version must be chosen explicitly |
| storage_gb | No | 20 | Default capacity of 20 GB |
| backup_enabled | No | true | Enable backup if unspecified |
| maintenance_window | No | None | Do not set a maintenance window if omitted by the user |

In JSON Schema, the required array lists fields that must be present. The default attribute is typically an annotation describing a default value. Declaring default in a schema does not mean every validator automatically injects that value into the request. The broker must actively apply defaults in its normalization logic.

Example:

~~~json
{
  "type": "object",
  "required": ["engine_version"],
  "properties": {
    "engine_version": {
      "type": "string",
      "enum": ["15", "16"]
    },
    "storage_gb": {
      "type": "integer",
      "minimum": 20,
      "maximum": 500,
      "default": 20
    },
    "backup_enabled": {
      "type": "boolean",
      "default": true
    }
  }
}
~~~

In this schema, engine_version must be present; storage_gb and backup_enabled may be absent. When a user does not send storage_gb, the broker can normalize it to 20. When a user does not send backup_enabled, the broker can normalize it to true.

### 2.1. Missing fields vs. null fields

A common mistake is treating a field omitted from JSON the same as a field with a null value. These two cases are different:

~~~json
{
  "storage_gb": 50
}
~~~

The region field is missing. The broker can apply a default if defined.

~~~json
{
  "storage_gb": 50,
  "region": null
}
~~~

The region field is present with a value of null. If the schema requires region to be of type string, null is invalid. The broker should not silently turn null into a default unless the product contract explicitly specifies that behavior.

A clear policy is:

- Absent field: apply default if available; if required, return a validation error.
- Field with value: verify matching type and value range.
- Field with null: accept only if the schema and business policy permit null.
- Unrecognized field: reject or handle according to the published compatibility policy; do not silently ignore if doing so could mask configuration errors.

### 2.2. Defaults must be applied at the right time

The broker should apply defaults after identifying the service and plan, yet before saving the final configuration or calling the backend. General flow:

1. Receive parameters from the request.
2. Verify the request belongs to a valid service and plan.
3. Create a copy of the input data for processing.
4. Populate defaults for absent fields.
5. Validate data types and value ranges on the normalized data.
6. Apply cross-field business rules.
7. Persist the normalized configuration and dispatch the command to the backend.

Do not mutate a shared input map in place if the library or other components may still hold references to it. Create a new normalized data structure for easier inspection and auditing.

## 3. Data types of parameters

JSON Schema describes data types via the type keyword. Common types:

| Type | JSON data | Example |
|---|---|---|
| string | Character string | "ap-southeast-1" |
| integer | Whole number | 50 |
| number | Numeric value that may have decimals | 1.5 |
| boolean | true or false | true |
| object | Object containing nested fields | {"retention_days": 7} |
| array | List of elements | ["read", "write"] |

The data type must reflect the parameter's semantics. Do not use string for every field merely for convenience when accepting input. For instance, storage_gb should be integer so min/max can be enforced and `"fifty"` is not accepted only to fail later at the backend.

### 3.1. String

Strings are commonly used for region names, engine versions, configuration codes, or optional labels. Length can be constrained with minLength and maxLength, or pattern can be used when formatting follows a rule.

~~~json
{
  "region": {
    "type": "string",
    "minLength": 3,
    "maxLength": 32,
    "pattern": "^[a-z0-9-]+$"
  }
}
~~~

If only a fixed set of supported regions is allowed, use enum rather than merely checking string syntax:

~~~json
{
  "region": {
    "type": "string",
    "enum": ["ap-southeast-1", "ap-northeast-1"]
  }
}
~~~

Pattern only checks string format. It does not prove that the region exists or that the broker has quota to provision resources there. The broker still needs to verify backend capabilities and tenant policies.

### 3.2. Integer and number

Use integer for whole quantities such as GB capacity, replica counts, or maximum connections. Use number for fractional values such as ratios or coefficients.

~~~json
{
  "storage_gb": {
    "type": "integer",
    "minimum": 20,
    "maximum": 500
  },
  "cpu_cores": {
    "type": "number",
    "minimum": 0.5,
    "maximum": 16
  }
}
~~~

minimum and maximum bounds are inclusive. If exclusive bounds are required, JSON Schema Draft 4 provides exclusiveMinimum and exclusiveMaximum attributes. Ensure alignment with the draft used by the OSB API and validator.

Do not parse numbers via arbitrary casting. For example, the JSON value 20.5 cannot be silently rounded to 20 if the field requires integer. Conversions must preserve semantics and reject incompatible data.

### 3.3. Boolean

Boolean fits toggle options:

~~~json
{
  "backup_enabled": {
    "type": "boolean",
    "default": true
  }
}
~~~

Do not accept the strings "true" or "false" in place of boolean if the schema requires boolean. Some UIs may emit strings due to form serialization; the broker should return a clear type error so the client fixes the request.

### 3.4. Object and array

Object is used when a group of parameters has its own structure. Example:

~~~json
{
  "backup": {
    "type": "object",
    "properties": {
      "enabled": {
        "type": "boolean",
        "default": true
      },
      "retention_days": {
        "type": "integer",
        "minimum": 1,
        "maximum": 90
      }
    },
    "required": ["retention_days"],
    "additionalProperties": false
  }
}
~~~

Array is used when a parameter is a list:

~~~json
{
  "allowed_cidrs": {
    "type": "array",
    "items": {
      "type": "string",
      "pattern": "^[0-9./:a-fA-F]+$"
    },
    "minItems": 1,
    "maxItems": 20,
    "uniqueItems": true
  }
}
~~~

The pattern in the CIDR example is only a preliminary format illustration; a simple regex does not replace a real IP/CIDR parser. The broker should parse each element with an appropriate networking library to validate valid subnets and apply network policies.

## 4. Value ranges and constraints

Data types answer "what kind of value is this?". Value ranges answer "which values are permitted?".

Common constraints:

| Constraint | Applies to | Purpose |
|---|---|---|
| enum | string, number | Accept only a predefined set of values |
| minimum / maximum | number, integer | Limit numeric range |
| minLength / maxLength | string | Limit string length |
| pattern | string | Validate format |
| minItems / maxItems | array | Limit element count |
| uniqueItems | array | Disallow duplicate elements |
| required | object | Require child fields |
| additionalProperties | object | Control fields outside the schema |
| properties | object | Define child fields |
| items | array | Define element type and schema |

Example schema for configuring a service plan:

~~~json
{
  "$schema": "http://json-schema.org/draft-04/schema#",
  "type": "object",
  "additionalProperties": false,
  "required": ["engine_version"],
  "properties": {
    "engine_version": {
      "type": "string",
      "enum": ["15", "16"]
    },
    "storage_gb": {
      "type": "integer",
      "minimum": 20,
      "maximum": 500,
      "default": 20
    },
    "backup_enabled": {
      "type": "boolean",
      "default": true
    },
    "region": {
      "type": "string",
      "enum": ["ap-southeast-1", "ap-northeast-1"],
      "default": "ap-southeast-1"
    },
    "maintenance_window": {
      "type": "string",
      "pattern": "^(MON|TUE|WED|THU|FRI|SAT|SUN):([01][0-9]|2[0-3]):[0-5][0-9]$"
    }
  }
}
~~~

With this schema:

- engine_version is required and accepts only 15 or 16.
- storage_gb is an integer from 20 to 500; if absent, the broker applies 20.
- backup_enabled is a boolean; if absent, the broker applies true.
- region accepts only the two listed regions; if absent, the broker applies ap-southeast-1.
- maintenance_window is optional and must follow the weekday and UTC time format (or timezone specified by the product).

The maintenance_window regex only checks formatting. The broker must clearly define the timezone and may need to check backend maintenance policies as well. The schema does not replace business checks against actual resource state.

### 4.1. additionalProperties and compatibility

When additionalProperties=false, requests containing fields outside the schema are rejected. This helps catch typos and prevents clients from sending unintended properties. However, when extending the catalog, compatibility must be managed: adding a new field may require updating the schema and versioning documentation, while older clients must continue working per the published policy.

If additionalProperties is allowed, the broker should still decide how to handle unrecognized fields. Do not forward unknown properties directly to the backend automatically. Whitelist fields and verify permissions before performing resource-affecting operations.

## 5. Declaring schemas in a service plan

The OSB API binds parameter schemas to a service plan and corresponding operation. For example, a catalog may publish an instance creation schema:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "managed-postgresql",
      "description": "Managed PostgreSQL",
      "bindable": true,
      "plans": [
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Standard database plan",
          "schemas": {
            "service_instance": {
              "create": {
                "parameters": {
                  "$schema": "http://json-schema.org/draft-04/schema#",
                  "type": "object",
                  "required": ["engine_version"],
                  "properties": {
                    "engine_version": {
                      "type": "string",
                      "enum": ["15", "16"]
                    },
                    "storage_gb": {
                      "type": "integer",
                      "minimum": 20,
                      "maximum": 500,
                      "default": 20
                    }
                  }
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

This schema belongs to plan-standard. Another plan may permit higher maximum storage or offer different regions. The broker must validate parameters against the request's specific plan ID rather than sharing a single set of limits across all plans when the product defines per-plan policies.

### 5.1. Create and update schemas differ

The create schema describes initial configuration. The update schema describes fields allowed to change after an instance exists.

For example, provisioning requires engine_version and allows storage_gb. Updating may only allow storage_gb and backup_enabled:

~~~json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "required": ["engine_version"],
          "properties": {
            "engine_version": {
              "type": "string",
              "enum": ["15", "16"]
            },
            "storage_gb": {
              "type": "integer",
              "minimum": 20,
              "maximum": 500,
              "default": 20
            }
          }
        }
      },
      "update": {
        "parameters": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 20,
              "maximum": 1000
            },
            "backup_enabled": {
              "type": "boolean"
            }
          }
        }
      }
    }
  }
}
~~~

In the example, engine_version does not appear in the update schema, so clients cannot request changing the engine version via this update operation. The update schema also omits default for storage_gb: if a user only changes backup_enabled, the broker must not reset storage_gb to 20 and accidentally overwrite the existing configuration.

### 5.2. Schema for binding

Binding parameters can be completely different from instance parameters. For example, a user might request read-only or read-write access for an application:

~~~json
{
  "schemas": {
    "service_binding": {
      "create": {
        "parameters": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "role": {
              "type": "string",
              "enum": ["read-only", "read-write"],
              "default": "read-only"
            }
          }
        }
      }
    }
  }
}
~~~

Permissions requested in parameters must be bounded by tenant and service plan policies. Never let clients request administrative privileges just because a schema allows an arbitrary role string.

## 6. Server-side validation in Spring Cloud Service Broker

Catalog schemas help describe inputs, yet the broker remains the final trust boundary. Every request must be authenticated and validated before changing state or calling the backend.

An appropriate processing pipeline:

~~~mermaid
flowchart TD
    A[Receive OSB request] --> B[Authenticate platform and identity]
    B --> C[Look up service definition and plan]
    C --> D[Select schema by operation]
    D --> E[Validate types and value ranges]
    E --> F[Apply defaults for absent fields]
    F --> G[Validate business rules]
    G --> H[Normalize configuration]
    H --> I[Save operation and instance]
    I --> J[Call backend or enqueue job]
    E -->|Invalid| X[Return request error]
    G -->|Policy violation| X
~~~

The order can be implemented according to your specific validator, but these principles must hold:

- Select the schema based on service, plan, and operation.
- Do not trust client data merely because the catalog published a schema.
- Check types and value ranges before calling the backend.
- Apply defaults deterministically.
- Check quotas, tenant permissions, and backend capabilities.
- Persist normalized state only after required checks succeed.

### 6.1. Reading parameters from the request

Spring Cloud Open Service Broker provides request models for each operation. The service implementation receives the corresponding request and reads parameters from the model. For provisioning, the business flow might start like this:

~~~java
Map<String, Object> supplied =
        request.getParameters();

NormalizedParameters normalized =
        parameterNormalizer.normalize(
                request.getServiceDefinitionId(),
                request.getPlanId(),
                OperationType.CREATE,
                supplied
        );
~~~

This snippet illustrates the application service layer. Specific request types and method signatures must match the version of Spring Cloud Open Service Broker in use. Do not place all validation logic in the HTTP controller; consolidate it into a domain/application component that can be reused across operations and tested independently.

### 6.2. Normalizing defaults

A normalizer can take a copy of parameters, fill in default values, and return a new structure:

~~~java
public Map<String, Object> applyDefaults(
        Map<String, Object> supplied,
        Map<String, Object> defaults) {

    Map<String, Object> normalized = new HashMap<>(supplied);

    defaults.forEach((name, value) ->
            normalized.putIfAbsent(name, value));

    return Map.copyOf(normalized);
}
~~~

This is an illustrative snippet. In real implementations, determine how to handle nulls, nested objects, plan-dependent defaults, and mutable collections. Map.copyOf does not permit null; if the schema permits null, use an appropriate data structure or explicitly reject null.

For nested objects, applying defaults may need to recurse through the schema. Do not rely solely on top-level putIfAbsent if nested child fields also define defaults.

### 6.3. Validating types and value ranges

You can use a JSON Schema validator library compatible with the draft published by the OSB API. The typical process is:

1. Convert parameters into a JSON node or data structure supported by the validator.
2. Load the schema for the right service plan and operation.
3. Run validation.
4. Collect errors by JSON Pointer or field path.
5. Translate errors into an OSB API response with clear descriptions, without exposing stack traces or internal details.

Do not hand-roll regex validators for every data type. Constraints such as number, object, array, nested required, and additionalProperties should be handled by a proven JSON Schema validator. Rules related to quotas or backend state still require separate checks in the domain service.

### 6.4. Business rules beyond the schema

JSON Schema checks data shape, but cannot express every state-dependent or tenant-dependent business rule.

Examples:

- storage_gb does not exceed the organization's remaining quota.
- Region must be enabled for the current tenant.
- Production plans require backup_enabled=true.
- Storage cannot be shrunk below currently used data capacity.
- maintenance_window must not overlap mandatory system maintenance windows.
- Binding role must fall within the permission set granted to the tenant.

These rules belong in a domain service or policy service. Avoid cramming all business logic into JSON Schema.

## 7. Handling parameters during updates

Update differs from provision because the instance already has an existing configuration. Parameters in PATCH typically describe only the fields the user wants to change. The broker must merge update data with current configuration according to a clear policy.

Suppose an instance currently has:

~~~json
{
  "engine_version": "16",
  "storage_gb": 100,
  "backup_enabled": true,
  "region": "ap-southeast-1"
}
~~~

An update request changing only storage:

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-standard",
  "parameters": {
    "storage_gb": 200
  },
  "previous_values": {
    "plan_id": "plan-standard"
  }
}
~~~

The broker must preserve engine_version, backup_enabled, and region, updating only storage_gb. Do not reapply all create defaults onto the existing configuration because doing so could overwrite prior choices.

A typical update flow:

1. Load the instance and its stored configuration.
2. Verify tenant, instance state, and current plan.
3. Select the target plan's update schema.
4. Validate fields provided by the request.
5. Merge according to the product's PATCH rules.
6. Verify plan transitions and irreversible constraints.
7. Persist desired configuration and create an operation.
8. Orchestrate the backend, monitor the outcome, and update status.

Do not assume every omitted field in an update should be replaced by a default. An omitted field usually means retaining the current value. Specific behavior must remain consistent with the update contract and how the platform sends requests.

## 8. Security and input data safety

Parameters are untrusted data. A JSON-valid request can still pose risks if the broker uses that data to create resources or invoke management APIs.

Key principles:

- Limit request size and nested object depth.
- Limit array element counts and string lengths.
- Whitelist permitted fields.
- Validate types and value ranges on the server side.
- Do not use parameters to override tenant identity or platform permissions.
- Do not put secrets into catalog schemas or error descriptions.
- Do not log full requests when sensitive fields may be present.
- Validate URLs, hostnames, IP addresses, and DNS names when parameters affect network connectivity.
- Never concatenate input strings directly into SQL, shell commands, resource names, or manifests.
- Use parameterized queries and controlled API clients.

If parameters contain user-chosen passwords, decide whether that field is truly needed or whether the broker should generate secrets itself. When receiving secrets is mandatory, process them only within secure boundaries, encrypt at rest, and mask data in logs, traces, and error responses.

## 9. Idempotency and normalized configuration

Requests may be retried by the platform upon timeouts. Therefore, the broker must combine idempotency with parameter normalization.

For instance, the first request omits storage_gb and the broker applies default 20. The platform misses the response and retries the request. If the default changed to 30 between attempts, the broker must not accidentally turn the same request into a different configuration.

How to handle this:

- Persist the normalized configuration alongside the instance or operation as soon as the request is accepted.
- Persist plan ID, service ID, and necessary schema/policy version info.
- For repeated requests, look up the instance/operation by stable identifier before re-running the workflow.
- Do not recompute defaults against new policies if the request was already accepted and stored earlier.
- Compare request fingerprints using a consistent canonicalization policy.

A reasonable fingerprint can be built from service ID, plan ID, and normalized parameters. Clearly define key ordering, numeric representation, and null handling so two semantically identical JSON payloads are not treated as distinct requests.

## 10. Testing required, default, type, and range

A solid test suite should verify valid cases as well as boundaries and invalid data.

| Case | Input | Expected outcome |
|---|---|---|
| Missing required | engine_version omitted | Validation rejected |
| Valid required | engine_version="16" | Accepted |
| Invalid enum | engine_version="17" | Rejected |
| Field with default omitted | storage_gb omitted | Normalized storage_gb=20 |
| Exact lower bound | storage_gb=20 | Accepted |
| Exact upper bound | storage_gb=500 | Accepted |
| Below minimum | storage_gb=19 | Rejected |
| Above maximum | storage_gb=501 | Rejected |
| Wrong type | storage_gb="50" | Rejected |
| Disallowed null | backup_enabled=null | Rejected |
| Unknown field | admin_mode=true | Rejected if additionalProperties=false |
| Update with partial fields | Only backup_enabled sent | Other fields preserved |

### 10.1. Unit tests for normalizer and validator

Default handling can be tested in standalone unit tests:

~~~java
@Test
void appliesDefaultWhenOptionalParameterIsAbsent() {
    Map<String, Object> supplied = Map.of(
            "engine_version", "16"
    );

    Map<String, Object> normalized =
            parameterNormalizer.normalizeCreate(supplied);

    assertThat(normalized)
            .containsEntry("storage_gb", 20)
            .containsEntry("backup_enabled", true);
}
~~~

And testing required fields:

~~~java
@Test
void rejectsMissingRequiredParameter() {
    Map<String, Object> supplied = Map.of(
            "storage_gb", 50
    );

    assertThatThrownBy(() ->
            parameterNormalizer.normalizeCreate(supplied))
            .isInstanceOf(ParameterValidationException.class);
}
~~~

These illustrate an internal normalizer API. Method names, exceptions, and assertion libraries depend on the project implementation.

### 10.2. Testing through OSB endpoints

In addition to unit tests, send requests through OSB endpoints to verify:

- The catalog publishes the right schema for each plan.
- Valid requests reach the service implementation.
- Schema-invalid requests return protocol-compliant errors.
- Requests do not create operations or backend resources when validation fails.
- Update requests do not lose unchanged fields.
- Retries with the same instance ID do not reapply defaults or duplicate resources unintentionally.

## 11. Common design mistakes

- **Validating only in the UI:** other clients can send malformed data directly to the broker.
- **Declaring defaults without applying them:** users omit fields and the backend receives null or incomplete configuration.
- **Treating null the same as a missing field:** the broker can silently alter request semantics.
- **Using string for every value:** loses type checking and can cause failures when calling the backend.
- **Omitting value range limits:** users can request storage, replicas, or retention beyond provisioning limits.
- **Using the create schema for updates:** update requests may accidentally reset omitted fields.
- **Forwarding unknown fields to the backend:** creates security risks and unpredictable behavior.
- **Applying defaults before knowing the plan:** the same parameter may have different defaults per plan.
- **Recomputing defaults on retries:** identical requests could produce different configurations after policy changes.
- **Checking only the schema:** quotas, tenant permissions, and backend state can still render a request invalid.

## 12. Process for designing parameters for a service plan

When adding a new parameter, follow this sequence:

1. Identify the use case controlled by the parameter.
2. Choose a data type matching its semantics.
3. Determine whether the field is required or optional.
4. If there is a default, define its value and where it is applied.
5. Define value ranges, enums, and boundary limits.
6. Decide whether the parameter belongs to create, update, or binding.
7. Publish the schema in the right service plan.
8. Revalidate on the server side and enforce business rules.
9. Persist the normalized configuration to support retries and reconciliation.
10. Write tests for valid values, missing fields, nulls, wrong types, and boundaries.

For example, when adding storage_gb to the Standard plan, the team must agree on GB units, minimum, maximum, default, increase/decrease capabilities during updates, and how the backend performs changes. If these decisions remain unclear, the schema may be syntactically valid yet fail to reflect the real product.

## Conclusion

Parameters form the configuration contract between the platform and the service broker. JSON Schema in the catalog helps describe required parameters, default values, data types, and value ranges for each service plan operation. However, schemas only describe and help verify data shape; the broker must still validate on the server, apply defaults intentionally, check business rules, and store normalized configurations.

In Spring Cloud Service Broker, select the right schema for create, update, and binding; distinguish missing fields from null; ensure updates preserve existing values; and combine validation with idempotency. This approach keeps the catalog clear, requests safe, and the backend supplied with consistent configuration throughout the service instance lifecycle.
