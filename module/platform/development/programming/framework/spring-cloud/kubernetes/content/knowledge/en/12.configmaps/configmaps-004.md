# Rules for Selecting ConfigMaps by Application Name

In the **ConfigMap** chapter of **SPRING_CLOUD_KUBERNETES**, the application name is an input used to identify the configuration source. It is not a mechanism for finding every ConfigMap that "looks related" to a Pod.

When using Spring Cloud Kubernetes to load Config Data via the Kubernetes API, the application must determine the ConfigMap name and namespace before fetching data to populate the Spring Environment. Understanding this rule helps you avoid reading the wrong configuration, granting overly broad RBAC permissions, or enabling extra watcher components just to work around a naming mistake.

This lesson focuses on selecting sources by name. DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher can coexist in the application, but they have separate roles; discovering a Service does not prove the application selected the right ConfigMap.

## 1. Scope of the rule

The main examples assume the application uses a compatible set of Spring Boot, Spring Cloud, and Spring Cloud Kubernetes starter versions supporting Config Data with:

```yaml
spring:
  config:
    import: "kubernetes:"
```

The import line activates the corresponding loading path when the required library is on the classpath. The application name is used during source selection and does not replace configuring the loading mechanism.

Distinguish three ways of using ConfigMaps:

| Usage method | Who selects the ConfigMap? | Role of the application name |
| --- | --- | --- |
| Spring Cloud Kubernetes reads via API | Configuration loader based on source selection properties | Can serve as the default source name |
| Kubernetes mounts ConfigMap as a volume | Pod manifest specifies `configMap.name` | Does not automatically change volume source based on `spring.application.name` |
| Kubernetes injects data into container environment | Manifest specifies `configMapKeyRef` or `configMapRef` | Does not automatically select source by application name |

If a Pod mounts `checkout-settings` while Spring Cloud Kubernetes is configured to read `checkout-service`, those are two separate access paths. A successful mount does not make the API loader automatically switch to the mounted ConfigMap.

## 2. Naming rules for a single default source

When the `spring.cloud.kubernetes.config.sources` list is not declared, the naming rule can be understood in this order:

1. If `spring.cloud.kubernetes.config.name` is set, use that configured name.
2. If no specific config name is set, use `spring.application.name`.
3. If the application name is also unset, the default name is `application`.

Example:

| Input configuration | Base ConfigMap name selected |
| --- | --- |
| `spring.application.name=checkout-service` | `checkout-service` |
| Application name is `checkout-service`, `spring.cloud.kubernetes.config.name=checkout-settings` | `checkout-settings` |
| No application name set, no custom source name set | `application` |

"Base name" is the name before considering profile-specific sources if that feature is enabled. With multiple sources, inspect each item in the sources list rather than applying this table to the whole configuration.

A concise representation:

```text
If sources list is present:
    evaluate each declared source
If sources list is absent:
    config.name
        or spring.application.name
        or "application"
```

Do not rely on empty strings to trigger fallback branches. Declare a valid name or omit unused properties so the intent is clear.

### Name must match metadata.name

With an application configured as:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: shop
        include-profile-specific-sources: false
      secrets:
        enabled: false
```

The corresponding ConfigMap is:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-service
  namespace: shop
data:
  checkout.request-timeout: "2s"
  checkout.currency: "VND"
```

The example disables profile-specific sources to illustrate selecting a single base name in isolation. Secrets are disabled because this lesson only needs ConfigMaps.

Here, the object name to look up is `checkout-service`. The keys `checkout.request-timeout` and `checkout.currency` are data inside the object, not the ConfigMap name.

There is no rule that automatically appends `-config` or `-settings`, or turns a Deployment name into a config name. To read `checkout-service-config`, you must declare that name using the appropriate source selection mechanism.

## 3. Overriding the source name while keeping the application name unchanged

The application name serves multiple purposes across the system. Avoid changing `spring.application.name` just to match an existing ConfigMap if you want to preserve the current application identity.

