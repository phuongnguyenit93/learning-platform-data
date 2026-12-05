# Testing Protocol Versions, Invalid Parameters, and Capability Flags

## Why Test the OSB API Contract?

A service broker might pass happy-path tests yet remain incompatible with the platform if it mishandles protocol versions, accepts invalid parameters, or advertises capabilities that do not match real behavior. These bugs often appear only when the broker is registered with Cloud Foundry or another OSB platform, where the client relies on the catalog and responses to decide which endpoints to call.

The `SPRING_CLOUD_SERVICE_BROKER` module uses Spring Cloud Open Service Broker to publish the catalog and handle provision, update, deprovision, bind, unbind, and asynchronous operations. Testing must verify three layers of the contract:

1. **Protocol version:** the broker receives the `X-Broker-API-Version` header properly, accepts supported versions, and responds clearly to incompatible versions.
2. **Parameters:** the catalog describes schemas accurately, the broker validates requests independently, and returns appropriate HTTP statuses/error codes.
3. **Capability flags:** flags in the catalog accurately reflect the endpoints and behaviors the broker genuinely supports.

Testing these layers avoids situations where the platform sees a capability and calls an unimplemented endpoint, or a user sends invalid parameters and the broker still partially creates resources.

## OSB API Version and Required Header

Every request from the platform to the broker must carry the header:

```http
X-Broker-API-Version: 2.17
```

The value uses the `MAJOR.MINOR` format. Platforms MUST send this header on every OSB API request. According to the specification, if the header is missing, the broker MAY return `400 Bad Request` with a message indicating the header is required. If the broker requires a feature available only in a version newer than what the platform sent, the broker MAY return `412 Precondition Failed` explaining the required version.

Minor OSB API changes are designed to be additive: existing endpoints/fields are not removed or renamed; new fields must be optional, and clients/servers that do not understand a new field should ignore it. Therefore, the broker must test compatibility instead of assuming any request with extra fields is an error.

### Version Header Test Matrix

Suppose the application is configured to require version `2.17`:

| Request Header | Expectation | Purpose |
|---|---|---|
| `2.17` | Request is processed. | Configured version. |
| Missing header | `400 Bad Request` if the broker chooses to reject per spec. | Enforces OSB API header requirement. |
| `2.16` | `412 Precondition Failed` when the framework checks exact version `2.17`. | Detects platforms not yet supporting the broker's required version. |
| `3.0` | Rejected if the broker does not support that major version. | Prevents misinterpreting a different major protocol. |
| Malformed value | Rejected per broker validation/version policy. | Prevents the version parser from accepting invalid data. |

Distinguish two cases: the OSB API permits a broker to reject a version it cannot support; whereas Spring Cloud Open Service Broker, when configured with `BrokerApiVersion`, compares against the configured version and returns `412` if the platform sends any different value. Thus, configuring an exact version does not automatically act as negotiation across a range of minor versions.

## Configuring Version Checking in Spring Cloud Open Service Broker

According to Spring Cloud Open Service Broker 4.4.1 documentation, the framework permits all API versions by default. Verification can be enabled via property:

```yaml
spring:
  cloud:
    openservicebroker:
      apiVersion: "2.17"
```

Or by declaring a bean:

```java
@Configuration
public class BrokerApiVersionConfiguration {

    @Bean
    BrokerApiVersion brokerApiVersion() {
        return new BrokerApiVersion("2.17");
    }
}
```

If both the property and the bean are declared, the bean takes precedence. When a specific version is configured, the framework returns `412 Precondition Failed` if the header sent by the platform differs from the configured value. When `BrokerApiVersion` is not configured, version verification defaults to open per framework documentation.

Before choosing `2.17` or another version, determine which version the actual platform sends and whether the broker uses any new features. If the broker only needs features of an older version, do not pin a newer version without a clear compatibility reason.

## Testing the Version Header at the HTTP Layer

