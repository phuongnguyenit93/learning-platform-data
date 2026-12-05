# Integrating Kubernetes Configuration with Spring Boot Environment

In the **SPRING_CLOUD_KUBERNETES** module, Spring applications are integrated with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. This lesson belongs to the **Config Data Loading** chapter, focusing on the path of configuration from Kubernetes to Java objects: choosing the data source, loading at the right time, determining the effective value, and detecting invalid configuration before serving requests.

The recurring scenario is `order-service`: the same image runs across multiple namespaces, but each environment has its own greeting, item count limit, and partner code. These values reside outside the image. Business code receives a validated configuration object instead of calling the Kubernetes API directly.

After this lesson, you will be able to:

- Explain the relationship between Config Data, `PropertySource`, `Environment`, and `@ConfigurationProperties`.
- Load a ConfigMap via Spring Cloud Kubernetes with an appropriate ServiceAccount and RBAC.
- Distinguish between loading via API, environment variables, YAML files, and `configtree:`.
- Identify the source overriding a property and separate data loading errors from binding and validation errors.
- Distinguish startup configuration, Pod health, and runtime configuration update mechanisms.

## 1. Environment Is Where the Application Looks Up Configuration

`Environment` is the Spring abstraction used to look up properties and determine active profiles. It aggregates multiple `PropertySource` instances; each source provides key–value pairs. A key may appear in multiple sources, but Spring returns the value according to the precedence order of those sources.

A Kubernetes ConfigMap is where data is stored. For data to become Spring configuration, a bridge is needed to bring it into `Environment`:

```mermaid
flowchart TD
    A[ConfigMap in Kubernetes] --> B[Kubernetes API and Kubernetes client]
    B --> C[Spring Cloud Kubernetes Config Data loader]
    C --> D[PropertySource]
    E[application.yml in image] --> F[Spring Environment]
    D --> F
    G[Environment variables and JVM args] --> F
    F --> H[Binder performs type conversion]
    H --> I[ConfigurationProperties and validation]
    I --> J[Business bean]
```

In the example, the string `order.max-items: "40"` is converted by the binder into the integer `40`. If the data is `"forty"`, type conversion fails. If the data is `"0"`, type conversion may succeed, but business validation will reject it.

| Component | Responsibility |
| --- | --- |
| ConfigMap or Secret | Stores configuration in Kubernetes |
| Config Data | Spring Boot mechanism for locating and loading configuration data during application preparation |
| `PropertySource` | Represents a property source in Spring |
| `Environment` | Looks up the effective value from an ordered set of sources |
| Binder | Maps configuration keys to Java properties and converts types |
| Validation | Checks conditions that configuration must satisfy |

Placing a file into a container is not enough for Spring to read that file. Similarly, creating a ConfigMap does not mean its data automatically appears in `Environment`.

## 2. Choose the Data Loading Path Before Choosing Dependencies

| How configuration is delivered to the Pod | What does Spring read it with? | Does Java need Kubernetes API read permissions for this? |
| --- | --- | --- |
| ConfigMap or Secret as environment variables via `env`/`envFrom` | Spring Boot's environment variable source | No |
| ConfigMap or Secret mounted as files | Spring Boot's `file:` or `configtree:` import | No |
| Application reads ConfigMap or Secret directly | Spring Cloud Kubernetes Config Data loader with `kubernetes:` | Yes |

In the first two rows, Kubernetes supplies data to the container; the Java process does not need to query the API itself to read that source. In the last row, Java uses the ServiceAccount identity to connect to the Kubernetes API.

If the requirement is simply passing a few values at startup and redeploying on change, environment variables or mounted files can suffice. Use Spring Cloud Kubernetes when you need API-based integration and library capabilities that fit your deployment design. Configuration loading does not inherently require pulling in DiscoveryClient, Spring Cloud LoadBalancer, or Configuration Watcher.

