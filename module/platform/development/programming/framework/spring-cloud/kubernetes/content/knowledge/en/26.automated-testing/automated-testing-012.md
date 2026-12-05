# Keeping Tests Stable Under Kubernetes Synchronization Delays

In the **Automated Testing** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson addresses the case where a ConfigMap update or Pod scaling test passes on a developer's machine yet fails intermittently in CI. The assertion may execute before the relevant components observe and apply the change.

The goal is writing tests with clear success conditions, finite deadlines, and failure output detailed enough to pinpoint where the system stalled. Scope covers Spring configuration, Configuration Watcher, DiscoveryClient, Spring Cloud LoadBalancer, Pod health, and RBAC. Include only the components your application actually uses along the test path.

## 1. Understanding What Must Be Awaited

Suppose a test updates a ConfigMap holding a greeting message:

~~~java
updateConfigMap("demo.message", "Hello from new version");
assertThat(callGreetingApi()).isEqualTo("Hello from new version");
~~~

The two statements sit side by side in test code, yet the change travels through a multi-step chain:

~~~mermaid
sequenceDiagram
    participant T as Test
    participant K as Kubernetes API
    participant W as Configuration Watcher
    participant A as Spring Application
    T->>K: Update ConfigMap
    K-->>T: Return updated object
    K-->>W: Change event
    W->>A: Send refresh notice via HTTP or Bus
    A->>K: Reload config source in API-read scenario
    A->>A: Recreate refresh-capable beans
    T->>A: Poll results until condition is met
~~~

The diagram illustrates the API config-reading scenario. If configuration comes from a volume, the path also includes file synchronization. The API server's update response confirms the change on the Kubernetes object; it does not yet prove beans or business outputs changed.

This is a **convergence** problem: different observers take time to reflect the desired state. Do not assume the Kubernetes API always returns stale data, and do not blame every failure on asynchrony.

A well-designed test specifies four elements:

1. **Input change:** which mutation completed?
2. **Observer:** Kubernetes API, a specific Pod, or the app called through a load balancer?
3. **Target condition:** which data proves the expected effect occurred?
4. **Budget:** after how long without convergence must the test fail?

Example: “After writing the ConfigMap containing revision R, within 90 seconds, the Pod with UID U must return revision R and message M from the business bean; that Pod must not have been replaced.” The 90-second mark is an illustrative fixture budget, not a Kubernetes guarantee.

## 2. Selecting Evidence at the Right Layer

Waiting on a weak condition can make a test report green before the target behavior actually works.

| Observed Signal | What Can Be Concluded | What Needs Further Verification |
| --- | --- | --- |
| ConfigMap update succeeded | API accepted new data | Whether the application applied it |
| Pod in `Running` phase | Pod passed part of startup lifecycle | Readiness and business serving capability |
| Pod has `Ready=True` | Readiness met at observation time | DiscoveryClient and consumer call path |
| Matching endpoint list | Control plane holds corresponding addresses and conditions | Client caches and actual traffic |
| DiscoveryClient has new instance | That client sees the instance | Which list the load balancer is using |
| HTTP 200 | Specific request succeeded at protocol level | Whether it hit the right Pod, revision, and body |
| One Pod returns new revision | That Pod reflects the change | Whether remaining replicas applied it |

With EndpointSlices, check `ready`, `serving`, `terminating` conditions and Service configuration. `publishNotReadyAddresses` can change the expected meaning of `ready`. Aggregate across all slices of the Service and deduplicate by endpoint identity; never assume a Service always has a single slice. See [Kubernetes EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Do not assume EndpointSlices apply to every Spring Cloud Kubernetes setup. Tests must know which API the active DiscoveryClient implementation queries and gather matching evidence. EndpointSlices help diagnose Services, yet do not replace observing directly at the client.

## 3. Waiting on Conditions Instead of Fixed Sleeps

This pattern is both slow and fragile:

~~~java
updateConfigMap();
Thread.sleep(10_000);
assertNewBusinessValue();
~~~

If the change finishes in 300 ms, the test still wastes 10 seconds. If CI takes 12 seconds, the test fails even though the eventual behavior is right. Increasing sleep durations merely shifts the boundary.

Use Awaitility to express the condition:

~~~java
await("application applies this run's revision")
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(500))
    .atMost(Duration.ofSeconds(90))
    .untilAsserted(() -> {
        var snapshot = readFreshSnapshot();
        assertThat(snapshot.revision()).isEqualTo(expectedRevision);
        assertThat(snapshot.message()).isEqualTo(expectedMessage);
    });
