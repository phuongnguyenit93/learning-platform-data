# Describing parameters with JSON Schema in the service catalog

In the **SPRING_CLOUD_SERVICE_BROKER** module, the service broker is built according to the Open Service Broker API (OSB API). The broker publishes service offerings and service plans for the platform to display to users. When creating a service instance, updating an instance, or creating a binding, the platform can send additional configuration parameters. JSON Schema in the catalog describes the structure and constraints of those parameters.

JSON Schema creates a machine-readable data contract. Platforms can use the schema to render forms, display guidance, check data types, and warn about out-of-range values before sending a request. The broker uses the same contract as the basis for server-side request validation. As a result, users understand each plan's options and the broker receives consistently structured data.

The schema specifically describes the **parameters** object of each operation. It does not replace the entire OSB request, does not describe the credentials returned by the broker, and does not replace business rules or authorization checks inside the broker.

## 1. Where does JSON Schema live in the OSB catalog?

The platform fetches the catalog from the broker via the endpoint:

~~~http
GET /v2/catalog
X-Broker-API-Version: 2.17
~~~

The catalog returns a list of service offerings. Each service can have multiple plans; parameter schemas are declared at the plan level because different plans can accept different configurations.

In the OSB API, a plan's schema section is divided by resource type and operation:

| Location in catalog | Request described | Meaning |
|---|---|---|
| **schemas.service_instance.create.parameters** | Provision service instance | Parameters when creating an instance |
| **schemas.service_instance.update.parameters** | Update service instance | Parameters when changing configuration or plan |
| **schemas.service_binding.create.parameters** | Create service binding | Specific parameters when creating a binding |

A plan can publish one, several, or none of these schemas, depending on the broker's capabilities and needs. If no schema is published for an operation, the platform may not be able to build a detailed form from the catalog; the broker still needs to define how it handles incoming parameters.

Simplified structure diagram:

~~~text
Catalog
└── services[]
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
~~~

Schemas reside inside the plan. You should not place a single shared schema at the service level and assume every plan shares the exact same parameters. For example, a **small** plan might allow 10 to 50 GB of storage, whereas an **enterprise** plan might allow 100 to 2,000 GB and add advanced backup policies.

## 2. Distinguishing parameters from other OSB request fields

In an OSB request, parameters are only part of the payload. Fields such as service ID, plan ID, context, and instance identifiers play distinct roles.

| Component | Source and purpose | Described by parameters schema? |
|---|---|---|
| **service_id** | Service offering identifier in the catalog | No |
| **plan_id** | Identifier of the plan selected by the platform | No |
| **context** | Platform, tenant, organization, or namespace context | No |
| **parameters** | Configuration options supplied by the user or client | Yes |
| **instance_id** | Service instance identifier in the URL | No |
| **binding_id** | Binding identifier in the URL | No |
| **credentials** | Connection details returned by the broker after binding | No |

Example provision request:

~~~http
PUT /v2/service_instances/instance-7f3a?accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json
~~~

~~~json
{
  "service_id": "service-postgresql",
  "plan_id": "plan-small",
  "context": {
    "platform": "kubernetes",
    "namespace": "payments"
  },
  "parameters": {
    "storage_gb": 20,
    "database_name": "payment_db",
    "backup_enabled": true
  }
}
~~~

The schema declared in the catalog for the create operation describes the **parameters** object containing storage_gb, database_name, and backup_enabled. The schema does not describe service_id, plan_id, context, or the accepts_incomplete query parameter.

This distinction helps the broker organize validation into two layers: verifying the OSB request structure and verifying configuration data against the plan's schema. Afterward, the application service can perform deeper business checks.

## 3. A complete provision schema

Suppose a broker provides PostgreSQL with a small plan. Users can choose storage capacity, database name, deployment region, and backup policy.

Simplified catalog example:

