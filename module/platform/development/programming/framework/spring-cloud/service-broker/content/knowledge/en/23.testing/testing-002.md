# Unit Testing CatalogService and Service Plan Rules

The catalog is the first contract a platform reads when connecting to an Open Service Broker. From the catalog, the platform learns which services the broker offers, which plans each service has, whether a plan is bindable, and what metadata/schemas describe usage. If the catalog is wrong, the platform may fail to display a service, allow an unsupported operation, or send requests with an inappropriate plan.

In the SPRING_CLOUD_SERVICE_BROKER module, CatalogService must be tested both as part of the API contract and as the place where service policies are published. Unit tests should verify both the catalog structure and plan business rules: stable identifiers, provision/bind capabilities, visibility, feature limits, parameter schemas, and consistency between the catalog and application services. This lesson uses JUnit 5, Mockito, and Reactor StepVerifier as examples; exact model/builder names must match the Spring Cloud Open Service Broker version used by the project.

## 1. Role of the Catalog in OSB

The platform typically fetches the catalog from the endpoint:

~~~http
GET /v2/catalog
X-Broker-API-Version: 2.17
Authorization: Basic ...
~~~

The broker returns a list of service definitions and plans. A service definition typically describes:

- Stable ID and display name.
- Description and metadata.
- List of offered plans.
- Whether the service allows binding.
- Related capabilities such as plan updates, instance sharing, or route/volume binding if supported by the broker.
- Input schemas for provisioning and binding if published.

A plan describes a service variant that the platform can select, such as Basic, Standard, or High Availability. A plan typically has an ID, name, description, free flag, metadata, and parameter schemas. The platform uses this information to display options and build requests; the broker must still validate the plan on every actual operation.

The catalog is not a substitute for authorization or validation. A plan appearing in the catalog does not prove the caller is authorized to use that plan, and parameters described in a schema do not eliminate the broker's obligation to re-validate upon receiving a request.

## 2. Objectives of CatalogService Unit Tests

A useful test suite needs to answer:

1. Does the catalog contain the exact number of services and plans the broker intends to advertise?
2. Does each service/plan have a stable, unique ID and valid name/description?
3. Do bindability and capabilities match the implementation?
4. Does metadata have the right data types and contain required information?
5. Do parameter schemas accurately describe accepted inputs?
6. Are hidden, discontinued, or unavailable plans excluded from the catalog per policy?
7. Is the catalog deterministic across calls?
8. Does the publisher emit exactly one catalog and complete, or emit a clear error when configuration is broken?
9. Are plan IDs/service IDs from the catalog recognized consistently by application services?

Do not merely assert that `Mono` is non-null or that the list has at least one element. Those assertions can pass even if the platform receives the wrong plan ID, a plan is missing, or a capability is advertised erroneously.

## 3. Separating the Catalog Model from Configuration Sources

In a real application, the catalog may be built from code, YAML configuration, a database, or a catalog registry. You should separate configuration reading, validation, and mapping to OSB models.

Example internal model:

~~~java
public record ServicePlanConfig(
        String id,
        String name,
        String description,
        boolean free,
        boolean bindable,
        boolean enabled,
        int maxStorageGb,
        int maxReplicas) {
}

public record ServiceConfig(
        String id,
        String name,
        String description,
        boolean bindable,
        List<ServicePlanConfig> plans) {
}
~~~

This is an application-defined configuration structure, not an OSB model. The catalog assembler takes validated configurations, applies visibility policies, and creates the framework's ServiceDefinition/Plan models. This separation lets you test business rules without starting the entire Spring context.

CatalogService can return `Mono<Catalog>` according to the framework's extension point:

~~~java
@Service
public class BrokerCatalogService implements CatalogService {

    private final CatalogAssembler assembler;

    public BrokerCatalogService(CatalogAssembler assembler) {
        this.assembler = assembler;
    }

    @Override
    public Mono<Catalog> getCatalog() {
        return Mono.fromSupplier(assembler::buildCatalog);
    }
}
~~~

This example follows the typical Spring Cloud Open Service Broker API style. If your dependency version has different signatures or models, use the actual interfaces from the dependency instead of copying the example mechanically.

## 4. Testing Basic Catalog Structure

The first test confirms the catalog contains the expected service and is non-empty:

~~~java
@ExtendWith(MockitoExtension.class)
class BrokerCatalogServiceTest {

    @Mock
    CatalogAssembler assembler;

    @InjectMocks
    BrokerCatalogService catalogService;

