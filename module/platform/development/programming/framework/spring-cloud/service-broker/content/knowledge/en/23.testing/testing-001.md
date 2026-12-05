# Building a Test Matrix from Published Catalog Capabilities

The Open Service Broker API (OSB API) catalog is not merely a list of services and plans for the platform to display to users. Properties in the catalog also advertise the capabilities that the broker supports, such as whether binding is allowed, whether plan updates are supported, or whether instance retrieval or binding retrieval is enabled. Every published capability establishes a testable contract between the platform and the broker.

In the **SPRING_CLOUD_SERVICE_BROKER** module, Spring Cloud Open Service Broker (SCOSB) provides the catalog model, request/response types, and service abstractions for lifecycle operations. The broker application must ensure that the catalog accurately reflects the implementation, while the endpoints implement the exact behavior advertised by the catalog. If the catalog states that a feature is supported, but the corresponding endpoint returns an error or incorrect data, the platform and consumers will encounter failures during usage.

This lesson explains how to turn the catalog into a traceable test matrix. It covers service-level capabilities, plans and schemas, corresponding OSB endpoints, positive/negative test cases, state and asynchronous testing, security, platform integration, and how to organize test data in Spring.

## 1. The Catalog as a Test Contract

The catalog is returned via the endpoint:

~~~http
GET /v2/catalog
~~~

A service definition can declare a service ID, name, description, properties such as **bindable**, **plan_updateable**, **instances_retrievable**, **bindings_retrievable**, **allow_context_updates**, requirements such as **syslog_drain**, **route_forwarding**, **volume_mount**, along with lists of plans and schemas.

Simplified example:

~~~json
{
  "services": [
    {
      "id": "svc-postgresql",
      "name": "postgresql",
      "description": "Managed PostgreSQL service",
      "bindable": true,
      "plan_updateable": true,
      "instances_retrievable": true,
      "bindings_retrievable": true,
      "allow_context_updates": true,
      "requires": [],
      "plans": [
        {
          "id": "plan-small",
          "name": "small",
          "description": "Small PostgreSQL instance"
        },
        {
          "id": "plan-standard",
          "name": "standard",
          "description": "Standard PostgreSQL instance"
        }
      ]
    }
  ]
}
~~~

This is an illustrative catalog. In a real system, only advertise capabilities that the broker and provider adapter have fully implemented. Optional fields must conform to the OSB API version declared by the broker and used by the platform.

From the catalog, the tester needs to answer:

- Does the service allow creating bindings?
- Is switching a service instance to another plan allowed?
- Can the platform GET a service instance or GET a service binding?
- Does the broker accept updates to an instance's context?
- Does the service require platform support for features such as syslog drain, route forwarding, or volume mount?
- What parameter schemas do plans have for provision, update, and binding?
- For each enabled capability, which endpoint must operate and what response must be returned?

A JSON-valid catalog is not enough. You must test consistency between the published metadata and the broker's actual behavior.

## 2. Distinguishing Capabilities, Plans, and Schemas

When building the matrix, do not lump all catalog information into a single features column. Distinguish three layers:

| Layer | Content | Test Question |
|---|---|---|
| Service capability | bindable, plan_updateable, retrieval, and context update | Which operations does the service support? |
| Plan | Plan ID, name, description, metadata, maintenance information | Does the platform receive the correct list of plans and properties? |
| Parameter schema | Schema for create, update, or binding | How are valid requests accepted and invalid requests rejected? |

A service may be bindable while a specific plan still has its own parameter schema. Conversely, a plan having a binding schema does not mean the service has advertised binding capability. Both service-level capabilities and plan data must be tested.

### Capability-to-Endpoint Mapping Table

