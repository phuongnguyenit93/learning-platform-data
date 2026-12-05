# @RefreshScope, @ConfigurationProperties, and Bean Lifecycle

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, the key question after editing a ConfigMap or Secret is: **which object in the application actually receives the new configuration, and when?**

A changed ConfigMap does not mean Spring's `Environment` has changed. A changed `Environment` also does not mean every bean, HTTP client, and connection pool has been recreated. Without distinguishing these steps, an application may report the new value in one place while still executing business logic with the old value.

This lesson uses a simple promotion policy to observe binding, proxies, targets, and lifecycle callbacks. The mechanism details reference Spring Cloud Context 5.1.0 and Spring Cloud Kubernetes 5.1.0 on a standard JVM. When practicing, choose Spring Boot, Spring Cloud, and starters via your project's compatible BOM; do not pick the latest version of each library and mix them arbitrarily.

## 1. Identifying which layer configuration is changing at

The path of a change can be visualized as follows:

```mermaid
flowchart TD
    A["ConfigMap or Secret in Kubernetes"] --> B["Read via API or receive data from volume"]
    B --> C["Effective PropertySource and Environment"]
    C --> D["Binding into property object"]
    D --> E["Bean consuming properties"]
    E --> F["Client, pool, or business behavior"]
    W["Notification from Configuration Watcher"] --> R["Application refresh mechanism"]
    R --> C
    R --> D
    R --> E
```

The arrows describe steps that must be implemented, not a guarantee that everything happens automatically.

| Observation layer | Question to answer |
| --- | --- |
| Kubernetes resource | Has the desired data been stored? |
| Source read by application | Does the Pod read the right resource, namespace, or file? |
| Environment | What is the effective value, and is a higher-precedence source overriding it? |
| Properties object | Has the value been bound or rebound? |
| Consuming bean | Does the bean read directly, or did it copy the value earlier? |
| External resource | Does the client or pool support that change under its current lifecycle? |
| Business behavior | Is post-update behavior correct? |

Spring Cloud Kubernetes can supply configuration data; Configuration Watcher can notify when a refresh is needed. Deciding whether a bean stays intact, rebinds, or is recreated belongs to Spring's mechanisms and the application's bean design.

## 2. Two annotations solve two different problems

### `@ConfigurationProperties`: putting data into a typed model

`@ConfigurationProperties` describes a group of properties to bind into a bean. It groups configuration by prefix, performs type conversion, and integrates validation. The properties type must be registered via an appropriate mechanism such as `@EnableConfigurationProperties`, property scanning, or an annotated `@Bean` method.

This annotation by itself does not watch Kubernetes and does not emit change notifications. The binding mechanism is documented in [Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties).

### `@RefreshScope`: managing a generation of a bean target

`@RefreshScope` places a bean in the `refresh` scope. With the default class-based proxy, callers receive an intermediary object; the target performing the work is managed behind it. The annotation can be placed on a bean class or on a `@Bean` method. See [RefreshScope annotation source 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/config/annotation/RefreshScope.java).

Refresh scope does not read ConfigMaps on its own and does not know when data outside the cluster changed. It handles bean lifecycles once a refresh mechanism is triggered.

### Quick comparison

| Mechanism | What it provides | What still needs to be designed |
| --- | --- | --- |
| `@ConfigurationProperties` | Type-safe data binding | Bean registration, validation, data source, and update path |
| `@RefreshScope` | Proxy and ability to destroy targets to create a new generation | Triggering refresh, reloading sources, and handling resources |
| `@Value` on a regular singleton | Value injected when the bean is initialized | How to update the bean if injected values must change |
| Reading `Environment` at call time | Looks up the effective value on that read | Validation and keeping consistency across multiple keys |
| Pod rollout | Re-initializes the app with the new deployment configuration | Source readability, readiness, and recovery plan |

You do not need to put both annotations on every bean. First determine which beans only hold data, which copy data during initialization, and which hold resources that must be closed.

## 3. Rebinding a JavaBean is not the same as replacing an object

A mutable JavaBean with getters/setters can be rebound by Spring Cloud when it receives an `EnvironmentChangeEvent` and has the corresponding rebinder infrastructure.

In the reference version, `ConfigurationPropertiesRebinder` reprocesses the already-managed instance rather than simply supplying a different object to every consumer. This process also includes destroying and re-initializing the instance; therefore, seeing initialization callbacks run again is not enough to conclude that object identity changed. See [ConfigurationPropertiesRebinder 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/properties/ConfigurationPropertiesRebinder.java).