    @Test
    void returnsCatalogFromAssembler() {
        Catalog expected = Catalog.builder()
                .serviceDefinitions(List.of(testServiceDefinition()))
                .build();
        when(assembler.buildCatalog()).thenReturn(expected);

        StepVerifier.create(catalogService.getCatalog())
                .assertNext(actual -> {
                    assertThat(actual.getServiceDefinitions())
                            .hasSize(1);
                    assertThat(actual.getServiceDefinitions().get(0).getId())
                            .isEqualTo("postgres-service");
                })
                .verifyComplete();

        verify(assembler).buildCatalog();
    }
}
~~~

This test verifies the path from the assembler to the publisher. However, it does not test whether the assembler builds the catalog properly. You need separate tests for the assembler and a contract test for the final model.

If CatalogAssembler is a blocking dependency or building the catalog is expensive, consider initializing the catalog once at startup and returning an immutable object. Avoid making every GET catalog request call multiple remote services if the catalog does not need to change per request.

## 5. Testing Service Definition and Plan Identity

Service and plan IDs are identifiers that the platform stores and sends in provision/update/bind requests. Therefore, IDs must remain stable across deployments. Do not generate IDs from display names, random UUIDs on every build, or list element indices.

Assertions should include:

- Service ID is non-empty and unique within the catalog.
- Plan ID is non-empty and unique within the scope of the service per broker rules.
- Display name and description are non-empty if required by internal contracts.
- Plan belongs to the right service.
- Changing labels or descriptions does not change IDs.
- Catalog ordering is deterministic if the platform or snapshot tests rely on ordering.

Example:

~~~java
@Test
void serviceAndPlanIdsAreStableAndUnique() {
    Catalog catalog = assembler.buildCatalog();

    assertThat(catalog.getServiceDefinitions())
            .extracting(ServiceDefinition::getId)
            .doesNotHaveDuplicates()
            .contains("postgres-service");

    ServiceDefinition service = findService(catalog, "postgres-service");

    assertThat(service.getPlans())
            .extracting(Plan::getId)
            .doesNotHaveDuplicates()
            .contains("basic", "ha");
}
~~~

If using a different builder API, adjust accessors to match the actual model. What matters is testing the ID contract, not the builder's implementation details.

## 6. Testing `bindable` Rules

Bindability can be declared on the service definition and/or on the plan depending on the API model, framework version, and broker design. Tests must ensure the catalog does not advertise a capability the implementation does not support.

Example:

| Service/plan policy | Expected catalog | Application behavior |
|---|---|---|
| Service allows binding | Service definition advertises bindable | Binding service implements create/unbind |
| Service disallows binding | bindable=false | Bind request is rejected |
| Plan supports provision only, no credentials issued | Capability described accurately per framework contract | Returns no binding credentials |
| Plan requires app context | Catalog/schema/capability declares requirement properly | Binding handler validates context |

Do not assume the `bindable` field on a plan always has the exact same meaning as the `bindable` field on a service. Check the model and contract of the OSB/framework version in use. Unit tests should verify mapping from domain policy to framework fields; integration tests verify the platform receives valid JSON.

A test for a non-bindable service:

~~~java
@Test
void nonBindableServiceIsPublishedAsNonBindable() {
    ServiceDefinition definition =
            assembler.toServiceDefinition(configWithBindingDisabled());

    assertThat(definition.isBindable()).isFalse();
}
~~~

Tests at the application service layer must also verify that a bind request to a non-bindable service is rejected before calling the provider adapter. If only the catalog is tested, the broker might advertise properly while the handler still permits binding due to a missing business guard.

## 7. Testing Plan Rules

Plans typically govern resource limits, features, and pricing. Typical rules include:

| Rule | Example | Assertion |
|---|---|---|
| Stable Plan ID | basic, standard, ha | ID does not depend on display name |
| Enabled plan | ha is actively offered | Plan appears in catalog |
| Disabled plan | legacy does not accept new instances | Plan is omitted per visibility policy |
| Storage limit | Basic max 100 GB | 101 GB is rejected |
| Replica limit | Standard max 2 replicas | 3 replicas is rejected |
| Feature entitlement | Advanced backup only in HA | Basic cannot enable the feature |
| Free flag | Basic is free, HA is paid | Metadata/free flag reflects configuration |
| Update policy | Only plan upgrades allowed | Downgrades rejected if policy forbids |
| Binding policy | Plan allows at most N bindings | The (N+1)th binding is rejected |

Tests should target boundaries:

- Minimum allowed value.
- Maximum allowed value.
- One unit below min.
- One unit above max.
- Null or missing value.
- Wrong data type.
- Negative, zero, or excessively large numbers.

Example:

~~~java
@ParameterizedTest
@CsvSource({
        "1, true",
        "100, true",
        "0, false",
        "101, false",
        "-1, false"
})
void validatesStorageAgainstPlanLimit(
        int storageGb, boolean expected) {

    PlanPolicy basic = new PlanPolicy(1, 100, 2);

    assertThat(basic.acceptsStorage(storageGb))
            .isEqualTo(expected);
}
~~~

Do not test only valid values. Bugs frequently occur at the max boundary, during conversion from JSON numbers to Integer/Long, or when missing values receive incorrect defaults.

## 8. Testing Parameter Schemas

OSB allows brokers to publish parameter schemas at the service/plan level. Schemas help platforms render forms and perform client-side validation; the broker must still validate server-side when receiving requests.

Example provision schema:

~~~json
{
  "parameters": {
    "type": "object",
    "properties": {
      "storageGb": {
        "type": "integer",
        "minimum": 1,
        "maximum": 100
      },
      "backupEnabled": {
        "type": "boolean",
        "default": false
      }
    },
    "additionalProperties": false
  }
}
~~~

Schema tests should verify:

- Required fields match the use case.
- Types are accurate: integers are not published as strings.
- Min/max match `PlanPolicy`.
- Enum values contain only values supported by the backend.
- Defaults do not unexpectedly alter business semantics.
- `additionalProperties` reflects the unknown-parameters policy.
- Binding schema and provisioning schema are not swapped.
- Plans with different limits have schemas reflecting each specific plan.

Do not just snapshot JSON schemas and assume the policy is tested. You must test the actual validator against the same set of boundary cases to ensure the schema and server-side validation do not diverge.

## 9. Testing Metadata

Metadata can be used by the platform to display names, bullets, costs, documentation URLs, support URLs, or other optional information per contract. Metadata must have valid data types and contain no secrets.

Some checks:

- Display name/description are clear strings.
- Cost structures match the schema expected by the platform.
- Documentation/support URLs belong to trusted domains.
- No internal hostnames, private endpoints, or credentials.
- Metadata contains no tenant-specific values if the catalog is shared across all callers.
- Plan metadata does not contradict the service definition.

If the catalog has tenant- or authorization-context-specific content, tests must clearly establish whether the catalog is permitted to vary per caller. Do not cache a shared catalog globally if results contain sensitive data or tenant-specific visibility.

## 10. Testing Plan Visibility and Lifecycle

Plans in a domain model can be in states such as enabled, deprecated, hidden, or retired. Distinguish between:

- Plan no longer accepts new instances.
- Plan still exists to display and support legacy instances.
- Plan is no longer advertised in the catalog.
- Plan is no longer allowed for updates.

Do not use a single `enabled` boolean for all meanings if real policies require multiple states. For example, a deprecated plan might remain in the catalog with warning metadata while rejecting new provisions. A retired plan might be hidden from the catalog, yet the broker must still recognize the old plan ID when deprovisioning existing instances.

The test suite should verify:

| Plan lifecycle | Catalog | New Provision | Update Old Instance | Deprovision |
|---|---|---|---|---|
| ACTIVE | Visible | Allowed per policy | Allowed per policy | Allowed |
| DEPRECATED | Visible or warned per policy | May reject or allow in grace period | Per migration policy | Allowed |
| HIDDEN | Not visible in public catalog | Per policy; usually rejects new | May be needed for old instances | Allowed |
| RETIRED | Not visible | Rejected | Rejected or requires migration | Must still handle old instances |

These are example domain policies, not mandatory OSB standard states. Final behavior must be clearly defined in the broker and tested consistently across both the catalog and handlers.

## 11. Testing Reactive `CatalogService`

If `CatalogService` returns `Mono<Catalog>`, use `StepVerifier` to verify signals:

~~~java
@Test
void emitsOneCatalogAndCompletes() {
    when(assembler.buildCatalog()).thenReturn(testCatalog());

    StepVerifier.create(catalogService.getCatalog())
            .assertNext(catalog ->
                    assertThat(catalog.getServiceDefinitions())
                            .isNotEmpty())
            .verifyComplete();
}
~~~

Testing errors:

~~~java
@Test
void propagatesInvalidCatalogConfiguration() {
    when(assembler.buildCatalog())
            .thenThrow(new InvalidCatalogConfigurationException());

    StepVerifier.create(catalogService.getCatalog())
            .expectError(InvalidCatalogConfigurationException.class)
            .verify();
}
~~~

If the implementation uses `Mono.defer` or `fromSupplier`, exceptions occur on subscription and `StepVerifier` can observe them. If the catalog is built inside the constructor or at Spring startup, errors may occur before the test subscribes; choose the validation timing intentionally.

