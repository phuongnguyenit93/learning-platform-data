# Config Data and Legacy Bootstrap Mechanisms

## 1. Where This Lesson Fits in the Config Data Loading Chapter

In the `SPRING_CLOUD_KUBERNETES` module, Spring applications can use configuration from ConfigMaps and Secrets, discover services via DiscoveryClient, select call targets via Spring Cloud LoadBalancer, and update configuration with Configuration Watcher. This lesson focuses on the moment external configuration enters the application: before business beans are created, who locates the configuration source and based on what information?

Suppose `orders-service` needs to receive its order processing limit from a ConfigMap in the `config-lab` namespace. An older guide instructs creating `bootstrap.yml`; another guide uses `spring.config.import` in `application.yml`. Combining both without understanding the mechanism can lead to startup failures or reading values from unintended sources.

After this lesson, you will be able to:

- Distinguish Spring Cloud's bootstrap context from Spring Boot's Config Data processing phase.
- Identify which configuration must exist before the application looks up a ConfigMap or Secret.
- Migrate a bootstrap-based example to Config Data and verify the observed outcome.
- Separate startup configuration loading errors from runtime configuration update requirements while a Pod is running.

The Config Data examples below use Spring Boot 3.2 and Spring Cloud Kubernetes 3.1 as their illustrative scope. When applying this to a project, use the Spring Cloud release train/BOM compatible with your running Spring Boot version; this is not a recommendation to upgrade or downgrade your project's version. The bootstrap section describes the legacy mechanism and how to enable compatibility mode on branches of the library that support it.

## 2. Two Version Milestones to Distinguish