~~~json
{
  "services": [
    {
      "id": "service-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL database",
      "bindable": true,
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "PostgreSQL for small-scale applications",
          "schemas": {
            "service_instance": {
              "create": {
                "parameters": {
                  "type": "object",
                  "properties": {
                    "storage_gb": {
                      "type": "integer",
                      "title": "Storage capacity",
                      "description": "Database storage capacity in GB",
                      "minimum": 10,
                      "maximum": 50,
                      "default": 20
                    },
                    "database_name": {
                      "type": "string",
                      "title": "Database name",
                      "minLength": 1,
                      "maxLength": 40,
                      "pattern": "^[a-z][a-z0-9_]*$",
                      "description": "Start with a lowercase letter; use only lowercase letters, numbers, and underscores."
                    },
                    "region": {
                      "type": "string",
                      "enum": [
                        "ap-southeast-1",
                        "ap-southeast-2"
                      ]
                    },
                    "backup_enabled": {
                      "type": "boolean",
                      "default": true
                    }
                  },
                  "required": [
                    "storage_gb",
                    "database_name"
                  ],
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
~~~

The IDs in the example are illustrative values. In a real system, service IDs and plan IDs must remain stable so the platform recognizes the same offering across multiple catalog fetches.

Common JSON Schema keywords have the following meanings:

- **type** specifies the data type, such as object, string, integer, number, boolean, or array.
- **properties** describes the properties allowed inside the object.
- **required** lists the properties that must be present.
- **minimum** and **maximum** constrain numeric values.
- **minLength** and **maxLength** constrain string length.
- **enum** restricts values to a fixed set of choices.
- **pattern** applies a regular expression to strings.
- **default** describes the default value a client can use when the user leaves the field blank.
- **additionalProperties** specifies whether properties outside the declared list are allowed.
- **title** and **description** provide labels and guidance for the UI.

When a user enters storage_gb as 80, the schema reports that the value exceeds the small plan's maximum. When database_name contains spaces or uppercase characters, the pattern check fails. When debug_mode is sent while the schema sets additionalProperties to false, the validator rejects the out-of-contract property.

Not every platform UI displays every JSON Schema keyword. title, description, enum, and numeric limits are commonly helpful for forms; the broker must still validate the received data, even if the platform does not support a particular keyword.

## 4. Required, default, and additionalProperties

These three keyword groups often cause confusion when designing schemas.

### 4.1. required checks presence

required applies to the current object. If a schema has:

~~~json
{
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer"
    },
    "database_name": {
      "type": "string"
    }
  },
  "required": [
    "storage_gb",
    "database_name"
  ]
}
~~~

then both properties must be present. A null value is not automatically considered valid; if null should be permitted, the schema must explicitly specify the appropriate type according to the JSON Schema dialect in use.

It is also important to distinguish the request's parameters field from fields inside parameters. If the schema specifies required including storage_gb, that requires the parameters object to contain storage_gb. It does not automatically determine how the broker behaves when the entire parameters field is omitted. That rule must be defined in the API contract and business logic.

### 4.2. default is a hint, not a provisioning command

In JSON Schema, default is metadata describing a default value. Do not assume every JSON Schema validator will automatically insert this value into the input object.

Example:

~~~json
{
  "backup_enabled": {
    "type": "boolean",
    "default": true
  }
}
~~~

If the user does not send backup_enabled, the broker must have a clear policy: apply the default in the application service, derive the default from plan configuration, or require the user to send a value. Ensure that the value displayed in the catalog matches actual behavior during provisioning.

If the user sends backup_enabled as false, the broker must not overwrite it with true just because the schema specifies a default. Caller-supplied values must be processed according to validation and plan rules.

### 4.3. additionalProperties controls out-of-contract fields

If you set:

~~~json
{
  "type": "object",
  "properties": {
    "storage_gb": {
      "type": "integer"
    }
  },
  "additionalProperties": false
}
~~~

then the object may only contain the declared properties. This helps catch typos and prevents users from sending unsupported configurations.

If left as the default or set to additionalProperties true, the schema may accept unknown properties. This approach is more flexible for extensions but can mask typos. The choice should reflect your compatibility strategy: if you want to explicitly reject all unknown fields, use false; if controlled extensibility is needed, define rules for extension fields.

Do not silently ignore an unsupported parameter when doing so could alter the user's expectations. If a broker version does not understand a new field, a descriptive error response is generally safer than provisioning with an incomplete configuration.

## 5. Schema for updating a service instance

Parameters when creating an instance often differ from parameters when updating one. The OSB catalog allows a plan to describe a separate schema at **schemas.service_instance.update.parameters**.

Example of a plan allowing storage resizing and toggling backups:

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
              "minimum": 10,
              "maximum": 50
            },
            "backup_enabled": {
              "type": "boolean"
            }
          },
          "required": [
            "storage_gb"
          ],
          "additionalProperties": false
        }
      },
      "update": {
        "parameters": {
          "type": "object",
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 10,
              "maximum": 100
            },
            "backup_enabled": {
              "type": "boolean"
            }
          },
          "additionalProperties": false
        }
      }
    }
  }
}
~~~