The catalog is typically low-churn configuration data. It can be built and validated at application startup to fail fast, then served as an immutable object. If the catalog is loaded dynamically, test cache invalidation, atomic refresh, and behavior when the configuration source is unavailable.

Do not subscribe manually inside `CatalogService`. The framework subscribes to the publisher to produce the HTTP response. Tests should also use `StepVerifier` instead of calling `subscribe` and inspecting mutable variables.

## 12. Testing Configuration Errors and Duplicate Data

The catalog should not be partially published when configuration is invalid. Errors to detect include:

- Duplicate Service IDs.
- Duplicate Plan IDs within the same service.
- Plan referencing a non-existent service.
- Plan missing mandatory name/description.
- Max storage smaller than min storage.
- Replica limit equal to zero or negative.
- Plan enabled while backend adapter is not configured.
- Service marked bindable while binding service is not implemented.
- Schema containing invalid enum/default values.
- Metadata URLs using disallowed schemes or hosts.

Validate the entire catalog before publishing. If the catalog is loaded from a database, build a new snapshot and swap atomically; never let the platform read half old catalog and half new catalog.

Example duplicate configuration test:

~~~java
@Test
void rejectsDuplicatePlanIds() {
    ServiceConfig config = configWithDuplicatePlanIds("basic");

    assertThatThrownBy(() -> validator.validate(config))
            .isInstanceOf(InvalidCatalogConfigurationException.class)
            .hasMessageContaining("duplicate plan id");
}
~~~

Startup error messages can include service/plan IDs so operators can fix configuration, but should never contain credentials or secrets.

## 13. Testing Consistency Between Catalog and Handlers

A real-world bug is when the catalog advertises plan ID `ha`, while the provision handler only accepts `high-availability`; or the catalog claims `bindable=true` while the binding handler always rejects requests.

Create a shared contract fixture used by both catalog tests and application-service tests:

1. Read the built catalog.
2. Extract published service IDs and plan IDs.
3. Dispatch a provision command with those exact identifiers.
4. Confirm the plan resolver finds the same `PlanPolicy`.
5. Verify parameters inside the schema are accepted by the validator.
6. Verify a value outside the schema is rejected.
7. If the service advertises bindable, confirm the binding use case is enabled per policy.

Calling a real cloud provider is unnecessary. Use a fake adapter or mock at the infrastructure boundary, while keeping the real catalog assembler, plan resolver, and validator intact to verify consistency.

## 14. Unit Tests, Slice Tests, and Contract Tests

Organize tests by objective:

| Test Type | Component | Objective |
|---|---|---|
| Unit test | PlanPolicy, CatalogValidator, CatalogAssembler | Business rules and mapping |
| Unit test | BrokerCatalogService | Publisher returns expected catalog and signals |
| Repository test | Catalog/plan repository | Queries, uniqueness, and persistence mapping |
| Spring slice/context test | Bean wiring and configuration properties | Framework picks up CatalogService and config properly |
| HTTP contract test | GET /v2/catalog | JSON response matches OSB schema and status |
| Integration test | Platform-facing flow with application service | Catalog IDs/plans actually work in provision/bind |

Unit tests should be fast without booting the full application context. A few context/HTTP contract tests are valuable for verifying Spring wiring and serialization. Avoid repeating the exact same assertions across every layer.

## 15. Example Test Suite for `CatalogAssembler`

An assembler test class can focus on mapping and plan rules:

~~~java
@ExtendWith(MockitoExtension.class)
class CatalogAssemblerTest {

    @Mock
    CatalogConfiguration configuration;

    @Mock
    CatalogValidator validator;

    @InjectMocks
    CatalogAssembler assembler;

    @Test
    void publishesOnlyVisiblePlansWithStableIds() {
        when(configuration.services()).thenReturn(List.of(
                postgresWithPlans(
                        plan("basic", true),
                        plan("legacy", false))));

        Catalog catalog = assembler.buildCatalog();

        ServiceDefinition service =
                findService(catalog, "postgres-service");

        assertThat(service.getPlans())
                .extracting(Plan::getId)
                .containsExactly("basic");
        verify(validator).validate(configuration.services());
    }
}
~~~

This is illustrative pseudocode; config structures and mocking style should match the real constructor. If `CatalogAssembler` only takes immutable configuration and has no external dependencies, Mockito may not be needed; constructing configuration directly makes tests simpler and clearer.

## 16. Test Data Builders and Fixtures

Catalog/plan models often have many fields. Create fixture builders to reduce boilerplate, while avoiding builders that obscure the values under test.

Example:

