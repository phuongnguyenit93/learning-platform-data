# Mapping Single Keys to Spring Properties

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, directly declaring individual configuration keys is a simple starting point for integrating a Spring application with Kubernetes. For example, a `catalog.client.timeout` key in a ConfigMap can become a value that Spring reads via `Environment`, injects with `@Value`, or binds into a `@ConfigurationProperties` object.

This lesson walks through that path using non-sensitive configuration of a product catalog service. The knowledge applies to configuring business components as well as features like DiscoveryClient, Spring Cloud LoadBalancer, or Pod health monitoring; each feature still requires its corresponding dependencies and activation conditions.

## 1. How does a key in a ConfigMap enter Spring?

Suppose we have the following data:

```yaml
data:
  catalog.client.timeout: "1500ms"
```

With Spring Cloud Kubernetes reading via the Kubernetes API, the required flow is:

```mermaid
flowchart LR
    A["ConfigMap.data<br/>catalog.client.timeout = 1500ms"] --> B["Spring Cloud Kubernetes reads resource"]
    B --> C["PropertySource"]
    C --> D["Environment"]
    D --> E["Read as string or bind to Duration"]
    E --> F["Bean uses timeout"]
```

In this direct mapping approach, the key exposed to Spring is `catalog.client.timeout`. It does not become `data.catalog.client.timeout`, nor does it automatically get prefixed with the ConfigMap name.

Kubernetes stores the data; Spring Cloud Kubernetes exposes the data to a property source; Spring performs resolution and type conversion. Merely creating a ConfigMap in the cluster is not enough for the application to see the properties. A configured loading path is required.

Spring Cloud Kubernetes supports individual properties alongside embedded YAML/properties file contents. This lesson uses the individual properties form, as presented in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

## 2. Declaring a ConfigMap with flat keys

A complete example for configuration data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: learning
data:
  catalog.banner: "Product catalog"
  catalog.client.base-url: "https://inventory.example.invalid"
  catalog.client.timeout: "1500ms"
  catalog.client.max-attempts: "3"
  catalog.client.retry-enabled: "false"
```

There are three different kinds of names:

| Component | Value in example | Role |
| --- | --- | --- |
| ConfigMap name | `catalog-settings` | Selects the resource to read |
| Namespace | `learning` | Defines the scope containing the resource |
| Property key | `catalog.client.timeout` | Name the application uses to look up the setting |

`metadata.name` is not a business prefix. Without enabling the source name prefix mechanism, the application looks up `catalog.client.timeout`, not `catalog-settings.catalog.client.timeout`.

### Values in data are strings

The `data` field of a ConfigMap holds UTF-8 strings. Keys accept alphanumeric characters, dots, hyphens, and underscores; therefore, names like `catalog.client.max-attempts` are valid. See [Kubernetes ConfigMap structure](https://kubernetes.io/docs/concepts/configuration/configmap/).

Scalar values should be quoted to explicitly express the string type:

```yaml
data:
  catalog.client.max-attempts: "3"
  catalog.client.retry-enabled: "false"
```

After YAML is parsed, the two values are the strings `3` and `false`, without the quotes. Spring converts them to a number and a boolean at the usage or binding step.

The following declaration is prone to manifest-level type errors:

```yaml
# Do not use this form for ConfigMap data.
data:
  catalog.client.max-attempts: 3
  catalog.client.retry-enabled: false
```

YAML can interpret these as a number and a boolean, whereas the API requires string values. Avoid relying on an intermediate tool to automatically fix types.

### Flat keys are not nested YAML objects

The following structure is invalid for `data` because the value of `catalog` is an object:

```yaml
# Invalid: data requires string values.
data:
  catalog:
    client:
      timeout: "1500ms"
```

To continue using single keys, specify the full property name:

```yaml
data:
  catalog.client.timeout: "1500ms"
```

If you choose to store an embedded YAML document instead, that is a different representation. Do not simply turn an object into a multiline string and expect all child keys to automatically become Spring properties:

```yaml
data:
  catalog.client: |-
    timeout: 1500ms
