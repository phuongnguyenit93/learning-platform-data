# Merging Multiple Sources and Handling Duplicate Keys

## 1. When an application needs multiple ConfigMaps

A Spring application running on Kubernetes often uses configuration managed by multiple teams: platform defaults, service-specific parameters, and deployment environment adjustments. If the entire shared configuration is copied into each service's ConfigMap, those copies easily drift out of sync. If all sources are loaded without defining an order, a small change can cause a critical key to receive an unexpected value.

In the `SPRING_CLOUD_KUBERNETES` module, this lesson belongs to the **ConfigMap** chapter and focuses on bringing multiple sources into the same Spring configuration. The goal is to clearly determine which keys are inherited, which keys are intentionally overridden, and which keys must be separated by a prefix.

The running example is `orders-service`, using two ConfigMaps:

- `platform-defaults`: shared configuration managed by the platform team.
- `orders-overrides`: adjustments for the orders service.

The examples use Spring Boot 3.2 and Spring Cloud Kubernetes 3.1 to bound the illustrative syntax and behavior scope. When applying this, use a release train/BOM compatible with your project's Spring Boot version and consult the documentation for that exact library branch. The results in this lesson are expectations for the practice dataset and must be verified in a running application.

## 2. Merging at the application configuration layer

Merging sources does not mean creating a new Kubernetes ConfigMap or modifying data in the original objects. The application reads the sources, represents them as properties, and feeds them into Spring's lookup mechanism.

Two cases must be distinguished:

| Intent | Suitable organization | Example |
| --- | --- | --- |
| Later source adjusts earlier source | Same property namespace, defined ordering | Service overrides `checkout.retries` from shared configuration |
| Two configuration sets must coexist independently | Different prefixes | Keep both `shared.checkout.retries` and `service.checkout.retries` |

In the override case, a key can appear in multiple sources, and lookup retrieves the value from the higher-priority source. Non-overlapping keys can still contribute together to the effective configuration.

In the independent case, prefixes change the full property names. Once separated by prefixes, the two keys no longer compete in the same lookup.

```mermaid
flowchart TD
    A[platform-defaults] --> C[Read and normalize each source]
    B[orders-overrides] --> C
    C --> D{Relationship between the two datasets}
    D -->|Same key and override allowed| E[Apply source precedence]
    D -->|Must stay independent| F[Add distinct prefixes]
    E --> G[Spring Environment and binding]
    F --> G
    G --> H[Bean uses effective configuration]
```

Do not equate this mechanism with the order in which manifests are applied to the cluster, ConfigMap creation timestamps, or the name ordering displayed by `kubectl get configmaps`.

## 3. Baseline example with two ConfigMaps sharing duplicate keys

### 3.1. Shared data

The practice namespace `config-lab` already exists. First ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: platform-defaults
  namespace: config-lab
data:
  application.yaml: |-
    checkout:
      currency: VND
      retries: 2
      timeout: 2s
    feature:
      audit: true
```

Second ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-overrides
  namespace: config-lab
data:
  application.yaml: |-
    checkout:
      retries: 5
      timeout: 3s
    feature:
      express: true
```

The two overlapping keys are `checkout.retries` and `checkout.timeout`. The service-specific source does not redefine `checkout.currency`; that intentionally inherits the shared value.

`application.yaml` inside each object is a key in the `data` field containing a configuration document. It differs from a configuration file packaged inside the JAR.

### 3.2. Dependencies and access requirements

The application needs the config starter matching the chosen Kubernetes client. For Kubernetes Java Client:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

If the project chooses Fabric8, use `spring-cloud-starter-kubernetes-fabric8-config` instead. Do not mix the two client families; the official catalog describes the starters and feature scopes at [Spring Cloud Kubernetes starters](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/getting-started.html).

The Pod's ServiceAccount must have permission to read the actually selected sources in the corresponding namespace, via Role/RoleBinding or an appropriate authorization mechanism. The reading scope configured in `sources` does not automatically grant or narrow that account's RBAC permissions.

### 3.3. Declaring source ordering

The application's `application.yml` configuration:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: config-lab
        useNameAsPrefix: false
        includeProfileSpecificSources: false
        fail-fast: true
        sources:
          - name: platform-defaults
          - name: orders-overrides
      secrets:
        enabled: false

checkout:
  retries: 1