~~~java
private static ServicePlanConfig plan(
        String id, boolean enabled) {
    return new ServicePlanConfig(
            id,
            id.toUpperCase(Locale.ROOT),
            "Plan " + id,
            false,
            true,
            enabled,
            100,
            2);
}
~~~

When testing min/max limits, explicitly override the relevant field in the test rather than relying on hidden fixture defaults. Fixtures should not contain production secrets or real endpoints. Use mock domains like `example.test` and synthetic resource IDs.

If the catalog has multiple services, name fixtures by purpose such as `bindableService`, `nonBindableService`, `deprecatedPlan`, and `planAtStorageLimit`. Descriptive fixture names let readers understand the test without opening helper methods.

## 17. Testing Deterministic Catalogs and Caching

`GET` catalog can be called repeatedly by the platform. If the catalog is built from an unordered map or data source, service/plan order can vary across requests. This creates snapshot noise and complicates debugging.

Tests should verify:

- Identical configuration yields identical service/plan IDs.
- Ordering is sorted deterministically if the broker contract requires deterministic ordering.
- Two calls do not generate random IDs or varying timestamp metadata.
- Cache returns a consistent snapshot.
- Catalog refresh replaces the entire snapshot atomically.
- Refresh failure does not wipe out the active catalog if policy requires retaining the last validated version.

Do not cache a catalog containing caller-specific data in a global cache. If the catalog genuinely depends on tenant/authorization, the cache key must include the appropriate scope and sensitive data must be isolated.

## 18. Testing Catalog Serialization

A correct Java model is not enough; mis-serialized JSON fields or structures will still mislead the platform. HTTP contract tests should verify:

- Top-level contains service definitions per OSB schema.
- Service ID, name, description, and bindable serialize properly.
- Plan list sits under the correct service.
- Metadata and schemas use the right structure.
- Booleans are not serialized as strings.
- Numeric limits are not serialized with wrong types.
- Optional fields are omitted or null according to the framework contract.
- No internal fields such as database passwords, provider credentials, or private endpoints appear.

Use `WebTestClient` or `MockMvc` depending on the application's web/reactive stack. For reactive brokers, `WebTestClient` is well suited for calling endpoints and checking JSON paths. Do not rely solely on raw JSON snapshot comparison if the serializer may alter key ordering; prefer JSON path/structure assertions.

## 19. Suggested Test Suite

A concise matrix can start as follows:

| Group | Key Tests |
|---|---|
| Service identity | Stable, unique, non-empty ID |
| Plan identity | Unique ID within service, accurate mapping |
| Visibility | Disabled/hidden/deprecated per policy |
| Bindability | Catalog field matches binding implementation |
| Plan limits | Min/max storage, replica, connection, and binding count |
| Features | Feature entitlement per plan |
| Schema | Type, required, enum, default, additionalProperties |
| Metadata | Display, costs, docs/support URL, no secrets |
| Reactive behavior | Value, complete, error; does not emit multiple catalogs |
| Configuration failure | Duplicate ID, invalid limit, missing adapter |
| Consistency | Plan from catalog accepted by resolver and provision handler |
| Serialization | GET /v2/catalog JSON contract |
| Cache/refresh | Stable snapshot and atomic refresh |

There is no need to write hundreds of tests for every combination. Use parameterized tests for boundary values and select representative cases for each policy type. High-risk rules like plan visibility, bindability, quotas, and ID compatibility deserve dedicated, readable tests.

## 20. Common Pitfalls

- Checking only that the catalog is non-empty.
- Using display names as service IDs or plan IDs.
- Generating random IDs each time the catalog is built.
- Publishing plans/capabilities not yet implemented by handlers.
- Testing only the schema without testing the server-side validator.
- Using one `PlanPolicy` for every plan despite differing limits.
- Treating disabled, deprecated, hidden, and retired plans as the same state.
- Mocking the assembler in every test so real mapping is never exercised.
- Unit testing only the model without checking the JSON endpoint.
- Caching tenant-specific catalog data without scoping the cache key.
- Swallowing configuration errors and returning a catalog missing services/plans.
- Putting internal endpoints or secrets into metadata.

## Conclusion

Unit testing `CatalogService` protects the catalog as the contract platforms use to discover services and plans. Verify stable identifiers, metadata, bindability, visibility, schemas, and per-plan limits; while ensuring what the catalog advertises aligns with the actual validators and handlers. JUnit 5 and Mockito are well suited for testing mapping/policies, `StepVerifier` checks `Mono` signals, and `WebTestClient` or `MockMvc` verifies OSB JSON at the HTTP boundary. Combining fast unit tests with targeted contract/integration tests catches broken catalogs, unusable plans, and over-advertised capabilities early in a Spring Cloud service broker.
