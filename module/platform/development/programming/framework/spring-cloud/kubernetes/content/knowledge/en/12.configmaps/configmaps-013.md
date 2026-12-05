# Verifying Values Loaded into @ConfigurationProperties

## 1. What needs to be proven after reading a ConfigMap?

In the `SPRING_CLOUD_KUBERNETES` module, ConfigMaps bring external configuration into a Spring application running on Kubernetes. Yet seeing the ConfigMap in the cluster, seeing a source-loading log line, or reading a property from `Environment` is still not enough to prove that the `@ConfigurationProperties` object used by business logic received the right data.

A useful verification must answer three questions:

- Is the configuration bean registered and bound by Spring?
- Are the post-conversion values, including nested structures and lists, as expected?
- Do those values match the source, Pod, and point in time under inspection?

This lesson belongs to the **ConfigMap** chapter and focuses on initial loading and binding at application startup. The examples use Java 17, Spring Boot 3.2, and Spring Cloud Kubernetes 3.1 as the illustrative scope; projects require a compatible release train/BOM. The outputs below are expected results for the practice exercise, not proof that the learner's cluster executed the tests.

Across the broader module, configuration verification must be kept distinct from DiscoveryClient, Spring Cloud LoadBalancer, Pod health, and Configuration Watcher. Each feature handles a different part of deployment; adding an unrelated starter will not fix a property-binding error.

## 2. From ConfigMap to business object

```mermaid
flowchart TD
    A[ConfigMap in the right namespace] --> B[Spring Cloud Kubernetes reads source]
    B --> C[Properties join Environment]
    C --> D[Spring Boot Binder looks up keys by prefix]
    D --> E[Type conversion and configuration object creation]
    E --> F[Validation of configuration bean]
    F --> G[Bean injected into consumer]
    G --> H[Compare actual values against expectations]
```

This is a conceptual diagram. When investigating, identify which link already has evidence rather than treating every symptom as a ConfigMap reading failure.

| Observation | What it proves | What it does not yet prove |
| --- | --- | --- |
| `kubectl get configmap` finds the object | Resource exists for the account running the command | The Pod's ServiceAccount read it |
| `Environment` returns `checkout.limit` | An effective value exists under that lookup | The business bean was bound from that value |
| Spring injects the configuration bean | A matching bean exists in the context | Every field is right, not a default or overriding source |
| Validation passes | All declared constraints are satisfied | The data matches the exact intended deployment configuration |
| Bean values match expectations and source was cross-checked | Evidence exists for this specific check | The bean will automatically receive all future changes |

Spring Boot Binder binds configuration sources into typed objects. That is a different responsibility from the Kubernetes client fetching data from the API; see [Binder API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/bind/Binder.html).

## 3. Preparing verifiable data

### 3.1. Dependencies needed for the example

The example is a Spring Boot web application that already includes `spring-boot-starter-web`. Add the following dependencies, with versions determined by your project's compatible dependency management configuration:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

The validation starter supplies the infrastructure required for the constraints in this lesson. Actuator serves as an auxiliary inspection mechanism, not a substitute for reading the actual bean.

The example selects Kubernetes Java Client. If your project chooses Fabric8, replace the config starter with `spring-cloud-starter-kubernetes-fabric8-config`; do not mix the two client families. See the [Spring Cloud Kubernetes starters catalog](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/getting-started.html).

### 3.2. ConfigMap for the practice environment

The `config-lab` namespace already exists. Create or deploy the following ConfigMap using your practice environment's workflow:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-runtime
  namespace: config-lab
data:
  application.yaml: |-
    checkout:
      revision: cm-checkout-v1
      currency: VND
      limit: 40
      timeout: 2500ms
      retry:
        enabled: false
        attempts: 3
      channels:
        - CARD
        - BANK
```

Values are chosen to be easily recognizable:

- `limit: 40` differs from common fallback values such as `0` or `10`.
- `timeout: 2500ms` lets you verify both the unit and conversion to `Duration`.
- `enabled: false` is a valid value that must be distinguished from a missing field.
- Two `channels` elements let you check list length and element ordering.
- `revision` is a non-sensitive marker for the practice dataset.

A marker does not prove the origin of every other field. An external source can still override `checkout.limit` alone while leaving `checkout.revision` untouched.

Spring Cloud Kubernetes supports representing configuration from ConfigMaps, including YAML documents inside `data`. Name selection, namespace selection, and data mapping are described at [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

### 3.3. Selecting the source before binding

Application-packaged `application.yml` configuration:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: checkout-runtime
        namespace: config-lab
        includeProfileSpecificSources: false
        fail-fast: true
      secrets:
        enabled: false
```

