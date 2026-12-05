# Verify the Origin of Properties Present in Environment

## 1. Why Verify After Config Data Loading?

In the `SPRING_CLOUD_KUBERNETES` module, ConfigMaps and Secrets supply configuration to Spring applications running on Kubernetes. Once configuration has entered `Environment`, the practical question is not only whether a property exists, but also which value is effective and which source supplies that value.

For example, operations sets `payment.retries=4` in a ConfigMap, yet the application uses `7`. That alone is not enough to conclude Spring Cloud Kubernetes read the ConfigMap incorrectly. An environment variable, startup argument, or another configuration source may be overriding that key.

This lesson belongs to the **Config Data Loading** chapter and focuses on collecting evidence for a specific key. This verification method also helps distinguish configuration issues from issues with DiscoveryClient, Spring Cloud LoadBalancer, RBAC permissions, Pod health, or Configuration Watcher's update flow.

After this lesson, you will be able to:

- Determine the effective value `Environment` returns for a property.
- Find the `PropertySource` instances supplying that property and identify the winning source.
- Read `origin` metadata when available, while understanding limitations when a source does not provide it.
- Correlate evidence inside the Java process with the Pod, ConfigMap, Secret, and observation timestamp.
- Inspect a single property without dumping the entire configuration or secret values.

The examples use Java 17, Spring Boot 3.2, and Spring Cloud Kubernetes 3.1 as their illustrative scope. Use the release train/BOM compatible with your project's versions; source names and exact output shapes may vary across versions or Kubernetes clients.

## 2. Four Pieces of Information Often Confused

| Information | Question answered | Limitation |
| --- | --- | --- |
| Effective value | What does reading this property currently return? | A right-looking number does not prove it came from the intended source |
| `PropertySource` name | Which Spring source provides a candidate or the winning value? | May be only a composite source or environment variable |
| `origin` metadata | Did the library record the original location of the value? | May not exist; not every source has a line/column |
| Upstream Kubernetes source | Which ConfigMap/Secret, namespace, and Pod are involved? | Must cross-check manifests, identity, and loading time |

`Environment` aggregates sources for property lookup. It is not a copy of a single ConfigMap. For even a simple key, inspect both the lookup result and the ordering of involved sources rather than merely opening `application.yml` in source control.

A useful verification chain is:

```mermaid
flowchart LR
    A[Pick a specific Pod and timestamp] --> B[Read key via Environment]
    B --> C[Identify winning PropertySource]
    C --> D[Read origin if provided]
    D --> E[Trace Kubernetes data path]
    E --> F[Compare with config held by beans]
```

In particular, a marker like `diagnostics.config-revision=cm-r1` only helps identify data associated with that marker. It does not prove every other business key came from the same source: `payment.retries` can still be overridden individually.

## 3. Prepare a Scenario with Clear Comparison Outcomes

### 3.1. Lab Environment Assumptions

Assume a Spring Boot web application named `payment-service`, a practice namespace `config-lab`, and a ServiceAccount permitted to read the required ConfigMap. The application uses the Kubernetes config starter matching the chosen client family. The Actuator part requires adding `spring-boot-starter-actuator`.

Example dependencies using the Kubernetes Java Client:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

These dependencies supplement an existing web application rather than forming a complete build file. Versions are governed by your project's compatible dependency management configuration.

### 3.2. Local Configuration and Import

Place the following settings in application configuration:

```yaml
spring:
  application:
    name: payment-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: payment-runtime
        namespace: config-lab
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false

payment:
  retries: 2
```

