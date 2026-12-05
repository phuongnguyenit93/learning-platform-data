# Testing Port Selection, Namespaces, and Filters

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, discovery testing needs to answer three questions: which namespaces does the application look into, which services make it into the result, and which port is attached to each instance?

A non-empty list is not enough to conclude correctness. The application might find the right service name yet in the wrong namespace, or select the metrics port instead of HTTP. This lesson builds tests with control data using the real `DiscoveryClient` to catch those discrepancies.

## 1. Scope and Practice Prerequisites

The Java example uses **Spring Cloud Kubernetes 3.3 branch's Fabric8 blocking `KubernetesDiscoveryClient`**, with public API calls checked against tag `v3.3.0`. Use JDK 17 or higher and compatible Spring Boot/Spring Cloud dependencies managed by your project's BOM. When using another branch, verify classes, properties, and behavior before porting the example verbatim.

This lab uses:

- JUnit Jupiter, AssertJ, and `ApplicationContextRunner` from Spring Boot Test.
- The `spring-cloud-starter-kubernetes-fabric8` starter.
- A test cluster, such as kind or minikube, reachable from the test JVM.
- A kubeconfig with an explicitly specified context.
- A test account with permissions to create/delete namespaces and manage fixture Services/Endpoints.

The sample creates **selectorless Services** alongside **manually managed Endpoints**. No backend image or Pods are needed because the test only reads the discovery model without sending traffic to instance addresses.

