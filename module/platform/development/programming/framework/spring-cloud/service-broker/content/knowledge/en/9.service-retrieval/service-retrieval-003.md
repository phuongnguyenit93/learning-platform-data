# Retrieving Current Configuration and Disclosable Parameters

A service broker does not only create and modify resources; on some platforms, it must also allow querying back information about an existing service instance. This capability helps the platform synchronize state, display the active configuration, and support operations. However, the data a broker stores to manage resources is typically far richer than what is permitted to be returned externally. A configuration may contain passwords, tokens, access keys, internal addresses, or tenant information that callers must not view.

With the SPRING_CLOUD_SERVICE_BROKER module, three responsibilities must be separated: persisting the instance's actual configuration, determining whether the caller is authorized to retrieve that instance, and selecting the fields permitted to be disclosed under the OSB contract. The retrieval endpoint only returns validated and filtered data; it must not return the raw persistence object or all parameters received during provisioning.

## 1. Retrieving a Service Instance in the Open Service Broker API

The OSB API provides the Retrieve a Service Instance operation so the platform can query information about a provisioned instance. The endpoint typically has the form:

    GET /v2/service_instances/{instance_id}?service_id={service_id}&plan_id={plan_id}
    X-Broker-API-Version: 2.17
    Authorization: Basic ...

instance_id identifies the instance in the path; service_id and plan_id are sent in the query string according to the endpoint contract. The broker should cross-check these values against the stored instance record. Do not simply trust query parameters, because callers may send IDs that do not match the actual instance.

Instance retrievability is advertised in the service definition via the instances_retrievable capability. In the Java builder of Spring Cloud Open Service Broker, the API is typically represented by the instancesRetrievable(true) method. When this capability is enabled, the broker commits to supporting the retrieval operation according to the active OSB and framework versions.

Example service definition declaration:

    ServiceDefinition service = ServiceDefinition.builder()
            .id("postgres-service-id")
            .name("postgresql-database")
            .description("PostgreSQL database service")
            .bindable(true)
            .instancesRetrievable(true)
            .plans(plans)
            .build();

Method names and models must be verified against the Spring Cloud Open Service Broker version in the application. The capability should only be enabled when the broker can return reliable, contract-compliant retrieval results. If the broker does not support retrieval, do not advertise this capability as if the endpoint were ready.

## 2. Distinguishing Retrieval from Other Read Operations

Several operations may return data about the same instance, yet their purposes and contracts differ:

| Operation | Question Answered | Appropriate Data |
|---|---|---|
| Retrieve service instance | How is the instance currently configured? | Service ID, plan ID, and disclosable configuration attributes |
| Last operation | Which step is the latest provision/update/deprovision at? | Operation state, progress description, or normalized error |
| Retrieve service binding | What details was the binding created with? | Binding information per capability and security policy |
| Internal state lookup | What data does the broker need for orchestration? | Full required internal state, exclusively for authorized components |

GET service instance does not replace last operation. If an update operation is running asynchronously, the retrieval endpoint should reflect the configuration confirmed as active under the broker's state model. The last operation endpoint returns the progress of the running request. Never take an unapplied target configuration and present it as the current configuration.

## 3. Distinguishing Requested, Desired, and Actual Configuration

During a service instance's lifecycle, three versions of configuration may exist:

- **Requested configuration:** the values sent by the platform in a provision or update request.
- **Desired configuration:** the configuration accepted by the broker and currently being applied.
- **Observed/current configuration:** the configuration confirmed by the backend to be in effect.

These three states are not always identical. For example, an instance is running with 100 GB storage. A user submits an update to 200 GB; the broker accepts the operation while the backend is still expanding the volume. During this window, the desired configuration is 200 GB, while the observed/current configuration may still be 100 GB.

The persistence model can store separate fields:

| Field | Purpose |
|---|---|
| instanceId | Instance identifier per OSB |
| serviceId, planId | Confirmed service and plan |
| currentParameters | Actual applied and verified configuration |
| desiredParameters | Target configuration of an in-progress operation, if any |
| resourceReference | Backend resource reference |
| status | Instance lifecycle status |
| activeOperationId | Operation currently being processed |
| version | Record version for concurrent update control |
| updatedAt | Timestamp when state was last confirmed |

Not every system needs to store these exact fields. What matters is that retrieval knows which field represents the current configuration, which represents only the intended configuration, and which serves strictly internal orchestration.