```

In this plain key form, `catalog.client` has a multiline string value. It is not equivalent to the `catalog.client.timeout` key.

## 3. Define the mapping contract before writing Java

With the sample ConfigMap, the desired contract is:

| Key in ConfigMap.data | Input string | Target Java field | Expected type |
| --- | --- | --- | --- |
| `catalog.banner` | `Product catalog` | Banner parameter | `String` |
| `catalog.client.base-url` | `https://inventory.example.invalid` | `baseUrl` | `URI` |
| `catalog.client.timeout` | `1500ms` | `timeout` | `Duration` |
| `catalog.client.max-attempts` | `3` | `maxAttempts` | `Integer` |
| `catalog.client.retry-enabled` | `false` | `retryEnabled` | `Boolean` |

This is a contract defined by the application. Kubernetes does not know that `1500ms` is a duration or that `max-attempts` must be greater than or equal to one.

Using dots helps group configurations semantically; using kebab-case for multi-word segments keeps naming consistent. The `catalog.client` prefix distinguishes this group from another client's configuration.

Do not rename properties just to match the resource name. A single ConfigMap can hold multiple key groups, and the resource name can change across environments while the Java code's property contract remains unchanged.

## 4. Configuring Spring to read the right ConfigMap

This example uses Spring Boot's Config Data mechanism and Spring Cloud Kubernetes Config. The application needs the starter matching the chosen Kubernetes client, such as `spring-cloud-starter-kubernetes-fabric8-config` when using Fabric8. Choose compatible Spring Boot and Spring Cloud versions in your project.

Startup configuration in the application's `application.yaml`:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: catalog-settings
        namespace: learning
        use-name-as-prefix: false
      secrets:
        enabled: false
      discovery:
        enabled: false
```

Here:

- `spring.application.name` identifies the application.
- `config.name` selects the `catalog-settings` ConfigMap, even though this name differs from the application name.
- `config.namespace` specifies the ConfigMap's namespace.
- `use-name-as-prefix: false` reflects the direct mapping approach in use.
- The example only practices reading a ConfigMap; Secrets and discovery are disabled.

`spring.config.import: "kubernetes:"` must be declared to use this loading path; a string containing a colon should be quoted in YAML. Do not simultaneously use legacy bootstrap to load the same Kubernetes properties. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Options used to locate the resource must be available before reading the ConfigMap. Do not place `config.name` or the target namespace exclusively inside the yet-to-be-located resource itself.

This example assumes no other sources or prefix configuration overrides the options above. When integrating into an existing application, check the actual startup values supplied to the process.

## 5. Granting read permissions to the ServiceAccount

Reading via the API requires permissions on the ServiceAccount used by the Pod. The following example targets an existing `learning` namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: catalog-reader
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
```

Attach the ServiceAccount to the Deployment's Pod template:

```yaml
spec:
  template:
    spec:
      serviceAccountName: catalog-reader
```

The Pod template snippet above is an addition to an existing Deployment, not a complete Deployment.

The Role allows `get` and `list` on ConfigMaps in the namespace because the client's reading mechanism may need to list resources before selecting a source. This is not permission to read only `catalog-settings`: `list` applies across ConfigMaps in the namespace.

This lesson does not configure event watching, so `watch` is not added. If you enable watching later, you must re-evaluate the required permissions. Do not grant Secret permissions or ConfigMap write permissions just to run this configuration-reading example.