Do not unit test only the version configuration class. Send real HTTP requests to OSB endpoints in the Spring application context to verify the filter/controller chain processes the header accurately.

Example with `WebTestClient`:

```java
@SpringBootTest(properties = {
    "spring.cloud.openservicebroker.apiVersion=2.17"
})
@AutoConfigureWebTestClient
class ApiVersionContractTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void acceptsConfiguredApiVersion() {
        webTestClient.get()
                .uri("/v2/catalog")
                .header("X-Broker-API-Version", "2.17")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.services").isArray();
    }

    @Test
    void rejectsDifferentApiVersion() {
        webTestClient.get()
                .uri("/v2/catalog")
                .header("X-Broker-API-Version", "2.16")
                .exchange()
                .expectStatus().isEqualTo(412);
    }
}
```

This is a test skeleton for a WebFlux application. If the broker uses Spring MVC, use `MockMvc` per the corresponding acceptance test stack. Configure test authentication if broker endpoints are protected; otherwise tests may stop at `401` before reaching the version verifier.

For missing headers, write a dedicated test according to the chosen broker policy. If the framework's version verifier does not handle missing headers as desired, inspect the actual behavior and add an appropriate validation layer without altering valid requests.

## Testing Parameter Schemas in the Catalog

The OSB API allows service plans to publish JSON Schemas for service instance and service binding parameters. Key locations:

- `schemas.service_instance.create.parameters`: provision parameters.
- `schemas.service_instance.update.parameters`: update parameters.
- `schemas.service_binding.create.parameters`: bind parameters.

Example catalog schema for a PostgreSQL plan:

```json
{
  "schemas": {
    "service_instance": {
      "create": {
        "parameters": {
          "type": "object",
          "required": ["storage_gb"],
          "properties": {
            "storage_gb": {
              "type": "integer",
              "minimum": 10,
              "maximum": 500
            },
            "backup_enabled": {
              "type": "boolean"
            },
            "region": {
              "type": "string",
              "enum": ["ap-southeast-1", "ap-southeast-2"]
            }
          }
        }
      }
    }
  }
}
```

Schemas help the platform know which fields and values are valid for rendering forms or performing early validation. However, the broker must still validate parameters server-side. Clients may be outdated, ignore schemas, send direct requests, or fail during data conversion; never rely on the platform to guarantee all requests are valid.

Schemas should accurately reflect the broker's actual behavior. If the broker requires `storage_gb` but the catalog does not mark it required, the platform may let users submit requests missing the field. If the catalog allows a `region` unsupported by the provider, the broker will accept a request it cannot fulfill.

## Matrix of Valid and Invalid Parameters

For the example schema above, test at least these cases:

| Case | Sample Request | Business Expectation |
|---|---|---|
| Minimum valid value | `{"storage_gb": 10}` | Accepted. |
| Maximum valid value | `{"storage_gb": 500}` | Accepted. |
| Missing required field | `{}` | Rejected before provider call. |
| Below minimum | `{"storage_gb": 5}` | Rejected. |
| Above maximum | `{"storage_gb": 1000}` | Rejected. |
| Wrong data type | `{"storage_gb": "50"}` | Rejected if schema requires integer. |
| Invalid enum | `{"storage_gb": 50, "region": "eu-west-1"}` | Rejected. |
| Wrong boolean type | `{"storage_gb": 50, "backup_enabled": "yes"}` | Rejected. |
| Malformed JSON | `{"storage_gb":` | `400 Bad Request`. |
| Unknown field | `{"storage_gb": 50, "unknown": true}` | Per schema/broker policy; must match catalog and service documentation. |

Beyond the table, test `null`, empty strings, decimals, boundary values, Unicode characters, oversized payloads, and cross-field parameter constraints. For example, `backup_enabled=true` might require a backup-capable plan or a higher minimum storage size.

## Distinguishing Syntax Errors, Invalid Data, and Unsupported Changes

