# HTTP Testing with MockMvc or WebTestClient by Web Stack

A service broker communicates with the platform over HTTP according to the Open Service Broker API (OSB API) contract. A passing Java method alone does not prove the broker integrates with Cloud Foundry or a Kubernetes adapter: endpoints must match paths, query parameters must be read accurately, version headers must be processed, JSON requests/responses must serialize properly, status codes must conform to the contract, and security filters must protect requests. Therefore, you must test at the HTTP boundary using the tool suited to the application's web stack.

In the **SPRING_CLOUD_SERVICE_BROKER** module, the two common tools are **MockMvc** for Spring MVC/Servlet applications and **WebTestClient** for Spring WebFlux/reactive applications. Both allow sending HTTP requests and inspecting responses without depending on a live Cloud Foundry platform. Choosing the right tool ensures tests exercise the exact dispatcher type, filter chain, controller, and exception handling that the broker runs in production.

## 1. Why Test at the HTTP Layer?

A service broker implements endpoints according to the OSB API. The platform sends requests to the broker over HTTP, so many bugs only surface when requests pass through the web layer:

- Incorrect mapping of `/v2/service_instances/{instance_id}` or `/service_bindings/{binding_id}`.
- Misreading `service_id`, `plan_id`, or `accepts_incomplete` in the query string.
- Failing to recognize or mishandling `X-Broker-API-Version`.
- Incorrectly deserializing `context`, `parameters`, or `bind_resource`.
- Mis-serializing JSON field names such as `dashboard_url`, `operation`, or `credentials`.
- Returning incorrect HTTP statuses for provision, bind, unbind, or deprovision.
- Business exceptions turning into HTTP 500 instead of the proper OSB error.
- Security filters blocking valid requests or allowing unauthenticated requests through.
- Unsubscribed reactive pipelines or dropped errors when returning responses.

Unit tests for domain services remain necessary, but they do not prove controllers and the HTTP contract work properly. HTTP tests verify how the platform actually sees the broker.

## 2. Choosing MockMvc or WebTestClient?

Choose the tool based on the web stack used by the application.

| Criterion | MockMvc | WebTestClient |
|---|---|---|
| Primary web stack | Spring MVC, Servlet | Spring WebFlux, reactive |
| Request handling | Mocks Servlet API, runs through Spring MVC DispatcherServlet | Reactive HTTP client; can bind to WebFlux application or real server |
| Assertion style | MockHttpServletResponse, status, header, jsonPath | ExchangeResult, status, header, body |
| Testing reactive pipelines | Not a natural fit | Built for Mono/Flux and WebFlux |
| Testing endpoints without a real server | Yes | Can bind directly to application context |
| Testing over a real HTTP server | Not primary purpose | Supports RANDOM_PORT |
| Servlet stack | Ideal | Can use MockMvcWebTestClient adapter if a unified client API is needed |
| Reactive stack | Do not use as primary test for WebFlux | Natural choice |

### When to Use MockMvc?

Use MockMvc if the broker runs on Spring MVC, has a DispatcherServlet, and controllers are processed on the Servlet stack. MockMvc dispatches requests through Spring MVC infrastructure in the test environment without opening a real TCP port.

MockMvc is well suited for checking URL mappings, query parameters, headers, content types, JSON serialization/deserialization, filter chains, exception handlers, HTTP statuses, and response bodies.

### When to Use WebTestClient?

Use WebTestClient if the broker runs on Spring WebFlux. This client supports reactive requests/responses and can bind to a controller, application context, or a running server.

WebTestClient is ideal when testing controllers returning `Mono` or `Flux`, reactive security filter chains, reactive error handling, reactive body serialization, and requests flowing through a full WebFlux application or a real HTTP server.

Do not mix both tools into every test merely because the project has dependencies for both. Identify the production stack and use the corresponding test client as the default choice.

## 3. Preparing Test Dependencies

A Spring Boot project typically uses `spring-boot-starter-test` for JUnit Jupiter, Spring Test, AssertJ, and Mockito.

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <!-- Choose the starter matching your application's web stack. -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <!-- Or use WebFlux instead of starter-web. -->
    <!--
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    -->

    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

These are illustrative dependencies. The project also needs the Spring Cloud Open Service Broker starter or module matching its version. Do not add both `spring-boot-starter-web` and `spring-boot-starter-webflux` unintentionally, as Spring Boot selects the web application type based on the classpath and may produce a configuration different from production.