## 4. Determining Which Parameters Are Disclosable

Parameters in a provision request can contain many kinds of data. Some fields describe configuration that can be returned to the platform; some fields are secrets or internal-only. The broker should classify fields when defining the schema.

Example for a PostgreSQL service:

| Parameter | Classification | Returnable via retrieval? | Reason |
|---|---|---:|---|
| engineVersion | Configuration | Yes, if policy permits | Useful to display database version |
| storageGb | Configuration | Yes | Describes provisioned capacity |
| backupEnabled | Configuration | Yes | Indicates whether feature is enabled |
| backupRetentionDays | Configuration | Yes, if permitted | Describes backup policy |
| region | Deployment metadata | Depends on policy | May reveal infrastructure location |
| connectionLimit | Configuration | Yes | Helps platform display limits |
| adminPassword | Secret | No | Can be used for admin login |
| accessToken | Secret | No | Authentication credential |
| privateKey | Secret | No | May grant resource access |
| internalEndpoint | Internal info | Policy-dependent, default no | May expose topology or private network |
| tenantInternalId | Internal data | No | Does not need to be disclosed to caller |

Do not infer that a field is safe merely because its name lacks the words password or secret. A URL may contain a token in its query string; a metadata object may embed credentials; an endpoint field may expose an internal network. Classification must be based on the semantics and data usage flow.

A disclosure policy should follow an allowlist principle: only fields explicitly marked as disclosable are included in the response. Do not use a naive denylist such as "strip keys named password" because secrets may have other names or be nested inside objects.

## 5. Building a Dedicated Public Configuration Model

Do not return persistence entities or raw Map<String, Object> directly from the database. Create a dedicated DTO for disclosable data:

    public record PublicInstanceConfiguration(
            String engineVersion,
            long storageGb,
            boolean backupEnabled,
            Integer backupRetentionDays,
            String region,
            Integer connectionLimit) {
    }

    public record ServiceInstanceRecord(
            String instanceId,
            String tenantId,
            String serviceId,
            String planId,
            Map<String, Object> currentParameters,
            Map<String, Object> desiredParameters,
            String status,
            String activeOperationId,
            long version) {
    }

ServiceInstanceRecord is an internal model; it contains tenant, desired parameters, operation, and version, so it must never be serialized directly into an OSB response. PublicInstanceConfiguration is the disclosable model produced after the mapper selects the proper fields and validates data types.

The mapper can be implemented explicitly:

    public final class PublicConfigurationMapper {

        public PublicInstanceConfiguration toPublic(
                Map<String, Object> current) {

            return new PublicInstanceConfiguration(
                    stringValue(current, "engineVersion"),
                    longValue(current, "storageGb"),
                    booleanValue(current, "backupEnabled"),
                    nullableIntegerValue(current, "backupRetentionDays"),
                    stringValue(current, "region"),
                    nullableIntegerValue(current, "connectionLimit"));
        }

        private String stringValue(Map<String, Object> values, String key) {
            Object value = values.get(key);
            return value instanceof String text ? text : null;
        }

        private long longValue(Map<String, Object> values, String key) {
            Object value = values.get(key);
            if (value instanceof Number number) {
                return number.longValue();
            }
            throw new IllegalStateException("Missing or invalid numeric field: " + key);
        }

        private boolean booleanValue(Map<String, Object> values, String key) {
            Object value = values.get(key);
            if (value instanceof Boolean flag) {
                return flag;
            }
            throw new IllegalStateException("Missing or invalid boolean field: " + key);
        }

        private Integer nullableIntegerValue(Map<String, Object> values, String key) {
            Object value = values.get(key);
            if (value == null) {
                return null;
            }
            if (value instanceof Number number) {
                return number.intValue();
            }
            throw new IllegalStateException("Invalid integer field: " + key);
        }
    }

This is an illustrative example of a typed allowlist. In a real system, define how to handle legacy or missing fields after schema upgrades. Do not silently return null for every parse failure, as that can mask corrupted persistence data. Distinguish optional fields from required fields and log internal data errors with safe error codes.

## 6. Retrieval Flow in Spring Cloud Open Service Broker

Spring Cloud Open Service Broker provides an extension point for applications to implement service instance retrieval. In common versions, this logic belongs to ServiceInstanceService and receives the corresponding request model, such as GetServiceInstanceRequest. The handler should translate the request into an internal retrieval command; the application service validates permissions and reads state; the mapper builds the response using the framework's model.

