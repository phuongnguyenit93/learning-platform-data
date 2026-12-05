# Validating parameters at the broker instead of relying only on platform checks

In the Open Service Broker API (OSB API), the platform sends configuration parameters to the service broker when requesting provisioning, updating, or binding. The platform may display forms, check data types, and constrain values before sending requests. However, the broker must still validate all received data itself before creating resources, altering configuration, or issuing credentials.

The platform is an external client outside the broker's trust boundary. Requests may come from a different platform, a different CLI version, an internal admin tool, or a client calling the API directly. Therefore, UI-level checks only improve user experience; they do not protect provider resources. The broker must treat input data as untrusted and revalidate it against the service offering, plan, instance state, policies, and caller permissions.

This lesson belongs to the **SPRING_CLOUD_SERVICE_BROKER** module. It focuses on how to build broker-side validation when implementing the OSB API with Spring Cloud Open Service Broker: defining parameter contracts, validating types and value ranges, checking business rules, returning protocol-compliant errors, protecting secrets, and testing invalid cases.

## 1. Why must the broker perform its own validation?

Suppose the catalog publishes a PostgreSQL plan with a storage limit of 10 to 500 GB. The platform may render a storage input field and block users from entering 20,000 GB. Yet an HTTP request can still be sent manually with an out-of-range value. If the broker trusts the platform's validation results, the provider might provision an oversized resource, exceed quotas, or incur unauthorized costs.

Many factors can cause invalid data to reach the broker:

- A client does not use the marketplace UI or calls OSB API endpoints directly.
- The platform and broker deploy different schema versions.
- A user modifies the request after the UI has validated it.
- Data is altered by a script, automation, or intermediate integration.
- Parameters are syntactically valid but violate plan policies or instance state.
- A caller sends extra out-of-contract fields to exploit handling bugs or pass unauthorized data.
- An older request is replayed after policies or resource states have changed.

For these reasons, the broker needs an independent validation boundary. The proper processing flow is: receive the request, authenticate identity and permissions, check structure, validate parameters against the contract, check business rules and state, and only then call the provider or enqueue the job.

~~~mermaid
flowchart TD
    A["Platform sends OSB request"] --> B["Broker authenticates caller and permissions"]
    B --> C{"Structurally valid request?"}
    C -->|"No"| E["Return OSB API error"]
    C -->|"Yes"| D["Validate parameters against schema and types"]
    D --> F{"Valid parameters?"}
    F -->|"No"| E
    F -->|"Yes"| G["Check plan, quota, state, and policies"]
    G --> H{"Allowed to proceed?"}
    H -->|"No"| E
    H -->|"Yes"| I["Record operation / state"]
    I --> J["Call provider or enqueue job"]
~~~

Validation must happen before any side effects. If the broker creates a database first and only then discovers the database name is invalid, recovery becomes complex and may leave orphaned resources behind.

## 2. Types of parameters in the OSB API

Not all data in a request shares the same semantics. Distinguish user-submitted configuration parameters from platform-supplied identifiers and context.

| Data group | Examples | How the broker handles it |
|---|---|---|
| Service instance parameters | database name, storage size, region, backup | Validate against service/plan schema and policies |
| Update parameters | new storage size, retention, mutable configuration | Check updatability, limits, and current state |
| Binding parameters | consumer name, access permissions, requested scope or role | Validate against binding contract and consumer permissions |
| OSB identifiers | service_id, plan_id, instance_id, binding_id | Look up from catalog and lifecycle data; do not treat as arbitrary configuration data |
| Platform context | organization_guid, space_guid, context, app_guid | Authenticate source and verify permissions; do not use as standalone authorization proof |
| Internal data | provider resource ID, operation ID, persisted state | Managed by the broker itself; never allow callers to overwrite directly |

In the OSB API, the **parameters** field is typically a JSON object containing service-broker-specific parameters. Its exact structure depends on the offering, plan, and operation. A parameter may be valid during provisioning yet forbidden from changing during updates. Binding parameters also have their own contract and should not share a single allowlist with provisioning parameters.