In the baseline run, do not copy `checkout.*` values into local configuration and do not supply overrides from environment variables or process arguments. This helps catch an unloaded external source instead of silently falling back to an identical set of values bundled inside the JAR.

Within Spring Cloud Kubernetes 3.1 scope, use `"kubernetes:"` to import the source and the corresponding properties to select the ConfigMap. Do not simultaneously enable the bootstrap path. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

The Pod's ServiceAccount needs permission to read ConfigMaps in `config-lab`. Permissions of the account running `kubectl` and permissions of the application are two separate conditions.

## 4. Declaring a verifiable configuration type

Create the `CheckoutProperties` type in the illustrative application:

```java
package example.checkout;

import java.time.Duration;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout", ignoreUnknownFields = false)
public record CheckoutProperties(
    @NotBlank String revision,
    @NotBlank String currency,
    @NotNull @Min(1) @Max(1000) Integer limit,
    @NotNull Duration timeout,
    @NotNull @Valid Retry retry,
    @NotEmpty List<@NotBlank String> channels
) {
    public record Retry(
        @NotNull Boolean enabled,
        @NotNull @Min(1) @Max(5) Integer attempts
    ) {
    }
}
```

### 4.1. Prefix identifies the property group

`prefix = "checkout"` binds the configuration type to the `checkout.*` group. Record components like `limit` and `retry` correspond to property paths, independent of the `checkout-runtime` resource name.

If the system adds a source prefix turning the key into `service.checkout.limit`, a bean still binding the `checkout` prefix will not automatically look under `service.checkout`. When diagnosing, compare full post-source key names against the bean's prefix.

### 4.2. Do not let type defaults mask missing fields

`Integer` and `Boolean` are paired with `@NotNull` to detect unprovided fields. With primitive types, `0` or `false` can appear as Java defaults and make observation ambiguous.

`@Min` validates numeric bounds, while `@NotNull` validates presence. The `@Min` constraint on its own considers `null` valid, so it does not substitute for requiring data to be present. See [Jakarta Validation: Min](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/Min.html).

In the example, `retry.enabled=false` is allowed; what is rejected is a missing value. Do not turn every boolean flag into a requirement to equal `true` just to check whether a source loaded.

### 4.3. Checking nested objects and list elements

`@NotNull` on `retry` requires the configuration group to exist. `@Valid` instructs cascading into the nested object to validate `enabled` and `attempts`; see [Jakarta Validation: cascading with Valid](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/Valid.html).

`@NotEmpty` requires `channels` to be non-empty; the constraint on the element type requires each string to be non-blank. Verification in the later section also checks specific content and order, because a non-empty list does not guarantee it holds the exact expected channels.

### 4.4. Controlling unknown keys and wrongly typed data

The example sets `ignoreUnknownFields = false` so extra keys or typos within the configuration scope are caught instead of silently ignored. This policy works when the `checkout` group belongs solely to the configuration type above; when multiple consumers share a prefix, design the scope before enabling strictness.

Per the API, `ignoreUnknownFields` defaults to `true`, while `ignoreInvalidFields` defaults to `false`. Unknown keys and values that cannot be converted to the target type are two different kinds of errors. See [ConfigurationProperties API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/ConfigurationProperties.html).

`@NotNull` on `Duration` only requires a value to be present. It does not automatically enforce that timeout is positive or below a business threshold; add an appropriate validator if that is part of the application's contract.

## 5. Registering the bean and injecting the right object

The illustrative application registers the configuration type with `@EnableConfigurationProperties`:

```java
package example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(CheckoutProperties.class)
public class CheckoutApplication {

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

This is direct registration of the types to process; see [EnableConfigurationProperties API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/EnableConfigurationProperties.html).

You may choose `@ConfigurationPropertiesScan` depending on application structure instead of direct registration. In the example, use one consistent approach and inject the context-managed bean.

For a record with a suitable constructor in Spring Boot 3.2, there is no need to add `@ConstructorBinding` just to enable constructor binding. Refer to [Spring Boot constructor binding](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config.typesafe-configuration-properties.constructor-binding).

The following approaches do not prove the application bean was bound:

- Manually calling `new CheckoutProperties(...)` with desired constants.
- Inspecting only values returned by `System.getenv(...)`.
- Binding a fresh object via the Binder API and treating it as the bean held by consumers.
- Looking only at IDE property hints or metadata.

If the application uses a mutable JavaBean instead of a record, verify registration, constructors, and accessors involved in binding. Having right data types on paper does not substitute for observing the constructed bean.

## 6. Comparing the bean against independent expectations

### 6.1. A check enabled only in a practice profile

Place the following class in a package scanned by the application. It activates only when the `binding-lab` profile is enabled:

```java
package example.checkout;