When using WebFlux, `WebTestClient` is provided via Spring Test and can be auto-configured by Spring Boot. When using MVC, `MockMvc` is similarly integrated via Spring Test. `spring-security-test` adds helpers to simulate authentication in tests.

## 4. Determining Test Scope: Slice vs. Full Application

There are two common testing levels:

| Test Type | Annotation / Setup | Components Tested |
|---|---|---|
| Web slice | @WebMvcTest or @WebFluxTest | Controllers, converters, filters/configurations imported into the slice |
| Full application context | @SpringBootTest combined with MockMvc/WebTestClient | Application config, broker auto-configuration, controllers, service beans, and security |
| Standalone controller | MockMvcBuilders.standaloneSetup(...) | Controller and manually wired components |
| Random port | @SpringBootTest(webEnvironment = RANDOM_PORT) | Real HTTP server and the entire request pipeline |

### Web Slice

Use slice tests to verify a group of endpoints quickly. However, OSB controllers may be created by Spring Cloud Open Service Broker's auto-configuration. A slice test might not automatically load the full broker configuration. In that case, import the right configuration or switch to the full application context.

### Full Application Context

For a broker that needs to verify OSB auto-configuration, service implementations, security, and serialization together, `@SpringBootTest` is usually more appropriate. Backend adapters can be replaced with mocks or fakes so tests do not provision real cloud resources.

### Standalone MockMvc

`MockMvcBuilders.standaloneSetup` is useful for custom MVC controllers. When testing OSB endpoints auto-configured by the framework, standalone setup can bypass the real controller, converters, or exception handlers. Use it only when the test objective is narrowly scoped.

## 5. HTTP Elements to Verify in the OSB API

A good HTTP test should inspect both the request and the response.

| Element | Example | What to Verify |
|---|---|---|
| Method | GET, PUT, PATCH, DELETE | Correct method per endpoint |
| Path | /v2/catalog | Correct route |
| Path variable | instance_id, binding_id | Mapped accurately |
| Query parameter | service_id, plan_id | Passed accurately into the request model |
| Async parameter | accepts_incomplete=true | Async accepted only when platform allows |
| Version header | X-Broker-API-Version | Version is supported |
| Authentication | Basic/Bearer/mTLS per configuration | Filter authenticates accurately |
| Content-Type | application/json | Body deserialized properly |
| Accept | application/json | Appropriate response |
| Status | 200, 201, 202, 400, 401, 403, 404, 409, 422... | Matches contract and exception mapping |
| JSON body | dashboard_url, operation, credentials | Exact field names and values |

The statuses in the table are common codes in HTTP/OSB workflows; each case must follow the OSB API version and mappings implemented by the broker. Do not write tests that only check status 200 for every request.

## 6. Endpoints That Should Have HTTP Tests

Depending on the broker's capabilities, key endpoints include:

| Endpoint | Method | Test Objective |
|---|---|---|
| /v2/catalog | GET | Catalog, services, plans, and bindable |
| /v2/service_instances/{instance_id} | PUT | Provision |
| /v2/service_instances/{instance_id} | PATCH | Update if supported by broker |
| /v2/service_instances/{instance_id} | DELETE | Deprovision |
| /v2/service_instances/{instance_id}/last_operation | GET | Poll operation |
| /v2/service_instances/{instance_id}/service_bindings/{binding_id} | PUT | Bind |
| /v2/service_instances/{instance_id}/service_bindings/{binding_id} | DELETE | Unbind |
| /v2/service_instances/{instance_id}/service_bindings/{binding_id} | GET | Retrieve binding if advertised as supported by broker |

A broker does not necessarily support every optional endpoint. Tests must reflect the actual capabilities published in the catalog and broker configuration.

## 7. Using MockMvc to Test the Catalog

Full application test example for an MVC broker:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BrokerCatalogMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void shouldReturnCatalog() throws Exception {
        mockMvc.perform(get("/v2/catalog")
                .header("X-Broker-API-Version", "2.17")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.services").isArray())
            .andExpect(jsonPath("$.services[0].id")
                .value("svc-postgresql"))
            .andExpect(jsonPath("$.services[0].plans[0].id")
                .value("plan-standard"));
    }
}
~~~

This example assumes the broker exposes the `/v2/catalog` route and the catalog contains the corresponding service/plan. Replace IDs with your project's fixture data.

