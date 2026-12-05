# Precedence Between Multiple ConfigMaps and Multiple Secrets

In the **SPRING_CLOUD_KUBERNETES** module, a Spring application integrates with Kubernetes through DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. This lesson belongs to the **Profiles and Precedence** chapter and solves a concrete problem: when multiple resources define the same key, which value does the application actually use, and how should configuration be designed so that outcome stays clear?

An application may receive shared platform configuration, service-specific configuration, credentials for multiple systems, and environment adjustments. Splitting them across multiple resources separates responsibilities, yet also introduces override layers. Being able to read every resource does not prove the application is using the intended value.

## 1. Core Rules and Applicability Scope

Kubernetes does not automatically merge all ConfigMaps and Secrets into a single configuration set with shared precedence. Along the API loading path, **Spring Cloud Kubernetes** selects resources, creates `PropertySource` instances, and registers them into Spring's `Environment`.

The main example in this lesson targets **Spring Cloud Kubernetes 5.0.3**, using **Config Data** with `spring.config.import: "kubernetes:"`. Sources are selected by name, without prefixes, and with automatic profile-specific resource lookup disabled. Within that scope:

| Conflict | Applicable rule |
| --- | --- |
| Two ConfigMaps in `config.sources` define the same key | The source declared later has higher precedence |
| Two Secrets in `secrets.sources` define the same key | In version 5.0.3, the source declared later has higher precedence |
| A ConfigMap and a Secret define the same key | The ConfigMap group has higher precedence than the Secret group |
| Higher-precedence source lacks the queried key | Spring continues searching lower-precedence sources |
| An environment variable or argument has higher precedence than Config Data | That source can determine the final value |

The ordering between ConfigMaps and Secrets is documented in [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html) and [the latest branch docs](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/order_of_configMaps_and_secrets.html). This ordering applies to sources loaded by the library, not a universal rule that data originating from a ConfigMap always beats data originating from a Secret regardless of delivery path.

### Version Differences You Must Know

Do not mechanically apply the 5.0.3 rule to every library release. At tag **3.3.3**, `SecretsPropertySourceLocator` converts the source list into a `HashSet`, which does not preserve declaration order. Consequently, you cannot conclude that the Secret listed last in YAML will always win in that version. This conclusion comes from [the SecretsPropertySourceLocator 3.3.3 source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsPropertySourceLocator.java), not a claim that the value changes randomly on every run.

In **5.0.3**, both source types pass through a common processor that uses an order-preserving set and places later sources ahead in the composite. The last-declared-wins rule is derived from [CommonPropertySourceLocator 5.0.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/CommonPropertySourceLocator.java).

If your system runs a different version, record the actual version and verify behavior on that exact version. For credentials, using distinct keys or prefixes usually produces a clearer contract than relying on collisions across multiple Secrets.

## 2. Distinguishing Three Kinds of Ordering

There are three independent questions:

1. **Which sources are selected?** Resource names, namespace, label selectors, and profiles determine the candidate set.
2. **How do Kubernetes sources override one another?** Order within each list, order between ConfigMap and Secret groups, and prefix settings govern competing keys.
3. **Which source wins across the entire `Environment`?** Environment variables, system properties, arguments, and other imports can still override.

If a source has not been selected or cannot be read, there is no precedence conflict to analyze yet. If keys are renamed by prefixes, two values may no longer compete at all.

```mermaid
flowchart TD
    A[Names, namespace, labels, and profiles] --> B[Selected ConfigMap set]
    A --> C[Selected Secret set]
    B --> D[Apply prefixes and build ConfigMap group]
    C --> E[Apply prefixes and build Secret group]
    D --> F[PropertySources in Environment]
    E --> F
    G[Environment variables, JVM, and args] --> F
    F --> H[Effective value per key]
    H --> I[Binding, validation, and consumer beans]
```

Names like `override`, `final`, `prod`, or `priority-100` do not grant precedence by themselves. Resource creation timestamps, `kubectl apply` order, and key order inside `data` also do not replace Spring's source policy.

## 3. Per-Key Overlay Model