Fields like **service_id** and **plan_id** do not replace authorization checks. Having a real plan ID in a request does not mean the caller is allowed to use that plan in the calling organization or tenant. The broker must look up the plan and check permissions against its own trusted data.

## 3. Catalog schemas help platforms, but do not replace broker validation

The OSB API allows brokers to publish parameter schemas in the catalog so platforms can build forms and assist with pre-flight checks before sending requests. Schemas can describe data types, required fields, value ranges, and object structures.

Illustrative JSON schema example for service instance creation parameters:

~~~json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "additionalProperties": false,
          "required": ["databaseName", "storageGb"],
          "properties": {
            "databaseName": {
              "type": "string",
              "minLength": 3,
              "maxLength": 63,
              "pattern": "^[a-z][a-z0-9_]*$"
            },
            "storageGb": {
              "type": "integer",
              "minimum": 10,
              "maximum": 500
            },
            "region": {
              "type": "string",
              "enum": ["ap-southeast-1", "ap-southeast-2"]
            },
            "backupEnabled": {
              "type": "boolean",
              "default": false
            }
          }
        }
      }
    }
  }
}
~~~

Schemas can inform the platform that database name must be a string, storage is an integer, and region must be selected from an allowed list. However, the broker must never assume every client has read the schema or enforced it accurately.

Several rules also depend on runtime state at request time:

- Remaining quota of the organization or tenant.
- Storage limits specific to the selected plan.
- Regions permitted for the account or deployment location.
- Current resource availability at the provider.
- Service instance state and immutable attributes.
- Caller permissions on the service instance or application.

These rules cannot be guaranteed solely by static schemas in the catalog. The broker must revalidate them on the server while handling the request.

## 4. Designing multi-layered validation

A maintainable validation layer should separate checks into clear, purposeful layers. Do not cram all logic into the controller or invoke the provider before validation finishes.

| Validation layer | Question to answer | Example |
|---|---|---|
| Request structure | Is the body a valid object with required fields? | parameters must be a JSON object |
| Allowlist | Are there any out-of-contract fields? | Reject adminMode or providerEndpoint |
| Data types | Do values match expected types? | storageGb must be an integer, backupEnabled must be a boolean |
| Field constraints | Are values within allowed bounds? | databaseName matches pattern, storageGb within range |
| Cross-field constraints | Are values valid in combination? | When backupEnabled=true, retention must be provided |
| Plan rules | Do values fit the selected plan? | Small plan cannot request 500 GB |
| State rules | Is the operation allowed in the current state? | Do not update an instance that is deprovisioning |
| Permissions and quotas | Does the caller have permission and remaining quota? | Organization has not exceeded database quota |
| Provider checks | Does the provider support the selection? | Region is available, engine version is supported |

This can be implemented in sequence:

1. Authenticate the request and caller identity.
2. Verify that service ID, plan ID, and instance ID exist and belong to the right scope.
3. Validate structure, allowed fields, data types, and values.
4. Load plan policies and current quotas from trusted data sources.
5. Check cross-field rules, state, and permissions.
6. Construct a normalized validated-parameters object.
7. Only then record the operation and call the provider.

The validated object should be a dedicated type. Provider integration layers accept this type rather than receiving the raw request Map directly. This organization reduces the risk of a code path skipping validation and passing untrusted data to the provider.

## 5. Validating allowlists, data types, and value ranges

Suppose a broker provides PostgreSQL with the following provisioning parameters:

| Parameter | Required | Type | Rules |
|---|---|---|---|
| databaseName | Yes | String | 3–63 characters, starts with a lowercase letter, contains only lowercase letters, digits, and underscores |
| storageGb | Yes | Integer | From 10 up to the plan limit |
| region | Yes | String | Must be among regions permitted by the plan and account |
| backupEnabled | No | Boolean | Defaults to false if omitted |
| backupRetentionDays | Conditional | Integer | Required when backupEnabled=true, from 7 to 35 days |