Not every parameter error uses the same HTTP status. Classify them according to the endpoint contract:

| Scenario | Common HTTP Status per OSB API | Notes |
|---|---|---|
| Malformed JSON, missing mandatory field, or unreadable request body | `400 Bad Request` | For invalid data, the spec allows brokers to return 400 with a helpful `description`. |
| Parameters violate schema on provision/bind | `400 Bad Request` may be used | Validate before creating resources/credentials; never return success and detect error later. |
| Unsupported update change or current instance state disallows update | `422 Unprocessable Entity` | Explicitly specified in the update contract. |
| Plan has new `maintenance_info.version` but request sends old version | `422 Unprocessable Entity` with `MaintenanceInfoConflict` | Platform SHOULD re-fetch the catalog. |
| Only async supported, request lacks `accepts_incomplete=true` | `422 Unprocessable Entity` with `AsyncRequired` | Do not start async side effects. |
| Request modifies resource with conflicting operation | `422 Unprocessable Entity` with `ConcurrencyError` | Platform MUST NOT apply orphan mitigation for this concurrency error. |
| Binding requires an app, request omits `app_guid` per broker requirement | `422 Unprocessable Entity` with `RequiresApp` | Use only when the app condition is genuinely mandatory. |
| Provision/bind ID already exists with attributes differing from current request | `409 Conflict` in endpoint-specified scenarios | Distinguish identical-intent retries from IDs reused for a different request. |

`InvalidParameters` is not a mandatory standard error code listed in the Service Broker Errors section of the OSB API. If the broker uses this code, treat it as a broker-defined custom code. For specific errors where the specification defines a standard error code, return the exact standard code.