Example:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        name: checkout-settings
        namespace: shop
        include-profile-specific-sources: false
      secrets:
        enabled: false
```

And the source:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  checkout.request-timeout: "3s"
```

Result:

- The Spring application identity remains `checkout-service`.
- The base ConfigMap to read is `checkout-settings`.
- Do not infer that the `checkout-service` ConfigMap is also read as a fallback source.
- If `checkout-settings` is missing, behavior depends on the missing-source policy; do not assume it will automatically look up another ConfigMap.

Overriding the source name decouples application naming conventions from configuration management conventions. It also makes changing the source name an explicit change in deployment configuration.

## 4. Deployment names, Service names, and labels do not replace the application name

A workload can have several different names:

```text
Deployment: checkout-backend
Service: checkout-api
Pod: checkout-backend-<replicaset>-<suffix>
Container: app
spring.application.name: checkout-service
Specified ConfigMap: checkout-settings
```

These differing names do not conflict as long as references are configured properly.

| Name or label | Primary purpose | Automatically becomes ConfigMap name under default rules? |
| --- | --- | --- |
| `spring.application.name` | Spring application identity | Yes, when config name is not overridden and no sources list is used |
| `Deployment.metadata.name` | Deployment identity | No |
| `Service.metadata.name` | Service identity and service addressing | No |
| Pod name | Identifies a single Pod | No |
| Container name | Identifies a container inside a Pod | No |
| Label `app: checkout-service` | Selecting and organizing objects | Does not automatically drive name-based selection |
| Image name | Specifies the container image | No |

Spring Cloud Kubernetes can support label-based source selection when configured for that mode. That is a different selection mechanism; it does not mean any arbitrary `app` label is automatically used in name-based configuration.

Similarly, DiscoveryClient may find `checkout-api` or a target Service, but discovery results do not automatically change the ConfigMap name that Config Data looks up.

## 5. Declaring sources when explicit source specification is needed

If an application needs multiple ConfigMaps, declare a sources list instead of trying to pack multiple names into `spring.application.name`.

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        include-profile-specific-sources: false
        sources:
          - name: platform-shared
            namespace: shop
          - name: checkout-settings
            namespace: shop
      secrets:
        enabled: false
```

The example specifies two intentional sources:

```text
ConfigMap/shop/platform-shared
ConfigMap/shop/checkout-settings
```

In this list, each `sources[].name` specifies the name of its corresponding source. `spring.application.name` is not used to replace explicitly declared names.

Practical principles:

- Declare both name and namespace in deployment examples where transparency is needed.
- Do not leave a source name blank and guess which field it will inherit from; if relying on per-element defaults, verify the behavior of your library version.
- Do not assume `config.name` is an extra ConfigMap always appended alongside the `sources` list.
- Do not assume the application automatically reads every ConfigMap sharing the same prefix.
- Distinguish selecting the source list from duplicate-key precedence rules after the sources are read.

### Selecting sources does not finish determining the effective value

Suppose `platform-shared` and `checkout-settings` both contain `checkout.request-timeout`. Knowing both source names is not enough to skip asking which source overrides which.

Source processing order, profile-specific sources, and other Spring Boot configuration layers can all affect the effective value. If a property is also set via an environment variable, the value from the ConfigMap might not be the final value.

In exercises practicing name-based selection, give each source non-overlapping keys:

```text
platform-shared:
    platform.region

checkout-settings:
    checkout.request-timeout
    checkout.currency
```

This way, you can prove that the sources were read without simultaneously solving an override puzzle. If intentional overrides are needed, design and test those rules separately.

## 6. Namespace is part of the source address

A ConfigMap name is only unique within a namespace. The following two objects are independent sources:

```text
ConfigMap/shop-dev/checkout-service
ConfigMap/shop-prod/checkout-service
```

Therefore, the input identifying a source is not just the name, but:

```text
object kind + namespace + metadata.name
```

For explicitly declared sources, read the namespace directly on each source. For the default source, check `spring.cloud.kubernetes.config.namespace` and the client's namespace resolution mechanism when not directly configured. Do not assume the namespace is always `default`.

For example, the configuration:

```yaml
spring:
  application:
    name: checkout-service
  cloud:
    kubernetes:
      config:
        namespace: shop-prod