Create and update schemas can differ. For example, create limits storage to 50 GB for a small plan, while update may allow scaling up to 100 GB if the broker supports in-place expansion. Some settings like deployment region or engine version may only be selectable at creation time because they cannot be safely migrated afterward.

Update requests use the endpoint:

~~~http
PATCH /v2/service_instances/{instance_id}
~~~

The payload contains the parameters field matching the plan's update schema. Because this is an update operation, the broker must distinguish:

- Property omitted: the caller is not requesting a change to that property.
- Property present with a new value: apply the change if allowed by the plan and provider.
- Property present with null: accept only if the schema and business rules clearly define its meaning.
- Empty object: may indicate no changes; do not automatically interpret it as resetting the entire configuration.

The schema only checks data shape and constraints. The application service must check the current instance state, plan updatability, quotas, and transition conditions. For example, increasing storage may be valid, whereas shrinking storage below currently used capacity may be forbidden.

## 6. Schema for service binding

A binding may need its own parameters. For example, a user may want to create a read-only database user or a read-write user. These parameters belong to the schema:

**schemas.service_binding.create.parameters**

Example:

~~~json
{
  "schemas": {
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
              ],
              "default": "read_write",
              "description": "Permissions of the application account."
            },
            "connection_limit": {
              "type": "integer",
              "minimum": 1,
              "maximum": 20,
              "default": 5
            }
          },
          "additionalProperties": false
        }
      }
    }
  }
}
~~~

Platforms can use this schema to ask users for desired access permissions per binding. Upon receiving a bind request, the broker validates parameters and then instructs the provider to create appropriately scoped credentials.

Distinguish binding input parameters from output credentials:

| Data | Direction | Example |
|---|---|---|
| Binding parameters | Sent from platform to broker | role, connection_limit |
| Binding credentials | Returned from broker to platform | hostname, port, username, password |

Do not place broker-generated passwords in input schemas. Schemas are not a secret store, and catalogs are typically accessible to many platform users. If a product needs user-supplied secrets as input, carefully address protection in the UI, requests, logs, persistence, and auditing; never place actual secret values into the catalog.

## 7. One plan, multiple operation-specific schemas

A plan can have schemas for create, update, and binding. These schemas may share some rules without needing to be identical.

Combined example:

~~~json
{
  "id": "plan-standard",
  "name": "standard",
  "description": "PostgreSQL for production applications",
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 20,
              "maximum": 500
            },
            "region": {
              "type": "string",
              "enum": [
                "ap-southeast-1",
                "ap-southeast-2"
              ]
            },
            "backup_enabled": {
              "type": "boolean",
              "default": true
            }
          },
          "required": [
            "storage_gb",
            "region"
          ],
          "additionalProperties": false
        }
      },
      "update": {
        "parameters": {
          "type": "object",
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 20,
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
          "type": "object",
          "properties": {
            "role": {
              "type": "string",
              "enum": [
                "read_only",
                "read_write"
              ]
            }
          },
          "required": [
            "role"
          ],
          "additionalProperties": false
        }
      }
    }
  }
}
~~~