Example parameter error response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
```

```json
{
  "error": "InvalidStorageSize",
  "description": "storage_gb must be an integer between 10 and 500."
}
```

`InvalidStorageSize` is a broker-defined custom code. The message should help callers fix the request and must never reveal internal details or secrets.

## Testing Capability Flags in the Catalog

The catalog does more than list service and plan names. Capability flags tell the platform which operations are supported. Every flag must be tested on both sides: its value in the catalog response and the behavior of the corresponding endpoint.

### Service Offering Flags

| Field | Meaning | Required Tests |
|---|---|---|
| `bindable` | Default indicating whether instances of the service can be bound; plans can override. | Catalog returns exact value; bind is rejected or supported per effective value. |
| `instances_retrievable` | Broker supports fetching service instances for all plans of the service. | If `true`, `GET /v2/service_instances/{instance_id}` works after successful provision. |
| `bindings_retrievable` | Broker supports fetching service bindings for bindable plans. | If `true`, fetch binding endpoint must work per contract. |
| `allow_context_updates` | Instance supports updates when platform contextual data changes. | Verify platform context updates are handled properly when flag is enabled. |
| `plan_updateable` | Default indicating whether the service supports plan upgrades/downgrades/sidegrades. | If enabled, update handler must validate transitions and plans; plans can override. |
| `requires` | Platform permissions/resources needed at provision, e.g., `syslog_drain`, `route_forwarding`, `volume_mount`. | Catalog lists only genuinely supported requirements; test valid values and unsupported cases. |

Note that the spelling `plan_updateable` is preserved in the OSB API for backward compatibility. Do not rename it to `plan_updatable` in JSON responses.

### Service Plan Flags

| Field | Meaning | Required Tests |
|---|---|---|
| `bindable` | Overrides the service's default bindability. | Non-bindable plans must not provision successful bindings. |
| `binding_rotatable` | Plan supports service binding rotation. Defaults to `false`. | Advertise `true` only if the rotation endpoint/flow is supported. |
| `plan_updateable` | Overrides the service's plan update capability. | Test the plan transition matrix, both allowed and forbidden directions. |
| `schemas` | Schemas for instance create/update and binding create. | Returned schema must match the real validator and behavior. |
| `maximum_polling_duration` | Maximum polling duration the platform SHOULD use for the plan. | Reasonable, positive value aligned with operation duration. |
| `maintenance_info` | Maintenance metadata, including version. | Outdated version requests must be rejected with `MaintenanceInfoConflict` when applicable. |

Plan-level `bindable` and `plan_updateable` can override service-level defaults. Therefore, do not test only the service object; verify the effective capability of each plan.

## Capability-to-Endpoint Test Matrix

| Capability | Enabled (`true`) | Disabled (`false` or undeclared) |
|---|---|---|
| `bindable` | Platform may call bind for permitted plans. | Platform should not call bind; broker issues no binding violating capability. |
| `instances_retrievable` | GET instance must return data per retrieve contract. | Platform SHOULD NOT call retrieve endpoint. |
| `bindings_retrievable` | GET binding must return binding resource per contract. | Platform SHOULD NOT call retrieve binding endpoint. |
| `allow_context_updates` | Context changes may trigger update requests per platform behavior. | Broker must not assume the platform will send context updates. |
| `plan_updateable` | Platform may propose plan changes; broker validates specific transitions. | Do not advertise plan change capability. |
| `binding_rotatable` | Rotation flow is advertised and must work properly. | Do not advertise rotation; rotation requests must not be accepted as a supported feature. |

Capabilities are a promise from the broker to the platform. Advertising `true` and then returning 404/501 or lacking a handler is a contract violation. Conversely, if a capability is off yet the platform still calls the endpoint, do not immediately assume the platform is wrong; inspect catalog caches, versions, and plan overrides.

## Testing `plan_updateable` and the Plan Transition Matrix

A service may support parameter updates without supporting plan changes. Tests should separate:

- Parameter updates on the same plan.
- Upgrades from a smaller plan to a larger plan.
- Downgrades from a larger plan to a smaller plan.
- Sidegrades between two plans in the same tier.
- Transitions forbidden due to incompatible resource types.
- Plan-level overrides differing from the service-level default.

Example matrix:

| Current Plan | Target Plan | Policy | Expectation |
|---|---|---|---|
| `small` | `standard` | Upgrade allowed | Update accepted. |
| `standard` | `ha` | Switch to HA allowed | Update accepted if quota suffices. |
| `ha` | `small` | Downgrade disallowed | `422 Unprocessable Entity`. |
| `standard` | `archive` | Different storage type, unsupported | `422 Unprocessable Entity` with clear description. |

When `plan_updateable` is `true`, the broker still retains the right to reject a specific unsupported plan pair. The flag indicates the service/plan supports plan updates in general, not that every transition is valid.

## Testing `requires` and Bindability

The service field `requires` lists permissions users must grant during provisioning. Values defined by the OSB API include:

- `syslog_drain`
- `route_forwarding`
- `volume_mount`

Catalog tests must confirm the broker advertises only requirements genuinely supported by both platform and service. For example, a service requiring route forwarding must not silently omit `route_forwarding` from the catalog if workflows depend on that permission.

For bindability:

1. Test service `bindable=true`, no plan override: binding is allowed.
2. Test service `bindable=false`: plans default to non-bindable.
3. Test service `bindable=true`, plan `bindable=false`: that plan is non-bindable.
4. Test service `bindable=false`, plan `bindable=true`: plan override is supported per broker-published schema and platform compatibility.
5. Test direct bind request against a non-bindable plan: broker rejects and creates no credentials/roles.

## Testing API Version and Capabilities with Spring Test

Catalog contract checks can be grouped into an integration test. Example using `WebTestClient`:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class CatalogCapabilityContractTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void catalogAdvertisesOnlySupportedCapabilities() {
        webTestClient.get()
                .uri("/v2/catalog")
                .header("X-Broker-API-Version", "2.17")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.services[0].bindable").isEqualTo(true)
                .jsonPath("$.services[0].instances_retrievable").isEqualTo(true)
                .jsonPath("$.services[0].plans[0].bindable").isEqualTo(false);
    }
}
```