Catalog tests should verify that service IDs and names are stable; plans belong to the right service; `bindable` matches binding capability; dashboard clients or schema extensions appear only when configured; internal configuration secrets outside published contract fields are never leaked; and the catalog response has valid content type and JSON structure.

If the catalog depends on profiles or platform registrations, configure explicit fixtures so tests do not depend on database row ordering.

## 8. Using MockMvc to Test Synchronous Provisioning

OSB provisioning is typically sent via PUT with the instance ID in the path, and service ID and plan ID in the query string.

Example:

~~~http
PUT /v2/service_instances/orders-db-001?service_id=svc-postgresql&plan_id=plan-standard
X-Broker-API-Version: 2.17
Content-Type: application/json
Accept: application/json

{
  "organization_guid": "org-123",
  "space_guid": "space-456",
  "parameters": {
    "database_name": "orders"
  }
}
~~~

MockMvc test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class BrokerProvisionMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void shouldProvisionSynchronously() throws Exception {
        String requestBody = """
            {
              "context": {
                "platform": "cloudfoundry",
                "organization_guid": "org-123",
                "space_guid": "space-456"
              },
              "parameters": {
                "database_name": "orders"
              }
            }
            """;

        mockMvc.perform(put("/v2/service_instances/{id}",
                    "orders-db-001")
                .queryParam("service_id", "svc-postgresql")
                .queryParam("plan_id", "plan-standard")
                .header("X-Broker-API-Version", "2.17")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content(requestBody))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON));
    }
}
~~~

This test verifies routing, query parameters, headers, JSON deserialization, and status. Add assertions for the response body if the broker returns `dashboard_url`, metadata, or other fields. Also verify that the domain service receives the exact instance ID, service ID, plan ID, and parameters.

If the broker requires authentication, tests must supply valid credentials or use Spring Security helpers. Never disable security filters just to make provision tests pass easily; add dedicated tests proving unauthenticated requests are rejected.

## 9. Using WebTestClient to Test Catalog and Provisioning

For WebFlux, `WebTestClient` provides a fluent API:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class BrokerProvisionWebFluxTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void shouldProvisionSynchronously() {
        String requestBody = """
            {
              "context": {
                "platform": "cloudfoundry",
                "organization_guid": "org-123",
                "space_guid": "space-456"
              },
              "parameters": {
                "database_name": "orders"
              }
            }
            """;

        webTestClient.put()
            .uri(uriBuilder -> uriBuilder
                .path("/v2/service_instances/{id}")
                .queryParam("service_id", "svc-postgresql")
                .queryParam("plan_id", "plan-standard")
                .build("orders-db-001"))
            .header("X-Broker-API-Version", "2.17")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .bodyValue(requestBody)
            .exchange()
            .expectStatus().isCreated()
            .expectHeader().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON);
    }
}
~~~

`RANDOM_PORT` starts a real HTTP server on a random port. This exercises more runtime components than binding directly to the application context, though it takes slightly longer.

If a TCP server is unnecessary, `WebTestClient` can be configured to bind to the application context or controller per Spring Test documentation. Either way, keep the WebFlux stack intact so reactive handlers are tested just as in production.

## 10. Verifying Query Parameters and Headers

Query parameter mapping bugs are often hard to catch if you only check response status. Verify that the service receives the exact values from the URL.

Example using Mockito:

~~~java
verify(serviceInstanceService).createServiceInstance(
    argThat(request ->
        request.getServiceInstanceId().equals("orders-db-001")
        && request.getServiceDefinitionId().equals("svc-postgresql")
        && request.getPlanId().equals("plan-standard")
    )
);
~~~

This is an illustrative example; request types and getters depend on the Spring Cloud Open Service Broker version. If the service method returns a reactive publisher, the test must wait for the HTTP exchange to complete before verifying.

Checking the version header:

- Header present and version supported: request is processed.
- Header version lower or higher than supported by the broker: responds per broker policy/version negotiation.
- Missing header: verify default behavior per contract and framework version.
- Malformed header: request rejected with a diagnosable response.

Do not assume every broker supports the same version range. Tests should use the versions configured in the application.

## 11. Verifying Bind and Credentials Responses

A bind request uses both the instance ID and binding ID:

~~~http
PUT /v2/service_instances/orders-db-001/service_bindings/orders-api-binding?service_id=svc-postgresql&plan_id=plan-standard
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "context": {
    "platform": "cloudfoundry"
  },
  "bind_resource": {
    "app_guid": "app-orders-api"
  },
  "parameters": {
    "access_mode": "read_write"
  }
}
~~~