From this example, the platform knows:

- When provisioning, the user must select storage capacity and deployment region.
- When updating, the user can change storage capacity and backup settings.
- When binding, the user must select the application account's role.

The broker must still check actual provider capabilities. A valid schema only indicates that the data has the expected shape; it does not prove that the deployment region has remaining quota, that resources are available, or that the user can be created.

## 8. Platform validation and broker validation

Catalog schemas can help platforms build input UIs, but the platform is not the sole trust boundary. The broker must revalidate every request.

Validation can be divided into layers:

| Layer | Example checks | Responsible component |
|---|---|---|
| JSON parsing | Body is valid JSON, object is properly structured | HTTP/serialization layer |
| JSON Schema | Data types, required, enum, min/max, pattern | Schema validator in broker |
| Catalog consistency | Service ID and plan ID exist, schema belongs to the right plan | Catalog/application service |
| Authorization | Caller is authorized to act on the instance or binding | Security/domain policy |
| Business validation | Quotas, instance state, scaling capability, region still supported | Application service |
| Provider validation | Whether the provider accepts the configuration and has capacity | Provider adapter |

For instance, storage_gb set to 40 might pass the plan's schema. However, if the tenant has exhausted its quota, the broker must still reject it at the business layer. If the provider has no capacity in the selected region, the adapter must return an appropriate error for the application service to translate into an OSB response.

### 8.1. Not just type checking

JSON Schema can verify types, bounds, and some structural relationships. Rules like the following usually require business logic:

- storage_gb cannot be smaller than the current data size.
- A region is only permitted for tenants authorized to deploy in that region.
- backup_enabled is mandatory true for data governed by a specific policy.
- A plan cannot be switched to another plan while the instance is migrating.
- The number of active bindings cannot exceed the plan's limit.

Schema validation can be combined with business validators. Avoid cramming all provider logic into a complex JSON Schema; the schema should describe the input contract the platform can understand, while dynamic rules are checked in the application service.

### 8.2. Missing, null, and mismatched-type values

Three cases must be clearly distinguished:

- Property omitted.
- Property sent with a null value.
- Property sent with the wrong data type.

For example, omitting storage_gb may violate required. The value "20" is a string, not an integer, if the schema requires integer. Null is also invalid unless the schema allows it. Avoid silently coercing strings into numbers if doing so alters the contract or hides client bugs.

## 9. Mapping JSON Schema into Spring Cloud Service Broker

Spring Cloud Open Service Broker provides catalog models so brokers can publish service definitions, plans, and schemas. Depending on the library version, models are typically organized around concepts like Catalog, ServiceDefinition, Plan, Schemas, ServiceInstanceSchema, and ServiceBindingSchema.

An implementation architecture should separate three responsibilities:

1. **Catalog provider:** builds a consistent catalog and attaches appropriate schemas to each plan.
2. **Parameter validator:** validates the parameters object against the schema selected from the catalog.
3. **Application service:** enforces business rules and orchestrates provider adapters.

Do not let schemas exist only in documentation or the UI. The catalog response and server-side validator should use the same definition source or rule set to prevent drift.

Flow diagram:

~~~mermaid
flowchart TD
    A["Broker Catalog Service"] --> B["Service offering and plan"]
    B --> C["Schemas: create / update / binding"]
    C --> D["GET /v2/catalog"]
    D --> E["Platform renders parameter form"]
    E --> F["Request parameters"]
    F --> G["Broker API"]
    G --> H["Select schema by service, plan, and operation"]
    H --> I["JSON Schema validation"]
    I --> J{"Valid?"}
    J -->|No| K["OSB error response"]
    J -->|Yes| L["Business validation"]
    L --> M["Application service"]
    M --> N["Provider adapter"]
~~~

When the catalog is configured statically, ensure every broker instance returns the same service IDs, plan IDs, and schemas. If the catalog is generated dynamically per tenant or environment, ensure a platform does not receive one schema and then route requests to a broker instance with a different catalog.