A processing flow:

1. Extract instance_id, service_id, and plan_id from the OSB request.
2. Authenticate the caller according to the broker's security mechanism.
3. Read the instance by ID from the repository.
4. Verify the instance exists and belongs to a tenant/organization the caller is permitted to access.
5. Cross-check service_id and plan_id in the request against the persisted record per OSB rules.
6. Select the confirmed currentParameters, not uncompleted desiredParameters.
7. Map to the public DTO using the allowlist.
8. Construct the retrieval response using the model of the active Spring Cloud Open Service Broker version.

Sequence diagram:

    Platform -> OSB Retrieval Handler: GET service_instances/{id}
    OSB Retrieval Handler -> Application Service: Retrieve command
    Application Service -> Access Policy: Check caller and tenant
    Access Policy --> Application Service: Access granted
    Application Service -> Instance Repository: Find instance by ID
    Instance Repository --> Application Service: Current instance state
    Application Service -> Application Service: Verify serviceId/planId
    Application Service -> Public Mapper: Select public fields
    Public Mapper --> Application Service: Public configuration
    Application Service --> OSB Retrieval Handler: Retrieval result
    OSB Retrieval Handler --> Platform: OSB response

Application-layer pseudocode example:

    public Mono<RetrievedInstance> retrieve(
            RetrieveInstanceCommand command) {

        return instanceRepository.findById(command.instanceId())
                .switchIfEmpty(Mono.error(new InstanceNotFoundException()))
                .flatMap(instance -> accessPolicy
                        .canRead(command.caller(), instance)
                        .filter(Boolean::booleanValue)
                        .switchIfEmpty(Mono.error(new AccessDeniedException()))
                        .thenReturn(instance))
                .flatMap(instance -> {
                    verifyRequestedIdentifiers(
                            command.serviceId(),
                            command.planId(),
                            instance);

                    PublicInstanceConfiguration configuration =
                            publicConfigurationMapper.toPublic(
                                    instance.currentParameters());

                    return Mono.just(new RetrievedInstance(
                            instance.serviceId(),
                            instance.planId(),
                            configuration,
                            instance.dashboardUrl()));
                });
    }

This is pseudocode illustrating responsibilities, not a mandatory framework API signature. Map RetrievedInstance to the actual response model of Spring Cloud Open Service Broker and the supported OSB version. If the framework already provides originating identity or tenant context in the request model, use that integration point instead of reading the HTTP request directly deep inside the application service.

## 7. Controlling Instance Retrieval Permissions

Knowing instance_id does not mean the caller is allowed to read the instance. The broker must verify the relationship among caller, tenant, and resource.

Checks typically required:

- The caller is authenticated and permitted to call the OSB endpoint.
- The tenant is determined from a trusted source, not taken from arbitrary query strings or parameters.
- The instance belongs to the tenant or scope the caller is authorized to manage.
- Service ID and plan ID in the request match the current record or are handled according to defined compatibility rules.
- The caller receives only fields appropriate for their role and access purpose.

If the broker supports multiple platforms or multiple caller types, policies may differ. For example, the platform managing the broker may be permitted to query operational state; a tenant application may only view a subset of public information. Do not reuse the same internal DTO for every caller type.

The case where an instance does not exist and the case where the caller lacks permission must also follow policies that prevent information leakage. In some systems, returning messages that clearly distinguish the two cases can enable probing instance IDs belonging to other tenants. The error mapper should follow the OSB contract and the broker's threat model to decide what information is disclosed.

## 8. Retrieving While an Operation Is in Progress

With asynchronous provisioning or updating, retrieval may occur before the backend finishes. The broker must clearly define which state counts as current:

| Situation | Configuration Considered Current | Where to Check Progress |
|---|---|---|
| Provision in progress, resource not ready | No complete active configuration yet; return only fields permitted by contract | Last operation |
| Provision succeeded | Configuration verified after provision | Retrieval |
| Update in progress | Pre-update configuration remains current until backend confirms changes | Last operation |
| Update succeeded | New verified configuration | Retrieval |
| Partial update failure | State observed from backend after reconciliation; do not assume complete rollback | Last operation and normalized error state |
| Deprovision in progress | Instance is being reclaimed; response follows supported retrieval state and contract | Last operation |

If an operation is running, non-sensitive metadata about the current state may be returned if the response model allows, but progress fields should not be arbitrarily mixed into public configuration. Progress data belongs to the last operation endpoint. After the worker completes, the repository must update current configuration and operation in a consistent process.

