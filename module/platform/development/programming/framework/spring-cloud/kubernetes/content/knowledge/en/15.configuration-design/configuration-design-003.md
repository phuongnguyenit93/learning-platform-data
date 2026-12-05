# Separating Frequently Changing Configuration from Restart-Required Configuration

In the **Configuration Design** chapter of the **SPRING_CLOUD_KUBERNETES** module, putting every property into a single ConfigMap does not produce a clear operational design. A change to a processing limit can inadvertently ride along with changes to the HTTP port, active profiles, or connection pool creation settings.

The goal of this lesson is to separate the two change paths: application configuration that can take effect inside a running process and configuration that takes effect only after recreating resources or replacing Pods. Separating Kubernetes resources must go hand in hand with separating consumers, validation, and deployment workflows.

After this lesson, you will be able to:

- Classify properties based on the lifecycle of the consuming component.
- Design separate ConfigMaps, loading paths, and modification permissions for each group.
- Apply a validated runtime configuration set consistently on every request.
- Establish a rollout and rollback workflow for startup configuration.
- Define the role and limits of Spring Cloud Kubernetes Configuration Watcher.

## 1. Change Frequency and Reloadability Are Two Different Axes

A property that changes frequently is not automatically safe to update in place. Conversely, a property that rarely changes can still be read dynamically if the application is designed for it.

| Example | Typical Frequency | What the Change Decision Depends On |
| --- | --- | --- |
| Allow accepting new processing batches | Multiple times per day | Whether the handler reads the current policy on each batch intake |
| Limit on a single batch size | Varies with system load | Whether the limit is read per request or copied into workers at initialization |
| External service call timeout | May need quick adjustment | Whether the library supports per-request overrides or requires recreating the client |
| Executor thread count | May need tuning under load | Resize API, bounds, and handling of in-flight tasks |
| HTTP port | Less frequent | Web server lifecycle, Service, and probes |
| Active profile, bean selection | Per deployment wave | ApplicationContext and bean creation conditions |
| URL, credentials, or connection pool settings | Per system | Pool rotation/rebuild support and existing connections |

Do not write a blanket rule such as "all timeouts are reloadable" or "all credentials require a restart." You must check the exact consumer and library version.

In a design without a safe in-process update mechanism, treat a property as requiring a rollout until an in-process update path is proven.

## 2. Change Contract for a Property

Each property should document the following details:

| Attribute | Example |
| --- | --- |
| Consumer | Handler accepting processing batches |
| Read timing | Takes one snapshot at the start of a request |
| Constraints | Batch size between 1 and 500 |
| Application mechanism | Swap the entire policy set after validation |
| Effective scope | Requests starting after the new snapshot is published |
| On invalid new data | Keep the previous valid set and emit a reload failure signal |
| Acceptable latency | Accounts for Kubernetes propagation and application read interval |
| Rollback method | Publish a previously valid set and verify each replica |

Startup configuration has a different contract: values are bound when components are created, changes are tied to a deployment wave, and verification happens on new Pods.

This classification must be reflected in prefixes, configuration classes, and change flows. Two keys placed in two ConfigMaps that are still rebuilt together by a single refresh operation reconstructing the entire client do not yet have a clear operational boundary.

## 3. Two-Path Configuration Architecture

Example service accepting order batches:

```mermaid
flowchart TD
    S["Versioned startup ConfigMap"] --> B["Bound at startup"]
    B --> T["Pod-lifecycle beans and resources"]
    R["Updatable runtime ConfigMap"] --> F["Runtime file on volume"]
    F --> V["Read, parse, and validate as a whole"]
    V --> P["Publish new snapshot"]
    P --> H["Request reads one snapshot"]
    T --> H
    S --> D["Update reference in Deployment"]
    D --> N["Roll out new Pods"]
```

In this lesson:

- `orders-startup-s1` holds the HTTP port and a set of startup properties.
- `orders-runtime` holds the batch-acceptance policy and maximum batch size limit.
- Runtime configuration has its own schema and rejects extra startup keys.
- Credentials, if any, belong in a Secret with its own rotation policy; do not place them in these two ConfigMaps.

The example chooses volumes and a small reader inside the application to keep the boundary explicit. There is no need to add a Kubernetes API client solely to read mounted files. A later section explains how to apply the same principle when using Configuration Watcher.

## 4. Designing Kubernetes Resources