### 9.1. Catalog models in Spring

With Spring Cloud Open Service Broker, the catalog is typically supplied via an implementation of CatalogService or catalog configuration supported by the library version in use. Each Plan attached to an offering can carry its corresponding Schemas.

Schema models can represent:

- Create/update schemas for service instances.
- Create schema for service bindings.
- JSON Schema for each operation's parameters object.

Constructor names, builders, and bean registration styles may vary across library versions. Check the model API of your project's dependency, while keeping the OSB data structure intact in the catalog response.

### 9.2. Selecting the right schema per request

When receiving a request, the broker must identify the operation before validating:

| Operation | Selected schema |
|---|---|
| Provision | service_instance.create.parameters |
| Update | service_instance.update.parameters |
| Bind | service_binding.create.parameters |

Do not validate provision using the update schema merely because both include storage_gb. Do not validate binding using the instance create schema. The same property name can have different meanings and constraints across operations.

If a schema is not published or no validator exists for it, the broker must apply its defined policy for that case. Never assume that omitting a schema means all input is safe.

## 10. Example validator at the business layer

Suppose the broker receives parameters as a JSON object. One approach is to run a JSON Schema validator to check structure first, then map the validated data into a strongly typed command.

Illustrative Java pseudocode:

~~~java
public ProvisionCommand toProvisionCommand(
        String serviceId,
        String planId,
        JsonNode parameters,
        PlatformContext context) {

    PlanDefinition plan = catalog.requirePlan(serviceId, planId);

    schemaValidator.validate(
        plan.instanceCreateSchema(),
        parameters
    );

    int storageGb = parameters.path("storage_gb").asInt();
    String databaseName = parameters.path("database_name").asText();

    businessPolicy.requireStorageWithinTenantQuota(context, storageGb);
    businessPolicy.requireDatabaseNameAvailable(context, databaseName);

    return new ProvisionCommand(
        serviceId,
        planId,
        storageGb,
        databaseName,
        context
    );
}
~~~

This pseudocode demonstrates the order of responsibilities; schemaValidator, PlanDefinition, and businessPolicy are application abstractions, not fixed Spring Cloud Open Service Broker APIs.

Once the command is constructed, the lifecycle coordinator can provision synchronously or create an asynchronous operation. Schema validation should complete before recording a provisioning operation so invalid requests do not spawn wasted background jobs.

If validation fails, the broker returns an error per the OSB contract. Error descriptions should pinpoint the property path and violated rule, such as parameters.storage_gb must be less than or equal to 50. Never expose stack traces, SQL, credentials, or provider internals in error descriptions.

## 11. Schema versioning and backward compatibility

Schemas are fetched by the platform via the catalog and may be cached for a period. Thus, changing a schema is an input contract change and requires a compatibility strategy.

Changes that are typically non-breaking:

- Adding optional properties with clear default behavior.
- Adding descriptions or titles.
- Expanding an enum when all relevant consumers can handle the new values.
- Relaxing numeric or length limits if permitted by the provider and plan.

Changes that risk breaking compatibility:

- Adding fields to required.
- Changing a data type from integer to string.
- Removing a property currently in use.
- Tightening enum, minimum, maximum, or pattern constraints.
- Setting additionalProperties to false when clients previously sent extension fields.
- Changing the meaning of default or how the broker handles omitted fields.

When updating schemas, account for both the catalog cache and in-flight requests. Platforms may still send parameters conforming to the old schema after a new broker version is deployed. A safe strategy is maintaining backward-compatible handling during a transition period, or releasing a new plan/version when changes cannot remain compatible.

Do not change the meaning of a plan ID already used by the platform without a migration plan. A stable plan ID is a contract identifier; if configurations or limits change, the broker must assess the impact on existing instances provisioned from that plan.

## 12. Security and sensitive data in parameters

