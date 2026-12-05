# Initialization-Time Properties and What Must Be Recreated

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, the key question after modifying a ConfigMap is not merely “did the application receive the event?”, but also “which component read this value, when did it read it, and does it re-read it?”

An HTTP client may have copied a timeout into its internal structure when created. An executor may have sized its thread pool from initial configuration. A bean may have selected a processing strategy in its constructor. Even though the current configuration source holds a new value, these objects can continue running with old state.

This lesson focuses on the point where a configuration value turns into object state and how to identify what must be recreated. It connects to ConfigMap, Secret, Configuration Watcher, `DiscoveryClient`, and Spring Cloud LoadBalancer, without assuming every application enables all of those features.

After this lesson, you will be able to:

- Identify configuration read only when creating a bean or resource.
- Distinguish source updates, data rebinding, and consumer recreation.
- Choose change scope among a snapshot, a bean group, a resource, or an entire Pod.
- Use an experiment to prove a consumer switched to a new configuration generation.
- Recognize the limits of `@RefreshScope` and resource-management requirements when replacing objects.

## 1. “Read at initialization” is consumer behavior

A property is not inherently “dynamic” or “static.” That trait depends on how the component uses the value.

Consider two ways of using the same key:

```java
// Captures the value only when the object is created.
this.timeout = environment.getProperty("partner.timeout", Duration.class);

// Reads from Environment on every method invocation.
Duration timeout = environment.getProperty(
        "partner.timeout", Duration.class
);
```

The second approach has a chance to see the new value only after `Environment` has actually been updated. It still does not alter an HTTP client created elsewhere from the old timeout.

“Initialization” does not necessarily happen when the JVM starts. A lazy bean can be created later; a client can be created on the first call; a cache can be populated after startup. Whenever a value has been copied into long-lived state, locate that exact capture point.

| Usage pattern | Time value is captured | What must not be assumed |
| --- | --- | --- |
| `@Value` on a regular singleton | At bean creation/injection | Source changes will re-inject automatically |
| Read in constructor or `@Bean` method | At object creation | Factory will re-run automatically after refresh |
| Read in `@PostConstruct` to build a cache | At bean initialization | Input data changes will rebuild the cache |
| Bind a config class then build a dedicated client | When the client is created | Rebinding the config class fixes the client |
| Read via a provider on each operation | Per the provider's contract | Provider always returns a fresh or consistent snapshot |
| Read a file on each operation | When accessing the file | File propagated simultaneously to all Pods |