```

This is the Config Data approach; do not simultaneously enable the bootstrap mechanism. In the 3.1 branch, select sources via `spring.cloud.kubernetes.config.sources` instead of appending a list of ConfigMap names into the `"kubernetes:"` string. See [Kubernetes PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

Settings that keep the test clear:

- Both sources are specified by name, in the same namespace.
- No prefix is added, so duplicate keys can override each other.
- Profile-specific ConfigMap lookup is disabled during the baseline run.
- Secret sources are disabled so no other source group participates in the test.
- A local value `checkout.retries=1` helps distinguish packaged configuration from imported configuration.

## 4. What does the order in `sources` determine?

### 4.1. Later source takes precedence for duplicate keys

Within ConfigMap sources declared as in the example, a later source has higher precedence than an earlier source when both supply the same key. You can inspect how the composite source is constructed and how sources are prepended in [ConfigMapPropertySourceLocator in branch 3.1.6](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.1.6/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigMapPropertySourceLocator.java).

With the order `platform-defaults` then `orders-overrides`, the expected result in the baseline run is:

| Key | Shared source | Service source | Expected effective value |
| --- | --- | --- | --- |
| `checkout.currency` | `VND` | Undefined | `VND` |
| `checkout.retries` | `2` | `5` | `5` |
| `checkout.timeout` | `2s` | `3s` | `3s` |
| `feature.audit` | `true` | Undefined | `true` |
| `feature.express` | Undefined | `true` | `true` |

Adjusting `checkout.retries` does not discard the entire `checkout` group from the shared source. For scalar keys in the example, paths not redefined by a higher-priority source can still be resolved from a lower-priority source.

### 4.2. Reversing the order to prove the override policy

Change only the list to:

```yaml
sources:
  - name: orders-overrides
  - name: platform-defaults
```

This snippet replaces the `spring.cloud.kubernetes.config.sources` list specifically, not a new `sources` key at the root level.

When starting a new Pod with the changed configuration, `checkout.retries` is expected to become `2`, and `checkout.timeout` to become `2s`. The `feature.express` key can still remain `true` because the shared source does not define that key.

This test shows that "later source wins" applies per key. It does not mean discarding all data from the earlier source.

### 4.3. Treat ordering as part of the configuration contract

If the convention is "the service may adjust platform defaults," source ordering must be reviewed in deployment changes as a behavioral change. Alphabetizing source names just to make a list look tidy can invert the override policy.

One way to document the contract:

| Source | Role | Keys allowed to be adjusted |
| --- | --- | --- |
| `platform-defaults` | Shared values for multiple services | Agreed default configuration |
| `orders-overrides` | Orders service adjustments | For example `checkout.retries`, `checkout.timeout` |
| Deployment environment variables | Justified adjustments for a specific deployment | A key list governed by operations |

The list of keys allowed to be overridden is a system convention, not an automated enforcement feature provided by `sources`.

## 5. Three precedence layers to inspect separately

### 5.1. Data layer inside a single ConfigMap

A ConfigMap can contain both a YAML/properties document and standalone key pairs. With the handling described in branch 3.1, standalone key pairs can override values from a document in the same source; profile-specific data also has its own rules. See [ConfigMap data processing](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

For example, replace the shared ConfigMap with:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: platform-defaults
  namespace: config-lab
data:
  application.yaml: |-
    checkout:
      currency: VND
      retries: 2
      timeout: 2s
    feature:
      audit: true
  checkout.retries: "6"
```

Inside the shared source, the candidate for `checkout.retries` is now `6`. However, if the service-specific source still comes later and supplies `5`, the effective value between the two sources is still expected to be `5`.

| Evaluation step | Value to distinguish |
| --- | --- |
| Internal processing of `platform-defaults` | `checkout.retries=6` |
| Processing of `orders-overrides` | `checkout.retries=5` |
| Choosing between the two sources by baseline order | `checkout.retries=5` |

Therefore, rules inside a single source do not automatically become rules for the entire environment.

### 5.2. ConfigMap sources layer

This is the relationship controlled by the `sources` list: shared source first, service source second. To explain a result, record both the source identities and the ordered list actually used by the application.

If a source has its own namespace, its identity includes both name and namespace. Do not just note "read orders-overrides" when the same name can exist in multiple namespaces.

### 5.3. Entire Environment layer

ConfigMap sources are only one part of `Environment`. In Spring Boot's standard Config Data mechanism, environment variables and command-line arguments can override values from Config Data. See [Spring Boot configuration source ordering](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config).

For example, add an environment variable to the container and create a new Pod:

```yaml
- name: CHECKOUT_RETRIES
  value: "9"
```

With the unprefixed baseline configuration, `checkout.retries` is now expected to be `9`, even though the order of the two ConfigMaps is still correct. Do not alter the `sources` order to handle an override that actually comes from the container environment.