Suppose a properties bean is rebound from 10% to 20%. Consumer A, which calls the getter on every operation, can see 20%. Consumer B, which copied 10 into its own field in the constructor, still uses 10.

```java
// Illustrating the copy pitfall: this consumer has no recreation mechanism.
public class FrozenDiscountCalculator {

    private final int percent;

    public FrozenDiscountCalculator(PromotionSettings settings) {
        this.percent = settings.getDiscountPercent();
    }

    public int configuredPercent() {
        return percent;
    }
}
```

Even if `settings` is a refresh-scope proxy, calling the getter in the constructor only captures a single value at that moment. The calculator's `percent` field does not turn into a dynamic reference.

The same happens when a singleton builds an HTTP client from a timeout in its constructor: modifying the properties bean does not retroactively change the timeout copied into the client.

### Do not treat a single rebind as an all-data transaction

With a mutable JavaBean, readers may encounter a mix of old and new values while multiple fields are being updated. Synchronizing rebind passes is not synonymous with synchronizing every reader in the application.

If multiple keys jointly determine a business decision, provide a unified read path: for example, a refresh-scope target holding the whole group and a method returning a snapshot. Do not solve this by calling multiple independent getters and assuming they belong to the same generation.

## 4. Target lifecycle in refresh scope

An ordinary singleton has one instance per bean definition per container. Refresh scope adds a proxy layer so the injected reference can remain usable across target generations. Container-scoped singletons are explained in [Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html).

For an already-initialized target, the key cycle is:

```mermaid
sequenceDiagram
    participant C as Singleton consumer
    participant P as Refresh-scope proxy
    participant S as RefreshScope
    participant T1 as Generation 1 target
    participant T2 as Generation 2 target
    C->>P: Call snapshot()
    P->>T1: Execute method
    T1-->>C: Generation 1 data
    S->>T1: Destroy target and run registered callbacks
    Note over P,S: Proxy is still held by consumer
    C->>P: Call snapshot() after refresh
    P->>T2: Create target, bind, and initialize
    T2-->>C: Generation 2 data
```

