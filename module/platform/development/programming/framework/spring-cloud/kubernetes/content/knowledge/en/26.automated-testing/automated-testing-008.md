# Testing Resource Updates, Refresh, and Recreated Beans

## Objectives and Use Cases

In the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module, testing configuration updates must go beyond stating “the ConfigMap changed”. We need to know whether the application loaded the new value, which value the consumer is using, and which beans were actually recreated.

For example, `refresh-demo` reads a greeting from a ConfigMap. After changing `demo.greeting.prefix` from a pre-update value to a post-update value, the test must prove simultaneously:

- The Kubernetes resource was updated in the right place.
- The application's Spring `Environment` reflects the new value.
- The `@RefreshScope` bean's target uses the new value and has a new identity.
- Under this lesson's refresh strategy, the process and application context remain the original instances.

These checks distinguish refresh from a Pod/container or context restart. They also separate RBAC errors, ConfigMap reading, Configuration Watcher, Actuator, and bean lifecycles.

The examples use Spring Boot 3.5.x, Spring Cloud Context in the 4.3.x line, and Spring Cloud Kubernetes 3.3.x running on the JVM. Select a BOM compatible with your project and pin the watcher image version. The samples do not assume this JVM refresh mechanism works as-is for AOT/native images.

## 1. The Chain of Behavior to Test

A configuration update is a multi-step sequence, not a single atomic operation:

```mermaid
sequenceDiagram
    participant T as Test runner
    participant K as Kubernetes API
    participant W as Configuration Watcher
    participant A as Application
    participant S as RefreshScope
    participant B as Target bean

    T->>A: Read baseline and exercise current target
    T->>K: Patch one key in ConfigMap
    K-->>T: Resource saved, new resourceVersion
    K-->>W: Notify resource change
    W->>A: POST /actuator/refresh
    A->>K: Reload config sources per configured mechanism
    A->>A: Update Environment and publish change event
    A->>S: Evict cached target
    T->>A: Call consumer to observe
    A->>S: Invoke method through proxy
    S->>B: Instantiate new target on demand
    B-->>T: New value and new targetId
```

The diagram illustrates the **API ConfigMap read + watcher HTTP refresh** path. If using volumes or Spring Cloud Bus, data/notification paths differ, yet you must still verify all the way to the consumer.

Different milestones carry different meanings:

| Milestone | Evidence | What Remains Unproven |
| --- | --- | --- |
| Kubernetes stores new resource | Re-read data, UID, and `resourceVersion` | Application received the change |
| Watcher detects event | Watcher logs or telemetry | HTTP refresh succeeded |
| Refresh request processed | Expected HTTP response/events | Consumer is using the new value |
| Environment holds new value | Value read from `Environment` | A singleton that captured the value at creation updates automatically |
| Target holds new value and identity | Observed inside target via method call | Whole context was recreated |
| Context/process markers stay unchanged | Marker, Pod UID, and container info | Every other bean refreshed or entire system switched atomically |

Per [ContextRefresher 4.3.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java), refresh coordinates updating the `Environment`, publishing change events, and refreshing refresh scope. Do not infer that every singleton is replaced.

## 2. Distinguishing Refresh, Rebind, and Restart

| Mechanism | Typical Behavior | Test Expectation |
| --- | --- | --- |
| Rebinding a mutable config bean | Property values rebound per supported mechanism | Consumer reads new value; do not assume object identity changes |
| RefreshScope | Drops cached target; proxy stays as entry point | After method invocation, new target holds new configuration |
| Restart application context | Reinitializes context via restart mechanism | Many singletons may be recreated; fixture context marker changes |
| Restart container or replace Pod | Process restarts and loads config at startup | Process marker changes; Pod UID may stay same on container restart |
| ConfigMap update only | Resource changes on Kubernetes side | No expectation consumer auto-updates without an active update mechanism |

A bean using `@Value` and instantiated once typically keeps the value injected at startup. Changing `Environment` alone does not re-inject that field.

With `@ConfigurationProperties`, check bean kind, registration style, and rebind behavior of your active version line. Never assume a record or constructor-bound immutable object behaves identically to a mutable bean. In the main example, we use an explicitly recreated snapshot bean to observe the lifecycle.

