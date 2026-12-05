# Separating Unit Tests, Integration Tests, and In-Cluster Testing

## Objectives and Use Cases

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, we need to answer two questions: which bugs should be caught directly in the JVM, and which behaviors can only be proven when the application interacts with real Kubernetes?

An application might calculate quotes correctly yet fail to read a ConfigMap due to missing RBAC. It might also read a Service via the API yet fail to call a Pod because of port or network configuration. Putting every case into a large in-cluster test suite makes feedback slow and root-cause analysis difficult; using only mocks misses critical deployment errors.

This lesson guides how to divide test scope for DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, and Pod health. The Java examples use JUnit Jupiter, Spring Boot 3.5.x, and Spring Cloud Kubernetes 3.3.x mechanisms. The project must choose a compatible Spring Cloud BOM and manage test dependency versions consistently.

After this lesson, you will be able to:

- Classify tests based on real components, substituted components, and the boundary under test.
- Write business unit tests without Spring or Kubernetes.
- Use integration tests to verify adapters, configuration, and communication contracts.
- Select a high-value cluster test set, complete with wait conditions and failure evidence.
- Separate pipelines so the fast test suite does not silently depend on cluster credentials.

## 1. Three Concepts Not on the Same Axis

**Unit test** and **integration test** describe the scope of behavior or components being tested. **In-cluster** describes the execution environment or target environment. Therefore, these are not three mutually exclusive groups.

An integration test can run in the JVM on a laptop, calling a local mock server or calling a real Kubernetes API. A test runner running inside a Kubernetes Job might also run only unit tests; being inside a Pod does not automatically make that test verify Kubernetes.

To coordinate work, the development team can agree on three practical suites:

| Test Suite | Primary Real Components | Substituted Components | Main Question |
| --- | --- | --- | --- |
| Unit | Business class or small policy | Gateway/clock/data source as needed | Are the processing rules correct? |
| Integration without cluster | Spring context or an adapter with its communication library | Simulated HTTP server, Kubernetes API, or dependent service | Are these components wired together correctly? |
| Integration/system with real cluster | Application image, manifests, API server, ServiceAccount, and cluster components needed for the scenario | Only systems outside the defined scope | Does the application work properly with this deployment? |

When recording results, describe both axes, for example:

- “Quote calculation unit test, without starting Spring.”
- “HTTP adapter integration test, responses provided by MockRestServiceServer.”
- “Discovery integration test: application and test runner execute in a kind cluster.”
- “API integration test: runner outside the cluster, does not test inter-Pod DNS.”

Annotation names, mock counts, or file locations are not enough for classification. What matters is **which real components were executed and how far conclusions can be drawn**.

## 2. Choosing the Test Layer by the Bug You Want to Catch

Suppose `checkout-service` calls `catalog`, reads configuration, and is deployed with Spring Cloud Kubernetes:

| Feature/Risk | Suitable Unit Test | Integration Without Cluster | Testing with Real Cluster |
| --- | --- | --- | --- |
| Total calculation, quantity check | Inputs, calculation rules, missing product case | Request/response conversion and required wiring | A few smoke flows to confirm deployment |
| DiscoveryClient | Application policy when no instance exists or data is invalid | Mapping and error handling via adapter; can use simulated API | Namespace, Service/EndpointSlice, informer/cache, and list/watch permissions |
| ConfigMap | Processing already-provided configuration values | Binding, data types, precedence, and chosen loading path | Correct name/namespace, API or volume source, and corresponding RBAC |
| Secret | Rules for using fake credentials | Binding and behavior when test data is missing | Secret provisioning method, mount/API, permissions, and read scope |
| LoadBalancer | Application's custom policy, if any | HTTP client configuration, no-instance error, response contract | Selecting an actual target and calling it over the deployment network/port |
| Configuration Watcher | Logic reacting to new values | Whether the consumer rebinds/refreshes properly with the chosen strategy | Watching changes, sending notifications, and observing new values in the running application |
| Pod Health | Custom health policy | Application endpoint/readiness content | Kubelet probes, Ready state, and effect on serving endpoints |

