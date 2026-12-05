# Normalizing parameters and rejecting unsupported fields

In the Open Service Broker API (OSB API), the `parameters` field allows consumers to pass additional data to customize a service instance or service binding. These parameters can determine the database name, storage capacity, engine version, backup policy, or connection settings. Because this data comes from outside and can directly affect infrastructure resources, the broker must clearly define which parameters are supported, normalize them into a consistent form, and reject invalid or disallowed fields.

In the `SPRING_CLOUD_SERVICE_BROKER` module, parameter normalization is part of the boundary between the OSB API contract and resource provisioning logic. The broker must apply the exact same rules during synchronous runs, asynchronous runs, retries, or updates so a request never produces different outcomes solely due to how input values are formatted.

## 1. Role of parameters in the OSB API

`parameters` is a JSON object containing options the broker understands for the service, plan, and operation being invoked. It does not replace standard OSB API identifiers such as `service_id`, `plan_id`, `instance_id`, or `binding_id`.

Example provision request:

~~~json
{
  "service_id": "svc-postgresql",
  "plan_id": "plan-postgresql-standard",
  "parameters": {
    "database_name": "orders",
    "storage_gb": 150,
    "engine_version": "16",
    "backup": {
      "enabled": true,
      "retention_days": 14
    }
  }
}
~~~

In this example:

- `service_id` selects the PostgreSQL service type.
- `plan_id` selects the `standard` configuration tier.
- `parameters` customizes the instance within the plan's limits.
- The broker is responsible for checking each field, applying defaults, and translating valid values into backend configuration.

Parameters can appear in different operations. Provision parameters typically describe the initial instance configuration; update parameters describe requested changes; binding parameters can customize access creation or consumer configuration. Never assume a field valid during provision is also valid during update or bind.

## 2. Why normalize parameters?

Two requests may carry the exact same business meaning while differing in representation:

~~~json
{ "storage_gb": 150 }
~~~

~~~json
{ "storage_gb": 150.0 }
~~~

If the schema requires an integer, the broker should accept or reject according to a clear rule. Do not leave the backend to interpret values arbitrarily. Similarly, string values may contain extra whitespace, inconsistent casing, different Unicode normal forms, or inconsistent formatting.

Normalization (canonicalization) helps:

1. Convert input into a uniform internal representation.
2. Make validation and value comparisons predictable.
3. Compute stable fingerprints/idempotency keys when requests are retried.
4. Prevent the backend from receiving different configurations due to formatting differences.
5. Produce readable logs and audits without storing sensitive data.
6. Decouple business logic from raw JSON parser data types.

Normalization does not mean silently altering arbitrary user data. Perform only transformations defined in the contract. For example, leading/trailing whitespace on a name field may be trimmed if permitted; never alter a database name or lowercase a password arbitrarily, as that can change semantics.

## 3. Parameter contracts by service, plan, and operation

A broker should define schemas and parameter policies across at least three dimensions:

- **Service:** the service family and meaningful fields.
- **Plan:** differing limits or capabilities across tiers.
- **Operation:** provision, update, bind, or other operations.

Example:

| Parameter | Provision | Update | Bind | Notes |
|---|---|---|---|---|
| `database_name` | Yes | No | No | Identifies the database at creation |
| `storage_gb` | Yes | Yes | No | Must remain within plan limits and quota |
| `backup.retention_days` | Yes | Yes | No | Plan must support backups |
| `engine_version` | Yes | Conditional | No | Allow upgrades only per compatibility matrix |
| `username_prefix` | No | No | Optional | Depends on credential creation policy |
| `read_only` | No | No | Optional | Binding-specific permission |

This table is only an example for a PostgreSQL broker. Real schemas must reflect the product contract and backend capabilities.

### Publishing schemas in the catalog

The OSB API allows brokers to publish parameter schemas for a plan via the `schemas` section in the catalog when the broker supports that capability. Schemas tell platforms or UIs which fields are accepted and what data types are expected.

