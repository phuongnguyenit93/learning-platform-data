# Mocking the Kubernetes API Appropriately for the Client Type

## Lesson Objectives

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, a useful mock API must sit at the exact boundary the application actually calls. Applications using Fabric8, the Kubernetes Java Client, or HTTP DiscoveryClient may all deal with the concept of “services”, yet they do not share the same Java types, initialization mechanisms, or protocols across every layer.

This lesson helps you:

- Identify which client is in use and pick an appropriate mocking strategy.
- Write HTTP-level tests for a ConfigMap-reading adapter.
- Distinguish non-existent objects, missing permissions, and invalid configuration data.
- Prepare fixtures for discovery, ConfigMap, Secret, and LIST/WATCH.
- Manage mock server lifecycles when testing Spring while avoiding dependence on the host's kubeconfig.
- Identify which parts still require testing against real Kubernetes.

The code examples are hands-on reference material. They do not imply that tests have already been executed in the current repository or cluster.

## 1. Choose the Test Boundary Before Choosing the Tool

Suppose the `orders-api` application has three needs: reading configuration, finding `inventory-api`, and picking an instance to call. You can test at different boundaries:

| Goal | Real Components in Test | Mocked Components |
| --- | --- | --- |
| Business logic when inventory is unavailable | Business service | An application-defined abstraction or `DiscoveryClient` |
| Kubernetes requests and response decoding | Adapter with the real Kubernetes client | Kubernetes API over HTTP |
| Spring auto-configuration | Spring context and active starter | API matching the provider |
| HTTP DiscoveryClient | Spring Cloud Kubernetes HTTP client | Discovery Server |
| RBAC permissions, admission, controllers | Application, client, and test cluster | Only systems outside scope |

If you mock `DiscoveryClient.getInstances(...)` directly, you can verify the business branch when no instances are found. That test does not confirm the namespace, Kubernetes API path, or Service/EndpointSlice decoding.

If you point the real Kubernetes client at a simulated HTTP server, you additionally verify requests and serialization/deserialization. However, a mock server does not turn into a full Kubernetes control plane.

Write a statement before each test, such as: “The adapter returns the configuration version from the ConfigMap in the passed namespace, without turning a 403 error into a not-found result.” That statement determines the required fixtures and assertions.

## 2. Identify the Right Client Family