There is no need to write new tests just to re-verify a one-line getter or an internal library algorithm that the application does not change. Choose cases that can catch configuration, contract, or rule bugs owned by the project.

If the application only uses Kubernetes DNS to call a Service, adding DiscoveryClient tests is not mandatory. If it does not use the watcher or does not read Secrets via the API, do not enable those features just to pad the test checklist.

## 3. Unit Tests: Testing Business Logic Without Bringing Kubernetes In

Separate fetching product prices from calculating quotes using an interface. Each public class below belongs in its corresponding file, in package `com.example.testing`.

`CatalogGateway.java`:

```java
package com.example.testing;

import java.math.BigDecimal;
import java.util.Optional;

public interface CatalogGateway {
    Optional<BigDecimal> unitPrice(String sku);
}
```

`QuoteService.java`:

```java
package com.example.testing;

import java.math.BigDecimal;

public final class QuoteService {

    private final CatalogGateway catalogGateway;

    public QuoteService(CatalogGateway catalogGateway) {
        this.catalogGateway = catalogGateway;
    }

    public BigDecimal total(String sku, int quantity) {
        if (quantity < 1) {
            throw new IllegalArgumentException("quantity must be >= 1");
        }

        BigDecimal price = catalogGateway.unitPrice(sku)
                .orElseThrow(() ->
                        new IllegalStateException("Product not found: " + sku));

        return price.multiply(BigDecimal.valueOf(quantity));
    }
}
```

`QuoteServiceTest.java`:

```java
package com.example.testing;

import java.math.BigDecimal;
import java.util.Optional;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Tag("unit")
class QuoteServiceTest {

    @Test
    void calculatesTotalFromPriceAndQuantity() {
        CatalogGateway catalog = sku ->
                Optional.of(new BigDecimal("120000.00"));
        QuoteService service = new QuoteService(catalog);

        assertThat(service.total("spring-book", 3))
                .isEqualByComparingTo("360000.00");
    }

    @Test
    void rejectsInvalidQuantityBeforeLookingUpProduct() {
        CatalogGateway catalog = sku -> {
            throw new AssertionError("Must not look up price for invalid quantity");
        };
        QuoteService service = new QuoteService(catalog);

        assertThatThrownBy(() -> service.total("spring-book", 0))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void reportsMissingProductInsteadOfInventingPrice() {
        QuoteService service =
                new QuoteService(sku -> Optional.empty());

        assertThatThrownBy(() -> service.total("missing", 1))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("missing");
    }
}
```

The test suite verifies monetary amounts, meaningful input validation order, and behavior when a product is missing. It does not need `@SpringBootTest`, profiles, kubeconfig, Kubernetes mocks, or containers.

Using lambda stubs here is clear enough; Mockito is not required for every dependency. If a clock, random generator, or time data is needed, pass them in so tests can control them.

These tests **do not yet prove** that the catalog URL is right, JSON is decoded properly, discovery has instances, or the ServiceAccount has sufficient permissions. Those are different boundaries.

## 4. Integration Tests: Verifying Adapters and HTTP Contracts

An HTTP adapter can have the wrong path, wrong data type, or turn a server error into “product not found”. Those bugs are not caught by a price stub in a unit test.

### Adapter Used in the Example

`HttpCatalogGateway.java`:

```java
package com.example.testing;

import java.math.BigDecimal;
import java.util.Optional;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClient;

@Component
public class HttpCatalogGateway implements CatalogGateway {

    private final RestClient client;

    public HttpCatalogGateway(
            RestClient.Builder builder,
            @Value("${catalog.base-url}") String baseUrl) {
        this.client = builder.baseUrl(baseUrl).build();
    }

    @Override
    public Optional<BigDecimal> unitPrice(String sku) {
        try {
            PriceResponse response = client.get()
                    .uri("/products/{sku}", sku)
                    .retrieve()
                    .body(PriceResponse.class);

            if (response == null || response.unitPrice() == null) {
                throw new IllegalStateException("Catalog response is missing price");
            }

            return Optional.of(response.unitPrice());
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }

    public record PriceResponse(BigDecimal unitPrice) {
    }
}
```