| Catalog field/capability | Behavior to test |
|---|---|
| bindable=true | Binding creation is supported; test bind and unbind |
| bindable=false | Platform should not offer a bind flow; broker rejects bind requests per contract |
| plan_updateable=true | Plan updates are supported per OSB API rules |
| plan_updateable=false or omitted | Do not accept plan change requests as a supported capability |
| instances_retrievable=true | GET service instance returns information per contract |
| instances_retrievable=false or omitted | Do not assume the retrieval endpoint is supported |
| bindings_retrievable=true | GET binding returns current binding data |
| bindings_retrievable=false or omitted | Do not advertise binding retrieval capability |
| allow_context_updates=true | Test context updates per supported API version |
| allow_context_updates=false or omitted | Do not apply context changes outside the contract |
| requires includes syslog_drain | Test that the service provides a syslog drain URL when binding |
| requires includes route_forwarding | Test route service URL and corresponding platform integration |
| requires includes volume_mount | Test volume mount response and platform support |

Do not infer that a missing field in the catalog is equivalent to true. For optional capabilities, the matrix must explicitly record the actual serialized value and its corresponding behavior.

## 3. Building a Test Inventory from the Catalog

Before writing test cases, convert the catalog into a structured inventory. Each service and plan needs a stable identifier so test results remain traceable when the catalog changes.

Example inventory:

| Service ID | Plan ID | bindable | plan_updateable | instances_retrievable | bindings_retrievable |
|---|---|---:|---:|---:|---:|
| svc-postgresql | plan-small | true | true | true | true |
| svc-postgresql | plan-standard | true | true | true | true |
| svc-redis-cache | plan-cache | false | false | false | false |

The table only illustrates test data. In automated tests, read the catalog from the endpoint or from the same configuration bean used to serve the catalog, avoiding maintaining a manual copy that can drift out of sync.

A test record can be used:

~~~java
public record CatalogCapabilityCase(
        String serviceId,
        String planId,
        boolean bindable,
        boolean planUpdateable,
        boolean instancesRetrievable,
        boolean bindingsRetrievable,
        boolean allowContextUpdates
) {
}
~~~

For each inventory row, generate or select test cases based on capability. If the catalog has dozens of services and many plans, parameterized tests can be used to avoid code duplication, while ensuring test report names still include the service ID, plan ID, and capability under test.

## 4. Service-Level Capability Test Matrix

The first matrix verifies that each advertised capability has corresponding behavior.

| ID | Catalog Condition | Request/Endpoint | Expected Result |
|---|---|---|---|
| CAT-001 | Service exists | GET /v2/catalog | Service appears exactly once by ID |
| CAT-002 | bindable=true | Bind valid instance | Binding is created per contract |
| CAT-003 | bindable=false | Bind instance | Broker rejects per contract, creates no provider principal |
| CAT-004 | plan_updateable=true | Update to valid plan | Plan is updated or an async operation is created |
| CAT-005 | Plan update unsupported | Update to another plan | Request is rejected per contract |
| CAT-006 | instances_retrievable=true | GET instance | Returns instance data allowed to be published |
| CAT-007 | Instance retrieval unsupported | GET instance | Does not mock a success response outside capability |
| CAT-008 | bindings_retrievable=true | GET binding | Returns current binding data |
| CAT-009 | Binding retrieval unsupported | GET binding | Does not return credentials outside contract |
| CAT-010 | allow_context_updates=true | PATCH with context update | Only supported context fields are updated |
| CAT-011 | allow_context_updates=false | PATCH modifying context | Does not apply unadvertised changes |
| CAT-012 | requires declares capability | Corresponding bind | Response and integration meet declared requirements |

When the broker does not support a retrieval endpoint, verify the status code and error body according to the exact OSB API version. Do not just verify that the request fails; verify that the broker does not read secrets or call the provider as an unintended side effect.

## 5. Catalog and Plan Test Matrix

The catalog needs stability in IDs, service-plan relationships, and metadata that the platform uses to construct requests.