Spring singletons are scoped to the container and corresponding bean definition. Normally Spring reuses that instance; changing a property source is not a command to recreate every singleton. [Spring Framework: bean scopes](https://docs.spring.io/spring-framework/reference/6.2/core/beans/factory-scopes.html).

## 2. Four states to distinguish

When diagnosing an update, separate four states:

1. **Desired source:** ConfigMap/Secret on the API server or the approved configuration revision.
2. **Data seen by the process:** Volume file or property source inside the application.
3. **Constructed consumer state:** Values inside beans, clients, pools, caches, or executors.
4. **Actual behavior:** Which timeout requests use, which executor runs tasks, and which policy calculations apply.

```mermaid
flowchart LR
    A["New ConfigMap or Secret"] --> B["New file or PropertySource"]
    B --> C["Environment and bound data"]
    C --> D["Updated consumer or resource"]
    D --> E["Business behavior changes"]
```

Each arrow requires its own mechanism. Configuration Watcher can participate in the notification path; it does not replace the update contract inside each consumer.

Example of a common failure:

```text
Environment: partner.timeout = 800ms
PartnerSettings: timeout = 800ms
Created HttpClient: connect timeout = 3s
Actual request: still waits using the old client
```

This is not necessarily a Kubernetes bug or a ConfigMap read failure. The bottleneck to address may be the client itself holding its initial configuration.

Conversely, if the mounted file is still stale, recreating beans will simply construct a new object with the same old configuration. Identify which state has stalled before choosing a fix.

## 3. Finding what must be recreated via the dependency chain

Suppose the application has the chain:

```text
PartnerSettings
    -> HttpTransport
        -> PartnerClient
            -> OrderService
```

A timeout change can lead to different decisions:

| Scenario | Scope of change likely appropriate |
| --- | --- |
| Transport supports per-request timeouts | Update request policy; keep the transport |
| Transport exposes a safe update API for that parameter | Call the supported API and verify the effect |
| Timeout is accepted only in the transport builder | Create a new transport/client |
| PartnerClient holds a direct reference to the old transport | Replace the client too or switch to a replaceable access point |
| OrderService copied a value from the client into its own field | Update/recreate that copied part as well |
| Changed property decides which bean gets registered | Usually requires an appropriate restart workflow |

You do not need to recreate `OrderService` merely because it depends on the client if it holds a proper proxy/provider and reaches the active target through it. However, if it holds a copied value or a direct reference to the old object, the replacement boundary has been crossed.

A useful question when reading code is:

> If the underlying object is replaced, do all business call paths route to the new object?

Search for `new`, builders, constructors, `@Bean`, `@PostConstruct`, `static` fields, caches, and closures capturing old values. For external libraries, read the contract of your exact version rather than guessing from property names.

## 4. Distinguishing three operations in Spring

### 4.1. Updating Environment

`Environment` is a property lookup layer. If it changes, subsequent lookups can see the new data according to the current source precedence order.

This does not retroactively fix values already copied into fields. Reading `environment.getProperty(...)` in a constructor remains a one-time read.

### 4.2. Rebinding configuration data

Some mutable configuration beans can be rebound through Spring Cloud mechanisms. However, rebinding updates data on the configuration bean, not a blanket command to rebuild every object built from that bean.

For example:

```java
@Bean
PartnerClient partnerClient(PartnerSettings settings) {
    return new PartnerClient(settings.timeout());
}
```

If `PartnerClient` copies `timeout` into a field or constructs a transport in its constructor, updating `settings` does not update that transport. The snippet above does not automatically become refreshable.

### 4.3. Recreating targets via RefreshScope

For beans in refresh scope, the injected point is typically a proxy. When a refresh invalidates the current target, the next invocation through the proxy can create a new target using the corresponding factory and dependencies. The proxy lets callers continue invoking a stable access point. [RefreshScope annotation implementation 4.3.x](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/context/config/annotation/RefreshScope.java).

In Spring Cloud Commons 4.3.x, `ContextRefresher` updates the environment, publishes a change event, and then triggers refresh scope renewal. This is an in-process sequence, not a transaction spanning Kubernetes and every replica. [ContextRefresher source](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java).

Picking the right target scope matters more than scattering annotations across many classes.

## 5. Experiment: two beans reading the same configuration at creation

The experiment uses a price calculator without its own connections or threads. That lets you observe object recreation before tackling complex resource lifecycles.

Use a JVM application with Java 17 or newer, Spring Boot 3.5.x, and the matching Spring Cloud 2025.0.x release train. Lock patch versions per project; the official compatibility matrix pairs this train with Boot 3.5.x. The refresh mechanics in this lesson reference Commons 4.3.x. [Spring Cloud: release train compatibility](https://spring.io/projects/spring-cloud/).

Required dependencies, with versions managed by the appropriate parent/BOM:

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
    <artifactId>spring-cloud-starter</artifactId>
</dependency>
```

The sample reads a mounted file, so no Kubernetes API client is needed in the application yet. The Java files below share package `com.example.pricing`.

### 5.1. A snapshot valid only for one object generation

File `PricingSettings.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;

import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.core.env.Environment;

public record PricingSettings(
        String revision,
        BigDecimal multiplier
) {

    public PricingSettings {
        if (revision == null
                || !revision.matches("[A-Za-z0-9._-]{1,48}")) {
            throw new IllegalArgumentException("invalid pricing revision");
        }
        if (multiplier == null
                || multiplier.signum() <= 0
                || multiplier.compareTo(new BigDecimal("5.00")) > 0) {
            throw new IllegalArgumentException(
                    "pricing multiplier must be in (0, 5]"
            );
        }
    }

    public static PricingSettings readFrom(Environment environment) {
        return Binder.get(environment)
                .bind("pricing", Bindable.of(PricingSettings.class))
                .orElseThrow(() -> new IllegalStateException(
                        "pricing configuration is required"
                ));
    }
}
```

Here the record is a snapshot constructed by a factory via `Binder`, not a `@ConfigurationProperties` bean expected to rebind in place. Each snapshot accompanies one target. [Spring Boot: Binder API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/bind/Binder.html).

Constraints reside in the constructor, so new data must be valid before a `PricingSettings` instance can be constructed.

### 5.2. Consumer capturing the snapshot in its constructor

File `PricingEngine.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.UUID;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class PricingEngine {

    private static final Logger log =
            LoggerFactory.getLogger(PricingEngine.class);

    private final String targetId = UUID.randomUUID().toString();
    private final PricingSettings settings;

    public PricingEngine(PricingSettings settings) {
        this.settings = settings;
        log.info("pricing target created id={} revision={}",
                targetId, settings.revision());
    }

    public Quote quote(BigDecimal base) {
        BigDecimal amount = base.multiply(settings.multiplier())
                .setScale(2, RoundingMode.HALF_UP);

        return new Quote(
                targetId,
                settings.revision(),
                settings.multiplier(),
                amount
        );
    }

    @PreDestroy
    public void destroyed() {
        log.info("pricing target destroyed id={} revision={}",
                targetId, settings.revision());
    }

    public record Quote(
            String targetId,
            String revision,
            BigDecimal multiplier,
            BigDecimal amount
    ) {
    }
}
```

`PricingEngine` does not re-read `Environment` on each calculation. It uses only the snapshot it received. The destroy hook in the sample logs lifecycle transitions; there is no pool or external resource to close.

The class and `quote` method are not declared `final` so they work with class-based proxying in the sample. The result record is just returned data, not a proxied target. Class-based proxying has limitations with `final` classes or methods. [Spring Framework: proxying](https://docs.spring.io/spring-framework/reference/6.2/core/aop/proxying.html).

### 5.3. One singleton factory and one refresh-scope factory

File `PricingApplication.java`:

```java
package com.example.pricing;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;

@SpringBootApplication
public class PricingApplication {

    public static void main(String[] args) {
        SpringApplication.run(PricingApplication.class, args);
    }

    @Bean("startupPricingEngine")
    PricingEngine startupPricingEngine(Environment environment) {
        return new PricingEngine(PricingSettings.readFrom(environment));
    }

    @Bean("refreshablePricingEngine")
    @RefreshScope
    PricingEngine refreshablePricingEngine(Environment environment) {
        return new PricingEngine(PricingSettings.readFrom(environment));
    }
}
```

Both factories read the same prefix. The difference is target lifecycle:

- `startupPricingEngine` is an ordinary singleton.
- `refreshablePricingEngine` can drop its current target on refresh and create a new target for the next call.

Do not add `@ConfigurationProperties` onto the record expecting the record to change itself. The update boundary of the example lies at the recreated `PricingEngine` bean along with its new snapshot.

### 5.4. Observing the source and two separate consumers

File `PricingController.java`:

```java
package com.example.pricing;

import java.math.BigDecimal;
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/pricing")
public class PricingController {

    private final PricingEngine startup;
    private final PricingEngine refreshable;
    private final Environment environment;

    public PricingController(
            @Qualifier("startupPricingEngine") PricingEngine startup,
            @Qualifier("refreshablePricingEngine") PricingEngine refreshable,
            Environment environment
    ) {
        this.startup = startup;
        this.refreshable = refreshable;
        this.environment = environment;
    }

    @GetMapping("/environment")
    public Map<String, String> environment() {
        return Map.of(
                "revision",
                environment.getProperty("pricing.revision", "missing"),
                "multiplier",
                environment.getProperty("pricing.multiplier", "missing")
        );
    }

    @GetMapping("/startup")
    public PricingEngine.Quote startup(
            @RequestParam(defaultValue = "100") BigDecimal base
    ) {
        return startup.quote(base);
    }

    @GetMapping("/refreshable")
    public PricingEngine.Quote refreshable(
            @RequestParam(defaultValue = "100") BigDecimal base
    ) {
        return refreshable.quote(base);
    }
}
```

The controller holds the Spring-injected references and invokes methods on every request. It does not unwrap the target from the proxy and does not copy the multiplier into another field.

The `/environment` endpoint displays only the two public lab properties. Never replace it with an endpoint returning the entire environment, especially when Secrets are present.

### 5.5. Configuration packaged inside the application

File `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: pricing-demo

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
```

Do not put default pricing values in this file so missing required sources are easy to spot. Pricing values will come from an external file.

The sample assumes the lab does not yet have Spring Security blocking endpoints. When applying to a real system, restrict refresh permissions and protect management routes; exposing an endpoint alone is not authorization configuration.

## 6. Deploying the experiment to a Pod to observe lifecycles

The following manifests and commands target a lab cluster. Prepare namespace `config-init-lab` first, replace context `lab` with your real context, and replace the illustrative image with the image containing the app you just built.

File `pricing-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pricing-demo
  namespace: config-init-lab
data:
  application.yaml: |-
    pricing:
      revision: price-r1
      multiplier: "1.10"
```

File `pricing-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pricing-demo
  namespace: config-init-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: pricing-demo
  template:
    metadata:
      labels:
        app: pricing-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: registry.example.test/training/pricing-demo:lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/pricing/application.yaml
          volumeMounts:
            - name: pricing
              mountPath: /etc/pricing
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
      volumes:
        - name: pricing
          configMap:
            name: pricing-demo
```

The explicit file path omits `optional:`. Spring Boot accepts additional configuration locations via `spring.config.additional-location`; verify that no higher-precedence environment variable or argument overrides `pricing`. [Spring Boot: externalized configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

In this file-mount design, Java needs no ServiceAccount token to call the Kubernetes API. Tokens and API permissions must be revisited if you add a feature that actually calls the API.

Apply in the lab:

```bash
kubectl --context lab apply -f pricing-config.yaml
kubectl --context lab apply -f pricing-deployment.yaml
kubectl --context lab -n config-init-lab rollout status deployment/pricing-demo --timeout=180s
kubectl --context lab -n config-init-lab get pods -l app=pricing-demo
```

Select a concrete Pod name from the output and substitute it for `<pod-name>` below. Record UID and restart count:

```bash
kubectl --context lab -n config-init-lab get pod <pod-name> -o jsonpath='{.metadata.uid}{" "}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl --context lab -n config-init-lab port-forward pod/<pod-name> 8080:8080
```

Keep port-forward running in a separate terminal. Targeting the exact Pod avoids two requests hitting two different replicas.

### 6.1. Establishing the baseline

```bash
curl http://localhost:8080/lab/pricing/environment
curl "http://localhost:8080/lab/pricing/startup?base=100"
curl "http://localhost:8080/lab/pricing/refreshable?base=100"
```

Both consumers are expected to report `revision = price-r1`, `multiplier = 1.10`, and `amount = 110.00`. Each consumer has its own `targetId`; record them.

The ID in the output is the target's ID returned by the target itself. Measuring proxy identity would not prove the underlying target was replaced.

### 6.2. Changing ConfigMap without refreshing yet

Edit the pricing content in `pricing-config.yaml`:

```yaml
pricing:
  revision: price-r2
  multiplier: "1.20"
```

Keep the ConfigMap wrapper and reapply:

```bash
kubectl --context lab apply -f pricing-config.yaml
```

Wait for that Pod's volume file to receive the new data. If the lab image has `cat` and the practitioner has `exec` permissions:

```bash
kubectl --context lab -n config-init-lab exec <pod-name> -- cat /etc/pricing/application.yaml
```

If the image lacks a file-reading utility, use the diagnostic method allowed in your lab environment; do not assume minimal images include a shell or `cat`.

Kubernetes updates ConfigMap volume data via delayed propagation; `subPath` mounts do not receive these updates. Environment variables from ConfigMaps also do not change automatically in running containers. [Kubernetes: ConfigMap updates](https://kubernetes.io/docs/concepts/configuration/configmap/).

When only the file has changed without an application reload mechanism, both consumers in the experiment still use `price-r1`. `@RefreshScope` does not watch files automatically.

### 6.3. Refreshing and observing the new target

After confirming the file has `price-r2`:

```bash
curl -X POST http://localhost:8080/actuator/refresh
curl http://localhost:8080/lab/pricing/environment
curl "http://localhost:8080/lab/pricing/startup?base=100"
curl "http://localhost:8080/lab/pricing/refreshable?base=100"
```

With the exact sample components and no override sources, expected results:

| Observation | Before change | After file change, before refresh | After refresh and re-call |
| --- | --- | --- | --- |
| Mounted file | `price-r1` | `price-r2` | `price-r2` |
| Environment | `price-r1` | `price-r1` | `price-r2` |
| Startup singleton | `110.00` | `110.00` | `110.00` |
| Refreshable target | `110.00` | `110.00` | `120.00` |
| Startup target ID | Initial ID | Unchanged | Unchanged |
| Refreshable target ID | Initial ID | Unchanged | New ID |
| Pod UID, restart count | Initial | Unchanged by experiment | Unchanged by experiment |

Commons 4.3.x's Config Data refresher reprocesses configuration sources to update the environment. This step is independent of the factory creating a new consumer. [ConfigDataContextRefresher source](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ConfigDataContextRefresher.java).

Refresh scope destroys the existing target and allows re-initialization on the next call. The `destroyed` and `created` logs, together with `targetId` and quote output, confirm this lifecycle. [RefreshScope source](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

If your output differs from expectations, inspect in order: file, overriding sources, refresh dependency, endpoint, target creation logs, and proxy call path. Do not immediately trigger a rollout to mask the need to identify which layer did not change.

## 7. Refresh succeeding does not prove the new target is usable

In the lab, try a candidate with valid YAML syntax that violates the contract:

```yaml
pricing:
  revision: price-invalid
  multiplier: "-1"
```

Apply the ConfigMap, wait for the file to change, and call refresh. In this sample, pricing validation lives inside the target-creation factory, not in a pre-refresh whole-candidate validation step.

Consequently, the following sequence can occur:

1. `Environment` receives `price-invalid`.
2. Refresh drops the old refreshable target.
3. The refresh endpoint returns a result.
4. A request to `/lab/pricing/refreshable` triggers target creation.
5. The snapshot constructor rejects the multiplier, and the request fails.

The startup singleton may continue serving `price-r1`. Meanwhile, the environment endpoint already reports the new candidate. This is divergence between source and consumer, not an atomic update.

`/actuator/refresh` returns the list of keys from the refresh operation, not a verification report covering every business consumer. [RefreshEndpoint source](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/endpoint/RefreshEndpoint.java).

Restore the lab with valid configuration, such as `price-r3` with multiplier `"1.05"`, wait for the volume to receive the data, and refresh again. The refreshable endpoint should return `105.00`; the singleton still retains the initial generation.

Operational takeaways:

- Validate schemas, types, and constraints before releasing configuration.
- After refresh, invoke a representative operation to force required target creation and confirm behavior.
- If retaining the previous valid version on candidate failure is required, design that mechanism explicitly.
- Do not assume `@RefreshScope` builds the new version successfully before discarding the old one.

The lab's readiness probe uses only built-in health groups and does not call `PricingEngine.quote`. It can remain passing while the pricing target throws errors. Real systems must define readiness conditions around actual serving requirements and add appropriate signals.

## 8. When consumers hold resources, recreation also means transferring ownership

The pricing example holds only immutable data. Replacing it with a pool, transport, or message-receiving consumer raises additional questions:

| Resource | What to clarify on replacement |
| --- | --- |
| HTTP transport/client | Who owns the connection pool, is it shared, and who may close it? |
| DataSource | How are active transactions and checked-out connections handled? |
| Executor | Where do running tasks, queued tasks, and new tasks go? |
| Message consumer | When does the old subscription stop, and which generation owns offsets/acks? |
| Cache | Must it be rebuilt, and is cached data still compatible? |
| Stream or async task | Is the resource still used after the method returns? |

Do not simply add `@PreDestroy` to close everything immediately. The destroy hook executes an agreed-upon lifecycle termination contract; closing a shared resource can break consumers that are still alive.

For strict cutover requirements, a custom design may require these steps:

```text
Read and validate candidate
  -> create new-generation resource
  -> verify usability
  -> publish new generation for new operations
  -> allow old generation to finish permitted work
  -> close old resources within time limit
```

This is a design pattern, not a sequence guaranteed automatically by `@RefreshScope`. You must handle creation errors, resource headroom while two generations coexist, operation synchronization, and drain timeouts.

The refresh-scope implementation uses locking around proxy method calls. Even so, you cannot infer from the scope of one synchronous call that returned streams, futures, external transactions, or tasks submitted to an executor have all completed. [GenericScope source](https://github.com/spring-cloud/spring-cloud-commons/blob/4.3.x/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/GenericScope.java).

An `AtomicReference` assignment solves only publishing a reference. It does not solve stopping new work, waiting for existing callers to release resources, or closing exactly once.

If the cost of building and verifying a generation-handoff mechanism outweighs reload benefits, a Pod rollout with graceful shutdown may be the better option.

## 9. Choosing recreation level by property contract

| Property group | Handling to evaluate | Default scope without supporting evidence |
| --- | --- | --- |
| Pure data policy read per operation | Swap validated snapshot | Policy snapshot |
| Per-request timeout | Supply new value to new requests | Request creation path |
| Timeout accepted only via builder | Recreate client/transport and related copies | Consumer group holding transport |
| Executor/pool limits | Library-supported resize API or replace resource | Per the exact implementation's contract |
| URL, credentials, TLS material | Rotation/rebuild and handling existing connections | Resource workflow or rollout |
| Beans selected via profile/conditional | Reinitialize appropriate application layout | Pod rollout |
| Web server port | Align server, Service, probes, and access routes | Pod rollout |
| JVM options, agents, JVM memory flags | Start process with new flags | Replace JVM/container |

Do not claim every timeout is dynamic or every credential requires a restart. One SDK may support an updatable credential provider; another may capture credentials inside the client. Identical property names with different consumer contracts lead to different decisions.

Also do not use refresh expecting Spring to re-evaluate every `@ConditionalOnProperty` condition or re-register the entire bean set as on a fresh startup.

Limitations to remember in Commons 4.3.x: `@ConfigurationProperties` records are not refreshed via in-place rebinding; `HikariDataSource` is on the default non-refreshable list; context refresh is not supported for AOT/native models per this release line's docs. Putting `@RefreshScope` on a `@Configuration` class also does not automatically place every bean it creates into refresh scope. [Spring Cloud Context: refresh limitations](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

For Hikari or similar libraries, distinguish management APIs that adjust a single parameter from asking Spring Cloud to recreate the whole bean. Never strip protective exclusions merely to make a refresh demo run.

## 10. Placing Configuration Watcher and RBAC in the right spot

The experiment used manual refresh to separate change detection from consumer recreation. When automating with Spring Cloud Kubernetes Configuration Watcher, preserve that same boundary.

In the 3.3.x line, check namespaces, source labels, notification targets, HTTP or Bus transport, and controller permissions. For volume files, account for propagation latency before sending refresh notifications. If a notification arrives while the file is still stale, the new target can capture old data again. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Component responsibilities in a design can look like:

| Component | Responsibility |
| --- | --- |
| Kubernetes | Store sources and deliver data via the chosen consumption method |
| Configuration Watcher | Detect eligible changes and emit signals as configured |
| App refresh mechanism | Reload sources and act on supported bean scopes |
| Business consumer | Use the right generation of snapshot/resource |
| Observability system | Confirm accepted revisions and actual behavior |

Do not grant API permissions to the application merely because the watcher needs permissions. Controller and application can use distinct identities with distinct needs. Secrets must have separate permission scopes; never log secret contents in target-creation logs or diagnostic endpoints.

If using `DiscoveryClient` or Spring Cloud LoadBalancer, examine their consumers specifically:

- Which feature caches or holds the instance list?
- Which properties are read on every call vs. only at client creation?
- How long can requests selecting instances keep using an old generation?
- Does changing a namespace, filter, or strategy require recreating components?

Do not assume every integration bean updates simply because it belongs to Spring Cloud. If you only need to call a Kubernetes Service via DNS, evaluate whether Java-side instance discovery is even needed.

The legacy `PropertySource Reload` feature is marked deprecated in Spring Cloud Kubernetes documentation. Avoid using an old reload flag as a substitute for identifying consumers and lifecycles. [Spring Cloud Kubernetes: PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

## 11. When should you roll out Pods?

Choose a rollout when changes belong to application/JVM-level initialization only, or when no verified safe resource-replacement mechanism exists.

In the lab, after restoring the valid `price-r3` file, you can try:

```bash
kubectl --context lab -n config-init-lab rollout restart deployment/pricing-demo
kubectl --context lab -n config-init-lab rollout status deployment/pricing-demo --timeout=180s
```

Reconnect port-forward to the new Pod and test both consumers. Once the new Pod has read `price-r3`, both singleton and refreshable beans are built from that version. The new Pod UID distinguishes this from the in-Pod refresh experiment.

In real systems, prefer coupling startup configuration to an explicit release, such as versioned ConfigMaps with updated references in the Pod template. Deployments roll out when the Pod template changes; Deployment rollback restores the template, not the contents of a mutable ConfigMap edited under the same name. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

Also account for:

- Readiness of new Pods and representative business checks.
- Graceful shutdown and completion time for work on old Pods.
- The possibility of two revisions serving concurrently during a rolling update.
- Whether old configuration versions still exist and remain valid on rollback.
- Whether old credentials still work or have been revoked.

Restarting the Spring `ApplicationContext` and replacing the JVM process are two different scopes. Do not choose a context restart for a change that only takes effect when a new JVM starts.

## 12. Evidence to collect for each change

A small observation table usually finds bugs faster than enabling multiple reload mechanisms simultaneously:

| Signal | Meaning |
| --- | --- |
| Desired revision | Configuration version the operator intends to apply |
| Source revision read by process | Whether data has reached the Pod |
| Revision accepted by consumer | Which target is serving with which data set |
| Target ID/generation | Whether the object was recreated |
| Pod UID and restart count | In-process refresh vs. Pod/container replacement |
| Target creation errors, apply timestamp | Whether a candidate was rejected or applied late |
| Business behavior | Whether the change actually affected the expected processing path |

Target IDs should serve controlled diagnostics only; do not turn every UUID into an unbounded metric label. Revisions and apply timestamps can be recorded in operational logs free of secrets.

Across multiple replicas, a single update does not produce an instantaneous switchover. If P1 already uses the new revision while P2 still holds the old target, evaluate that overlap window against the business contract.

For multiple related properties, prefer one snapshot and one business operation on the same target. Reading two independently refreshed beans at different moments can let a request mix two generations even within the same JVM.

Before declaring an update successful, answer four questions:

1. Did the new data reach the right source of the right process?
2. Which consumers read only at initialization and which were updated/recreated?
3. Under what contract were old resources terminated?
4. Do you have behavioral evidence for every replica in the deployment scope?

A configuration can change on the API server in a couple of commands, yet safe adoption is determined by the entire path from that value to the object serving requests.