The broker should reject unknown fields. For example, a request containing **providerAdminPassword** or **skipQuotaCheck** must not be silently accepted. Ignoring unknown fields can mislead clients into thinking the broker applied them when it did not understand them; forwarding the entire object to the provider could let callers accidentally or maliciously control internal properties.

Actual data types must be checked rather than relying on loose automatic coercion. A string `"500"` should not be silently interpreted as the number `500` if the contract specifies `storageGb` as an integer. Likewise, the string `"false"` is not boolean `false`. Permissive coercion can cause inconsistent behavior across different clients.

### Broker-side validator example

The following snippet illustrates a validator decoupled from the HTTP controller and provider. It accepts a Map from the request, checks the allowlist, data types, and value ranges against plan policies, and returns a normalized record.

~~~java
import java.util.ArrayList;
import java.util.Map;
import java.util.Set;

public record ProvisionParameters(
        String databaseName,
        int storageGb,
        String region,
        boolean backupEnabled,
        Integer backupRetentionDays
) {
}

public record PlanLimits(
        int minStorageGb,
        int maxStorageGb,
        Set<String> allowedRegions
) {
}

public final class InvalidParametersException extends RuntimeException {
    private final java.util.List<String> violations;

    public InvalidParametersException(java.util.List<String> violations) {
        super("Provision parameters are invalid");
        this.violations = java.util.List.copyOf(violations);
    }

    public java.util.List<String> getViolations() {
        return violations;
    }
}

public final class ProvisionParameterValidator {

    private static final Set<String> ALLOWED_KEYS = Set.of(
            "databaseName",
            "storageGb",
            "region",
            "backupEnabled",
            "backupRetentionDays"
    );

    public ProvisionParameters validate(
            Map<String, Object> input,
            PlanLimits limits) {

        Map<String, Object> parameters =
                input == null ? Map.of() : input;

        var violations = new ArrayList<String>();

        parameters.keySet().stream()
                .filter(key -> !ALLOWED_KEYS.contains(key))
                .forEach(key -> violations.add(
                        "Unknown parameter: " + key));

        String databaseName = readString(
                parameters, "databaseName", true, violations);
        Integer storageGb = readInteger(
                parameters, "storageGb", true, violations);
        String region = readString(
                parameters, "region", true, violations);
        Boolean backupEnabled = readBoolean(
                parameters, "backupEnabled", false, violations);
        Integer retentionDays = readInteger(
                parameters, "backupRetentionDays", false, violations);

        if (databaseName != null
                && !databaseName.matches("^[a-z][a-z0-9_]{2,62}$")) {
            violations.add(
                    "databaseName must be 3-63 lowercase letters, digits or underscores");
        }

        if (storageGb != null
                && (storageGb < limits.minStorageGb()
                || storageGb > limits.maxStorageGb())) {
            violations.add(
                    "storageGb is outside the selected plan limits");
        }

        if (region != null && !limits.allowedRegions().contains(region)) {
            violations.add("region is not allowed for the selected plan");
        }

        boolean useBackup = Boolean.TRUE.equals(backupEnabled);

        if (useBackup && retentionDays == null) {
            violations.add(
                    "backupRetentionDays is required when backupEnabled is true");
        }

        if (useBackup && retentionDays != null
                && (retentionDays < 7 || retentionDays > 35)) {
            violations.add("backupRetentionDays must be between 7 and 35");
        }

        if (!useBackup && retentionDays != null) {
            violations.add(
                    "backupRetentionDays is only valid when backupEnabled is true");
        }

        if (!violations.isEmpty()) {
            throw new InvalidParametersException(violations);
        }

        return new ProvisionParameters(
                databaseName,
                storageGb,
                region,
                useBackup,
                retentionDays
        );
    }

    private static String readString(
            Map<String, Object> parameters,
            String key,
            boolean required,
            java.util.List<String> violations) {

        Object value = parameters.get(key);

        if (value == null) {
            if (required) {
                violations.add(key + " is required");
            }
            return null;
        }

        if (!(value instanceof String text)) {
            violations.add(key + " must be a string");
            return null;
        }

        if (text.isBlank()) {
            violations.add(key + " must not be blank");
            return null;
        }

        return text;
    }