~~~

`readFreshSnapshot()` must perform a fresh observation on every iteration. Reading once before `await` and re-asserting on the same object never sees progress.

Failed assertions inside `untilAsserted` are re-evaluated. Other exceptions should not be ignored blindly. Only configure ignoring known transient errors; never use `ignoreExceptions()` for everything. [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage) describes polling, exception handling, and sustained conditions.

**Mutations belong outside the wait loop.** If every poll patches the ConfigMap again, the test keeps generating new events and shifting the convergence point. The wait loop should only observe.

## 4. Identifying the Configuration Update Path

Before picking timeouts, identify how the application receives configuration:

| Configuration Path | Suitable Test Contract |
| --- | --- |
| Container environment variables | Update source then redeploy workload; inspect new Pod |
| Volume-projected files | Wait for file update, then wait for app reload mechanism |
| ConfigMap/Secret read via Kubernetes API | Wait for refresh mechanism to reload sources and business beans to reflect new values |
| Startup-only configuration | Test restart/rollout |
| Immutable configuration source | Create new versioned object and update references per design |

With ConfigMaps, Kubernetes updates volumes on its own sync cycle; the application must still re-read files to pick up new values. Running containers' environment variables never update automatically when a ConfigMap changes. Mounting with `subPath` also does not receive ConfigMap updates like a normal volume mount. See [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/).

Configuration Watcher triggers refresh via HTTP or Spring Cloud Bus. For file-based sources, notification timing must account for file sync delay; refreshing too early can re-read stale contents. Distinguish **Watcher refresh delay** from **test timeout**. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If a notification arrives too early without a follow-up refresh, increasing the test timeout will not fix that flow. When testing Watcher, also never call `/actuator/refresh` manually inside the wait loop, as that can mask broken notifications.

For Secrets, success conditions should be behavioral—such as connecting with new test credentials or reporting a non-sensitive version marker. Never expose passwords, tokens, Secret contents, or hashes of low-entropy secrets in diagnostics.

## 5. Preparing Fixtures and Trace Markers per Run

The Java example below assumes the integration fixture is prepared:

- Each run gets a dedicated namespace or equivalent isolation.
- Workload runs **one replica** for hot-refresh cases; no automatic rollout triggers when the ConfigMap changes.
- ConfigMap holds `demo.revision` and `demo.message`, which are non-sensitive data.
- App reads the ConfigMap via the API using Spring Cloud Kubernetes; Watcher sends refresh notices to the right app.
- App, Watcher, and test runner have separate ServiceAccounts/permissions matching their roles.
- Observation endpoint exists only in the integration profile and is accessed directly on the Pod under test.
- Test runner knows the Pod UID beforehand from the Kubernetes API and has a stable route to that Pod.

Use marker `it-<UUID>` to prove results belong to the current mutation. Checking only common values like `enabled=true` can accidentally accept stale state.

Pass Pod UID into the application via the Downward API:

~~~yaml
env:
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
~~~

This snippet sits in the Deployment's container spec. The test runner picks the fixture's Pod and reads its UID from the Kubernetes API. Never take the expected UID from the very response being verified.

Illustrative application configuration:

~~~yaml
spring:
  application:
    name: greeting
  profiles:
    active: it
  config:
    import: "kubernetes:"

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
~~~

ConfigMap created by the fixture in the same namespace:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: greeting
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  demo.revision: baseline
  demo.message: "Initial greeting"