A MockMvc test can verify the credentials response:

~~~java
mockMvc.perform(put(
        "/v2/service_instances/{instanceId}/service_bindings/{bindingId}",
        "orders-db-001",
        "orders-api-binding")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-standard")
        .header("X-Broker-API-Version", "2.17")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestBody))
    .andExpect(status().isCreated())
    .andExpect(jsonPath("$.credentials.hostname")
        .value("postgres.example.internal"))
    .andExpect(jsonPath("$.credentials.username")
        .value("orders_api"));
~~~

Never print real passwords to the console or test reports. If passwords must be verified, use dummy values in test fixtures and assert only in memory. Tests must confirm the binding response does not return another consumer's credentials.

If a service has `bindable=false`, bind tests must prove the broker rejects the request and the backend adapter is never called. If the binding ID already exists with different parameters, verify conflict handling per contract.

## 12. Verifying Deprovision and Unbind

Synchronous deprovisioning typically returns HTTP 200 after the broker completes the operation. Unbind also returns a success response per the OSB API contract. Tests must verify the exact resource IDs and query parameters are forwarded to the service layer.

MockMvc example:

~~~java
mockMvc.perform(delete("/v2/service_instances/{id}", "orders-db-001")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-standard")
        .header("X-Broker-API-Version", "2.17"))
    .andExpect(status().isOk());
~~~

Unbind example:

~~~java
mockMvc.perform(delete(
        "/v2/service_instances/{instanceId}/service_bindings/{bindingId}",
        "orders-db-001",
        "orders-api-binding")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-standard")
        .header("X-Broker-API-Version", "2.17"))
    .andExpect(status().isOk());
~~~

In addition to status, verify that deprovisioning calls the backend only for instances resolved to the right platform/tenant; unbind revokes only credentials of the specified binding; repeated requests do not delete unrelated resources; mismatched service/plan IDs are handled per policy; and the backend adapter is never called when ownership validation fails.

Do not let a test assert only HTTP 200 without verifying key side effects.

## 13. Verifying Asynchronous Operations

Provision, update, deprovision, or binding can be processed asynchronously if the platform sends `accepts_incomplete=true` and the broker supports async per the OSB API version.

Example request:

~~~http
PUT /v2/service_instances/orders-db-async?service_id=svc-postgresql&plan_id=plan-production&accepts_incomplete=true
X-Broker-API-Version: 2.17
Content-Type: application/json

{
  "parameters": {
    "database_name": "orders"
  }
}
~~~

When the broker accepts an async operation, the response is typically HTTP 202 and contains an `operation` token if the broker uses a token to track progress.

MockMvc assertion:

~~~java
mockMvc.perform(put("/v2/service_instances/{id}", "orders-db-async")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-production")
        .queryParam("accepts_incomplete", "true")
        .header("X-Broker-API-Version", "2.17")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestBody))
    .andExpect(status().isAccepted())
    .andExpect(jsonPath("$.operation").isNotEmpty());
~~~

Cases to verify:

| Request | Expected Behavior |
|---|---|
| Async supported and platform accepts | Returns 202 with operation reference when needed |
| Broker requires async but `accepts_incomplete` not sent | Rejected per OSB contract |
| Operation already exists from retry | Returns consistent result/operation |
| Invalid request parameters | Returns validation error, does not enqueue job |
| Worker completes | Last operation returns `succeeded` |
| Worker fails | Last operation returns `failed` with safe description |
| Operation does not belong to instance/platform | Does not leak state of other resources |

Last operation endpoint:

~~~http
GET /v2/service_instances/orders-db-async/last_operation?service_id=svc-postgresql&plan_id=plan-production&operation=op-123
X-Broker-API-Version: 2.17
~~~

Testing response state and description:

~~~java
webTestClient.get()
    .uri(uriBuilder -> uriBuilder
        .path("/v2/service_instances/{id}/last_operation")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-production")
        .queryParam("operation", "op-123")
        .build("orders-db-async"))
    .header("X-Broker-API-Version", "2.17")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.state").isEqualTo("succeeded");
~~~

HTTP completion of the initial request only confirms the broker returned an accepted response. Test the worker and operation store separately to prove the backend actually finishes; do not infer worker success solely from a 202 status.

