# Profiles in Resource Names and Configuration Content

## Objectives and Scope

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, profiles can participate in both selecting Kubernetes resources and selecting configuration content inside a resource. Those two steps are distinct, even though both use names like `dev` or `prod`.

This lesson uses the `billing-service` application, reading the `billing-settings` base source in the `learning` namespace. We build three alternative designs: separate ConfigMaps per profile, profile-named contents inside one ConfigMap, and multi-document YAML with profile conditions. Each practice run uses only one design so the mechanism producing the final value is clear.

The examples take Spring Cloud Kubernetes 3.3.3 as the behavioral baseline, using Config Data via the Kubernetes API. Choose a compatible Spring Boot and Spring Cloud release train when deploying. This lesson only needs the ConfigMap feature; it does not require DiscoveryClient, Spring Cloud LoadBalancer, reading Secrets, or Configuration Watcher to select profile-based configuration at startup.

## 1. Distinguish where profiles appear

| Location | Example | Effect |
| --- | --- | --- |
| Spring Environment profile | `SPRING_PROFILES_ACTIVE=prod` | Determines the set of active profiles |
| Kubernetes resource name | `metadata.name: billing-settings-prod` | May be looked up as an extra source for the base source |
| Key holding file content | `data.billing-service-prod.yaml` | May be selected when parsing data inside a ConfigMap |
| Condition inside a YAML document | `spring.config.activate.on-profile: prod` | Includes the document only when the profile expression matches |
| Kubernetes namespace | `metadata.namespace: learning` | Defines resource scope and permissions; does not activate a profile |

The name `billing-settings-prod` does not automatically activate the `prod` profile. Conversely, activating the `prod` profile does not create a new ConfigMap or grant read permissions to the ServiceAccount.

Also do not treat `prod`, `production`, and `prd` as three interchangeable spellings. The profile name used must stay consistent across startup configuration, resource suffixes, and document conditions.

```mermaid
flowchart TD
    A[Active profiles determined] --> B[Select ConfigMaps by source name and profile]
    B --> C[Read data inside ConfigMap]
    C --> D[Select profile-matching content or document]
    D --> E[Merge properties]
    E --> F[Bind configuration to beans]
```

To diagnose accurately, you must first know which resources the application read, and only then examine which lines inside those resources participated in configuration.

## 2. Activating profiles before selecting configuration sources

An explicit way in a Deployment is passing the profile via environment variables:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: prod
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```

You can also pass `--spring.profiles.active=prod` when running the application. Ways of supplying properties still follow Spring Boot precedence order; inspect the effective value rather than looking at only one declared source. Spring Boot allows `spring.profiles.active` in profile-independent configuration, but forbids placing it inside a file or document that is already profile-specific. [Activating profiles in Spring Boot](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

In this example, the profile is supplied from the Deployment so source-selection details are available during import. Do not place `spring.profiles.active=prod` solely inside the `billing-settings-prod` ConfigMap and expect the application to discover that source automatically.

The `spring.config.activate.on-profile` condition also does not activate a profile. It only answers the question: should this document participate when the current profiles are active?

## 3. Initial application configuration

This example chooses the Fabric8 config starter:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

The Java and readiness snippets below also use `spring-boot-starter-web`, `spring-boot-starter-validation`, and `spring-boot-starter-actuator`. Dependencies must be managed with a compatible version set. If using the official Kubernetes Java Client family, replace the config starter with `spring-cloud-starter-kubernetes-client-config`; pick one client family for the application. [Spring Cloud Kubernetes starters](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

Contents of `application.yaml` packaged with the application:

```yaml
spring:
  application:
    name: billing-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: billing-settings
        namespace: ${POD_NAMESPACE}
        include-profile-specific-sources: true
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

The base source name is `billing-settings`, while the application name is `billing-service`. The two values are separated intentionally to show that resource name and content name are not the same concept.