~~~

The fixture needs the Config starter for the chosen client family, Actuator, Spring Cloud Context, a Service, and complete Watcher config. Exposing `refresh` alone is not enough for Watcher to discover and reach the right Pod. Permit only necessary components to access management endpoints in the test environment.

The example uses Config Data import; do not mix in legacy bootstrap. Source names and property precedence must match your project. An environment variable overriding `demo.message` can make the test wait forever even though the ConfigMap updated properly. Refer to [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

## 6. Observing the Bean Actually Consuming Configuration

Examples use Java 17 or higher. Classes below belong in the application package; each public class goes in its own file when deployed.

Snapshot containing only non-sensitive data:

~~~java
public record GreetingSnapshot(
    String podUid,
    String revision,
    String message
) {
}
~~~

Refresh-capable business bean:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Service;

@Service
@RefreshScope
public class GreetingService {
    private final String revision;
    private final String message;

    public GreetingService(
        @Value("${demo.revision}") String revision,
        @Value("${demo.message}") String message
    ) {
        this.revision = revision;
        this.message = message;
    }

    public GreetingSnapshot snapshot(String podUid) {
        return new GreetingSnapshot(podUid, revision, message);
    }
}
~~~

Observation endpoint invoking the business bean itself:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("it")
public class ConfigObservationController {
    private final GreetingService greetingService;
    private final String podUid;

    public ConfigObservationController(
        GreetingService greetingService,
        @Value("${POD_UID}") String podUid
    ) {
        this.greetingService = greetingService;
        this.podUid = podUid;
    }

    @GetMapping("/internal/test/config")
    public GreetingSnapshot config() {
        return greetingService.snapshot(podUid);
    }
}
~~~

`revision` and `message` live inside the same target bean and are returned from a single `snapshot` call. Never combine `revision` from one response with `message` from another.

If you only read `Environment`, the test has not proven the business bean refreshed: the property source can update while the bean retains stale values. For real apps, keep observed data minimal and never enable test endpoints in user-facing profiles.

## 7. Integration Test: Write Once, Wait for the Right Outcome

The example requires JUnit Jupiter, AssertJ, Awaitility 4.x, Jackson Databind, and Fabric8 Kubernetes Client on the test classpath. Use versions compatible with your project's BOM and Spring Boot.

The test runner accepts four environment variables:

| Variable | Meaning |
| --- | --- |
| `TEST_NAMESPACE` | Fixture namespace |
| `TEST_CONFIGMAP` | Exact ConfigMap the app reads |
| `TEST_POD_UID` | Pod UID read from the Kubernetes API |
| `APP_DIAGNOSTIC_URL` | Full URL to `/internal/test/config` on that specific Pod |

The URL can use a dedicated port-forward to the Pod. If the test runner executes in-cluster, it can use the Pod's address per network policy. Never point this URL at a Service balancing across multiple replicas in a single-Pod test case.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import io.fabric8.kubernetes.api.model.ConfigMap;
import io.fabric8.kubernetes.api.model.ConfigMapBuilder;
import io.fabric8.kubernetes.client.KubernetesClient;
import io.fabric8.kubernetes.client.KubernetesClientBuilder;
import org.awaitility.core.ConditionTimeoutException;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

class ConfigRefreshIT {
    private final String namespace = requiredEnv("TEST_NAMESPACE");
    private final String configMapName = requiredEnv("TEST_CONFIGMAP");
    private final String expectedPodUid = requiredEnv("TEST_POD_UID");
    private final URI endpoint = URI.create(requiredEnv("APP_DIAGNOSTIC_URL"));

    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    private final ObjectMapper json = new ObjectMapper();
    private final AtomicReference<String> lastObservation =
        new AtomicReference<>("not yet observed");

    public record Snapshot(
        String podUid,
        String revision,
        String message
    ) {
    }

    @Test
    void configMapChangeReachesBusinessBeanWithoutReplacingPod() {
        try (KubernetesClient client = new KubernetesClientBuilder().build()) {
            ConfigMap before = client.configMaps()
                .inNamespace(namespace)
                .withName(configMapName)
                .get();

            assertThat(before).as("fixture ConfigMap").isNotNull();
            assertThat(before.getData()).isNotNull();
            assertThat(before.getData().get("demo.revision")).isNotBlank();
            assertThat(before.getData().get("demo.message")).isNotNull();

            waitFor(
                before.getData().get("demo.revision"),
                before.getData().get("demo.message"),
                Duration.ofSeconds(45)
            );

            String revision = "it-" + UUID.randomUUID();
            String message = "Hello " + revision;

            // Mutate once, outside the polling loop.
            ConfigMap updated = client.configMaps()
                .inNamespace(namespace)
                .withName(configMapName)
                .edit(current -> new ConfigMapBuilder(current)
                    .addToData("demo.revision", revision)
                    .addToData("demo.message", message)
                    .build());

            assertThat(updated.getMetadata().getUid())
                .isEqualTo(before.getMetadata().getUid());
            assertThat(updated.getData().get("demo.revision"))
                .isEqualTo(revision);

            waitFor(revision, message, Duration.ofSeconds(90));
        }
    }

    private void waitFor(
        String expectedRevision,
        String expectedMessage,
        Duration budget
    ) {
        lastObservation.set("not yet observed in this phase");

        try {
            await("ConfigMap reaches business bean of Pod " + expectedPodUid)
                .pollDelay(Duration.ZERO)
                .pollInterval(Duration.ofMillis(500))
                .atMost(budget)
                .ignoreExceptionsMatching(error ->
                    error instanceof ConnectException
                        || error instanceof HttpTimeoutException
                        || error instanceof ProbeNotReadyException)
                .untilAsserted(() -> {
                    Snapshot snapshot = readFreshSnapshot();

                    if (!expectedPodUid.equals(snapshot.podUid())) {
                        throw new IllegalStateException(
                            "Endpoint returned a Pod different from fixture");
                    }

                    assertThat(snapshot.revision()).isEqualTo(expectedRevision);
                    assertThat(snapshot.message()).isEqualTo(expectedMessage);
                });
        } catch (ConditionTimeoutException timeout) {
            throw new AssertionError(
                "Timed out; namespace=" + namespace
                    + ", configMap=" + configMapName
                    + ", expectedPodUid=" + expectedPodUid
                    + ", expectedRevision=" + expectedRevision
                    + ", last=" + lastObservation.get(),
                timeout);
        }
    }

    private Snapshot readFreshSnapshot()
        throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(2))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response;
        try {
            response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        } catch (IOException error) {
            lastObservation.set(error.getClass().getSimpleName());
            throw error;
        }

        int status = response.statusCode();
        lastObservation.set("HTTP " + status);

        if (status == 503) {
            throw new ProbeNotReadyException();
        }
        if (status != 200) {
            throw new IllegalStateException(
                "HTTP outside fixture contract: " + status);
        }

        Snapshot snapshot = json.readValue(response.body(), Snapshot.class);
        if (snapshot.podUid() == null
            || snapshot.revision() == null
            || snapshot.message() == null) {
            throw new IllegalStateException("Response missing required field");
        }

        // Do not store full response or configuration values.
        lastObservation.set(
            "podUid=" + snapshot.podUid()
                + ", revision=" + snapshot.revision());
        return snapshot;
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing variable " + name);
        }
        return value;
    }

    private static final class ProbeNotReadyException
        extends RuntimeException {
    }
}
~~~

