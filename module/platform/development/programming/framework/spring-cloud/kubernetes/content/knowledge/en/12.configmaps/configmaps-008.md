# Property Prefixes to Avoid Conflicts Between Sources

A Spring application can read multiple ConfigMaps to pull configuration from different teams. If each team uses short keys like `base-url`, `timeout`, or `enabled`, successfully loading all sources does not guarantee the application can still read each value set independently.

In the **ConfigMap** chapter of the **Spring Cloud Kubernetes (SPRING_CLOUD_KUBERNETES)** module, this lesson explains how to prefix property keys when reading ConfigMaps via the API. The goal is for multiple configuration groups to coexist, bind cleanly into Java, and be clearly verified upon deployment.

The examples take **Spring Cloud Kubernetes 3.3.3 with the Fabric8 client** as the baseline, using Config Data via `spring.config.import`. When applying this to a project, choose compatible Spring Boot and Spring Cloud BOMs. The Config Data loading mechanism and the requirement not to mix it with legacy bootstrap are presented in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 1. Conflicts happen at effective keys, not just ConfigMap names

Suppose the order service needs to call two systems:

| System | ConfigMap | Target URL | Timeout |
| --- | --- | --- | --- |
| Inventory | `inventory-settings` | `http://inventory.prefix-lab.svc.cluster.local` | 2 seconds |
| Shipping | `shipping-settings` | `http://shipping.prefix-lab.svc.cluster.local` | 5 seconds |

The two ConfigMaps are declared as follows:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-settings
  namespace: prefix-lab
data:
  base-url: "http://inventory.prefix-lab.svc.cluster.local"
  timeout: "2s"
  max-attempts: "3"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: shipping-settings
  namespace: prefix-lab
data:
  base-url: "http://shipping.prefix-lab.svc.cluster.local"
  timeout: "5s"
  max-attempts: "2"
~~~

The URLs illustrate Service names in the lab namespace; the configuration-loading example does not create the Services or prove they are reachable.

Kubernetes allows two differently named objects to have identical `data` keys. The conflict arises when the application places both value sets into the same Spring property namespace:

~~~text
inventory-settings: base-url, timeout, max-attempts
shipping-settings:  base-url, timeout, max-attempts

Environment:
  base-url     -> one effective value
  timeout      -> one effective value
  max-attempts -> one effective value
~~~

A call to `environment.getProperty("base-url")` carries no information saying "I want the inventory value." It simply queries the `base-url` key according to source precedence.

Different ConfigMap names do not automatically become property prefixes. Different Kubernetes namespaces also do not automatically separate keys in `Environment`.

## 2. Distinguish resolving overrides from separating two configuration groups

If two sources both supply a key because you intentionally want the later source to override defaults, precedence is the right tool.

For example, the default ConfigMap has `app.page-size=20`, and the environment deployment configuration provides `app.page-size=50`. The application only needs a single final value for the same concept.

Conversely, the order service needs both the inventory URL and the shipping URL at the same time. Simply reordering sources changes which value wins; it does not produce two separate properties.

| Intent | Design approach |
| --- | --- |
| A default value replaced per environment | Keep the same key, define precedence order |
| Two components need two independent values | Create two distinct property paths |
| Two sources share key names but have different owners | Apply prefixes by role or source |
| Two sources already use distinct business paths | Loader-added prefixes may not be needed |

With two named sources explicitly declared in `config.sources` in the illustrative version, the later source can win on duplicate keys. How the locator prepends each PropertySource to the composite is shown in [ConfigMapPropertySourceLocator in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigMapPropertySourceLocator.java).

Example without prefixes yet:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: prefix-lab
        include-profile-specific-sources: false
        use-name-as-prefix: false
        sources:
          - name: inventory-settings
          - name: shipping-settings
~~~

Within these two sources and with no higher-priority source overriding them, shared keys will take the values from `shipping-settings`. That is not the desired result when both inventory client code and shipping client code read the same `base-url` key.

## 3. How does prefixing transform key names?

Conceptually, the loader transforms:

~~~text
effective key = prefix + "." + read key
~~~

Example:

~~~text
prefix: clients.inventory
original key: base-url

effective key: clients.inventory.base-url
~~~

The URL value is unchanged. The ConfigMap's name and namespace are also unchanged. This is a property renaming performed as data enters Spring, not an edit to the Kubernetes object.