Simplified example:

~~~json
{
  "id": "plan-postgresql-standard",
  "name": "standard",
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "$schema": "http://json-schema.org/draft-04/schema#",
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "database_name": {
              "type": "string",
              "minLength": 1,
              "maxLength": 40
            },
            "storage_gb": {
              "type": "integer",
              "minimum": 50,
              "maximum": 250
            },
            "backup": {
              "type": "object",
              "additionalProperties": false,
              "properties": {
                "enabled": { "type": "boolean" },
                "retention_days": {
                  "type": "integer",
                  "minimum": 1,
                  "maximum": 30
                }
              }
            }
          },
          "required": ["database_name"]
        }
      }
    }
  }
}
~~~

The `maxLength` value of 40 characters in the example illustrates a database name limit. The published schema is a contract document, not an enforcement mechanism replacing broker-side validation. Clients may skip schema checks or send requests directly.

Even if a broker does not publish schemas, it must still maintain an internal schema or equivalent validator. Both the catalog and the server-side validator should be generated from the same definition to avoid situations where documentation allows a field that the handler rejects, or vice versa.

## 4. Distinguishing missing fields, null, and default values

JSON can represent three distinct cases:

~~~json
{}
~~~

~~~json
{ "storage_gb": null }
~~~

~~~json
{ "storage_gb": 100 }
~~~

- **Missing field:** the consumer did not send a value. The broker may apply a default if defined by the contract.
- **Null:** the consumer explicitly sent null. The broker must define whether null means clearing configuration, unspecified, or invalid.
- **Value present:** the broker validates type, value range, and usage permissions.

Do not automatically treat null the same as a missing field. For a required parameter, both may be rejected, but the reason should be clear. For updates, null may sometimes be used to request clearing an optional setting; support this only when the schema and semantics explicitly define it.

Defaults must also have a clear source. Defaults may come from the service, plan, or tenant policy. Apply them in an agreed precedence order, for example:

~~~text
effective_value =
    explicit_validated_parameter
    ?? plan_default
    ?? service_default
~~~

Never use a default value to silently mask an explicitly sent null or mismatched-type value. If a field is present yet invalid, return a validation error.

## 5. Rejecting unsupported fields

A common mistake is accepting every JSON field and ignoring fields unknown to the broker. This turns typos into false-success configurations.

For example, a user sends:

~~~json
{
  "database_name": "orders",
  "storage_gb": 150,
  "backkup_retention_days": 14
}
~~~

The valid field might be `backup_retention_days`, yet the request sends `backkup_retention_days`. If the broker ignores unknown fields and provisioning succeeds, the user may assume backup retention was configured when in reality it was not.

A strict policy should:

1. Define a field allowlist for each service/plan/operation.
2. Reject unsupported fields at the top level.
3. Check for unknown fields nested inside child objects.
4. Return an error naming the field so the consumer can fix the request.
5. Never expose sensitive field values in error messages or logs.
6. Never silently map an unknown field to another parameter via fuzzy matching.

There are cases where a broker needs backward compatibility with older clients or custom metadata extensions. In those cases, design a dedicated namespace or versioned extension allowlist rather than opening `additionalProperties` unrestricted. An ignore-fields policy should only be used when the broker contract explicitly defines that behavior and users cannot be misled into thinking a field took effect.

### Rejecting unknown fields in nested objects

Checking only at the top level is not enough. For example:

~~~json
{
  "backup": {
    "enabled": true,
    "retention_days": 14,
    "send_credentials_to": "external.example"
  }
}
~~~

If `backup` is an object with a closed schema, `send_credentials_to` must also be rejected. Recursive validation must apply to every nested object and array, not only the first level of keys.

## 6. Data types and value ranges

Do not rely on automatic type coercion from JSON parsers or databases to accept input. Every field needs an explicit type and value range.