`Endpoints` here is a compatibility choice for the implementation under test. For systems using EndpointSlice, create EndpointSlice fixtures and run the corresponding client; never just rename the API object and keep the same test. See [Kubernetes Services without selectors](https://kubernetes.io/docs/concepts/services-networking/service/#services-without-selectors) and [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Do not enable ConfigMap/Secret PropertySources, Configuration Watcher, or LoadBalancer in this minimal context. Those components have separate integration tests; the current scope is discovery instance selection.

## 2. Selecting the Right Target to Assert

Observe both methods:

| Method | What to Check | What Remains Unproven |
| --- | --- | --- |
| `getServices()` | Set of discovered service IDs | Which namespace each instance belongs to |
| `getInstances(serviceId)` | Service ID, namespace, host, port, and relevant metadata | Whether the backend actually accepts requests successfully |

In the example, a result is represented by the tuple:

~~~text
(serviceId, namespace, host, port)
~~~

Two `orders` instances in two different namespaces must remain two distinct entries, even though `getServices()` returns the name `orders` once. Use the `k8s_namespace` metadata entry to preserve namespace identity when working through the `ServiceInstance` interface.

Avoid asserting only `hasSize(2)`: both elements could belong to the wrong namespace. Asserting the full tuple set catches both missing and extra entries.

## 3. Separating Three Selection Layers

~~~mermaid
flowchart LR
    N["Namespace scope"] --> L["Service label conditions"]
    L --> F["Service filter expression"]
    F --> E["Endpoints included in result"]
    E --> P["Port name and port number selection"]
    P --> I["ServiceInstance: namespace, host, port"]
~~~

This diagram is a conceptual model for designing test cases; it makes no guarantee about the exact ordering of internal HTTP calls.

### Namespace

Use three separate configurations:

- Do not set a namespace list: verify which namespace the client/provider resolves.
- Set `spring.cloud.kubernetes.discovery.namespaces`: verify the exact set of namespaces selected.
- Set `spring.cloud.kubernetes.discovery.all-namespaces=true`: verify cluster-wide scope in the test environment.

Do not enable both a namespace list and `all-namespaces` together in baseline fixtures. If the project allows that combination, write a version-specific test case instead of guessing precedence.

### Labels and Expressions

`spring.cloud.kubernetes.discovery.service-labels` is a label-condition map. The `spring.cloud.kubernetes.discovery.filter` expression is evaluated against the active client's Service object; for instance, Fabric8 uses `io.fabric8.kubernetes.api.model.Service`.

An easy-to-verify expression:

~~~text
#root.metadata.name matches '^orders(-.*)?$'
~~~

Use the `matches` operator or map access to avoid depending on method invocation support in the evaluation context. See [DiscoveryClient 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

In this lesson's manual Endpoints fixture, discovery labels must be applied consistently to both the Service and Endpoints. This implementation's Endpoints read path also applies label filters to Endpoints. Missing labels on one side can cause `getServices()` to see the name while `getInstances()` is empty. This read path is visible in [Fabric8KubernetesDiscoveryClientUtils at v3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/Fabric8KubernetesDiscoveryClientUtils.java).

### Ports

Intentionally use distinct numbers so a wrong assertion cannot pass by coincidence:

| Port Name | `Service.port` | `targetPort` | Endpoints Port | Expected Result When Selecting Backend |
| --- | --- | --- | --- | --- |
| `http` | 80 | 8080 | 8080 | 8080 |
| `metrics` | 9090 | 19090 | 19090 | 19090 |
| `https`, if added | 443 | 8443 | 8443 | 8443 |

For the client directly reading Endpoints in this example, `ServiceInstance.port` comes from the endpoint data by port name. Do not assert 80 merely because the Service manifest has `port: 80`. See [KubernetesDiscoveryClient at v3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/KubernetesDiscoveryClient.java).

With multiple ports, test the Service's `primary-port-name` label, the `discovery.primary-port-name` property, and fallback branches. Do not infer behavior from manifest ordering. Port-selection code is in [DiscoveryClientUtils at v3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java).

## 4. Test Matrix Before Writing Code

The fixture uses three namespaces A, B, and C, each with a per-run unique suffix:

| Namespace | Service | `tier` Label | Synthetic IP |
| --- | --- | --- | --- |
| A | `orders` | `backend` | `192.0.2.11` |
| B | `orders` | `backend` | `192.0.2.21` |
| C | `orders` | `backend` | `192.0.2.31` |
| A | `orders-admin` | `internal` | `192.0.2.12` |
| A | `inventory` | `backend` | `192.0.2.13` |
| A | `orders-shadow` | `frontend` | `192.0.2.14` |
| A | `orders-no-tier` | None | `192.0.2.15` |

Each resource also carries the label `fixture-run=<runId>`. This condition keeps `all-namespaces` tests from picking up data from other runs. IPs are synthetic API fixture data and must not be used for network calls.

Minimum test cases:

| Case | Configuration/Fixture Change | Key Expectation |
| --- | --- | --- |
| N1 | Default namespace A | `orders` only has A's IP |
| N2 | List A, B | Has A and B's IPs; excludes C |
| N3 | All namespaces | Has IPs from A, B, and C |
| L1 | Label `tier=backend` | Keeps `orders`, `inventory` in A |
| F1 | Name expression `orders...` only | Keeps `orders*` names; excludes `inventory` |
| F2 | `backend` label and name expression | Keeps only `orders` in A |
| P1 | Property selects `metrics` | Port 19090 |
| P2 | Label selects `metrics`, property selects `http` | Label wins: 19090 |
| P3 | Single port only | Uses the single port |
| P4 | Both `http` and `https`, no primary specified | Picks `https`: 8443 |
| P5 | Reorder declarations, primary stays `http` | Still picks 8080 |
| P6 | Label points to non-existent port name | Records the version's fallback branch |

The key point is having **C outside the allowlist**, a service with **right label but wrong name**, **right name but wrong label**, and **missing label**. If you only create data matching every filter, the test never verifies exclusion.

## 5. Building a Minimal Context for the Real Client

In the lab project's `pom.xml`, add these dependencies and let the BOM manage versions:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

The lesson's context uses the real binder for `KubernetesDiscoveryProperties` and constructs the real `KubernetesDiscoveryClient` via its public factory. Therefore, changing properties affects actual results; do not mock `getInstances()` to return the exact list being asserted.

This is a binding and discovery-selection test accessing the real API. It does not yet test the full production application auto-configuration. To verify starter bean auto-registration in production, add a smoke test with real application configuration.

`ApplicationContextRunner` creates and closes a context per `run`; see [ApplicationContextRunner API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/context/runner/ApplicationContextRunner.html).

## 6. Complete Integration Test Example

Place the following class in `src/test/java/com/example/discovery/DiscoverySelectionIT.java` of the lab project. It creates isolated namespaces per test, manages fixtures directly through the Kubernetes API, and closes the client on completion.

The code does not require starting the main application. `DiscoveryConfiguration` registers the real client and lets Spring invoke its `EnvironmentAware` lifecycle rather than reimplementing port-selection or filtering algorithms.

~~~java
package com.example.discovery;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;

import io.fabric8.kubernetes.api.model.EndpointAddressBuilder;
import io.fabric8.kubernetes.api.model.EndpointPortBuilder;
import io.fabric8.kubernetes.api.model.EndpointSubsetBuilder;
import io.fabric8.kubernetes.api.model.EndpointsBuilder;
import io.fabric8.kubernetes.api.model.IntOrString;
import io.fabric8.kubernetes.api.model.NamespaceBuilder;
import io.fabric8.kubernetes.api.model.ServiceBuilder;
import io.fabric8.kubernetes.api.model.ServicePortBuilder;
import io.fabric8.kubernetes.client.Config;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.KubernetesClientBuilder;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.kubernetes.commons.discovery.KubernetesDiscoveryProperties;
import org.springframework.cloud.kubernetes.fabric8.discovery.KubernetesClientServicesFunctionProvider;
import org.springframework.cloud.kubernetes.fabric8.discovery.KubernetesDiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

import static org.assertj.core.api.Assertions.assertThat;

class DiscoverySelectionIT {

    private static final String D = "spring.cloud.kubernetes.discovery.";
    private static final Port HTTP = new Port("http", 80, 8080);
    private static final Port METRICS = new Port("metrics", 9090, 19090);

    private final List<String> ownedNamespaces = new ArrayList<>();

    private KubernetesClient admin;
    private String contextName;
    private String runId;
    private String a;
    private String b;
    private String c;

    record Port(String name, int servicePort, int backendPort) {
    }

    record Seen(String serviceId, String namespace, String host, int port) {
    }

    @BeforeEach
    void createFixture() {
        contextName = System.getenv("TEST_KUBE_CONTEXT");
        if (contextName == null || contextName.isBlank()) {
            throw new IllegalStateException("TEST_KUBE_CONTEXT must be set");
        }

        runId = UUID.randomUUID().toString().substring(0, 8);
        admin = newClient(contextName);

        a = createNamespace("sck-it-a-" + runId);
        b = createNamespace("sck-it-b-" + runId);
        c = createNamespace("sck-it-c-" + runId);

        put(a, "orders", "192.0.2.11",
                Map.of("tier", "backend"), HTTP, METRICS);
        put(b, "orders", "192.0.2.21",
                Map.of("tier", "backend"), HTTP, METRICS);
        put(c, "orders", "192.0.2.31",
                Map.of("tier", "backend"), HTTP, METRICS);

        put(a, "orders-admin", "192.0.2.12",
                Map.of("tier", "internal"), HTTP, METRICS);
        put(a, "inventory", "192.0.2.13",
                Map.of("tier", "backend"), HTTP, METRICS);
        put(a, "orders-shadow", "192.0.2.14",
                Map.of("tier", "frontend"), HTTP, METRICS);
        put(a, "orders-no-tier", "192.0.2.15",
                Map.of(), HTTP, METRICS);

        assertThat(admin.services().inNamespace(a)
                .withLabels(Map.of("fixture-run", runId))
                .list().getItems()).hasSize(5);
        assertThat(admin.endpoints().inNamespace(b)
                .withName("orders").get()).isNotNull();
        assertThat(admin.endpoints().inNamespace(c)
                .withName("orders").get()).isNotNull();
    }

    private String createNamespace(String name) {
        var namespace = new NamespaceBuilder()
                .withApiVersion("v1")
                .withKind("Namespace")
                .withNewMetadata()
                    .withName(name)
                    .addToLabels("fixture-run", runId)
                .endMetadata()
                .build();

        admin.namespaces().resource(namespace).create();
        ownedNamespaces.add(name);
        return name;
    }

    private void put(String namespace, String name, String ip,
            Map<String, String> extraLabels, Port... ports) {
        Map<String, String> labels = new HashMap<>(extraLabels);
        labels.put("fixture-run", runId);

        var servicePorts = java.util.Arrays.stream(ports)
                .map(port -> new ServicePortBuilder()
                        .withName(port.name())
                        .withProtocol("TCP")
                        .withPort(port.servicePort())
                        .withTargetPort(new IntOrString(port.backendPort()))
                        .build())
                .toList();

        var endpointPorts = java.util.Arrays.stream(ports)
                .map(port -> new EndpointPortBuilder()
                        .withName(port.name())
                        .withProtocol("TCP")
                        .withPort(port.backendPort())
                        .build())
                .toList();

        var service = new ServiceBuilder()
                .withApiVersion("v1")
                .withKind("Service")
                .withNewMetadata()
                    .withName(name)
                    .withNamespace(namespace)
                    .withLabels(labels)
                .endMetadata()
                .withNewSpec()
                    .withType("ClusterIP")
                    .withPorts(servicePorts)
                .endSpec()
                .build();

        admin.services().inNamespace(namespace).resource(service).create();

        var endpoints = new EndpointsBuilder()
                .withApiVersion("v1")
                .withKind("Endpoints")
                .withNewMetadata()
                    .withName(name)
                    .withNamespace(namespace)
                    .withLabels(labels)
                .endMetadata()
                .withSubsets(new EndpointSubsetBuilder()
                        .withAddresses(new EndpointAddressBuilder()
                                .withIp(ip).build())
                        .withPorts(endpointPorts)
                        .build())
                .build();

        admin.endpoints().inNamespace(namespace).resource(endpoints).create();
    }

    private void verify(Consumer<KubernetesDiscoveryClient> assertions,
            String... overrides) {
        new ApplicationContextRunner()
                .withUserConfiguration(DiscoveryConfiguration.class)
                .withPropertyValues(
                        "test.kube-context=" + contextName,
                        "spring.cloud.kubernetes.client.namespace=" + a,
                        D + "all-namespaces=false",
                        D + "include-not-ready-addresses=false",
                        D + "service-labels[fixture-run]=" + runId)
                .withPropertyValues(overrides)
                .run(context -> {
                    assertThat(context).hasNotFailed();
                    assertThat(context)
                            .hasSingleBean(KubernetesDiscoveryClient.class);
                    assertions.accept(
                            context.getBean(KubernetesDiscoveryClient.class));
                });
    }

    private static List<Seen> seen(List<ServiceInstance> instances) {
        return instances.stream()
                .map(instance -> new Seen(
                        instance.getServiceId(),
                        instance.getMetadata().get("k8s_namespace"),
                        instance.getHost(),
                        instance.getPort()))
                .toList();
    }

    private static ServiceInstance expectOne(KubernetesDiscoveryClient client,
            String serviceId, String namespace, String ip, int port) {
        List<ServiceInstance> instances = client.getInstances(serviceId);
        assertThat(seen(instances)).containsExactly(
                new Seen(serviceId, namespace, ip, port));
        return instances.get(0);
    }

    private static KubernetesClient newClient(String contextName) {
        Config config = Config.autoConfigure(contextName);
        if (config.getCurrentContext() == null
                || !contextName.equals(config.getCurrentContext().getName())) {
            throw new IllegalStateException(
                    "Could not resolve the specified test context");
        }
        return new KubernetesClientBuilder().withConfig(config).build();
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(KubernetesDiscoveryProperties.class)
    static class DiscoveryConfiguration {

        @Bean(destroyMethod = "close")
        KubernetesClient kubernetesClient(Environment environment) {
            return newClient(
                    environment.getRequiredProperty("test.kube-context"));
        }

        @Bean
        KubernetesDiscoveryClient discoveryClient(KubernetesClient client,
                KubernetesDiscoveryProperties properties,
                Environment environment) {
            var function =
                    KubernetesClientServicesFunctionProvider.servicesFunction(
                            properties, environment);
            return new KubernetesDiscoveryClient(client, properties, function);
        }
    }

    @AfterEach
    void cleanFixture() {
        if (admin == null) {
            return;
        }

        RuntimeException cleanupFailure = null;
        try {
            for (String namespace : ownedNamespaces) {
                try {
                    var current = admin.namespaces().withName(namespace).get();
                    if (current == null) {
                        continue;
                    }
                    var labels = current.getMetadata().getLabels();
                    if (labels == null
                            || !runId.equals(labels.get("fixture-run"))) {
                        throw new IllegalStateException(
                                "Namespace no longer belongs to fixture: " + namespace);
                    }
                    admin.namespaces().withName(namespace).delete();
                }
                catch (RuntimeException exception) {
                    if (cleanupFailure == null) {
                        cleanupFailure = exception;
                    }
                    else {
                        cleanupFailure.addSuppressed(exception);
                    }
                }
            }
        }
        finally {
            admin.close();
        }

        if (cleanupFailure != null) {
            throw cleanupFailure;
        }
    }

    @Test
    void defaultNamespaceContainsOnlyA() {
        verify(client -> expectOne(
                client, "orders", a, "192.0.2.11", 8080));
    }

    @Test
    void selectedNamespacesKeepDistinctInstancesAndUniqueServiceId() {
        verify(client -> {
            assertThat(seen(client.getInstances("orders")))
                    .containsExactlyInAnyOrder(
                            new Seen("orders", a, "192.0.2.11", 8080),
                            new Seen("orders", b, "192.0.2.21", 8080));

            long occurrences = client.getServices().stream()
                    .filter("orders"::equals)
                    .count();
            assertThat(occurrences).isEqualTo(1L);
        },
                D + "namespaces[0]=" + a,
                D + "namespaces[1]=" + b);
    }

    @Test
    void allNamespacesIncludeTheSentinelInC() {
        verify(client -> {
            assertThat(seen(client.getInstances("orders")))
                    .containsExactlyInAnyOrder(
                            new Seen("orders", a, "192.0.2.11", 8080),
                            new Seen("orders", b, "192.0.2.21", 8080),
                            new Seen("orders", c, "192.0.2.31", 8080));
        }, D + "all-namespaces=true");
    }

    @Test
    void serviceLabelsFilterNamesAndInstances() {
        verify(client -> {
            expectOne(client, "orders-shadow", a, "192.0.2.14", 8080);
            expectOne(client, "orders-no-tier", a, "192.0.2.15", 8080);
        });

        verify(client -> {
            assertThat(client.getServices())
                    .containsExactlyInAnyOrder("orders", "inventory");

            expectOne(client, "orders", a, "192.0.2.11", 8080);
            expectOne(client, "inventory", a, "192.0.2.13", 8080);
            assertThat(client.getInstances("orders-admin")).isEmpty();
            assertThat(client.getInstances("orders-shadow")).isEmpty();
            assertThat(client.getInstances("orders-no-tier")).isEmpty();
        }, D + "service-labels[tier]=backend");
    }

    @Test
    void spelFiltersNamesAndDirectInstanceLookups() {
        verify(client -> {
            assertThat(client.getServices()).containsExactlyInAnyOrder(
                    "orders", "orders-admin",
                    "orders-shadow", "orders-no-tier");
            expectOne(client, "orders", a, "192.0.2.11", 8080);
            assertThat(client.getInstances("inventory")).isEmpty();
        }, D + "filter=#root.metadata.name matches '^orders(-.*)?$'");
    }

    @Test
    void labelsAndSpelAreBothRequired() {
        verify(client -> {
            assertThat(client.getServices()).containsExactly("orders");
            expectOne(client, "orders", a, "192.0.2.11", 8080);
            assertThat(client.getInstances("inventory")).isEmpty();
            assertThat(client.getInstances("orders-admin")).isEmpty();
            assertThat(client.getInstances("orders-shadow")).isEmpty();
            assertThat(client.getInstances("orders-no-tier")).isEmpty();
        },
                D + "service-labels[tier]=backend",
                D + "filter=#root.metadata.name matches '^orders(-.*)?$'");
    }

    @Test
    void configuredPortUsesTheBackendNumber() {
        verify(client -> expectOne(
                client, "orders", a, "192.0.2.11", 19090),
                D + "primary-port-name=metrics");
    }

    @Test
    void serviceLabelOverridesThePortProperty() {
        put(a, "orders-override", "192.0.2.41",
                Map.of("tier", "backend", "primary-port-name", "metrics"),
                HTTP, METRICS);

        verify(client -> expectOne(
                client, "orders-override", a, "192.0.2.41", 19090),
                D + "primary-port-name=http");
    }

    @Test
    void singlePortAndHttpsFallbackHaveExplicitExpectations() {
        put(a, "single-port", "192.0.2.42", Map.of(),
                new Port("grpc", 707, 7070));
        put(a, "orders-tls", "192.0.2.43", Map.of(),
                HTTP, new Port("https", 443, 8443));

        verify(client -> {
            expectOne(client, "single-port", a, "192.0.2.42", 7070);

            ServiceInstance tls = expectOne(
                    client, "orders-tls", a, "192.0.2.43", 8443);
            assertThat(tls.isSecure()).isTrue();
            assertThat(tls.getUri().getScheme()).isEqualTo("https");
        }, D + "primary-port-name=not-present");
    }

    @Test
    void namedPortSelectionSurvivesDeclarationOrderChanges() {
        put(a, "orders-first", "192.0.2.44", Map.of(),
                HTTP, METRICS);
        put(a, "orders-second", "192.0.2.45", Map.of(),
                METRICS, HTTP);

        verify(client -> {
            expectOne(client, "orders-first", a, "192.0.2.44", 8080);
            expectOne(client, "orders-second", a, "192.0.2.45", 8080);
        }, D + "primary-port-name=http");
    }

    @Test
    void unmatchedLabelFallsBackInsteadOfTryingThePropertyAgain() {
        put(a, "orders-bad-label", "192.0.2.46",
                Map.of("primary-port-name", "not-present"), HTTP, METRICS);

        verify(client -> expectOne(
                client, "orders-bad-label", a, "192.0.2.46", 8080),
                D + "primary-port-name=metrics");
    }
}
~~~

### How to Read the Assertions

The A/B namespace case asserts exact pairs of tuples. If the implementation accidentally expands cluster-wide, C's instance fails the test. If it omits B, the result set fails to match.

The label case includes an unfiltered pass to prove excluded services actually had endpoints beforehand. That way, an empty filtered result cannot merely be an artifact of missing fixture data.

The combined label and SpEL case uses four controls:

- `inventory`: matching label, wrong name.
- `orders-shadow`: matching name, wrong label.
- `orders-admin`: matching name, different tier.
- `orders-no-tier`: matching name, missing required label.

Both `getServices()` and `getInstances()` are asserted. If filtering only trimmed the name list while still returning endpoints when querying an excluded service ID directly, the test catches it.

The `unmatchedLabelFallsBackInsteadOfTryingThePropertyAgain` case is a specification test for the 3.3 branch cited above: a label naming an absent port does not cause the client to fall back to the `metrics` property; the fallback branch finds `http` and returns 8080. If an upgrade changes that behavior, re-evaluate the contract instead of changing assertions just to make the build green.

## 7. Running with Maven Failsafe

To execute `*IT` classes during the integration test phase, add the plugin configuration to `build/plugins` in the lab project. Use a plugin version managed by the project's parent/BOM/plugin management:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
</plugin>
~~~

Failsafe matches patterns like `*IT` by default. Running only `mvn test` usually does not execute this class. See [Maven Failsafe test selection rules](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html).

PowerShell example:

~~~powershell
$env:TEST_KUBE_CONTEXT = "kind-sck-dev"

kubectl --context $env:TEST_KUBE_CONTEXT cluster-info
if ($LASTEXITCODE -ne 0) { throw "Cannot access the test cluster." }

.\mvnw.cmd verify "-Dit.test=DiscoverySelectionIT"
if ($LASTEXITCODE -ne 0) { throw "Integration test failed." }
~~~

When using minikube or another cluster, replace the context with one already present in your kubeconfig. The JVM and `kubectl` must read the same kubeconfig source. The example calls `Config.autoConfigure(contextName)` and checks the resolved context; Fabric8 configuration must still be managed consistently in the runtime environment. Refer to [Fabric8 Config](https://github.com/fabric8io/kubernetes-client/blob/v7.3.1/kubernetes-client-api/src/main/java/io/fabric8/kubernetes/client/Config.java).

If `TEST_KUBE_CONTEXT` is unset or the API is unreachable, the integration suite must fail explicitly. In CI, create a job with a cluster and required permissions to run this class; never treat a run with zero tests or skipped tests as evidence of proper discovery selection.

Artifacts to save alongside the report include:

- Actual Spring Boot, Spring Cloud Kubernetes, and Fabric8 versions.
- Client mode, API endpoint type, and test context.
- Executed test count, results, and any errors.
- Relevant fixtures/namespaces on failure, without storing kubeconfig credentials.

## 8. Testing Additional Important Boundaries

The example above can be extended along these dimensions:

| Boundary | Fixture and Assertion to Add |
| --- | --- |
| Multiple label conditions | Services matching both, only one, or neither; confirm conjunction semantics |
| Empty namespace | Namespace exists with no matching services; assert intentional empty result |
| Misconfigured namespace | Distinguish missing namespace, empty data, and insufficient permissions |
| No ready endpoints | Create separate ready/not-ready addresses; test `include-not-ready-addresses` |
| Multiple subsets | Each subset has known addresses and ports; assert all tuples |
| Missing desired port name | With and without `http`/`https`; separate library fallback from application policy |
| Primary label mistakenly placed on Pod | Service lacks that label; test should show Pod labels do not control Service primary port selection |
| Labels with valid special characters | Test map-binding syntax and fixture metadata |
| Invalid SpEL syntax | Test context startup or evaluation-time error depending on implementation |
| SpEL returns false for all services | Assert empty and include an unfiltered control proving fixtures exist |
| HTTP discovery client | Test namespace/filter configuration on Discovery Server, not just consumer side |

Multiple label conditions must align with actual selector semantics; refer to [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Do not force invalid Services onto a real API just to reach a malformed-data handling branch. Cases that cannot be represented by valid resources can be tested at a lower layer using model fixtures or mock APIs, with scope documented.

If no meaningful port is specified and the client falls back to picking the first element, do not turn that arbitrary ordering into a business contract. Application tests should catch missing port identifiers or enforce required configuration rules. The fact that a library has a fallback does not mean that fallback suits your application.

## 9. Separating Discovery, Load Balancing, and Network Connectivity

The test suite above proves the client builds instances matching API data. It does not prove DNS, NetworkPolicies, TLS certificates, or HTTP backends actually work.

In particular, do not use DiscoveryClient tests to infer that every LoadBalancer configuration shares the same port rules:

| Path | Target to Verify |
| --- | --- |
| Direct discovery to endpoints | Backend IP and endpoint port |
| LoadBalancer using discovery instances | Instance chosen by supplier/balancer, request target, and caching |
| LoadBalancer mode routing through Service | Namespaced Service name and Service port for that mode |

`spring.cloud.kubernetes.discovery.primary-port-name` and `spring.cloud.kubernetes.loadbalancer.portName` serve different port-selection paths. When using Kubernetes LoadBalancer Service mode, test its URL and port separately. See [LoadBalancer 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

Similarly, `isSecure() = true` and the `https` scheme are only instance attributes in the test. No TLS handshake occurred because fixture IPs are synthetic data.

A complete test suite for an application may include:

1. Discovery selection tests like this lesson.
2. Smoke tests with production auto-configuration and the application's real ServiceAccount.
3. Request tests through Spring Cloud LoadBalancer to real backends with instance-identifying markers.
4. Cluster network and Pod readiness tests.

You do not need to enable ConfigMap/Secret APIs or Configuration Watcher just to run discovery-selection tests. Additional configuration and permissions should tie strictly to the feature being verified.

## 10. Avoiding False Passes and Flaky Tests

### Never Compute Expected Values Using the Algorithm Under Test

Avoid writing a port-selection helper in the test and using it to compute the expected port. If that helper duplicates a production bug, the test still passes.

The numbers 8080, 19090, and 8443 in the example are known fixture inputs. Assertions specify exactly which value must be chosen in each case.

### Never Rely on the First Element or Return Order

Kubernetes lists and internal processing do not guarantee a stable business order. Use `containsExactlyInAnyOrder` for instance sets; use `containsExactly` only when expecting a single element.

### Never Turn Permission Errors into Valid Empty Results

`403` errors, timeouts, or context startup failures must fail the test. Never catch all exceptions and return `List.of()`. An empty-result test is valid only when the API works and control fixtures exist.

### Wait Conditionally When Informers/Caches Are Present

The specific blocking client in this example queries the API directly; the sample needs no wait loop for informer startup. When switching to a cached implementation, wait on an observable condition with a finite timeout—such as the tuple set matching expected.

Avoid fixed `Thread.sleep(5000)`. For exclusion assertions, first prove the cache has observed control data or completed the necessary sync; an empty list before the cache finishes loading does not prove the filter works.

### Isolate Fixtures and Clean Up Resources

Each test uses isolated namespaces and `fixture-run`. Never share a common namespace and wipe all services after a test. The sample only deletes namespaces it created that still carry the run's marker.

Namespace deletion can complete asynchronously. CI should monitor cleanup within the job's timeout, especially when admission policies/finalizers exist. If cleanup fails, report that failure rather than hiding it; do not widen deletion scope just to clean up at all costs.

## 11. Reading Failures to Pinpoint Root Causes

| Observed Outcome | First Place to Check |
| --- | --- |
| `getServices()` has the name yet instances are empty | Endpoints with same name/namespace, labels on Endpoints, ready addresses |
| C's IP shows up in A/B test | Effective namespace config, list binding, context state |
| Missing B's instance | Resources in B, read permissions on B, namespace list |
| Port is 80 instead of 8080 | Whether Service path or endpoint path is under test; fixture port numbers |
| Port is 19090 when expecting 8080 | Service `primary-port-name` label and bound property |
| Name filter passes alone, direct query on excluded ID still returns instances | `getInstances` filtering path and client version |
| `all-namespaces` test contains unexpected data | `fixture-run` label on both Services/Endpoints, test environment |
| Context fails to initialize | Dependencies, property binding, syntax error in expression, client creation |
| `403 Forbidden` | Test client identity and RBAC needed for the test |
| `https` scheme is right yet real requests fail | TLS/network belongs to a separate connectivity test layer |

During investigation, record bound configuration and non-sensitive tuples. You can capture Services/Endpoints from the exact namespace for comparison, but never dump kubeconfigs or tokens into logs.

Do not adjust expected values solely based on what you just observed. First confirm which contract the test verifies, what the real inputs were, and which implementation/version executed.

## 12. Self-Verification Exercise

Complete the following steps:

1. Run the matrix of default namespace, A/B, and cluster-wide; explain why C is a necessary control.
2. Run label filtering, expression filtering, and both combined; identify why each excluded fixture was dropped.
3. Confirm the property selecting `metrics` returns 19090, not 9090.
4. Confirm the Service label overrides the property in the intentional test case.
5. Reorder ports and confirm named selection remains stable.
6. Add a case with a valid namespace lacking permissions, ensuring the error does not become an empty list.
7. Document what the tests do not prove yet: backend traffic, TLS, LoadBalancer caching, and production auto-configuration.

A test suite meets its objective when it can pinpoint **which services are kept, which services are excluded, which namespace each instance belongs to, and why that port was chosen**.