Also do not extrapolate the "later source wins" rule into a universal precedence table covering legacy bootstrap paths, custom sources, or other data groups.

## 6. Using prefixes when multiple value sets must be kept

### 6.1. Prefixing by ConfigMap name

Replace the `config` branch in the application configuration with:

```yaml
config:
  enabled: true
  namespace: config-lab
  useNameAsPrefix: true
  includeProfileSpecificSources: false
  fail-fast: true
  sources:
    - name: platform-defaults
    - name: orders-overrides
```

This snippet sits under `spring.cloud.kubernetes`; keep the Kubernetes import and Secret settings from the example. Reuse the two original ConfigMaps without the direct `checkout.retries: "6"` key added in section 5.

The relevant keys become:

```text
platform-defaults.checkout.currency = VND
platform-defaults.checkout.retries = 2
platform-defaults.checkout.timeout = 2s
orders-overrides.checkout.retries = 5
orders-overrides.checkout.timeout = 3s
```

Both retry values coexist because their full names now differ. Meanwhile, `checkout.retries` is no longer provided by these two ConfigMaps under its unprefixed name; if local `checkout.retries=1` remains, looking up the unprefixed key may only return that local value.

This is why an old bean receiving a fallback value after enabling prefixes is not necessarily a ConfigMap reading bug. The bean may still be querying the property name from before prefixes were added.

### 6.2. Explicit prefixes to stabilize property names

If you do not want the Kubernetes ConfigMap name to become part of the application configuration contract, set an explicit prefix per source:

```yaml
config:
  enabled: true
  namespace: config-lab
  useNameAsPrefix: true
  includeProfileSpecificSources: false
  fail-fast: true
  sources:
    - name: platform-defaults
      explicitPrefix: shared
    - name: orders-overrides
      explicitPrefix: service
```

Expected result:

```text
shared.checkout.currency = VND
shared.checkout.retries = 2
shared.checkout.timeout = 2s
service.checkout.retries = 5
service.checkout.timeout = 3s
```