| Type | Valid example | Required checks |
|---|---|---|
| String | `"orders"` | Length, charset, pattern, Unicode, reserved names |
| Integer | `150` | Must be an integer, min/max bounds, overflow |
| Decimal | `0.75` | Precision/scale, value range |
| Boolean | `true` | Reject string `"true"` if schema requires boolean |
| Enum | `"daily"` | Accept only values from the published list |
| Array | `["read", "write"]` | Element count, element type, uniqueness |
| Object | `{"enabled": true}` | Allowed fields, required, nesting depth |

For example, if `storage_gb` requires an integer, `"150"` is a string and `150.5` is a decimal; do not automatically coerce either into 150. Coercion can lose data or produce inconsistent behavior across backends.

For enums, compare using published rules. Do not silently convert `"Daily"` to `"daily"` if the contract is case-sensitive. For resource names, check length, valid characters, reserved words, and backend uniqueness rules.

## 7. Normalizing each data type

Normalization must be defined according to each field's semantics:

- **String:** trim leading/trailing whitespace if allowed; preserve fields where whitespace is significant; constrain Unicode and character sets.
- **Identifier:** may be normalized per specific rules such as ASCII lowercase if the backend is case-insensitive; check collisions after normalization.
- **Integer/decimal:** parse into bounded numeric types; do not use floating point for values requiring exact precision such as money or decimal quotas.
- **Boolean:** accept only JSON booleans.
- **Enum:** map to canonical internal values via an allowlist.
- **Array:** preserve or sort order depending on semantics; deduplicate only if the contract defines the array as a set.
- **Object:** normalize recursively per schema, dropping no unknown fields silently (rejecting them instead).
- **Timestamp/date:** require explicit formats, timezones, and consistent precision.

Never run a blanket `trimAndLowercaseAllStrings` function across the entire JSON payload. That can corrupt passwords, tokens, case-sensitive values, or user data. Normalization must rely on per-field metadata, not guesses about content types.

### Unicode and resource names

Two visually identical strings can have different Unicode encodings. If the backend requires a canonical form, the broker may normalize Unicode to a specified form (such as NFC) before checking uniqueness. However, never alter data the backend treats as opaque or case-sensitive.

For database, queue, or bucket names, use a validator tailored to each resource type. Generic regexes can miss reserved words, byte-length limits, or engine-specific naming rules. Check both pre-normalization and post-normalization values to detect collisions.

## 8. Multi-layered validation

Validation should happen before creating or modifying resources:

1. **JSON parsing:** valid body, properly structured objects, no duplicate keys if the parser supports checking.
2. **Shape validation:** `parameters` must be an object when sent; check nesting depth, element counts, and size.
3. **Schema validation:** allowed fields, required, data types, enums, patterns, min/max.
4. **Canonicalization:** normalize fields according to defined rules.
5. **Cross-field validation:** check relationships between fields.
6. **Plan validation:** verify values fit the selected service plan.
7. **Tenant policy/quota:** verify caller permissions and remaining quota.
8. **Backend capability:** confirm the target supports requested features.
9. **Persist normalized command:** save the normalized form before running long-lived tasks.

Cross-field validation examples:

- `backup.enabled=true` requires the plan to support backups.
- `backup.retention_days` must be present when backups are enabled and within bounds.
- `read_replicas > 0` requires the plan to support replication.
- `storage_gb` must not be lower than currently used storage during updates.
- Target `engine_version` must be in the upgrade matrix from the current version.

Do not leave these business rules to fail implicitly at the backend. The backend adapter may enforce additional technical constraints, but the broker should return consistent, understandable errors before sending requests whenever possible.

## 9. Java validator example

One approach is keeping raw input as a JSON tree, validating against the schema, and mapping into a strongly typed command. The example below illustrates the general structure; class names are not fixed Spring Cloud Service Broker APIs.

~~~java
public record ProvisionParameters(
    String databaseName,
    Integer storageGb,
    BackupParameters backup
) {}

public record BackupParameters(
    Boolean enabled,
    Integer retentionDays
) {}
~~~

An allowlist-based validator might perform:

~~~java
public final class ParameterValidator {

    private static final Set<String> ALLOWED_FIELDS =
        Set.of("database_name", "storage_gb", "backup");

    public ProvisionParameters validate(JsonNode input) {
        if (input == null || !input.isObject()) {
            throw new InvalidParametersException(
                "parameters must be a JSON object");
        }

        input.fieldNames().forEachRemaining(name -> {
            if (!ALLOWED_FIELDS.contains(name)) {
                throw new UnsupportedParameterException(name);
            }
        });

        JsonNode nameNode = input.get("database_name");
        if (nameNode == null || !nameNode.isTextual()) {
            throw new InvalidParametersException(
                "database_name must be a string");
        }

        String databaseName = normalizeDatabaseName(nameNode.textValue());

        Integer storageGb = readOptionalInteger(input, "storage_gb");
        if (storageGb != null && (storageGb < 50 || storageGb > 250)) {
            throw new InvalidParametersException(
                "storage_gb must be between 50 and 250");
        }

        BackupParameters backup = validateBackup(input.get("backup"));

        return new ProvisionParameters(databaseName, storageGb, backup);
    }
}
~~~

In production implementations, handle nested objects, required fields, nulls, overflow, string limits, and plan/tenant rules completely. In particular, `validateBackup` must reject unknown fields inside `backup`, not merely read known fields.

If using a JSON Schema validator, configure schemas with `additionalProperties: false` on closed objects and run recursive validation. Schemas can be generated at runtime from service/plan/operation definitions or versioned in configuration. Choose a JSON Schema version compatible with both the validator library and the broker's catalog schema publication.

### Strict parsing

With Jackson, the broker can configure the parser to detect duplicate keys in JSON. If JSON contains the same key twice, different parsers may keep either the first or the last value; allowing this can cause discrepancies between a gateway and the broker.

~~~java
JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .build();

ObjectMapper mapper = new ObjectMapper(factory);
~~~

Exact configuration APIs may differ across Jackson versions. Beyond duplicate detection, limit body size, nesting depth, and token counts to reduce the risk of oversized or resource-exhausting payloads.

## 10. Error response for invalid parameters

When rejecting a request, the broker should return a structured error conforming to the OSB API contract and an HTTP status matching the error category. Never return stack traces, SQL, backend endpoints, or secrets.

Illustrative error response:

~~~json
{
  "error": "UnsupportedParameter",
  "description": "Parameter 'backkup_retention_days' is not supported for plan 'standard'."
}
~~~

Another validation error:

~~~json
{
  "error": "InvalidParameters",
  "description": "Parameter 'storage_gb' must be an integer between 50 and 250."
}
~~~

Messages should provide enough information to fix the request:

- Incorrect or unsupported field name.
- Safe-level reason for rejection.
- Relevant plan or operation if helpful.
- Do not echo sensitive values sent by the caller.
- Do not reveal internal configuration or another tenant's resources.

Use stable error codes and accurate HTTP statuses per the OSB API version instead of letting each handler invent different responses. Validation errors must be distinguishable from transient backend failures so the platform does not endlessly retry a request that cannot succeed without fixing the input.

## 11. Normalizing parameters in update and bind

### Update

Updates are typically partial changes to an instance's configuration. The broker must distinguish:

- Field omitted: preserve current value.
- Field present with a new value: validate and request the change.
- Field present with null: accept only if semantics allow clearing or resetting.
- Field unsupported in the update schema: reject.

Do not reapply all provision defaults during an update, as that can accidentally reset existing configuration. The update command should include both current values and normalized changes to verify compatibility.

Example:

~~~json
{
  "storage_gb": 200,
  "backup": {
    "retention_days": 21
  }
}
~~~

The broker must verify that the plan allows 200 GB storage, 21-day backup retention is valid, quota is sufficient, and the backend supports this change. If the operation is asynchronous, persist the normalized update command and profile version so the worker operates on the exact accepted data.

### Bind