| ID | Item | Test Case | Expected Result |
|---|---|---|---|
| PLAN-001 | Service ID | Missing or duplicate ID | Catalog must not return ambiguous structure |
| PLAN-002 | Plan ID | Duplicate Plan ID within the same service | Test detects configuration error |
| PLAN-003 | Plan membership | Provision request uses plan not belonging to service | Rejected |
| PLAN-004 | Plan visibility | Non-public or unavailable plan | Does not appear incorrectly in catalog |
| PLAN-005 | Plan metadata | Metadata with valid values | Serializes according to schema |
| PLAN-006 | Parameter schema | Catalog declares create schema | Platform can read schema properly |
| PLAN-007 | Update schema | Catalog declares update schema | Accepts only parameters valid per schema |
| PLAN-008 | Binding schema | Catalog declares binding schema | Bind parameters are validated |
| PLAN-009 | Maintenance info | Plan publishes maintenance metadata | Serializes with correct format and version |
| PLAN-010 | Catalog repeatability | Call catalog multiple times | IDs and capabilities remain stable if config is unchanged |

A plan must not be referenced by another service just because two services share the same name. Every request must be validated using the service ID and plan ID pair.

### Testing Parameter Schemas

Suppose a plan has a create parameters schema:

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
              "maximum": 500
            },
            "region": {
              "type": "string",
              "enum": ["ap-southeast-1", "ap-southeast-2"]
            }
          },
          "required": ["storage_gb"]
        }
      }
    }
  }
}
~~~

Corresponding test cases:

- `storage_gb` within limits and `region` valid: accepted.
- Missing `storage_gb`: rejected by validation.
- `storage_gb` less than 10 or greater than 500: rejected.
- Passing a number as a string when schema requires integer: handled according to validator/schema contract.
- `region` not in enum: rejected.
- Passing unsupported fields: apply the published additional properties policy.
- Payload containing secrets: do not write raw values to logs or error responses.

Verify that the published schema and the runtime validator enforce the same rules. Never let the catalog declare `maximum=500` while the backend still allows creating a 1,000 GB resource.

## 6. Provision and Deprovision Matrix

Provision and deprovision are foundational broker operations requiring tests for both sync/async responses, persistence, and provider side effects.

| ID | Scenario | Expected Result |
|---|---|---|
| PROV-001 | Provision with valid service/plan | Creates the right instance |
| PROV-002 | Non-existent Service ID | Returns appropriate validation error |
| PROV-003 | Plan ID does not belong to service | Rejected before provider call |
| PROV-004 | Parameters valid per schema | Provider receives normalized configuration |
| PROV-005 | Parameters violate schema | Does not create provider resource |
| PROV-006 | Provider completes synchronously | Returns success response per contract |
| PROV-007 | Provider processes asynchronously and platform accepts | Returns 202 with operation ID |
| PROV-008 | Platform does not accept async but provider is incomplete | Does not pretend success |
| PROV-009 | Retry same provision request | Does not create duplicate resource |
| PROV-010 | Provider timeout after resource may have been created | Reconcile before re-sending create |
| DEPROV-001 | Deprovision valid instance | Deletes the exact managed resource |
| DEPROV-002 | Repeated deprovision | Handled idempotently per contract |
| DEPROV-003 | Non-existent Instance ID | Returns result per OSB API rules |
| DEPROV-004 | Provider refuses deletion | Stores error and operation state accurately |
| DEPROV-005 | Active bindings still exist | Enforces lifecycle conditions and platform contract |

For each test, simultaneously verify:

- HTTP status and response body.
- Instance state in database.
- Operation record if asynchronous.
- Provider adapter called the exact expected number of times.
- External resource mapping.
- Logs do not contain credentials or raw secret parameters.

## 7. Bind, Unbind, and Binding Retrieval Matrix

Only create bind tests if the catalog advertises `bindable=true`. If `bindable` is false, negative tests must prove the broker rejects requests and creates no principal on the provider.