## 14. Verifying Errors and Exception Mapping

A service broker must map business exceptions to appropriate HTTP statuses and OSB error responses. Key cases:

| Scenario | What to Verify |
|---|---|
| Malformed JSON | HTTP 400 or request error per mapping |
| Missing service ID/plan ID | Request rejected clearly |
| Non-existent service/plan | Error status per OSB contract |
| Invalid parameters | Validation error, backend not called |
| Instance missing in scope | Response leaks no other tenant's data |
| Binding ID conflict | Conflict per contract |
| Non-bindable service | Bind request rejected |
| Missing/wrong authentication | HTTP 401 |
| Caller unauthorized | HTTP 403 or response hiding resource per policy |
| Backend timeout | Error/operation state classified; no duplicate resource created |
| Unexpected error | HTTP 500 with safe description |

Example malformed body test:

~~~java
mockMvc.perform(put("/v2/service_instances/{id}", "orders-db-001")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-standard")
        .header("X-Broker-API-Version", "2.17")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{invalid-json"))
    .andExpect(status().isBadRequest());
~~~

Do not hard-code every exception to 400. Verify Spring Cloud Open Service Broker's exception handlers and the custom mappings configured by the broker. For provider errors, responses must never contain stack traces, credentials, account IDs, or internal endpoints.

## 15. Verifying the Security Filter Chain

HTTP tests should prove that OSB endpoints are protected according to the broker's configured authentication scheme.

Example with MockMvc and Spring Security Test:

~~~java
mockMvc.perform(get("/v2/catalog"))
    .andExpect(status().isUnauthorized());
~~~

If the broker uses HTTP Basic:

~~~java
mockMvc.perform(get("/v2/catalog")
        .with(httpBasic("broker-client", "test-secret")))
    .andExpect(status().isOk());
~~~

If using a JWT resource server, the `jwt()` helper from `spring-security-test` can be used when testing the filter chain:

~~~java
mockMvc.perform(get("/v2/catalog")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("BROKER_CATALOG_READ"))))
    .andExpect(status().isOk());
~~~

These are illustrative test setups; authorities and principals must match the application's converters. If the broker's security relies on custom filters or mTLS, test that exact mechanism rather than mocking an arbitrary authority.

With `WebTestClient`, `mutateWith(mockJwt())` can be used when the application uses a reactive JWT resource server. For HTTP Basic, send `headers(headers -> headers.setBasicAuth(...))`.

Tests should cover missing credentials; wrong or expired credentials; suspended platform registrations; valid principals accessing out-of-scope tenants/resources; requests with read permissions lacking mutation rights; and ensuring security filters do not accidentally block valid OSB endpoints.

If the broker enables CSRF protection, configuration for machine-to-machine OSB endpoints must be designed intentionally. Never disable CSRF application-wide merely to make one PUT test pass; distinguish between broker API endpoints and dashboard/browser endpoints.

## 16. Verifying the JSON Contract

Do not assert only status. Verify that JSON field names and structure conform to the contract.

Example provision response:

~~~json
{
  "dashboard_url": "https://dashboard.example.test/instances/ref-123",
  "operation": "op-123"
}
~~~

Example binding response:

~~~json
{
  "credentials": {
    "hostname": "postgres.example.test",
    "port": 5432,
    "username": "orders_api",
    "password": "test-only-secret"
  }
}
~~~

Assertions should check that JSON properties use exact `snake_case` per the OSB API; optional fields appear only when populated or per serializer policy; internal fields such as tenant secrets, provider account credentials, or stack traces are never returned; `credentials` is an object containing the keys clients need; `operation` is populated when an async operation needs a token; `dashboard_url` is stable and contains no secrets; and error responses expose no sensitive data.

You can use `jsonPath`, `JSONAssert`, or deserialize the response into a model and assert. When asserting on whole JSON payloads, be careful with optional fields and property ordering; JSON objects do not enforce fixed key order.

## 17. Mocking Backend Adapters, Not the HTTP Contract

An HTTP test should never call a real cloud provider or create a production database. Replace backend adapters with mocks/fakes to control outcomes and inspect invocations.

Example:

~~~java
@MockitoBean
DatabaseProviderAdapter providerAdapter;
~~~

In the test, stub the adapter to return a fake result:

~~~java
when(providerAdapter.provision(any(), any()))
    .thenReturn(new ProviderProvisionResult(
        "provider-resource-test",
        null,
        ProviderStatus.READY
    ));
