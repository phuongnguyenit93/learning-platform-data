# Required and Optional Loading When a Configuration Source Is Absent

In the **Config Data Loading** chapter of the **Spring Cloud Kubernetes (SPRING_CLOUD_KUBERNETES)** module, this lesson answers an operational question: should an application halt startup or continue using default values when it does not receive configuration from Kubernetes?

An order service might run with a default UI banner if a cosmetic ConfigMap is missing. However, the service should not accept orders without knowing its processing region or item count limit. Therefore, deciding what is "required" must be tied to application requirements rather than solely relying on the presence or absence of the `optional:` prefix.

The examples use the Config Data mechanism of Spring Boot and Spring Cloud Kubernetes; they do not combine with the legacy bootstrap mechanism. For API reads, the examples and observations about nonexistent sources are scoped to **Spring Cloud Kubernetes 3.3.3, Fabric8 client**. When applying this to a project, choose compatible Spring Boot and Spring Cloud BOMs, and verify the behavior of the specific version and client in use. How to enable Config Data with `spring.config.import` and the requirement to choose one of the two mechanisms are described in the [Spring Cloud Kubernetes 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 1. Identify Exactly What Is Missing

The phrase "no configuration" can refer to several different situations:

| Situation | Example | What to decide or check |
| --- | --- | --- |
| Missing Config Data location or resource | Imported file is not mounted | Is the location allowed to be absent? |
| Missing Kubernetes object by lookup name | No ConfigMap `orders-required` in namespace `config-data-lab` | Does the loader treat it as an empty source or raise an error? |
| Object exists but key is missing | ConfigMap exists, missing `app.orders.region` | Does the application have a default or validation for this key? |
| Not permitted to read | ServiceAccount lacks `list configmaps` permission | Fix RBAC and access-error handling policy |
| Cannot reach API server | Timeout, DNS error, or TLS error | Diagnose connectivity; consider bounded retries |
| Data exists but is invalid | `app.orders.max-items=abc` or negative number | Fix data; check type conversion and business constraints |
| Reading wrong scope | Wrong namespace, name, or profile | Verify lookup target before concluding the source is missing |

An existing source is not guaranteed to contain complete data. Conversely, an application might still have sufficient data via environment variables even when the ConfigMap does not exist. You must define whether the intended contract is **requiring valid values** or **requiring a specific Kubernetes object to exist**.

For example, "must know the processing region" is a requirement on values. "Each release must reference an approved ConfigMap name and version" is also a deployment requirement; validating a Java property does not prove the identity of the object that supplied it.

## 2. Three Policy Layers to Keep Separate

There are three questions to answer in order:

1. **Is the location allowed not to exist?** This is the scope of `optional:` in Config Data, when the resolver or loader reports a corresponding not-found condition.
2. **Should an error reading a Kubernetes source fail startup?** With Spring Cloud Kubernetes, check `config.fail-fast`, `secrets.fail-fast`, and retry settings for each source type.
3. **Is the final set of values complete and valid?** The application must validate essential properties after configuration has been aggregated.

The following diagram illustrates the design decision, not a promise that all clients classify errors identically:

~~~mermaid
flowchart TD
    A["Start configuration loading"] --> B{"Source readable?"}
    B -->|Yes| C["Merge properties"]
    B -->|No| D{"Absent source acceptable?"}
    D -->|Yes| E["Use remaining sources and safe defaults"]
    D -->|No| F["Halt startup"]
    E --> C
    C --> G{"Essential properties valid?"}
    G -->|Yes| H["Continue startup"]
    G -->|No| F
~~~

In this design, continuing startup is acceptable only when the application still operates correctly with the remaining data. "The Java process has not exited" is not enough to conclude the service can receive traffic.

## 3. Understand `optional:` with a File Source First

With a directly imported file, the difference is clear:

~~~yaml
spring:
  config:
    import: "file:/etc/order-policy/policy.properties"
~~~

If this required file does not exist, Config Data loading fails.

To allow the file to be absent:

~~~yaml
spring:
  config:
    import: "optional:file:/etc/order-policy/policy.properties"
~~~

The `optional:` prefix attaches to that location. Spring Boot describes this mechanism under [Optional Locations](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.optional). It does not invent default values for application keys. An absent file is skipped, yet a required property still lacking a value must still be caught at the configuration validation layer.

Do not use `spring.config.on-not-found=ignore` as an application-wide default: ignoring not-found errors globally has a broader blast radius than marking a single location optional.

Also do not treat `optional:` as a way to fix malformed YAML, values that fail integer conversion, or invalid business configuration. Allowing a missing source and accepting bad data are two different policies.

## 4. Applying to `kubernetes:`: Be Careful with What "Required" Means

Two common declarations are:

~~~yaml
spring:
  config:
    import: "kubernetes:"
~~~

and:

~~~yaml
spring:
  config:
    import: "optional:kubernetes:"
~~~

Enclose strings containing `:` in quotes when writing YAML. ConfigMap name, namespace, and source type selection are configured via the corresponding Spring Cloud Kubernetes properties; do not invent syntax such as `kubernetes:configmap-name` for this lesson's examples.

### 4.1. Omitting `optional:` Does Not Guarantee a Named ConfigMap Must Exist

For sources looked up by name in Spring Cloud Kubernetes 3.3.3/Fabric8, the ConfigMap reading path can return empty data when no matching object is found. `NamedSourceData` handles an empty set of matched names with an empty source, and `KubernetesConfigDataLoader` retrieves PropertySources from the locator.

From that source code, we can infer: simply declaring `spring.config.import="kubernetes:"` is not enough to guarantee "if the named ConfigMap is missing, the application will definitely halt." This observation applies to the stated version and read path, not as a universal rule across all releases. See [NamedSourceData at tag v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/NamedSourceData.java) and [KubernetesConfigDataLoader at tag v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/KubernetesConfigDataLoader.java).

Therefore, a reliable mandatory policy must state explicitly:

- Which source, name, and namespace to load from.
- Whether an error reading the source should halt startup.
- What values or constraints essential properties must satisfy.
- Whether environment variables or other sources are allowed to supply those properties.

If the deployment contract requires the existence of the ConfigMap object itself, add an object check in the deployment pipeline or a purpose-built source check. Do not use an implicit default value as a substitute for that requirement.

### 4.2. `fail-fast` Handles Source Loading Errors, Not Validation

Example ConfigMap reading policy:

~~~yaml
spring:
  cloud:
    kubernetes:
      config:
        fail-fast: true
        retry:
          enabled: false
~~~

The full property is `spring.cloud.kubernetes.config.fail-fast`. Documentation notes the default is `false`; set `true` so ConfigMap loading errors cause startup to fail. The example disables retry to make errors easier to observe in the lab. See [ConfigMap configuration and fail-fast](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

Do not equate "no matching object exists" with "the API call threw an exception." In the analyzed read path, the former can produce an empty source, whereas the latter goes through error handling.

If enabling retry later, include the supporting dependencies matching your version and configure a finite attempt count and wait interval. Retry suits transient errors; it will not create a ConfigMap or grant missing permissions.

### 4.3. Place Policy Configuration Where the Application Can Read It First

Options needed to locate and read the source must be available before that read occurs. Put `spring.config.import`, source name, namespace, `fail-fast`, and retry choices in configuration packaged with the application or in an appropriate startup source.

For example, do not put `fail-fast: true` solely inside the very ConfigMap the application cannot yet read and expect that value to govern the first failed read.

## 5. Scenario A: Order Configuration Is Required

Suppose `order-service` requires:

| Property | Contract |
| --- | --- |
| `app.orders.region` | Must be a non-blank string |
| `app.orders.max-items` | Must be an integer from 1 to 100 |
| Expected source | ConfigMap `orders-required` |
| Lab namespace | `config-data-lab` |
| API call error | Must fail startup |
| Defaults for the two properties | None set in the required scenario |

This is the example's contract. Each system must choose constraints based on real business needs; the limit of 100 is not a Spring or Kubernetes limit.

### 5.1. Lab Prerequisites

The sample application uses Java 17 or later, Spring Boot 3.x compatible with Spring Cloud Kubernetes 3.3.3 via an appropriate BOM, and the following two dependencies. The XML snippet illustrates only the dependency entries, not a complete build file:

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

The lesson needs only configuration features. There is no need to add DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher to demonstrate initial loading. Add those features only when deployment requirements call for them.

### 5.2. Application Configuration

Contents of `application.yaml` for Scenario A:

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
        name: orders-required
        namespace: config-data-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false
~~~

The example reads a single ConfigMap by name and does not search for extra profile-specific sources. Disabling Secrets keeps the observation scope clean: no unnecessary Secret API calls occur.

Name and namespace are written explicitly so typos are not masked by source-name inference. How ConfigMaps are selected via `config.name`, `spring.application.name`, and the `sources` list is described in the [ConfigMap source documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

### 5.3. Validate Properties at Startup

Create a bound and validated configuration type:

~~~java
package example.orders;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.orders")
public record OrderPolicyProperties(
        @NotBlank String region,
        @NotNull @Min(1) @Max(100) Integer maxItems) {
}
~~~

Register it by scanning `@ConfigurationProperties` in the application package:

~~~java
package example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Using `Integer` with `@NotNull` distinguishes missing `max-items` from a supplied number. `@Min` and `@Max` check the value range; `@NotBlank` rejects null, empty, or whitespace-only strings.

In this example, the configuration bean is registered at startup, the validation dependency is on the classpath, and checking is not deferred via lazy initialization. As a result, missing essential properties are detected during application context creation.

Validation checks the **final values**. If an environment variable or another valid source already supplies all required properties, the application can start even if the expected ConfigMap does not exist. If the policy forbids this, add a source verification policy rather than inferring it from validation results.

### 5.4. Data to Supply

Corresponding ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-required
  namespace: config-data-lab
data:
  app.orders.region: "vn-south"
  app.orders.max-items: "20"
~~~

Values in `data` are written as strings. Both keys are used directly to bind into `OrderPolicyProperties`.

When practicing, apply the namespace and RBAC from Section 7, create the ConfigMap, and run the application image with the appropriate ServiceAccount. Do not set these two values as environment variables during the missing-source test, as they would alter the observed outcome.

## 6. Scenario B: Optional Source with Safe Defaults

In a standalone training environment, the application is allowed to use the `training` region and at most 10 items. The ConfigMap provides only UI customization. This is an intentional choice for the lab, not a default to use when a real order system loses configuration.

Replace the entire `application.yaml` from Scenario A with the following template when testing Scenario B; do not merge the two templates into duplicate `spring` keys:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import: "optional:kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: order-display
        namespace: config-data-lab
        include-profile-specific-sources: false
        fail-fast: true
        retry:
          enabled: false
      secrets:
        enabled: false

app:
  orders:
    region: "training"
    max-items: 10
  ui:
    banner: "Learning environment"
    promotion-enabled: false
~~~

Keeping `fail-fast: true` is intentional: a missing named source may fall back to defaults in the described read path, while an API access error should not be treated as a normal deployment.

With the version/client in this lesson, a missing `order-display` ConfigMap can return an empty source; the lab defaults still satisfy validation. This does not prove that `optional:` alone catches and ignores every API server error.

A UI ConfigMap might provide:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-display
  namespace: config-data-lab
data:
  app.ui.banner: "Config Data Lab"
  app.ui.promotion-enabled: "false"
~~~

Under Config Data precedence rules, imported values can override values in the document declaring the import; environment variables can still override Config Data. Therefore, when inspecting the banner, you must know both the in-image configuration and the Pod's environment variables. See [Kubernetes PropertySource precedence](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html#_property_source_precedence).

Avoid creating "false safety" defaults, such as picking a real production processing region on config loss or enabling a business-impacting feature flag by default. A default is appropriate only when the application owner has confirmed that behavior is right for the target environment.

## 7. RBAC for the API ConfigMap Lab

Reading via API and reading mounted files are two distinct paths. In the API lab, the application uses a dedicated ServiceAccount and permissions in the lab namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-data-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-config-reader
  namespace: config-data-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-configmap-reader
  namespace: config-data-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-configmap-reader-binding
  namespace: config-data-lab
subjects:
  - kind: ServiceAccount
    name: order-config-reader
    namespace: config-data-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-configmap-reader
~~~

The snippet to place in the Deployment's Pod template is:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: order-config-reader
~~~

This is an excerpt to integrate into your application Deployment, not a complete Deployment manifest.

The Fabric8 3.3.3 read path lists ConfigMaps in the namespace before filtering by name, so the lab includes `list` permission even though the application specifies a concrete name. See [Fabric8ConfigUtils at v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8ConfigUtils.java). Do not restrict the Role with `resourceNames` and assume an unfiltered list call will work.

The lab demonstrates only initial configuration loading, so the Role does not grant Secret read permissions or Discovery permissions. If enabling change-watching later, evaluate `watch` permissions based on actual runtime behavior. The relationship between dependencies and resource permissions is documented in [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

Under an administrative account with appropriate impersonation permissions, you can verify intended permissions with:

~~~shell
kubectl auth can-i list configmaps --namespace=config-data-lab --as=system:serviceaccount:config-data-lab:order-config-reader
kubectl auth can-i get configmaps --namespace=config-data-lab --as=system:serviceaccount:config-data-lab:order-config-reader
~~~

A `yes` result only verifies authorization for the queried identity. It does not prove the Pod uses that ServiceAccount, looked up the right source name, or received the needed values.

## 8. Secrets and Volumes: Two Different Meanings of "Optional"

### 8.1. If Reading Secrets via Spring Cloud Kubernetes

Secret error policies have their own properties:

~~~yaml
spring:
  cloud:
    kubernetes:
      secrets:
        enabled: true
        enable-api: true
        name: order-credentials
        namespace: config-data-lab
        fail-fast: true
        retry:
          enabled: false
~~~

This is configuration for a separate option; it does not need to be enabled in the two ConfigMap labs above. If using this option, you must grant appropriate Secret permissions. Do not assume `config.fail-fast=true` applies to Secrets.

The documentation recommends considering mounted Secrets instead of opening Secret read permissions via the API; see [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html). Regardless of how Secrets are delivered, the application still needs to validate required credentials. Do not use dummy passwords or empty strings to turn a missing Secret into a "successful" startup.

### 8.2. If Mounting a ConfigMap as Files

Suppose the Pod includes the following volume section:

~~~yaml
spec:
  containers:
    - name: order-service
      image: your-registry/order-service:lab
      volumeMounts:
        - name: display-config
          mountPath: /etc/order-display
          readOnly: true
  volumes:
    - name: display-config
      configMap:
        name: order-display-file
        optional: true
~~~

This is a Pod spec excerpt; replace the image and integrate it into a complete manifest when practicing. If the ConfigMap has key `display.properties`, its content appears as `/etc/order-display/display.properties`.

Corresponding Spring configuration:

~~~yaml
spring:
  config:
    import: "optional:file:/etc/order-display/display.properties"

app:
  ui:
    banner: "Learning environment"
~~~

Here, two parties make decisions:

| Setting | Enforcer | Role |
| --- | --- | --- |
| `configMap.optional: true` | Kubernetes/kubelet | Allows referencing an absent ConfigMap; the volume directory may be empty |
| `optional:file:...` | Spring Boot | Allows the imported file not to exist |

Setting the prefix in Spring alone will not let the container bypass a Kubernetes error mounting a required volume source. Conversely, allowing an empty volume alone will not make Spring skip a missing required import file. Kubernetes describes these cases under [Optional references and Optional ConfigMaps](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/#optional-references).

For a Secret volume, the volume source property uses `secretName`:

~~~yaml
volumes:
  - name: order-credentials
    secret:
      secretName: order-credentials
      optional: false
~~~

By default, Kubernetes requires non-optional Secrets to exist before the container starts; see [Optional Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#optional-secrets). This condition is enforced by the kubelet before or outside Java's Config Data loading.

If you only need to read mounted files via `file:` or `configtree:`, evaluate Spring Boot's built-in capabilities before adding a Kubernetes client to the application. Feature choice should follow actual needs for API reading, discovery, load balancing, or configuration updates.

## 9. Observation Matrix for the Two API Scenarios

The outcomes below are **lab expectations** for the configuration and version scope in this lesson. Run each scenario in the lab namespace with the right ServiceAccount. To observe missing configuration, do not re-supply the tested keys via environment variables or startup arguments.

| Run | Input change | Expectation |
| --- | --- | --- |
| A1 | ConfigMap `orders-required` has both valid keys | Application passes configuration validation |
| A2 | No `orders-required`, no other source supplies the two keys | Source may be empty; validation fails application startup |
| A3 | ConfigMap has only `app.orders.region` | Validation detects missing `maxItems` |
| A4 | `app.orders.max-items` has value `abc` | Binding fails because it cannot convert to integer |
| A5 | `app.orders.max-items` equals `0` | Binding may convert the type, but validation rejects the value |
| A6 | ServiceAccount loses ConfigMap list permission | API read error; `fail-fast=true` fails startup |
| B1 | No `order-display`, API still reads namespace | Application uses lab defaults and passes validation |
| B2 | `order-display` exists with a valid banner | Imported source provides the custom banner |
| B3 | `optional:kubernetes:` is set but read permission is denied | Do not treat `optional:` as a startup guarantee; handled by error and fail-fast |
| B4 | Defaults exist, but a higher-precedence source supplies an invalid number | Defaults cannot rescue an invalid override; configuration check still fails |

For file sources, test the two variants in Section 3 separately: with the same missing file path, the required version must stop at Config Data while the optional version proceeds to subsequent checks.

If observed behavior differs from expectations, record the Spring Boot version, Spring Cloud Kubernetes version, client type, active profiles, source name, namespace, and the list of sources capable of supplying the same key. These details help distinguish version differences from leftover environment variables from a prior run.

## 10. Diagnose via Logs, Events, and Pod Health

Use the following read commands, replacing `POD_NAME` with your application Pod:

~~~shell
kubectl get configmap orders-required --namespace=config-data-lab
kubectl get pod POD_NAME --namespace=config-data-lab -o wide
kubectl describe pod POD_NAME --namespace=config-data-lab
kubectl logs POD_NAME --namespace=config-data-lab --container=order-service
kubectl logs POD_NAME --namespace=config-data-lab --container=order-service --previous
~~~

The `--previous` flag has data only when a previous container instance existed and its logs are still available.

Read evidence by layer:

- **No Java logs, Events report mount or configuration reference errors:** check Pod spec, ConfigMap/Secret, namespace, and optionality of Kubernetes references.
- **Java logs report Forbidden:** check ServiceAccount and RoleBinding; an existing ConfigMap does not mean the application has permission to read it.
- **Logs show timeout or TLS errors:** check network connectivity and client configuration before changing mandatory policy.
- **Binding or validation error:** the source may have been read successfully but lacks a key or contains an invalid value.
- **Application runs but values remain defaults:** check source name, profile, namespace, and precedence order of sources sharing the same key.

Do not use `Running` status alone to confirm correctness. In the required scenario, confirm the application stops when essential configuration is missing. In the optional scenario, confirm the application exhibits the defined default behavior and readiness reflects real serving capability.

Readiness and liveness serve different purposes. Do not turn the absence of an optional UI ConfigMap into a reason for continuous restarts. Conversely, do not report ready when the application has not satisfied its business configuration contract.

When recording results, log only source names, scopes, and necessary verification status. Do not print passwords, tokens, or full Secret contents to prove loading succeeded.

## 11. A Source Appearing After Startup Does Not Mean Java Received the Change

An optional source may be absent when a Pod starts and appear later. You must separately define how the application picks up new configuration.

Config Data primarily addresses configuration loading at startup. If a file inside a volume is updated by Kubernetes, do not assume Java beans automatically re-bind. You can choose a rollout/restart in your deployment workflow, or design an appropriate refresh mechanism.

Spring Cloud Kubernetes Configuration Watcher is an option for change notification and refresh; it is not a prerequisite for using `optional:`. The documentation explains the difference between updated volume files and refreshing a Spring application context in [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Applications needing configuration only at initial startup can choose a clean deployment workflow without adding a Watcher. If using refresh, redefine how new values are validated and how invalid configuration is handled, rather than relying solely on startup checks.

## 12. Completion Criteria for a Configuration Loading Policy

A policy is ready for deployment when operations and development teams agree on the following points:

- Each source is identified by a concrete reading mechanism, name, namespace, or path.
- Optional sources have defaults approved for the specific environment; lab defaults are never substituted for production configuration.
- Essential properties are checked for presence, data type, and valid value range.
- `fail-fast` and retry policies are chosen separately for ConfigMaps and Secrets.
- Not-found conditions are distinguished from authorization, network, and invalid-data errors.
- When the existence of a specific object must be enforced, the deployment workflow verifies that object explicitly.
- Test evidence comes from logs or Events and non-sensitive effective values, not solely from Pod status.
- How configuration updates are received after a source appears or changes is explicitly defined.

The desired outcome is an unambiguous decision: which missing source halts startup, which missing source runs with what default behavior, and which errors must be resolved before letting the application serve traffic.