Assertion values are illustrative fixtures. In real tests, load the application's catalog fixture and thoroughly assert service/plan IDs, schemas, flags, and `requires`. If the catalog has multiple services/plans, do not rely on array index order; locate objects by ID or name before asserting.

Endpoint tests must go beyond the catalog response. For instance, if `instances_retrievable=true`, a successful provision must be followed by a working GET instance call; if `bindings_retrievable=true`, a successful bind must allow fetching the binding. If `binding_rotatable=true`, test the predecessor binding, the new binding, and rotation state.

## Testing Invalid Parameters Before Provider Calls

A crucial test verifies that invalid requests cause no side effects:

```java
@Test
void rejectsStorageBelowMinimumWithoutCallingProvider() {
    webTestClient.put()
            .uri("/v2/service_instances/instance-101")
            .header("X-Broker-API-Version", "2.17")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("""
                {
                  "service_id": "postgres-service",
                  "plan_id": "standard",
                  "parameters": {"storage_gb": 5}
                }
                """)
            .exchange()
            .expectStatus().isBadRequest();

    verifyNoInteractions(providerClient);
}
```

This tests a policy returning 400 for invalid provision parameters. Depending on the endpoint and validation type, the exact status must match the OSB contract: malformed/missing mandatory data is 400; unsupported updates or disallowed state may be 422; `AsyncRequired`, `ConcurrencyError`, `RequiresApp`, and `MaintenanceInfoConflict` must use their exact standard error codes. `verifyNoInteractions` applies to the corresponding provider mock and is appropriate only when validation is expected to happen before side effects.

With Spring MVC using `MockMvc`, equivalent assertions can check status, JSON `error`/`description` responses, and verify the provider service is not invoked.

## Testing Update Parameters and Omitted Values

The OSB API has an important rule: if the `parameters` field is omitted from an update request, the broker MUST NOT change the instance's parameters as a result of that request. If the field is present, the platform may send the full parameter set or only a subset; how subsets are interpreted depends on service/broker policy and must be documented.

Therefore, test:

- Omitted `parameters`: existing configuration remains unchanged.
- `parameters: {}`: handled per published broker semantics; do not equate it with an omitted field if the domain model distinguishes the two.
- Sending only one field: whether remaining fields are preserved or reset matches documented service contract.
- Field with `null` value: clearly specify whether accepted, cleared, or rejected.
- Target plan disallows new parameters: return error before calling provider.
- `previous_values` does not match broker state: handle conflict per concurrency policy.

Do not rely on an empty Java `Map` to distinguish an omitted field from an empty object if the framework/deserializer discards presence information. When semantics require distinguishing them, inspect the request model and deserialization behavior of your library version.

## Contract Tests for Error Responses

Every error response needs the right status and body:

```json
{
  "error": "InvalidStorageSize",
  "description": "storage_gb must be between 10 and 500."
}
```

Error response checklist:

- `error` is a non-empty camel-case string.
- `description`, when present, is a non-empty, user-displayable message.
- Standard error codes are used in the appropriate scenarios.
- No stack traces, SQL, passwords, or provider tokens appear in responses.
- For 4xx, broker resources must remain semantically unchanged by the request.
- For 5xx, the broker SHOULD keep resources semantically unchanged; if partial side effects occur, compensation/reconciliation must exist.
- Never return 4xx for errors occurring after side effects without restoring semantic state to its original state.

## Testing Catalog Stability and Backward Compatibility

Platforms use the `id` of service offerings and service plans as immutable identifiers to recognize resources across catalog fetches. Therefore catalog tests must verify:

1. Service/plan IDs do not change across calls while representing the same resource.
2. Names or metadata may change per policy, but names are never used instead of IDs when comparing identity.
3. The catalog contains at least one plan per service offering.
4. Unsupported optional capability fields are omitted instead of falsely declaring `true`.
5. New extension fields use proper prefixes and do not break older clients.
6. Plan schemas do not change abruptly in ways that make previously valid requests invalid without a migration strategy.