## 9. Schema Versioning and Parameter Compatibility

Parameter schemas can evolve over time. For example, an initial version uses storageGb, while a later version adds storageClass or renames a field. Older instances may retain previous schemas in storage for years.

Store the schema version or configuration version alongside the instance:

    public record StoredConfiguration(
            int schemaVersion,
            Map<String, Object> values) {
    }

During retrieval:

1. Read the instance's schema version.
2. Transform legacy data via a compatibility mapper if needed.
3. Apply the allowlist according to the current schema and disclosure policy.
4. Normalize data types.
5. Produce a stable response matching the API version the platform is using.

Do not immediately drop legacy fields from persistence when upgrading the catalog or application code. Maintain a compatibility period so retrieval, update, and deprovision continue handling older instances. If a field is no longer permitted to be disclosed, stop returning that field while keeping the internal data if still needed for operations.

## 10. Caching, Consistency, and Performance

Retrieval is frequently invoked during platform state synchronization workflows. The endpoint should read from an authoritative state store or a controlled read model.

Several principles:

- Index by instance ID for direct lookup.
- Do not call a slow backend on every GET if persisted state is sufficiently fresh to satisfy the contract.
- If backend reconciliation is needed, clearly define acceptable staleness and how unsynchronized states are represented.
- Cache only data appropriate to the tenant/caller scope; do not key caches solely by instance ID if responses can vary by permissions.
- When an update completes, cache invalidation or read model updates must be coordinated with the state transaction.
- GET should produce no side effects such as provisioning, rotating credentials, or modifying plans.

If using read replicas or an eventually consistent cache, consider that the platform may call retrieval immediately after sending an update. Do not serve stale data indefinitely. Use a version, updatedAt, or operation completion marker to determine whether the read model has caught up.

## 11. Testing Retrieval and Disclosure Policies

Testing must demonstrate that the broker returns accurate data, filters data properly, and enforces permissions correctly:

| Scope | Test Case | Expected Result |
|---|---|---|
| Catalog | Service with instancesRetrievable(true) | Catalog accurately advertises capability |
| Handler | GET with valid instance ID | Returns response matching OSB/framework version |
| Identifier | Query service/plan ID does not match instance | Rejected per contract rules |
| Authorization | Caller belongs to tenant owning instance | Permitted to read disclosable fields |
| Authorization | Caller belongs to another tenant | Does not leak instance data |
| Allowlist | Parameters contain storage and engine version | Only permitted fields appear |
| Secret filtering | Parameters contain password, token, and private key | No secret fields appear in response or logs |
| Async update | Desired plan differs from current plan while operation runs | Retrieval does not present desired config as current |
| Schema migration | Instance stores legacy schema version | Compatibility mapper produces safe response |
| Cache | Update completes followed immediately by GET | Response is not held at stale state past boundary |
| Side effects | Repeated GET calls | Does not create resources or mutate instance |

Write unit tests for PublicConfigurationMapper covering nested payloads and malformed types; contract tests for JSON responses; integration tests for authorization and persistence; and security tests verifying that secrets never appear in bodies, exception messages, or logs.

## 12. Common Mistakes

- Enabling instances_retrievable without implementing the retrieval endpoint.
- Returning the raw persistence entity or all parameters received in the request.
- Stripping only keys named password while missing tokens or nested secrets.
- Treating in-flight desired parameters as the current configuration.
- Trusting service ID, plan ID, or tenant ID sent by the caller without checking the state store.
- Assuming knowing the instance ID suffices for retrieval authorization.
- Using GET to call backends with side effects or auto-repair state.
- Caching data by instance ID while ignoring permission differences across callers.
- Changing parameter schemas without supporting retrieval for legacy instances.
- Logging raw parameters or retrieval responses containing sensitive data.

## Conclusion

Retrieving current configuration enables platforms and operational systems to read back service instance state after provisioning or updating. In Spring Cloud Open Service Broker, a broker advertises this capability via instances_retrievable and implements the retrieval extension point matching its framework version. Before returning a response, the broker must authenticate the caller, check instance permissions, verify service/plan IDs, and pass the actual configuration through a typed allowlist. Keeping requested, desired, and current configurations separate prevents retrieval from prematurely exposing incomplete changes; dedicated public DTOs and secret filtering tests ensure the broker discloses only permitted parameters.