The files below are prepared by the learner for hands-on practice on a lab cluster. There is no prebuilt image in this example.

### 4.1. Namespace and Immutable Startup Configuration

File `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-split-lab
```

File `startup-s1.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-startup-s1
  namespace: config-split-lab
  labels:
    app.example.com/change-mode: rollout
immutable: true
data:
  application.yaml: |-
    server:
      port: 8080
    app:
      startup:
        revision: startup-s1
        processing-lanes: 4
```

Versioned naming lets the Deployment reference the exact startup configuration set. `immutable: true` prevents in-place data edits; the next change creates a new ConfigMap and updates the reference. [Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#immutable-configmaps).

`processing-lanes` here is an illustrative property bound at startup, representing a parameter for creating processing resources. The lab sample only displays this value and does not implement a production executor.

### 4.2. Runtime Configuration with a Small Schema

File `runtime.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: config-split-lab
  labels:
    app.example.com/change-mode: reload
data:
  runtime.properties: |-
    revision=runtime-r1
    accepting-requests=true
    max-batch-size=25
```

These three keys form a single policy set. The revision code is public operational data and contains no secrets.

The `app.example.com/change-mode` labels only document the example's convention. They do not automatically enable reload, rollout, RBAC, or Configuration Watcher.

The two groups use different formats intentionally: startup YAML is loaded by Spring Boot, while the runtime properties file is handled by a dedicated reader. As a result, accidentally adding `server.port` to runtime will not be interpreted as a request to change the port.

### 4.3. Deployment Mounting Two Separate Directories

File `deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-split-demo
  namespace: config-split-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-split-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: config-split-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/training/config-split-demo:1.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/order-startup/"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: startup
              mountPath: /etc/order-startup
              readOnly: true
            - name: runtime
              mountPath: /etc/order-runtime
              readOnly: true
          readinessProbe:
            httpGet:
              path: /lab/config
              port: http
            periodSeconds: 5
      volumes:
        - name: startup
          configMap:
            name: orders-startup-s1
        - name: runtime
          configMap:
            name: orders-runtime
```

Replace the illustrative image with a real image containing the application from Section 5 that can run with UID 10001 and be pulled by the cluster. The lab probe only verifies that the observation endpoint responds and does not check external business dependencies.

Mount the entire runtime directory to receive updates; avoid `subPath` on this path. Kubernetes updates ConfigMap volumes after a propagation delay and does not guarantee every Pod receives updates simultaneously. Environment variables populated from a ConfigMap do not automatically update in a running container. [ConfigMap consumption and update behavior](https://kubernetes.io/docs/concepts/configuration/configmap/).

The configuration in this sample does not call the Kubernetes API from Java, so no ServiceAccount token is mounted into the container. If you add DiscoveryClient, API-based ConfigMap loading, or a watcher, design authentication and RBAC accordingly rather than inferring permissions from volume readability.

## 5. Separating Consumers in the Spring Application

The sample uses Java 17 or later, Spring Boot 3.x, and `spring-boot-starter-web`, with versions managed by the Spring Boot parent/BOM. All classes share the `com.example.configsplit` package.

File `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: config-split-demo

app:
  runtime-file: /etc/order-runtime/runtime.properties
```

The runtime file path is setup information for the reader; this path itself belongs to the startup group in the sample.

### 5.1. Startup Bean That Does Not Participate in Runtime Reload

File `StartupSettings.java`:

```java
package com.example.configsplit;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.startup")
public record StartupSettings(String revision, int processingLanes) {

    public StartupSettings {
        if (revision == null || revision.isBlank()) {
            throw new IllegalArgumentException("startup revision is required");
        }
        if (processingLanes < 1 || processingLanes > 16) {
            throw new IllegalArgumentException("processing-lanes out of range");
        }
    }
}
```

If required startup configuration is missing, the application fails during bean creation rather than continuing with an undefined configuration. The record is retained for the application's lifecycle; the runtime reader below does not rebind it.

### 5.2. Immutable Runtime Policy Object

File `RuntimePolicy.java`:

```java
package com.example.configsplit;

public record RuntimePolicy(
        String revision,
        boolean acceptingRequests,
        int maxBatchSize
) {
    public RuntimePolicy {
        if (revision == null
                || !revision.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("invalid runtime revision");
        }
        if (maxBatchSize < 1 || maxBatchSize > 500) {
            throw new IllegalArgumentException("max-batch-size out of range");
        }
    }
}
```

This record is not a `@ConfigurationProperties` bean waiting for Spring to refresh it automatically. It is a snapshot constructed, validated, and published by the reader. Related fields transition together as a single set.

### 5.3. Read Candidate, Validate, Then Publish

File `RuntimePolicyStore.java`:

```java
package com.example.configsplit;

import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class RuntimePolicyStore {

    private static final Logger log =
            LoggerFactory.getLogger(RuntimePolicyStore.class);

    private static final Set<String> KEYS = Set.of(
            "revision", "accepting-requests", "max-batch-size"
    );

    private final Path path;
    private final AtomicReference<RuntimePolicy> current;

    public RuntimePolicyStore(@Value("${app.runtime-file}") String file)
            throws IOException {
        this.path = Path.of(file);
        this.current = new AtomicReference<>(readCandidate());
    }

    public RuntimePolicy current() {
        return current.get();
    }

    @Scheduled(fixedDelay = 5000)
    public void reload() {
        try {
            RuntimePolicy candidate = readCandidate();
            RuntimePolicy previous = current.get();
            if (candidate.equals(previous)) {
                return;
            }
            if (candidate.revision().equals(previous.revision())) {
                throw new IllegalArgumentException("revision must change");
            }
            current.set(candidate);
            log.info("Applied runtime revision {}", candidate.revision());
        } catch (IOException | IllegalArgumentException ex) {
            log.warn("Runtime reload rejected ({})",
                    ex.getClass().getSimpleName());
        }
    }

    private RuntimePolicy readCandidate() throws IOException {
        Properties values = new Properties();
        try (Reader reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8)) {
            values.load(reader);
        }

        if (!values.stringPropertyNames().equals(KEYS)) {
            throw new IllegalArgumentException("runtime keys do not match");
        }

        String accepting = values.getProperty("accepting-requests");
        if (!"true".equals(accepting) && !"false".equals(accepting)) {
            throw new IllegalArgumentException("invalid boolean");
        }

        return new RuntimePolicy(
                values.getProperty("revision"),
                Boolean.parseBoolean(accepting),
                Integer.parseInt(values.getProperty("max-batch-size"))
        );
    }
}
```

The reader has several key properties:

- The initial read is mandatory; without a valid set, the application fails to start up.
- Each read reopens the path, reads the complete file, and constructs a candidate in memory.
- Missing keys, extra keys, invalid booleans, or out-of-range batch sizes are all rejected.
- Content changes require a revision different from the currently active one.
- Only after validation is the current reference replaced.
- When reload fails, it neither clears the actively served configuration nor logs the full payload.

`AtomicReference` supports replacing an entire object reference atomically within a process. It does not create transactions across multiple Pods. [Java AtomicReference](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html).

The 5-second interval in the example is a lab choice, not a guarantee of updating exactly 5 seconds after `apply`. It runs once scheduling is enabled and still depends on Kubernetes propagation latency to deliver the new file to the volume. [Spring scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).

### 5.4. Requests Read Exactly One Snapshot

File `LabController.java`:

```java
package com.example.configsplit;

import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class LabController {

    private final StartupSettings startup;
    private final RuntimePolicyStore policies;

    public LabController(
            StartupSettings startup,
            RuntimePolicyStore policies) {
        this.startup = startup;
        this.policies = policies;
    }

    @GetMapping("/lab/config")
    public Map<String, Object> config() {
        RuntimePolicy policy = policies.current();
        return Map.of(
                "startupRevision", startup.revision(),
                "processingLanes", startup.processingLanes(),
                "runtimeRevision", policy.revision(),
                "acceptingRequests", policy.acceptingRequests(),
                "maxBatchSize", policy.maxBatchSize()
        );
    }

    @GetMapping("/lab/admission")
    public ResponseEntity<Map<String, Object>> admission(
            @RequestParam("size") int size) {
        RuntimePolicy policy = policies.current();
        Map<String, Object> result = Map.of(
                "runtimeRevision", policy.revision(),
                "requestedSize", size
        );
        if (!policy.acceptingRequests()) {
            return ResponseEntity.status(503).body(result);
        }
        if (size < 1 || size > policy.maxBatchSize()) {
            return ResponseEntity.badRequest().body(result);
        }
        return ResponseEntity.ok(result);
    }
}
```

The admission endpoint only simulates the batch acceptance decision; it does not persist orders or start real jobs. The stop-accepting flag applies to requests evaluated against the corresponding snapshot and does not automatically cancel tasks accepted earlier.

Notice that `RuntimePolicy policy = policies.current()` is called once at the start of the method. Reading individual fields across multiple calls to `current()` could allow a single request to combine data from two different revisions.

### 5.5. Registering Configuration and Scheduling

File `ConfigSplitApplication.java`:

```java
package com.example.configsplit;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
@EnableConfigurationProperties(StartupSettings.class)
public class ConfigSplitApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigSplitApplication.class, args);
    }
}
```

Spring Boot loads only the startup YAML through the additional config location directory. `runtime.properties` is handled by the dedicated reader and is not re-imported as a source capable of overriding startup properties.

This achieves genuine consumer separation: editing runtime policy does not pass through startup binding or the web server lifecycle.

## 6. Practicing Both Types of Changes

After supplying a real image, run these commands on the lab cluster:

```shell
kubectl apply -f namespace.yaml
kubectl apply -f startup-s1.yaml
kubectl apply -f runtime.yaml
kubectl apply -f deployment.yaml
kubectl -n config-split-lab rollout status deployment/config-split-demo --timeout=180s
kubectl -n config-split-lab get pods -l app=config-split-demo
```

Record the Pod name and UID to verify whether runtime changes require replacing the Pod:

```shell
kubectl -n config-split-lab get pods -l app=config-split-demo -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount
```

Open a separate terminal:

```shell
kubectl -n config-split-lab port-forward deployment/config-split-demo 8080:8080
```

From another terminal:

```shell
curl http://localhost:8080/lab/config
curl -i "http://localhost:8080/lab/admission?size=10"
```

The expected initial state includes `startup-s1`, `runtime-r1`, `processingLanes = 4`, and `maxBatchSize = 25`. A batch of size 10 is accepted by the lab endpoint with HTTP 200.

### 6.1. Changing Runtime While Keeping the Pod

In `runtime.yaml`, replace the file contents with:

```properties
revision=runtime-r2
accepting-requests=true
max-batch-size=5
```

Keep the same ConfigMap identifier and apply:

```shell
kubectl apply -f runtime.yaml
```

Poll the observation endpoint until `runtime-r2` appears, within the operational timeout you set for the cluster. Then call admission with size 10: the expected response changes to HTTP 400.

Check the UID and restart count. Unless an external event replaced the Pod, they must remain unchanged; `startupRevision` remains `startup-s1`.

This proves the runtime change was consumed without replacing the Pod, rather than merely showing that the ConfigMap was updated on the API server.

### 6.2. Rejecting Invalid Runtime Configuration

Try a candidate:

```properties
revision=runtime-r3
accepting-requests=true
max-batch-size=0
```

After applying and waiting for the file to propagate, the reader is expected to reject the candidate. The endpoint continues reporting `runtime-r2` and limit 5; logs show a reload rejection warning.

Do not treat this state as a successful deployment of `runtime-r3`. The desired source and the configuration accepted by the application have diverged.

Recover with a valid version, for example:

```properties
revision=runtime-r4
accepting-requests=true
max-batch-size=15
```

Reapply and verify the actual active revision. The lab sample will accept batches of size 10 again once `runtime-r4` is applied.

### 6.3. Changing Startup Configuration via Rollout

To change `processing-lanes` to 8:

1. Create `startup-s2.yaml` from the startup manifest, renaming the ConfigMap to `orders-startup-s2`.
2. Set `revision: startup-s2` and `processing-lanes: 8`, keeping port 8080 in the experiment.
3. Create the new ConfigMap.
4. In `deployment.yaml`, update `volumes[].name: startup` to reference `orders-startup-s2`.
5. Apply the Deployment and monitor the rollout.

```shell
kubectl apply -f startup-s2.yaml
kubectl apply -f deployment.yaml
kubectl -n config-split-lab rollout status deployment/config-split-demo --timeout=180s
```

Changing the reference inside the Pod template triggers a rollout. After reconnecting port-forward to the new Pod, verify `startupRevision = startup-s2` and `processingLanes = 8`. Runtime values are read by the new Pod from the existing `orders-runtime`. [Kubernetes Deployment updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

If changing the actual HTTP port, you must also synchronize the container port, Service, probes, and related routing paths. Editing `server.port` alone does not produce a complete deployment.

## 7. Putting Configuration Watcher in Its Proper Role

In a system using Spring Cloud Kubernetes, Configuration Watcher can detect ConfigMap/Secret changes and send refresh signals over HTTP or Spring Cloud Bus. It does not inherently know which keys can be safely changed in business clients.

With the Spring Cloud Kubernetes 3.3.x line, ConfigMaps labeled `spring.cloud.kubernetes.config: "true"` can participate in the configured watcher's event flow. You must account for source selection, namespaces, routing to the application, and controller RBAC. With volumes, you must account for propagation delay before notifying so refreshes do not run while files are still stale. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

The lab reader uses file polling and does not subscribe to refresh events. Adding the watcher label alone does not turn a `/refresh` call into a `RuntimePolicyStore.reload()` call.

If you choose the watcher as the notification mechanism in a real design, wire the full chain end-to-end:

```text
Source change event
  -> read new data
  -> validate schema and constraints
  -> apply to the intended consumer
  -> publish accepted revision
```

Keep startup configuration outside the set of sources eligible for dynamic application. Do not assign the same refresh policy to every ConfigMap merely because they belong to the same application.

`@RefreshScope` and rebinding mechanisms have limitations depending on bean type. Constructor binding, configuration records, clients holding caches, and pools with resource lifecycles must be evaluated individually. Do not assume that putting an annotation on a configuration class automatically updates all dependent beans or all in-flight requests. [Spring Cloud Context and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

The older `PropertySource Reload` mechanism is marked deprecated in the Spring Cloud Kubernetes documentation; for new designs, do not just copy `spring.cloud.kubernetes.reload.enabled=true` as a substitute for defining update boundaries. [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

## 8. Controlling Changes and Rollbacks Along Each Path

| Aspect | Runtime Path | Startup Path |
| --- | --- | --- |
| Sample resource | Small, updatable ConfigMap | Versioned immutable ConfigMap |
| Who changes it | Can be an operations group with scoped permissions | Application deployment pipeline |
| Execution | Parse, validate, publish snapshot | Create new source, update template, roll out |
| Evidence | Revision applied on each replica | New Pod, startup revision, and readiness |
| When candidate is invalid | Retain previous valid set per contract | New Pod fails checks, pause/roll back rollout |
| Rollback | Republish a chosen valid runtime set | Revert template to reference old startup source |

Separating ConfigMaps lets you design distinct Roles/RoleBindings per resource. Labels are just metadata and do not restrict update permissions by themselves. If a pipeline uses patch, update, or apply, granted permissions must match the actual operations and target namespaces.

In the example, retaining the previous valid runtime set is the policy for batch admission limits. This is not a universal policy for all data types. For mandatory access-revocation decisions or revoked credentials, using stale configuration for too long may be unacceptable; you must define validity windows and behavior when updates fail.

Do not overwrite startup configuration under the same name and expect a Deployment rollback to restore old contents. The old template only holds a reference; versioned ConfigMaps preserve the corresponding dataset. Old startup sources must remain available during the rollback window.

## 9. Consistency and Observability Across Multiple Pods

`AtomicReference` only guarantees atomic snapshot reads inside a single JVM. It does not make all Pods switch revisions at the exact same instant. For some interval, P1 may serve `runtime-r4` while P2 still serves `runtime-r2`.

If the business domain tolerates that overlap window, document its scope and latency. If all requests across the cluster must switch at the exact same boundary, you need a coordination mechanism or centralized decision source better suited than a standard ConfigMap volume.

Tightly coupled configurations should be changed as a single unit. If raising a runtime limit requires a new startup version, design compatibility or deployment ordering; splitting into two files does not resolve dependencies between them automatically.

At minimum, observe:

- Actual startup revision and runtime revision accepted by each replica.
- Timestamp of the most recent successful reload and count of rejected attempts.
- Divergence between desired revision and applied revision.
- Business errors and latency following configuration changes.

The lab sample currently includes a revision endpoint and logs, without full metrics or alerts. In production systems, integrate these signals into your existing monitoring infrastructure.

Do not use liveness probes to "fix" an invalid runtime candidate by forcing continuous restarts. Only keep readiness healthy and continue serving the previous version if that matches the chosen contract; at the same time, you must report that the update was rejected.

A complete design proves two separate properties: changing runtime policy affects only the permitted consumer, while changing startup configuration goes through a trackable, rollback-capable deployment.