| ID | Condition | Action | Expected Result |
|---|---|---|---|
| BIND-001 | bindable=true | Valid bind request | Creates dedicated binding |
| BIND-002 | bindable=false | Bind request | Rejected, no provider side effect |
| BIND-003 | Valid binding schema | Bind with parameters | Generates credentials per schema |
| BIND-004 | Invalid binding schema | Bind with erroneous parameters | Rejected by validation |
| BIND-005 | Non-existent instance | Bind | Not found per contract |
| BIND-006 | Binding ID already exists with same request | Retry bind | Returns idempotent result |
| BIND-007 | Binding ID exists with different request | Bind again | Rejects conflict per contract |
| UNBIND-001 | Binding ACTIVE | Unbind | Revokes exact credential/principal |
| UNBIND-002 | Binding already REVOKED | Repeated unbind | Handled idempotently |
| UNBIND-003 | Provider revoke timeout | Unbind | Keeps inconclusive state and supports retry |
| GETBIND-001 | bindings_retrievable=true | Valid GET binding | Returns exact current credentials |
| GETBIND-002 | bindings_retrievable=false | GET binding | Does not advertise retrieval capability |
| GETBIND-003 | Binding belongs to another instance | GET binding | Does not return that binding's data |
| GETBIND-004 | Revoked binding | GET binding | Does not return revoked secret |

For GET binding, tests must verify a response allowlist. Do not return secret references, provider admin tokens, other tenants' data, or internal fields simply because they exist on the database entity.

## 8. Update and Context Update Matrix

If a service advertises `plan_updateable=true`, update capabilities must be tested under the conditions permitted by the OSB API. Common cases include parameter updates, switching plans when supported, and asynchronous processing.

| ID | Condition | Action | Expected Result |
|---|---|---|---|
| UPDATE-001 | Plan updateable | Update with valid parameters | Provider receives supported changes |
| UPDATE-002 | Plan updateable | Switch to valid plan | Target plan is applied |
| UPDATE-003 | Plan updateable | Switch to non-existent plan | Rejected |
| UPDATE-004 | Plan not updateable | Request plan change | Rejected per contract |
| UPDATE-005 | Update schema has limits | Exceed quota | Rejected before provider side effect |
| UPDATE-006 | Provider update async | Poll last_operation | State progresses and finishes accurately |
| UPDATE-007 | Retry update with same operation | Resend request | Does not apply changes twice |
| CONTEXT-001 | allow_context_updates=true | Valid context update | Saves validated context |
| CONTEXT-002 | allow_context_updates=false | Attempt to change context | Does not update |
| CONTEXT-003 | Context has fields outside allowlist | Update context | Does not accept unsupported fields |
| CONTEXT-004 | Repeated context update | Resend same payload | Stable result, creates no extra side effects |

Do not infer that `plan_updateable=true` allows changing every property of an instance. Only changes supported by the OSB API, plan schema, and implementation are accepted.

## 9. Testing `requires` and Platform Features

The **requires** field in a service definition can advertise platform features needed by the service, such as **syslog_drain**, **route_forwarding**, or **volume_mount**. If a requirement is declared, both catalog serialization and the corresponding binding response must be tested.

| Required Capability | Response Test | Integration Test |
|---|---|---|
| syslog_drain | Valid `syslog_drain_url` present on bind per offering | Platform configures log drain and ships logs |
| route_forwarding | Valid `route_service_url` present if supported by service | Platform sets up route forwarding |
| volume_mount | `volume_mounts` has valid structure and permissions | Platform mounts volume per contract |

Do not declare `requires` merely because the broker can construct a URL or return an object. There must be corresponding provider capability, response model, and platform integration. If the platform test environment does not support a capability, explicitly document which contract tests ran and which end-to-end tests are missing.

## 10. Asynchronous Operation and `last_operation` Matrix

Long-running operations typically return 202 and require platform polling. The catalog does not replace testing the operation store; capability and endpoints must be tested together.

| ID | Scenario | Expected Result |
|---|---|---|
| ASYNC-001 | Platform sends `accepts_incomplete=true` and provider is incomplete | Returns 202 and operation ID |
| ASYNC-002 | Operation is running | `last_operation` returns `in progress` |
| ASYNC-003 | Operation completes successfully | `last_operation` returns `succeeded` |
| ASYNC-004 | Operation fails permanently | `last_operation` returns `failed` |
| ASYNC-005 | Operation ID does not belong to instance | Does not leak other operations |
| ASYNC-006 | Poll same operation multiple times | Does not trigger additional provider side effects |
| ASYNC-007 | Broker restarts while operation is running | Worker recovers from persistent state |
| ASYNC-008 | Queue delivers duplicate messages | Worker is idempotent |
| ASYNC-009 | Provider returns its own operation ID | Broker stores and tracks the right operation |
| ASYNC-010 | Provider timeout, outcome unknown | Reconciliation before retry |