Refresh scope invalidates the cached target. The next access creates a target from the bean definition, reapplies initialization steps, and uses it as the new generation. Destruction callbacks of the old target run if registered. This mechanism lives in [RefreshScope 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

Key points to distinguish:

- The proxy is the object the consumer uses to reach the active target.
- The target is the object holding state for one configuration generation.
- Destroying the target does not mean the singleton controller was destroyed.
- Destroying the target does not mean the JVM process or Pod restarted.
- After refresh, creation of the new target may wait until the next method invocation.

Do not rely on the assumption that “if no request arrived yet, the bean definitely hasn't been initialized.” Startup infrastructure, warm-up routines, or another bean may have already accessed the target. What to observe in this lesson is generation change after refresh, not a guaranteed single creation moment at startup.

### `@PostConstruct` and `@PreDestroy`

In Jakarta-based Spring applications, you can use `jakarta.annotation.PostConstruct` for initialization callbacks and `jakarta.annotation.PreDestroy` for destruction callbacks. Spring documents them in [Using @PostConstruct and @PreDestroy](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/postconstruct-and-predestroy-annotations.html).

For a refresh-scope target holding resources:

- Initialization must bring the object into a usable state.
- Destruction must release resources that the target genuinely owns.
- Do not close a shared resource merely because one target reached the end of its lifecycle.
- Do not spawn new threads, schedulers, or subscriptions each time without stopping the previous generation.

Callbacks are part of the technical lifecycle. If they trigger business side effects like sending notifications or charging accounts, every refresh could repeat those side effects. Separate such business actions from bean initialization.

## 5. Example: a property group with a replaceable target

The example below observes a promotion policy using three properties:

```properties
shop.promotion.revision=r17
shop.promotion.enabled=true
shop.promotion.discount-percent=10
```

`revision` is a self-defined release code for diagnostics. It is not Kubernetes' `resourceVersion` and creates no locking or transactional mechanism.

The example requires a Spring Boot web app, Actuator, the validation starter, and Spring Cloud Context from a compatible dependency set. When integrating with Kubernetes, add the appropriate Config starter. The Java snippets below are classes of the illustrative application; add packages matching your actual project.

### Data bean: `PromotionSettings.java`

This class uses a mutable JavaBean so the binder can populate values. It does not self-register with `@Component`; the factory method in the next section registers exactly one bean.

```java
import java.util.UUID;

import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.validation.annotation.Validated;

@Validated
public class PromotionSettings {

    private static final Logger log =
            LoggerFactory.getLogger(PromotionSettings.class);

    private final String instanceId = UUID.randomUUID().toString();

    @NotBlank
    private String revision = "local";

    private boolean enabled = true;

    @Min(0)
    @Max(50)
    private int discountPercent = 10;

    public String getRevision() {
        return revision;
    }

    public void setRevision(String revision) {
        this.revision = revision;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    public int getDiscountPercent() {
        return discountPercent;
    }

    public void setDiscountPercent(int discountPercent) {
        this.discountPercent = discountPercent;
    }

    public Snapshot snapshot() {
        return new Snapshot(
                revision, enabled, discountPercent, instanceId);
    }

    @PostConstruct
    void initialized() {
        log.info("promotion target initialized: id={}, revision={}, percent={}",
                instanceId, revision, discountPercent);
    }

    @PreDestroy
    void destroyed() {
        log.info("promotion target destroyed: id={}, revision={}",
                instanceId, revision);
    }

    public record Snapshot(
            String revision,
            boolean enabled,
            int discountPercent,
            String instanceId) {
    }
}
```

The 0–50% range is a rule of the example. `instanceId` is generated by each target so you can see the object generation changed; it is not a standard Spring ID.

The `Snapshot` record is merely data returned from a method, not a `@ConfigurationProperties` bean and not a proxied target. Therefore, using a record for the snapshot does not mean refreshing a configuration record.

### Bean registration: `PromotionConfiguration.java`

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties
public class PromotionConfiguration {

    @Bean
    @RefreshScope
    @ConfigurationProperties(prefix = "shop.promotion")
    public PromotionSettings promotionSettings() {
        return new PromotionSettings();
    }
}
```

Here:

- `@ConfigurationProperties` is placed on the factory method to bind the target.
- `@RefreshScope` applies directly to the `promotionSettings` bean.
- `@EnableConfigurationProperties` enables the infrastructure without registering a second `PromotionSettings` bean by class.
- Do not add another scan or enable declaration that causes the same type to be registered a second time.

In the reference codebase, beans already in refresh scope are excluded from standard rebinding by `ConfigurationPropertiesBeans`. The new target is bound during its own creation. See [ConfigurationPropertiesBeans 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/properties/ConfigurationPropertiesBeans.java).

### Singleton consumer: `PromotionController.java`

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PromotionController {

    private final PromotionSettings settings;

    public PromotionController(PromotionSettings settings) {
        this.settings = settings;
    }

    @GetMapping("/demo/promotion")
    public PromotionSettings.Snapshot promotion() {
        return settings.snapshot();
    }
}
```

The controller does not need to change scope for the example to work: it holds the proxy and calls `snapshot()` when handling a request. It does not copy the discount value into its own field in the constructor.

If a business flow requires multiple properties, grab one snapshot at the start of the unit of work and pass that snapshot throughout. Keeping the old snapshot for an in-flight job is an explicit choice; you should never accidentally mix data across two reads.

## 6. Placing the example into the Kubernetes configuration loading path

A ConfigMap used for the example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: promotion-service
  namespace: commerce-dev
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  shop.promotion.revision: "r17"
  shop.promotion.enabled: "true"
  shop.promotion.discount-percent: "10"
```

The label in the manifest allows Configuration Watcher to select it when that controller is deployed. The label itself does not create a watcher, Service, or API permissions.

Minimal application configuration for reading via the API with Config Data can look like:

```yaml
spring:
  application:
    name: promotion-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: promotion-service
        namespace: commerce-dev
      secrets:
        enabled: false
      discovery:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

The example requires a Config starter such as `spring-cloud-starter-kubernetes-fabric8-config`, an API authentication path, and RBAC matching the reading mechanism of the version in use. This fragment is not a complete deployment manifest set.

Config Data import and the restriction against mixing with legacy bootstrap are described in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html). Place source-lookup configuration where it is available before that source is read.