~~~mermaid
flowchart LR
    A["inventory-settings: base-url, timeout"] --> B["Prefix clients.inventory"]
    C["shipping-settings: base-url, timeout"] --> D["Prefix clients.shipping"]
    B --> E["clients.inventory.base-url and clients.inventory.timeout"]
    D --> F["clients.shipping.base-url and clients.shipping.timeout"]
    E --> G["Spring Environment and Binder"]
    F --> G
~~~

Joining the prefix with the key path is performed in [SourceDataFlattener in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SourceDataFlattener.java). Therefore:

- Do not append a trailing `.` to `explicit-prefix`.
- Do not assume the loader strips part of the old key name.
- Do not assume both the old key and the prefixed key are created simultaneously.
- Update property consumption sites to use the new effective names.

If both names are needed simultaneously during a system transition, design explicit provisioning or aliasing for both names; adding a prefix does not automatically create backward-compatible aliases.

## 4. Using the ConfigMap name as a prefix with `use-name-as-prefix`

A quick way to separate two sources is to use each ConfigMap's name:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: prefix-lab
        include-profile-specific-sources: false
        use-name-as-prefix: true
        sources:
          - name: inventory-settings
          - name: shipping-settings
~~~

With explicitly named sources as above, the expected result is:

| ConfigMap | Original key | Effective key |
| --- | --- | --- |
| `inventory-settings` | `base-url` | `inventory-settings.base-url` |
| `inventory-settings` | `timeout` | `inventory-settings.timeout` |
| `inventory-settings` | `max-attempts` | `inventory-settings.max-attempts` |
| `shipping-settings` | `base-url` | `shipping-settings.base-url` |
| `shipping-settings` | `timeout` | `shipping-settings.timeout` |
| `shipping-settings` | `max-attempts` | `shipping-settings.max-attempts` |

The application can read them separately:

~~~java
String inventoryUrl = environment.getRequiredProperty(
        "inventory-settings.base-url");
String shippingUrl = environment.getRequiredProperty(
        "shipping-settings.base-url");
~~~

The convenience is that the source name is immediately visible in the key. In return, the application's code or configuration contract becomes coupled to Kubernetes resource names. If `inventory-settings` is renamed to `inventory-settings-v2` while still using the name as a prefix, the effective keys also change.

The documentation describes `useNameAsPrefix` at both the global and per-source levels in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html). This lesson uses kebab-case such as `use-name-as-prefix` in YAML configuration.

### 4.1. Allowing a specific source to skip prefixing

You can set a global policy to use source names and disable it for a specific source:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: prefix-lab
        use-name-as-prefix: true
        sources:
          - name: runtime-settings
            use-name-as-prefix: false
          - name: inventory-settings
          - name: shipping-settings
~~~

The setting on an individual `sources` entry takes precedence over the global choice. The `runtime-settings` source keeps its original keys; the remaining two sources use their ConfigMap names.

This is an intentional exception. Unprefixed keys can still collide with other sources, so clearly define which scope they belong to.

## 5. Using `explicit-prefix` for stable property names

Resource names often reflect environments, manifest generation pipelines, or release versions. The names Java code reads should reflect the stable role of the configuration.

For the scenario under consideration:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: prefix-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
        use-name-as-prefix: true
        sources:
          - name: inventory-settings
            explicit-prefix: clients.inventory
          - name: shipping-settings
            explicit-prefix: clients.shipping
      secrets:
        enabled: false
~~~

This is the complete application configuration for the example's prefix policy. It is used together with the two ConfigMaps in section 1.

Source lookup and prefix options must be available before ConfigMaps are read, such as in `application.yaml` packaged with the application. Do not place this policy solely inside a source the application does not yet know how to locate and read.

Effective keys:

~~~properties
clients.inventory.base-url=http://inventory.prefix-lab.svc.cluster.local
clients.inventory.timeout=2s
clients.inventory.max-attempts=3

clients.shipping.base-url=http://shipping.prefix-lab.svc.cluster.local
clients.shipping.timeout=5s
clients.shipping.max-attempts=2
~~~

`explicit-prefix` is declared only on individual entries of `spring.cloud.kubernetes.config.sources`. Do not move it to `spring.cloud.kubernetes.config.explicit-prefix` and expect it to act as a global prefix.