```

expresses the intent to read the production source in the `shop-prod` namespace, provided the import path and other prerequisites are configured. A ConfigMap of the same name in `shop-dev` does not substitute for a missing object in `shop-prod`.

### Cross-namespace sources

With the API approach, an application can be designed to read from another namespace if client configuration and RBAC allow it. This must be an intentional choice with an evaluation of access scope.

For a ConfigMap volume referenced directly inside a Pod, the source is referenced within the Pod's namespace. Do not apply API-based cross-namespace reading capabilities to standard Pod volume references.

Do not change the namespace to wherever a "readable" ConfigMap happens to sit just to make errors go away if that belongs to another environment. First, identify the exact source the application is supposed to use.

## 7. Profiles can expand the set of names to read

The application name is not the only factor when profile-specific sources are enabled. Spring Cloud Kubernetes has a mechanism to check ConfigMaps suffixed with active profiles.

Example with base name `checkout-service` and profile `prod`:

```text
Base source:             checkout-service
Profile-specific source: checkout-service-prod
```

Illustrative configuration:

```yaml
spring:
  application:
    name: checkout-service
  profiles:
    active: prod
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: shop
        include-profile-specific-sources: true
      secrets:
        enabled: false
```

If you override the base name to `checkout-settings`, the profile-specific source is derived from that base name:

```text
checkout-settings
checkout-settings-prod
```

Do not continue assuming `checkout-service-prod` just because the application name is still `checkout-service`.

When multiple profiles are active, the source set can expand further for each profile. Precedence among sources should not be guessed from name ordering in Kubernetes; examine the loading configuration and the behavior of the version in use.

### A profile is not a namespace

The `prod` profile does not automatically switch the namespace from `shop` to `shop-prod`. The two parameters answer two different questions:

| Parameter | Question |
| --- | --- |
| Namespace | Which Kubernetes scope should objects be read from? |
| Profile | Which additional configuration variants should be loaded for the active Spring context? |

There is also no default conversion from a Pod label `environment: prod` to an active Spring profile. If you want to link the two concepts, configure it explicitly in the deployment pipeline.

### When should profile-specific sources be disabled?

Set `include-profile-specific-sources: false` when you want the source name set to consist strictly of the selected names, such as in exercises using explicitly named ConfigMaps without profile variants.

When re-enabling it, additionally check:

- Which ConfigMap names might be read?
- Do those objects already exist?
- Do access permissions cover the client's operations?
- When a profile-specific source is absent, how does the missing-source policy behave?
- Are any keys overridden unintentionally?

Do not treat the absence of a profile-specific ConfigMap as a reason to automatically search for another similar-looking name.

## 8. Providing the application name early enough

The loader needs the source name before it can fetch the ConfigMap content. Therefore, source-locating information must be present early enough in startup configuration.

Common choices include:

- `application.yml` packaged with the application.
- Environment variables in the deployment manifest.
- Command-line arguments per operational procedures.
- A local configuration loaded at the appropriate stage.

Example container environment snippet:

```yaml
env:
  - name: SPRING_APPLICATION_NAME
    value: checkout-service
  - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAME
    value: checkout-settings
  - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAMESPACE
    value: shop