Within Spring Cloud Kubernetes 3.1, `"kubernetes:"` requests loading Kubernetes sources; the ConfigMap name is selected by the corresponding configuration property. This example uses only the Config Data path and does not simultaneously enable the bootstrap path. See [Kubernetes PropertySource, 3.1 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

Disabling profile-specific sources in the example keeps the test focused strictly on the designated ConfigMap, even when enabling a diagnostics profile later.

### 3.3. ConfigMap on Kubernetes

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-runtime
  namespace: config-lab
data:
  application.yaml: |-
    payment:
      retries: 4
    diagnostics:
      config-revision: cm-r1
```

Keeping one YAML key holding business configuration makes the test easy to read. In complex ConfigMaps, direct data, profile documents, and multiple sources can all define the same key. Spring Cloud Kubernetes describes those mappings and internal precedence at [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

With this exact data and no extra overrides, the prediction for the baseline startup is `payment.retries=4`. This is an expectation to verify in the running process, not an already-executed result.

### 3.4. Create an Easily Distinguishable Override

In the next test pass, add an environment variable to the application container and create a new Pod via your deployment workflow:

```yaml
# Excerpt in Deployment's spec.template.spec.containers
- name: payment-service
  env:
    - name: PAYMENT_RETRIES
      value: "7"
```

This pass predicts `payment.retries=7`. In Spring Boot's standard configuration order, environment variables have higher precedence than Config Data; imported data also has a defined precedence relation to the document declaring the import. See [Spring Boot 3.2 externalized configuration](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config).

Two distinct numbers, `4` and `7`, help reveal the overriding source. If all sources set the same number `4`, checking only the final value cannot tell them apart.

## 4. Pin the Exact Pod Before Inspecting Configuration

When a Deployment has multiple replicas, Pods may belong to different rollouts. Sending multiple requests through a Service can yield hard-to-compare results if each request hits a different Pod.

In PowerShell, pick one concrete Pod name and use it consistently:

```powershell
kubectl -n config-lab get pods -l app=payment-service -o wide

$podName = 'payment-service-REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n config-lab get pod $podName -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,START:.status.startTime,SA:.spec.serviceAccountName'
kubectl -n config-lab logs $podName -c payment-service --tail=100
```

The first command assumes the Deployment uses label `app=payment-service`; adjust the selector if your label differs. Record namespace, Pod name, UID, container, running image, and evidence collection timestamp. Pod name is a convenient starting point, while UID prevents identity confusion when an object is recreated.

Do not treat `kubectl get configmap` succeeding under an operator account as proof that the application's ServiceAccount also has read permissions. They are two separate identities. Similarly, `Running` status or a passing health check does not describe the origin of individual properties.

## 5. First Approach: Use Actuator to Query One Key

### 5.1. Prepare the Endpoint Within Diagnostic Scope

The additional configuration below is for the practice environment. The management port differs from the application web port and listens only on loopback inside the Pod:

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
  endpoints:
    web:
      exposure:
        include: "health,env"
  endpoint:
    env:
      show-values: never
```

This configuration can be placed in `application-config-diagnostics.yml` and enabled via the `config-diagnostics` profile. If placed in an existing configuration file, merge cleanly into the property tree rather than creating duplicate `management` keys.

Within Spring Boot 3.2, `show-values: never` keeps values masked. HTTP exposure, endpoint access control, and value visibility policy are distinct settings to keep separate. A separate management address applies only when using a management port different from the main server port. See [Actuator: sanitization and management port](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/actuator.html).

If the application has Spring Security or a custom security filter chain, requests must also satisfy the application's authentication/authorization rules. Keep this port off public Services/Ingresses; practitioners connect to the chosen Pod via port-forward under their Kubernetes permissions.

### 5.2. Query Exactly One Property

In the first terminal, keep the port-forward process running:

```powershell
kubectl -n config-lab port-forward pod/$podName 19091:9091
```

In the second terminal:

```powershell
curl.exe --silent --show-error http://127.0.0.1:19091/actuator/env/payment.retries
```

The `GET /actuator/env/{property.name}` endpoint focuses on a single property. Within the documented API, `property.source` identifies the source name of the selected value; `propertySources` lists sources in precedence order, along with property details in each source where present. `origin` is source-dependent information. See [Actuator Environment API](https://docs.spring.io/spring-boot/docs/3.2.12/actuator-api/htmlsingle/#env.retrieving-single-property).

The output below is abbreviated illustrative JSON for the run with the `PAYMENT_RETRIES=7` override. The two source names in `<...>` are descriptive placeholders, not fixed library strings:

```json
{
  "property": {
    "source": "systemEnvironment",
    "value": "******"
  },
  "activeProfiles": ["config-diagnostics"],
  "propertySources": [
    {
      "name": "systemEnvironment",
      "property": {
        "value": "******",
        "origin": "System Environment Property \"PAYMENT_RETRIES\""
      }
    },
    {
      "name": "<payment-runtime ConfigMap source for the client in use>",
      "property": {
        "value": "******"
      }
    },
    {
      "name": "<application.yml source packaged in the application>",
      "property": {
        "value": "******"
      }
    }
  ]
}
```

From this output you can conclude the winning Spring source is `systemEnvironment`. You cannot read the number `7` from `******`; the effective number must be verified through an authorized observation method, such as the diagnostic snippet restricted to a non-sensitive key below.

Seeing the ConfigMap source present behind the environment variable source does not mean the ConfigMap failed to load. Conversely, seeing the ConfigMap source name in `propertySources` without the queried key under it does not prove that key was mapped successfully.

### 5.3. Read `origin` with the Right Degree of Certainty

For file-based configuration, `origin` can describe the resource along with line/column coordinates. For other sources, it may point to an environment variable or not be supplied at all. Do not invent a ConfigMap line number merely because the source originated from YAML.

Distinguish three conclusions:

- "The key has a candidate in the ConfigMap source" relies on the key lookup result in that source.
- "The effective value is supplied by the ConfigMap source" additionally requires proof that source is winning.
- "That candidate came from a specific location inside the resource" requires detailed metadata or matching supplemental verification.

If `origin` is absent, note that limitation. Do not equate missing metadata with a missing value.

## 6. Second Approach: Inspect via Java Without Dumping the Whole Environment

### 6.1. Select Only One Non-Sensitive Key

The configuration snippet below targets `payment.retries` in the practice environment. Place the class in a package scanned by the application or register it via `@Import`. Enable the `config-diagnostics` profile when running diagnostics.

```java
package example.payment;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.context.properties.source.ConfigurationPropertySources;
import org.springframework.boot.origin.Origin;
import org.springframework.boot.origin.OriginLookup;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.CompositePropertySource;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

@Configuration(proxyBeanMethods = false)
@Profile("config-diagnostics")
public class PropertyOriginDiagnostics {

    private static final Logger log =
        LoggerFactory.getLogger(PropertyOriginDiagnostics.class);

    private static final String KEY = "payment.retries";

    @Bean
    ApplicationRunner inspectPaymentRetries(ConfigurableEnvironment environment) {
        return args -> {
            Integer effective = environment.getProperty(KEY, Integer.class);
            log.info("time={} key={} effective={} profiles={}",
                Instant.now(), KEY, effective,
                Arrays.toString(environment.getActiveProfiles()));

            List<PropertySource<?>> sources = new ArrayList<>();
            for (PropertySource<?> source : environment.getPropertySources()) {
                collectSources(source, sources);
            }

            int rank = 0;
            for (PropertySource<?> source : sources) {
                Object raw = source.getProperty(KEY);
                if (raw == null) {
                    continue;
                }
                Origin origin = OriginLookup.getOrigin(source, KEY);
                log.info("candidate={} source={} raw={} origin={}",
                    ++rank, source.getName(), raw,
                    origin == null ? "<not-provided>" : origin.toString());
            }
        };
    }

    private static void collectSources(
            PropertySource<?> source, List<PropertySource<?>> target) {
        if (ConfigurationPropertySources
                .isAttachedConfigurationPropertySource(source)) {
            return;
        }
        if (source instanceof CompositePropertySource composite) {
            for (PropertySource<?> nested : composite.getPropertySources()) {
                collectSources(nested, target);
            }
        } else {
            target.add(source);
        }
    }
}
```

The `getProperty(KEY, Integer.class)` call passes no default value. Consequently, if the key is absent, the snippet does not turn a fallback into "loaded configuration." If the data cannot convert to an integer, investigate the type conversion error rather than assuming it is a valid number.

The `candidate` lines preserve traversal order of sources returning a value for the queried key. The `raw` field shows the value at that source; `effective` is the result of lookup/type conversion through `Environment`. The code only reads data; it neither reorders nor adds `PropertySource` instances.

`ConfigurableEnvironment.getPropertySources()` provides access to the environment's source collection. Refer to the [ConfigurableEnvironment API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/core/env/ConfigurableEnvironment.html).

### 6.2. Why Handle Composite Sources and Binding-Support Sources?

A `CompositePropertySource` contains child sources. Printing only the outer source name may stop at a group name instead of pointing to the child source holding the property. `collectSources` descends into child sources while preserving traversal order; see [CompositePropertySource API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/core/env/CompositePropertySource.html).

Spring Boot also attaches a configuration-property support source to `Environment`. It is an adapter for lookup and binding, not a new ConfigMap. The code uses `isAttachedConfigurationPropertySource` to avoid reporting that adapter as an independent data source; see [ConfigurationPropertySources API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/context/properties/source/ConfigurationPropertySources.html).

Do not use the string name of an adapter class to conclude business provenance. When encountering other wrappers or custom sources, understand how they delegate lookups; this snippet is not an analyzer for every `PropertySource` implementation that may exist.

### 6.3. Why Can `OriginLookup` Return `null`?

`OriginLookup` is an optional capability of a source. The static call `OriginLookup.getOrigin(source, key)` may return `null` when a source does not support or cannot determine an origin; it does not promise every source retains location info. See [OriginLookup API](https://docs.spring.io/spring-boot/docs/3.2.12/api/org/springframework/boot/origin/OriginLookup.html).

Therefore, `raw=4` paired with `origin=<not-provided>` is a valid observation. You can still use source name, key, and observed data for correlation, without inventing line/column numbers or resource versions the program did not supply.

### 6.4. Interpret the Output of the Override Run

Illustrative log, with timestamps omitted and descriptive placeholders for client-dependent source names:

```text
key=payment.retries effective=7 profiles=[config-diagnostics]
candidate=1 source=systemEnvironment raw=7 origin=System Environment Property "PAYMENT_RETRIES"
candidate=2 source=<ConfigMap source> raw=4 origin=<not-provided>
candidate=3 source=<application.yml source> raw=2 origin=<file location if available>
```

Conclusions for this practice dataset:

1. The key exists in the environment because a fallback-free read returned `7`.
2. The ConfigMap does supply a candidate `4`, so do not try to fix this by re-adding the import.
3. The environment variable supplies a higher-precedence candidate; Actuator confirms `systemEnvironment` wins.
4. The local value `2` still exists in one source, but is not the selected value.

This code diagnoses at the moment `ApplicationRunner` executes. It does not re-run automatically whenever Configuration Watcher emits an event, and it will not run if the application fails before the runner phase. For early startup failures, use the root error and binding info already in logs to investigate.

## 7. Canonical Keys, Environment Variables, and Placeholder Values

### 7.1. Query the Same Key at Every Step

In the example, the canonical key used in Spring is `payment.retries`, while the environment variable is `PAYMENT_RETRIES`. `System.getenv("payment.retries")` is not a substitute for `environment.getProperty("payment.retries")`: it merely asks the OS environment for the literal name passed in.

Spring supports mapping environment variable names via `SystemEnvironmentPropertySource`, including uppercase and underscore variants. Thus a source can return a candidate for `payment.retries` even though the actual variable name is `PAYMENT_RETRIES`. See [SystemEnvironmentPropertySource API](https://docs.spring.io/spring-framework/docs/6.1.15/javadoc-api/org/springframework/core/env/SystemEnvironmentPropertySource.html).

Do not require raw names across all sources to be identical and then conclude a source "lacks the key." When inspecting configuration objects with complex binding, also consider Spring Boot's naming rules and binding mechanisms.

### 7.2. Raw Values Differ from Resolved Values

Consider an alternative local configuration for a test:

```yaml
payment:
  retries: ${PAYMENT_RETRY_OVERRIDE:2}
```

If this source wins, the raw value may be a placeholder expression, whereas reading via `Environment` returns the number after placeholder resolution and type conversion. In that case, trace both the `payment.retries` key and the `PAYMENT_RETRY_OVERRIDE` input.

The origin of the expression does not by itself describe the full chain of inputs used to compute the final value. Expand lookups only to inputs authorized for inspection; never turn diagnosing one key into printing the entire environment.

Another trap is calling:

```java
Integer retries = environment.getProperty("payment.retries", Integer.class, 2);
```

The `2` may be the call's fallback. It does not prove `payment.retries=2` exists in any source. Similarly, defaults in `@Value` expressions or inside configuration objects must be distinguished from data actually present in `Environment`.

## 8. Trace Back from Spring Sources to the Kubernetes Data Path

### 8.1. Reading via Spring Cloud Kubernetes API Integration

With the loading path in Section 3, the application knows the name `payment-runtime` and namespace `config-lab` up front, and the client reads the ConfigMap and creates a property source. Evidence should include the source name seen in Spring, the key, ConfigMap data, and when the application loaded it.

You can inspect the object's metadata to record the current observation:

```powershell
kubectl -n config-lab get configmap payment-runtime -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,RV:.metadata.resourceVersion'
```

`resourceVersion` here is metadata of the object read when running the command. It does not by itself prove the Java process loaded that exact version. If the library does not include this info in the source or logs, explicitly note the lack of version-correlation evidence; you can design a non-sensitive version marker into your deployment workflow.

If the expected source does not appear, go back and inspect starter, import, source enablement flags, name, namespace, ServiceAccount, and API errors. If the source is present with the key yet overridden, focus investigation on higher-precedence sources.

### 8.2. ConfigMap Injected into Environment Variables

Another path uses Kubernetes to place values into the container environment. Example standalone ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payment-overrides
  namespace: config-lab
data:
  retries: "7"
```

Corresponding container snippet, replacing the literal environment variable in the earlier test pass:

```yaml
- name: payment-service
  env:
    - name: PAYMENT_RETRIES
      valueFrom:
        configMapKeyRef:
          name: payment-overrides
          key: retries
```

From Spring's side, the direct source remains `systemEnvironment`. To find the upstream ConfigMap, inspect `env[].valueFrom.configMapKeyRef` on the exact container in the exact Pod. If using `envFrom`, check the referenced source list and resulting variable naming. Kubernetes documents ways to pass ConfigMaps into containers at [Configure a Pod to Use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/).

The `configMapKeyRef` path does not require the Java application to call the Kubernetes API itself to fetch that value. Therefore, the absence of a `PropertySource` named after the ConfigMap does not prove the data did not originate from a ConfigMap at the Kubernetes layer.

Also do not treat an `application.yaml` value inside a ConfigMap injected via `envFrom` as equivalent to Spring Cloud Kubernetes parsing that YAML document. The two loading pipelines have different data contracts.

### 8.3. Secrets and Mounted Files

If a Secret passes through `secretKeyRef`, the direct source Spring sees may still be environment variables. If a Secret is mounted as files and loaded via `file:` or `configtree:`, direct evidence relates to the file source. If Spring Cloud Kubernetes reads Secrets via API, that is a separate path with its own settings and RBAC.

In the Spring Cloud Kubernetes 3.1 branch, enabling Secret sources and enabling reading Secrets via the API are two decisions to distinguish; the API is not enabled by default. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/secrets-propertysource.html).

For secret keys, prefer verifying existence, source name, access path, and publishable validation outcomes. Never copy Secret values, decoded text, or secret fingerprints into reports merely to prove provenance. A fingerprint is also not complete proof of which resource supplied the value.

## 9. A Value in Environment Is Not Necessarily What the Bean Uses

A property can be read at different times and through different mechanisms:

| Usage style | What to verify |
| --- | --- |
| Direct read `environment.getProperty(...)` | Result of reading at the observation timestamp |
| Injected via `@Value` | Value injected into the bean and that bean's lifecycle |
| Bound via `@ConfigurationProperties` | Binding inputs, data types, and the bound object |
| Copied to a custom field or cache | Copy timing and the application's update mechanism |

If the `configprops` endpoint is permitted for diagnostics, you can query the relevant prefix, such as `GET /actuator/configprops/payment`. Output describes `@ConfigurationProperties` beans; the `inputs` section can help cross-check values and origins used during binding. It is not a list of every bean using `@Value`. Maintain corresponding data masking and access-control policies.

For example, discovering Environment returns `7` while a business object still holds `4` points to questions about binding timing, refresh, or caching. Changing `PropertySource` ordering at that point may not address the root cause and can introduce new discrepancies.

For objects containing lists/maps or multiple properties, do not use a single key to assert the provenance of the whole object. The diagnostic scope in this lesson is a single integer property.

## 10. Place Evidence at the Exact Update Timestamp

Consider three observations:

```text
T0: Pod starts and loads payment.retries=4
T1: ConfigMap in the cluster is edited to payment.retries=5
T2: Operator reads Environment of the old Pod
```

If at T2 the Pod still returns `4`, you cannot conclude source selection was wrong. Check whether new data has entered the process and whether an overriding source is winning.

Configuration Watcher can notify changes via HTTP refresh or Spring Cloud Bus depending on deployment configuration. Kubernetes object changes, refresh notifications, in-process source updates, and a bean's ability to accept new configuration are separate links to verify independently. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/spring-cloud-kubernetes-configuration-watcher.html).

In tests covering only initial loading, creating a new Pod is an easy-to-control baseline. When testing refresh, keep the same Pod under observation, record timestamps, and compare sources/values before and after. If `PAYMENT_RETRIES=7` remains present, the ConfigMap may have updated successfully yet the key's effective value remains `7`.

## 11. Investigation Workflow Based on Observed Evidence

| Observed evidence | Appropriate finding | Next step |
| --- | --- | --- |
| Environment returns no value, fallback-free call | Key not found under that lookup | Check canonical name, profile, mappings, and expected sources |
| Key exists in ConfigMap source, another source wins | Candidate loaded, but overridden | Investigate env vars, arguments, or higher-precedence sources |
| Value and source name present, no `origin` | Detailed metadata not supplied | Use available source evidence; do not invent line/column |
| Origin is `PAYMENT_RETRIES`, Pod uses `configMapKeyRef` | Spring reads from env; Kubernetes has upstream source | Inspect reference on the exact container/Pod |
| ConfigMap currently `5`, process still `4` | Two observations may belong to different load times | Verify startup time or the entire refresh flow |
| Environment updated, bean still holds old value | Reader source and consumer object out of sync | Investigate binding, lifecycle, and caching |
| Endpoint returns `401` or `403` | Observation path lacks appropriate permissions | Check auth/authz; draw no conclusions about the property yet |
| Endpoint returns `404` | Check path, port, and endpoint exposure | Confirm endpoint availability before interpreting data |
| Only `******` visible | Data is masked on display | Use metadata and permitted scoped checks |

Do not modify RBAC just because a value differs from expectations if the ConfigMap candidate is already in the environment. Do not add DiscoveryClient or Spring Cloud LoadBalancer to resolve a configuration conflict. Every action should align with evidence of the link that actually failed.

## 12. Exercise and Verifiable Conclusion Template

Run the following passes in the lab environment, keeping one main change per pass:

| Pass | Condition | What to prove |
| --- | --- | --- |
| A | Local is `2`, ConfigMap is `4`, no override | Effective value is `4` and winning source relates to the selected ConfigMap |
| B | Add `PAYMENT_RETRIES=7`, create a new Pod | Effective value is `7`, winning source is env; ConfigMap still has candidate `4` |
| C | Both sources set `4` | Final value alone cannot distinguish them; winning source name is required |
| D | Remove override; edit ConfigMap data then compare old Pod vs. new Pod | Evidence tied to exact Pod and load timestamp |
| E | Pass `7` via `configMapKeyRef` instead of literal | Direct source is env; upstream Kubernetes source must be traced from the reference |

At the end of pass B, a clear conclusion can be written as:

> At the observation timestamp, inside the recorded Pod and container, `payment.retries` read via Environment returned `7`. Actuator reported the selected source as `systemEnvironment`; origin pointed to the `PAYMENT_RETRIES` variable. The ConfigMap source still held candidate `4` but did not win. There is no proof that a previously bound bean also uses `7` without checking it separately.

This conclusion template describes what was observed and the limits of the evidence. When applying to a real system, include Pod UID, image version, timestamp, actual source names, and verifiable resource metadata; keep secret values out of report contents.