    private static Integer readInteger(
            Map<String, Object> parameters,
            String key,
            boolean required,
            java.util.List<String> violations) {

        Object value = parameters.get(key);

        if (value == null) {
            if (required) {
                violations.add(key + " is required");
            }
            return null;
        }

        if (!(value instanceof Number number)) {
            violations.add(key + " must be an integer");
            return null;
        }

        long parsed = number.longValue();

        if (number.doubleValue() != parsed
                || parsed < Integer.MIN_VALUE
                || parsed > Integer.MAX_VALUE) {
            violations.add(key + " must be an integer in range");
            return null;
        }

        return (int) parsed;
    }

    private static Boolean readBoolean(
            Map<String, Object> parameters,
            String key,
            boolean defaultValue,
            java.util.List<String> violations) {

        Object value = parameters.get(key);

        if (value == null) {
            return defaultValue;
        }

        if (!(value instanceof Boolean flag)) {
            violations.add(key + " must be a boolean");
            return null;
        }

        return flag;
    }
}
~~~

This example illustrates input checking; in a real application, add request length limits, explicit JSON null handling, string normalization per policy, and loading plan policies from a trusted data source. If you need to distinguish an omitted field from a field explicitly sent as null, check **containsKey()** instead of relying solely on **get()**.

The key point is that the validator returns **ProvisionParameters**. The provisioning layer should accept this record, never the raw Map again. That ensures the provider adapter can only consume values that have been validated and normalized.

## 6. Validating by plan and caller context

A generic schema only describes static bounds. Actual limits may vary by plan, tenant, organization, or deployment environment.

For example, two plans may both start at 10 GB of storage yet have different maximum limits:

| Plan | Minimum storage | Maximum storage | Allowed regions |
|---|---:|---:|---|
| small | 10 GB | 100 GB | ap-southeast-1 |
| standard | 10 GB | 500 GB | ap-southeast-1, ap-southeast-2 |
| enterprise | 10 GB | 2,000 GB | Per contract and deployment zone |

Upon receiving a request, the broker must look up the plan using the validated **service_id** and **plan_id**. Never accept client-submitted maximum limits as a trusted source. The **PlanLimits** object in the validator example must be constructed from broker-side plan configuration or an authenticated policy system.

Similarly, the platform may send **organization_guid**, **space_guid**, **app_guid**, or **context**. Those values are useful for identifying the location and subject using the service, but the broker still needs to verify their relationship with the authenticated caller. Never trust an organization ID merely because it appears in the JSON body.

For example, a user in organization A tries to submit organization B's organization_guid to provision a database against B's quota. If the broker only checks whether the ID exists without checking whether the caller has permission on that organization, that is a Broken Object Level Authorization (BOLA/IDOR) vulnerability. Identity authentication and authorization checks must be enforced on the broker side or at a trusted gateway layer.

## 7. Integrating validation into the ServiceInstanceService flow

In Spring Cloud Open Service Broker, **ServiceInstanceService** handles service instance lifecycle operations. Validation must be invoked before the business layer calls the provider.

The provisioning flow can be structured as follows:

~~~mermaid
sequenceDiagram
    participant P as Platform
    participant C as SCOSB Controller
    participant S as ServiceInstanceService
    participant V as ParameterValidator
    participant R as Plan/Quota Repository
    participant Q as Operation Store
    participant H as Provider

    P->>C: PUT /v2/service_instances/{instance_id}
    C->>S: Create request + parameters
    S->>R: Load service, plan, quota and policy
    R-->>S: Trusted plan policy
    S->>V: Validate raw parameters
    alt Validation fails
        V-->>S: Validation violations
        S-->>C: OSB invalid-parameters error
        C-->>P: Error response
    else Validation passes
        V-->>S: ProvisionParameters
        S->>Q: Persist operation and validated input
        S->>H: Provision with validated input
        H-->>S: Provider result / operation
        S-->>C: OSB response
        C-->>P: Success or accepted response
    end
~~~

Pseudocode for the business layer:

~~~java
public Mono<ProvisionResult> provision(
        String instanceId,
        String serviceId,
        String planId,
        Map<String, Object> rawParameters,
        AuthenticatedCaller caller) {

    return policyRepository.load(serviceId, planId, caller)
            .switchIfEmpty(Mono.error(
                    new PlanNotAvailableException()))
            .map(policy -> validator.validate(
                    rawParameters, policy.planLimits()))
            .flatMap(validated -> quotaService.checkProvision(
                    caller, serviceId, planId, validated))
            .flatMap(validated -> operationService.startProvision(
                    instanceId, serviceId, planId, validated, caller));
}
~~~

This pseudocode only illustrates the order of responsibilities; concrete request, response, and exception types must match the SCOSB version in use. Do not let the provider be called inside **map()** or before the quota check step. If any validation fails, the flow must terminate before recording or creating resources.

For large payloads or multi-step checks, separate components such as **ParameterValidator**, **PlanPolicyRepository**, **QuotaService**, and **AuthorizationService**. Each component owns one category of rules and can be tested independently.

## 8. Validating parameters in update and binding

Provisioning rules cannot be applied verbatim to every operation. Each endpoint has distinct semantics.

### Update service instance

Updates typically allow changing only a subset of configuration. For instance, a broker may allow increasing storage while disallowing changing the engine or region after the database has been created.

| Parameter | Provision | Update | Reason |
|---|---|---|---|
| databaseName | Set at creation | Immutable | Identifier of an already-provisioned provider resource |
| storageGb | Allowed within plan limits | Can increase per policy | May require migration or storage expansion |
| region | Chosen at creation | Usually immutable | Cross-region migration is a separate operation |
| backupEnabled | Chosen at creation | Can be toggled on/off | Depends on provider capabilities |
| backupRetentionDays | Chosen at creation if backup enabled | Can change within limits | Must verify relationship with backupEnabled |

During an update, the broker must read the current state and compare it with new values. Checking each field in isolation is insufficient. For example, sending storageGb=50 may be valid under the plan yet invalid if the instance is currently **DELETING**, or if the provider prohibits shrinking storage from 100 GB down to 50 GB.

For updates carrying previous values, do not rely on client-declared values to determine actual state. The broker should fetch authoritative state from its own data store and from the provider when necessary.

### Binding service instance

Binding parameters are used to grant access for a consumer. Examples include role names, accessible databases/schemas, or scopes. The broker must verify:

- The offering publishes **bindable=true** and the broker supports binding.
- The service instance exists and is in a bindable state.
- The caller has permission to bind that instance.
- The consumer or app context is authenticated per the platform.
- Parameters only request permissions permitted by the plan and policy.
- Each binding has its own identifier and can be revoked independently.

Do not allow clients to pass provider administrative usernames/passwords directly and store them as binding credentials. The broker should generate dedicated least-privilege credentials via the provider, persist the binding ID mapping, and return only necessary details to the consumer in the binding response.

## 9. Standardizing validation errors per the OSB API

When validation fails, the broker must return errors conforming to the OSB API contract and the exception mapping mechanism of the Spring Cloud Open Service Broker version in use. Avoid letting parameter errors turn into generic HTTP 500 errors, as the platform will struggle to distinguish invalid requests from transient internal failures.

An error response should include a description clear enough for the client to fix the request without exposing sensitive information:

~~~json
{
  "description": "Invalid service instance parameters: storageGb is outside the selected plan limits"
}
~~~

The message above is only an example of descriptive text. Status codes and exception types must adhere to the OSB API version, the operation being handled, and the mapping supported by SCOSB. Use dedicated parameter-error exceptions if provided by the framework version; if using internal exceptions, implement a clean translation layer to the corresponding OSB API responses.

Distinguish error categories:

| Error category | Example | Handling |
|---|---|---|
| Malformed request | parameters is a string instead of an object | Return an invalid-request error |
| Invalid parameters | storageGb exceeds plan limits | Return a validation error naming the field |
| Service/plan unavailable | Plan no longer accepts new provisions | Return an error matching the offering/plan status |
| Insufficient permissions | Caller lacks rights on the organization or instance | Return an authorization error; avoid leaking other tenants' resources |
| Quota exceeded | Organization has exhausted quota | Return an actionable business error |
| Transient provider failure | Provider times out after validation succeeds | Handle via error/retry mechanisms; do not misreport as invalid parameters |
| Programming or internal data error | Null pointer, corrupted storage schema | Log internal error and return an appropriate server error |

Never return stack traces, SQL, internal hostnames, access tokens, passwords, or request payloads containing secrets in responses. You may return a list of invalid fields and non-sensitive internal error codes, while logging a correlation ID for operations troubleshooting.

Example internal error structure:

~~~java
public record ParameterViolation(
        String field,
        String code,
        String message
) {
}
~~~

Client-facing messages should be standardized. For example, `"storageGb exceeds the maximum allowed by the selected plan"` is more useful than a generic `"invalid input"`, while still avoiding exposing confidential quota values or another tenant's details in the response.

## 10. Validation with asynchronous operations and idempotency

Provisioning or updating can take a long time. Even when the broker returns an asynchronous response and processes the provider in the background, input validation must still happen before enqueueing the operation.

Suggested workflow:

1. Receive the request and authenticate the caller.
2. Validate schema, allowlist, types, value ranges, plan, quota, and permissions.
3. Normalize parameters into an immutable object.
4. Create an operation record in its initial state and store the validated parameters or a secure reference.
5. Enqueue the job for a worker.
6. The worker reads the operation, checks state, and executes against the provider.
7. If policies can change between enqueueing and execution, re-verify required preconditions before side effects.

Do not store raw requests containing secrets in unprotected logs or queues. If an operation must retain sensitive parameters for the worker, encrypt them at rest, restrict read access, and purge them according to retention policies.

Idempotency also ties directly into validation. When the platform resends the same instance ID after a timeout, the broker must recognize the duplicate request and compare it with the existing operation or resource. Never skip validation simply because the instance ID already exists, nor create a new operation if the request is actually a retry of a previously recorded operation.

You can compute a fingerprint from normalized data along with service ID, plan ID, and operation type to detect duplicate requests. A fingerprint does not replace authorization and should not include secrets in a way that could leak information via logs.

## 11. Parameter data security

Parameters may contain resource names, configuration options, tenant data, or secrets. The broker must apply these principles:

- **Field allowlisting:** accept only keys defined in the operation's contract.
- **Size limits:** cap body size, string lengths, array item counts, and JSON depth to prevent memory exhaustion.
- **Injection prevention:** pass values via parameterized queries or typed API clients; never concatenate input strings into SQL, shell commands, or arbitrary URLs.
- **Secret protection:** never log passwords, tokens, private keys, or raw parameter maps containing secrets.
- **URL/endpoint control:** do not let clients specify arbitrary provider endpoints; if an endpoint is needed, select it from broker-managed configuration to prevent SSRF.
- **Tenant authorization:** verify the caller is authorized to act on the referenced organization, space, app, and instance.
- **Resource limits:** check quotas and plan bounds before calling the provider.
- **Auditing:** record who requested the operation, resource ID, validation outcome, and correlation ID; scrub sensitive values from audit logs.

Do not dump full parameters into logs just for debugging convenience. You may log field names, validation error codes, operation IDs, and service/plan IDs if those values are non-sensitive. If values must be retained for investigation, apply masking and access control.

## 12. Testing broker-side validation

Validation should be tested across multiple layers. Unit tests verify pure rules; service tests verify the call order of repositories, quotas, and providers; HTTP integration tests verify OSB API responses.