Verify that the operation ID is stable, instance state is consistent with the operation result, and description does not contain secrets. Do not return arbitrary internal states when the OSB API specifies a distinct set of values.

## 11. Security and Authorization Matrix

The catalog may advertise valid capabilities while endpoints can still be exploited if authorization and tenant isolation are flawed. Each capability should have negative tests for caller identity, resource ownership, and returned data.

| ID | Scenario | Expected Result |
|---|---|---|
| SEC-001 | Request without valid broker authentication | 401/403 per configuration |
| SEC-002 | Tenant A caller accesses Tenant B instance | Rejected |
| SEC-003 | Binding ID belongs to another instance | Does not return credentials |
| SEC-004 | Valid GET binding | Returns only credentials for that binding |
| SEC-005 | Catalog public metadata | Contains no provider credentials or secrets |
| SEC-006 | Parameters contain secrets | Logs and traces are redacted |
| SEC-007 | Provider permission denied | Does not escalate privileges automatically |
| SEC-008 | Request parameters choose arbitrary provider account | Rejected or ignored per policy |
| SEC-009 | Unbind one binding | Does not revoke credentials of other bindings |
| SEC-010 | Deprovision one instance | Does not delete resources outside ownership |

Security tests must verify status code, response body, database state, and provider call count. Checking HTTP 403 alone is insufficient if the broker already called the provider before rejecting the request.

## 12. From Matrix to Traceability

Each capability or schema field needs a link to a test ID. A traceability table can be maintained in test management or test source.

Example:

| Catalog source | Capability/field | Test ID | Endpoint | Test Group |
|---|---|---|---|---|
| svc-postgresql | bindable=true | BIND-001, BIND-003, UNBIND-001 | PUT/DELETE binding | Contract + integration |
| svc-postgresql | plan_updateable=true | UPDATE-001, UPDATE-002 | PATCH instance | Contract + provider |
| svc-postgresql | instances_retrievable=true | GETINST-001 | GET instance | Contract |
| svc-postgresql | bindings_retrievable=true | GETBIND-001, GETBIND-004 | GET binding | Contract + security |
| svc-postgresql | allow_context_updates=true | CONTEXT-001, CONTEXT-003 | PATCH instance | Contract + validation |
| svc-postgresql/plan-small | create schema | PROV-004, PROV-005 | PUT instance | Schema + provider |
| svc-postgresql/plan-small | binding schema | BIND-003, BIND-004 | PUT binding | Schema + provider |

If the catalog changes from `bindings_retrievable=false` to `true`, the pipeline should flag missing GET binding tests. If a capability is disabled, the corresponding positive tests should be updated to negative tests to confirm the broker no longer advertises or permits the old behavior.

## 13. Testing the Catalog Endpoint with Spring

In an SCOSB application, the catalog is built from service definitions and served by the framework via the OSB endpoint. **WebTestClient** can be used to inspect the actual serialized JSON.

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class CatalogContractTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void catalogPublishesExpectedCapabilities() {
        webTestClient.get()
                .uri("/v2/catalog")
                .header("X-Broker-API-Version", "2.17")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.services[0].id")
                    .isEqualTo("svc-postgresql")
                .jsonPath("$.services[0].bindable")
                    .isEqualTo(true)
                .jsonPath("$.services[0].plan_updateable")
                    .isEqualTo(true)
                .jsonPath("$.services[0].bindings_retrievable")
                    .isEqualTo(true);
    }
}
~~~

Examples should adjust the API version, authentication, and test catalog fixtures according to the project configuration. Do not hardcode index `[0]` if the catalog has multiple services and ordering is not guaranteed; locate services by ID using an appropriate JSONPath or parse the response into a model and assert by ID.

### Checking Capabilities and Endpoints in the Same Test Suite

A standalone catalog test only proves metadata. There should be corresponding tests for each advertised endpoint. Tests can be named with the same test ID:

~~~java
@Test
void bindingRetrievalCapabilityHasWorkingEndpoint() {
    // Arrange: create a READY instance and ACTIVE binding fixture.
    // Act: GET the binding endpoint.
    // Assert: response matches the OSB contract and contains only allowed fields.
}
~~~

There is no need to call a real provider in unit tests. Use a fake provider adapter to verify application services and repositories; use a sandbox/Testcontainers for integration tests when verifying persistence, HTTP, and queues.

## 14. Testing Endpoints Against the OSB API Contract

For each endpoint, verify:

- HTTP method and path.
- API version header.
- Authentication and authorization.
- Valid/invalid request bodies.
- Status code and JSON response.
- Properly structured error responses.
- Whether provider side effects occur at the right time and the exact number of times.
- Instance, binding, and operation state after the request.
- Idempotency on repeated requests.
- No leakage of secrets or other tenants' data.

Endpoints typically needed in the test inventory:

| Operation | Endpoint |
|---|---|
| Catalog | GET /v2/catalog |
| Provision | PUT /v2/service_instances/{instance_id} |
| Fetch instance (if supported) | GET /v2/service_instances/{instance_id} |
| Update | PATCH /v2/service_instances/{instance_id} |
| Deprovision | DELETE /v2/service_instances/{instance_id} |
| Last operation | GET /v2/service_instances/{instance_id}/last_operation |
| Bind | PUT /v2/service_instances/{instance_id}/service_bindings/{binding_id} |
| Get binding (if supported) | GET /v2/service_instances/{instance_id}/service_bindings/{binding_id} |
| Unbind | DELETE /v2/service_instances/{instance_id}/service_bindings/{binding_id} |

Retrieval endpoints are only included in positive test suites when the catalog advertises the corresponding capability. However, negative tests should still exist for cases where the capability is not supported.

## 15. Layering Tests to Avoid Unnecessary Dependencies

Not every test case needs to spin up Cloud Foundry or a real provider. Tests can be divided into layers:

| Layer | Objective | Components |
|---|---|---|
| Unit | Verify validation, state transitions, and mapping | Application service, validator, mapper |
| Catalog contract | Verify catalog JSON and capabilities | SCOSB endpoint, service definitions |
| HTTP integration | Verify paths, headers, statuses, and responses | Spring Boot, WebTestClient |
| Persistence integration | Verify transactions, constraints, locking | Real database/Testcontainers |
| Provider contract | Verify adapter calls the right API | Mock server or provider sandbox |
| Async integration | Verify outbox, queue, worker, retry | Database and test message broker |
| Platform end-to-end | Verify how platform consumes catalog and lifecycle | Cloud Foundry/Kubernetes test environment |

Lower layers catch bugs quickly; higher layers confirm components actually work together. Never replace all integration tests with mocks, because mocks do not prove serialization, transactions, RBAC, or provider API compatibility.

## 16. Test Data and Test Naming Conventions

Test data should be organized by service ID, plan ID, and capability. Avoid using a single shared fixture that causes a test to accidentally verify the wrong service.

Example fixture structure:

~~~text
catalog-fixtures/
  postgresql-bindable.json
  postgresql-no-binding-retrieval.json
  redis-non-bindable.json

operation-fixtures/
  provision-in-progress.json
  provision-succeeded.json
  update-failed.json

binding-fixtures/
  app-binding-active.json
  service-key-active.json
  binding-revoked.json
~~~

If the repository does not use a fixture directory like the example, fixtures can live in test resources or factories. There is no need to create fixture files for every combination; use builders/parameterized data when payloads are small and readable.

Test names should describe the capability and expectation, for example:

- catalog_shouldAdvertiseBindingRetrievalOnlyWhenImplemented
- nonBindableService_shouldRejectBindWithoutProviderSideEffect
- planUpdateableService_shouldAcceptSupportedPlanChange
- bindingRetrieval_shouldReturnCredentialsForRequestedBindingOnly
- contextUpdate_shouldRejectChangesWhenCapabilityIsDisabled

Clear names help CI reports identify which capability failed without having to read the entire test source.

## 17. Managing Catalog Changes and Regression Testing