import java.time.Duration;
import java.util.List;
import java.util.Objects;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.ConfigurableEnvironment;

@Configuration(proxyBeanMethods = false)
@Profile("binding-lab")
public class BindingLabVerification {

    private static final Logger log =
        LoggerFactory.getLogger(BindingLabVerification.class);

    @Bean
    ApplicationRunner verifyCheckoutBinding(
            CheckoutProperties properties,
            ConfigurableEnvironment environment) {
        return args -> {
            require("checkout.revision",
                Objects.equals(properties.revision(), "cm-checkout-v1"));
            require("checkout.currency",
                Objects.equals(properties.currency(), "VND"));
            require("checkout.limit",
                Objects.equals(properties.limit(), 40));
            require("checkout.timeout",
                Duration.ofMillis(2500).equals(properties.timeout()));
            require("checkout.retry.enabled",
                Boolean.FALSE.equals(properties.retry().enabled()));
            require("checkout.retry.attempts",
                Objects.equals(properties.retry().attempts(), 3));
            require("checkout.channels",
                Objects.equals(properties.channels(), List.of("CARD", "BANK")));

            require("checkout.limit between bean and Environment",
                Objects.equals(properties.limit(),
                    environment.getProperty("checkout.limit", Integer.class)));

            log.info(
                "BINDING_LAB_PASS revision={} currency={} limit={} "
                    + "timeout={} retryEnabled={} attempts={} channels={}",
                properties.revision(), properties.currency(), properties.limit(),
                properties.timeout(), properties.retry().enabled(),
                properties.retry().attempts(), properties.channels()
            );
        };
    }

    private static void require(String property, boolean matches) {
        if (!matches) {
            throw new IllegalStateException(
                "Binding lab mismatch: " + property
            );
        }
    }
}
```

Enable the profile through the practice environment's launch configuration, such as a container environment variable:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: binding-lab
```

This is a container snippet, not a complete Deployment manifest. The application still requires an image, ServiceAccount, and appropriate deployment settings.

### 6.2. Why compare in two directions?

The check uses two comparisons serving different purposes:

1. **Bean against the test run's expectations:** catches wrong values even when they are valid by type and constraints.
2. **Bean against Environment in the same check:** catches discrepancies in the configuration-reading path when there are no concurrent updates during the test.

If you only compare the bean against Environment, both can hold the same wrong value from an override. If you only check the number `40` without checking sources, the application might have pulled that exact number from a local copy. Thus, combine bean verification with source evidence when the goal is confirming a specific ConfigMap.

Test expectations are defined independently of the actual bean. Do not construct expected values by reading the bean itself and comparing it against itself.

### 6.3. Expected output

With the baseline dataset, illustrative log output:

```text
BINDING_LAB_PASS revision=cm-checkout-v1 currency=VND limit=40 timeout=PT2.5S retryEnabled=false attempts=3 channels=[CARD, BANK]
```

`2500ms` in the ConfigMap becomes a `Duration` equivalent to `PT2.5S`. Compare `Duration` objects or normalized units rather than requiring the raw config string to match the object's `toString()`.

The constants in the check are for the practice dataset. Do not keep this profile active in production if real configuration policy permits other values. Business validation and matching a practice fixture are two separate responsibilities.

The PASS line is printed after the runner's checks. It does not prove dependent systems are ready, all other runners have finished, or the Pod meets all readiness criteria.

## 7. Using Actuator to cross-check the bean and binding inputs

### 7.1. Enabling observation within administrative scope

You can add the following configuration to `application-binding-lab.yml`. The dedicated management port listens only on loopback inside the Pod:

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
  endpoints:
    web:
      exposure:
        include: "health,env,configprops"
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

Keep the application's authentication/authorization policies if present; do not expose diagnostic endpoints through a public Service or Ingress. Exposing an endpoint, permitting access, and viewing unmasked values are separate decisions. Refer to [Actuator: endpoints and sanitization](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/actuator.html).

With `show-values: never`, the string `******` indicates a masked value, not configuration literally bound to six asterisks. The Java verification above prints only the non-sensitive fields of the example.

### 7.2. Querying the right prefix and key

After selecting the actual Pod name, keep port-forward running in one terminal:

```powershell
$podName = 'checkout-service-REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n config-lab port-forward pod/$podName 19091:9091
```

In another terminal:

```powershell
curl.exe --silent --show-error http://127.0.0.1:19091/actuator/configprops/checkout
curl.exe --silent --show-error http://127.0.0.1:19091/actuator/env/checkout.limit
```