The ConfigMap update uses the `edit` DSL from [Fabric8 Kubernetes Client](https://github.com/fabric8io/kubernetes-client/blob/main/doc/CHEATSHEET.md). Set finite timeouts on the Kubernetes Client per your version's API; Awaitility does not wrap `get` and `edit` calls sitting outside it.

Choices driving reliability:

- Wait for baseline before patching to confirm the app initially read the right source.
- Every iteration makes a fresh HTTP GET and asserts both fields on the same snapshot.
- Each HTTP request has its own timeout.
- A mismatched UID fails immediately because the goal is hot refresh on the same Pod.
- Only connection errors, HTTP timeouts, and HTTP 503 are treated as transient per the fixture contract.
- HTTP 401/403, 404, malformed JSON, and responses missing fields are never hidden by retries.
- The test never calls refresh manually: changes must travel through the configured Watcher.

Ignore HTTP 503 only if your fixture allows it during transitions. If production guarantees zero downtime, write a separate test recording 503 as a violation. This convergence wait alone does not prove continuous availability.

`ConfigRefreshIT` handles verification; the fixture owns resource creation and cleanup. When the test finishes, the fixture deletes its dedicated namespace even if assertions failed. Never modify or delete shared resources the test case does not own.

## 8. Waiting for Discovery and Load Balancer Along the Real Call Path

Spring Cloud Kubernetes LoadBalancer supports Pod-selection mode and Service-call mode. The two modes require different verification; see [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Testing scaling from one to two Pods splits into three milestones:

1. **Workload:** controller observes the desired generation; ready and updated replicas match the scenario.
2. **Discovery:** client-visible instances match the target set.
3. **Traffic:** business calls along the real path succeed and return valid backend identities.

Do not rely on `availableReplicas == 2` alone to conclude rollout finished. Cross-check `observedGeneration`, `updatedReplicas`, conditions, and Pod UIDs owned by the target controller when the goal involves a new deployment revision.

In Pod-selection mode, normalize `ServiceInstance` lists into `(host, port, namespace)` sets—or UIDs when metadata provides them. Do not assume every implementation sets `instanceId` to Pod UID. In Service mode, a single instance may represent the Service; expecting “two Pods means discovery must return two instances” can contradict that contract.

Pseudocode for the test suite's discovery adapter:

~~~text
scale workload to 2 once
wait for the target generation's workload to become ready
collect expected backends from the fixture

wait for a fresh DiscoveryClient snapshot matching target set per active mode
send new requests through the business client
verify responding backends belong to the valid set with right payloads
~~~

DiscoveryClient reaching the target does not guarantee the list used by LoadBalancer has updated. Caches in the `ServiceInstanceListSupplier` chain add delay. [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html) documents caching and TTL; never copy another version's defaults into your project's budget.

You can disable caching in discovery-only tests to reduce moving parts. Cache integration tests must retain representative deployment config and observe through the real load balancer. Never use cache-disabled test results to predict convergence latency under cached configurations.

## 9. Testing Pod Removal and Negative Conditions

Immediately after deleting a Pod, asserting “no instance remains” is often premature. Conversely, an empty snapshot can be too weak: it could stem from a transient observer error.

A backend-removal test flow:

1. Record the removed Pod's UID and the UIDs of Pods permitted to serve.
2. Trigger the change once; if scaling down, change desired replicas rather than merely deleting a Pod that the Deployment will recreate.
3. Wait until the observer stops picking the removed UID.
4. Confirm the remaining set is valid and new calls land on permitted backends.
5. If the contract requires, observe the condition holding over a finite window.

Awaitility example using the test suite's adapter:

~~~java
await("old backend does not reappear within observation window")
    .pollInterval(Duration.ofMillis(500))
    .during(Duration.ofSeconds(3))
    .atMost(Duration.ofSeconds(30))
    .untilAsserted(() -> {
        var snapshot = readFreshRoutingSnapshot();
        assertThat(snapshot.backendUids()).isNotEmpty();
        assertThat(snapshot.backendUids()).doesNotContain(removedPodUid);
    });
~~~

This is sampled observation, not proof that every request at every instant is safe. Three seconds merely illustrates syntax; pick the window per your product contract.

State clearly whether you are evaluating new requests, new connections, or in-flight requests. HTTP keep-alive and long-lived connections can preserve routes to old backends. One successful request hitting a surviving Pod does not prove the removed Pod disappeared from all routing lists.

Never verify load distribution by asserting “two requests must hit both Pods” unless you control the algorithm, client state, and influencing mechanisms. Testing discovery membership and testing traffic distribution are two distinct goals.

## 10. Setting Time Budgets and Polling Intervals

Record budgets per phase:

| Phase | Factors to Include in Budget |
| --- | --- |
| Fixture startup | Scheduling, image pull, container start, startup/readiness probes |
| Config via API | Watcher event receipt, notification, source reload, bean refresh |
| Config via files | Volume sync, notification timing, file re-read mechanism |
| Discovery/load balancer | Controller, client update, cache, and connections |
| Resource cleanup | Grace period, finalizers, deletion observation window |

Design-time estimation formula:

~~~text
Convergence budget
    = configured delays along the path
    + observed latencies from passing runs
    + explained safety margin
~~~

This is a model for picking timeouts, not a hard Kubernetes bound. Measuring phases separately distinguishes slow image pulls from lost refresh notifications.

Distinguish three quantities:

- **Request timeout:** bounds a single API/HTTP call.
- **Convergence timeout:** total time waiting for a target condition.
- **Job timeout:** bounds the entire test run, including setup and cleanup.

Use an overall deadline when a case has a shared cap; each phase receives only remaining time. Five independent `atMost(90 seconds)` calls do not add up to a 90-second total cap.

A polling interval of a few hundred milliseconds may fit small fixtures, not as a mandatory default. With N concurrent tests, each reading M resources every P seconds generates roughly `N × M / P` reads per second before counting retries and business calls. Use narrow selectors and sensible intervals; test-induced request storms can slow down the cluster itself.

When implementing custom deadlines, use a monotonic clock such as `System.nanoTime()` to measure elapsed time rather than relying on wall-clock time that can jump.

## 11. Selective Retries and Failing Fast

| Symptom | Suggested Handling |
| --- | --- |
| New revision not yet in a valid snapshot | Keep observing until deadline |
| Endpoints still incomplete while workload progresses | Wait within chosen budget |
| Connection error in a step permitting transient gaps | Bounded retry and record latest error |
| Kubernetes API returns 401/403 | Stop to fix credentials or RBAC |
| Observation endpoint returns 404 | Check fixture/profile/path |
| Kubernetes API returns 404 | Distinguish pending creation, pending deletion, or wrong name |
| Response fails schema | Stop to fix contract or version |
| Right revision yet wrong message | Assertion unmet; if persistent, debug binding and precedence |
| Container fails config and cannot start | Report deployment failure; larger timeouts will not help |

Separate retries for **observation** from retries for **write operations**. On ambiguous write failures, re-read state and use idempotency or optimistic concurrency rather than blindly re-sending mutations.

`resourceVersion` is useful for watches and optimistic concurrency control. It is not a business revision proving the application applied configuration. Tests should not coerce it into a number for ordering or cross-resource comparisons. Use a dedicated revision marker to link source mutations to application outcomes. See [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

## 12. Gathering Diagnostics Upon Timeout

A timeout must answer: “what was expected, what was observed, and which step is missing?” Fixtures can capture a bounded diagnostic snapshot:

- Namespace, run ID, resource names, UIDs, and expected revision.
- Elapsed time, poll iterations, and most recent transient error.
- Deployment generation, replica counts, and relevant conditions.
- Pod UID, deletion timestamp, readiness, restart count, and container state.
- Matching Endpoints/EndpointSlices and client-side discovery list.
- Backend of the most recent business response.
- Application and Watcher log excerpts within the run window, scrubbed of sensitive data.

Example:

~~~text
Phase: ConfigMap refresh to business bean
Namespace: it-greeting-a8d1
ConfigMap: greeting
Expected revision: it-9b72
Expected Pod UID: 6375...
Last observed revision: baseline
Pod Ready: true
Watcher observation: refresh request returned HTTP 403
Elapsed: 90s
~~~

This output points straight to checking permissions for calling the management endpoint instead of tweaking the polling schedule.

Bound diagnostic collection timeouts separately so a hanging log read never masks the original failure. Cleanup has its own deadline and error reporting. If the main test already failed, preserve the primary failure and attach cleanup errors.

Never print full Secrets, environment variables, or configuration responses to CI logs. The lesson's revision marker is designed to be non-sensitive so it can safely serve as a trace marker.

## 13. Isolating Parallel Tests and Cleaning Up Resources

Two tests editing the same ConfigMap can overwrite each other's revisions; increasing timeouts will never fix fixture contention.

Prefer a dedicated namespace per run or per isolated test group. If differing only by name, ensure watcher selectors, config sources, Service selectors, and discovery scopes do not collide. Multi-namespace discovery can accidentally merge same-named Services across tests.

Separate permissions across three parties:

| Subject | Permissions to Review |
| --- | --- |
| Application | Read only the config sources and discovery data it actually uses |
| Configuration Watcher | Watch sources in permitted scope, discover targets, and send notifications |
| Test runner/fixture | Create, edit, and delete test resources it owns |

Grant permissions strictly on needed resources and scopes, including `list/watch` when the implementation actually uses them. Never grant cluster-admin to the application just to make tests pass. Dedicated RBAC tests can verify both permitted and denied cases.

Clean up resources in a mechanism guaranteed to run on both success and failure, such as extension/fixture teardown. With isolated namespaces, delete the namespace and wait within a deadline for resources to disappear. A namespace stuck in `Terminating` is not deleted yet; collect finalizer info if it times out rather than stripping finalizers from non-test resources.

Never rely on test execution order. If sharing fixtures to save time, enforce strict ownership rules and serialize mutations.

## 14. Placing Each Behavior in the Right Test Layer

| Layer | What to Test |
| --- | --- |
| Unit tests | Value selection logic, revision comparison, error classification, target-condition builders |
| Mock API tests | Requests/responses, simulated RBAC failures, adapter retry branches |
| Test-cluster integration | Probes, endpoint sync, Watcher, refresh, real call paths |
| Representative environment | Caching, networking, multiple replicas, production-like convergence budgets |

Mock APIs lack full controllers, kubelet, DNS, and Kubernetes networking. They are great for testing clients, yet do not prove ConfigMaps project into volumes or Services route after rollouts.

Scope tests to actual deployment needs:

- Calling Services via DNS only: test the active DNS/Service path.
- Using Spring Cloud LoadBalancer to pick Pods: test discovery and client backend selection.
- Startup-only configuration: test rollouts and new Pods.
- Hot refresh: test Watcher, RBAC, config sources, and beans on the same Pod.
- Multiple replicas: inspect every UID in the target set; one response through a Service does not verify all replicas.

With multiple replicas, pin the target set appropriately or define how mid-observation Pod replacements are handled. Snapshots must include UIDs; merely counting successful responses can count the same Pod repeatedly.

## 15. Hands-On Exercises

1. Run the ConfigMap case with a unique marker; measure elapsed time from API update response until the bean reflects the revision.
2. Have a higher-precedence source override `demo.message`. Explain why the ConfigMap updated yet the business assertion failed.
3. Prevent Watcher from reaching refresh in the fixture. Verify error reporting distinguishes event receipt from notification delivery.
4. Switch configuration to environment variables. Write the rollout contract and check for the new Pod UID.
5. With a LoadBalancer fixture, scale up and down; record workload, discovery, and business-request milestones separately.
6. Run two isolated fixtures in parallel, then intentionally share a ConfigMap to observe fixture contention.

Completion criteria: never use fixed sleeps as proof of synchronization; every wait reads fresh data with a finite deadline and clear condition; deterministic errors are never retried endlessly; timeouts identify the last lagging observer; resources are cleaned up strictly by ownership.

Stable tests must still fail if the system misses the contract within the deadline. Conditional waiting checks the right moment and right effect while keeping real deployment bugs visible.