Parameters are client-supplied data and must be treated as untrusted input. A valid schema does not mean data is safe to pass directly into SQL, shell commands, resource names, or URLs.

Key principles:

- Limit request size and JSON depth to prevent oversized payloads or resource-exhausting structures.
- Validate types, bounds, enums, and patterns before processing.
- Never concatenate inputs directly into SQL or command lines; use parameterized queries and typed APIs.
- Contextually escape or encode data when placing it into configuration or logs.
- Do not log full parameters if they may contain tokens, passwords, keys, or personal data.
- Authorize by tenant and context before using parameters that affect deployment regions or resources.
- Prevent catalog schemas from exposing internal infrastructure details or secrets.
- Store parameters needed for operation recovery in accordance with data minimization and appropriate encryption policies.

If a sensitive parameter is required, consider secret input mechanisms supported by the platform. Do not rely on hiding fields in the UI as a security measure. Requests must still be authenticated, transmitted over TLS, access-controlled, and scrubbed from logs.

## 13. Testing schemas and contracts

Tests should verify both the published schemas and how the broker actually processes requests.

| Test group | Cases to verify |
|---|---|
| Catalog | Schemas appear in the right plan and right operation |
| Data types | String sent to an integer field is rejected |
| Required | Missing required field is rejected |
| Numeric range | Values below minimum or above maximum are rejected |
| Enum | Values outside the allowed list are rejected |
| Pattern/length | Malformed or overly long strings are rejected |
| Additional properties | Unknown fields are handled according to configuration |
| Defaults | Omitted fields receive defaults per business policy |
| Update | Only permitted fields change and omitted fields remain unchanged |
| Binding | Binding parameters are validated against their dedicated schema |
| Business rules | Schema-valid data exceeding quota is still rejected |
| Security | Malicious input is never passed directly into SQL, shell, or logs |
| Compatibility | Requests using older schemas are handled per transition policy |

Example test case set for a small plan schema:

~~~text
storage_gb = 20                         -> valid
storage_gb = 80                         -> exceeds maximum
storage_gb = "20"                       -> wrong type
database_name = "payment_db"            -> valid
database_name = "Payment DB"            -> invalid pattern
database_name omitted                   -> missing required
unknown_option = true                   -> rejected if additionalProperties=false
backup_enabled omitted                  -> default applied per business policy
~~~

Beyond unit tests for validators, add contract tests verifying the GET /v2/catalog response. These tests ensure schemas serialize into the proper OSB structure and platforms can receive the schemas the broker claims to support.

## 14. Process for designing a service plan schema

When adding a new plan, the development team can follow this process:

1. Identify operations that accept input: create instance, update instance, and create binding.
2. List user-configurable fields for each operation.
3. For each field, define type, required/optional status, value domain, default, and sensitivity level.
4. Author the JSON Schema in the right branch of the plan.
5. Define policies for missing parameters, empty objects, nulls, and unknown fields.
6. Implement server-side validation from the same rule source.
7. Add business validation for quotas, ownership, instance state, and provider capabilities.
8. Write catalog contract tests and request validation tests.
9. Assess compatibility impact before changing schemas actively used by platforms.
10. Document default behaviors and validation errors so operations teams can support users.

You can use this decision table during reviews:

| Question | Decision to record |
|---|---|
| Which operation does the schema belong to? | Create, update, or binding create |
| Which plan holds the schema? | Plan ID and offering ID |
| Which fields are required? | Required list |
| Which fields have defaults? | Value and where default is applied |
| Are unknown fields accepted? | additionalProperties policy |
| Is sensitive data involved? | Transmission, storage, and logging method |
| Are dynamic rules required? | Business validator and provider checks |
| Will older clients break? | Versioning/transition plan |

When JSON Schemas are placed in the right catalog location, clearly describe each operation's parameters, and stay consistent with broker-side validation, platforms can help users enter configurations more accurately. The broker retains final authority over data, quotas, access permissions, and provider capabilities. That creates a clear, testable, and stable input contract for service plans in Spring Cloud Service Broker.