In the property model of the illustrative version, `explicitPrefix` belongs to the `Source` record, while `useNameAsPrefix` exists at both the global config and source levels. See [ConfigMapConfigProperties in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigMapConfigProperties.java).

### 5.1. Prefix selection precedence

| Source `explicit-prefix` | Source `use-name-as-prefix` | Global setting | Result |
| --- | --- | --- | --- |
| Not set | Not set | `false` | Keep original keys |
| Not set | Not set | `true` | Use source name |
| Not set | `false` | `true` | Keep original keys |
| Not set | `true` | `false` | Use source name |
| Non-blank value | `false` | Any | Use explicit prefix |
| Non-blank value | `true` | Any | Use explicit prefix |

The precedence order is: non-blank explicit prefix, then source-level flag, and finally global flag. An empty string is not a reliable way to disable another policy; omit the explicit prefix and choose the appropriate flag instead.

This rule is expressed directly in `findPrefix` of [ConfigUtils in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java).

### 5.2. Renaming a source while keeping the application contract

If the deployment workflow renames the ConfigMap:

~~~yaml
sources:
  - name: inventory-settings-v2
    explicit-prefix: clients.inventory
~~~

then, with the same underlying data, the application still reads `clients.inventory.base-url`. Only the source entry needs updating to point to the new resource.

A stable prefix decouples resource selection from business property names. It does not make the new ConfigMap exist on its own, grant access permissions, or guarantee the content in the new resource is right.

## 6. Binding two sources into one Java configuration model

Once effective keys are structured as `clients.inventory.*` and `clients.shipping.*`, the application can use a single configuration class containing both branches.

### 6.1. Sample prerequisites

The example uses Java 17 or higher, Spring Boot 3.x, and a Spring Cloud version set compatible with the noted baseline. Required dependencies for the sample are:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

This snippet assumes the project already manages versions via a BOM. The lesson does not need DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher to demonstrate that two property groups do not conflict.

### 6.2. Property model

~~~java
package example.orders;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "clients")
public record ClientProperties(
        @Valid @NotNull Target inventory,
        @Valid @NotNull Target shipping) {

    public record Target(
            @NotNull URI baseUrl,
            @NotNull Duration timeout,
            @NotNull @Min(1) Integer maxAttempts) {
    }
}
~~~

`@Valid` instructs validation to cascade into child branches. Using the wrapper type `Integer` with `@NotNull` helps detect a missing `max-attempts`, rather than letting a primitive default obscure the root cause.

Both properties `inventory` and `shipping` share the `Target` structure but bind from different paths. Kebab-case key names like `base-url` are mapped by Spring Boot to `baseUrl`; the Binder also converts values with units like `2s` to `Duration`. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

There are two kinds of "prefix" with different roles here:

| Setting | Role |
| --- | --- |
| `explicit-prefix: clients.inventory` | Renames keys when bringing the source into Spring |
| `@ConfigurationProperties(prefix = "clients")` | Selects the property subtree to bind into Java |

The Java annotation does not prepend `clients` to unprefixed keys. Nor does the loader automatically know which Java class consumes the renamed keys.

### 6.3. Registering and observing both value sets

~~~java
package example.orders;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }

    @Bean
    ApplicationRunner showClientSettings(ClientProperties properties) {
        return args -> {
            ClientProperties.Target inventory = properties.inventory();
            ClientProperties.Target shipping = properties.shipping();

            System.out.printf(
                    "inventory: url=%s, timeout=%s, attempts=%d%n",
                    inventory.baseUrl(),
                    inventory.timeout(),
                    inventory.maxAttempts());

            System.out.printf(
                    "shipping: url=%s, timeout=%s, attempts=%d%n",
                    shipping.baseUrl(),
                    shipping.timeout(),
                    shipping.maxAttempts());
        };
    }
}
~~~

With both initial sources, correct prefixes, and no other overriding sources, the expected output is:

~~~text
inventory: url=http://inventory.prefix-lab.svc.cluster.local, timeout=PT2S, attempts=3
shipping: url=http://shipping.prefix-lab.svc.cluster.local, timeout=PT5S, attempts=2
~~~

This is output to verify against during practice. A URL converting cleanly to `URI` does not mean the Service is reachable. Likewise, a URL mistakenly assigned to the wrong branch can still be syntactically valid and pass all constraints above.