The catalog is an API contract with the platform. When changing service definitions, check the impact on platforms where the broker is registered and on existing consumers.

A regression workflow:

1. Retrieve the current catalog and the new catalog.
2. Compare service IDs, plan IDs, capabilities, and schemas.
3. Identify newly enabled capabilities or disabled old capabilities.
4. Create mandatory tests for the new behavior.
5. Run regression tests for the affected endpoints and state transitions.
6. Verify that old plans and already-provisioned instances are still handled properly.
7. Verify that responses do not leak data or break compatibility.
8. Save the catalog snapshot or contract test artifact per release.

Do not compare only the number of services. A change from `bindable=false` to `true` may require bind implementation, secret storage, unbind, and security tests. A change to `plan_updateable=true` may require an update workflow, async operations, and provider capabilities.

## 18. Common Pitfalls When Building the Matrix

**Checking only that the catalog returns HTTP 200.** This does not prove the declared capabilities work. Link every field to an endpoint and expected behavior.

**Writing tests only for happy paths.** Capabilities need negative tests, such as `bindable=false`, invalid plans, wrong tenants, and revoked secrets.

**Ignoring plan schemas.** The catalog might declare parameter limits while the backend does not validate them or validates them differently from the schema.

**Using a single fixture for all services.** Shared fixtures can mask capability bugs or mismatched plan IDs.

**Not testing side effects.** A rejected request may still have called the provider. Verify provider call counts and database state.

**Ignoring async operations.** 202 only acknowledges acceptance; you must test operation IDs, polling, retries, and recovery.

**Treating undeclared capabilities as true.** Do not enable positive tests for retrieval or update endpoints when the catalog does not support them.

**Relying solely on mocks.** Mocks do not verify database constraints, queue durability, API serialization, or platform behavior.

**Failing to update regression tests when the catalog changes.** The catalog and test inventory will drift apart over time.

## 19. Workflow for Creating and Maintaining the Matrix

The following workflow can be applied to each broker release:

1. Read the actual catalog output from the build or test environment.
2. Build an inventory by service ID and plan ID.
3. Record all advertised capabilities and `requires`.
4. Extract schemas for provision, update, and binding.
5. Map each field to endpoints, state transitions, and provider actions.
6. Write positive tests for enabled capabilities.
7. Write negative tests for disabled capabilities, invalid requests, and unauthorized callers.
8. Add async, idempotency, recovery, and security tests wherever side effects exist.
9. Run appropriate unit, contract, integration, and platform tests.
10. Save test reports and catalog snapshots for regression traceability.
11. When the catalog changes, update the inventory and test IDs in the same change.

The matrix must be maintained as part of the release contract. If a capability has no linked tests, treat it as a verification gap before release.

## Conclusion

Building a test matrix from the catalog turns OSB API metadata into verifiable expectations. Each service capability—such as **bindable**, **plan_updateable**, **instances_retrievable**, **bindings_retrievable**, and **allow_context_updates**—must be linked to its corresponding endpoints, states, and side effects. Plans and parameter schemas need dedicated tests for valid, invalid, and boundary inputs. In Spring Cloud Service Broker, combining catalog contract tests with HTTP integration, persistence, provider, async, and security tests ensures the broker only advertises capabilities that genuinely work and keeps the catalog synchronized with the implementation across releases.

## References

- [Open Service Broker API Specification](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md) — catalog, service capabilities, plans, schemas, and lifecycle endpoints.
- [Open Service Broker API — API Versioning](https://github.com/openservicebrokerapi/servicebroker/blob/master/spec.md#api-versioning) — how platforms and brokers negotiate API versions.
- [Spring Cloud Open Service Broker Reference Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/current/reference/) — catalog model, service abstractions, and request/response types.
- [Spring Boot Testing](https://docs.spring.io/spring-boot/reference/testing/index.html) — testing Spring Boot applications.
- [Spring Framework WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — testing reactive HTTP endpoints.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — parameterized tests and test lifecycle.
- [Testcontainers Documentation](https://java.testcontainers.org/) — integration testing with real databases and message brokers.