In branch 3.1, `explicitPrefix` is declared at each source and takes precedence over `useNameAsPrefix`; setting `useNameAsPrefix` on a source can also override the shared default. Official syntax and examples are described in [ConfigMap PropertySource: source prefixes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

For instance, renaming the resource to `orders-runtime-v2` while keeping `explicitPrefix: service` preserves the `service.checkout.retries` property name. Still, renaming the source must be deployed and authorized properly.

### 6.3. Prefixes do not create inheritance between two configuration sets

In the prefix-splitting example, there is no `service.checkout.currency` because the service-specific source does not define currency. Spring does not automatically infer that when this key is missing it should look up `shared.checkout.currency`.

If business logic needs one final checkout configuration with defaults plus adjustments, use the shared-namespace override approach. If business logic genuinely needs two separate configuration sets, register binding classes or lookups matching the two prefixes.

Do not enable prefixes just to "silence duplicate key warnings" while leaving all consumers unchanged. Changing property names must go hand in hand with updating consumption points.

### 6.4. Combining a shared default with per-source exceptions

Example:

```yaml
config:
  namespace: config-lab
  useNameAsPrefix: true
  includeProfileSpecificSources: false
  sources:
    - name: platform-defaults
      useNameAsPrefix: false
    - name: orders-overrides
      explicitPrefix: service
```

When configured on the right branch, the shared source provides unprefixed keys such as `checkout.retries=2`; the service source provides `service.checkout.retries=5`. The two values no longer override each other.

Also avoid assigning the same `explicitPrefix` to two sets intended to be independent. If both use `explicitPrefix: service`, the `service.checkout.retries` key still collides and requires precedence rules again.

If two ConfigMaps with the same name live in different namespaces, name-based prefixes can still collide. Use distinct explicit prefixes if both sets must be distinguished inside the same application.

## 7. Scalars, Maps, and Lists should not be understood identically

For scalar properties like `checkout.retries`, the table in section 4 clearly shows values per key. When binding to complex structures, inspect Spring Boot Binder rules rather than merely imagining two YAML documents concatenated together.

Suppose you add data under the same `checkout` branch of the two initial ConfigMaps, still using the unprefixed approach.

Addition in the shared source:

```yaml
labels:
  region: apac
  owner: platform
methods:
  - CARD
  - BANK
```

Addition in the service source:

```yaml
labels:
  owner: orders
  tier: gold
methods:
  - COD
```

These snippets go inside `checkout`; when adding them to the documents, keep a single `checkout` mapping. With matching binding:

```java
package example.orders;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(
    String currency,
    int retries,
    Duration timeout,
    Map<String, String> labels,
    List<String> methods
) {
}
```

Register this type with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(CheckoutProperties.class)` in the application. Across separate sources with the precedence in the example, the bound object is expected to have:

```text
labels.region = apac
labels.owner = orders
labels.tier = gold
methods = [COD]
```

For `Map`, entries can come from multiple sources and duplicate keys follow precedence. For `List`, the higher-priority configuration replaces the list rather than appending `[COD]` onto `[CARD, BANK]`. See [Spring Boot: Merging Complex Types](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config.typesafe-configuration-properties.merging-complex-types).

When verifying lists, inspect the bound object. Reading flat indexed keys one by one is not enough to conclude how the Binder merged the list. Also do not apply this example's map-merging behavior to all nested structures or custom preprocessors.

If the final list must contain `CARD`, `BANK`, `COD`, declare the full desired list in the overriding source or design explicit combining logic in the application.

## 8. Additional sources can change the result

### 8.1. Profile-specific sources

Under branch 3.1 configuration, the application can look up extra ConfigMaps by profile, such as `orders-overrides` accompanied by `orders-overrides-prod` when the `prod` profile is active. The baseline example intentionally disables this mechanism with `includeProfileSpecificSources: false` to control the source set.

When re-enabling it in a real system, record the full active profiles and loaded sources. Do not look only at two lines in the `sources` list and assume the application has strictly two input datasets.

Distinguish profile-specific ConfigMaps from profile-specific documents or configuration files inside a single ConfigMap. They are different data locations and must be verified against the active configuration.

### 8.2. Sources in different namespaces

List example:

```yaml
config:
  namespace: config-lab
  sources:
    - name: platform-defaults
    - name: orders-overrides
      namespace: orders-prod
```

The first source uses the shared namespace `config-lab`; the second specifies `orders-prod`. Namespace is part of a source's identity. Namespace resolution and per-source overrides are described at [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/namespace-resolution.html).

The Pod's ServiceAccount must be granted permissions where each source resides. Specifying a namespace in configuration does not automatically grant cross-namespace read access.

If a source selection mechanism can return multiple resources, do not rely on the Kubernetes API return order as a business override contract. For sources with distinct roles, prefer explicitly expressing identity, order, and any needed prefixes.

### 8.3. Secret sources

The baseline example disables Secrets. If both source groups are enabled, do not assume "Secrets definitely take precedence because they are more sensitive." Spring Cloud Kubernetes 3.1 documentation states that ConfigMaps have higher precedence than Secrets when both provide a property. See [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/order_of_configMaps_and_secrets.html).

Do not try to manage the relationship between these two groups solely by reordering the ConfigMap list. Design key names and data responsibilities clearly so non-sensitive configuration never accidentally shadows a property intended to come from a Secret.

A secret value must still be verified in a way that avoids exposing its contents to logs or diagnostic endpoints.

## 9. Distinguishing valid conflicts from invalid input data

### 9.1. Overlap across different sources

`platform-defaults` and `orders-overrides` both defining `checkout.retries` is a valid conflict if adjustments are intentionally allowed. You need a rule for which source wins and a way to verify it.

### 9.2. Repeating the same key within a single YAML mapping

The following snippet is an example not to write:

```yaml
checkout:
  retries: 2
  retries: 5
```

This is a duplicate mapping key within the same document, not two sources with precedence. YAML requires unique mapping keys; the parser can fail rather than performing an intended override policy. See the [YAML 1.2.2 specification](https://yaml.org/spec/1.2.2/).

### 9.3. Empty or null values to try deleting configuration

Do not treat an empty value or `null` in a later source as a universal delete protocol for data in an earlier source. Parsing, lookup, type conversion, and binding can produce outcomes different from an expected deletion.

If a feature needs to be turned off, design an explicit toggle key with clear meaning. If a list structure needs replacement, provide the final structure according to the chosen binding rules. If a value must be present, add appropriate validation in the configuration layer.

### 9.4. Missing sources or access errors

When the service-specific source fails to load, some shared values can still give the impression that the application is running normally. Conversely, business validation might still pass because the shared source supplies valid values, yet not the intended deployment configuration.

Distinguish source access errors, resource existence, value validity, and whether mandatory sources participated according to policy. Do not use `fail-fast` as sole proof for all four conditions.

## 10. Verifying results in the application

### 10.1. Reading a known list of keys

The following diagnostic snippet applies to the unprefixed approach and the baseline ConfigMaps. Place the class in a package scanned by the application, then enable the `merge-lab` profile during practice:

```java
package example.orders;

import java.util.List;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.ConfigurableEnvironment;

@Configuration(proxyBeanMethods = false)
@Profile("merge-lab")
public class MergeDiagnostics {

    @Bean
    ApplicationRunner reportMergedValues(ConfigurableEnvironment environment) {
        return args -> {
            List<String> keys = List.of(
                "checkout.currency",
                "checkout.retries",
                "checkout.timeout",
                "feature.audit",
                "feature.express"
            );
            for (String key : keys) {
                System.out.printf("%s=%s%n", key,
                    environment.getRequiredProperty(key));
            }
        };
    }
}
```

The snippet prints only preselected non-sensitive keys. `getRequiredProperty` avoids using a fallback that could hide a missing key during the test run. It does not prove the value came from the right source if multiple sources supply the same value.

Expected output with the baseline ordering and no external overrides:

```text
checkout.currency=VND
checkout.retries=5
checkout.timeout=3s
feature.audit=true
feature.express=true
```

If testing prefixes, update the diagnostic key list to the corresponding full names. Do not use results from unprefixed keys to conclude whether a prefixed source was loaded.

### 10.2. Verifying the winning source

When Actuator `env` is permitted for administrative access, you can query a single key, such as `GET /actuator/env/checkout.retries`. Inspect the selected source and other sources holding candidates for the same key; `origin` metadata may or may not be present depending on the source. Refer to [Actuator Environment API](https://docs.spring.io/spring-boot/docs/3.2.12/actuator-api/htmlsingle/#env.retrieving-single-property).

Maintain data-masking policies and endpoint access controls for the application. There is no need to dump the entire Environment to investigate one key.

With multiple replicas, pin to one Pod and record its namespace, UID, image, and timestamp when reading. Compare evidence from the same process to avoid mixing data across rollouts.

### 10.3. Effective value differs from the value held by a bean

After changing sources, check Environment and the bound object separately. A bean may have captured its value earlier or copied it into internal state. A new source appearing does not prove every consumer received the new data.

For List/Map, inspect the bound configuration object as in section 7; for scalar properties, cross-check the value and the winning source.

## 11. Updating multiple sources and maintaining consistency

If you edit `platform-defaults` and then edit `orders-overrides`, the two changes are separate resource updates. Do not assume a single reload or refresh will observe them as an atomic transaction.

For example, the shared source moves to a new timeout contract while the service source still holds a value under the old contract. Each ConfigMap may be valid on its own, while the temporary combination fails the application's assumptions.

A deployment process can reduce risk by:

- Keeping changes to shared defaults backward-compatible.
- Tagging related configuration sets with versions or non-sensitive markers.
- Testing combinations before deployment and defining how to roll back the entire source set.
- When needed, using versioned resource names and updating references in a controlled rollout.

Configuration Watcher can broadcast change notifications via HTTP refresh or Spring Cloud Bus depending on configuration. That mechanism does not replace defining override ordering, data contracts, or bean refresh capability. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/spring-cloud-kubernetes-configuration-watcher.html).

In a practice exercise covering only initial loading, start a new Pod after each change to keep verification consistent. If testing refresh, track events, in-process data, and the values consumed separately.

## 12. Practicing with single-factor changes

| Run | Change relative to baseline data | Result to verify |
| --- | --- | --- |
| A | Shared source first, service source second | `checkout.retries=5`, currency remains `VND` |
| B | Reverse only the order of the two sources | `checkout.retries=2`, `feature.express` is still provided |
| C | Restore order; add `CHECKOUT_RETRIES=9` | Environment picks `9` from outside the ConfigMaps |
| D | Remove override; add direct key `6` in shared source | Shared source candidate is `6`, final value remains `5` |
| E | Restore data; enable name-based prefix for both | Both prefixed retries keys coexist |
| F | Use `explicitPrefix: shared` and `explicitPrefix: service` | Property names stay stable via explicit prefix; no automatic cross-fallback |
| G | Add Map/List, revert to unprefixed approach | Map keeps non-overlapping entries; List binds with replacement semantics |

Before each run, restore conditions outside that test's scope. Record the ordered source list, prefix flags, profiles, external overrides, observed Pod, and actual result.

A multi-source configuration change is controllable only when you can explain three things: why those sources participate together, why a key is allowed to be overridden, and which exact property name the consumer is querying. Source ordering and prefixes should reflect those decisions clearly.