Ways to consume ConfigMaps via environment variables, files, and the API are described in the [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 3. Version Scope and Starters

The Java examples use Java 17 or later, `jakarta.validation` annotations, and the Config Data mechanism. Spring Cloud Kubernetes property names in this lesson align with the **3.3** branch; a suitable platform pairing for the examples is Spring Boot **3.5.x**, Spring Cloud **2025.0.x**, and Spring Cloud Kubernetes **3.3.x**. Choose specific versions and a `spring-cloud-dependencies` BOM compatible with Spring Boot according to the [Spring Cloud release train table](https://spring.io/projects/spring-cloud/).

Assuming the project already has a matching Spring Boot parent or BOM and Spring Cloud BOM, the dependencies needed for the examples are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
    </dependency>
</dependencies>
```

The example uses the Kubernetes Java Client. If the project uses Fabric8, replace the configuration starter with `spring-cloud-starter-kubernetes-fabric8-config` and keep the client family consistent. Do not mix the two starter families. The `-config` starter is sufficient for configuration loading; the `-all` starter is not needed. See the [official starter list](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

This lesson uses `spring.config.import`. Do not simultaneously enable legacy bootstrap with `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`. These two loading paths must be chosen separately, per the [Kubernetes PropertySource guide](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 4. Prepare the Application to Receive Typed Configuration

### 4.1. Register the Configuration Class

In `OrderApplication.java`:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(OrderProperties.class)
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

In `OrderProperties.java`:

```java
package com.example.orders;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "order")
@Validated
public record OrderProperties(
        @NotBlank String message,
        @Min(1) @Max(500) int maxItems,
        @NotBlank String partner
) {
}
```

This object represents a configuration contract: the greeting and partner code must have content; the item limit is between 1 and 500. `@EnableConfigurationProperties` registers the bean so Spring performs binding and validation. Declaring the record without registering it does not create an active contract in the application.

### 4.2. Observe Results Through a Practice Endpoint

In `ConfigDemoController.java`:

```java
package com.example.orders;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigDemoController {

    private final OrderProperties properties;
    private final Environment environment;

    public ConfigDemoController(OrderProperties properties,
                                Environment environment) {
        this.properties = properties;
        this.environment = environment;
    }

    @GetMapping("/demo/config")
    public ConfigView configuration() {
        return new ConfigView(
                properties.message(),
                properties.maxItems(),
                properties.partner(),
                environment.getProperty("order.message")
        );
    }

    public record ConfigView(String message, int maxItems,
                             String partner, String environmentMessage) {
    }
}
```

`message` comes from the bound bean; `environmentMessage` is an `Environment` lookup at request handling time. When the application has just started with stable configuration, both values match. That does not guarantee the bean will automatically re-bind if a data source changes later.

The endpoint serves only non-sensitive values for the lab exercise. Do not add tokens or passwords to this return type.

## 5. Provide Information Needed Before Reading the ConfigMap

In `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: order-service

order:
  message: "Default greeting in image"
  max-items: 10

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

Intentionally omit a default for `order.partner`: each environment must supply a partner code. If no source supplies this value, `@NotBlank` causes startup to fail.

Separate Kubernetes-specific configuration into `src/main/resources/application-kubernetes.yml`:

```yaml
spring:
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: order-service
        namespace: ${POD_NAMESPACE}
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
```

Meaning of the options:

- The `kubernetes` profile activates the file containing the import when the application runs in a Pod.
- `"kubernetes:"` selects the loader; quotes keep it a valid YAML string.
- `name` and `namespace` specify the exact ConfigMap to read.
- `include-profile-specific-sources: false` ensures the example uses only the selected source without looking up additional profile-named ConfigMaps.
- `fail-fast: true` requests failing startup when the loader encounters a configuration reading error according to the library's mechanism.
- `secrets.enabled: false` limits the API path in the example to ConfigMap. The Secret section later uses a file mount.

Information needed to locate a source must be available before reading that source. Do not place `spring.config.import`, the lookup namespace, or the profile to activate exclusively inside the very ConfigMap the application does not yet know how to find. ServiceAccount identity and API connectivity must also be ready when Config Data loads.

This is the distinction between **configuration for the path to the source** and **business configuration inside the source**. In the example, the Deployment provides the profile and namespace; the ConfigMap provides `order.*`.

## 6. Create the ConfigMap and Grant Read Permissions in the Namespace

The following manifest uses the `config-lab` namespace. Replace the `image` field with an application image built and pushed to a registry accessible by the cluster.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service
  namespace: config-lab
data:
  order.message: "Hello from ConfigMap"
  order.max-items: "40"
  order.partner: "shipping-sandbox"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-config-reader
  namespace: config-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-config-reader
  namespace: config-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-config-reader
  namespace: config-lab
subjects:
  - kind: ServiceAccount
    name: order-config-reader
    namespace: config-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: config-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      serviceAccountName: order-config-reader
      containers:
        - name: application
          image: registry.example.com/training/order-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: kubernetes
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
```

ConfigMap `data` holds strings, so `"40"` is written with quotes. `metadata.name` identifies the Kubernetes resource; the `order.*` keys are the configuration names used by the application.

This RBAC allows `get` and `list` on ConfigMaps in `config-lab`. A client may list resources and then filter by name, so selecting a single ConfigMap does not mean every client only ever needs `get`. The Role spans all ConfigMaps in the namespace, not a policy restricted to a single resource name. It does not grant permission to modify resources, read Secrets, or read other namespaces.

There is no need to add `watch` solely for loading data at startup. If implementing a watching mechanism later, define the specific permissions that component uses separately. `RoleBinding` binds the Role to the right ServiceAccount; `serviceAccountName` selects the identity for the Pod. See the [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 7. Verify the Complete Loading Path

Save the manifest as your lab file, for example `config-lab.yaml`, replace the image, and deploy:

```shell
kubectl apply -f config-lab.yaml
kubectl -n config-lab rollout status deployment/order-service
kubectl -n config-lab get pods -l app=order-service
kubectl -n config-lab port-forward deployment/order-service 8080:8080
```

Keep the port-forward terminal running. From another terminal:

```shell
curl http://localhost:8080/demo/config
```

Expected output on a newly started Pod:

```json
{
  "message": "Hello from ConfigMap",
  "maxItems": 40,
  "partner": "shipping-sandbox",
  "environmentMessage": "Hello from ConfigMap"
}
```

| Indicator | Meaning |
| --- | --- |
| `message` differs from the default in the image | External value has taken effect |
| `maxItems` is the number `40` | Binding and type conversion succeeded |
| `partner` has a value from the environment | Required property has been supplied |
| Pod reaches readiness | Application is ready according to the configured health group |

Port-forwarding to a Deployment picks one Pod; it does not verify every replica. When comparing multiple Pods, target individual Pod names and port-forward separately to know which instance is responding.

To run locally without activating the Kubernetes import, provide the required property via an argument:

```shell
java -jar order-service.jar --order.partner=local-partner
```

In this run, the `kubernetes` profile is not active; `maxItems` receives the default `10`. Omitting `order.partner` triggers a validation error as required by the configuration contract.

## 8. Precedence Order Determines the Effective Value

A ConfigMap that is read successfully might not be the source that determines the final value. With Config Data, imported data takes precedence over the document that declares the import; environment variables, system properties, and command-line arguments can further override it. See [Spring Boot's externalized configuration rules](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Consider only the following sources, using the default order and with no other higher-precedence sources:

| Level from lowest to highest | Illustrated source | `order.max-items` |
| --- | --- | --- |
| 1 | `application.yml` in the image | `10` |
| 2 | Imported ConfigMap in the example | `40` |
| 3 | Environment variable `ORDER_MAXITEMS` | `25` |
| 4 | Java system property `-Dorder.max-items=30` | `30` |
| 5 | Argument `--order.max-items=35` | `35` |

If all five sources are present, the effective value in this scenario is `35`. This table illustrates the sources under consideration and does not replace all Spring Boot rules, profiles, or additional configuration documents.

The canonical name in YAML is `order.max-items`; the corresponding Java property is `maxItems`. Under Spring Boot's environment variable rules, dots become underscores, dashes are removed, and letters are uppercased: `ORDER_MAXITEMS`.

Observe an override case:

```shell
kubectl -n config-lab set env deployment/order-service ORDER_MAXITEMS=25
kubectl -n config-lab rollout status deployment/order-service
```

After the rollout, reopen port-forward if the old Pod was replaced. The endpoint returns `maxItems: 25` even though the ConfigMap still specifies `"40"`. Editing the ConfigMap further will not beat this environment variable. Remove the override when finished testing:

```shell
kubectl -n config-lab set env deployment/order-service ORDER_MAXITEMS-
kubectl -n config-lab rollout status deployment/order-service
```

The `set env` commands modify the Pod template and trigger a rollout. A value changing afterward is not evidence of hot reload.

## 9. Resource Name, Namespace, and Profile Are Three Separate Axes

### 9.1. ConfigMap Name Is Not Property Name

The default source name is determined from `spring.cloud.kubernetes.config.name`, then `spring.application.name`, and then the fallback name `application`. The lesson explicitly sets `config.name` to `order-service` for clarity.

If you rename the application but want to read the old ConfigMap, revisit `config.name`. Changing the ConfigMap's `metadata.name` does not automatically rename the keys inside it.

Besides flat keys, you can place a YAML document in an appropriate data key. Example of a ConfigMap with a single YAML key:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service
  namespace: config-lab
data:
  application.yaml: |-
    order:
      message: "Configuration from embedded YAML"
      max-items: 40
      partner: "shipping-sandbox"
```

This is an alternative representation of the previous ConfigMap, not creating another resource with the same name. For multiple keys or profile-specific documents, follow the [ConfigMap PropertySource rules](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html); do not assume any arbitrary key containing YAML will be parsed as a configuration document.

### 9.2. Namespace Determines Where Resources Are Looked Up

The same name `order-service` in `config-lab` and `production` represents two independent resources. A right name with the wrong namespace still fails to find the intended source.

This lesson obtains the namespace via the Downward API and passes it to `spring.cloud.kubernetes.config.namespace`. If not explicitly declared, the library resolves the namespace from the client configuration, the ServiceAccount namespace path, and client capabilities in a defined order. See [namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

Reading from another namespace also requires permissions in the target namespace. Changing the namespace in configuration does not automatically expand RBAC.

### 9.3. Profile Selects a Spring Configuration Branch

The `kubernetes` profile activates `application-kubernetes.yml`; it does not switch namespaces automatically and does not grant API permissions.

Spring Cloud Kubernetes also supports profile-specific sources. The lesson disables looking up those additional sources with `include-profile-specific-sources: false` to keep a clear single-source flow. If re-enabled, you must account for profile-derived ConfigMap names and their corresponding access permissions.

## 10. Load Mounted Files with Spring Boot

When Kubernetes has already mounted configuration as files, Spring Boot can read the files without querying the same source again via the API.

### 10.1. One File Containing a Complete YAML Document

Suppose a ConfigMap has the key `application.yaml`, mounted at `/etc/order-config`. The file inside the container is `/etc/order-config/application.yaml`. Import it using:

```yaml
spring:
  config:
    import: "file:/etc/order-config/application.yaml"
```

If choosing this mount-based path exclusively, replace the `kubernetes:` import with a file import for that source. Keep the Spring Cloud Kubernetes starter only if the application still needs its features.

### 10.2. One File per Property

Suppose the volume contains:

```text
/etc/order-config/
  order.message
  order.max-items
  order.partner
```

Each file directly holds the value of the corresponding property. Use:

```yaml
spring:
  config:
    import: "configtree:/etc/order-config/"
```

`configtree:` uses file and directory names to construct property names. It does not parse a YAML file's contents into business properties the way `file:` does. Mounting an `application.yaml` file and importing the directory with `configtree:` is not equivalent to importing that file as YAML.

If the location is genuinely allowed to be absent, you can use `optional:file:...` or `optional:configtree:...`. Required properties still need validation even when the import location is optional. See the [guide on importing files and config trees](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 11. Combine ConfigMap via API with Mounted Secret

A design can read ConfigMaps via `kubernetes:` while receiving Secrets from a volume. In that case, keep `spring.cloud.kubernetes.secrets.enabled: false`: the Secret API loader and the `configtree:` loader are two separate mechanisms.

Practice Secret using dummy data:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: order-partner-credentials
  namespace: config-lab
type: Opaque
stringData:
  partner.api-token: "demo-token-for-training"
```

`stringData` accepts plain strings; the `data` field represents values in base64. Base64 is not security encryption. See [Kubernetes Secret concepts](https://kubernetes.io/docs/concepts/configuration/secret/).

Add the following sections to the appropriate Pod template in the existing Deployment:

```yaml
# In spec.template.spec.containers[0]:
volumeMounts:
  - name: partner-credentials
    mountPath: /etc/order-secrets
    readOnly: true

# In spec.template.spec, at the same level as containers:
volumes:
  - name: partner-credentials
    secret:
      secretName: order-partner-credentials
```

Replace the import value in `application-kubernetes.yml` with a list:

```yaml
spring:
  config:
    import:
      - "kubernetes:"
      - "configtree:/etc/order-secrets/"
```

Keep the existing `spring.cloud.kubernetes` settings in the same file; do not create duplicate `spring` keys when merging the snippet. `partner.api-token` comes from the config tree; `order.*` still comes from the ConfigMap. Separate key groups help prevent unintended overrides.

If the token is required, add a configuration class:

```java
package com.example.orders;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "partner")
@Validated
public record PartnerCredentials(@NotBlank String apiToken) {
}
```

Update the registration annotation on the application to:

```java
@EnableConfigurationProperties({OrderProperties.class, PartnerCredentials.class})
```

Inject `PartnerCredentials` into the partner client; do not return this object from an endpoint and do not log the entire record. There is no need to grant Secret read permissions to Java's ServiceAccount just because the Pod uses a Secret volume: Kubernetes performs the mount.

If choosing to read Secrets directly via the API instead of a volume, you must enable the corresponding API feature, select the sources, and grant separate RBAC. Spring Cloud Kubernetes does not enable reading Secrets via the API by default. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

## 12. Define Policies for Missing or Invalid Configuration

There are at least three error layers; addressing one layer does not replace the others:

| Layer | Examples | Mitigation |
| --- | --- | --- |
| Source access | API unreachable, invalid token, missing permissions | Connectivity, identity, RBAC, and fail-fast policy |
| Locating and reading data | Wrong namespace, wrong name, missing mount file | Source location and required/optional source rules |
| Business configuration | Missing `order.partner`, limit out of range | Typed binding and validation |

`fail-fast` belongs to the Spring Cloud Kubernetes loading path. `optional:` belongs to the Config Data location declaration. `@NotBlank`, `@Min`, and `@Max` belong to the business configuration contract. They are not different names for a single mechanism.

Do not assume that `fail-fast: true` validates every business key, or that a not-found resource is always handled identically to an access error across every version or client. Check required values with the application's own configuration contract.

In the example, even if the loader fails to create the intended source yet allows startup to continue, the absence of `order.partner` will be rejected by validation. Conversely, if another source provides a valid value, validation can succeed: it checks the effective data, not proving the data came from a specific ConfigMap.

If retries are needed when the API experiences transient errors, use the capabilities of the exact Spring Cloud Kubernetes version and retry-supporting dependencies. The total startup timeout must align with the startup probe and rollout policy. Retries cannot fix RBAC errors.

## 13. Startup Loading vs. Runtime Updates

A successful import proves the loading path worked during that startup. It does not automatically create change detection or promise to recreate objects already holding configuration.

| Initial loading path | When the Kubernetes source is edited |
| --- | --- |
| Environment variables | Variables of a running process do not change automatically |
| Mounted files | Kubernetes may update the volume after a delay; the application still has to re-read it |
| API via Config Data | Requires appropriate refresh/reload or restart to use the new data |

In this lesson, verify updates by editing the ConfigMap and then actively rolling out:

```shell
kubectl -n config-lab edit configmap order-service
kubectl -n config-lab rollout restart deployment/order-service
kubectl -n config-lab rollout status deployment/order-service
```

Recreate the port-forward after the Pods are replaced. Editing a ConfigMap alone does not cause a Deployment to roll out automatically. Remove the environment variable override from the earlier section if you want to observe the new value from the ConfigMap.

If runtime updates are needed, design a separate Configuration Watcher with its watch scope, permissions, notification path, and application refresh mechanism. Not every bean—especially immutable objects or resources initialized from configuration—automatically updates when external sources change. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

## 14. Pod Health Does Not Prove the Latest Configuration Source

The example enables health groups for startup, liveness, and readiness. They help Kubernetes assess startup and readiness to serve traffic based on application state. See the [Actuator documentation](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

A Pod can be `Ready` with previously loaded configuration even if the ConfigMap just changed. With a startup-only loading flow, a subsequent temporary loss of Kubernetes API connectivity also does not mean the application can no longer handle business traffic.

Check the exact thing you want to know:

- To know whether the Pod is ready to serve: check readiness.
- To know which value is currently in use: check a non-sensitive indicator or the corresponding business behavior.
- To know which configuration version is deployed: record the configuration version in the release process and compare per replica.

Do not let temporary configuration API disconnection cause liveness probes to restart Pods repeatedly while business logic can still run with already-loaded configuration.

## 15. Diagnose Along Each Stage of the Data Path

When a value is not as expected, follow this order: profile and import → source location → identity/permissions → data → precedence order → binding and bean lifecycle.

| Symptom | First check |
| --- | --- |
| Application does not recognize `kubernetes:` | Is the loader starter on the classpath and is its version BOM-compatible? |
| Import is not activated | Is the `kubernetes` profile active and is the profile file in the image? |
| Unresolved placeholder error for `POD_NAMESPACE` | Does the Deployment provide the variable via the Downward API? |
| `401 Unauthorized` | Are the token, client configuration, and identity resolution valid? |
| `403 Forbidden` | Are the actual ServiceAccount and RoleBinding in the target namespace correct? |
| No values from ConfigMap | Do the source name, namespace, data, and loader logs match? |
| ConfigMap says `40`, application uses `25` | Is an environment variable, system property, or argument overriding it? |
| Cannot convert to integer | Is the string formatted properly without extraneous characters? |
| Conversion succeeds, but application fails to start | Which validation constraint does the value violate? |
| Edited ConfigMap, but response did not change | Did you refresh/rollout and are you querying the right Pod? |

Some inspection commands for the lab environment:

```shell
kubectl -n config-lab get configmap order-service -o yaml
kubectl -n config-lab get deployment order-service -o yaml
kubectl -n config-lab get pods -l app=order-service
kubectl -n config-lab logs deployment/order-service
kubectl auth can-i get configmaps -n config-lab --as=system:serviceaccount:config-lab:order-config-reader
kubectl auth can-i list configmaps -n config-lab --as=system:serviceaccount:config-lab:order-config-reader
```

The `--as` commands require the caller to have impersonation permissions; lacking that permission does not by itself prove the application ServiceAccount lacks permission to read ConfigMaps. With multiple replicas, inspect logs by individual Pod name when exact correlation is needed.

When deeper inspection of source order is needed, Actuator's `env` and `configprops` endpoints help with diagnostics. Only expose them under controlled access and keep sensitive data masking enabled. Do not dump the entire `Environment` to logs to find a single key; start from the non-sensitive property having issues and the source expected to supply it.