If both branches are essential, do not pre-populate identical default URLs that mask binding errors. Let a missing branch or missing property produce a clear configuration failure.

## 7. Prefixes with embedded YAML and already-structured keys

You can replace the inventory ConfigMap with a resource containing an embedded YAML file:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-settings
  namespace: prefix-lab
data:
  order-service.yaml: |-
    base-url: "http://inventory.prefix-lab.svc.cluster.local"
    timeout: 2s
    max-attempts: 3
~~~

With the file recognized and the prefix `clients.inventory`, the properties after reading remain:

~~~text
clients.inventory.base-url
clients.inventory.timeout
clients.inventory.max-attempts
~~~

Not:

~~~text
clients.inventory.order-service.yaml.base-url
~~~

The prefix applies to property keys processed from the content; it does not insert the embedded filename into every path.

Name-based source data processing and flattening selection can be inspected in [NamedSourceData in v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/NamedSourceData.java).

### 7.1. Keys that already include a prefix get prefixed again

If the raw data is already:

~~~yaml
data:
  clients.inventory.base-url: "http://inventory.prefix-lab.svc.cluster.local"
~~~

and the source still has:

~~~yaml
explicit-prefix: clients.inventory
~~~

then the effective key becomes:

~~~text
clients.inventory.clients.inventory.base-url
~~~

The loader does not automatically detect and strip duplicate segments. The Java class in section 6 expects `clients.inventory.base-url`, so it will not receive the value at the expected path.

Choose one of the two contracts:

- Raw data uses local keys such as `base-url`; the loader adds the prefix.
- Raw data already contains full paths; the loader preserves the keys unchanged.

### 7.2. Applying to nested structures is also path concatenation

If an embedded file contains:

~~~yaml
retry:
  enabled: true
  backoff: 500ms
~~~

and the source uses the prefix `clients.inventory`, the new paths are `clients.inventory.retry.enabled` and `clients.inventory.retry.backoff`.

When changing the underlying structure, update the Java model accordingly. Prefixes only determine the leading segment of the path; they do not replace designing the child properties.

## 8. Cases where prefixes alone are not enough to prevent conflicts

### 8.1. Two sources using the same explicit prefix

Example:

~~~yaml
sources:
  - name: inventory-settings
    explicit-prefix: clients.remote
  - name: shipping-settings
    explicit-prefix: clients.remote
~~~

Both again generate `clients.remote.base-url` and `clients.remote.timeout`. Effective keys still collide, so precedence order must still pick one value.

To keep two datasets separate, choose two distinct branches. If you intentionally share a branch to override defaults, explicitly document that it is an override design.

### 8.2. Same ConfigMap name across two namespaces

Suppose two objects are both named `shared-settings`, one in the inventory namespace and one in the shipping namespace. Using the name as a prefix can cause both to generate the `shared-settings.timeout` key.

The namespace used to select a resource does not automatically appear in a name-based prefix. When the application genuinely needs to read both, use distinct explicit prefixes and grant access permissions to each namespace.

### 8.3. An unprefixed source declares the exact protected path

Another source may directly contain:

~~~yaml
data:
  clients.inventory.timeout: "9s"
~~~

If that source is loaded without a prefix, it can still compete for the `clients.inventory.timeout` key.

Adding a prefix reduces accidental collisions; it does not lock down write authority over a path. Controlling overrides also requires property ownership conventions, deployment source governance, and appropriate RBAC.

### 8.4. Environment variables or startup arguments overriding the same path

Spring also reads sources outside Kubernetes PropertySources. A startup argument such as:

~~~shell
java -jar order-service.jar --clients.inventory.timeout=9s
~~~

can make the effective value differ from the ConfigMap even though the ConfigMap prefix is right. Therefore, when diagnosing, check both the effective path and which source holds higher precedence.

Do not interpret "has a prefix" as "configuration from this source always wins."

### 8.5. Label-selected sources can return multiple objects

A label selector can match multiple ConfigMaps. Account for the actual number of objects matched and the effective keys of each object; do not assume one entry in the `sources` list always corresponds to strictly one ConfigMap.

In this practice lesson, the sources list is declared by explicit name to observe renaming clearly. When switching to labels, verify prefix rules and exact version/client behavior, especially if multiple objects share the same keys and the same explicit prefix.

### 8.6. Profiles serve environment overrides, not business branches

