# Testing DiscoveryClient with Multiple Services and Endpoints

## 1. Objectives and Test Boundaries

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, DiscoveryClient needs to be verified with data capable of distinguishing Service-matching, endpoint-selection, and port-selection errors. A test that only asserts “the list is not empty” can still stay green when the client returns all endpoints from a completely different Service.

After this lesson, you should be able to build a test suite that answers these questions:

- Does `getServices()` return exactly the Services within the configured scope?
- Does `getInstances(serviceId)` return the right addresses for the queried Service, without mixing in other Services?
- Does the client select the right backend port when a Service exposes multiple ports?
- Are non-Ready endpoints included or excluded according to configuration?
- After adding or removing replicas, do results converge to the new instance set?
- Is the test exercising the real Kubernetes implementation or a mock returning scripted data?

DiscoveryClient supplies discovery data. It does not by itself prove that HTTP calls succeed against every address, nor does it prove Spring Cloud LoadBalancer distributes calls according to a given strategy. Those requirements need separate test layers.

### 1.1. Distinguishing Three Test Layers

| Test Layer | Subject Under Test | Scope of Conclusion |
| --- | --- | --- |
| Unit tests of code using discovery | Application logic when receiving an instance list, empty list, or error | Mocking DiscoveryClient does not test Kubernetes mapping |
| Adapter/client integration tests | Spring client translating Kubernetes data into `ServiceInstance` | Requires knowing API, config, and mock server or real API server behavior |
| In-cluster tests | Discovery together with API, workload identity, controllers, and resource updates | Still depends on actual deployed network, runtime, and components |

The main example in this lesson runs JUnit inside a Kubernetes Job against the real Kubernetes API. Backends can be small echo apps since the goal is verifying discovery data; there is no need to spin up full business logic, ConfigMaps, Secrets, or Configuration Watcher.

### 1.2. Lock Down Implementation and API Before Writing Fixtures

At least four details must be stated explicitly: Spring Boot, Spring Cloud BOM, Kubernetes client implementation, and the API endpoint under test.

Chosen example:

| Component | Illustrative Scope |
| --- | --- |
| Java | 21 |
| Spring Boot | 3.5.0 |
| Spring Cloud BOM | 2025.0.0 |
| Spring Cloud Kubernetes | Managed by the BOM, in the 3.3.0 line |
| Implementation | Fabric8 |
| API in the main example | `core/v1 Endpoints` |
| Discovery mode | Blocking, with extra caching disabled |