The adapter only converts HTTP 404 into “product not found”. HTTP 500 and connection errors must remain failures for the caller to handle according to system policy.

The test example below assumes the project has a root `@SpringBootApplication` or `@SpringBootConfiguration` class so Spring Boot can find test configuration. The examples in this article illustrate individual boundaries; they are not a complete deployment manifest bundle.

### Test Slice for the HTTP Client

`HttpCatalogGatewayIT.java`:

```java
package com.example.testing;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpServerErrorException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

@Tag("integration")
@ActiveProfiles("offline-test")
@RestClientTest(
        components = HttpCatalogGateway.class,
        properties = "catalog.base-url=https://catalog.test.invalid")
class HttpCatalogGatewayIT {

    @Autowired
    HttpCatalogGateway gateway;

    @Autowired
    MockRestServiceServer server;

    @AfterEach
    void verifyAndReset() {
        try {
            server.verify();
        } finally {
            server.reset();
        }
    }

    @Test
    void readsPriceFromExpectedProductEndpoint() {
        server.expect(requestTo(
                        "https://catalog.test.invalid/products/spring-book"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"unitPrice\":120000.00}",
                        MediaType.APPLICATION_JSON));

        assertThat(gateway.unitPrice("spring-book"))
                .hasValueSatisfying(price ->
                        assertThat(price).isEqualByComparingTo("120000.00"));
    }

    @Test
    void mapsNotFoundToMissingProduct() {
        server.expect(requestTo(
                        "https://catalog.test.invalid/products/missing"))
                .andRespond(withStatus(HttpStatus.NOT_FOUND));

        assertThat(gateway.unitPrice("missing")).isEmpty();
    }

    @Test
    void keepsServerFailureVisible() {
        server.expect(requestTo(
                        "https://catalog.test.invalid/products/spring-book"))
                .andRespond(withStatus(HttpStatus.INTERNAL_SERVER_ERROR));

        assertThatThrownBy(() -> gateway.unitPrice("spring-book"))
                .isInstanceOf(HttpServerErrorException.class);
    }
}
```

`@RestClientTest` selects the HTTP client scope and corresponding test support configuration. The adapter accepts `RestClient.Builder` from Spring so the test can bind `MockRestServiceServer` to the client. If the adapter creates a client outside this mechanism, the test may not control requests as expected.