Base configuration and profile-specific configuration can both provide a key for the same component. In that case, having the profile override the base value is usually intentional.

Do not use `inventory` and `shipping` profiles as a general workaround to keep two URLs independent if the application needs both simultaneously. The main example disables profile-specific source lookup so learners only observe the conflict and prefixing of the two named ConfigMaps.

## 9. Do not break standard keys that Spring Boot needs to read

If a ConfigMap contains:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: runtime-settings
  namespace: prefix-lab
data:
  server.port: "8080"
~~~

and `use-name-as-prefix: true` is applied, the application receives the key `runtime-settings.server.port`. It is no longer the standard `server.port` key expected by auto-configuration.

One design pattern is to separate runtime configuration sources from per-client custom sources:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: prefix-lab
        include-profile-specific-sources: false
        use-name-as-prefix: true
        sources:
          - name: runtime-settings
            use-name-as-prefix: false
          - name: inventory-settings
            explicit-prefix: clients.inventory
          - name: shipping-settings
            explicit-prefix: clients.shipping
~~~

This is a variant of the sources list in section 5; keep the Config Data, fail-fast, retry, and Secrets settings from the full example when integrating.

In this variant:

| Source | Original key | Effective key |
| --- | --- | --- |
| Runtime | `server.port` | `server.port` |
| Inventory | `timeout` | `clients.inventory.timeout` |
| Shipping | `timeout` | `clients.shipping.timeout` |

The same consideration applies to standard keys like `spring.datasource.url`. Only add a prefix when the consuming code is actually designed to read the new path.

## 10. Prefixes do not change Kubernetes access mechanisms

To run the API example, the application needs to read the ConfigMaps in the `prefix-lab` namespace using the Pod's ServiceAccount.

A sample RBAC setup for a lab that only loads initial configuration:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: prefix-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-config-reader
  namespace: prefix-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-configmap-reader
  namespace: prefix-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-configmap-reader-binding
  namespace: prefix-lab
subjects:
  - kind: ServiceAccount
    name: order-config-reader
    namespace: prefix-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-configmap-reader
~~~

The Deployment's Pod template needs to use:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: order-config-reader
~~~

The Pod template snippet above is an excerpt to integrate into an application Deployment. Image, labels, containers, and other deployment settings must still be supplied in the complete manifest.

ConfigMap read permissions and the requirements of each Spring Cloud Kubernetes feature are described in [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html). The lab does not grant Secret or Discovery permissions because those features are not used.

Changing `explicit-prefix` will not fix `Forbidden` errors, API timeouts, or the wrong namespace. Distinguish source-reading errors from reading the wrong property name after the source has loaded.

