# Loading application.yaml or application.properties Content

## Objectives and Scope

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through placing complete Spring configuration content into a ConfigMap value and loading it as application properties. The two representations practiced are `application.yaml` and `application.properties`.

The scenario is a `catalog-service` reading the `catalog-settings` ConfigMap in the `learning` namespace. The configuration consists of a catalog title, page size, timeout, and list of enabled regions. We will use two alternative formats for the same content and then observe the values bound into Java.

The primary example uses Spring Cloud Kubernetes Config Data via the API, following the mechanism described in the 3.3 branch documentation. Choose a compatible Spring Boot and Spring Cloud release train for your project. Only the ConfigMap feature is needed; reading Secrets, DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher is not required to complete this lesson.

## 1. A ConfigMap can hold the contents of an entire file

A ConfigMap stores non-sensitive configuration data. In the `data` field, values are strings; a string can span multiple lines and carry the contents of a configuration file. Kubernetes does not automatically interpret the lines inside into Spring properties. [Structure and purpose of ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Three names must be distinguished:

| Name in example | Role |
| --- | --- |
| `metadata.name: catalog-settings` | Name of the Kubernetes object the client looks up in the target namespace |
| Key `data.application.yaml` | Name of a data entry holding a multiline string |
| `spring.application.name: catalog-service` | Spring application name, which can participate in source and config content naming rules |

A key named `application.yaml` in `data` is not yet an actual file in the container's filesystem. With the API approach, the client retrieves the string from the ConfigMap to parse it. A file only appears inside the container if a corresponding volume is declared.

Loading flow in this lesson:

```mermaid
flowchart LR
    A[ConfigMap catalog-settings] --> B[String data.application.yaml or data.application.properties]
    B --> C[Spring Cloud Kubernetes parses content]
    C --> D[Properties in Environment]
    D --> E[Bind CatalogSettings]
    E --> F[Application uses configuration]
```

## 2. First approach: embedding application.yaml

Assume the `learning` namespace already exists. ConfigMap manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: learning
data:
  application.yaml: |-
    catalog:
      title: "Product catalog"
      page-size: 20
      timeout: 2s
      enabled-regions:
        - north
        - south
```

This is YAML with two layers:

- The outer layer describes the Kubernetes resource: `apiVersion`, `kind`, `metadata`, `data`.
- The inner layer is the string starting under `application.yaml: |-`, which is parsed by the application's configuration loader after fetching the ConfigMap.

The `|` indicator preserves the multiline structure. The `-` in `|-` strips the trailing newline at the end of the string; it does not remove the newlines separating properties. Do not replace it with the folded style `>` when you need to preserve YAML structure or individual properties lines.

All lines of the embedded content must be indented deeper than the `application.yaml` key. When passed to the application, the common indentation of the block scalar is stripped, while relative structure such as `catalog` and its child fields is preserved.

After parsing, the resulting key-value pairs correspond to:

```properties
catalog.title=Product catalog
catalog.page-size=20
catalog.timeout=2s
catalog.enabled-regions[0]=north
catalog.enabled-regions[1]=south
```

This is a way to visualize the flattened result, not an additional ConfigMap to create. The number `20` inside the embedded YAML does not violate the requirement that `data` values be strings: everything under `|-` is already a single string value at the outer layer.

### Distinguishing errors across the two YAML layers

The example below fails at the Kubernetes layer because `data.application.yaml` becomes an object instead of a string:

```yaml
data:
  application.yaml:
    catalog:
      page-size: 20
```

Meanwhile, this example may be valid at the outer layer, yet the application content has a syntax error:

```yaml
data:
  application.yaml: |-
    catalog:
      enabled-regions: [north, south
```

Kubernetes can store a string missing the closing `]`; the error only surfaces when the application's YAML parser processes the content. Therefore, a successful `kubectl apply` does not prove that the inner Spring configuration is valid.

## 3. Second approach: embedding application.properties

If the development team uses properties, replace the manifest in section 2 with the following manifest. The two examples are alternatives for the same ConfigMap, not a requirement to keep both keys simultaneously.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: learning
data:
  application.properties: |-
    catalog.title=Product catalog
    catalog.page-size=20
    catalog.timeout=2s
    catalog.enabled-regions[0]=north
    catalog.enabled-regions[1]=south
```

The outer layer is still Kubernetes YAML. The inner part now follows properties syntax, with each line describing one property. Do not write YAML `catalog:` structure inside this block and expect the properties reader to turn it into a configuration tree.

Both formats express the same intent:

| Requirement | Embedded YAML | Embedded Properties |
| --- | --- | --- |
| Property grouping | Indentation under `catalog` | `catalog.` prefix |
| Integer | `page-size: 20` | `catalog.page-size=20` |
| Timeout | `timeout: 2s` | `catalog.timeout=2s` |
| List | Items starting with `-` | Indexed keys `[0]`, `[1]` |

Spring's binder converts suitable values to Java types. Do not manually split lists using string manipulation in code when you have already represented them as a supported configuration structure.

When switching from YAML to properties, inspect `data` after updating to ensure the old key is not accidentally left behind. Changing from one key to multiple keys can alter Spring Cloud Kubernetes's processing branch, as explained in section 6.

## 4. Configuring the application to load the ConfigMap

### Dependencies

This example selects the Fabric8 family. Add the following starter to a POM that already has appropriate dependency management:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

The sample application in section 5 also uses `spring-boot-starter-web`, `spring-boot-starter-validation`, and `spring-boot-starter-actuator`. If you choose the official Kubernetes Java Client, replace the config starter with `spring-cloud-starter-kubernetes-client-config`; do not mix the two client families. [Starters and feature scope](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

### Startup configuration packaged with the application

Contents of the application's local `application.yaml`:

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
        enable-api: true
        name: catalog-settings
        namespace: ${POD_NAMESPACE}
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

`spring.config.import` activates the Kubernetes loader. The ConfigMap name and namespace are declared separately. This information must be available before looking up the ConfigMap; do not place them solely inside the source content that the application does not yet know how to read.

The Spring Cloud Kubernetes documentation instructs using `"kubernetes:"` in YAML and does not support simultaneously loading Kubernetes PropertySources via legacy bootstrap alongside this import style. [Spring Cloud Kubernetes Config Data mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

This example is intended for a Pod with `POD_NAMESPACE`; when running outside a cluster, you must proactively prepare client configuration and the appropriate namespace or use a dedicated local profile. Do not treat changing the import string to optional as a way to automatically resolve missing connection details.

### Read permissions and Pod details

The application needs a ServiceAccount with permission to read ConfigMaps in the `learning` namespace. Illustrative manifest set:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-config-reader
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
    name: catalog-config-reader
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      serviceAccountName: catalog-config-reader
      containers:
        - name: app
          image: YOUR_REGISTRY/catalog-service:demo
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
```

Replace the placeholder image with an actual image. The `list` permission in the example is scoped to ConfigMaps in the namespace, not restricted to a single name. The example does not watch for changes yet, so neither `watch` nor Secret read permission is granted. Permissions must be adjusted according to the actual API call paths of the features used. [ServiceAccounts and permissions for Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

## 5. Binding loaded content to Java types

Application example on Java 17 or higher:

```java
package com.example.catalog;

import java.time.Duration;
import java.util.List;
import java.util.Map;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
@EnableConfigurationProperties(CatalogApplication.CatalogSettings.class)
public class CatalogApplication {

    private final CatalogSettings settings;

    public CatalogApplication(CatalogSettings settings) {
        this.settings = settings;
    }

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }

    @GetMapping("/catalog-settings")
    public Map<String, Object> catalogSettings() {
        return Map.of(
                "title", settings.title(),
                "pageSize", settings.pageSize(),
                "timeout", settings.timeout().toString(),
                "enabledRegions", settings.enabledRegions());
    }

    @Validated
    @ConfigurationProperties(prefix = "catalog")
    public record CatalogSettings(
            @NotBlank String title,
            @Min(1) @Max(100) int pageSize,
            @NotNull Duration timeout,
            @NotEmpty List<String> enabledRegions) {
    }
}
```

`page-size` is bound to `pageSize`; the list is bound to `List<String>`. The value `2s` is converted to `Duration`. The endpoint explicitly converts the duration to a string for a consistent response, independent of the JSON serializer's duration formatting choice. [Typed configuration binding and duration conversion](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Both ConfigMap options should produce the corresponding response:

```json
{
  "title": "Product catalog",
  "pageSize": 20,
  "timeout": "PT2S",
  "enabledRegions": ["north", "south"]
}
```

Validation checks the final data received by the application. It does not verify the origin; if environment variables or command-line arguments also provide properties, the data may come from another source. When testing the exercise, avoid setting unintended overriding values.

`@NotNull` on duration only checks presence. If business rules require a positive timeout or specific bounds, add appropriate range validation rather than assuming type conversion includes business rules.

## 6. Content name recognition rules: watch out for the single-key case

Both ConfigMaps in sections 2 and 3 intentionally have only **one key**. The Spring Cloud Kubernetes documentation describes a special case: if a ConfigMap has a single key representing YAML or properties content, the key name does not have to be `application.yaml` or `application.properties`. [ConfigMap content processing rules](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

Therefore, do not infer from the single-key example that every key ending in `.yaml` in a multi-key ConfigMap will be parsed as an application configuration file. In the multi-key case, you must consider naming rules based on `spring.application.name`, active profiles, and the version in use.

Intentional example with `spring.application.name=catalog-service` and the `prod` profile:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: learning
data:
  catalog-service.yaml: |-
    catalog:
      page-size: 20
  catalog-service-prod.yaml: |-
    catalog:
      page-size: 40
  catalog.page-size: "60"
```

According to the ConfigMap content ordering documented in the 3.3 branch, individual properties can override both base content and profile-specific content. In this example, the final value for `catalog.page-size` is `60`. This is only an example of a single-property conflict; it lacks required fields to directly replace the full application's ConfigMap.

To keep configuration easy to control:

- For current needs, pick one key holding one format and place the entire `catalog` group inside it.
- When multiple keys or profile-specific contents are needed, design names clearly and inspect the final value.
- Avoid placing the same property both inside an embedded file's content and as a standalone key outside the file.

Do not take Spring Boot's precedence rules for two local files in the same directory and apply them mechanically to every embedded content in a ConfigMap. Here, there is an additional selection and processing step by Spring Cloud Kubernetes before feeding properties into Environment.

## 7. Verifying from stored data to consumed values

The commands below are for learners after preparing the corresponding cluster, image, and manifest.

### Inspecting the exact stored content

For the YAML option:

```powershell
kubectl get configmap catalog-settings -n learning -o yaml
kubectl get configmap catalog-settings -n learning -o jsonpath='{.data.application\.yaml}'
```

For the properties option, use the corresponding key path:

```powershell
kubectl get configmap catalog-settings -n learning -o jsonpath='{.data.application\.properties}'
```

Dots in the key name are escaped in the JSONPath expression. Inspect the entire `data` section to check whether an old format key, duplicate standalone key, or unexpected key name remains.

If you have a local configuration file for the exercise, you can preview the manifest generated from the file:

```powershell
kubectl create configmap catalog-settings -n learning --from-file=application.yaml=.\application.yaml --dry-run=client -o yaml
```

This command only prints a preview manifest. It does not check whether the inner YAML content matches `CatalogSettings`. If you have saved the manifest as `catalog-configmap.yaml`, validate the resource on the Kubernetes side with:

```powershell
kubectl apply --dry-run=server -f .\catalog-configmap.yaml
```

Server dry-run also does not run the Java application's binder and validation. The two verification steps serve different purposes.

### Observing the application and Pod

```powershell
kubectl rollout status deployment/catalog-service -n learning
kubectl get pods -n learning -l app=catalog-service
kubectl logs deployment/catalog-service -n learning
```

If the Pod fails before the application becomes ready, read the logs from the configuration loading and property binding phase. A Ready Pod is only an observation of configured health/readiness probes and does not replace verifying the four business data fields.

Open port-forward and keep that terminal running:

```powershell
kubectl port-forward deployment/catalog-service -n learning 8080:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://localhost:8080/catalog-settings'
Invoke-RestMethod -Uri 'http://localhost:8080/actuator/health/readiness'
```

Compare the output with the JSON in section 5. If numbers, lists, or duration are incorrect, check in order: the stored content, source name, embedded content recognition, and overriding PropertySources.

## 8. Common errors when embedding file content

| Symptom | What to check |
| --- | --- |
| Kubernetes rejects ConfigMap for data type error | Is `|`/`|-` missing, causing the `data` value to become an object or number? |
| ConfigMap created, but app reports YAML parse error | Does the content inside the block scalar have wrong indentation, brackets, or structure? |
| Properties do not produce `catalog.*` keys | Is YAML written inside `application.properties`, or is the wrong reader used? |
| Old values stop binding after adding a new key | Did it shift from the single-key case to multi-key and change recognition rules? |
| A value always differs from embedded file content | Is a standalone key, profile-specific content, environment variable, or command-line arg overriding it? |
| `403 Forbidden` error | Do the ServiceAccount, RoleBinding, and namespace match the client's request? |
| `catalog-settings` exists, but app does not read it | Check namespace, `config.name`, import, and runtime dependencies. |
| Updated ConfigMap, yet endpoint still returns old values | Was it only loaded at startup without performing an appropriate restart or refresh? |

`config.fail-fast` helps decide how source loading errors are handled; validation checks business configuration after binding. Do not treat them as a single mechanism or assume every missing ConfigMap is reported identically across all versions.

## 9. Updating configuration and boundaries of the example

The Java code in this lesson holds a configuration record created at application startup. After changing the ConfigMap content in the learning environment, the reload approach used here is:

```powershell
kubectl rollout restart deployment/catalog-service -n learning
kubectl rollout status deployment/catalog-service -n learning
```

If port-forward terminates when the old Pod is replaced, reopen it and check the endpoint. Applying a ConfigMap does not prove the bean is already using the new data.

When updates without restarting are needed, evaluate Configuration Watcher and bean refresh separately. That mechanism has requirements for permissions, watched sources, notification delivery paths, and bean lifecycles; switching from YAML to properties does not automatically satisfy these requirements. [Configuration Watcher and refresh notifications](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

If a deployment chooses volume mounting instead of the API, you can still use the same embedded content, but you must declare a volume that creates the file and import it via `file:` accordingly. `configtree:` is for cases where the filename is the property name and the file content is the value; it does not automatically parse `application.yaml` into inner fields. [Configuration from files and configuration trees](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html#features.external-config.files.configtrees).

The target outcome is a clear chain: the ConfigMap stores the right string, the reader recognizes the right format, Environment holds the right properties, and the bean receives the right types and required value ranges. Choose YAML or properties based on how your development team manages configuration, then maintain one consistent representation for the same source.