Spring Boot 2.4 introduced the Config Data processing mechanism and the `spring.config.import` property. This is a Spring Boot change; it does not mean every Spring Cloud library on the classpath immediately understands every import prefix. The official announcement describes the `ConfigDataLocationResolver` and `ConfigDataLoader` extension points for libraries to integrate new sources. See [configuration file processing changes in Spring Boot 2.4](https://spring.io/blog/2020/08/14/config-file-processing-in-spring-boot-2-4/).

For Spring Cloud Kubernetes, the 3.1 branch documentation instructs using `spring.config.import: "kubernetes:"`; it also describes bootstrap as the loading approach used prior to the 3.0.x branch, which can be re-enabled in compatibility mode. These two loading paths must not be used simultaneously. See [Kubernetes PropertySource, 3.1 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config.html).

| Layer to inspect | Question when reading an older guide |
| --- | --- |
| Spring Boot | Which Config Data capabilities and import processing rules does this version have? |
| Spring Cloud | Is the release train compatible with Spring Boot? Is there a dependency or flag enabling bootstrap? |
| Spring Cloud Kubernetes | By which mechanism does this branch load Kubernetes PropertySources? Which starter provides the integration? |
| Runtime environment | Which ServiceAccount and namespace does the Pod use, and does it have connectivity to the Kubernetes API? |

An upgrade can expose pre-existing problems: an application name not supplied early enough, two sources defining the same key, or a Pod lacking ConfigMap read permissions. Therefore, evaluating versions and evaluating configuration data are related but separate tasks.

## 3. General Model: Configuration Sources, Environment, and Beans

`Environment` is where the application looks up properties from `PropertySource` instances. A ConfigMap becomes Spring configuration only after an integration component reads its data and adds the properties during environment preparation.

For the initial load to succeed, the application must know several pieces of information beforehand:

- The application name or source name to read.
- The namespace of the source.
- How to reach the Kubernetes API, typically via the Pod's identity when running in-cluster.
- Enable/disable flags for ConfigMap and Secret sources and the corresponding error handling policy.

For example, if it must find the `orders-service` ConfigMap in `config-lab`, you cannot put the target namespace exclusively inside that same unreadable ConfigMap. In this lesson, the name and namespace are placed in configuration packaged with the application to eliminate that circular dependency.

The flow to observe is:

```text
Source-lookup information available
        -> read external configuration source
        -> form effective Environment
        -> bind properties
        -> create and run business beans
```

The two mechanisms below differ in how they organize the beginning of this chain. Both aim to supply values to the application before business logic needs to use them.

## 4. How Does Spring Cloud Bootstrap Work?

### 4.1. A Context Preparing Configuration for the Main Application

In Spring Cloud's traditional bootstrap model, a bootstrap context is created to prepare configuration for the main application context. `PropertySourceLocator` components participate in finding external sources; `bootstrap.yml` supplies information for this phase. The following diagram illustrates the architectural idea, not exact callbacks for every release train.

```mermaid
flowchart TD
    A[Start Spring process] --> B[Bootstrap information available]
    B --> C[Bootstrap context and PropertySourceLocator]
    C --> D[Read enabled ConfigMaps or Secrets]
    D --> E[Add PropertySources into application environment]
    E --> F[Main application context]
    F --> G[Bind configuration and create business beans]
```

Distinguish two things: values written directly in `bootstrap.yml` and values fetched by a locator from an external source. They do not hold the same position in precedence order; you cannot assume everything related to bootstrap overrides `application.yml`. Details of source ordering and locator execution timing vary by release train. See [Spring Cloud bootstrap context and context hierarchy](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

### 4.2. Compatible Bootstrap Configuration Example

On a branch supporting compatibility mode such as Spring Cloud Kubernetes 3.1, you can add the following dependency to enable bootstrap. Dependency versions are managed by the project's compatible BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
```

Another documented option is passing `SPRING_CLOUD_BOOTSTRAP_ENABLED=true` via the startup environment. Choose an intentional activation method; merely creating a `bootstrap.yml` file does not prove bootstrap is enabled.

Example `bootstrap.yml`:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    kubernetes:
      config:
        enabled: true
        name: orders-service
        namespace: config-lab
        fail-fast: true
      secrets:
        enabled: false
```

Example `application.yml` paired with this bootstrap mode:

```yaml
checkout:
  limit: 20
```

In this approach, do not add `spring.config.import: "kubernetes:"`. Which source supplies `checkout.limit` must be verified against the rules of the exact library set in use, rather than inferred from the order of the two files in a directory.

## 5. Config Data Changes Where Configuration Sources Are Declared

Config Data is Spring Boot's configuration data preparation mechanism. With the corresponding Kubernetes integration on the classpath, `spring.config.import` instructs that mechanism to load additional Kubernetes sources. It is not a Kubernetes API call inside a controller or business bean after the application is already ready.

```mermaid
flowchart TD
    A[Start Spring Boot] --> B[Process application.yml and activated documents]
    B --> C[Read spring.config.import]
    C --> D[Config Data integration for Kubernetes]
    D --> E[Read enabled ConfigMaps or Secrets]
    E --> F[Finalize configuration environment]
    F --> G[Create main application context and bind beans]
```

This is also a conceptual diagram: processing can involve multiple passes to evaluate profiles and related sources. Do not use log line counts or API call counts to conclude that two mechanisms are definitely running at once.

### 5.1. Choose the Right Starter

The example in this lesson chooses the Kubernetes Java Client:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

If the project uses Fabric8, choose `spring-cloud-starter-kubernetes-fabric8-config` instead. Do not combine the two client families in one application. The config starter fits the need to read ConfigMaps/Secrets; there is no need to select the `-all` starter just for this lesson. The official catalog distinguishes DiscoveryClient, config, and all-in-one starters at [Spring Cloud Kubernetes starters, 3.1 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/getting-started.html).

### 5.2. Configure the Application for Config Data

Replacing the bootstrap configuration pair from the previous section, use the following `application.yml`:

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
        name: orders-service
        namespace: config-lab
        fail-fast: true
      secrets:
        enabled: false

checkout:
  limit: 20
```

At this point, the bootstrap-enabling dependency has been removed and the startup environment no longer contains a bootstrap enablement flag. Properties still needed from `bootstrap.yml` must be moved into configuration read by the new approach.

In YAML, keep quotes around `"kubernetes:"` so the trailing colon is represented unambiguously. Within the Spring Cloud Kubernetes 3.1 scope of this lesson, select ConfigMaps with `spring.cloud.kubernetes.config.*` properties; do not invent syntax like `kubernetes:orders-service` to specify a ConfigMap name.

## 6. One ConfigMap to Compare Both Mechanisms

The following manifest is used in the existing `config-lab` practice namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-service
  namespace: config-lab
data:
  application.yaml: |-
    checkout:
      limit: 80
      config-origin: configmap-lab-v1
```

`application.yaml` here is a key inside the ConfigMap's `data`. It is distinct from the `application.yml` file packaged in the JAR. The example keeps all data in a single YAML key for easier tracing, instead of simultaneously defining `checkout.limit` in multiple places within the same ConfigMap.

Spring Cloud Kubernetes supports mapping ConfigMap data into properties and configuring name, namespace, or a list of sources. The documentation also describes `fail-fast` for source loading errors. Do not use this flag as sole proof that every required business key is present; post-binding value validation is still necessary. See [ConfigMap PropertySource, 3.1 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/configmap-propertysource.html).

### 6.1. Expected Result in the Config Data Approach

With the exact `application.yml` and ConfigMap above, and no extra profiles or override sources, the application receives:

```text
checkout.limit=80
checkout.config-origin=configmap-lab-v1
```

That is the expectation for the example's dataset, to be confirmed from the running process. If the value remains `20`, check whether the import succeeded and what the actual effective source is.

### 6.2. Do Not Infer Precedence from YAML Line Position

For Config Data, imported data has higher precedence than the document declaring the import. In Spring Boot's standard source ordering, environment variables and command-line arguments can override Config Data. Moving the `checkout.limit` line below `spring.config.import` in the same document does not change that relationship. See [Spring Boot: configuration sources and imports](https://docs.spring.io/spring-boot/reference/features/external-config.html).

The table below shows three separate startups, applied to the Config Data example with Spring Boot's default argument handling:

| Startup data | Expected `checkout.limit` value |
| --- | --- |
| Local is `20`, ConfigMap is `80`, no extra override | `80` |
| Same as above, plus environment variable `CHECKOUT_LIMIT=120` | `120` |
| Same as above, while also passing `--checkout.limit=160` | `160` |

Do not apply this table verbatim to every legacy bootstrap setup. During migration, overlapping keys are where you must compare both value and origin before and after the change.

## 7. Verify with an Application and Pod Identity

### 7.1. Bind and Validate a Required Property

The illustrative application snippet uses Java 17 or later, Spring Boot 3.x, the chosen Kubernetes config starter, `spring-boot-starter-web`, and `spring-boot-starter-validation`. The web starter keeps the process serving HTTP in the Deployment; this lesson does not need a business endpoint.

```java
package example.orders;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.validation.annotation.Validated;

@SpringBootApplication
@EnableConfigurationProperties(OrdersApplication.CheckoutProperties.class)
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @Bean
    ApplicationRunner reportConfiguration(CheckoutProperties properties) {
        return args -> System.out.printf(
            "checkout.limit=%d; config-origin=%s%n",
            properties.limit(), properties.configOrigin()
        );
    }

    @Validated
    @ConfigurationProperties(prefix = "checkout")
    public record CheckoutProperties(
        @Min(1) int limit,
        @NotBlank String configOrigin
    ) {
    }
}
```

In the example, local config has a fallback value for `checkout.limit`, but does not have `checkout.config-origin`. Missing this marker key causes binding/validation to fail, instead of letting the test silently run purely on local configuration. This is how the test is designed; it does not prove every property in the ConfigMap is valid.

Spring Boot supports typed configuration binding and validation with `@Validated`; refer to [ConfigurationProperties validation in Spring Boot 3.2](https://docs.spring.io/spring-boot/docs/3.2.12/reference/html/features.html#features.external-config.typesafe-configuration-properties.validation). When verifying Secrets, replace output with an appropriate pass/fail status rather than printing secret values.

### 7.2. ConfigMap Read Permissions for Initial Loading

The ServiceAccount running the application needs appropriate read permissions attached. The following practice manifest grants ConfigMap read access within one namespace and grants no Secret permissions:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-config-reader
  namespace: config-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: config-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-config-reader
  namespace: config-lab
subjects:
  - kind: ServiceAccount
    name: orders-config-reader
    namespace: config-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-config-reader
```

The permissions in the example support initial reading, not a complete configuration for a watcher. In production deployments, narrow permissions to match the API behavior used by your client and enabled features.

Illustrative Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
  namespace: config-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-service
  template:
    metadata:
      labels:
        app: orders-service
    spec:
      serviceAccountName: orders-config-reader
      containers:
        - name: orders-service
          image: registry.example.com/training/orders-service:config-data-lab
          ports:
            - containerPort: 8080
```

The image address is a placeholder: replace it with an image containing the application and configuration of the approach under test. The example does not need to mount the ConfigMap because Spring Cloud Kubernetes reads it via the Kubernetes API.

### 7.3. Evidence to Collect During Practice

After deploying the manifests using your lab environment's workflow, you can observe:

```shell
kubectl -n config-lab get configmap orders-service
kubectl -n config-lab get deployment orders-service -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl -n config-lab get pods -l app=orders-service
kubectl -n config-lab logs deployment/orders-service --tail=100
```

Expected check line on the baseline startup:

```text
checkout.limit=80; config-origin=configmap-lab-v1
```

An existing ConfigMap proves only that the object is present. A Pod in `Running` status reflects only part of execution health. Binding output, startup error logs, and the effective property sources are what determine whether the application actually used the right configuration. If using Actuator to inspect property provenance, keep diagnostic endpoints under controlled access.

## 8. Migrate from Bootstrap to Config Data in a Comparable Change

A migration step should have fixed inputs and clear expected outcomes. For `orders-service`, you can organize it as follows:

1. **Record the pre-migration state.** Identify the Boot version, release train, Kubernetes library, and client family. Record the active mechanism, profiles, source names, namespace, and the actual ServiceAccount in use.
2. **Inventory early-loaded information.** Separate application name, ConfigMap name, namespace, and source flags from business values like `checkout.limit`.
3. **Prepare the Config Data path.** Use the appropriate starter and move early-loaded information to `application.yml` or a startup environment source available at launch. Declare `spring.config.import: "kubernetes:"`.
4. **Remove the bootstrap path in the same change.** Remove the bootstrap-enabling starter, remove bootstrap enablement flags from environment/JVM if any, and migrate remaining needed settings from the bootstrap file into the active configuration. Also check transitive dependencies.
5. **Keep comparison factors constant.** Do not simultaneously change ConfigMap name, namespace, ServiceAccount, or business values. That way, if outcomes differ, the investigation scope stays narrow.
6. **Start up and compare.** Test the baseline source, add an intentional override, and test a missing required property case. Compare actual values and origins against recorded expectations.
7. **Maintain a consistent rollback plan.** If rolling back, restore the entire known-working image and bootstrap configuration. Do not merely add back a bootstrap flag while leaving the Kubernetes import in place.

An upgrade path from older Spring Boot may also require updating profile syntax in YAML. The official migration guide specifies replacing `spring.profiles` used for document activation with `spring.config.activate.on-profile`, along with configuration ordering changes. See the [Spring Boot Config Data Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-Config-Data-Migration-Guide).

Example importing Kubernetes only when the `k8s` profile is activated:

```yaml
spring:
  application:
    name: orders-service

---
spring:
  config:
    activate:
      on-profile: k8s
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        name: orders-service
        namespace: config-lab
      secrets:
        enabled: false
```

The `k8s` profile must be activated from appropriate launch configuration, such as `SPRING_PROFILES_ACTIVE=k8s`. This snippet only illustrates conditional import placement; when combined with the program above, a local execution environment must also supply the properties the program requires. If the profile is not activated, the document containing the import does not participate in configuration.

## 9. Classify Errors by Timing and Evidence

| Symptom | First checkpoint | Evidence-based action |
| --- | --- | --- |
| `bootstrap.yml` exists but configuration is not read | Is bootstrap enabled in this library set? | Check dependencies and launch flags; choose one explicit loading approach |
| `spring.config.import` exists but process reports location handling error | Are the integration starter and version set compatible? | Inspect the root resolver/loader error; compare dependencies in the running image |
| Logs show `403 Forbidden` when reading ConfigMap | Pod ServiceAccount, RoleBinding, and source namespace | Fix permissions or target source based on evidence; do not tweak property binding logic |
| Source not found or marker key missing | ConfigMap name, namespace, and keys inside `data` | Compare against early-loaded config; inspect errors and validation output |
| Value is `120` instead of `80` | Environment variables, process arguments, and effective sources | Look for an override of that key before concluding import is broken |
| After migration, only a few values changed | Overlapping keys, profiles, and source ordering | Compare each key and its origin before/after |
| Initial startup is right, but editing ConfigMap does not change bean | Post-startup update policy | Choose restart/rollout or design a dedicated refresh mechanism |

`fail-fast` and validation address two different questions: how errors accessing/loading a source are handled, and whether final data satisfies the application's conditions. For an important property, test both access errors and missing or invalid data; do not infer the outcome of one case from the other.

For Spring Boot's `optional:` prefix, the general meaning is allowing a nonexistent location to be ignored in supported cases. It does not replace RBAC, make an invalid or missing required business value valid, or belong there merely to mask startup failures. When applying it to a specific source, check the exact version's resolver/loader behavior.

## 10. Initial Loading, Secrets, and Runtime Updates

### 10.1. Config Data Does Not Create a Refresh Policy Automatically

Once `orders-service` has bound `80`, changing the ConfigMap to `90` is an event occurring after the initial load. You must decide whether the application receives changes via a new startup or via an appropriate refresh mechanism.

Configuration Watcher is a separate deployment component to broadcast change notifications, such as via HTTP refresh or Spring Cloud Bus. Resource labels, access permissions, connectivity, and application refreshability all participate in that flow. Declaring `spring.config.import` alone does not complete an update pipeline. See [Spring Cloud Kubernetes Configuration Watcher, 3.1 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/spring-cloud-kubernetes-configuration-watcher.html).

For the practice in this lesson, starting a new Pod to verify a new value is an easy-to-compare option. If designing refresh later, separately evaluate bean types, held state, and how the application consumes configuration.

### 10.2. Secrets Require a Separate Access Decision

The lesson intentionally disables Secret sources so the experiment uses only ConfigMaps. In the 3.1 branch, enabling Secret sources and enabling Secret reading via the API are distinct settings; API access is not enabled by default. When the API is needed, both the corresponding configuration and RBAC must align. See [Secrets PropertySource, 3.1 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.1/property-source-config/secrets-propertysource.html).

If you only need to read Secret files mounted into the container, consider Spring Boot's file or `configtree:` imports. In that case, the application reads the container filesystem rather than having a client access the Kubernetes API. Clearly document the chosen data path for proper authorization and operations.

Example of a mounted directory where each file represents one property:

```yaml
spring:
  config:
    import: "configtree:/etc/orders-secrets/"
```

This is an illustrative file-source approach, not a syntax to specify a ConfigMap name inside `kubernetes:`. An application needing only file sources does not necessarily need the full Kubernetes integration; conversely, needs for DiscoveryClient or Spring Cloud LoadBalancer must be decided from the application's service call flows.

## 11. Before-and-After Comparison Exercise

Keep a results log when running the following test passes. Deployment operations belong to your lab environment; this lesson does not assume they have already been run.

| Test pass | Intentional change | Evidence to record |
| --- | --- | --- |
| A | Config Data, ConfigMap has `limit: 80` | Image version, binding log line, and process state |
| B | Add `CHECKOUT_LIMIT=120`, create a new Pod | Value `120`, along with the added environment variable info |
| C | Remove override; remove `config-origin` from the sole source providing it | Validation failure for the required property |
| D | Restore data; use a ServiceAccount without read permissions | Observed access error and startup result under the configured error policy |
| E | Restore permissions; update ConfigMap to `limit: 90`, start a new Pod | New value `90` in the new bind pass |

In each pass, change only one factor and restore inputs before moving to the next scenario. If an unexpected result occurs, capture the root error and list of involved sources rather than adding bootstrap, import, and refresh simultaneously by trial and error.

The outcome you should be able to explain after this lesson is a complete loading path: where source-lookup info is available, which mechanism reads the source, which identity is used, which value wins after merging, and when business beans receive the values. That is the basis for choosing the exact parts of Spring Cloud Kubernetes needed in a concrete deployment.