When supporting multiple API versions, maintain request/response fixtures for each platform-used version. Verify older minor versions are not broken by new fields; optional fields a broker does not understand must be handled compatibly per change policy. If the broker requires a new feature, check the version condition and return a clear 412 rather than silently misprocessing.

## Minimal Test Suite for This Lesson

| Group | Minimum Test Cases |
|---|---|
| Version header | Valid header, missing, different minor, different major, malformed. |
| Catalog schema | Stable service/plan IDs, accurate create/update/bind schemas. |
| Invalid parameters | Missing required, wrong type, boundaries, invalid enum, malformed JSON. |
| `bindable` capability | Service default, plan override, forbidden bind. |
| Retrieve capabilities | `instances_retrievable` and `bindings_retrievable` match real endpoints. |
| Update capabilities | `plan_updateable`, `allow_context_updates`, plan transition matrix. |
| Binding capabilities | `binding_rotatable`, `requires`, volume/route/system permissions. |
| Error mapping | 400, 409, 412, 422, and standard error codes. |
| No side effects | Invalid requests neither call providers nor create resource records. |
| Async contract | `accepts_incomplete`, `AsyncRequired`, 202, and `last_operation`. |
| Compatibility | Older platform versions, new optional fields, and catalog refreshes. |

## Pre-Release Broker Checklist

1. Platform requests always check `X-Broker-API-Version` per support policy.
2. Missing version headers are handled explicitly; incompatible versions return appropriate responses.
3. Spring `BrokerApiVersion` configuration does not accidentally pin a version different from the production platform.
4. Catalog schemas accurately describe create, update, and binding parameters.
5. The broker re-validates parameters server-side before provider calls.
6. Invalid requests create no side effects and return the endpoint's exact status/error code.
7. Service-level and plan-level capabilities are tested along with override mechanics.
8. `plan_updateable` uses the exact OSB API spelling.
9. Retrieve/rotation endpoints are advertised only when genuinely supported.
10. `requires` contains only capabilities supported by both platform and service.
11. Service/plan IDs remain stable across catalog fetches.
12. Version, schema, capability, and error mapping tests run at the HTTP/application context layer.
13. Invalid parameter tests verify the provider adapter is not called.
14. Error responses leak no secrets and hide no partial side effects.

## Conclusion

Protocol version testing ensures the broker and platform agree on the same OSB API contract. Parameter testing confirms catalog schemas and server-side validation align, while bad requests are rejected before creating resources. Capability flag testing guarantees what the broker advertises in the catalog matches real endpoints and behaviors. With Spring Cloud Open Service Broker, test version headers at the HTTP layer, configure `BrokerApiVersion` intentionally, test each service/plan override, and verify the provider is not called on invalid requests. This forms the foundation for multi-platform broker compatibility and prevents bugs that only appear in production.

## References

- [Open Service Broker API Specification – API Version Header](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#api-version-header): `X-Broker-API-Version` requirements, MAJOR.MINOR format, and responses for incompatible versions.
- [Open Service Broker API Specification – Service Offering and Service Plan Objects](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#service-offering-object): capability flags, plan overrides, and catalog schemas.
- [Open Service Broker API Specification – Provisioning](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#provisioning): parameters, response statuses, and provision validation.
- [Open Service Broker API Specification – Updating a Service Instance](https://github.com/cloudfoundry/servicebroker/blob/master/spec.md#updating-a-service-instance): parameters, `previous_values`, plan updates, and 422 errors.
- [Spring Cloud Open Service Broker 4.4.1 – API version verification](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/#api-version-verification): property/bean configuration and 412 behavior.
- [Spring Cloud Open Service Broker 4.4.1 Reference](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/): catalog, service instance, binding, and framework service interfaces.