If you choose to mount ConfigMaps as files and let Spring Boot read `file:`, prefix options under `spring.cloud.kubernetes.config.sources` do not automatically apply to that file-reading path. In that case, put full paths in the file content or design another loading approach. Kubernetes distinguishes consuming ConfigMaps via API, environment variables, and volumes in the [ConfigMaps documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

Prefixes also do not substitute for protecting sensitive data. If using Secrets, design Secret source policies and access permissions separately; a prefixed property name does not make a secret value any safer.

## 11. Practicing verification of key names and effective values

The steps below are for a learner's lab environment where the application, namespace, and permissions are already prepared. Results listed in the table are expected outcomes under the lesson's configuration.

### 11.1. Verify both underlying sources

~~~shell
kubectl get configmap inventory-settings --namespace=prefix-lab -o yaml
kubectl get configmap shipping-settings --namespace=prefix-lab -o yaml
~~~

Both outputs still show keys `base-url`, `timeout`, and `max-attempts`. Do not expect `kubectl` to display the `clients.inventory` prefix merely because the application enabled prefixing in the loader.

If resources cannot be read with the application's identity, check the ServiceAccount and RoleBinding before editing property names.

### 11.2. Check the paths the application is querying

With the `explicit-prefix` policy in section 5, you can use in observation code:

~~~java
String inventoryUrl = environment.getRequiredProperty(
        "clients.inventory.base-url");
String shippingUrl = environment.getRequiredProperty(
        "clients.shipping.base-url");
~~~

Old reading code such as `environment.getRequiredProperty("base-url")` is not automatically redirected to either branch.

In an isolated lab environment with no other source supplying the old key, `base-url` will have no value from the two prefixed sources. If it still has a value, locate the source providing that key instead of concluding the loader kept an alias.

### 11.3. Behavior verification matrix

| Scenario | Result to observe |
| --- | --- |
| Two unprefixed sources | One set of effective values on shared keys; fails to separate both clients |
| Name-based prefix enabled | `inventory-settings.*` and `shipping-settings.*` appear |
| Two explicit prefixes used | `clients.inventory.*` and `clients.shipping.*` appear |
| Source order reversed while effective keys are separate | Both branches retain their respective source values |
| Same prefix set for both sources | Conflict returns on shared path |
| Prefix enabled while code still reads old key | Code receives no value from sources under new name |
| Two prefixes swapped between two sources | Java types still validate, yet URL roles are inverted |
| Raw data already prefixed and loader adds prefix again | Repeated segments appear; expected binding fails as missing |
| ConfigMap renamed while keeping explicit prefix | Property contract stays intact if new source is read properly |
| Prefix added to `server.port` | Standard key is no longer supplied as intended |
| Higher-priority source supplies same new key | Effective value can differ from ConfigMap |
| Essential branch missing with no fallback source | Validation on complete model must detect missing configuration |

Do not just check that both URLs "have values." Verify that the inventory URL goes to the inventory branch and the shipping URL goes to the shipping branch. Swapping the two URLs is a business bug even when both are valid URIs.

### 11.4. Reading Pod logs and status by error layer

~~~shell
kubectl describe pod POD_NAME --namespace=prefix-lab
kubectl logs POD_NAME --namespace=prefix-lab --container=order-service
kubectl logs POD_NAME --namespace=prefix-lab --container=order-service --previous
~~~

Replace `POD_NAME` with the actual Pod name. `--previous` is only useful if a prior container instance existed and its logs are still available.

| Evidence | What to check |
| --- | --- |
| API returns `Forbidden` | ServiceAccount permissions for ConfigMaps |
| Logs show wrong source name or namespace | `sources` list and resource lookup scope |
| Property-not-found error | New path after prefix concatenation |
| Validation reports missing `inventory` or `shipping` branch | Prefix, data, and actually loaded sources |
| Valid configuration, yet wrong service called | Role mapping between source names and prefixes |
| Pod runs, yet values differ from expectations | Overriding sources, profiles, or configuration version |

Liveness or `Running` status does not prove prefix mapping is right. Readiness and behavioral verification steps must reflect the application's ability to serve, not merely the existence of a Java process.

## 12. Switching to prefixes is a configuration contract change

When an older application reads `timeout` and a newer application reads `clients.inventory.timeout`, changing loader configuration must be paired with changing property consumption sites.

A rollout sequence can include:

1. Build a table of sources, old keys, new effective keys, and consumer components.
2. Pick stable prefix names by role, avoiding unnecessary coupling to mutable resource names.
3. Update the Java model, property lookup sites, and allowed overriding sources.
4. Prepare manifests and application config matching the same contract version.
5. Verify each branch independently using easily distinguishable sample values.
6. Roll out the corresponding application version and define how to roll back with the same configuration set.

Example migration table:

| Source | Old key | New key | Consumer |
| --- | --- | --- | --- |
| `inventory-settings` | `base-url` | `clients.inventory.base-url` | Inventory client |
| `inventory-settings` | `timeout` | `clients.inventory.timeout` | Inventory client |
| `shipping-settings` | `base-url` | `clients.shipping.base-url` | Shipping client |
| `shipping-settings` | `timeout` | `clients.shipping.timeout` | Shipping client |

If a compatibility window is needed, clearly specify whether the application reads the old name, new name, or a time-bounded transitional mapping. Do not rely on implicit defaults to make a key rename "seem to keep working."

Configuration Watcher can be part of an update-delivery design, but it does not fix property lookup sites when prefixes change. This practice lesson only requires loading configuration at startup; if adding refresh, verify bean types, update mechanisms, and consistency across both branches separately.

Before approving a prefix policy, confirm:

- Each source has a clear owner and role.
- A table of post-load effective keys exists, including unprefixed exceptions.
- Independent explicit prefixes are distinct.
- Prefixes are not accidentally applied twice.
- Standard Spring Boot keys are still supplied under expected names where needed.
- The Java model binds cleanly to the new structure and catches missing essential configuration.
- Source read permissions, update mechanisms, and effective-value verification are defined.