Putting `@RefreshScope` on a `@Configuration` class does not automatically put every `@Bean` inside into refresh scope. Placing the annotation directly on the bean whose target should swap is clearer. Limits and usage are covered in [Spring Cloud Context 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

### Why Comparing Proxies Is Misleading

Spring normally injects a scoped proxy into consumers. The proxy instance can stay identical even after the backing target swaps.

Therefore, the following checks are insufficient:

- Calling `context.getBean(...)` twice and expecting different references.
- Checking the proxy's identity hash code to conclude the target was recreated.
- Inspecting the proxy class name.
- Checking only that the bean still exists after refresh.

This lesson generates a UUID **inside the target** and returns it from a target method. A changed UUID alongside the new value is direct evidence of target recreation.

`RefreshScope` creates targets lazily upon use. Thus, after refresh you must invoke a method to observe; do not demand the constructor ran just because the refresh request returned. See [RefreshScope 4.3.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

## 3. Define the Test Contract Before Choosing Tools

This lab chooses the following contract:

| Component | Choice |
| --- | --- |
| Configuration source | ConfigMap read via Kubernetes API |
| Notification mechanism | Configuration Watcher over HTTP |
| Strategy | Refresh within the same application session |
| Initial replica count | Single replica, avoiding cross-Pod mixing |
| Test key | `demo.greeting.prefix` |
| Consumer | `@RefreshScope` snapshot bean |
| Data | Unique test string per run |
| Pass condition | New value in Environment and target; `targetId` changes; context marker and Pod UID stay unchanged |

Separate two test layers:

1. **In-JVM integration test:** mutate a test-controlled property source, invalidate refresh scope, and verify the target.
2. **In-cluster test:** edit the real ConfigMap, never call refresh from the test, and wait for watcher and application to complete the chain.

The first layer gives fast feedback and catches missing scope or consumers caching stale values. The second layer catches namespace, label, RBAC, watcher discovery, HTTP path, and config-reload errors.

Never call `RefreshScope.refreshAll()` in a watcher test to “help” the application update. Doing so can hide a completely broken watcher.

## 4. Preparing the ConfigMap-Reading Fixture

The application project needs Spring Web, Actuator, and the config starter matching its client family, for example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

This dependency excerpt assumes a project already managing versions via compatible Spring Boot and Spring Cloud BOMs. The Java classes below belong to example package `com.example.refresh`, each public class in its own file.

ConfigMap in the run's isolated namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: refresh-demo
  namespace: refresh-it-example
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  demo.greeting.prefix: "before-example"
```

When automated, the orchestrator substitutes the namespace and `before-example` with values unique to the run ID. The runner must know the exact initial value so it never accidentally accepts a fallback.

Do not use an immutable ConfigMap for this in-place update scenario. The test mutates `data` values rather than merely editing annotations or re-applying identical content.

Configuration `application-refresh-test.yml`:

```yaml
spring:
  application:
    name: refresh-demo
  main:
    cloud-platform: KUBERNETES
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      client:
        namespace: ${TEST_NAMESPACE}
      config:
        enabled: true
        enable-api: true
        name: refresh-demo
        namespace: ${TEST_NAMESPACE}
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        enabled: false
      reload:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
  health:
    kubernetes:
      enabled: false
```

The application only needs to read the ConfigMap; it does not need DiscoveryClient to serve the observation endpoint. Watcher is a separate process with its own discovery config to locate target applications.

In the illustrative version line, in-app reload has been deprecated. The lesson sets `reload.enabled=false` and uses the watcher controller so two paths do not trigger refresh simultaneously. See [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

Config Data is enabled via `spring.config.import`; do not mix with bootstrap in this fixture. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### Service and Pod Identity to Observe

The application Service is named `refresh-demo`, its selector targets the Pod, and it exposes an HTTP port named `http` at the application port, e.g., 8080. In this simple flow, ConfigMap name, application name, and Service name match so watcher finds the target cleanly.

The Deployment selects profile `refresh-test` and passes:

```yaml
# Excerpt of the application container's env.
env:
  - name: SPRING_PROFILES_ACTIVE
    value: refresh-test
  - name: TEST_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
```

The management port in this lesson shares the HTTP port to reduce variables. If your project separates the management port or changes the Actuator base path, configure the watcher for that exact target path.

Exposing `refresh` does not mean every caller is authorized to invoke it. Fixtures must grant the watcher access to the management path per the chosen security setup; if Spring Security is present, account for authentication, authorization, and CSRF on POST requests. Never expose management endpoints to the public Internet for testing convenience. Exposing and securing endpoints is described in [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

## 5. Creating an Observable Signal for the Target Bean

### Snapshot and Context Marker Configuration

`SnapshotConfiguration.java`:

```java
package com.example.refresh;

import java.util.UUID;

import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class SnapshotConfiguration {

    public static final String PREFIX_KEY = "demo.greeting.prefix";

    @Bean
    @RefreshScope
    public GreetingSnapshot greetingSnapshot(Environment environment) {
        return new GreetingSnapshot(
                environment.getRequiredProperty(PREFIX_KEY));
    }

    @Bean
    public RuntimeMarker runtimeMarker() {
        return new RuntimeMarker(UUID.randomUUID().toString());
    }

    public record RuntimeMarker(String id) {
    }

    public record TargetSnapshot(String prefix, String targetId) {
    }

    public static class GreetingSnapshot {

        private final String prefix;
        private final String targetId = UUID.randomUUID().toString();

        public GreetingSnapshot(String prefix) {
            this.prefix = prefix;
        }

        public TargetSnapshot read() {
            return new TargetSnapshot(prefix, targetId);
        }
    }
}
```

`GreetingSnapshot` and its `read()` method are non-final to work with class-based proxies in this setup. The records here are merely DTOs/markers; they are not `@ConfigurationProperties` record beans expected to rebind.

The target captures `prefix` once in its constructor. If only `Environment` changes without swapping the target, it still returns the old prefix. That is intentional so missing-refresh bugs are never masked.

`RuntimeMarker` is a regular singleton without refresh scope. In this fixture, the marker detects a fresh context or process restart rather than just a target swap.

### Endpoint Reading Results Through the Consumer

`RefreshObservationController.java`:

```java
package com.example.refresh;

import com.example.refresh.SnapshotConfiguration.GreetingSnapshot;
import com.example.refresh.SnapshotConfiguration.RuntimeMarker;
import com.example.refresh.SnapshotConfiguration.TargetSnapshot;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RefreshObservationController {

    private final Environment environment;
    private final GreetingSnapshot snapshot;
    private final RuntimeMarker runtimeMarker;

    public RefreshObservationController(
            Environment environment,
            GreetingSnapshot snapshot,
            RuntimeMarker runtimeMarker) {
        this.environment = environment;
        this.snapshot = snapshot;
        this.runtimeMarker = runtimeMarker;
    }

    @GetMapping("/internal/test/refresh-observation")
    public Observation observe() {
        return new Observation(
                environment.getRequiredProperty(
                        SnapshotConfiguration.PREFIX_KEY),
                snapshot.read(),
                runtimeMarker.id(),
                environment.getRequiredProperty("POD_UID"));
    }

    public record Observation(
            String environmentPrefix,
            TargetSnapshot target,
            String contextMarker,
            String podUid) {
    }
}
```

The fixture application has a root `@SpringBootApplication` scanning the package above. This endpoint serves controlled test environments only, not a production interface to expose broadly.

An initial response looks like:

```json
{
  "environmentPrefix": "before-example",
  "target": {
    "prefix": "before-example",
    "targetId": "uuid-target-before"
  },
  "contextMarker": "uuid-context",
  "podUid": "uid-pod"
}
```

Calling the endpoint before updating ensures the current target was already instantiated. If the target was never exercised beforehand, seeing it created for the first time after the update does not prove an old target was replaced.

The `Environment` and target fields are read at two closely spaced moments, not inside a global transaction. Mid-refresh, one response may capture a transitional state. The test waits for convergence where both values align.

## 6. Fast Integration Test for Refresh Scope

This test uses only an in-memory property source and a minimal Spring context. It does not read a ConfigMap, run the watcher, or prove Config Data reloaded.

`SnapshotScopeIT.java`:

```java
package com.example.refresh;

import java.util.LinkedHashMap;
import java.util.Map;

import com.example.refresh.SnapshotConfiguration.GreetingSnapshot;
import com.example.refresh.SnapshotConfiguration.RuntimeMarker;
import com.example.refresh.SnapshotConfiguration.TargetSnapshot;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.cloud.context.scope.refresh.RefreshScope;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.core.env.MapPropertySource;

import static org.assertj.core.api.Assertions.assertThat;

@Tag("integration")
class SnapshotScopeIT {

    @Test
    void replacesTargetAfterScopeInvalidationWithoutReplacingProxy() {
        Map<String, Object> values = new LinkedHashMap<>();
        values.put(SnapshotConfiguration.PREFIX_KEY, "v1");

        try (AnnotationConfigApplicationContext context =
                     new AnnotationConfigApplicationContext()) {

            context.getEnvironment().getPropertySources()
                    .addFirst(new MapPropertySource("controlled-test", values));
            context.register(RefreshScope.class, SnapshotConfiguration.class);
            context.refresh();

            GreetingSnapshot proxy =
                    context.getBean(GreetingSnapshot.class);
            RuntimeMarker marker =
                    context.getBean(RuntimeMarker.class);
            TargetSnapshot before = proxy.read();

            values.put(SnapshotConfiguration.PREFIX_KEY, "v2");

            assertThat(context.getEnvironment().getProperty(
                    SnapshotConfiguration.PREFIX_KEY)).isEqualTo("v2");
            assertThat(proxy.read().prefix()).isEqualTo("v1");

            boolean invalidated = context.getBean(RefreshScope.class)
                    .refresh("greetingSnapshot");
            assertThat(invalidated).isTrue();

            TargetSnapshot after = proxy.read();

            assertThat(after.prefix()).isEqualTo("v2");
            assertThat(after.targetId()).isNotEqualTo(before.targetId());
            assertThat(context.getBean(GreetingSnapshot.class))
                    .isSameAs(proxy);
            assertThat(context.getBean(RuntimeMarker.class))
                    .isSameAs(marker);
        }
    }
}
```

The test verifies three things:

1. Changing the source value alone does not replace an already-instantiated target.
2. After scope invalidation, a call through the proxy gets a fresh target.
3. Both the proxy and non-refresh-scoped singletons remain the exact same instances.

This is an integration test of how the application constructs snapshots with refresh scope. It does not exercise `ContextRefresher.refresh()` or the `/actuator/refresh` HTTP path. To test reloading a specific Config Data source, write a dedicated integration test for that source or use the cluster scenario below.

The test uses test dependencies like Spring Boot Starter Test and Spring Cloud Context already pulled in by application dependencies. Tags/`*IT` names must be selected explicitly by the build tool; never assume annotations configure the Maven lifecycle automatically.

## 7. Preparing Watcher and Permissions for the Cluster Scenario

Before running automated tests, the fixture must have a ready watcher configured for the run's namespace.

Conditions to check:

- Watcher watches the exact namespace holding the ConfigMap.
- ConfigMap carries the label `spring.cloud.kubernetes.config: "true"`.
- If informer filtering mode is enabled in your version, the resource carries any additional required filter labels.
- Watcher's discovery finds the `refresh-demo` Service instance.
- Port and Actuator path match actual configuration.
- Watcher uses the HTTP refresh strategy, not shutdown.
- Requests from watcher to the application are allowed by network policies and endpoint security.
- No second reload mechanism inside the application is doing the watcher's job concurrently.

Some namespace-scoped watcher settings can be passed via environment variables such as `SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0`. Discovery configuration must also cover the matching scope; resource watch scope and target-application discovery scope are two settings to verify separately.

When the ConfigMap name does not match the target application name, configure application mapping using the watcher's mechanism rather than assuming every ConfigMap automatically locates its consumer. Label, annotation, and HTTP path details are in [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

### Separating Three Identities

| Identity | Permissions for the Test |
| --- | --- |
| `refresh-demo` application | Read ConfigMaps via API in the namespace, including verbs required by Config PropertySource |
| Configuration Watcher | Read/watch resources and discovery data needed to locate target applications |
| Test runner | Read and update the fixture's dedicated ConfigMap; call observation endpoint |

The application does not need ConfigMap write permissions. The runner does not need `cluster-admin`. The orchestrator can create namespaces/Deployments and gather logs with a separate identity rather than granting those broad rights to the application Pod.

Example rule excerpt for a runner that only edits the `refresh-demo` ConfigMap in its isolated namespace:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["refresh-demo"]
    verbs: ["get", "patch", "update"]
```

The RoleBinding for this rule must bind to the runner's exact ServiceAccount. Creating/deleting fixtures is handled separately by the orchestrator.

Watcher permissions must match the real image and active mode. If watcher still initializes a Secret informer, adjust configuration per your version before tightening permissions; do not assume disabling Secrets on the **application** disables Secret watching on the **watcher**. This lesson only updates ConfigMap data and does not require placing real Secrets into the fixture.

## 8. End-to-End Test via Real ConfigMap Updates

### Input Prerequisites

The runner below executes in a Job in the same cluster and uses a ServiceAccount scoped to the test namespace. The Kubernetes client picks up in-cluster config inside the Job without relying on an admin kubeconfig on a developer laptop.

Required environment variables:

| Variable | Illustrative Value |
| --- | --- |
| `TEST_NAMESPACE` | Unique namespace of the current run |
| `CONFIGMAP_NAME` | `refresh-demo` |
| `APP_BASE_URL` | `http://refresh-demo.<namespace>.svc.cluster.local:8080` |
| `INITIAL_PREFIX` | Initial string written to the ConfigMap by the orchestrator |

The application Deployment has one replica and must not roll out during the test. Both the app and watcher must be Ready; watcher discovery data must be initialized before inducing changes.

The runner needs JUnit Jupiter, AssertJ, Awaitility, Spring Web for `RestClient`, and Fabric8 Kubernetes Client. Keep the Fabric8 version aligned with your chosen dependency family; never mix arbitrary versions.

### Test Code

`ResourceRefreshIT.java`:

```java
package com.example.refreshtest;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.UUID;

import io.fabric8.kubernetes.api.model.ConfigMap;
import io.fabric8.kubernetes.api.model.ConfigMapBuilder;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.KubernetesClientBuilder;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Tag("cluster")
class ResourceRefreshIT {

    private static final String KEY = "demo.greeting.prefix";

    @Test
    void updatesResourceAndRecreatesTargetWithoutRestartingApplication() {
        String namespace = requiredEnv("TEST_NAMESPACE");
        String configMapName = requiredEnv("CONFIGMAP_NAME");
        String initialPrefix = requiredEnv("INITIAL_PREFIX");
        String expectedPrefix = "after-" + UUID.randomUUID();

        RestClient application = applicationClient(
                requiredEnv("APP_BASE_URL"));

        try (KubernetesClient kubernetes =
                     new KubernetesClientBuilder().build()) {

            ConfigMap resourceBefore = kubernetes.configMaps()
                    .inNamespace(namespace)
                    .withName(configMapName)
                    .get();

            assertThat(resourceBefore).isNotNull();
            assertThat(resourceBefore.getData())
                    .containsEntry(KEY, initialPrefix);
            assertThat(resourceBefore.getMetadata().getUid()).isNotBlank();
            assertThat(resourceBefore.getMetadata().getResourceVersion())
                    .isNotBlank();

            Observation before = readObservation(application);
            assertThat(before.environmentPrefix()).isEqualTo(initialPrefix);
            assertThat(before.target().prefix()).isEqualTo(initialPrefix);
            assertThat(before.target().targetId()).isNotBlank();
            assertThat(before.contextMarker()).isNotBlank();
            assertThat(before.podUid()).isNotBlank();

            // Single resource mutation outside the polling loop.
            kubernetes.configMaps()
                    .inNamespace(namespace)
                    .withName(configMapName)
                    .edit(current -> new ConfigMapBuilder(current)
                            .addToData(KEY, expectedPrefix)
                            .build());

            ConfigMap persisted = kubernetes.configMaps()
                    .inNamespace(namespace)
                    .withName(configMapName)
                    .get();

            assertThat(persisted).isNotNull();
            assertThat(persisted.getData())
                    .containsEntry(KEY, expectedPrefix);
            assertThat(persisted.getMetadata().getUid())
                    .isEqualTo(resourceBefore.getMetadata().getUid());
            assertThat(persisted.getMetadata().getResourceVersion())
                    .isNotEqualTo(resourceBefore.getMetadata()
                            .getResourceVersion());

            // Do not call POST /actuator/refresh in the watcher test.
            await()
                    .alias("Watcher causes consumer to use new target")
                    .pollInterval(Duration.ofMillis(500))
                    .atMost(Duration.ofSeconds(90))
                    .ignoreException(ResourceAccessException.class)
                    .untilAsserted(() -> {
                        Observation after = readObservation(application);

                        assertThat(after.environmentPrefix())
                                .isEqualTo(expectedPrefix);
                        assertThat(after.target().prefix())
                                .isEqualTo(expectedPrefix);
                        assertThat(after.target().targetId())
                                .isNotEqualTo(before.target().targetId());
                        assertThat(after.contextMarker())
                                .isEqualTo(before.contextMarker());
                        assertThat(after.podUid())
                                .isEqualTo(before.podUid());
                    });
        }
    }

    private static RestClient applicationClient(String baseUrl) {
        HttpClient engine = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(engine);
        factory.setReadTimeout(Duration.ofSeconds(2));

        return RestClient.builder()
                .requestFactory(factory)
                .baseUrl(baseUrl)
                .build();
    }

    private static Observation readObservation(RestClient client) {
        Observation response = client.get()
                .uri("/internal/test/refresh-observation")
                .retrieve()
                .body(Observation.class);

        assertThat(response).isNotNull();
        assertThat(response.target()).isNotNull();
        return response;
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required environment variable: " + name);
        }
        return value;
    }

    public record TargetSnapshot(String prefix, String targetId) {
    }

    public record Observation(
            String environmentPrefix,
            TargetSnapshot target,
            String contextMarker,
            String podUid) {
    }
}
```

Editing the ConfigMap via the builder preserves other fields and resource labels; see [Fabric8 ConfigMap operations](https://github.com/fabric8io/kubernetes-client/blob/main/doc/CHEATSHEET.md#configmap).

The test reads back the resource after editing before waiting on the consumer. If the write fails with 403 or stores wrong data, the error surfaces at the API boundary instead of being misdiagnosed as a watcher timeout.

`resourceVersion` is compared as an opaque string—never parsed as a number or required to increment by one. An unchanged UID confirms an in-place update of the same resource rather than delete-and-recreate. Version and update semantics are documented in [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

The Awaitility loop only reads results. Never edit the ConfigMap, emit events, or re-trigger refresh inside each poll iteration. Causing side effects inside the assertion loop can repeatedly invalidate the target and eliminate any clean transition to evaluate.

The 90-second deadline is an illustrative fixture budget, not a guarantee that every system must converge in that time. Choose budgets based on config loading path, watcher latency, and CI environment. Per-request timeouts must also be finite. See [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage).

### What Did the Test Prove?

When passing, the test demonstrates:

- The exact ConfigMap the application is configured to read changed value.
- Both `Environment` and target reflect the unique value of this update.
- The previously observed target was replaced by a target with a new UUID.
- During this observation, the context marker and Pod UID stayed unchanged.

The orchestrator should also compare container restart counts before/after for operational evidence. Pod UID alone does not catch container restarts inside the same Pod; the fixture's context marker adds that detection layer.

If required environment variables are missing or API calls fail due to permissions, the test must fail. Never use assumptions to turn a job tasked with cluster testing into a green pass because all tests were skipped.

## 9. Separating Watcher Tests from Manual Refresh Tests

When the full chain fails, a dedicated test can:

1. Edit the ConfigMap.
2. Send a POST to `/actuator/refresh` using an authorized caller.
3. Call the consumer and confirm the target uses the new value.

This helps isolate the **reload config + refresh bean** path from the **watcher detection + notification** path. However, its pass does not prove the watcher works.

Never invoke manual refresh as a fallback inside the watcher test itself. If the test only passes after the fallback runs, a broken watcher is masked.

Test levels should be named clearly:

| Test | Action Triggered by Test | Scope Proven |
| --- | --- | --- |
| `SnapshotScopeIT` | Mutate in-memory property source, invalidate scope | Target snapshot swaps properly with scope |
| Manual refresh with ConfigMap | Mutate resource, POST refresh | Source reload and consumer via refresh endpoint |
| `ResourceRefreshIT` with watcher | Mutate resource only | Full chain: watcher → refresh → consumer |
| Restart/redeploy | Mutate resource then restart | Config loading on fresh startup |

An HTTP 200 response from Actuator or a list of changed keys is not the final assertion. With refresh scope, you must invoke the consumer so the target is exercised and verify observable business/value output.

## 10. Adding Edge Cases That Are Easy to Miss

### Updating Values Multiple Times

You can test a sequence `v1 → v2 → v3`, provided you wait for the consumer to converge on `v2` before sending `v3` if every step must be observed.

Kubernetes watch or refresh mechanisms can coalesce or overlap rapid changes. Under very fast updates, do not assume every intermediate value will be observed by the consumer. When the contract only requires final state, assertions should focus on final state and convergence deadline.

### No Effective Configuration Change

Changing annotations or writing back the exact same value can emit a resource event without changing effective values in `Environment`. Never use a new `resourceVersion` to assume changed keys must be non-empty.

In the illustrative `ContextRefresher` mechanism, refresh scope is still invalidated whenever refresh runs, even if the changed-key set is empty. Therefore, do not enforce a blanket rule that “no key change guarantees `targetId` stays unchanged”.

Also do not require the constructor to execute strictly once after each patch. Duplicate events, retries, or refreshes can alter recreation counts. For the main scenario, what matters is that the final value is right and the old target was replaced within the same application session.

### Deleting a Configuration Key

Deleting a key is not strictly equivalent to updating it to a different value. A lower-precedence source might become exposed, or rebind key-removal support for the active bean type may have limits.

If key deletion must be supported, write a dedicated test for the expected fallback/validation behavior. Do not assume a required field will automatically become null merely because the key vanished from the ConfigMap. The main lesson updates the value of a continuously present key to test refresh cleanly.

### New Value Overridden by Another Source

The ConfigMap may have updated accurately, yet environment variables, startup flags, a Secret, or another source still win on the effective value.

That is why the fixture observes both `Environment` and the target rather than only reading back the API. When multiple sources exist, tests must specify which data is expected to win. Source rules and binding must match [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

### Invalid Values or Failed Target Recreation

If the real bean carries validation, an invalid update can cause target recreation to fail. Do not assume refresh provides global transactional rollback or keeps every bean on old configuration automatically.

Design a fixture with matching validation and test the desired contract: consumer errors, health changes, or recovery when valid configuration is restored. Do not catch all errors and silently return stale values unless the application explicitly defines that policy.

For beans managing connection pools, threads, or external resources, inspect destroy/init callbacks and resource release upon target replacement. Do not slap refresh scope onto every resource bean without checking whether that type supports safe refresh.

### Unwatched Resources

Cases such as wrong namespace, missing label, or mismatched application mapping must be tested with dedicated fixtures.

A test asserting “no value changed” can stay green simply because the watcher is not working. Require readiness checks and a positive control proving the watcher pipeline works before evaluating exclusion behavior within a defined observation window.

Do not interpret a few seconds without changes as proof no event will ever fire. Use logs/filter scopes and test conditions to bound conclusions accurately.

## 11. When Multiple Replicas Exist

Using a load-balanced Service to fetch baseline from Pod A and post-update output from Pod B can show different `targetId`s even before refresh happens. Hence, the main scenario pins a single replica.

When testing multiple replicas, track state per Pod:

```text
podUid -> {
    contextMarker,
    pre-update targetId,
    pre-update value
}
```

After the update, wait for **all Pods in the expected set** to use the new value and for each Pod's target to change relative to its own baseline.

Never call the Service until one lucky response shows the new value and conclude all replicas refreshed. You may need to call each Pod endpoint directly as discovered by the orchestrator or use a per-Pod observation mechanism. Access methods must match the runner's network path.

Also check:

- Was any Pod replaced or any container restarted during the test?
- Did watcher discover every instance needing notification?
- Are management ports and paths consistent across Pods?
- Is one failing replica masked by subsequent Service calls?
- Does the system require eventual convergence or coordinated versioned config rollout?

Refresh does not guarantee every request across every replica switches to the new config at the exact same instant. If business requirements demand stronger consistency, design a versioned/coordinated mechanism and test that contract separately.

## 12. Distinguishing API, Volume, and Environment Variable Paths

| Data Source | When Resource Changes | What Must Be Added in Tests |
| --- | --- | --- |
| ConfigMap read via API | Reload mechanism required to update Environment | API permissions, reload trigger, and consumer |
| ConfigMap/Secret mounted volume | File may update after propagation delay | Observe updated file before evaluating app refresh/reload |
| Mounted via `subPath` | Does not share regular volume auto-update behavior | Verify exact mount style and deployment mechanism |
| Environment variable from ConfigMap/Secret | Running process env does not auto-update with resource | Test rollout/restart if that is how config updates apply |

A watcher firing too early on volume-mounted sources can cause the app to re-read the stale file. When testing that path, account for projected-volume propagation delay and watcher delay settings rather than copying API-path timings. ConfigMap delivery semantics are explained in [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

For Secrets, follow the same resource-to-consumer principle using synthetic test data. Never return real credentials or Secret values through observation endpoints. Use a non-sensitive version marker or test a synthetic authentication operation succeeding/failing.

Do not assume ConfigMap tests cover Secrets: read paths, precedence, API permissions, and watcher watch policies can differ.

## 13. Diagnosing by Chain Breakpoint

| Failure Observation | Priority Check |
| --- | --- |
| Patch/get ConfigMap fails | Namespace, runner identity, `resourceNames`, and `get`/`patch`/`update` verbs |
| API has new value yet watcher misses it | Namespace scope, labels, informer/filters, and watcher RBAC |
| Watcher sees change yet fails to notify right app | ConfigMap name, Service/app name, mapping annotations, and discovery data |
| Watcher refresh call gets 401/403 | HTTP authN/authZ, CSRF, and network policies per actual config |
| Refresh gets 404 | Endpoint not exposed, wrong Actuator path, or wrong management port |
| Refresh completes yet Environment keeps old value | Config sources, name/namespace, precedence, or volume timing |
| New Environment yet old target | Missing refresh scope, bean outside scope, consumer copied value, or bypassed proxy |
| New `targetId` yet old prefix | Target recreated from wrong source/effective value |
| New value appears yet marker changed | Context/process restarted or request hit a different replica |
| Different results across replicas | Incomplete convergence, missing discovery instance, HTTP error on one Pod, or mismatched baseline |
| Test passes only with manual POST refresh | Watcher path unproven; fallback masking failure |

On timeout, retain at minimum:

- UID/`resourceVersion` and non-sensitive ConfigMap marker values before/after.
- Baseline response and last observed response.
- Pod UID, restart count, image digest, and context marker.
- Watcher logs around the event and notification delivery result.
- Application logs around refresh, binding, or target creation errors.
- Rendered manifests, namespace, source config, and dependency/image versions.

Collect evidence before deleting the namespace. Each run cleans up only resources it owns; never share one ConfigMap across parallel tests.

Never store kubeconfigs, tokens, or full Secret contents in CI reports. Never retry infinitely, turning permission or config errors into long waits.

## 14. Exercise and Completion Criteria

Execute in order:

1. Create a snapshot bean with a target ID and a non-refresh-scoped singleton marker.
2. Run the in-JVM integration test confirming that changing `Environment` alone does not swap the target snapshot.
3. Invalidate scope, call the consumer, and verify the new target while proxy/marker stay unchanged.
4. Prepare namespace, ConfigMap, single-replica app, Service, and watcher.
5. Capture baseline via the consumer so the initial target is definitely exercised.
6. Update one ConfigMap key once, read back the resource, and wait for the full chain to converge automatically.
7. Assert simultaneously the new value, new `targetId`, and unchanged application markers.
8. Run a separate manual-refresh test or negative case to confirm failure-isolation capability.

The exercise passes when the report clearly answers:

```text
Which resource was updated, and in which namespace?
Is the consumer using the exact unique value of this update?
Was the old target replaced, or merely created for the first time?
Is there evidence the app did not restart and the context was not replaced?
Did the test call refresh itself and thereby bypass the watcher?
On failure, can you pinpoint which step in the chain stopped?
```

Valuable results provide an unbroken chain of evidence from resource to consumer. Resource mutation, refresh endpoint success, and target bean recreation are related conditions that must each be observed individually.