`kubernetes:` activates the Spring Cloud Kubernetes importer; do not put profiles or resource names into the import string with an invented syntax. This Config Data approach must not be combined with loading Kubernetes PropertySources via legacy bootstrap. [Kubernetes import mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 4. Design A: profiles in ConfigMap names

Create the base source and two variants in the `learning` namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings
  namespace: learning
data:
  billing.variant: "resource-base"
  billing.retry-limit: "2"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings-dev
  namespace: learning
data:
  billing.variant: "resource-dev"
  billing.retry-limit: "3"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings-prod
  namespace: learning
data:
  billing.variant: "resource-prod"
  billing.retry-limit: "5"
```

With a base source and `include-profile-specific-sources: true`, active profiles participate in forming additional source names. The documentation describes reading the base source before profile-suffixed sources, such as `config-map-one` followed by `config-map-one-dev`. [Profile-suffixed ConfigMap sources](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

In this lesson, no higher-priority source overrides them and each run activates only one profile:

| Active profile | Sources in Design A | `billing.variant` | `billing.retry-limit` |
| --- | --- | --- | --- |
| `dev` | `billing-settings`, `billing-settings-dev` | `resource-dev` | `3` |
| `prod` | `billing-settings`, `billing-settings-prod` | `resource-prod` | `5` |

Merging happens property by property. A profile-specific source does not have to replace the entire content of the base source; a property present only in the base source can still be retained.

Do not set `config.name: billing-settings-prod` just to enable production. When the name already carries a suffix while profile-specific source lookup remains enabled, the application can look for names like `billing-settings-prod-prod`. Configure the proper base name or use explicit sources with clear intent.

### Disabling additional resource lookup by profile

The `spring.cloud.kubernetes.config.include-profile-specific-sources` property defaults to `true` in the illustrative branch. [Configuration properties list](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

You can replace the `config` section under `spring.cloud.kubernetes` with:

```yaml
config:
  enabled: true
  enable-api: true
  namespace: ${POD_NAMESPACE}
  fail-fast: true
  include-profile-specific-sources: false
  sources:
    - name: billing-settings
      include-profile-specific-sources: false
```

Settings on an individual `sources` entry can override the global choice. With the example above, activating `prod` still keeps the `prod` profile in Environment, but does not automatically add `billing-settings-prod` to the resources looked up from the base source.

This flag is not a security filter. If you explicitly list `billing-settings-prod` as a source, that resource name does not automatically become a condition to read it only when the `prod` profile is active.

## 5. Design B: profiles in embedded content names

This is an alternative to Design A. Set `include-profile-specific-sources: false` to prevent suffixed ConfigMaps from the earlier exercise from participating. Read only a single `billing-settings` resource with the following data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings
  namespace: learning
data:
  billing-service.yaml: |-
    billing:
      variant: file-base
      retry-limit: 2
  billing-service-dev.yaml: |-
    billing:
      variant: file-dev
      retry-limit: 3
  billing-service-prod.properties: |-
    billing.variant=file-prod
    billing.retry-limit=5
```

Here, there is no resource named `billing-service-prod.properties`. That is a key inside `data` holding a configuration content string. Kubernetes sees only one ConfigMap; Spring Cloud Kubernetes performs the step of selecting the matching content.

With `spring.application.name=billing-service`, the base and profile-specific content names match the application name. The processor orders base content before content for active profiles; standalone properties can be processed afterward. This is the behavior shown in the data processor of version 3.3.3. [Data entry selector by name and profile](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SourceDataEntriesProcessor.java).

Expected results when activating only one profile and with no external overrides:

| Profile | Resource read | Selected contents | Result variant/retry-limit |
| --- | --- | --- | --- |
| `dev` | `billing-settings` | `billing-service.yaml` and `billing-service-dev.yaml` | `file-dev` / `3` |
| `prod` | `billing-settings` | `billing-service.yaml` and `billing-service-prod.properties` | `file-prod` / `5` |

Setting `include-profile-specific-sources: false` does not disable profile-based content selection inside a ConfigMap that has already been read. It affects the step of looking up additional ConfigMaps in Design A.

### Do not use the single-key case as proof of profile filtering

A ConfigMap containing only a single key named as a YAML/properties file is handled via a special branch: the reader can parse the content regardless of the filename. Therefore, a single key named `billing-service-prod.yaml` is not a reliable way to prevent data from applying when another profile is active.

If your intent is selection by content name, use a clearly recognized multi-entry structure as in the example above. If your intent is placing conditions directly inside the content, use YAML documents in Design C.

## 6. Design C: profile conditions inside YAML documents

Continue reading only the `billing-settings` resource with suffixed resource lookup disabled. Replace all of Design B's `data` with one YAML content entry:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings
  namespace: learning
data:
  application.yaml: |-
    billing:
      variant: document-base
      retry-limit: 2
    ---
    spring:
      config:
        activate:
          on-profile: dev
    billing:
      variant: document-dev
      retry-limit: 3
    ---
    spring:
      config:
        activate:
          on-profile: prod
    billing:
      variant: document-prod
      retry-limit: 5
```

The `---` markers here sit **inside the string** `data.application.yaml`, so they split application configuration documents. They differ from `---` at the same indentation level as `apiVersion` in Design A, which separates Kubernetes resources within a manifest.

The first document has no profile condition, so it supplies base configuration. The `dev` or `prod` document contributes only when its condition matches. In the 3.3.3 source code, the YAML parser prioritizes `spring.config.activate.on-profile` and evaluates the expression against the Environment's profiles. [Condition processor in embedded YAML](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/PropertySourceUtils.java).

| Active profile | Participating documents | Result variant/retry-limit |
| --- | --- | --- |
| `dev` | Base and `dev` | `document-dev` / `3` |
| `prod` | Base and `prod` | `document-prod` / `5` |
| Neither `dev` nor `prod` active | Base | `document-base` / `2` |

A condition can be an expression, such as `"prod & observability"`; in that case both profiles must match. Do not assume that running inside Kubernetes proves a profile named `kubernetes` or `k8s` was automatically activated.

### Do not put activation properties inside conditional documents

The following example is not a way to automatically activate extra profiles from a document that is already profile-conditional:

```yaml
spring:
  config:
    activate:
      on-profile: prod
  profiles:
    active: observability
```

Place the active profile set or profile groups in profile-independent startup configuration, or pass them from the deployment environment. That keeps source selection and document selection driven by clear inputs.

Older examples may use `spring.profiles: prod` to select a document. Spring Boot recommends migrating document conditions to `spring.config.activate.on-profile`; do not mistakenly change it to `spring.profiles.active`, because those two properties serve different purposes. [Spring Boot Config Data Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-Config-Data-Migration-Guide).

### Limitations when using embedded properties

Do not substitute multi-document YAML with an `application.properties` string containing `#---` and assume every loader splits documents the same way Spring Boot reads local files. With the API path in the illustrative version, properties content passes through the `Properties` reader; `#---` does not automatically become a profile-based document selector. When profile-specific properties are needed, use individually named keys as in Design B, or separate resources as in Design A.

## 7. When multiple profiles are active or organizational styles are mixed

If both `dev` and `prod` are active, Design C has both matching documents. For the same key, a matching document appearing later in the YAML can override an earlier document. In the snippet written above, the `prod` document comes last, so it supplies `document-prod` and `5`.

Do not use this conclusion to infer that the profile listed later after a comma always wins in every mechanism. Document order, source order, and content merging are separate layers. A combination like `prod,observability` is usually easier to manage than `dev,prod` if each profile owns a distinct configuration group and avoids unintended conflicts.

It is also possible to combine resource suffixes with inner documents, but data only takes effect when it passes both selection steps. Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings-prod
  namespace: learning
data:
  application.yaml: |-
    spring:
      config:
        activate:
          on-profile: dev
    billing:
      variant: conflicting-selection
      retry-limit: 9
```

With the `prod` profile, the resource name may be found, yet the document is only meant for `dev`. Do not conclude that reading a `*-prod` resource means all data inside takes effect for production.

Additionally, a standalone key like `billing.retry-limit: "8"` placed alongside embedded contents can further alter the merge outcome. Environment variables or command-line arguments can also override values from Config Data according to Spring Boot's precedence order. When investigating, examine the final value and its origin, not just one open document. [Spring Boot configuration source ordering](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

## 8. Preparing permissions and a test Deployment

The `learning` namespace must exist beforehand. The example below is for a learning cluster; replace the placeholder image with an image containing the application and corresponding dependencies:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: billing-config-reader
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: billing-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: billing-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: billing-config-reader
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: billing-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-service
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: billing-service
  template:
    metadata:
      labels:
        app: billing-service
    spec:
      serviceAccountName: billing-config-reader
      containers:
        - name: app
          image: YOUR_REGISTRY/billing-service:demo
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
```

The Role grants `get` and `list` on ConfigMaps in the learning namespace; `list` is not restricted to a single name. If policy requires a `resourceNames` list, account for all base/suffixed names and the client's actual request behavior. The example does not watch for changes yet, so neither `watch` nor Secret read permission is granted. [Kubernetes API permissions for Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

Profiles are a configuration-selection mechanism, not an authorization isolation boundary. Separating namespaces, ServiceAccounts, and access policies is a separate deployment decision when environments must be isolated.

## 9. Observing the profiles and configuration bound by the application

Illustrative application on Java 17 or higher:

```java
package com.example.billing;

import java.util.Map;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.core.env.Environment;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
@EnableConfigurationProperties(BillingApplication.BillingSettings.class)
public class BillingApplication {

    private final BillingSettings settings;
    private final Environment environment;

    public BillingApplication(BillingSettings settings, Environment environment) {
        this.settings = settings;
        this.environment = environment;
    }

    public static void main(String[] args) {
        SpringApplication.run(BillingApplication.class, args);
    }

    @GetMapping("/billing-settings")
    public Map<String, Object> billingSettings() {
        return Map.of(
                "activeProfiles", environment.getActiveProfiles(),
                "variant", settings.variant(),
                "retryLimit", settings.retryLimit());
    }

    @Validated
    @ConfigurationProperties(prefix = "billing")
    public record BillingSettings(
            @NotBlank String variant,
            @Min(1) int retryLimit) {
    }
}
```

With Design A and the `prod` profile, the expected response when no other overrides exist is:

```json
{
  "activeProfiles": ["prod"],
  "variant": "resource-prod",
  "retryLimit": 5
}
```

With Design B, `variant` should be `file-prod`; with Design C, it should be `document-prod`. The `variant` field is merely a non-sensitive value for observing the exercise, not proof that a specific source was read.

Validation checks the final configuration after merging. It does not guarantee that every expected resource exists or that the actual profile matches deployment policy. If the base source still provides valid values, the application can run with base configuration when a profile-specific source is missing; compare against expected results separately.

## 10. Practicing verification in the cluster

The following commands are for learners after preparing the image, applying one data design, and deploying the application.

Check the resource list and logs:

```powershell
kubectl get configmap -n learning
kubectl get configmap billing-settings -n learning -o yaml
kubectl logs deployment/billing-service -n learning
kubectl rollout status deployment/billing-service -n learning
```

For Design A, also inspect the profile-specific resource:

```powershell
kubectl get configmap billing-settings-prod -n learning -o yaml
```

For Design B or C, confirm `include-profile-specific-sources` is disabled and that no data from a previous design was accidentally left inside `billing-settings`. Setting a new key does not mean all old keys disappeared after every type of update.

Read the actual profile passed into the Deployment:

```powershell
kubectl get deployment billing-service -n learning -o jsonpath='{.spec.template.spec.containers[0].env}'
```

Open port forwarding and keep that terminal running:

```powershell
kubectl port-forward deployment/billing-service -n learning 8080:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://localhost:8080/billing-settings'
Invoke-RestMethod -Uri 'http://localhost:8080/actuator/health/readiness'
```

In the learning environment, switch the profile to `dev`:

```powershell
kubectl set env deployment/billing-service -n learning SPRING_PROFILES_ACTIVE=dev
kubectl rollout status deployment/billing-service -n learning
```

This Pod template change triggers a new rollout. Once the new Pod is ready, reopen port-forward if needed and verify the `dev` profile, design-appropriate `variant`, and `retryLimit=3`.

Results to verify for each design:

| Design | With `dev` | With `prod` | Distinguishing point |
| --- | --- | --- | --- |
| A: suffixed resource | `resource-dev`, `3` | `resource-prod`, `5` | Set of resources read changes |
| B: profile-named content | `file-dev`, `3` | `file-prod`, `5` | Resource stays the same, selected data entry changes |
| C: conditional document | `document-dev`, `3` | `document-prod`, `5` | Resource and key stay the same, matching document changes |

## 11. Troubleshooting and update limitations

| Symptom | Checkpoints |
| --- | --- |
| `*-prod` ConfigMap exists, yet app uses base configuration | Actual profile, suffix lookup flag, base name, namespace, and permissions |
| Suffix lookup disabled, yet profile-specific values still appear | Profile-named content or conditional document inside base resource |
| Resource read, yet properties missing | Conditional document did not match or content name was not recognized |
| A file named `*-prod.yaml` still takes effect unexpectedly | Check the processing branch when a ConfigMap has only one key |
| Two profiles active, yet values differ from prediction | Determine source order, data entry order, and document order; check other overrides |
| `403 Forbidden` error only for one config combination | Permissions and exact resource names requested by the client |
| ConfigMap edited, yet bean holds old values | Lesson only loads at startup; no appropriate refresh path exists yet |

To reload configuration after editing data while keeping the current profile, this lesson uses rollout restart:

```powershell
kubectl rollout restart deployment/billing-service -n learning
kubectl rollout status deployment/billing-service -n learning
```

Changing a profile is a startup input change, distinct from updating values in an already-used source. Do not expect a refresh event to automatically switch the entire application to a new set of profiles, re-select all beans, and re-select all sources like a full restart.

If Configuration Watcher is needed to update data while the application runs, separately design permissions, watched sources, notification routing to the application, and bean lifecycles. Readiness `UP` does not inherently confirm that beans are using the right profile configuration or latest version. [Configuration Watcher mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

When organizing configuration by profile, record three facts for each environment: which profiles are active, which resources may be read, and where the final value is decided. Choose one primary organization pattern and combine additional mechanisms only when deployment needs demand it.