Binding parameters can describe permissions or consumer-specific configuration. Example:

~~~json
{
  "access_mode": "read_only",
  "schema": "reporting"
}
~~~

The broker needs a dedicated bind schema, verifying that the service instance is ready, the service is bindable, and the consumer is authorized to use those values. Never allow binding parameters to override tenant ID, instance ownership, backend credentials, or administrative privileges.

## 12. Normalization and idempotency

Brokers frequently receive retry requests when platforms time out or lose connections. If fingerprints are computed from raw JSON, two equivalent requests can produce different fingerprints due to key order or value formatting.

Example of two objects with identical content but different field order:

~~~json
{ "database_name": "orders", "storage_gb": 150 }
~~~

~~~json
{ "storage_gb": 150, "database_name": "orders" }
~~~

After validating and normalizing, the broker can serialize the command with a deterministic key order and compute the fingerprint. Only fields affecting business outcomes should contribute to the fingerprint.

~~~text
normalized_command = validate_and_normalize(raw_parameters)

request_fingerprint = hash(
    service_id,
    plan_id,
    operation_type,
    canonical_json(normalized_command)
)
~~~

Do not include secret values in fingerprints that might be logged or observed. If credentials must be distinguished, use an HMAC with a securely managed key or a dedicated digest, and never expose the digest in responses.

When the same ID is resent with an identical fingerprint, the broker can return the stored operation/result. If the fingerprint differs, the broker must return a conflict per API rules. Never ignore an unknown field on the first attempt and silently accept it on a retry if doing so alters request semantics.

## 13. Safety when processing input data

Parameters may include resource names, query strings, paths, or values forwarded to backend APIs. Prevent the following flaws:

- **Injection:** never concatenate parameter strings directly into SQL, shell commands, or uncontrolled manifests. Use prepared statements, typed APIs, and contextual escaping.
- **Mass assignment:** never map JSON directly onto persistence entities or configuration objects containing administrative fields. Use DTO/command allowlists.
- **Prototype/property abuse:** in Java systems, avoid binding external data into arbitrary objects; map only into controlled data types.
- **Resource exhaustion:** limit body size, JSON depth, array element count, string length, and validation runtime.
- **Secret leakage:** never log passwords, tokens, private keys, or sensitive parameters.
- **Path/URL abuse:** if a field selects a file, endpoint, or resource path, enforce an allowlist and validate destinations.
- **Cross-tenant reference:** never trust network IDs, storage classes, secrets, or project IDs sent by callers without verifying they belong to the tenant.

Schema validation is necessary but not sufficient. A value may match the expected type and pattern yet still be disallowed for the current tenant or target. Enforce authorization, entitlement, quotas, and backend capabilities after structural validation.

## 14. Schema versioning and backward compatibility

Parameter contracts can evolve over time. If a broker changes fields, types, or semantics without version management, older clients may send requests that are no longer valid.

Key principles:

1. Keep field names and semantics stable whenever possible.
2. When adding a new field, clearly define which default older clients receive when they omit it.
3. When deprecating a field, provide a deprecation window and telemetry to see whether clients still use it.
4. Never reuse an old field name for a different meaning.
5. Version schemas or profiles if changes affect existing instances.
6. Keep validators compatible with older requests within committed support windows.
7. Reject unknown fields per published policy; avoid unexpected behavior shifts across deployments.

If a broker has multiple plans, each plan may have its own schema. Ensure the catalog returns the matching schema per plan and the server validator uses the exact same version. For updates, the schema must accurately reflect mutable fields rather than copying the create schema.

## 15. Monitoring and auditing validation

Validation should yield useful operational insights without exposing input data.

Metrics to track:

- Rejected request count by error category.
- Unsupported field counts by allowlisted field name for statistics.
- Validation failure rates by service, plan, and operation.
- Validation latency and payload size.
- Post-validation backend error rates.
- Retry counts with matching or mismatching fingerprints.