Spring Cloud Kubernetes has discovery implementations based on Fabric8, the Kubernetes Java Client, and HTTP DiscoveryClient. HTTP DiscoveryClient is designed to call Spring Cloud Kubernetes Discovery Server. See [DiscoveryClient types](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

| Signs in Dependencies or Java Types | Direct HTTP Target | Suitable Mocking Approach |
| --- | --- | --- |
| `spring-cloud-starter-kubernetes-fabric8...`, `io.fabric8.kubernetes.client.KubernetesClient` | Kubernetes API | Fabric8 Kubernetes Mock Server or HTTP server with compatible contract |
| `spring-cloud-starter-kubernetes-client...`, `io.kubernetes.client.openapi.ApiClient` | Kubernetes API | MockWebServer/WireMock or compatibility-verified mock API |
| `spring-cloud-starter-kubernetes-discoveryclient` | Spring Cloud Kubernetes Discovery Server | Discovery Server API stub |
| Uses Service DNS only | DNS and Service network path | Test at the appropriate network layer; Kubernetes API mock may be unnecessary |

The two types `io.fabric8.kubernetes.api.model.ConfigMap` and `io.kubernetes.client.openapi.models.V1ConfigMap` are not directly interchangeable. A Fabric8 client initialization annotation also does not automatically create an `ApiClient` for the Kubernetes Java Client.

The Fabric8 server speaks HTTP, so in principle another client could call it. That capability must be verified per endpoint and protocol needed; do not infer full compatibility just because one GET request succeeds.

Do not add both starter families to the same application solely to use one family's mock utilities. Doing so can alter the classpath and auto-configuration that the test is trying to verify.

## 3. Preparing Dependencies and Versions

The examples below use Java 17 or higher and JUnit Jupiter configured in the test project. The two client branches are **two separate options** that can be practiced in separate test modules.

Reference API baselines:

| Example Branch | Baseline for Reading Code and Checking Signatures |
| --- | --- |
| Fabric8 | Kubernetes Client/Mock Server `7.4.0` |
| Kubernetes Java Client | `client-java` `22.0.0`, request-builder style ending with `execute()` |
| HTTP mock for Java Client branch | MockWebServer `4.12.0`, package `okhttp3.mockwebserver` |

These are illustrative baselines, not requirements to upgrade or downgrade a Spring application's dependencies. In a real project, keep client and test library versions compatible with your active BOM/release train. When using a different MockWebServer generation, check both Maven coordinates and import packages.

For Fabric8, the test dependency must match the client version:

```xml
<dependency>
    <groupId>io.fabric8</groupId>
    <artifactId>kubernetes-server-mock</artifactId>
    <version>7.4.0</version>
    <scope>test</scope>
</dependency>
```

The example assumes matching `io.fabric8:kubernetes-client` is already on the classpath along with the HTTP implementation required by the client.

For the standalone Kubernetes Java Client branch:

```xml
<dependency>
    <groupId>io.kubernetes</groupId>
    <artifactId>client-java</artifactId>
    <version>22.0.0</version>
</dependency>
<dependency>
    <groupId>com.squareup.okhttp3</groupId>
    <artifactId>mockwebserver</artifactId>
    <version>4.12.0</version>
    <scope>test</scope>
</dependency>
```

Do not mix those exact numbers into an application with different dependency management and then mistake library linkage errors for Kubernetes errors. Inspect the dependency tree and API signatures first.

## 4. Defining a Shared Contract for the ConfigMap Reader Example

We need to read the key `demo.config-version` from ConfigMap `orders-api` in namespace `test`. This is a convention defined by the sample application.

Desired contract:

| Response | Adapter Outcome |
| --- | --- |
| 200, with non-empty key | `Optional.of(value)` |
| 404 for the requested ConfigMap | `Optional.empty()` |
| 200, missing key or whitespace-only key | `IllegalStateException` |
| 401/403 or other HTTP error | Propagates client error, preserving cause details |

Do not collapse every error into “not found”. If 403 turns into an empty Optional, the business layer might silently fall back to default configuration and hide an authorization failure.

Successful HTTP response fixture:

```json
{
  "apiVersion": "v1",
  "kind": "ConfigMap",
  "metadata": {
    "name": "orders-api",
    "namespace": "test",
    "resourceVersion": "12"
  },
  "data": {
    "demo.config-version": "cfg-02"
  }
}
```

This is a fixture for **a single-key reader adapter**, not a Spring PropertySource test. Testing `application.yaml` inside a ConfigMap, profiles, and property precedence must be performed at the Spring integration layer.

## 5. Fabric8 Branch: Using the Real Client with Kubernetes Mock Server

### 5.1. Adapter Under Test

Example `Fabric8ConfigVersionReader` class:

```java
package example.k8stest;

import io.fabric8.kubernetes.api.model.ConfigMap;
import io.fabric8.kubernetes.client.KubernetesClient;
import java.util.Optional;

public final class Fabric8ConfigVersionReader {
    private final KubernetesClient client;

    public Fabric8ConfigVersionReader(KubernetesClient client) {
        this.client = client;
    }

    public Optional<String> read(String namespace, String name) {
        ConfigMap configMap = client.configMaps()
            .inNamespace(namespace)
            .withName(name)
            .get();

        if (configMap == null) {
            return Optional.empty();
        }

        String value = configMap.getData() == null
            ? null
            : configMap.getData().get("demo.config-version");

        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "ConfigMap lacks demo.config-version");
        }
        return Optional.of(value);
    }
}
```

On this read path, Fabric8 can represent a 404 resource as `null`. Errors such as 403 still propagate as exceptions; the adapter does not catch them broadly and return an empty Optional.

### 5.2. Expectations Mode for Specific Responses

Fabric8 offers expectations mode and CRUD mode. Expectations suit pinning paths, HTTP codes, and responses; CRUD maintains resource state in memory. See [Mocking Kubernetes in Fabric8 7.4.0](https://github.com/fabric8io/kubernetes-client/blob/v7.4.0/README.md#mocking-kubernetes).

```java
package example.k8stest;

import io.fabric8.kubernetes.api.model.ConfigMapBuilder;
import io.fabric8.kubernetes.api.model.StatusBuilder;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.KubernetesClientException;
import io.fabric8.kubernetes.client.server.mock.EnableKubernetesMockClient;
import io.fabric8.kubernetes.client.server.mock.KubernetesMockServer;
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

@EnableKubernetesMockClient(https = false, crud = false)
class Fabric8ConfigVersionReaderTest {
    KubernetesMockServer server;
    KubernetesClient client;

    @Test
    void readsVersionFromRequestedNamespace() {
        server.expect().get()
            .withPath("/api/v1/namespaces/test/configmaps/orders-api")
            .andReturn(200, new ConfigMapBuilder()
                .withNewMetadata()
                    .withName("orders-api")
                    .withNamespace("test")
                .endMetadata()
                .addToData("demo.config-version", "cfg-02")
                .build())
            .once();

        var reader = new Fabric8ConfigVersionReader(client);

        assertEquals(Optional.of("cfg-02"),
            reader.read("test", "orders-api"));
    }

    @Test
    void representsMissingConfigMapAsEmpty() {
        server.expect().get()
            .withPath("/api/v1/namespaces/test/configmaps/orders-api")
            .andReturn(404, new StatusBuilder()
                .withCode(404)
                .withReason("NotFound")
                .withStatus("Failure")
                .withMessage("ConfigMap absent in this test")
                .build())
            .once();

        var reader = new Fabric8ConfigVersionReader(client);

        assertTrue(reader.read("test", "orders-api").isEmpty());
    }

    @Test
    void preservesForbiddenAsAnError() {
        server.expect().get()
            .withPath("/api/v1/namespaces/test/configmaps/orders-api")
            .andReturn(403, new StatusBuilder()
                .withCode(403)
                .withReason("Forbidden")
                .withStatus("Failure")
                .withMessage("Read forbidden in this test")
                .build())
            .once();

        var reader = new Fabric8ConfigVersionReader(client);

        KubernetesClientException error = assertThrows(
            KubernetesClientException.class,
            () -> reader.read("test", "orders-api"));

        assertEquals(403, error.getCode());
    }
}
```

The annotation injects client/server instances into the matching fields and manages their lifecycle. The example explicitly chooses HTTP via `https = false` to focus on the data-reading contract; TLS tests need dedicated configuration and assertions. See [reference version annotation](https://github.com/fabric8io/kubernetes-client/blob/v7.4.0/junit/kubernetes-server-mock/src/main/java/io/fabric8/kubernetes/client/server/mock/EnableKubernetesMockClient.java).

The 200 test also catches wrong paths or namespaces because the success response is bound only to the declared request. The 404 test in particular needs actual request verification: a request that misses an expectation can also receive a 404 from the mock. When expanding the test suite, use request logging/verification from your exact mock version to tell these two 404 sources apart.

Add a 200 missing-key test to verify the adapter's data policy. Do not only check that the client received some object.

### 5.3. CRUD Mode When State and Namespace Isolation Are Needed

When the goal is reading created data, you do not need expectations for every GET. The following example checks that resources with the same name in two namespaces do not collide:

```java
package example.k8stest;

import io.fabric8.kubernetes.api.model.ConfigMapBuilder;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.server.mock.EnableKubernetesMockClient;
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@EnableKubernetesMockClient(https = false, crud = true)
class Fabric8NamespaceIsolationTest {
    KubernetesClient client;

    @Test
    void readsConfigOnlyFromTheRequestedNamespace() {
        seed("test", "cfg-test");
        seed("other", "cfg-other");

        var reader = new Fabric8ConfigVersionReader(client);

        assertEquals(Optional.of("cfg-test"),
            reader.read("test", "orders-api"));
        assertEquals(Optional.of("cfg-other"),
            reader.read("other", "orders-api"));
    }

    private void seed(String namespace, String version) {
        client.configMaps().inNamespace(namespace)
            .resource(new ConfigMapBuilder()
                .withNewMetadata()
                    .withName("orders-api")
                    .withNamespace(namespace)
                .endMetadata()
                .addToData("demo.config-version", version)
                .build())
            .create();
    }
}
```

CRUD mode reduces fixture setup, yet its handling of namespaces, validation, and controllers is not equivalent to a real cluster. The test above proves the adapter picks the namespace within mock scope; it does not prove Namespaces or RoleBindings are deployed properly.

Separate expectations mode and CRUD mode into classes with clear purposes. Mixing a stateful dispatcher with ad-hoc expectations without understanding precedence easily creates hard-to-explain tests.

## 6. Kubernetes Java Client Branch: Pointing ApiClient to an HTTP Mock

### 6.1. Adapter Using Kubernetes Java Client Types

```java
package example.k8stest;

import io.kubernetes.client.openapi.ApiException;
import io.kubernetes.client.openapi.apis.CoreV1Api;
import io.kubernetes.client.openapi.models.V1ConfigMap;
import java.util.Optional;

public final class OfficialConfigVersionReader {
    private final CoreV1Api api;

    public OfficialConfigVersionReader(CoreV1Api api) {
        this.api = api;
    }

    public Optional<String> read(String namespace, String name)
            throws ApiException {
        try {
            V1ConfigMap configMap = api
                .readNamespacedConfigMap(name, namespace)
                .execute();

            if (configMap == null) {
                throw new IllegalStateException(
                    "API returned no ConfigMap body");
            }

            String value = configMap.getData() == null
                ? null
                : configMap.getData().get("demo.config-version");

            if (value == null || value.isBlank()) {
                throw new IllegalStateException(
                    "ConfigMap lacks demo.config-version");
            }
            return Optional.of(value);
        } catch (ApiException error) {
            if (error.getCode() == 404) {
                return Optional.empty();
            }
            throw error;
        }
    }
}
```

The signature in the example uses the request-builder style of the reference version; other client generations may have different signatures. Cross-check [CoreV1Api 22.0.0](https://github.com/kubernetes-client/java/blob/v22.0.0/kubernetes/src/main/java/io/kubernetes/client/openapi/apis/CoreV1Api.java).

In this branch, the adapter handles `ApiException` with code 404 explicitly. The external contract matches the Fabric8 branch even though the clients represent responses differently.

### 6.2. Tests Verifying Both Data and Requests

The example below makes only one synchronous call per test, so a response queue works. Each test gets its own server, random port, and finite timeouts.

```java
package example.k8stest;

import io.kubernetes.client.openapi.ApiClient;
import io.kubernetes.client.openapi.ApiException;
import io.kubernetes.client.openapi.apis.CoreV1Api;
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OfficialConfigVersionReaderTest {
    private MockWebServer server;
    private ApiClient apiClient;
    private OfficialConfigVersionReader reader;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();

        String rootUrl = server.url("/").toString();
        apiClient = new ApiClient()
            .setBasePath(rootUrl.substring(0, rootUrl.length() - 1))
            .setConnectTimeout(1000)
            .setReadTimeout(1000);

        reader = new OfficialConfigVersionReader(
            new CoreV1Api(apiClient));
    }

    @AfterEach
    void tearDown() throws Exception {
        if (apiClient != null) {
            apiClient.getHttpClient().dispatcher().cancelAll();
            apiClient.getHttpClient().connectionPool().evictAll();
            apiClient.getHttpClient().dispatcher()
                .executorService().shutdownNow();
        }
        if (server != null) {
            server.shutdown();
        }
    }

    @Test
    void readsAndDecodesTheVersion() throws Exception {
        server.enqueue(json(200, """
            {
              "apiVersion": "v1",
              "kind": "ConfigMap",
              "metadata": {
                "name": "orders-api",
                "namespace": "test",
                "resourceVersion": "12"
              },
              "data": {"demo.config-version": "cfg-02"}
            }
            """));

        assertEquals(Optional.of("cfg-02"),
            reader.read("test", "orders-api"));

        assertConfigReadRequest();
    }

    @Test
    void represents404AsEmpty() throws Exception {
        server.enqueue(json(404, status(404, "NotFound")));

        assertTrue(reader.read("test", "orders-api").isEmpty());

        assertConfigReadRequest();
    }

    @Test
    void doesNotHide403AsMissingConfiguration() throws Exception {
        server.enqueue(json(403, status(403, "Forbidden")));

        ApiException error = assertThrows(ApiException.class,
            () -> reader.read("test", "orders-api"));

        assertEquals(403, error.getCode());
        assertConfigReadRequest();
    }

    private void assertConfigReadRequest() throws Exception {
        RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);
        assertNotNull(request, "Expected a request to the mock API");
        assertEquals("GET", request.getMethod());
        assertEquals(
            "/api/v1/namespaces/test/configmaps/orders-api",
            request.getPath());
        assertEquals(1, server.getRequestCount());
    }

    private static MockResponse json(int code, String body) {
        return new MockResponse()
            .setResponseCode(code)
            .setHeader("Content-Type", "application/json")
            .setBody(body);
    }

    private static String status(int code, String reason) {
        return """
            {
              "apiVersion": "v1",
              "kind": "Status",
              "status": "Failure",
              "code": %d,
              "reason": "%s",
              "message": "Synthetic API response for this test"
            }
            """.formatted(code, reason);
    }
}
```

`new ApiClient()` here is configured directly against the mock instead of calling a helper that auto-discovers kubeconfig or in-cluster info. Setting the base path and timeouts follows the [ApiClient API](https://github.com/kubernetes-client/java/blob/v22.0.0/kubernetes/src/main/java/io/kubernetes/client/openapi/ApiClient.java).

Shutting down the executor/connection pool is appropriate only because the test owns its own client. If the application uses a shared HTTP client, that resource's owner must manage its lifecycle; do not shut it down from another test running in parallel.

MockWebServer supports scripted responses and request inspection; see [version 4.12.0 documentation](https://github.com/square/okhttp/blob/parent-4.12.0/mockwebserver/README.md). Never call `takeRequest()` without a timeout in a test where the request might not arrive, as it can hang indefinitely.

### 6.3. When to Switch from a Queue to a Dispatcher?

If a Spring context starts multiple listers, runs health checks, or opens watches, request ordering can shift. A queue expecting “first response is for ConfigMap, second response is for Service” becomes brittle.

In that case, use a `Dispatcher` routed by:

- HTTP method.
- Parsed path.
- Namespace.
- Meaningful query parameters such as `labelSelector`, `watch`, or `resourceVersion`.

Do not hardcode exact full query-string comparisons if parameter ordering is not part of the contract under test. Unrecognized requests should receive an explicit failure response and appear in diagnostics; do not return 200 for every path.

If the test has legitimate background requests, replace a “strictly one request” assertion with assertions on the target request and appropriate invariants. Do not copy a synchronous adapter test's request-count assertions directly onto a full Spring context test.

## 7. Fixtures Must Match the Resource and Operation

### 7.1. GET on a Single Object Differs from LIST

| Operation | Typical Path | Response Type |
| --- | --- | --- |
| Read ConfigMap | `/api/v1/namespaces/test/configmaps/orders-api` | `ConfigMap` |
| List ConfigMaps | `/api/v1/namespaces/test/configmaps` | `ConfigMapList` |
| List Services | `/api/v1/namespaces/test/services` | `ServiceList` |
| List Endpoints | `/api/v1/namespaces/test/endpoints` | `EndpointsList` |
| List EndpointSlices | `/apis/discovery.k8s.io/v1/namespaces/test/endpointslices` | `EndpointSliceList` |

Do not return a single ConfigMap for a LIST request. An empty LIST fixture still needs the proper list wrapper structure, for example:

```json
{
  "apiVersion": "v1",
  "kind": "ConfigMapList",
  "metadata": {"resourceVersion": "12"},
  "items": []
}
```

Some client initialization paths also call `/version`, `/api`, `/apis`, or API group discovery endpoints. Inspect actual requests made by the active client/release and add fixtures accordingly. Do not assert that every client always follows the same startup sequence.

### 7.2. Discovery Data Needs Valid Relationships

When integration-testing DiscoveryClient, craft fixtures with realistic domain relationships:

- Service `inventory-api` resides in the target namespace.
- Ports have the right name/protocol, especially when the Service exposes multiple ports.
- Endpoints or EndpointSlices contain matching addresses and ports.
- Ready/not-ready states reflect the test scenario.
- Pod/metadata objects are supplied if the implementation reads them additionally.
- Resources in other namespaces or with non-matching labels are filtered out as designed.

Creating a Service in a mock does not make a controller automatically generate Endpoints or EndpointSlices. You must provide the dependent fixtures or use an environment with real controllers.

A meaningful discovery test should verify that returned instances have the expected host, port, service ID, and namespace. Checking only “list is not empty” can miss returning the wrong service.

### 7.3. Secrets Must Be Mocked in API Response Shape

Secret fixtures must use synthetic data only. Secret read responses use `data` with base64-encoded values; do not assume the API returns the input field `stringData`.

Example of a test value that is not a real secret:

```json
{
  "apiVersion": "v1",
  "kind": "Secret",
  "metadata": {"name": "orders-api-test", "namespace": "test"},
  "type": "Opaque",
  "data": {"sample": "dGVzdC1vbmx5"}
}
```

Check the Java data type of the model in the chosen client before decoding. Do not assume every library returns the same type, and do not base64-decode twice. For Fabric8, cross-check the [reference version Secret model](https://github.com/fabric8io/kubernetes-client/blob/v7.4.0/kubernetes-model-generator/kubernetes-model-core/src/generated/java/io/fabric8/kubernetes/api/model/Secret.java).

When a test fails, diagnostics should mention the key name or error category; there is no need to print the entire Secret value.

## 8. Initializing the Mock at the Right Time in Spring Tests

A typical lifecycle:

```text
Start mock server
  -> register fixtures for the startup phase
  -> provide URL/namespace to the right provider
  -> create or start the Spring context
  -> wait for cache/informers to become ready if applicable
  -> invoke the behavior under test
  -> verify results and recorded requests
  -> stop background tasks, context/clients, and mock server
```

### 8.1. Regular Client Beans

For beans created in the main context, a test configuration can inject the right `KubernetesClient` or `ApiClient` into the target bean. If you merely mark a test bean `@Primary`, you still have to verify that consumers pick up that bean; do not assume one low-level bean replaces every internal starter client.

Spring supports `@DynamicPropertySource` to supply dynamic values from external resources. The method must be static and accept a `DynamicPropertyRegistry`. See [dynamic property sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html).

Conceptual example for a **test-defined property**:

```java
@DynamicPropertySource
static void apiProperties(DynamicPropertyRegistry registry) {
    registry.add("test.kubernetes-api-url",
        () -> mockServer.url("/").toString());
}
```

The example assumes `mockServer` is already started and alive when the context evaluates the supplier. The `test.kubernetes-api-url` property is not a built-in Spring Cloud Kubernetes auto-configuration property. A test bean must read it and configure `ApiClient.setBasePath(...)` or Fabric8's URL, depending on the client.

### 8.2. Config Data or Bootstrap Is an Earlier Boundary

If you are testing ConfigMap loading via `spring.config.import: "kubernetes:"`, requests may occur while preparing the `Environment`, before regular test beans are created. Registering a mock client in `@BeforeEach` may be too late.

Ensure the server, fixtures, and provider configuration exist before the loader initializes its client. Do not assume `@Primary` in the main context or every dynamic property hook intercepts every bootstrap path; verify with requests recorded at the mock.

Choose Config Data or bootstrap matching your release rather than mixing both to work around test failures. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

A PropertySource test should set different values in default configuration vs. the ConfigMap, then assert the effective value. If both use `cfg-02`, the test can pass even if the loader never called the API. When testing configuration-loading failures, fail-fast/optional settings must reflect real policy.

### 8.3. Context Caching and Parallel Execution

Spring may reuse contexts across tests. If the previous test class's server stopped while the cached context still holds the old URL, subsequent tests can fail intermittently.

Align server lifecycles with context lifecycles. Use isolated contexts or dirty the context when endpoints/fixtures change in cache-incompatible ways. Parallel tests need separate namespaces/resource names or separate servers; do not share a stateful response queue unintentionally.

## 9. LIST/WATCH Needs Change Scenarios, Not Just a Single GET Response

Informers typically perform a list and then watch for changes. Fixtures must describe both initial state and subsequent events. With JSON watch over HTTP, each event is a JSON object on the stream; do not switch it to SSE arbitrarily.

Example event stream for a ConfigMap:

```json
{"type":"ADDED","object":{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"orders-api","namespace":"test","resourceVersion":"13"},"data":{"demo.config-version":"cfg-01"}}}
{"type":"MODIFIED","object":{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"orders-api","namespace":"test","resourceVersion":"14"},"data":{"demo.config-version":"cfg-02"}}}
```

The scenario must specify which `resourceVersion` the preceding LIST returned, which query parameters the watch request uses, and when the stream closes. Stale resource handling may trigger a relist upon `410 Gone`. Cross-check [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

Do not only assert that the mock emitted an event. Assert the state observed by the consumer afterward, such as discovery removing an endpoint or a configuration bean receiving the new version via the supported refresh mechanism.

For asynchronous state, wait conditionally with a deadline; do not use fixed `Thread.sleep(...)` calls assuming caches have updated. When tearing down tests, close watches/informers before stopping the server to prevent unwanted reconnect loops.

## 10. HTTP DiscoveryClient Needs a Mock Discovery Server

If the application uses HTTP DiscoveryClient, the caller speaks directly to Discovery Server. Stubbing Kubernetes `/api/v1/...` at the Discovery Server URL violates the contract.

Discovery Server exposes endpoints such as `/apps` and `/apps/{name}`. Payloads follow the server's service/instance contract rather than raw Kubernetes `ServiceList` objects. See [Discovery Server endpoints](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-discoveryserver.html).

Separate test goals:

| Goal | Organization |
| --- | --- |
| Caller decodes instance list | Mock HTTP Discovery Server |
| Discovery Server converts Kubernetes resources into instances | Run server implementation against an appropriate mock Kubernetes API |
| Caller and server release compatibility | Contract testing or running both with pinned versions |
| Discovery uses a ServiceAccount with right permissions | Test server on a test cluster |

When the caller receives 403 from Discovery Server, that is not automatically a caller Kubernetes RBAC error. It may be HTTP authorization at the server tier. To diagnose RBAC, inspect requests from Discovery Server to the Kubernetes API.

## 11. Extending to LoadBalancer and Configuration Watcher

### 11.1. Spring Cloud LoadBalancer

If testing only instance selection algorithms or empty-list handling, mocking the instance-supplying abstraction may suffice. If testing instance sourcing from Kubernetes, keep the real DiscoveryClient and provide matching API fixtures.

A target-selection test needs to observe the chosen host/port or a business server receiving requests. Do not call synthetic Pod IPs from a fixture expecting a real server behind them. Spin up a dedicated test HTTP backend when the goal includes network calls.

Do not demand strict round-robin selection from every implementation unless that is a configured contract. Assert what matters to the application: selecting only valid instances, using the right port, and handling errors per policy.

### 11.2. Configuration Watcher

Part of the chain can be tested with mocks: ConfigMap/Secret events are recognized, mapped to the target application, and trigger refresh requests at the expected path. The backend receiving refresh is a separate HTTP server from the Kubernetes API mock.

Tests must distinguish:

- Mock API emits an event.
- Watcher processes the event and sends a notification.
- Spring instance receives the notification.
- Configuration values actually change in request-serving beans.

Asserting “a refresh POST was sent” proves only one link in the chain. Pod file mounts, kubelet sync, and end-to-end refresh behavior require appropriately scoped tests.

If your architecture updates configuration solely via rollouts and does not deploy Watcher, do not add Watcher mocks to every test suite.

## 12. Designing Failures and Retries for Meaningful Tests

| Scenario | What to Verify |
| --- | --- |
| 200 with empty list | Distinguish zero instances from API access errors |
| 404 for required resource | Verify missing-config-source policy is right |
| 401/403 | Error is preserved or mapped to a clear domain error |
| 429/5xx | Bounded retries, and behavior after retries exhaust |
| Malformed JSON or missing required key | Not silently treated as valid data |
| Slow response / dropped connection | Finite timeout and error without hanging |
| Request to wrong namespace | Mock does not accidentally return a success fixture |
| Closed or failing watch | Clean resource closure and recovery per tested policy |

Clients may have default retries. If an expectation for 500 uses `once()`, the retry attempt might hit a 404 because no matching response remains, misleading your diagnosis. Fabric8 documents this in its [FAQ on failure scenario tests](https://github.com/fabric8io/kubernetes-client/blob/main/doc/FAQ.md#why-are-my-tests-for-failure-scenarios-4xx5xx-running-slow).

Separate the two goals:

- Error-mapping tests: configure retries appropriately so the target error code is clearly observed.
- Retry tests: supply the full sequence of responses and assert attempt counts/deadlines per the chosen policy.

Do not alter global retry settings via system properties and forget to restore them, making other test classes order-dependent. When shared JVM configuration must change, isolate the lifecycle or process.

## 13. What Mocks Cannot Prove

HTTP mock tests catch request and response-handling bugs early. They cannot conclude that the following work properly on a deployed system:

- Roles/RoleBindings actually permit the ServiceAccount to read resources.
- API server admission, schema validation, and field ownership.
- Controllers creating EndpointSlices from Service selectors.
- Kubelet projecting ConfigMaps/Secrets, including update propagation delay.
- Service DNS, NetworkPolicies, and Pod connectivity.
- Full compatibility with the target Kubernetes version.

Returning 403 from a mock only proves how the application reacts to 403. It does not check whether RBAC rules specify the right API group, namespace, or verbs.

Pick the environment tier by goal: mocks for fast feedback; a real API server for required API semantics; a test cluster for controllers, networking, and Pods. An environment with only an API server/etcd still lacks kubelet, DNS, and full controllers.

## 14. Diagnosing a Failing Test

When a mock test fails, check in order:

1. **Right client?** Compare dependencies, bean types, and initialized providers.
2. **Right URL?** Requests must hit the mock's loopback/port, not the machine's kubeconfig.
3. **Right timing?** Were the server and fixtures ready before bootstrap/Config Data?
4. **Right endpoint?** Distinguish GET/LIST/WATCH, core API, and API groups.
5. **Right request?** Are namespace, selectors, query parameters, and headers accurate?
6. **Right body?** Do Object/List/Status, `kind`, `metadata`, and `data` match expected structure?
7. **Background requests or retries?** Are they consuming queued responses?
8. **Right assertions?** Are you testing application behavior or merely testing the fixture?
9. **Resources closed?** Do clients, watches, executors, or contexts retain stale state?

Keep enough request logging to pinpoint failures. Never widen an expectation just to make a test pass if doing so hides a wrong namespace or path.

## 15. Exercises and Completion Criteria

Practice with **one** client family that your application uses:

1. Run the 200, 404, and 403 scenarios for the ConfigMap-reading adapter; verify requests target the right namespace.
2. Add a 200 scenario missing `demo.config-version` and prove it is not interpreted as a non-existent resource.
3. Create identically named ConfigMaps in two namespaces with distinct values; test isolation.
4. For discovery, create a multi-port Service and matching endpoint fixtures; verify host/port selection matches configuration.
5. If using informers, stage an initial LIST followed by a MODIFIED event; wait conditionally and assert the consumer result.
6. Write down one test requiring a real cluster, such as verifying a RoleBinding or a Service selector generating EndpointSlices.

A test suite meets this lesson's goals when:

- The real client matches the application's provider; test dependencies do not accidentally alter architecture.
- Endpoints, namespaces, and fixtures are declared explicitly without relying on a personal cluster.
- Assertions cover valid data, missing data, and permission errors.
- Timeouts, retries, background requests, and resource lifecycles are controlled.
- Test results state clearly what they prove and what remains uncovered.
- Spring, LoadBalancer, or Watcher integration tests are added only when those features are actually used.

When reviewing a test, try changing the namespace, path, or 403 status in the fixture. If the test still passes when it ought to catch the change, its boundary or assertions need sharpening.