The roles of Role and RoleBinding are described in [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 6. Reading and binding properties in the application

You can choose the consumption method based on your needs:

| Reading method | Suitable when |
| --- | --- |
| `Environment.getProperty(...)` | Direct lookup or inspecting a single key is needed |
| `@Value` | Injecting a few individual values |
| `@ConfigurationProperties` | Grouping multiple typed and validated properties |

Reading a property does not automatically make an HTTP client use it. The client creation code still needs to accept the configuration values and apply them to the corresponding builder or constructor.

### Self-contained Java example

The sample below uses Java 17 or higher, Spring Boot with Jakarta Validation, validation dependencies, and a compatible Kubernetes Config dependency. Place this class into the demo application project that already has the startup configuration above:

```java
package example.catalog;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.validation.annotation.Validated;

@SpringBootApplication
@EnableConfigurationProperties(
        CatalogApplication.CatalogClientProperties.class)
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @Validated
    @ConfigurationProperties(prefix = "catalog.client")
    public record CatalogClientProperties(
            @NotNull URI baseUrl,
            @NotNull Duration timeout,
            @NotNull @Min(1) Integer maxAttempts,
            @NotNull Boolean retryEnabled) {
    }

    @Bean
    ApplicationRunner showConfiguration(
            Environment environment,
            CatalogClientProperties client,
            @Value("${catalog.banner}") String banner) {
        return args -> {
            String rawTimeout = environment.getRequiredProperty(
                    "catalog.client.timeout");
            Integer attempts = environment.getProperty(
                    "catalog.client.max-attempts", Integer.class);

            System.out.println("banner = " + banner);
            System.out.println("environment timeout = " + rawTimeout);
            System.out.println("environment attempts = " + attempts);
            System.out.println("bound baseUrl = " + client.baseUrl());
            System.out.println("bound timeout = " + client.timeout());
            System.out.println("bound maxAttempts = " + client.maxAttempts());
            System.out.println("bound retryEnabled = " + client.retryEnabled());
        };
    }
}
```

`@EnableConfigurationProperties` registers the configuration record so Spring Boot binds data to it. Simply creating a record with fields matching property names without registering it is not enough.

`@ConfigurationProperties(prefix = "catalog.client")` maps:

```text
catalog.client.base-url      -> baseUrl
catalog.client.timeout       -> timeout
catalog.client.max-attempts  -> maxAttempts
catalog.client.retry-enabled -> retryEnabled
```

This is binding by property name, independent of line order in the ConfigMap or key order returned by the Kubernetes API. The role of the prefix is explained in the [ConfigurationProperties API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/context/properties/ConfigurationProperties.html).

Expected output when no other source overrides it:

```text
banner = Product catalog
environment timeout = 1500ms
environment attempts = 3
bound baseUrl = https://inventory.example.invalid
bound timeout = PT1.5S
bound maxAttempts = 3
bound retryEnabled = false
```

This is the expected output of the example, not a log from an executed run.

`1500ms` and `PT1.5S` represent the same duration. The first line retains the configuration string; the later line prints the `Duration` object after binding.

The address under the `example.invalid` domain is illustrative only. Converting to `URI` does not verify that the service exists or is reachable.

### Reading a single key with @Value

An individual property can be injected into a constructor:

```java
public BannerService(@Value("${catalog.banner}") String banner) {
    this.banner = banner;
}
```

This snippet is an illustrative constructor inside a `BannerService` bean that has a `banner` field. If the property is genuinely optional, the placeholder can have a default:

```java
@Value("${catalog.banner:Catalog}")
```

Do not add defaults to every key just to make the application start, because that can mask failure to read the right ConfigMap. Injection syntax and default values are described in [Using @Value](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/value-annotations.html).

## 7. Proper naming: ConfigMap key, Java field, and environment variable

For single-key data, store property names in lowercase, using dots to group segments and hyphens between words:

```text
catalog.client.max-attempts
```

When binding to Java, `max-attempts` corresponds to `maxAttempts`. When using a placeholder, also reference the canonical name:

```java
@Value("${catalog.client.max-attempts}")
```

Environment variables are a different provisioning path. Under Spring Boot's naming rules, when converting a canonical name to an environment variable, replace dots with underscores, remove hyphens, and convert to uppercase:

| Canonical property name | Corresponding environment variable name |
| --- | --- |
| `catalog.client.timeout` | `CATALOG_CLIENT_TIMEOUT` |
| `catalog.client.base-url` | `CATALOG_CLIENT_BASEURL` |
| `catalog.client.max-attempts` | `CATALOG_CLIENT_MAXATTEMPTS` |

Source-specific binding rules are covered in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Do not convert all keys in the ConfigMap API to `CATALOG_CLIENT_TIMEOUT` format just because you used that format in `env`. Direct Kubernetes API reading and environment variables are not the same way of feeding data into Spring.

If you want to expose a ConfigMap key as an environment variable, you can map the name explicitly in the container:

```yaml
env:
  - name: CATALOG_CLIENT_TIMEOUT
    valueFrom:
      configMapKeyRef:
        name: catalog-settings
        key: catalog.client.timeout
```

Here, Kubernetes takes the value of the `catalog.client.timeout` key and creates the `CATALOG_CLIENT_TIMEOUT` environment variable. Spring Cloud Kubernetes is not automatically renaming keys inside the ConfigMap.

For an application reading a ConfigMap via `kubernetes:`, avoid simultaneously injecting the same key into the environment without a clear intention. Those two paths have different precedence and update characteristics.

## 8. Type conversion and validation are two separate steps

Consider independent changes to the example:

| ConfigMap value | What happens to the sample Java contract |
| --- | --- |
| `catalog.client.max-attempts: "3"` | Binds to `Integer` with value 3 |
| `catalog.client.max-attempts: "abc"` | Cannot be converted to `Integer` |
| `catalog.client.max-attempts: "0"` | Converts cleanly but violates `@Min(1)` |
| `catalog.client.timeout: "fast"` | Not the duration format expected by the example |
| Removing `catalog.client.retry-enabled` from all sources | Missing value for field annotated with `@NotNull` |

The constraints in the sample require a validation dependency, such as `spring-boot-starter-validation`. Importing annotations alone without appropriate validation infrastructure will not produce the full expected checking behavior.

Using `Integer` and `Boolean` instead of primitives here allows representing the missing state with `null`; `@NotNull` helps enforce providing a value. Using a `boolean` with a default value of `false` can make it hard to notice that a key was omitted.

`@NotNull` only checks presence. It does not require a positive timeout and does not ensure the URI uses HTTPS. Those business constraints must be added separately if the application requires them.

### A missing key differs from an empty string

The two configurations below have different meanings:

```yaml
# catalog.banner is not declared.
data:
  catalog.client.timeout: "1500ms"
```

```yaml
# catalog.banner is declared, value is an empty string.
data:
  catalog.banner: ""
  catalog.client.timeout: "1500ms"
```

For string properties, do not assume a default value for a missing key also automatically replaces an empty string. If the banner must have content, check that condition explicitly, for instance by placing it in a configuration group validated with `@NotBlank`.

Values `"null"`, `"false"`, and `"0"` are also not equivalent to deleting a key. They are input data and will be processed according to the target type.

## 9. The key is mapped yet the value is still unexpected

Mapping the exact name does not guarantee the ConfigMap is the final winning source. With Config Data, environment variables, JVM system properties, and application arguments can take higher precedence than imported configuration. This is the rule stated in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

For example, the ConfigMap still sets:

```yaml
data:
  catalog.client.timeout: "1500ms"
```

But the container has:

```yaml
env:
  - name: CATALOG_CLIENT_TIMEOUT
    value: "3s"
```

When keeping the default precedence mechanism and with no higher-priority source present, the application can receive `3s`. The `timeout` field binds to `PT3S`; this is a source override, not a unit conversion bug.

Another mistake is a typo in the key:

```yaml
data:
  catalog.client.max-attemps: "3"
```

This key is missing the letter `t` in `attempts`, so it does not satisfy the `maxAttempts` contract. If another source already supplies the correct key, the application can still run and hide the typo. Without a fallback source, the mandatory constraints in the sample help detect the missing value.

Kubernetes validates resource structure, not whether keys match the exact names expected by Java code. Distinguish between a "valid manifest" and a "satisfied configuration contract".

## 10. Limitations of declaring individual keys

Single keys suit a moderate number of scalar values that need to be easy to search and change independently. There are some limitations to know:

- Do not use objects or arrays as direct values in `data`.
- Not every Spring property name can be represented as a ConfigMap key. For instance, brackets in `catalog.endpoints[0]` are not in the allowed key character set.
- Wrapping an invalid key in YAML quotes does not make it valid for the Kubernetes API.
- Generic single-word keys like `timeout` easily collide when an application reads multiple configuration groups.
- Names like `application.yaml` can be processed by the loader as configuration file content; do not use them as ordinary business key names.

Key naming restrictions are defined in the [ConfigMap API](https://kubernetes.io/docs/reference/kubernetes-api/core/config-map-v1/). When complex structures are needed, choose embedded configuration documents or another suitable provisioning method; do not force those structures into invalid Kubernetes keys.

ConfigMap is for non-sensitive data. Passwords, tokens, and access keys require Secret management along with appropriate access policies, rather than being placed in this ConfigMap example.

## 11. Observing and diagnosing layer by layer

The commands below are for a practice environment with the corresponding resources already in place; manifest filenames are illustrative names if learners save examples into separate files.

### Layer 1: does the resource have the right data?

Validate structure with the API server before applying:

```bash
kubectl apply --dry-run=server -f catalog-configmap.yaml
```

Read back the resource in the right namespace:

```bash
kubectl -n learning get configmap catalog-settings -o yaml
```

To fetch only a single key containing dots:

```bash
kubectl -n learning get configmap catalog-settings -o 'jsonpath={.data.catalog\.client\.timeout}'
```

In this JSONPath, dots belonging to the key name are escaped. The expected value with the initial manifest is `1500ms`.

### Layer 2: does the Pod have the right identity and permissions?

Verify the Pod uses `catalog-reader` and the RoleBinding points to the right ServiceAccount and namespace. If the operating account is allowed to impersonate, you can check:

```bash
kubectl auth can-i get configmaps -n learning --as=system:serviceaccount:learning:catalog-reader
kubectl auth can-i list configmaps -n learning --as=system:serviceaccount:learning:catalog-reader
```

Permissions of the account running `kubectl` do not prove the application has the same permissions. When an impersonation command is denied, distinguish that error from the ServiceAccount's read permissions.

### Layer 3: can Spring load and resolve the key?

Use the runner in the example to read `catalog.client.timeout` directly. If no value is found, check the Config dependency, import, resource name, namespace, and prefix before changing Java types.

If the value exists but differs from expectations, check environment variables, arguments, and other property sources containing the same key. Only log properties confirmed to be non-sensitive.

### Layer 4: does the consumer object receive the value?

Compare the string from `Environment` with the bound value. If both are right yet client behavior still differs, check whether the client construction code actually uses `CatalogClientProperties` or still keeps hardcoded constants.

Quick triage table:

| Symptom | Layer to check first |
| --- | --- |
| API rejects manifest for wrong type | `data` structure and value quoting |
| Forbidden error during loading | ServiceAccount, Role, and RoleBinding |
| Property not found | Source selection, key name, prefix, and import |
| Retrieved value is `3s` instead of `1500ms` | Overriding source |
| Error converting `abc` to number | Input data type |
| Value 0 rejected | Configuration contract validation |
| Bean is right but client uses old timeout | Client construction and lifecycle |

## 12. Changing the ConfigMap after the application is running

This lesson establishes the mapping contract and reads configuration at startup. The record is bound and the runner is invoked during startup; they are not a mechanism that automatically watches every change in the cluster.

When updating a ConfigMap, determine how the application will reload: creating new Pods, a supported refresh mechanism, or a fully configured Configuration Watcher. The fact that the resource changed does not prove that running beans or clients have updated.

Configuration Watcher is a separate part of the system, with requirements for watch labels, access permissions, and refresh triggers. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For an application that only needs configuration at startup, clearly define the deployment process so new Pod versions pick up the configuration. When dynamic updates are needed, observe both the effective source and the consuming object; an environment variable override can still continue to win after the ConfigMap changes.

A controllable mapping approach starts with a clear contract: **a resource name to locate the data, a key name for Spring to resolve, a Java type to consume, and constraints to catch non-compliant data**.