Audits can record normalized platform/tenant ID, instance ID, operation ID, plan ID, schema version, error category, and timestamp. Do not store full raw parameters if they may contain sensitive information. If investigation is required, retain a sanitized version or secure reference per retention policy.

Metric data must avoid high cardinality. Never use arbitrary user-supplied values as metric labels. Unsupported field names can be bucketed or capped in cardinality.

## 16. Testing normalization and rejecting unknown fields

Test suites must verify both accepted values and data that must be rejected.

| Case | Input | Expected outcome |
|---|---|---|
| Valid parameters | Object with schema-compliant fields | Produces normalized command |
| Top-level unknown field | `backkup_retention_days` | Rejected and field identified |
| Nested unknown field | `backup.send_credentials_to` | Rejected recursively |
| Wrong type | `storage_gb: "150"` | Rejected if schema requires integer |
| Out of range | `storage_gb: 1000` | Rejected per plan limit |
| Invalid null | `database_name: null` | Required field rejected |
| Missing field | `database_name` omitted | Rejected, or default applied if contract permits |
| Invalid enum | `access_mode: "superuser"` | Rejected as unpublished value |
| Oversized string | Database name exceeds max length | Rejected before calling backend |
| Unicode equivalence | Two encodings of the same name after canonicalization | Consistent uniqueness result |
| Duplicate JSON keys | Same key appears twice | Parser rejects |
| Too deep/large object | Payload exceeds bounds | Controlled rejection |
| Disallowed update field | Sending `database_name` in update | Rejected per update schema |
| Equivalent retry | Different key order with identical normalized command | Stable fingerprint |
| Conflicting retry | Same ID with different normalized command | Conflict detected |
| Unauthorized tenant | Schema-valid value exceeding entitlement | Authorization/policy rejection |

Alongside unit tests for each validator, write integration tests verifying that invalid requests never call the backend and never create provisioning operations. For asynchronous requests, enqueue only after validation and policy checks finish, and persist the normalized command so workers do not re-interpret raw JSON.

## 17. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Ignoring all unknown fields | Typos become false-success requests | Allowlist and reject unknown fields |
| Checking only top-level fields | Unknown fields inside child objects slip through | Recursive validation |
| Using automatic type coercion | Mismatched types are silently altered | Strict type validation |
| Conflating null with missing fields | Updates may accidentally delete or reset settings | Define separate semantics |
| Trimming/lowercasing all strings | Corrupts passwords or case-sensitive identifiers | Normalize per field |
| Mapping JSON directly to entities | Callers can overwrite internal fields | DTO/command allowlist |
| Relying solely on published schemas | Direct client calls can bypass schemas | Server-side validation |
| Validating without checking quotas | Syntactically valid requests still exceed entitlements | Policy and quota checks |
| Fingerprinting raw JSON | Equivalent requests are treated as distinct | Canonicalize before hashing |
| Worker re-parsing raw request | Result diverges from accepted data | Persist normalized command |
| Logging parameters | May leak secrets and customer data | Redaction and minimal auditing |

## 18. Principles to remember

Parameter normalization ensures the broker interprets requests consistently. Rejecting unsupported fields helps consumers catch errors early and prevents unapproved configurations from reaching infrastructure.

When implementing in Spring Cloud Service Broker, keep these steps clear:

- Define schemas per service, plan, and operation.
- Parse JSON strictly, bounding payload size and structure.
- Reject unknown fields at every object level per published policy.
- Distinguish missing fields, null, and default values.
- Validate types, value ranges, enums, and cross-field relationships.
- Normalize each field according to its specific semantics.
- Verify entitlements, quotas, and backend capabilities.
- Convert valid data into strongly typed commands and persist them for async operations.
- Compute fingerprints on normalized data to support idempotency.
- Return structured errors without leaking secrets or infrastructure details.

With this approach, parameters become a controlled contract between the platform, broker, and backend. Users clearly see which fields are supported; the broker rejects invalid requests before creating resources; and retries and async workers continue processing the exact same validated configuration.