~~~

Annotation names and return types must match the Spring Boot/application version. Older versions typically use `@MockBean`; newer versions may use `@MockitoBean`.

Key principles:

- Mock the provider adapter or repositories beneath the application service.
- Never mock the controller/OSB endpoint you are trying to test.
- Never mock `MockMvc` or `WebTestClient`.
- Verify the adapter is not called when validation/authentication fails.
- Use a fake state store when testing multi-step lifecycles.
- Use separate provider sandbox/contract tests for the adapter when verifying external APIs.

The goal is to test the HTTP boundary and broker orchestration while keeping external side effects controlled.

## 18. Test Data and Test Independence

HTTP tests require predictable data. Fixtures can be defined:

~~~java
static final String SERVICE_ID = "svc-postgresql";
static final String PLAN_ID = "plan-standard";
static final String INSTANCE_ID = "orders-db-test";
static final String BINDING_ID = "orders-api-binding-test";
~~~

If using a test database:

- Use a dedicated test database or Testcontainers.
- Initialize service/plan fixtures explicitly.
- Clean up or roll back data after each test using an appropriate strategy.
- Do not depend on test execution order.
- Do not reuse identical IDs if tests run in parallel and share state.
- Set up tenant/platform fixtures explicitly.
- Ensure operation state is reset between tests.

For async workflows, never rely on `Thread.sleep()` to wait for workers. Use fake workers, controllable publishers, test schedulers, or polling with timeouts. Tests must terminate deterministically and not leak background tasks into other tests.

## 19. Verifying Headers, Content Negotiation, and Version Negotiation

A broker may receive requests from platforms using different OSB API versions. Tests should verify that the `X-Broker-API-Version` header is handled accurately.

MockMvc example:

~~~java
mockMvc.perform(get("/v2/catalog")
        .header("X-Broker-API-Version", "2.17")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string(
        HttpHeaders.CONTENT_TYPE,
        containsString(MediaType.APPLICATION_JSON_VALUE)));
~~~

Depending on the serializer and server, `Content-Type` may include a charset; use a compatible matcher instead of rigid string equality when unnecessary.

Verify `Content-Type: application/json` when sending a body; `Accept: application/json` when reading responses; version headers within the range supported by the broker; missing or malformed headers handled per policy; unsupported content types rejected; responses leaking no internal headers or credentials; and CORS configured only if a dashboard/browser requires it. OSB server-to-server requests should never rely on CORS to protect the API.

## 20. Verifying WebFlux Reactive Behavior

With WebFlux, tests must verify publishers are properly subscribed and errors propagate to HTTP responses. `WebTestClient` performs the exchange and awaits the response, making it ideal for `Mono`/`Flux`.

Example reactive error test:

~~~java
webTestClient.put()
    .uri(uriBuilder -> uriBuilder
        .path("/v2/service_instances/{id}")
        .queryParam("service_id", "svc-postgresql")
        .queryParam("plan_id", "plan-standard")
        .build("invalid-instance"))
    .header("X-Broker-API-Version", "2.17")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("""
        {
          "parameters": {
            "storage_gb": -10
          }
        }
        """)
    .exchange()
    .expectStatus().isBadRequest();
~~~

Avoid calling `block()` in controllers just to make testing easier; calling `subscribe()` inside service methods which causes HTTP responses to finish before side effects; running blocking provider SDKs on the event loop; using `Thread.sleep()` to wait for reactive operations; and ignoring cancellation/timeout behavior when clients might disconnect.

If a provider client is blocking, run it on an appropriate scheduler and test timeouts/cancellation at the adapter layer. HTTP tests should verify errors map consistently, while scheduler/worker tests verify concurrency details.

## 21. When Is a Real HTTP Server Needed?

`MockMvc` and `WebTestClient` bound to the application context are usually sufficient for testing controllers and filters. Use `RANDOM_PORT` when you need to verify server/runtime-dependent behaviors:

- Embedded server and port binding.
- Network-level timeouts or connection behavior.
- Reverse proxy/header forwarding in an integration environment.
- Serialization over a real HTTP server.
- Complete security filter chain.
- Clients calling from another process or container.