The `exposure` section only configures exposing endpoints over the web. The endpoint must still exist and be permitted by access policy to perform write actions. HTTP authentication and authorization are a separate control layer; see [Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

In HTTP mode, the watcher needs access to the refresh endpoint of selected instances; [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html) describes instance discovery and notification delivery. The notified application does not have to enable `DiscoveryClient` just because the external watcher uses discovery.

Secrets are disabled in the example because only non-sensitive data is updated. If a real problem involves Secrets, design dedicated permissions and lifecycles; the refresh-scope annotation does not reduce those requirements.

### When using volumes or environment variables

Mounted ConfigMap data can be updated by Kubernetes via volume projection, yet the application still needs to re-read the file and run the corresponding update cycle. Mounting via `subPath` does not receive automatic updates like regular volume projection.

Environment variables supplied from a ConfigMap do not automatically change inside a running process. Calling refresh does not make the OS alter those environment values. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Pick one clear loading path for practice. If you simultaneously read the API, mount the same data, and have environment overrides, determining the truly effective source becomes much harder.

## 7. Observing one update cycle

You should test a single instance first before introducing a watcher into an automated pipeline. That separates bean lifecycle errors from notification or routing errors.

### Step 1: read the initial state

Call `GET /demo/promotion` on an instance that has read configuration `r17`.

Expected output:

```json
{
  "revision": "r17",
  "enabled": true,
  "discountPercent": 10,
  "instanceId": "target-id-A"
}
```

The actual UUID value will differ. `target-id-A` simply denotes one generation.

### Step 2: modify the desired data

Re-apply the data of the same ConfigMap as:

```yaml
data:
  shop.promotion.revision: "r18"
  shop.promotion.enabled: "true"
  shop.promotion.discount-percent: "20"
```

Update `revision` and `discount` in the same resource update. The resource storing `r18` does not yet prove the instance has applied `r18`.

### Step 3: trigger refresh on the exact instance

PowerShell example once a valid management access path exists to the instance on local port `18080`:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/actuator/refresh'
```

Supply authentication credentials appropriate to your environment. Port `18080` is an assumption of the example; when using port-forward, pick one specific Pod to track end-to-end.

The refresh endpoint invokes `ContextRefresher` and returns the set of changed key names detected by that mechanism. The key list is not a list of all recreated clients. See [RefreshEndpoint 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/endpoint/RefreshEndpoint.java).

### Step 4: call the method again through the proxy

Call `GET /demo/promotion` again.

Expected output:

```json
{
  "revision": "r18",
  "enabled": true,
  "discountPercent": 20,
  "instanceId": "target-id-B"
}
```

During a cycle without concurrent access, logs may show:

```text
promotion target initialized: id=target-id-A, revision=r17, percent=10
promotion target destroyed: id=target-id-A, revision=r17
promotion target initialized: id=target-id-B, revision=r18, percent=20
```

The timing of creating the new target depends on the next access or warm-up. The key observation is that target A ended its lifecycle, and target B has a different ID and the new values.

The JSON, logs, and commands here are expected illustrations, not execution outputs from a live run.

### Step 5: prove the boundary using a copying consumer

If you register `FrozenDiscountCalculator` from Section 3 as a singleton and it was created while `r17` was active, `configuredPercent()` still returns `10` after the settings target switches to `r18`.

This result pinpoints the exact boundary: the proxy routes future calls to the active target; it does not hunt down and patch every primitive or object previously copied by consumers.

## 8. Distinguishing operations named “refresh”

Do not treat the following APIs as if they all do the same thing:

| Operation | Primary scope |
| --- | --- |
| Editing ConfigMap | Changes data in Kubernetes |
| Publishing `EnvironmentChangeEvent` | Notifies listeners that effective keys changed; does not fetch ConfigMaps itself |
| `ContextRefresher.refreshEnvironment()` | Updates `Environment` per implementation and publishes change event |
| `RefreshScope.refreshAll()` | Destroys current targets in the scope; does not reload external sources itself |
| `RefreshScope.refresh("promotionSettings")` | Invalidates the target of the specified bean |
| `ContextRefresher.refresh()` | Executes the sequence of updating `Environment` then refreshing scope |
| Pod rollout or restart | Restarts the application from configuration loaded at startup |

In [ContextRefresher 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java), `refresh()` calls `refreshEnvironment()` first and then calls `scope.refreshAll()`.

Two practical consequences follow from that order:

- Calling only `refreshAll()` while `Environment` is still stale can create a new target carrying the exact same old data.
- Updating `Environment` or rebinding a properties bean alone does not guarantee every target or dependent singleton has been recreated.

Do not publish an empty `EnvironmentChangeEvent` manually just to stand in for Spring Cloud Kubernetes' configuration-loading path. The loading path must genuinely read the new data.

Refresh is also not `ApplicationContext.refresh()` of the entire application and is not equivalent to a restart. Many singletons, threads, and resources outside refresh scope continue running.

## 9. Consistency boundaries and resources in use

### One method call is not an entire request

The reference scope implementation uses locking when invoking methods through the proxy and when destroying targets. This mechanism manages target lifecycle per bean; see [GenericScope 5.1.0](https://github.com/spring-cloud/spring-cloud-commons/blob/v5.1.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/GenericScope.java).

It does not turn multiple calls across multiple beans into a configuration transaction for the whole request or the whole cluster.

The following example can still observe two generations:

```java
String revision = settings.getRevision();
// A refresh can occur between the two calls through the proxy.
int percent = settings.getDiscountPercent();
```

In the main example, calling `settings.snapshot()` once fetches fields from the same target. The returned snapshot is immutable data and is used onward without hitting the proxy again for individual fields.

If one request calls two different refresh-scope beans, it still needs a consistency rule between those two beans if business logic requires it. Sharing the same annotation does not create a shared configuration version automatically.

### Asynchronous tasks outliving the method call

A method returning `CompletableFuture`, a stream, or a publisher can return from the Java call before the actual work completes. Do not assume the proxy's lock keeps all resources alive until the async task finishes.

If the old target owns an executor, HTTP client, or subscription, clarify:

- Who holds the resource while the task is running?
- On refresh, are old tasks completed, drained, or cancelled?
- Is the destruction callback allowed to close the resource immediately?
- Is the next invocation ready to use a new resource?

A simple promotion message policy is easier to swap than a connection pool with active transactions. The scope mechanism is identical, while operational requirements differ.

### Recreating clients must respect client capabilities

Three designs are common:

| Consumer design | Appropriate update strategy to evaluate |
| --- | --- |
| Reads a small snapshot per unit of work | Swap data target and use a consistent snapshot |
| Singleton holds a client built from config | Use a runtime update API if the client supports it, or redesign client lifecycle |
| Client/pool must be closed and recreated | Manage ownership, draining, closing, and initializing the new generation |
| Resource does not support safe refresh | Controlled rollout |

Putting `@RefreshScope` on a properties bean and ignoring the client leaves a broken link. Putting the annotation on the client is also insufficient if you do not know what happens to requests or transactions currently using the old client.

## 10. Easily overlooked limitations

### Records and constructor binding

Do not treat a `@ConfigurationProperties` record as a mutable JavaBean that can be rebound. The reference Spring Cloud Context documentation states that constructor-bound objects, including configuration Java records, do not support refresh via that mechanism.

Immutable configuration records can be a great fit when configuration is applied only at startup and changed via rollout. The snapshot record in our example remains valid because it is not a configuration bean being rebound.

### Class-based proxying and `final` types

The default class-based proxy for `@RefreshScope` requires a subclassable type. `final` classes and `final` methods lack the proxying capabilities of overridable methods; Spring explains these limitations in [Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).

That is why `PromotionSettings` is a non-final class and `snapshot()` is a non-final public method. Do not replace this target with a record and expect the proxy design to keep working.

### Placing the annotation on a `@Configuration` class

Putting `@RefreshScope` on a `@Configuration` class does not automatically place every bean created by that class into refresh scope. You must mark the specific target bean, such as the `promotionSettings()` method in the example.

### Pools and AOT environments

In the reference Spring Cloud Context documentation:

- `HikariDataSource` belongs to the default non-refreshable list; do not bypass the restriction just to force pool recreation without understanding the consequences.
- Context refresh is not supported for Spring AOT/native images; `spring.cloud.refresh.enabled=false` is documented for that case.

Limitations around constructor binding, class-level configuration, datasources, and AOT are collected in [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

### Non-container beans and raw references

An object instantiated directly by business code with `new` and held outside bean definitions does not participate in refresh scope. Similarly, unwrapping and caching the raw target long-term bypasses the proxy's routing.

In the factory example, `new PromotionSettings()` creates the target under a Spring-managed bean definition; this differs from a consumer manually calling `new` on settings outside the container.

## 11. Validation, refresh errors, and recovery

Validation helps reject data violating the contract, but you must know where and when it executes.

In the example, try setting `shop.promotion.discount-percent=80`. The new target fails `@Max(50)`. Because the target may be created only on next access, the error can surface on the business call after refresh rather than immediately in the refresh HTTP response.

Do not conclude “POST refresh succeeded” means every bean has been constructed and every client is ready.

### No automatic data rollback from the annotation

If the old target was already destroyed and creating the new target fails, `@RefreshScope` does not restore the `r17` ConfigMap contents or guarantee continued serving with the old target.

A recovery workflow can include:

1. Halting further expansion of the rollout/update.
2. Identifying the applied revision and the binding/initialization error.
3. Re-publishing a valid data set, such as a recovery revision using known-good values.
4. Re-triggering the appropriate loading and refresh path.
5. Invoking a method requiring the target to confirm successful initialization.
6. Verifying behavior before continuing to remaining instances.

Do not change only the `revision` label without restoring the actual values.

If preserving the previous known-good configuration when a candidate is invalid is mandatory, design a candidate validation step before switching references, or use a rollout strategy that keeps old healthy Pods. That is a capability of application and deployment design, not a default guarantee of the annotation.

### Deleted keys and default values

Do not use “delete a key and refresh” as a reset command with uniform behavior across every bean type and version. The outcome depends on lower-precedence sources, class defaults, and the loading and rebinding mechanisms in use.

For runtime contracts, explicitly specify values for disabling or resetting. For instance, setting `enabled=false` explicitly is easier to verify than inferring from whether an `enabled` key still exists in one source.

During an update where multiple versions run concurrently, ensure the new data set remains intelligible to readers still using that source. Refresh does not translate configuration schemas for older versions.

## 12. Monitoring health and diagnosing at the right layer

Different pieces of evidence can be collected:

| Evidence | What it confirms | What it does not confirm |
| --- | --- | --- |
| ConfigMap has revision r18 | Cluster stored the desired data | Pod has read r18 |
| Effective value in Environment | Source resolution currently holds that value | Client has adopted that value |
| Properties bean after binding | Bean binding received the data | Consumers discarded old copies |
| Target ID changed | A new target generation was created | Every other bean changed |
| Init/destroy callbacks | Corresponding lifecycle steps ran | No async tasks remain using old resources |
| Controlled business call | Tested component exhibits expected behavior | All Pods applied it simultaneously |

Do not dump the entire `Environment` or objects containing Secrets to gather evidence. Expose only selected non-sensitive fields, as in the example.

If using the refresh-scope health indicator in your project version, check whether it is included in the health group that probes actually call. Do not assume a refresh failure will automatically cause Kubernetes readiness to fail as desired.

Liveness primarily detects processes needing a restart per probe design. Readiness and post-update behavioral checks should be designed to prevent Pods that have not applied valid configuration from receiving traffic.

### Common troubleshooting table

| Symptom | First possibility to check |
| --- | --- |
| ConfigMap changed, yet every value in Pod is still old | No reload path, or Pod uses fixed environment sources |
| Environment is new, properties bean is old | Missing rebind mechanism or unsupported binding style |
| Properties are new, client is still old | Client copied configuration at initialization |
| Target ID changed, yet value stays old | Source not reloaded or overridden by higher-precedence source |
| Callback logs ran again, yet ID unchanged | Likely same-instance rebind, not target replacement |
| Refresh returns success, yet next request fails | Target created lazily and validation/initialization failed |
| Some Pods new, some Pods old | Notifications and application occur per instance |
| Thread/connection count grows after each refresh | Missing cleanup or wrong resource ownership |
| Configuration class refreshed, yet child beans unchanged | Annotation does not cascade from `@Configuration` to every `@Bean` |
| Data changed, yet calculator still returns old number | Consumer holds a copied value or held a snapshot too long |

With multiple replicas, inspect per Pod and applied revision. A single call through a Service or LoadBalancer can hit different instances, so it is insufficient to deduce a single target's lifecycle sequence.

## 13. Choosing refresh or rollout by real lifecycle

Use these questions before allowing a configuration group to change live:

1. Do the property types support the intended update mechanism?
2. Do consumers read via proxy, read snapshots, or keep copies from startup?
3. Are related keys consumed as one consistent bundle?
4. Which resources does an old target own, and what work is affected by closing them?
5. If a new target fails, should the system stop accepting work, keep the old good configuration, or fall back to a rollout?
6. Can you verify the applied revision and behavior per individual Pod?

A display flag or small policy can fit snapshot-based live updates. Changing connection pools, bean structure, or critical startup data is often better suited to a verified rollout.

In Spring integration with Kubernetes, enable only the features that genuinely serve your update path: ConfigMap/Secret to supply data, a watcher when dynamic notification is needed, and beans with matching lifecycles to apply data. `DiscoveryClient`, Spring Cloud LoadBalancer, and health indicators have their own roles; they do not replace designing bean binding and lifecycle.

When evaluating an update, point out three concrete facts: **what `Environment` sees, which target is serving, and which value set the business component actually uses**. That is the basis for explaining why a change took effect or where it stalled in the chain.