For `configprops`, inspect the bean with prefix `checkout`, its `properties` section, and its `inputs` section showing binding values/origins when available. For `env`, inspect the winning source for `checkout.limit`. The API describes this structure at [Spring Boot Actuator Web API](https://docs.spring.io/spring-boot/docs/3.2.12/actuator-api/htmlsingle/#configprops).

Do not write tooling that depends on a guessed bean ID string. Identify the actual context, prefix, and bean type; an application can have multiple contexts or multiple related beans.

### 7.3. Understanding limits of the evidence

`origin` metadata may not exist for a given source. Do not fabricate line/column numbers or a ConfigMap `resourceVersion` if the output does not provide them.

The `configprops` endpoint is not an inventory of every `@Value` injection site, every business cache, or every manually instantiated object. When suspecting a consumer retains an old copy, inspect that consumer itself.

If the application fails binding before completing startup, the endpoint may not yet be available. In that case, use the root error logs and container status; do not wait on an endpoint that cannot start to prove an error occurred.

## 8. Negative tests to verify the strength of the check

Always restore the baseline dataset before moving to the next scenario. The runs below evaluate a fresh startup; do not assume a record bean will be rebound when editing a ConfigMap.

| Intentional change | Layer that should detect it | Expected outcome |
| --- | --- | --- |
| Change `checkout.limit` from `40` to `many` | Type conversion | Cannot convert to `Integer`; application fails startup |
| Change `checkout.limit` to `0` | Validation | Violates minimum bound |
| Delete `checkout.limit` alone, no fallback source | Mandatory data check | `@NotNull` catches missing field |
| Delete `checkout.retry.enabled`, keep `attempts` | Nested validation | Detects missing Boolean value rather than treating it as valid `false` |
| Set `checkout.retry.attempts=0` | Nested validation | Violates `@Min(1)` on retry group |
| Replace a `channels` element with a blank string | Element validation | Element constraint on list fails |
| Add `checkout.limti=40` while keeping the valid key | Unbound key | `ignoreUnknownFields=false` policy catches extra key |
| Change `checkout.limit` to `60` | Comparison against fixture | Validation can still pass, yet practice runner reports mismatch |
| Keep baseline data, add `CHECKOUT_LIMIT=60` to container | Overriding source | Both bean and Environment can see `60`; runner still detects expectation mismatch |

Distinguish error messages by key, value, and root cause. Exception names, path formatting, and log lines can vary across versions; do not rely verbatim on the entire stack trace.

For example, `limit: many` and `limit: 0` are both rejected, but at two different layers. Meanwhile, `60` passes constraints yet fails the fixture. These three outcomes demonstrate that "binding succeeds," "business-valid," and "exact intended deployment data" are three separate conditions to evaluate.

If a test that should fail allows the application to start, check overriding sources or defaults before concluding validation is broken. Removing a key from one ConfigMap does not necessarily remove that property from the entire Environment.

## 9. Causes of false-positive results

### 9.1. Fallback value matches the value under test

A field with a built-in default of `40` can still show `40` when the ConfigMap fails to load. Likewise, `@DefaultValue`, initializers inside a JavaBean, local profiles, or process arguments can supply fallback data.

In an external-source verification run, use a distinct value and try removing a mandatory property. In real systems, intentional defaults can remain, but document which test proves the external source participated.

### 9.2. Checking only the marker

`revision=cm-checkout-v1` shows the marker was observed on the bean. It is not enough to conclude `limit`, `timeout`, and `channels` all came from the same source. Verify each critical field, especially when multiple ConfigMaps or environment variables exist.

### 9.3. Manually instantiating an object instead of checking the injected bean

A test instantiating a record via its constructor only tests data that the test itself passed in. It does not exercise the application's Kubernetes reading, source selection, and binding paths.

If using the Binder API for isolated exploration, treat it as a Binder test against selected inputs. Do not assume all handlers, validation, and managed bean lifecycles behave identically to automatic binding.

### 9.4. Checking one Pod and concluding for the whole Deployment

During a rollout, Pods can run different images or startup configurations. Pick one Pod, record its UID and container, verify full evidence, and only then expand checks to other replicas.

To verify an entire Deployment, collect results per instance and distinguish new Pods from Pods of an old ReplicaSet. A request sent through a Service does not automatically pin down which instance is being inspected.

## 10. Units, structures, and valid values must be read accurately

### 10.1. Checking Duration units

The example uses `2500ms` so the unit is explicit. Spring Boot supports suffixed and ISO-8601 durations; a unitless number defaults to milliseconds unless `@DurationUnit` specifies otherwise. See [Spring Boot: Converting Durations](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config.typesafe-configuration-properties.conversion.durations).

If the application receives `Duration.ofMillis(2500)`, that is 2.5 seconds, not 2,500 seconds. When verifying, compare units and target types, not just the numeric digits appearing in YAML.

### 10.2. Checking nested objects

Having `checkout.retry.attempts` in Environment does not prove the retry group inside the bean was constructed and validated properly. Check the `retry` object, `enabled`, and `attempts` via the injected bean.

In the example, `@NotNull` on the parent group and `@Valid` serve different checks. When switching to a JavaBean with a pre-initialized nested object, defaults and binding behavior must also be re-evaluated.

### 10.3. Checking lists after binding

Comparing `channels` as a complete list catches missing, extra, or misordered elements. Do not use a single flat indexed key to infer the entire bound object.

When multiple sources configure a list, review Spring Boot's binding rules; a list does not automatically become the union of all elements from all sources. This practice exercise keeps one business source to minimize variables during the baseline run.

## 11. Verifying initial load and verifying updates are two different checks

The record in this example suits verifying immutable configuration created at application startup. Do not assume editing a ConfigMap and triggering a refresh event will update an injected record.

Spring Cloud Commons 4.1 documentation notes that records annotated with `@ConfigurationProperties` are not refreshed. See [Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.1/spring-cloud-commons/application-context-services.html). Within the scope of this example, use a new process/Pod to verify a new set of values.

Configuration Watcher can emit change notifications via HTTP refresh or Spring Cloud Bus depending on deployment configuration. Those notifications do not guarantee a specific bean type or consumer updates as desired; see [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/spring-cloud-kubernetes-configuration-watcher.html).

If a system needs in-place updates, design appropriate configuration types and consumer lifecycles and verify separately:

1. Did the Kubernetes data change?
2. Did the process load the new data into its property sources?
3. By what mechanism is the configuration bean updated or recreated?
4. Is the consumer using the new value or a copy retained earlier?
5. How is invalid post-update data handled?

Do not use the PASS line from initial startup as evidence for the entire subsequent update chain. Startup validation also does not automatically establish a transactional mechanism preserving the last known good configuration across all refresh scenarios.

## 12. Collecting evidence and isolating failures

### 12.1. Recording the instance under inspection

Illustrative observation commands in PowerShell:

```powershell
kubectl -n config-lab get configmap checkout-runtime
kubectl -n config-lab get pods -l app=checkout-service -o wide

$podName = 'checkout-service-REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n config-lab get pod $podName -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,IMAGE:.spec.containers[*].image'
kubectl -n config-lab logs $podName -c checkout-service --tail=200
```

The `app=checkout-service` selector and container name must match the practice Deployment. If the container restarted, you may need to check the prior instance's logs with `--previous` while Kubernetes still retains them.

Recording ConfigMap metadata at observation time helps investigation, yet the current resource version alone does not prove the bean loaded that exact version. Also cross-check startup timestamp, markers, and the process's input sources.

### 12.2. Quick troubleshooting table

| Symptom | Useful checkpoints |
| --- | --- |
| Cannot inject `CheckoutProperties` | Registration method, package scanning, and active context |
| Source has keys, yet bean is missing fields or gets defaults | Prefix, source prefixing, bean construction, property structure |
| Type conversion failure reported | Raw data, Java type, and conversion units |
| Bean exists, yet data exceeds bounds | Validation provider, `@Validated`, corresponding constraints |
| Error occurs only in `retry` group | `@Valid`, `@NotNull` on parent group, and child fields |
| Validation passes, yet runner reports mismatch | Fixture expectations, overriding sources, or changed deployment data |
| Endpoint shows only `******` | Sanitization policy; do not conclude that is the actual value |
| ConfigMap changed, old record keeps previous values | Distinguish initial load from refresh; inspect Pod and bean lifecycle |
| Pod Running, yet no binding evidence | Logs, probe output, and actual bean; Pod status alone is insufficient |

### 12.3. Completion criteria for the practice run

A baseline verification run has sufficient evidence when it identifies the Spring-managed bean, the post-conversion values of every critical field, validation results, and the relationship to the selected configuration source. At the same time, negative tests must fail at their expected layer, and valid-but-off-fixture values must be caught by comparison checks.

Reports should be tied to namespace, Pod UID, image, and timestamp, explicitly stating which fields were checked and the scope limitations of the conclusion. For Secrets or sensitive data in real workloads, use permitted existence evidence, metadata, and check results; do not dump entire beans or Environment just to confirm binding.