The test uses the full URI in expectations because the object under test is `RestClient`. How to use test slices is described in [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

At this boundary, Spring, the adapter, JSON conversion, and HTTP status handling are real. HTTP responses are supplied by the test. It does not yet test TCP, real TLS, DNS, Kubernetes Service, or load balancing.

`MockRestServiceServer` replaces the request-sending mechanism; it does not start a real HTTP server. When you need to test transport, timeouts, or HTTP engine behavior, use a real mock web server listening on a socket with the same HTTP engine as the application. The two approaches have different scopes according to [Testing Client Applications](https://docs.spring.io/spring-framework/reference/6.2/testing/spring-mvc-test-client.html).

## 5. Keeping the Clusterless Integration Suite Truly Independent

In `src/test/resources/application-offline-test.yml` of the test project, you can use:

```yaml
spring:
  main:
    cloud-platform: NONE
  cloud:
    discovery:
      enabled: false
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: false
      reload:
        enabled: false

management:
  health:
    kubernetes:
      enabled: false
```

More importantly, the shared `application.yml` file must not force every profile to load `spring.config.import: "kubernetes:"`. Place that import in the Kubernetes integration profile instead of asking the test profile to “undo” an import that has already been processed early.

`optional:kubernetes:` is still a Kubernetes source declaration; it is not a guarantee that the resolver/client will not make network calls. Similarly, mocking a bean after the context starts being prepared does not guarantee preventing accesses that occur during the Config Data loading phase.

The import mechanism and its differences from bootstrap are detailed in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html). With Spring Cloud Kubernetes 3.x, platform detection is controlled by `spring.main.cloud-platform`, not the legacy `spring.cloud.kubernetes.enabled` property; see [Kubernetes Ecosystem Awareness](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/kubernetes-awareness.html).

CI for the fast test suite should not be given kubeconfig or ServiceAccount tokens. If the test suite only passes thanks to credentials on a developer's machine, it has a hidden dependency that needs to be addressed.

### When to Use SpringBootTest?

Use `@SpringBootTest` when the question actually involves wiring multiple components together or application startup behavior. Do not use it as the default for every calculation.

Distinguish the configurations:

| Testing Approach | Components Executed | What Cannot Be Concluded Yet |
| --- | --- | --- |
| Unit test instantiating objects with `new` | Selected class and test-provided dependencies | Spring wiring and infrastructure |
| `@WebMvcTest` with substituted dependencies | MVC slice, mapping, conversion, and selected web layer | Whole application or Kubernetes |
| `@RestClientTest` | Selected HTTP adapter and client configuration | DNS/Service/Pod if requests are intercepted/replaced |
| Default `@SpringBootTest` | ApplicationContext with mocked web environment if web is present | Does not automatically start an HTTP server |
| `@SpringBootTest(RANDOM_PORT)` | Context and real embedded HTTP server | Does not automatically create a cluster or Kubernetes API server |

In this article, integration test does not mean “any test with a Spring annotation”. Clearly state the chosen scope in the test name or test suite documentation.

If you use `@MockitoBean` to replace `DiscoveryClient`, you are testing application behavior against a pre-supplied discovery result. That can be valuable, but it does not prove that the Spring Cloud Kubernetes implementation reads Services/EndpointSlices correctly. Bean overriding is described in [Bean Overriding in Tests](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html).

### What Can a Kubernetes Mock Server Test?

Fabric8 provides a mock server in expectation or CRUD mode. Expectation mode lets you declare requests/responses; CRUD stores simulated resources. See [Fabric8 Mocking Kubernetes](https://github.com/fabric8io/kubernetes-client#mocking-kubernetes).

An integration test can use it to verify the application's adapter:

- Sends requests to the right namespace and ConfigMap name.
- Reads the right key or reports an error when data is missing.
- Keeps 403/500 errors consistent with application policy.
- Interacts with list/watch responses simulated by the scenario.

However, a 403 response declared by the test does not prove that a RoleBinding is protecting real resources. Creating a Pod via CRUD mock also does not make the scheduler, kubelet, or controller create a running Pod.

If testing Spring Cloud Kubernetes with a mock API, you must point **the real implementation under test** at the simulated API, while preparing the resources/requests required for that version. Merely calling `client.configMaps().get()` in a test does not prove that Spring Cloud Kubernetes's Config Data mechanism ran.

A real API server with etcd but without full Node components is also not equivalent to a cluster with DNS, kubelet, and Pod networking. Always document which components are actually present.

## 6. In-Cluster Testing: Proving Deployment Behavior

With this group of tests, the application under test actually runs as a Pod and uses the chosen deployment configuration. The test runner can run inside a Job to share the same DNS and internal network path.

A kind cluster is real Kubernetes for local/CI testing, not a mock API. However, it does not automatically replicate cloud load balancers, network policies, ingress controllers, or full production infrastructure. You must document installed components and environment limitations. See [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/).

The orchestration flow should be:

```mermaid
flowchart LR
    BUILD["Build artifact / image"]
    NS["Create isolated namespace"]
    FIXTURE["Grant RBAC and deploy fixture"]
    READY["Wait for readiness conditions"]
    RUN["Run test Job"]
    EVIDENCE["Collect results and logs"]
    CLEAN["Clean up run resources"]

    BUILD --> NS --> FIXTURE --> READY --> RUN --> EVIDENCE --> CLEAN
```

The application image, manifests, and cluster version are part of the evidence. If the test only runs a minimal fixture image, the result only confirms that fixture; you must not conclude that the application's release image has been equivalently verified.

### Separating Orchestrator Identity from Application Identity

Typically two permission scopes are needed:

- **The CI orchestrator** creates namespaces, deploys fixtures, and collects logs according to its granted permissions.
- **The application under test** uses a ServiceAccount matching the application runtime role, with only the permissions needed for the features being tested.

If the application runs with the runner's administrative credentials, the test suite may completely miss deployment RBAC errors.

A Job that only makes HTTP calls to the application does not need its own permission to read the Kubernetes API. You can disable mounting a ServiceAccount token for that runner; creating and observing the Job is handled by the orchestrator.

## 7. Example of Testing Discovery with the Real Implementation

This scenario only tests **reading instances via DiscoveryClient**. It does not yet prove business calls, load balancing, or configuration refresh.

### Preparing an Intentional Fixture

In the run's dedicated namespace, prepare:

1. A uniquely named Service, e.g. `catalog-<run-id>`, selecting two Ready Pods.
2. HTTP endpoint port of the Pods is `8080`.
3. A probe application using `spring-cloud-starter-kubernetes-fabric8` and the real DiscoveryClient.
4. An application ServiceAccount with permissions to read Services and EndpointSlices in that namespace.
5. A `discovery-probe` Service so the runner can make HTTP calls to the probe.
6. No mock DiscoveryClient or simulated API server in this scenario.

Configuration `application-cluster-test.yml` of the probe application:

```yaml
spring:
  application:
    name: discovery-probe
  main:
    cloud-platform: KUBERNETES
  cloud:
    kubernetes:
      client:
        namespace: ${TEST_NAMESPACE}
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - ${TEST_NAMESPACE}
        use-endpoint-slices: true
        include-not-ready-addresses: false
        metadata:
          add-pod-labels: false
          add-pod-annotations: false
      config:
        enabled: false
      secrets:
        enabled: false

management:
  health:
    kubernetes:
      enabled: false
```

Only enable discovery to avoid bringing ConfigMap, Secret, or Pod Health Indicator into a test that is not yet meant to verify them. DiscoveryClient has its own namespace scope and EndpointSlice selection; cross-check [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

The Deployment selects the `cluster-test` profile, uses the application's ServiceAccount, and passes the namespace from the Pod's own metadata:

```yaml
# Pod template excerpt, not a full Deployment.
spec:
  serviceAccountName: discovery-app
  containers:
    - name: application
      image: <BUILT_TEST_IMAGE>
      env:
        - name: SPRING_PROFILES_ACTIVE
          value: cluster-test
        - name: TEST_NAMESPACE
          valueFrom:
            fieldRef:
              fieldPath: metadata.namespace
```

The Role for the feature selection above needs these rules:

```yaml
# Excerpt of Role rules in the run's dedicated namespace.
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

The RoleBinding must bind that Role to the exact `discovery-app` ServiceAccount in the namespace. Do not treat an admin user being able to read resources in a test as evidence that the application has permission.

### Probe Endpoint Dedicated to the Test Environment

Add the following controller to the fixture or a controlled test build. Do not expose this endpoint in public environments. The application needs appropriate DiscoveryClient configuration; you may declare `@EnableDiscoveryClient` on the root configuration class following the guide for your version.

```java
package com.example.clusterprobe;

import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("cluster-test")
public class DiscoveryProbe {

    private final DiscoveryClient discoveryClient;

    public DiscoveryProbe(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/test/discovery/{serviceId}")
    public List<InstanceView> instances(
            @PathVariable("serviceId") String serviceId) {
        return discoveryClient.getInstances(serviceId)
                .stream()
                .map(instance -> new InstanceView(
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort()))
                .toList();
    }

    public record InstanceView(
            String serviceId,
            String host,
            int port) {
    }
}
```

The controller package must be within the scan/import scope of the probe application. Sample code in the earlier unit/integration sections belongs to another package and is not a prerequisite for creating the discovery fixture.

### Runner Verifying Observable Results

The runner receives three required environment variables:

| Variable | Example |
| --- | --- |
| `APP_BASE_URL` | `http://discovery-probe.<test-namespace>.svc.cluster.local:8080` |
| `TEST_SERVICE_ID` | `catalog-<run-id>` |
| `EXPECTED_INSTANCE_COUNT` | `2` |

The `ClusterDiscoveryIT.java` class does not create a new Spring application context in the runner. It calls the application running in the cluster:

```java
package com.example.clustertest;

import java.net.http.HttpClient;
import java.time.Duration;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Tag("cluster")
class ClusterDiscoveryIT {

    @Test
    void applicationDiscoversExpectedReadyInstances() {
        String baseUrl = requiredEnv("APP_BASE_URL");
        String serviceId = requiredEnv("TEST_SERVICE_ID");
        int expectedCount = Integer.parseInt(
                requiredEnv("EXPECTED_INSTANCE_COUNT"));
        assertThat(expectedCount).isPositive();

        HttpClient engine = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(engine);
        factory.setReadTimeout(Duration.ofSeconds(2));

        RestClient client = RestClient.builder()
                .requestFactory(factory)
                .baseUrl(baseUrl)
                .build();

        await()
                .alias("Application observes expected Ready instances")
                .pollInterval(Duration.ofMillis(500))
                .atMost(Duration.ofSeconds(45))
                .ignoreExceptionsMatching(
                        ex -> ex instanceof ResourceAccessException)
                .untilAsserted(() -> {
                    InstanceView[] instances = client.get()
                            .uri("/internal/test/discovery/{serviceId}",
                                    serviceId)
                            .retrieve()
                            .body(InstanceView[].class);

                    assertThat(instances).hasSize(expectedCount);
                    assertThat(instances).allSatisfy(instance -> {
                        assertThat(instance.serviceId())
                                .isEqualTo(serviceId);
                        assertThat(instance.host()).isNotBlank();
                        assertThat(instance.port()).isEqualTo(8080);
                    });
                });
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required environment variable: " + name);
        }
        return value;
    }

    public record InstanceView(
            String serviceId,
            String host,
            int port) {
    }
}
```

The HTTP timeout per request and the overall scenario wait deadline are two separate settings. The test only ignores transient network access errors while waiting; it does not ignore all exceptions, because HTTP 401/403 or schema mismatches need to remain visible.

Awaitility repeats the assertion until the condition is met or the deadline expires. This is how to wait for an observable state instead of guessing timing with a single `Thread.sleep(10000)`. See [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage).

The instance count is checked after the fixture has stabilized, independent of list ordering. Using a dedicated Service name and namespace prevents accidentally reading stale data from another run.

The test does not use `assumeTrue` to skip when `APP_BASE_URL` is missing. In a job tasked with cluster testing, a missing fixture or configuration must fail the job; do not produce a green result because the test could not run.

## 8. Additional Cluster Scenarios Needed per Feature

The discovery example above is only one slice. Add more scenarios when the real application uses the corresponding feature:

| Scenario | Action | Meaningful Assertion |
| --- | --- | --- |
| Discovery changes | Make a backend unready or change replicas in the fixture | After convergence time, the instance set reflects the new state; old addresses are gone once removed |
| Namespace restriction | Create a uniquely named Service only in a namespace outside discovery scope | Application returns no instances for that Service |
| ConfigMap at startup | Provide a unique run-marked value, then start the application | Consumer actually uses that value, not the default |
| Negative RBAC for ConfigMap API | Run a separate deployment with missing read permissions and appropriate fail-fast config | Application is not Ready / fails startup per contract, logs clearly show permission error |
| Secret | Provide a test Secret and vary permissions/source per scenario | Consumer authenticates or fails as expected, never prints Secret values to logs |
| LoadBalancer | Call through the exact client and mode the application uses | Requests reach valid backends; also verify when one backend is removed |
| Watcher refresh | Change watched configuration while the application is running | Consumer observes the new value within the time limit, matching the chosen refresh/restart strategy |
| Readiness | Control a fixture readiness condition | Pod status and serving endpoints reflect that condition |

Several points to maintain accurately:

**Having discovery data does not prove business calls succeed.** To test network/ports and LoadBalancer, you must send real requests through the application's client to the backend, then verify the response.

**Load balancing expectations must match the mode.** Spring Cloud Kubernetes has `POD` and `SERVICE` modes, with different target selection paths. Do not attribute all request distribution behavior to the same mechanism; see [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html). A short test should not demand an exact 50/50 request ratio unless that is a controlled contract.

**A ConfigMap change does not automatically prove refresh.** If the test restarts the Pod and then reads the new value, it tests loading configuration at startup. To test the watcher, you must have a real watcher, matching watch labels/scope, a working notification path, and a consumer supporting updates. With the refresh strategy, you can also check that Pod UID and restart count stay unchanged; with the shutdown/restart strategy, expectations differ. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

**Application health and Pod status are two layers.** HTTP 200 at an endpoint does not automatically prove kubelet used the right probe or the Pod is Ready. Check the manifest, Pod conditions, and readiness impact per [Kubernetes probe documentation](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

**Read permissions depend on the configuration delivery path.** Applications reading ConfigMaps/Secrets via the API need permissions for the identity calling the API. If data is only provided via Pod volumes or environment variables, do not blindly require the application's ServiceAccount to have permission to list Secrets. Permissions must match the chosen integration method according to the [RBAC model](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 9. Grouping Tests and Integrating into the Pipeline

A naming/tagging convention might look like:

| Suite | Class Name | Tag |
| --- | --- | --- |
| Unit | `QuoteServiceTest` | `unit` |
| Integration without cluster | `HttpCatalogGatewayIT` | `integration` |
| Cluster | `ClusterDiscoveryIT` | `cluster` |

Tags describe groups; the build tool still needs configuration to select groups. The `@Tag("cluster")` annotation does not automatically make a test run only when a cluster exists. Refer to [JUnit tagging and filtering](https://docs.junit.org/5.11.4/user-guide/index.html#writing-tests-tagging-and-filtering).

With Maven, Surefire typically picks names like `*Test`, while Failsafe picks names like `*IT`. Failsafe must be declared in the lifecycle; renaming a class alone is not enough to make it run. See [Surefire inclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html) and [Failsafe inclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html).

### Illustrative Maven Configuration

Test dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.awaitility</groupId>
    <artifactId>awaitility</artifactId>
    <scope>test</scope>
</dependency>
```

Example tag selection for integration tests:

```xml
<properties>
    <it.tags>integration</it.tags>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <configuration>
                <includes>
                    <include>**/*IT.java</include>
                </includes>
                <groups>${it.tags}</groups>
                <failIfNoTests>true</failIfNoTests>
            </configuration>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This snippet assumes the parent or `pluginManagement` already manages Surefire/Failsafe versions supporting JUnit Jupiter; if not, the project must declare compatible versions. Dependency versions also need to be managed by the project's BOM/parent.

Under the convention above:

```powershell
# Fast suite: classes named *Test per project convention.
.\mvnw.cmd test

# Runs through the verify lifecycle; Failsafe selects the integration tag.
.\mvnw.cmd verify

# Selects the cluster suite once the fixture is prepared.
.\mvnw.cmd verify '-Dit.tags=cluster' '-Dit.test=ClusterDiscoveryIT'
```

The `verify` command still passes through earlier phases, so Surefire may run unit tests before Failsafe. Do not assume Failsafe's tag selection automatically skips all other tests in the lifecycle.

The commands above only illustrate test selection in the runner. They do not create the cluster, namespace, image, or Job. The pipeline must prepare the corresponding fixture and environment variables before running the cluster suite.

Monitor the number of executed tests, skipped tests, and reports from both plugins. A green stage with zero executed tests does not meet the verification goal; `failIfNoTests` is a supporting safeguard, not a substitute for inspecting expected results.

### Layering the Pipeline by Feedback Value

| Timing | Suite to Run | Conditions |
| --- | --- | --- |
| During development and on every change | Unit, necessary fast slice/adapter tests | No cluster credentials needed |
| Before integrating changes | Integration tests related to contracts and config | Fixtures can run locally/CI, resources isolated |
| When changing Kubernetes dependencies, deployment config, or image | Relevant cluster tests | Uses the artifact and manifests to be verified |
| Before release per project requirements | Smoke/cluster suite and required environment checks | Sufficient evidence for features actually deployed |

There is no mandatory unit/integration/cluster ratio for every project. Choose the smallest suite capable of catching bugs at each boundary, then add more when risks or observed bugs arise.

## 10. Isolating Fixtures, Waiting for Convergence, and Retaining Evidence

Cluster test suites are inherently asynchronous. Resource creation, Pod Ready state, EndpointSlice updates, informer event receipt, and application refresh do not happen simultaneously.

To avoid flaky tests:

- Use namespaces and resource names tied to a unique run ID.
- Supply unique marker data for each run; do not read default values shared across all environments.
- Wait for specific observable conditions with clear deadlines.
- Only retry transient errors with a valid reason; do not ignore permission or schema errors.
- Avoid letting parallel tests mutate the same Role, ConfigMap, or replica count.
- Collect evidence before cleaning up resources, even when tests fail.
- Only clean up namespaces/resources owned by the current run.

When a timeout occurs, failure reports should help pinpoint the broken layer:

| Evidence | Helps Distinguish |
| --- | --- |
| Image digest and dependency versions | Whether the right artifact was tested |
| Rendered manifests, context, and test namespace | Whether it was deployed to the right place with right parameters |
| Application, init container, and watcher logs (if any) | Config loading, permission, cache, or notification errors |
| Pod status, restart count, and events | Scheduling, image, probe, or crash-loop errors |
| Service and EndpointSlice | Wrong selector, port, or Ready condition |
| HTTP results and observed instance set | What the application sees vs. where expectations differ |
| JUnit/Surefire/Failsafe reports | Which tests ran, failed, or were skipped |

Do not store tokens, full kubeconfigs, or Secret contents in diagnostic artifacts. For test Secrets, use a consumer that returns a success/failure signal or a dedicated version marker instead of returning credentials over HTTP.

If using `kubectl auth can-i --as=...`, the orchestrator identity needs appropriate impersonation permissions. That is a supporting check; stronger evidence remains the actual application running with that ServiceAccount and executing the call path under test.

## 11. Overreaching Conclusions to Avoid

| Observation | Valid Conclusion | Unproven Conclusion |
| --- | --- | --- |
| Quote unit tests are green | Rules for tested inputs are correct | Catalog deployed on Kubernetes is callable |
| Mock API returns 403 and adapter throws error | Adapter handles forbidden responses properly | RoleBinding in real cluster is correct |
| Spring context starts with mock DiscoveryClient | Tested wiring/consumer works with mock | Discovery reads real Services/EndpointSlices |
| Probe returns two instances | Application observes two instances under that config | Client can call them or load-balances properly |
| ConfigMap changes, Pod restarts, new value appears | Reloading config after startup works | In-process watcher refresh works |
| HTTP health returns 200 | Enabled endpoint and contributors report healthy | All dependencies, kubelet probes, and routing are right |
| Job completes but tests were skipped | Job finished executing | Cluster test suite verified functionality |

A good test needs assertions close enough to the behavior it claims to verify. If you want to verify business bean refresh, merely reading new data directly from the API is not enough; you must observe the consumer after refresh. If you want to verify LoadBalancer, calling a single Pod's URL directly is not enough.

## 12. Exercise: Splitting a Test Suite

For one of your Spring Cloud Kubernetes applications:

1. List enabled features and mark which ones are actually needed in deployment.
2. Pick one business rule to write a unit test without starting Spring.
3. Pick one adapter or configuration binding piece to write a clusterless integration test.
4. Confirm that suite still passes when the environment provides no Kubernetes credentials.
5. Pick one cluster scenario that catches a bug the first two layers cannot prove, such as a wrong namespace or missing list/watch permissions.
6. Define isolated fixtures, wait deadlines, assertions, and evidence to collect on failure.
7. Wire the suites into the pipeline and check executed test counts, not just the job exit code.

You are done when you can describe each test in four lines:

```text
Behavior to prove:
Real components and substituted components:
Pass/fail conditions:
What this test does not prove yet:
```

With this separation, business bugs are caught quickly, integration errors are tested at the right boundaries, and the cluster suite stays focused on behaviors that genuinely depend on Kubernetes deployment.