Example `WebTestClient` with a real server:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class BrokerHttpServerTest {

    @Autowired
    WebTestClient client;

    @Test
    void shouldExposeCatalogOverHttp() {
        client.get()
            .uri("/v2/catalog")
            .header("X-Broker-API-Version", "2.17")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

Do not use `RANDOM_PORT` for every test because starting the server slows the suite down. Keep most HTTP contract tests in the mock environment and add a few real-server integration tests for critical boundaries.

## 22. Minimal HTTP Test Matrix for a Service Broker

A practical HTTP test suite can be organized as follows:

| Group | Key Test Cases |
|---|---|
| Catalog | Catalog returns right services, plans, bindable, and extensions |
| Provision | Sync 201, async 202, query/body/header mapping |
| Update | Parameter updates, plan transitions, and statuses/errors |
| Bind | Credentials response, bindable, ownership, and duplicate IDs |
| Unbind | Revokes right binding, retries, and response |
| Deprovision | Deletes right instance, async operation, and idempotency |
| Last operation | IN_PROGRESS, SUCCEEDED, FAILED, non-existent operation |
| Validation | Malformed JSON, missing fields, parameters violating schema |
| Authentication | Missing token, invalid token, valid principal |
| Authorization | Wrong tenant, wrong platform, read-only permissions |
| Serialization | snake_case, optional fields, error bodies |
| Version/header | Supported/unsupported OSB API versions |
| Security | No secret leaks, CSRF boundaries, and scoping |
| Reactive | Mono errors, timeouts, cancellation, and backpressure on applicable endpoints |

Do not write dozens of tests repeating the same assertion. Choose representative tests for each contract branch, plus tests for high-impact failures like cross-tenant access, credential leakage, and retries creating duplicate resources.

## 23. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using MockMvc for WebFlux apps as primary test | Does not exercise the reactive stack properly | Use WebTestClient |
| Using WebTestClient without loading broker auto-configuration | Real OSB endpoints are not tested | Use full context or import required configs |
| Testing only service methods | Misses routes, headers, JSON, and statuses | Add HTTP contract tests |
| Asserting only HTTP 200 | Fails to catch wrong response bodies | Assert statuses, headers, and JSON fields |
| Not sending `X-Broker-API-Version` | Tests diverge from real platform requests | Send appropriate version headers |
| Not checking `accepts_incomplete` | Async contract may be broken | Test both async allowed and disallowed |
| Mocking controllers instead of backends | Tests bypass the real endpoint | Mock lower-level provider adapters/service dependencies |
| Calling real cloud providers in HTTP tests | Slow, costly, and hard to reproduce | Fake/mock adapters; separate contract tests |
| Bypassing Spring Security filters | May miss authentication vulnerabilities | Keep filter chain and test credentials |
| Checking only UI/response without verifying side effects | Backend may be called wrongly or skipped | Verify adapter/repository interactions |
| Using `Thread.sleep()` for async | Flaky and slow tests | Poll with timeout or use controllable workers |
| Logging response credentials in tests | Secrets may leak into CI logs | Use test secrets and redaction |
| Sharing database fixtures across tests | Results depend on execution order | Isolate fixtures and clean up explicitly |

## 24. Key Principles to Remember

Both MockMvc and WebTestClient test a service broker's HTTP contract, but selection must follow the web stack. MockMvc is the natural choice for Spring MVC/Servlet; WebTestClient fits Spring WebFlux/reactive and can also test a real server when needed.

When implementing **SPRING_CLOUD_SERVICE_BROKER**, apply these principles:

- Identify MVC vs. WebFlux from the production configuration before choosing a test client.
- Use `@SpringBootTest` when verifying OSB auto-configuration and the full filter chain; use slice tests for narrow targets.
- Verify paths, methods, queries, headers, Content-Type, JSON, and status codes.
- Send `X-Broker-API-Version` and OSB query parameters like `accepts_incomplete` in tests.
- Test both synchronous and async provision/bind, including `last_operation`.
- Test exception mapping and the security filter chain.
- Mock provider adapters instead of provisioning real cloud resources in HTTP tests.
- Verify side effects and ensure the backend is never called when a request is rejected.
- Never log credentials or tokens.
- Use a real server in selected integration tests when network/runtime boundaries must be verified.
- Keep tests independent, deterministic, and free of sleep calls waiting on workers.

A stack-matched HTTP test suite catches integration bugs between Spring, Spring Cloud Open Service Broker, and the platform early. It proves the platform sees the exact contract, the broker secures its endpoints, and lifecycle operations reach the domain/provider layers with accurate data.