```

Assuming no other configuration layers override these values, the base source is `ConfigMap/shop/checkout-settings`.

Do not place `spring.application.name=checkout-service` solely inside the `checkout-service` ConfigMap and expect the loader to know where to find it. Before the first read, that content is not yet available to solve source selection.

Setting the name inside a `@PostConstruct` bean or `ApplicationRunner` is also too late to control Config Data loading that already ran during startup.

### Watch out for overriding layers

If the packaged file sets the application name to `checkout-service` but the manifest sets `SPRING_APPLICATION_NAME=order-worker`, inspect the effective value at the source-selection stage.

In Spring Boot's standard configuration order, environment variables can override Config Data. If `config.name=checkout-settings` is still explicitly set, changing the application name does not automatically change that base ConfigMap name.

When diagnosing, inspect all three effective values:

```text
spring.application.name
spring.cloud.kubernetes.config.name
spring.cloud.kubernetes.config.sources
```

Then check namespace and profiles, rather than looking at only a single configuration file in the repository.

## 9. Inner key names do not determine the object name

A ConfigMap has two layers of information to distinguish:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  application.yaml: |
    checkout:
      request-timeout: 2s
```

Here:

- `metadata.name=checkout-settings` is the object name for source selection.
- `application.yaml` is a data key holding configuration content.
- `checkout.request-timeout` is a property represented in the YAML document.

The presence of the `application.yaml` key does not rename the object to `application`. The loader must select the right ConfigMap first, then process its data according to supported rules.

Similarly, changing a key from `checkout.request-timeout` to `order.request-timeout` does not shift source selection from `checkout-settings` to a ConfigMap named `order`.

When a property is missing from Environment, separate two questions:

1. Was the right ConfigMap object read?
2. Does that object's content have the right structure and property names expected by the application?

Do not keep changing source names to fix what is actually a content or binding issue.

## 10. Naming rules must go hand in hand with RBAC

Selecting `ConfigMap/shop/checkout-settings` correctly does not guarantee the application can read the source. The ServiceAccount used by the client must be granted permissions for the actual operations performed.

Distinguish these situations:

| Situation | Nature of issue | What to check |
| --- | --- | --- |
| ConfigMap does not exist at target name/namespace | No source at the selected address | Manifest creating the source and locating configuration |
| Client receives permission denied | Identity lacks permission for the operation | ServiceAccount, Role, RoleBinding, namespace scope |
| Cannot connect to Kubernetes API | Unable to reach source reading path | Client config, certificates, networking |
| Source read succeeds, but key is missing | Source exists; data does not satisfy application | Key names, document format, binding, and validation |

Do not grant permission to read all Secrets to solve a ConfigMap reading error. ConfigMap and Secret are distinct resources with different sensitivity levels.

Once the source set is clear, you can design narrower access scopes. However, knowing the object name does not mean the library will strictly call only the `get` API. The client or watch mode may require `list` or `watch`.

If using RBAC restricted by `resourceNames`, verify against the exact operations and conditions of the actual API calls. Do not assume a name-restricted rule automatically filters every list call.

When enabling profile-specific sources, evaluate variant names in your permission policy as well. When adding Configuration Watcher, review the watcher component's identity and permissions separately rather than granting all of those permissions to the application by default.

## 11. A missing source does not mean automatically searching for fallback names

Name fallback rules exist to **determine a name when no input is declared**, not as a retry list trying every existing object in turn.

Example:

```text
spring.application.name = checkout-service
config.name = checkout-settings
```

If `checkout-settings` does not exist, do not expect the loader to automatically fall back to `checkout-service`, and then to `application`.

Likewise, if `spring.application.name` is already set, the existence of a ConfigMap named `application` does not automatically turn it into a shared source that is always loaded. To use a shared source, declare it intentionally in `sources` or an appropriate configuration mechanism.

Behavior when a source is missing may be ignoring, warning, retrying, or failing startup depending on options and library version. Regardless of the policy chosen, the application still needs to validate required properties.

Do not judge source selection solely by "the Pod didn't crash." The Pod could be running with default values, environment variables, or another source. You need evidence of the effective data.

## 12. Changing the source name is a startup configuration change

Suppose version one uses `checkout-settings-v1` and a new version needs `checkout-settings-v2`.

Creating the `checkout-settings-v2` ConfigMap does not automatically switch a running application to the new source. The application still holds the configuration and bean graph built during the previous load, unless you have designed an update mechanism that genuinely supports changing the source set.