Let `overlay(A, B)` represent taking A's data and having any keys present in B overwrite the corresponding keys. With the named sources in the 5.0.3 example:

```text
secrets    = overlay(sharedSecret, appSecret)
configMaps = overlay(sharedConfigMap, appConfigMap)
kubernetes = overlay(secrets, configMaps)
```

This is a mental model for reasoning about single values within the stated scope, not the loader's source code.

A key detail is **per-key overriding**, rather than picking one entire resource and discarding all others. An app-specific ConfigMap that sets only `demo.mode` still inherits `demo.shared-only` from the shared ConfigMap.

Conversely, an empty string is still a value. If a higher-precedence source declares `some.key: ""`, do not assume Spring skips it to take a non-empty string from a lower source. Likewise, a malformed value at higher precedence can cause binding to fail instead of falling back to a valid value underneath.

For lists and complex structures, binding rules also apply. A list in a higher-precedence source is not automatically appended to a list in a lower-precedence source. The hands-on section below uses scalar keys to isolate precedence cleanly.

## 4. Declaring Two Explicit Source Lists

The example uses `order-service` in the `precedence-lab` namespace. The project needs a Spring Boot and Spring Cloud BOM compatible with Spring Cloud Kubernetes 5.0.x; for example, the Spring Boot 4.0.x line pairs with Spring Cloud 2025.1.x. Choose exact versions from the [Spring Cloud compatibility matrix](https://spring.io/projects/spring-cloud/) rather than arbitrarily mixing starter versions.

Only the config starter matching the chosen client is needed:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

If the project uses Fabric8, consistently use `spring-cloud-starter-kubernetes-fabric8-config`. There is no need to add DiscoveryClient, Spring Cloud LoadBalancer, or `-all` starters just to practice configuration ordering.

The hands-on Deployment below runs a long-lived web process. With Spring Boot 4.0, add the web starter so the embedded server keeps the application alive after the runner prints output:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webmvc</artifactId>
</dependency>
```

This dependency supports how the example runs; the config loader itself does not require the application to be a web service. See [Spring Boot 4.0 web starter](https://docs.spring.io/spring-boot/4.0/tutorial/first-application/index.html).

In `application.yml`:

```yaml
spring:
  application:
    name: order-service
```

In `application-kubernetes.yml`:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: ${POD_NAMESPACE}
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        sources:
          - name: platform-defaults
          - name: order-settings
      secrets:
        enabled: true
        namespace: ${POD_NAMESPACE}
        include-profile-specific-sources: false
        use-name-as-prefix: false
        fail-fast: true
        sources:
          - name: platform-credentials
          - name: order-credentials
```

This configuration targets the **5.0.x** branch. `enabled: true` activates Secret reading in this branch; do not copy old API-enablement settings verbatim from older branches. In **3.3.x**, reading Secrets via the API also required `spring.cloud.kubernetes.secrets.enable-api: true`, alongside the Secret ordering caveat noted in section 1. Refer to [SecretsConfigProperties 5.0.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsConfigProperties.java) and [Secrets PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

Two points to keep clear in this configuration:

- `config.sources` and `secrets.sources` are **two independent lists**. Placing the `secrets` block after the `config` block in YAML does not give Secrets higher precedence than ConfigMaps.
- Once `sources` is specified, list every layer you intend to read. Do not assume a resource named after `spring.application.name` or another default source is still automatically prepended. Source selection is implemented in [SourceConfigProperties 5.0.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SourceConfigProperties.java).

Source selection metadata must be available before the loader reads sources: import, profile, namespace, and access identity must not live solely inside a ConfigMap the application does not yet know how to locate.

## 5. Four Resources to Observe Conflicts

All values in the Secrets below are dummy data for practice. `demo.secret-source` is merely a non-sensitive observation label, not a password.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: precedence-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: platform-defaults
  namespace: precedence-lab
data:
  demo.mode: "shared"
  demo.timeout-seconds: "10"
  demo.shared-only: "retained-from-platform"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-settings
  namespace: precedence-lab
data:
  demo.mode: "production"
  demo.timeout-seconds: "25"
  demo.app-only: "orders"
---
apiVersion: v1
kind: Secret
metadata:
  name: platform-credentials
  namespace: precedence-lab
type: Opaque
stringData:
  demo.mode: "secret-shared"
  demo.secret-source: "shared-v1"
  messaging.password: "training-only-mq"
---
apiVersion: v1
kind: Secret
metadata:
  name: order-credentials
  namespace: precedence-lab
type: Opaque
stringData:
  demo.mode: "secret-app"
  demo.secret-source: "orders-v2"
  payments.api-token: "training-only-payments"
```

ConfigMaps use strings under `data`, including `"10"` and `"25"`. Secret `stringData` lets you declare plain strings directly; the `data` field uses base64 representation. Base64 provides neither precedence nor cryptographic protection. See [Kubernetes Secret documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

With section 4's configuration, when all four resources are readable and no external source overrides them, the result is:

| Key | Effective value | Explanation |
| --- | --- | --- |
| `demo.mode` | `production` | `order-settings` beats the shared ConfigMap; ConfigMap group beats Secret group |
| `demo.timeout-seconds` | `25` | Later ConfigMap in `config.sources` wins |
| `demo.shared-only` | `retained-from-platform` | App-specific ConfigMap lacks this key |
| `demo.app-only` | `orders` | Provided only by the app-specific ConfigMap |
| `demo.secret-source` | `orders-v2` | Neither ConfigMap has this key; later Secret wins in 5.0.3 |
| `messaging.password` | Not logged | Provided only by the shared Secret |
| `payments.api-token` | Not logged | Provided only by the app-specific Secret |

Three experiments help verify the rules accurately:

1. Swap the two entries in `config.sources`: `demo.mode` becomes `shared`, `demo.timeout-seconds` becomes `10`; single-source keys remain intact.
2. Swap the two entries in `secrets.sources` on 5.0.3: `demo.secret-source` becomes `shared-v1`, while `demo.mode` is still decided by ConfigMaps.
3. Remove `demo.mode` from both ConfigMaps: only then can the Secret group decide that key, provided no higher-precedence external source exists.

Reordering resource blocks in the manifest file or re-applying Secrets after ConfigMaps will not produce those changes. You must modify the actual source configuration or underlying data.

## 6. RBAC Is a Prerequisite to Read Sources, Not Precedence

Before analyzing conflicts, ensure the application can actually read both resource types. Below are read permissions for the practice namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: precedence-reader
  namespace: precedence-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: precedence-reader
  namespace: precedence-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: precedence-reader
  namespace: precedence-lab
subjects:
  - kind: ServiceAccount
    name: precedence-reader
    namespace: precedence-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: precedence-reader
```

This Role grants read access to all ConfigMaps and Secrets in the namespace, matching the example's default batch-listing behavior. Listing names in `sources` does not automatically narrow RBAC down to just four resources. If you must restrict access to specific names, design both the reading mode and policy together for your exact version/client rather than merely adding `resourceNames` to a list-based policy. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

There are no write or `watch` permissions in this Role. Startup loading does not require deploying Configuration Watcher. If a source fails with `403`, that is a read-permission error; do not explain its missing values as a precedence rule.

Namespace also creates no automatic precedence. A resource in another namespace participates only if configured for selection and the application identity has permission to read that namespace.

## 7. Observing Results Without Printing Credentials

The hands-on app uses the config starter and web starter shown earlier. The following Java example prints keys marked non-sensitive and source names in the order Spring sees them:

```java
package com.example.precedence;

import java.util.List;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.CompositePropertySource;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.core.env.PropertySource;

@SpringBootApplication
public class PrecedenceApplication {

    public static void main(String[] args) {
        SpringApplication.run(PrecedenceApplication.class, args);
    }

    @Bean
    ApplicationRunner showPrecedence(ConfigurableEnvironment environment) {
        return args -> {
            for (String key : List.of(
                    "demo.mode", "demo.timeout-seconds",
                    "demo.shared-only", "demo.app-only",
                    "demo.secret-source")) {
                System.out.printf("%s=%s%n", key,
                        environment.getProperty(key));
            }
            System.out.println("PropertySources: highest to lowest precedence");
            for (PropertySource<?> source : environment.getPropertySources()) {
                printSourceNames(source, "  ");
            }
        };
    }

    private static void printSourceNames(PropertySource<?> source,
                                         String indentation) {
        System.out.println(indentation + source.getName());
        if (source instanceof CompositePropertySource composite) {
            for (PropertySource<?> child : composite.getPropertySources()) {
                printSourceNames(child, indentation + "  ");
            }
        }
    }
}
```

Expected key values with the initial dataset:

```text
demo.mode=production
demo.timeout-seconds=25
demo.shared-only=retained-from-platform
demo.app-only=orders
demo.secret-source=orders-v2
```

Exact `PropertySource` names vary by version and client. A composite can hold multiple child sources; looking only at the composite's name without expanding its children can miss the ordering you need to analyze. Additionally, a wrapper such as `configurationProperties` is not an independent new ConfigMap.

This code prints only values for an allowlisted set of keys and source names; it does not iterate and print every value inside Secrets. For sensitive keys, diagnose using source names, key presence, or secret-manager version identifiers rather than logging raw values.

### Running the Example on Kubernetes

Package the application and replace `image` below with your own image. Save the data resources and RBAC manifests to your own practice files and apply them before the Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: precedence-demo
  namespace: precedence-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: precedence-demo
  template:
    metadata:
      labels:
        app: precedence-demo
    spec:
      serviceAccountName: precedence-reader
      containers:
        - name: application
          image: registry.example.com/training/precedence-demo:1.0.0
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: kubernetes
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
```

The web starter starts an embedded server and keeps the process alive after `ApplicationRunner`; no HTTP endpoint is needed to read the lesson output. After applying the Deployment, wait for rollout and inspect logs:

```shell
kubectl -n precedence-lab rollout status deployment/precedence-demo
kubectl -n precedence-lab get pods -l app=precedence-demo
kubectl -n precedence-lab logs deployment/precedence-demo
```

With multiple replicas, read logs per Pod to correlate output with a specific instance. Changes to `application-kubernetes.yml` inside the image must be packaged into a new image and redeployed; editing them on a developer workstation does not update the running cluster application.

## 8. Prefixes Turn Overriding into Independent Keys

When two systems both use common keys like `url`, `username`, or `password`, sometimes the goal is to keep both values. In that case, change the property namespace rather than picking one winner.

With the two existing ConfigMaps, you can replace the ConfigMap sources section with:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        namespace: ${POD_NAMESPACE}
        include-profile-specific-sources: false
        sources:
          - name: platform-defaults
            explicit-prefix: platform
          - name: order-settings
            explicit-prefix: orders
```

This is a replacement snippet for the earlier `config` block; retain the import and enablement properties in the complete configuration. Once applied, the keys become:

| Resource and original key | Prefixed key | Value |
| --- | --- | --- |
| `platform-defaults`: `demo.mode` | `platform.demo.mode` | `shared` |
| `order-settings`: `demo.mode` | `orders.demo.mode` | `production` |
| `platform-defaults`: `demo.timeout-seconds` | `platform.demo.timeout-seconds` | `10` |
| `order-settings`: `demo.timeout-seconds` | `orders.demo.timeout-seconds` | `25` |

The two keys `platform.demo.mode` and `orders.demo.mode` do not compete with each other. However, **prefixes also change the contract that code reads**: `environment.getProperty("demo.mode")` does not automatically know to pick `orders.demo.mode`.

In this example, the two Secrets still supply the unprefixed key `demo.mode`. Therefore, after prefixing all ConfigMaps, reading `demo.mode` may pull the value from the Secret group. Update application code to the new keys or intentionally create a configuration layer mapping back to canonical names; do not merely enable prefixes and assume old behavior remains intact.

Prefix options follow their own resolution order:

1. `explicit-prefix` on a source entry specifies an exact prefix.
2. If no explicit prefix is set, `use-name-as-prefix` on the source entry overrides the group-level setting of the same name.
3. If the source entry specifies neither, the group-level `use-name-as-prefix` applies.

For example, `use-name-as-prefix: true` on `order-settings` produces keys like `order-settings.demo.mode`. An explicit prefix like `orders` decouples code from Kubernetes resource names. Prefix resolution is implemented in [ConfigUtils 5.0.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/ConfigUtils.java).

Secrets also support prefix options under `secrets.sources`. Assigning the same prefix to two sources that share original keys still leaves a conflict. Prefixes do not grant access permissions and do not automatically prepend the Kubernetes namespace to property names.

## 9. Multiple Secrets Can Produce a Mixed Credential Set

Per-key merging has a practical consequence. Suppose a platform Secret provides:

```text
database.username = account-a
database.password = password-a
```

A higher-precedence application Secret provides only:

```text
database.password = password-b
```

Under the example's order-preserving model, the application can end up with `account-a` paired with `password-b`. No automatic rule requires keys sharing a prefix to originate from a single Secret. Both strings are non-empty, yet the combination may fail authentication.

The right structure depends on the goal:

- If two Secrets represent two distinct systems, use distinct business keys or separate prefixes.
- If a specific Secret replaces the full credential set of one system, supply all related fields and manage them as a unit.
- During credential rotation, select the active source explicitly or switch references to the credential version through your deployment workflow rather than relying on names like `new` or creation time.

Validation like `@NotBlank` checks for data presence; it does not verify that username and password belong to the same credential pair. Similarly, a valid configuration value does not prove it came from the intended source.

For conflicts between ConfigMap and Secret, never put a default value for a sensitive key in a ConfigMap expecting a Secret to override it: on this loader path, ConfigMap has higher precedence. Partition key ownership cleanly—for example, ConfigMaps for timeouts and operating modes, Secrets for tokens and passwords.

## 10. Label Selectors Choose a Source Set, Not a Precedence Tier

A source entry can use labels to match multiple resources. Example partial declaration:

```yaml
sources:
  - labels:
      config-group: payment-clients
    use-name-as-prefix: true
```

One such YAML entry does not necessarily correspond to a single ConfigMap or Secret. If a selector matches multiple resources, distinguish **the order of entries in `sources`** from **how multiple matches inside a single selector entry are processed**.

Do not treat `kubectl get` display order, alphabetical names, or creation timestamps as an override contract for a selector. If two resources matching the same selector must form two business-ordered override layers, an explicit list of names is usually far easier to reason about. If you want to keep multiple independent configurations, prefix by resource name and inspect the resulting keys.

Label selector and prefix support for ConfigMaps and Secrets is documented in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html). In complex setups, verify the actual set of selected sources; a broader selector than intended can introduce extra sources before you even begin precedence analysis.

## 11. Profiles Can Change Both the Source Set and the Source List

### 11.1. Profile-Specific Resources Are an Expansion Dimension

When `include-profile-specific-sources` is enabled, the library can read additional profile-suffixed resources, such as `order-settings-prod` when the `prod` profile is active. A name ending in `-prod` does not activate that profile itself.

The main example disables this expansion for both ConfigMaps and Secrets so the four listed resources form an intentional set of layers. If re-enabled, include any derived resources in your analysis rather than looking only at names written directly in `sources`.

Do not deduce that every value from a profile-specific Secret beats a shared ConfigMap. Profiles participate in source selection and processing, while group ordering and full `Environment` precedence still apply. For a predictable structure, you can explicitly list shared sources followed by environment sources and keep automatic expansion disabled.

### 11.2. The `sources` List Itself Can Be Replaced Across Profiles

Also consider precedence of **the configuration that selects sources**. Suppose the base file declares:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        sources:
          - name: platform-defaults
          - name: order-settings
```

A higher-precedence profile file then declares:

```yaml
spring:
  cloud:
    kubernetes:
      config:
        sources:
          - name: order-settings-prod
```

Under Spring Boot's list-binding rules, the three sources are not concatenated by default. The list in the higher-precedence layer can replace the earlier list entirely, causing `platform-defaults` to disappear from the source set. If you need both shared and production configuration, redeclare the full list in the desired order at that layer. See the section on merging complex types in [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

This is a **missing source selection** issue, distinct from a shared source being read yet having its value overridden.

## 12. Do Not Conflate Loader Rules with Environment Variable Rules

Suppose the ConfigMap group yields `demo.mode=production`. The Deployment adds:

```yaml
env:
  - name: DEMO_MODE
    value: emergency
```

In the standard Config Data flow, an environment variable can override values from the Kubernetes import, so the application receives `emergency`. You do not need to reorder the ConfigMap list to explain that result.

Similarly, if `DEMO_MODE` is populated via `secretKeyRef`, the value comes from a Secret yet enters Spring in the role of an **environment variable**. Do not apply the loader's ConfigMap-beats-Secret rule to predict this case.

If a Secret is mounted and imported via `configtree:`, import order and Config Data document placement determine precedence. That is a different source structure than loading both groups via `kubernetes:`. Before comparing, write down the exact delivery path each value takes into the application.

Example environment variable adjustment on a running Deployment:

```shell
kubectl -n precedence-lab set env deployment/precedence-demo DEMO_MODE=emergency
kubectl -n precedence-lab rollout status deployment/precedence-demo
```

This command updates the Pod template and creates a new Pod. Once observation is complete, remove the override:

```shell
kubectl -n precedence-lab set env deployment/precedence-demo DEMO_MODE-
```

Each environment variable change modifies the Pod template and triggers a rollout; read logs from the new Pod to observe the fresh load.

## 13. Changing Precedence Does Not Mean Every Bean Updates Automatically

An application may keep using previously loaded configuration even after a ConfigMap or Secret was just edited. Modifying data in Kubernetes does not prove that `Environment` and every Java object updated simultaneously.

If using startup-only loading, redeploy the application after changing data or source policies. When multiple sources are edited independently, also do not assume the application's read is an atomic transaction across all those resources; a rollout can observe mismatched source versions.

If using Configuration Watcher, explicitly design change detection and refresh paths, then re-inspect both sources and effective values after the event. Add DiscoveryClient or LoadBalancer only when that design requires them. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

A `Ready` Pod indicates readiness according to its configured probe; it does not prove `demo.mode` came from the expected ConfigMap, or that every replica holds the same credential version. When tracking deployments, correlate non-sensitive configuration details with each Pod and startup instance.

## 14. Workflow for Tracing an Overridden Key

For any key producing an unexpected result, build a small table before editing data:

| Item to record | Example |
| --- | --- |
| Key read by code | `demo.mode` |
| Library version and loading mode | Spring Cloud Kubernetes 5.0.3, Config Data |
| Active profiles | `kubernetes` |
| Source list after binding | Two ConfigMaps, two Secrets as in section 4 |
| Namespace and read permissions | `precedence-lab`, `precedence-reader` identity |
| Key after prefixing | No prefix in the initial example |
| Kubernetes sources containing the key | All four resources |
| Sources outside Kubernetes loader | Is there a `DEMO_MODE`, JVM property, or arg? |
| Observed instance | Pod name and startup timestamp |

Then verify in order:

1. Confirm the sources are selected and read successfully. Check connection errors, `401`, `403`, wrong namespace, or wrong names before analyzing precedence.
2. Confirm prefixes and the final key name. A key existing under a different name is not a missing key.
3. Evaluate the outcome within each group using the exact version's rules.
4. Apply precedence between the ConfigMap group and Secret group for your loader path.
5. Check higher-precedence sources in `Environment` and binding behavior.
6. Check load time, refresh behavior, and the bean actually consuming the configuration.

Useful commands with the practice dataset:

```shell
kubectl -n precedence-lab get configmap platform-defaults -o yaml
kubectl -n precedence-lab get configmap order-settings -o yaml
kubectl -n precedence-lab get secret platform-credentials order-credentials
kubectl -n precedence-lab get deployment precedence-demo -o yaml
kubectl -n precedence-lab get pods -l app=precedence-demo
```

The Secret listing command here does not print credential contents. When diagnosing sensitive sources, preserve the distinction between confirming a resource exists, confirming the application identity has read access, and inspecting inner values through a controlled channel.

An operable design clearly states who owns each key group, which source provides defaults, which sources are allowed to override, and which library version enforces that policy. When a value changes, operations teams can trace the path from resource to bean without guessing from resource names or cluster creation order.