The Boot/BOM pair above was announced as compatible in the [Spring Cloud 2025.0.0 announcement](https://spring.io/blog/2025/05/29/spring-cloud-2025-0-0-is-abvailable/). This is a fixed version set for illustration, not a mandate to upgrade or downgrade every project. Projects using another version set should apply the same test contract with their chosen dependencies.

The example deliberately tests the Endpoints compatibility branch. Kubernetes has deprecated Endpoints in favor of EndpointSlice; see [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/). If your deployment uses EndpointSlice, add the corresponding test branch at the end; results from Endpoints tests do not represent that branch.

Do not mix the Fabric8 starter, Kubernetes Java Client, and HTTP DiscoveryClient in the same fixture and assume every implementation has been verified. Cross-check [Spring Cloud Kubernetes 3.3 DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html) against your project's configuration.

## 2. Building Error-Catching Fixtures

### 2.1. Resource Matrix

Each run uses its own isolated namespace with these resources:

| Service | Selected Pods | Service → Backend Ports | Default Expectation |
| --- | --- | --- | --- |
| `catalog` | Two Ready Pods and one Not-Ready Pod | `api: 80 → 8080`, `admin: 90 → 9090` | Two instances, using port 8080 |
| `billing` | One Ready Pod | `api: 80 → 8082` | One instance, using port 8082 |
| `empty` | No Pods | `api: 80 → 8080` | Service name present, zero instances |
| `excluded` | Selects same backend as billing, different discovery label | `api: 80 → 8082` | Excluded by label filter |
| `missing` | No Service created | None | Zero instances |

Set label `primary-port-name=api` on the `catalog` Service so port selection is explicit. The `admin` port is placed first in the manifest to catch tests or implementations that depend on element order.

Expected addresses come from actual Pod IPs. Never hardcode IPs from a previous run, and do not use ClusterIP as the expected backend instance address.

### 2.2. Meaningful Assertions

For each Service, assert all of the following together:

1. Exact count and set of hosts—neither extra nor missing.
2. Exact `serviceId`.
3. Instance port matches the designed backend port.
4. Namespace metadata is accurate.
5. Scheme/security matches the fixture contract.
6. No duplicate host/port pairs within this fixture scope.

Use order-independent comparisons that still preserve occurrence counts. Converting results into a `Set` before asserting can hide duplicate instances returned by the client.

This lesson's oracle reads backend identities from Pod status, while expected ports come from the fixture contract. Do not compute expected values by calling the same DiscoveryClient again or copying the exact port-selection algorithm under test.

## 3. Minimal Maven Project for Integration Tests

Create a dedicated test project with this layout:

~~~text
discovery-it/
  pom.xml
  Dockerfile
  fixtures.yaml
  discovery-rbac.yaml
  discovery-job.yaml
  src/test/java/com/example/discovery/DiscoveryTestApplication.java
  src/test/java/com/example/discovery/DiscoveryClientIT.java
  src/test/resources/application-discovery-it.properties
~~~

The paths in the example are files you create in the lab directory. This lesson does not require modifying production code to expose management endpoints or bundling test libraries into the release image.

### 3.1. Dependencies and Activation

Contents of `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>discovery-it</artifactId>
  <version>1.0.0</version>

  <properties>
    <java.version>21</java.version>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>2025.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
    </dependency>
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
  </dependencies>

  <profiles>
    <profile>
      <id>cluster-it</id>
      <build>
        <plugins>
          <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <configuration>
              <failIfNoTests>true</failIfNoTests>
              <includes>
                <include>**/*IT.java</include>
              </includes>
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
    </profile>
  </profiles>
</project>
~~~

The Spring Boot repackage plugin is unnecessary because the lab image runs Maven/JUnit rather than a production executable JAR. Plugin versions and test dependencies are managed by the parent/BOM.

Maven Failsafe is bound to both `integration-test` and `verify`; the command to run is `mvn -Pcluster-it verify`. Invoking only a phase before `verify` may not fail the build according to integration test outcomes. See [Maven Failsafe: usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html).

### 3.2. Test Spring Context

File `DiscoveryTestApplication.java`:

~~~java
package com.example.discovery;

import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootConfiguration
@EnableAutoConfiguration
@EnableDiscoveryClient
public class DiscoveryTestApplication {
}
~~~

File `application-discovery-it.properties`:

~~~properties
spring.application.name=discovery-it
spring.main.web-application-type=none

spring.cloud.discovery.enabled=true
spring.cloud.kubernetes.discovery.enabled=true
spring.cloud.kubernetes.discovery.all-namespaces=false
spring.cloud.kubernetes.discovery.use-endpoint-slices=false
spring.cloud.kubernetes.discovery.include-external-name-services=false
spring.cloud.kubernetes.discovery.service-labels.test-suite=discovery-it

spring.cloud.kubernetes.discovery.metadata.add-labels=true
spring.cloud.kubernetes.discovery.metadata.labels-prefix=svc.
spring.cloud.kubernetes.discovery.metadata.add-annotations=false
spring.cloud.kubernetes.discovery.metadata.add-pod-labels=false
spring.cloud.kubernetes.discovery.metadata.add-pod-annotations=false

spring.cloud.kubernetes.discovery.cacheable.blocking.enabled=false
spring.cloud.kubernetes.discovery.cacheable.reactive.enabled=false

spring.cloud.kubernetes.config.enabled=false
spring.cloud.kubernetes.secrets.enabled=false
~~~

The namespace and `include-not-ready` option are passed via `@DynamicPropertySource` in the test class. There is no static instance config for `SimpleDiscoveryClient`, no `@MockBean` replacing `DiscoveryClient`, and no configuration refresh mechanisms enabled outside the scope of this lesson.

## 4. Creating Distinguishable Services and Backends

Save the following as `fixtures.yaml`. Resources omit `namespace` so `apply` can deploy the entire fixture into the run's dedicated namespace.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-ready
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
      cohort: ready
  template:
    metadata:
      labels:
        app: catalog
        cohort: ready
    spec:
      automountServiceAccountToken: false
      containers:
        - name: echo
          image: hashicorp/http-echo:1.0.0
          args: ["-listen=:8080", "-text=catalog"]
          ports:
            - name: api
              containerPort: 8080
          readinessProbe:
            tcpSocket:
              port: api
            periodSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 200m
              memory: 64Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-not-ready
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog
      cohort: not-ready
  template:
    metadata:
      labels:
        app: catalog
        cohort: not-ready
    spec:
      automountServiceAccountToken: false
      containers:
        - name: echo
          image: hashicorp/http-echo:1.0.0
          args: ["-listen=:8080", "-text=catalog-not-ready"]
          ports:
            - name: api
              containerPort: 8080
          readinessProbe:
            tcpSocket:
              port: 65534
            periodSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 200m
              memory: 64Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing
spec:
  replicas: 1
  selector:
    matchLabels:
      app: billing
  template:
    metadata:
      labels:
        app: billing
    spec:
      automountServiceAccountToken: false
      containers:
        - name: echo
          image: hashicorp/http-echo:1.0.0
          args: ["-listen=:8082", "-text=billing"]
          ports:
            - name: api
              containerPort: 8082
          readinessProbe:
            tcpSocket:
              port: api
            periodSeconds: 2
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 200m
              memory: 64Mi
---
apiVersion: v1
kind: Service
metadata:
  name: catalog
  labels:
    test-suite: discovery-it
    team: catalog
    primary-port-name: api
spec:
  publishNotReadyAddresses: false
  selector:
    app: catalog
  ports:
    - name: admin
      port: 90
      targetPort: 9090
    - name: api
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: billing
  labels:
    test-suite: discovery-it
    team: billing
spec:
  selector:
    app: billing
  ports:
    - name: api
      port: 80
      targetPort: 8082
---
apiVersion: v1
kind: Service
metadata:
  name: empty
  labels:
    test-suite: discovery-it
spec:
  selector:
    app: no-such-backend
  ports:
    - name: api
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: excluded
  labels:
    test-suite: other-suite
spec:
  selector:
    app: billing
  ports:
    - name: api
      port: 80
      targetPort: 8082
~~~

`http-echo` can configure its listening port with `-listen` and response body with `-text`; see the [http-echo README](https://github.com/hashicorp/http-echo/blob/main/README.md).

The `catalog-not-ready` Pod runs the server, but its probe intentionally checks an unopened port. Because only readiness fails, the container can keep running without restarting over that probe failure. Do not wait for this Deployment to roll out as Ready: the Not-Ready state is part of the test data.

Admin port 9090 exists solely to test port selection; the fixture does not run an admin server there. Discovery tests catch wrong port selection via assertions, while HTTP tests—if any—call only the `api` port.

Kubernetes controllers automatically populate Endpoints and EndpointSlices from Service selectors. Do not manually patch controller-managed objects expecting fixed data; change Pod replicas or readiness to produce the desired state.

## 5. Real DiscoveryClient Test Code

The `DiscoveryClientIT.java` file below uses JUnit, AssertJ, and Awaitility. Resource mutations are performed via `KubernetesClient`; verified data is fetched through Spring's `DiscoveryClient`.

~~~java
package com.example.discovery;

import java.time.Duration;
import java.util.List;
import java.util.Objects;

import io.fabric8.kubernetes.api.model.Pod;
import io.fabric8.kubernetes.client.KubernetesClient;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest(
    classes = DiscoveryTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
@ActiveProfiles("discovery-it")
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.SAME_THREAD)
class DiscoveryClientIT {

    private static final String NAMESPACE =
        Objects.requireNonNull(System.getenv("TEST_NAMESPACE"),
            "TEST_NAMESPACE must identify the isolated test namespace");

    private static final boolean INCLUDE_NOT_READY =
        Boolean.parseBoolean(
            System.getenv().getOrDefault("INCLUDE_NOT_READY", "false")
        );

    @DynamicPropertySource
    static void discoveryProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.cloud.kubernetes.client.namespace",
            () -> NAMESPACE
        );
        registry.add(
            "spring.cloud.kubernetes.discovery.namespaces[0]",
            () -> NAMESPACE
        );
        registry.add(
            "spring.cloud.kubernetes.discovery.include-not-ready-addresses",
            () -> INCLUDE_NOT_READY
        );
    }

    @Autowired
    ApplicationContext context;

    @Autowired
    KubernetesClient kubernetes;

    private DiscoveryClient discovery;

    @BeforeAll
    void selectRealKubernetesDiscoveryClient() {
        assertThat(NAMESPACE).startsWith("sck-discovery-");

        List<DiscoveryClient> providers =
            context.getBeansOfType(DiscoveryClient.class)
                .values()
                .stream()
                .filter(bean -> bean.getClass().getName()
                    .startsWith("org.springframework.cloud.kubernetes.fabric8."))
                .toList();

        assertThat(providers)
            .as("one real Fabric8 discovery provider must exist")
            .hasSize(1);

        discovery = providers.getFirst();
    }

    @BeforeEach
    void waitForBaseline() {
        convergesTo(2);
    }

    @AfterEach
    void restoreReplicaCount() {
        kubernetes.apps()
            .deployments()
            .inNamespace(NAMESPACE)
            .withName("catalog-ready")
            .scale(2);

        convergesTo(2);
    }

    @Test
    void listsOnlyServicesSelectedByLabels() {
        assertThat(discovery.getServices())
            .containsExactlyInAnyOrder("catalog", "billing", "empty");
    }

    @Test
    void mapsEachServiceToItsOwnBackendAddressesAndPort() {
        assertAllInstances(2);
    }

    @Test
    void returnsNoInstancesForEmptyUnknownAndExcludedServices() {
        assertAllInstances(2);

        assertThat(discovery.getServices()).contains("empty");
        assertThat(discovery.getInstances("empty")).isEmpty();
        assertThat(discovery.getInstances("missing")).isEmpty();
        assertThat(discovery.getInstances("excluded")).isEmpty();
    }

    @Test
    void reflectsReplicaAdditionAndRemoval() {
        kubernetes.apps()
            .deployments()
            .inNamespace(NAMESPACE)
            .withName("catalog-ready")
            .scale(3);

        convergesTo(3);

        kubernetes.apps()
            .deployments()
            .inNamespace(NAMESPACE)
            .withName("catalog-ready")
            .scale(1);

        convergesTo(1);
    }

    private void convergesTo(int readyCatalogReplicas) {
        await()
            .alias("discovery converges in namespace " + NAMESPACE
                + ", ready catalog replicas=" + readyCatalogReplicas
                + ", includeNotReady=" + INCLUDE_NOT_READY)
            .pollInterval(Duration.ofMillis(500))
            .atMost(Duration.ofSeconds(90))
            .untilAsserted(() -> assertAllInstances(readyCatalogReplicas));
    }

    private void assertAllInstances(int readyCatalogReplicas) {
        List<Pod> catalogPods = livePods("catalog");

        List<Pod> readyCohort = catalogPods.stream()
            .filter(pod -> "ready".equals(
                pod.getMetadata().getLabels().get("cohort")))
            .toList();

        List<Pod> notReadyCohort = catalogPods.stream()
            .filter(pod -> "not-ready".equals(
                pod.getMetadata().getLabels().get("cohort")))
            .toList();

        assertThat(catalogPods).hasSize(readyCatalogReplicas + 1);
        assertThat(readyCohort)
            .hasSize(readyCatalogReplicas)
            .allMatch(this::isReady);

        assertThat(notReadyCohort).hasSize(1);
        assertThat(notReadyCohort.getFirst().getStatus().getPhase())
            .isEqualTo("Running");
        assertThat(isReady(notReadyCohort.getFirst())).isFalse();

        List<Pod> billingPods = livePods("billing");
        assertThat(billingPods).hasSize(1).allMatch(this::isReady);

        List<String> catalogHosts =
            selectedHosts(catalogPods);
        List<String> billingHosts =
            selectedHosts(billingPods);

        assertThat(catalogHosts)
            .hasSize(readyCatalogReplicas + (INCLUDE_NOT_READY ? 1 : 0));

        assertThat(discovery.getServices())
            .containsExactlyInAnyOrder("catalog", "billing", "empty");

        assertInstances("catalog", 8080, catalogHosts);
        assertInstances("billing", 8082, billingHosts);
    }

    private List<Pod> livePods(String app) {
        return kubernetes.pods()
            .inNamespace(NAMESPACE)
            .withLabel("app", app)
            .list()
            .getItems()
            .stream()
            .filter(pod -> pod.getMetadata().getDeletionTimestamp() == null)
            .filter(pod -> pod.getStatus() != null)
            .toList();
    }

    private boolean isReady(Pod pod) {
        return pod.getStatus() != null
            && pod.getStatus().getConditions() != null
            && pod.getStatus().getConditions().stream().anyMatch(condition ->
                "Ready".equals(condition.getType())
                    && "True".equals(condition.getStatus()));
    }

    private List<String> selectedHosts(List<Pod> pods) {
        List<Pod> selected = pods.stream()
            .filter(pod -> INCLUDE_NOT_READY || isReady(pod))
            .toList();

        assertThat(selected).allSatisfy(pod ->
            assertThat(pod.getStatus().getPodIP()).isNotBlank());

        return selected.stream()
            .map(pod -> pod.getStatus().getPodIP())
            .toList();
    }

    private void assertInstances(
        String serviceId,
        int expectedPort,
        List<String> expectedHosts
    ) {
        List<ServiceInstance> actual = discovery.getInstances(serviceId);

        assertThat(actual)
            .as("hosts of service %s", serviceId)
            .extracting(ServiceInstance::getHost)
            .containsExactlyInAnyOrderElementsOf(expectedHosts);

        assertThat(actual)
            .extracting(ServiceInstance::getHost, ServiceInstance::getPort)
            .doesNotHaveDuplicates();

        assertThat(actual).allSatisfy(instance -> {
            assertThat(instance.getServiceId()).isEqualTo(serviceId);
            assertThat(instance.getPort()).isEqualTo(expectedPort);
            assertThat(instance.isSecure()).isFalse();
            assertThat(instance.getUri().getScheme()).isEqualTo("http");
            assertThat(instance.getMetadata())
                .containsEntry("k8s_namespace", NAMESPACE)
                .containsEntry("svc.team", serviceId);
        });
    }
}
~~~

### 5.1. Bugs the Suite Can Catch

- Returning `billing` addresses when querying `catalog`: host comparison fails.
- Returning Service port 80 instead of backend port 8080/8082: port assertion fails.
- Picking the first port in the `catalog` fixture: admin value 9090 fails the contract.
- Ignoring discovery labels: Service list or the `excluded` case fails.
- Returning Not-Ready endpoints in default mode: host count and set are wrong.
- Retaining removed endpoints after scale-down: host set fails to converge.
- Returning duplicate endpoints: multiplicity and duplicate checks fail.
- No real Kubernetes implementation in the context: provider selection step fails.

Selecting the provider explicitly here ties to Fabric8 so a `CompositeDiscoveryClient` or `SimpleDiscoveryClient` cannot mask misconfiguration. If the goal is testing the exact `Composite` bean used by production code, add a dedicated test for that bean's wiring and combined results.

### 5.2. Why Use Awaitility?

Kubernetes controllers, Ready conditions, and client data do not update synchronously with the scale command. Awaitility polls the actual condition within a fixed budget instead of guessing with `Thread.sleep`.

The scale call sits outside the poll loop. Placing mutations inside `untilAsserted` can trigger new actions on every retry and distort the test's meaning. Also do not catch and ignore all exceptions: HTTP 403 errors or misconfigurations must surface for investigation.

Usage of `untilAsserted` and timeouts is described in [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage). Lifecycle and sequential execution belong to [JUnit 5](https://docs.junit.org/5.12.2/user-guide/).

`@AfterEach` restores replicas to baseline even if an assertion fails. Resources stay inside the run's namespace; namespace cleanup is handled by orchestration after collecting evidence.

In the illustrative version set, namespace is placed in metadata under key `k8s_namespace`, while the `team` label receives the prefix `svc.team`. Assertions must match the exact metadata contract of your implementation; see [discovery constants for 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/KubernetesDiscoveryConstants.java).

## 6. Permissions of the Test Job

Create `discovery-rbac.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-it
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-it
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments/scale"]
    resourceNames: ["catalog-ready"]
    verbs: ["get", "patch", "update"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-it
subjects:
  - kind: ServiceAccount
    name: discovery-it
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-it
~~~

The Role serves two distinct purposes:

- Read permissions on Pods/Services/Endpoints for discovery and building the oracle.
- Scale permissions on `catalog-ready` to induce fixture mutations.

Scale permissions belong to the **test harness**, not as a general requirement for applications using DiscoveryClient. This test suite also does not prove that a production app works with a minimal read-only Role, since the Job also has fixture-control permissions.

If the goal is verifying minimal RBAC, separate the identity that creates/scales fixtures from the identity of the application under test. Do not add Secret or ConfigMap read permissions since this lesson does not use them. Refer to [Spring Cloud Kubernetes ServiceAccounts](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

## 7. Packaging and Running Tests in the Cluster

### 7.1. Test-Only Image

Create `Dockerfile`:

~~~dockerfile
FROM maven:3.9.9-eclipse-temurin-21
WORKDIR /tests
COPY pom.xml .
COPY src ./src
RUN mvn -B -DskipTests test-compile
ENTRYPOINT ["mvn", "-B", "-Pcluster-it", "verify"]
~~~

The build layer only compiles tests; Kubernetes tests run when the Job executes. This image contains Maven and test sources and must not be used as a production release image.

Build from the project directory:

~~~powershell
docker build -t sck-discovery-it:dev-001 .
~~~

For kind:

~~~powershell
kind load docker-image sck-discovery-it:dev-001 --name sck-local
~~~

For minikube:

~~~powershell
minikube image load sck-discovery-it:dev-001 -p sck-local
~~~

For a remote cluster, push to a registry reachable by the nodes and use that image reference in the Job. Do not run local cluster load commands and assume the image exists on remote nodes.

### 7.2. Job Executing JUnit

Create `discovery-job.yaml`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: discovery-it
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 900
  template:
    metadata:
      labels:
        app: discovery-it-runner
    spec:
      serviceAccountName: discovery-it
      automountServiceAccountToken: true
      restartPolicy: Never
      containers:
        - name: tests
          image: sck-discovery-it:dev-001
          imagePullPolicy: Never
          env:
            - name: TEST_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: INCLUDE_NOT_READY
              value: "false"
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1536Mi
~~~

`imagePullPolicy: Never` fits when the image has already been loaded into the lab cluster. If using a registry, adjust the pull policy accordingly. Echo backend images must still exist on the node or be pulled successfully.

The Job needs connectivity to the Kubernetes API. The Maven example might also download plugins/dependencies at runtime; if CI blocks external repository access, prepare a mirror or full cache and test the offline path separately.

`backoffLimit: 0` ensures a failing test run is not retried as a whole and hides instability signals. `activeDeadlineSeconds` bounds the Job duration, distinct from the 90-second convergence limit per assertion. See [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

### 7.3. Dedicated Namespace per Run

Commands use PowerShell and assume an IPv4 single-stack cluster with the right context:

~~~powershell
$KubeContext = 'kind-sck-local'
$TestNamespace = 'sck-discovery-' + [guid]::NewGuid().ToString('N').Substring(0, 8)

kubectl --context $KubeContext create namespace $TestNamespace
kubectl --context $KubeContext -n $TestNamespace apply -f fixtures.yaml
kubectl --context $KubeContext -n $TestNamespace apply -f discovery-rbac.yaml
~~~

Use the profile's context if using minikube. Confirm the `apply` commands succeed before continuing.

Quickly inspect the fixture:

~~~powershell
kubectl --context $KubeContext -n $TestNamespace get services
kubectl --context $KubeContext -n $TestNamespace get pods -o wide
kubectl --context $KubeContext -n $TestNamespace get endpoints catalog billing empty
~~~

For `catalog-not-ready`, `Running` with `0/1 Ready` is intentional. Do not edit the probe to “make the cluster green” before running tests.

Create the Job:

~~~powershell
kubectl --context $KubeContext -n $TestNamespace apply -f discovery-job.yaml
~~~

### 7.4. Tracking Both Complete and Failed States

Creating the Job only proves the API accepted the resource. CI must wait for a terminal state and fail when tests or infrastructure fail.

Time-bounded PowerShell example:

~~~powershell
$DeadlineUtc = [DateTime]::UtcNow.AddMinutes(16)
$JobSucceeded = $false

while ([DateTime]::UtcNow -lt $DeadlineUtc) {
    $JobJson = kubectl --context $KubeContext -n $TestNamespace get job discovery-it -o json
    if ($LASTEXITCODE -ne 0) {
        throw 'Cannot read test Job state'
    }

    $JobState = $JobJson | ConvertFrom-Json

    if ($JobState.status.conditions | Where-Object {
        $_.type -eq 'Failed' -and $_.status -eq 'True'
    }) {
        break
    }

    if ($JobState.status.conditions | Where-Object {
        $_.type -eq 'Complete' -and $_.status -eq 'True'
    }) {
        $JobSucceeded = $true
        break
    }

    Start-Sleep -Seconds 2
}

kubectl --context $KubeContext -n $TestNamespace get job discovery-it -o wide
kubectl --context $KubeContext -n $TestNamespace get pods -o wide
kubectl --context $KubeContext -n $TestNamespace logs job/discovery-it -c tests --tail=400 --timestamps=true

if (-not $JobSucceeded) {
    kubectl --context $KubeContext -n $TestNamespace get events --sort-by=.metadata.creationTimestamp
    throw 'Discovery integration test failed or exceeded its time budget'
}
~~~

If the Job failed to start the container, logs might not exist; Events and Pod state will pinpoint image, mount, or scheduling errors. Never treat missing logs as a passing test.

Maven verify must report executed test counts with zero failures/errors; `failIfNoTests` guards against pattern mistakes causing zero integration tests to execute. Retain run logs and reports per CI policy before deleting the Pod/namespace.

### 7.5. Running the include-not-ready Variant

The test suite reads `INCLUDE_NOT_READY` when creating the Spring context. Rerun the full flow with:

~~~yaml
- name: INCLUDE_NOT_READY
  value: "true"
~~~

Create a **new namespace** and new Job from scratch for this variant. Do not modify an environment variable inside an already-running Spring context expecting `DiscoveryClient` to recreate itself with new settings.

Expectations:

| Mode | `catalog` at Baseline | `billing` |
| --- | --- | --- |
| `false` | Two Ready addresses | One Ready address |
| `true` | Two Ready addresses and the Not-Ready address | One Ready address |

In both modes, assertions still verify actual hosts and exact ports. Returning any three instances is not enough for the second variant to pass.

Keep `publishNotReadyAddresses=false` on the Service unchanged so two control mechanisms are not mixed. Another variant can test Kubernetes's `publishNotReadyAddresses`, but with its own expectations.

### 7.6. Collecting Evidence and Cleaning Up the Right Namespace

If a test fails, prioritize retaining:

- JUnit/Maven logs and names of failing tests/assertions.
- Dependency versions, test image, and `include-not-ready` setting.
- Pod list including IPs, readiness, and deletion timestamps if scaling.
- Services along with Endpoints in the test namespace.
- Relevant Events if the failure stems from infrastructure.

Even though the namespace holds synthetic fixtures, still do not export runner tokens, kubeconfigs, or Secrets. Once evidence has been collected:

~~~powershell
if ($TestNamespace -notmatch '^sck-discovery-[0-9a-f]{8}$') {
    throw 'Unexpected test namespace'
}

kubectl --context $KubeContext delete namespace $TestNamespace
~~~

In CI, put collection and cleanup in a block that runs even on test failure. Preserve the build failure status; successful cleanup must never overwrite test failure.

## 8. Extending the Contract Without Mixing Modes

### 8.1. Multiple Namespaces with Same-Named Services

Create two separate namespaces, each with a `catalog` Service but distinct backends and identifying labels.

| Discovery Configuration | Expectation to Verify |
| --- | --- |
| Namespace A only | No addresses or metadata from B |
| Namespace B only | No addresses or metadata from A |
| List of A and B | `getServices()` may contain a single `catalog` name; `getInstances("catalog")` must reflect the instance set in selected scope |
| Unselected Namespace C | Contributes no data even with a same-named Service |

Do not claim namespace isolation using a fixture that only has resources in one namespace. Without control data in B, the test cannot catch a client accidentally reading more broadly.

Do not invent `namespace/service` strings assuming the implementation treats that as a service ID. Verify namespaces via metadata and scope configuration. With multiple namespaces, RoleBindings should target only permitted namespaces; avoid granting a broad ClusterRole just to make tests green.

### 8.2. EndpointSlice Must Have Its Own Fixture and Client Path

In EndpointSlice mode, one Service can correspond to multiple slices. The client must aggregate endpoints across all related slices via label `kubernetes.io/service-name`, rather than treating slice names as service IDs. See [EndpointSlice API](https://kubernetes.io/docs/reference/kubernetes-api/discovery/endpoint-slice-v1/).

The test matrix should include:

| Case | Data | Key Assertion |
| --- | --- | --- |
| Two slices, same Service | Each slice holds part of the backends | Does not drop the second slice |
| Slice from another Service | Distinguishable host/port | Not mixed into the queried Service |
| Added slice | One new address in a new slice | Instance set grows by exactly one address |
| Deleted slice | Part of backends removed | Addresses belonging to that slice disappear |
| Readiness | Endpoints with ready true/false | Matches the client's `include-not-ready` contract |
| Multiple port groups | Same port name but different backend port numbers | Host/port pairs match per group |
| IPv6 or dual-stack | Addresses per `addressType` | Does not mangle host/URI, does not apply IPv4-only oracles blindly |

If you need fixed fixtures with multiple slices without creating hundreds of Pods, use a selectorless Service with test-owned slices. Attach a distinct `managed-by` label so selector controllers do not overwrite data. Simulated addresses in such fixtures only test mapping, not live callable backends.

Conversely, testing real controllers should use selector-based Services and real Pods like the main example. Both fixture styles test two distinct behavioral layers.

Simply flipping `spring.cloud.kubernetes.discovery.use-endpoint-slices` is not enough to prove the test exercised that API: you need supporting implementation/versions, permissions on `discovery.k8s.io/endpointslices`, and evidence the client actually queried that API path. [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) explains the relationship among Services, slices, and backends.

### 8.3. Primary Port, HTTPS, and Metadata

The main example checks `primary-port-name=api`. Add independent cases if production uses other rules:

- Primary port from a property when the Service has no matching label.
- Both label and property present to test precedence.
- Ports named `http`/`https` when no primary port is configured.
- Label/annotation metadata toggled on or off.
- Endpoints with multiple target-port groups.
- `ExternalName`, headless, or special Service types if actually used.

Do not turn “the client returned some port” into an acceptable contract. Specify expected port numbers and schemes per case.

`isSecure=true` or an `https` URI scheme reflects only discovery data/configuration rules. It does not prove TLS handshakes, certificates, hostname verification, or valid response bodies. Add dedicated connectivity tests if requirements cover those behaviors.

### 8.4. Caching and Resource Churn

The example disables extra discovery caching layers to keep scope clear. If production enables caching in DiscoveryClient or Spring Cloud LoadBalancer, run the churn scenarios with that cache configuration enabled:

1. Wait until baseline is visible through the read path under test.
2. Mutate one resource.
3. Poll until the new result set matches.
4. Record convergence time within your chosen budget.
5. Verify old addresses disappeared, not just that new addresses appeared.

One passing assertion does not prove a convergence SLO under all conditions. Measuring performance or latency under load requires a dedicated experiment with sample counts and controlled conditions.

## 9. Test Patterns Prone to False Greens

| Pattern | Why Insufficient? | How to Improve |
| --- | --- | --- |
| Asserting non-empty list only | Client might return the wrong Service | Compare exact host/port and service ID |
| Asserting instance count only | Two wrong addresses still match count | Verify the exact address set |
| Asserting first element | Ordering is not a stable contract | Use order-independent comparisons |
| Converting to `Set` immediately | Hides duplicate instances | Keep `List` and verify multiplicities |
| Using same algorithm to build expected values | Test repeats implementation bugs | Use independent fixtures and oracles |
| Mocking `DiscoveryClient` to return fixtures | Verifies only stubs or caller logic | Use real client for adapter tests |
| Fixed sleep | Wastes time on fast hosts, fails on slow ones | Poll conditionally with a timeout |
| Catching all exceptions and retrying | Hides permission or config errors | Wait only for legitimate convergence states |
| Calling Service URL and concluding discovery works | Calls might go purely through DNS/ClusterIP | Call and assert `DiscoveryClient` directly |
| Testing only one namespace | No control for isolation | Add a second namespace with same-named data |
| Marking PASS once Job is created | Tests may not have run or may have failed | Check terminal Job status and Maven result |

When using a mock API server to tighten feedback loops, the mock must serve proper `list`/`get` and `watch` if the implementation watches. Tests must assert requests target the right namespace, label/field selectors, and API resource. Mock CRUD does not run Kubernetes controllers, so creating a Service in a mock does not generate backends like a real cluster.

Mock servers let you test edge data shapes faster, while keeping a set of in-cluster tests catches differences in APIs, RBAC, and controllers.

## 10. Diagnosing Failing Integration Tests

| Symptom | Priority Evidence | Investigation Direction |
| --- | --- | --- |
| Fabric8 provider not found | Spring context report and dependencies | Starter, profile, auto-configuration, and client mode |
| Kubernetes API returns 403 | Verb, resource, and namespace in error | ServiceAccount, RoleBinding, read or scale permissions |
| `catalog` has 3 instances when `include=false` | Endpoints `addresses`/`notReadyAddresses` and Pod Ready | `include-not-ready`, `publish-not-ready`, and implementation |
| `catalog` returns port 9090 | Service labels and Endpoints ports | Primary port selection rules |
| `getServices` includes `excluded` | `service-labels` map config and Service labels | Property binding, fixture, or client filter |
| Old host remains after scaling | Pod deletion timestamp, Endpoints, and discovery output | Controller not converged, cache, or incomplete mutation |
| Maven runs zero tests | Profile, include patterns, and test counts | Failsafe/`verify`, never allow zero-test passes |
| Job never starts container | Describe Pod and Events | Image not loaded/pulled, node resources, or policy |
| Laptop test fails while Job passes | Execution identity and location | Kubeconfig, namespace, and in-cluster detection |

Collect diagnostics inside the run's namespace:

~~~powershell
kubectl --context $KubeContext -n $TestNamespace get pods -o wide
kubectl --context $KubeContext -n $TestNamespace get services -o yaml
kubectl --context $KubeContext -n $TestNamespace get endpoints catalog billing empty excluded -o yaml
kubectl --context $KubeContext -n $TestNamespace get events --sort-by=.metadata.creationTimestamp
~~~

Only increase timeouts after confirming the system is making valid progress yet slower than budgeted. Longer timeouts cannot fix a wrong namespace, wrong label, missing permission, or uncreated provider.

## 11. Lesson Completion Criteria

- [ ] Version set, implementation, and API endpoint are documented explicitly.
- [ ] Tests use the real `DiscoveryClient` for Kubernetes mapping verification.
- [ ] At least two Services have distinguishable hosts and backend ports.
- [ ] Instance sets are compared accurately, order-independently, and without masking duplicates.
- [ ] Empty, non-existent, and label-excluded Services are covered.
- [ ] Non-Ready endpoint cases run under both configuration modes.
- [ ] Scale-up and scale-down cases wait for convergence with bounded assertions.
- [ ] Tests verify namespace metadata matching the version's contract.
- [ ] Test identity and fixture-control permissions are separated from production permissions.
- [ ] CI detects failures, timeouts, and zero-test executions.
- [ ] Each run's namespace is isolated and cleaned up after capturing evidence.
- [ ] Conclusions are not stretched from Endpoints tests to EndpointSlice, HTTP, TLS, or load balancing without corresponding tests.

Appropriate completion evidence is a test report executed against concrete fixtures, stating the `include-not-ready` mode, per-Service mapping results, and convergence after replica changes. From there, you have a solid foundation to add connectivity or Spring Cloud LoadBalancer tests if the real application uses those features.