A controllable workflow is:

1. Create the new source with the intended name and namespace.
2. Verify the content and required access permissions.
3. Update the source name in startup configuration or the Pod template.
4. Roll out so new instances load the new source.
5. Monitor startup and readiness before allowing full traffic.
6. Clean up the old source only when no workloads still depend on it.

Configuration Watcher is not a heuristic mechanism that guesses a new ConfigMap sharing a prefix with the old source should replace the old source. Watching for changes and selecting the source set are two separate responsibilities.

If you change `spring.application.name` rather than only changing `config.name`, check other components that also use the application identity. Changing a Spring property also does not automatically rename `metadata.name` of a Kubernetes Service or Deployment.

## 13. Practice exercise: predict the source before running

In the `shop` learning namespace, prepare ConfigMaps containing only non-secret data:

| ConfigMap name | Marker property |
| --- | --- |
| `application` | `training.config-origin=fallback-source` |
| `checkout-service` | `training.config-origin=application-name-source` |
| `checkout-settings` | `training.config-origin=explicit-name-source` |

For the first trials, disable profile-specific sources and do not declare `sources`. Do not set `training.config-origin` via environment variables or other overriding sources.

Each time you change the locating configuration, trigger a fresh startup to observe clearly.

| Trial | Application name | Custom source name | Expected base source |
| --- | --- | --- | --- |
| 1 | `checkout-service` | Not set | `checkout-service` |
| 2 | `checkout-service` | `checkout-settings` | `checkout-settings` |
| 3 | Not set | Not set | `application` |
| 4 | `checkout-service` | `missing-settings` | `missing-settings`, without automatically switching to another object |

For trial 3, remove the application name from every effective configuration layer, including environment variables and command-line arguments. Deleting one line in the packaged file is not enough if the manifest still sets the value.

For trial 4, do not assume every application stops in the same way. Observe the missing-source policy and the application's validation; what needs to be proven is that the marker value from another fallback name does not appear automatically.

### Extending to sources and profiles

After confirming single-source selection:

- Declare two sources `platform-shared` and `checkout-settings` with different marker keys, such as `training.shared-origin` and `training.app-origin`.
- Confirm both keys are present without one source overriding and hiding the evidence.
- Create `checkout-settings-prod`, enable the `prod` profile and profile-specific sources.
- Verify that both the base name and variant were evaluated properly, and check the permission policy for any resulting operations.
- Switch the namespace to another learning namespace to prove that the same name does not mean the same object.

When recording results, log only non-secret marker keys. Do not dump the entire Environment because the application might simultaneously hold Secrets from other sources.

## 14. Diagnostic workflow when reading the wrong ConfigMap or failing to read

Follow these steps in order to avoid changing multiple factors at once:

1. **Confirm the loading path:** Config Data API, volume, or environment variable?
2. **Confirm the mechanism is enabled:** matching starter, import, and ConfigMap feature enabled.
3. **Inspect the sources list:** if `sources` is present, read every explicit name and namespace.
4. **If no sources list:** check `config.name`, then `spring.application.name`, then default `application`.
5. **Check profiles:** are any variants added to the name set?
6. **Pin down the source address:** object kind, namespace, name.
7. **Check permissions and access path:** use the client's exact identity.
8. **Check content after selecting the source:** do the keys exist and get parsed properly?
9. **Check effective values:** is another configuration layer overriding them?
10. **Check the update lifecycle:** has the running instance actually reloaded or rolled out?

If the source is read successfully yet readiness still fails, continue checking binding, value constraints, and dependent resources. Do not conclude every Pod health failure is caused by the ConfigMap name.

Name-based selection rules establish a clear contract between application and deployment: which objects the application needs, in which namespace, and from what point in time. When that contract is declared early enough and is verifiable, you only need to enable the Spring Cloud Kubernetes features that genuinely serve your configuration reading, discovery, load balancing, or change-watching needs.