Example unit tests for the validator:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class ProvisionParameterValidatorTest {

    private final ProvisionParameterValidator validator =
            new ProvisionParameterValidator();

    private final PlanLimits limits = new PlanLimits(
            10,
            500,
            Set.of("ap-southeast-1", "ap-southeast-2")
    );

    @Test
    void acceptsValidParameters() {
        var result = validator.validate(Map.of(
                "databaseName", "orders_db",
                "storageGb", 100,
                "region", "ap-southeast-1",
                "backupEnabled", true,
                "backupRetentionDays", 14
        ), limits);

        assertThat(result.storageGb()).isEqualTo(100);
        assertThat(result.backupEnabled()).isTrue();
        assertThat(result.backupRetentionDays()).isEqualTo(14);
    }

    @Test
    void rejectsUnknownParameter() {
        assertThatThrownBy(() -> validator.validate(Map.of(
                "databaseName", "orders_db",
                "storageGb", 100,
                "region", "ap-southeast-1",
                "adminMode", true
        ), limits))
                .isInstanceOf(InvalidParametersException.class)
                .hasMessageContaining("Provision parameters are invalid");
    }

    @Test
    void rejectsStorageOutsidePlanLimit() {
        assertThatThrownBy(() -> validator.validate(Map.of(
                "databaseName", "orders_db",
                "storageGb", 900,
                "region", "ap-southeast-1"
        ), limits))
                .isInstanceOf(InvalidParametersException.class);
    }
}
~~~

These tests illustrate three basic cases. A comprehensive test suite should also include:

| Scenario | Expected outcome |
|---|---|
| Missing databaseName | Validation fails before provider |
| databaseName fails pattern or exceeds max length | Request rejected |
| storageGb is string `"100"` | Rejected due to wrong type |
| storageGb below min or above max | Rejected per plan policy |
| region not allowed by plan | Request rejected |
| backupEnabled is string `"true"` | Rejected due to wrong boolean type |
| backupEnabled=true with missing retention | Request rejected |
| Key outside allowlist present | Request rejected and key never forwarded to provider |
| Caller sends unauthorized organization_guid | Authorization rejected |
| Quota exhausted | Rejected before side effects |
| Instance is DELETING when update arrives | Rejected per state machine |
| Provider times out after validation | Return appropriate provider error; do not label as validation failure |
| Retry request with same instance ID | Recognize existing operation; do not create duplicate resources |
| Error response | Contains no credentials, stack traces, or sensitive content |

One critical integration test is sending an HTTP request directly to the OSB endpoint with invalid parameters, bypassing the platform UI. Verify that the broker returns a contract-compliant error response, does not invoke the provider, and does not record a successful operation. This test proves validation genuinely lives on the broker side.

## 13. Practical checklist when adding a new parameter

When adding a parameter, such as **backupRetentionDays**, do not simply add a field to a platform form. Update the entire contract and processing pipeline:

1. Determine whether the parameter belongs to provision, update, or binding.
2. Specify JSON type, required/optional status, default, and value range.
3. Update the catalog schema so platforms can render the right form.
4. Add broker-side validation, including cross-field and plan rules.
5. Add the field to the validated parameter model.
6. Pass only validated values to the provider adapter.
7. Update update handling and persist actual configuration if needed.
8. Add unit tests, service tests, and HTTP contract tests.
9. Verify logs, audits, and error responses do not leak data.
10. Review backward compatibility with platforms and previously issued requests.

If a new parameter alters the semantics of a plan, consider versioning the schema or introducing a new plan. Do not silently change an existing optional parameter into a required one before platforms and older automation are updated.

## Conclusion

The platform can help users enter valid parameters, but the broker decides whether a request is allowed to create or modify resources. Always revalidate structure, allowlists, data types, value ranges, cross-field rules, plans, quotas, permissions, and state before any side effect. In Spring Cloud Open Service Broker, separate validators from controllers and providers, convert raw inputs into validated parameter types, map errors per the OSB API, and test broker endpoints directly. This approach keeps the service broker resilient against invalid or forged requests, maintains data consistency, and prevents out-of-policy resource creation.

## References

- [Open Service Broker API Specification](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md) — request structure, parameters, and catalog schemas.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — service interfaces, request models, and error handling mechanisms.
- [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/) — validation standard for objects and constraints.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — allowlists, data types, value ranges, and server-side validation.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/) — object-level authorization, input controls, and API resource limits.
