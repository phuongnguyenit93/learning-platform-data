# Declaring spring.config.import Using the Supported Mechanism

## Objectives and Scope

In the **Config Data Loading** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you on bringing Kubernetes configuration into a Spring application using `spring.config.import`. After this lesson, you will be able to declare the right source type, select a ConfigMap with supported properties, and verify whether configuration has entered the application.

The recurring scenario is the `checkout-service` application: `checkout.message` and the `checkout.max-items` limit are managed in the `checkout-settings` ConfigMap, in the `learning` namespace. The application only needs to read configuration; DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher are added only when their respective needs arise.

The example uses the Config Data mechanism documented in the Spring Cloud Kubernetes 3.3 branch. When applying it, select a compatible Spring Boot and Spring Cloud release train via your project BOM; do not assume all historical versions support the same mechanism. This branch's documentation specifies using `spring.config.import` with `kubernetes:` and does not support simultaneously loading Kubernetes PropertySources via legacy bootstrap. [Kubernetes loading mechanism documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 1. What Does the Import String Declare?

`spring.config.import` is processed while Spring Boot prepares the configuration environment, before instantiating most application beans. You can visualize the flow of the example as follows:

```mermaid
flowchart TD
    A[Read initial configuration and profiles] --> B[Receive spring.config.import]
    B --> C[Resolver recognizes kubernetes: prefix]
    C --> D[Client accesses Kubernetes API]
    D --> E[Read checkout-settings in learning]
    E --> F[Add properties into Environment]
    F --> G[Bind and validate CheckoutProperties]
    G --> H[Initialize application and serve requests]
```

In this flow, the import string selects the loading mechanism. The `spring.cloud.kubernetes.config.*` properties provide source selection details. ServiceAccount and RBAC govern actual read permissions. A syntactically valid import line does not prove that the downstream steps all succeed.

Information needed to locate configuration—such as application name, profile, namespace, and ConfigMap name—must be available before reading that source. Do not place `spring.config.import` solely inside the very ConfigMap waiting to be imported: the application needs to know how to locate the source before it can read the source's contents.

## 2. Prepare Dependencies for the Right Features

Assume you already have a Spring Boot web, Actuator, and Bean Validation application. For configuration integration, you can add a Fabric8 starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

Dependencies supporting the Java snippets and health probes in this lesson:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

The snippets above are dependency entries to merge into a version-managed POM, not a complete POM. Do not pin arbitrary standalone versions to work around resolver errors.

If the project chooses the official Kubernetes Java Client, use `spring-cloud-starter-kubernetes-client-config` instead of the Fabric8 starter. The two client families must not be mixed in the same application. The `*-config` starter serves ConfigMap/Secret loading; the `*-all` starter is not needed solely to read configuration. [Starter list and client combination restrictions](https://docs.spring.io/spring-cloud-kubernetes/reference/getting-started.html).

## 3. Minimal Syntax Declaration

In YAML:

```yaml
spring:
  config:
    import: "kubernetes:"
```

In a properties file, the equivalent configuration is:

```properties
spring.config.import=kubernetes:
```

The quotes in the YAML example enclose a string containing a colon. In properties files, do not add quotes as part of the value. If passed via an environment variable, the corresponding property name is `SPRING_CONFIG_IMPORT`; the value received by the process must be `kubernetes:`.

Avoid declaring two sibling `spring:` keys in the same YAML document. Merge the `config` section into the existing `spring` tree. If you need to split by profile, use separate documents with `---` as in the next example.

### Do Not Invent Custom Resource-Selection Syntax

Do not treat the following strings as documented ways to select a ConfigMap:

```text
kubernetes:configmap:checkout-settings
kubernetes:secret:checkout-credentials
kubernetes:learning/checkout-settings
kubernetes:?namespace=learning&name=checkout-settings
```

The fact that an implementation might recognize the prefix or ignore the suffix does not prove that the suffix performs resource selection. The contract used in this lesson is `kubernetes:` to activate the mechanism, then declaring the name and namespace via configuration properties.

## 4. Complete Configuration for the k8s Profile

Example contents of the application's `application.yaml`:

```yaml
spring:
  application:
    name: checkout-service

checkout:
  max-items: 5

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true

---
spring:
  config:
    activate:
      on-profile: k8s
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: checkout-settings
        namespace: ${POD_NAMESPACE}
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        enabled: false
```

The first document provides the application name and non-sensitive default values. The second document participates only when the `k8s` profile is enabled. The Pod receives `POD_NAMESPACE` via the Downward API and `SPRING_PROFILES_ACTIVE=k8s` in the manifest below.

The example intentionally sets no default for `checkout.message`: it is a required property checked by Bean Validation. When running locally without `k8s` active, you can supply `CHECKOUT_MESSAGE` via the environment; the document containing the import is not activated.

Separating profiles expresses clearly which environment requires the Kubernetes API. Do not use an `optional:`-prefixed import as a default way to mask running in the wrong environment.

### Selecting One or Multiple ConfigMaps

According to Spring Cloud Kubernetes naming rules, `config.name` can override the name derived from `spring.application.name`; if neither is set, the default name is `application`. When multiple sources are needed, use `config.sources`, where each element can specify a name and namespace. [ConfigMap selection rules](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

For example, replace the `config` section in the `k8s` document with:

```yaml
config:
  enabled: true
  enable-api: true
  fail-fast: true
  sources:
    - name: shared-checkout-settings
      namespace: learning
    - name: checkout-settings
      namespace: learning
```

This block sits under `spring.cloud.kubernetes`, not as a new root key. With multiple sources, avoid unintended duplicate keys and verify precedence order with a test property. Secret names are configured via the `secrets` group, not by appending `secret:` to the import string.

## 5. Prepare the ConfigMap and Read Permissions in the Pod

The illustrative manifest below is for a learning environment with the `learning` namespace. If the namespace does not exist yet, the learner must create it first. Replace `YOUR_REGISTRY/checkout-service:demo` with an image containing the application and configuration above.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: learning
data:
  checkout.message: "Checkout in the learning environment"
  checkout.max-items: "25"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: checkout-config-reader
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: checkout-config-reader
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: checkout-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-service
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-service
  template:
    metadata:
      labels:
        app: checkout-service
    spec:
      serviceAccountName: checkout-config-reader
      containers:
        - name: app
          image: YOUR_REGISTRY/checkout-service:demo
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: k8s
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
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

ConfigMap data uses strings, including `"25"`. Spring performs type conversion when binding the property.

The Role in this lesson grants read access to ConfigMaps in the learning namespace, including `list` to accommodate client read paths that may list resources. This is not a policy restricted to a single ConfigMap name. Because there is no watcher yet, the example does not grant `watch`; if a mechanism requiring that permission is added, the corresponding permissions must be evaluated. The Spring Cloud Kubernetes security guide also requires selecting permissions according to the features used. [ServiceAccount and Kubernetes API permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

The example does not read Secrets, so the Role does not include the `secrets` resource. Having `kubernetes:` neither grants permissions automatically nor enables reading all Secrets. For real applications needing Secrets, you must determine how to deliver data into the application, configure the corresponding feature, and restrict permissions. Reading Secrets via the API is disabled by default; the documentation recommends considering volume mounts. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

The health probes use Spring Boot's health groups. A Ready Pod indicates the application meets the configured readiness condition; business values must be checked separately to know whether the intended configuration source is in use.

## 6. Bind Configuration and Verify Actual Values

An illustrative application on Java 17 or later can be placed in package `com.example.checkout`:

```java
package com.example.checkout;

import java.util.Map;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
@EnableConfigurationProperties(CheckoutApplication.CheckoutProperties.class)
public class CheckoutApplication {

    private final CheckoutProperties properties;

    public CheckoutApplication(CheckoutProperties properties) {
        this.properties = properties;
    }

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }

    @GetMapping("/config-demo")
    public Map<String, Object> configDemo() {
        return Map.of(
                "message", properties.message(),
                "maxItems", properties.maxItems());
    }

    @Validated
    @ConfigurationProperties(prefix = "checkout")
    public record CheckoutProperties(
            @NotBlank String message,
            @Min(1) int maxItems) {
    }
}
```

The endpoint returns only the two non-sensitive exercise values. Do not apply this pattern of returning entire configurations to connection details, tokens, or passwords.

When the ConfigMap is loaded and no higher-precedence source overrides it, the expected response is:

```json
{
  "message": "Checkout in the learning environment",
  "maxItems": 25
}
```

The two results have distinct meanings: `message` proves the required value is present, while `maxItems=25` shows the value from the ConfigMap is used instead of the default `5` in the document declaring the import. Environment variables or command-line arguments can still override the imported source per Spring Boot's precedence order. When diagnosing, check those sources as well. [Precedence order with Kubernetes Config Data](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Validation helps detect missing or out-of-range values. It validates the final bound configuration rather than proving provenance: if an environment variable also supplies `checkout.message`, the application can still pass validation without using the intended value from the ConfigMap.

## 7. Distinguish optional, fail-fast, and Required Configuration

These three concepts act at different points:

| Mechanism | What to understand |
| --- | --- |
| `optional:` prefix | Belongs to Config Data, allowing missing locations to be ignored per the loader contract; not a guarantee to ignore all errors. |
| `spring.cloud.kubernetes.config.fail-fast` | Controls failing startup when an error occurs during Spring Cloud Kubernetes ConfigMap loading. |
| Property validation | Checks data the application needs after sources have been merged. |

Spring Boot describes `optional:` for cases where a location may be absent; do not assume it fixes a missing resolver, malformed YAML, or permission errors. A straightforward example for a non-required auxiliary file is `spring.config.import=optional:file:./local-overrides.yaml`. [Spring Boot optional locations](https://docs.spring.io/spring-boot/reference/features/external-config.html).

In the exercise, using `"kubernetes:"` and `config.fail-fast: true` expresses the intent to read configuration from the API and stop if loading raises an error. However, do not equate omitting `optional:` with a guarantee that every nonexistent ConfigMap halts the application. How the loader handles an empty or missing resource must be verified for the specific version; required business properties still need validation.

Example classification of outcomes for operators to inspect proactively:

| Situation | First checkpoint |
| --- | --- |
| `403 Forbidden` | Actual Pod ServiceAccount, RoleBinding, and permissions in the target namespace. |
| TLS error, timeout, or API connection failure | Network path, certificates, and Kubernetes client configuration. |
| ConfigMap not found | Name, namespace, profile, and loading logs. |
| Source exists but `checkout.message` is missing | Binding/validation error; do not look only at Deployment status. |
| Value present but not as expected | Environment variables, runtime arguments, and other sources declaring the same key. |

Do not enable an option that ignores all missing location errors application-wide just to make Pods start. Deciding whether to proceed or halt must reflect how essential each configuration group is.

## 8. Verification Workflow in the Cluster

The following commands are actions for the learner after building the image and applying manifests in their cluster.

Verify the resource and the identity reading configuration:

```powershell
kubectl get configmap checkout-settings -n learning
kubectl get deployment checkout-service -n learning -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl auth can-i get configmaps -n learning --as=system:serviceaccount:learning:checkout-config-reader
kubectl auth can-i list configmaps -n learning --as=system:serviceaccount:learning:checkout-config-reader
```

The `auth can-i --as` command requires the active account to have appropriate impersonation permissions. If impersonation is denied, you cannot conclude the Pod's ServiceAccount lacks permissions; ask an administrator to check that identity directly.

Observe the rollout and logs:

```powershell
kubectl rollout status deployment/checkout-service -n learning
kubectl logs deployment/checkout-service -n learning
kubectl get pods -n learning -l app=checkout-service
```

Ensure logs show the `k8s` profile is active. Look for configuration loading errors before looking for bean creation errors that depend on configuration. When a Pod restarts repeatedly, inspect previous logs and Pod events as well to distinguish application errors from probe failures.

Open a port-forward in one terminal and keep it running:

```powershell
kubectl port-forward deployment/checkout-service -n learning 8080:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://localhost:8080/config-demo'
Invoke-RestMethod -Uri 'http://localhost:8080/actuator/health/readiness'
```

Compare the business response against the expected JSON in Section 6. A successful startup without checking values is not enough to conclude the import loaded the right source.

## 9. Choose an Import Path When Configuration Is Mounted as Files

An application does not necessarily have to call the Kubernetes API to receive a ConfigMap or Secret. If the platform already mounts configuration as files, choose Spring Boot's file-reading mechanism based on the data shape:

| Provided data | Appropriate import |
| --- | --- |
| One YAML file containing multiple properties at `/etc/checkout/application.yaml` | `file:/etc/checkout/application.yaml` |
| Directory `/etc/checkout/` with files `checkout.message` and `checkout.max-items`, each holding one value | `configtree:/etc/checkout/` |
| ConfigMap read directly via Kubernetes client | `kubernetes:` with `spring.cloud.kubernetes.config.*` |

The rows in the table are alternative options, not a list to enable simultaneously. When reading only files or config trees, the application does not need the Kubernetes config starter simply because Kubernetes mounted those files. `configtree:` uses filenames to form property names; it does not parse an `application.yaml` file into a YAML tree. [Spring Boot Configuration trees](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html).

Thus, feature selection aligns with deployment needs: use the API when Kubernetes source features are required; use files when the platform already provides suitable files. Do not add DiscoveryClient or Spring Cloud LoadBalancer to solve a problem that is solely reading configuration data.

## 10. Startup Import vs. Runtime Updates

Declaring an import solves data loading during application preparation. It does not by itself define how to synchronize every bean after a ConfigMap changes. With the configuration record and controller in the example, the straightforward way to verify an update is to change the ConfigMap, rollout restart the Deployment, and call the endpoint again.

If updates without restarts are required, you must additionally design a refresh mechanism and identify which beans can actually be refreshed. Spring Cloud Kubernetes Configuration Watcher is a separate component that can send notifications via HTTP to a refresh endpoint or via Spring Cloud Bus; it requires appropriate permissions, source selection rules, and infrastructure. An updated volume mount also does not automatically change every already-bound value in Java. [Configuration Watcher mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Do not assume an immutable record held by the controller will be replaced on its own after a refresh event. Extending the example to dynamic updates requires choosing compatible binding styles and bean lifecycles, then verifying with requests before and after an update.

## 11. Common Declaration Mistakes to Recognize

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No resolver recognizes `kubernetes:` | Missing config starter or incompatible dependency set | Check starter, BOM, and runtime dependencies. |
| ConfigMap name in import suffix has no effect | Using an invented string instead of the source-selection mechanism | Keep `kubernetes:` import; move name/namespace to properties. |
| Import value includes quote characters | Copying YAML syntax into properties or environment variables incorrectly | Check the actual value passed to the process. |
| Import placed in `k8s` document but source is not read | Profile not activated | Check `SPRING_PROFILES_ACTIVE` and startup logs. |
| Logs show reading source twice via two mechanisms | Both legacy bootstrap and Config Data enabled | Pick one mechanism; audit dependencies and bootstrap configuration. |
| Pod Ready but `maxItems` is still `5` | Source did not participate or another configuration overrides it | Check source, reader identity, and precedence order. |
| ConfigMap edited but response does not change | Only startup loading is configured | Restart to verify, or design intentional refresh. |

Before considering the declaration complete, confirm four things: the resolver recognizes the right source type; the client looks up the right name and namespace; the Pod has read permissions; and the bound values in the application match expectations. For required data, add validation and test the failure path right in the staging/test environment.