# Consistent Naming of Resources, Keys, and Labels

In the **SPRING_CLOUD_KUBERNETES** module, Spring applications integrate with Kubernetes through DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. This lesson belongs to the **Configuration Design** chapter and focuses on an operational contract that is easily overlooked: which name is used to locate a resource, which key is read by code, and which label selects the intended set of objects.

A good convention helps the development team answer three questions when looking at a manifest: which application this configuration belongs to, what purpose it serves, and which components reference it. The convention must also distinguish Kubernetes constraints from project-specific choices; a syntactically valid name does not automatically convey the right meaning.

The running example is an ordering service in the `commerce-staging` namespace. The lesson uses a single consistent set of names to describe volume-based configuration, source selection with Spring Cloud Kubernetes, and Configuration Watcher notification routing. The Spring Cloud Kubernetes snippets follow the Config Data mechanism of the 3.3 branch; when using a different version, verify the properties for that exact version.

## 1. Separate the Three Kinds of Names Before Writing Conventions

Resource names, configuration keys, and labels may contain similar words, yet they perform different jobs:

| Component | Example | What is it used for? |
| --- | --- | --- |
| Namespace | `commerce-staging` | Defines the scope of a resource |
| ConfigMap name | `order-service-main-runtime` | References a specific configuration resource |
| Secret name | `order-service-main-partner` | References a resource containing authentication credentials |
| Data key | `order.partner.connect-timeout` | Provides a property or a filename when mounted |
| Application label | `app.kubernetes.io/name: "order-service"` | Groups resources by logical application |
| Instance label | `app.kubernetes.io/instance: "order-service-main"` | Distinguishes installations of the same application |
| Annotation | `config.example.com/schema-version: "1"` | Attaches descriptive metadata or metadata intentionally read by tooling |

`metadata.name` does not automatically become a prefix for keys in `data`. Nor does the `app.kubernetes.io/name` label automatically set `spring.application.name` for the Java process. If values should relate to each other, the manifest or deployment tool must declare that relationship.

```mermaid
flowchart LR
    A[Namespace and resource name] --> B[Locate the right ConfigMap or Secret]
    B --> C[Data key and mount path]
    C --> D[Property read by Spring]
    E[Labels and selector] --> F[Select resource set or Pods]
    G[Annotations with consumers] --> H[Tracing or tool control]
```

A useful diagnostic technique is identifying which layer has the mismatch. A wrong source name prevents the application from finding the ConfigMap; a wrong key prevents binding from receiving the expected property; a wrong label causes a selector to match too few or the wrong objects.

## 2. Choosing a Stable Identifier Set for an Application

In the example, the agreed values are as follows:

| Concept | Convention Value |
| --- | --- |
| Logical application | `order-service` |
| Main installation | `order-service-main` |
| Environment namespace | `commerce-staging` |
| Deployment | `order-service-main` |
| Service | `order-service-main` |
| `spring.application.name` | `order-service-main` |
| Runtime ConfigMap | `order-service-main-runtime` |
| Partner auth Secret | `order-service-main-partner` |
| Business property prefix | `order.partner` |

This is an example convention, not a Kubernetes or Spring requirement that all names be equal. Giving the Service, Deployment, and `spring.application.name` the same name reduces the number of mappings to remember; the suffixes on ConfigMap and Secret express each resource's role.

If the same namespace also runs a canary release, use instance `order-service-canary`, sharing the `order-service` application family, while defining separate Deployment, Service, and configuration references. Do not share the same instance label across two installations that you want to operate independently.

If staging and production live in separate namespaces, you can use the same set of resource names in each namespace. Code still reads `order.partner.*` keys; the environment determines the values. There is no need to create separate properties like `order.partner.production-api-key` and `order.partner.staging-api-key` just to select the environment.

For ConfigMaps and Secrets, the identifying tuple to keep in mind consists of resource kind, namespace, and name. Two different resource kinds can share the same name; two resources of the same kind can also share the same name in different namespaces. Therefore, saying "a resource named X exists" is not enough to prove the application references the intended object. See [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

## 3. Distinguishing Kubernetes Syntax from Project Conventions

ConfigMaps and Secrets use DNS subdomain naming constraints. For a ConfigMap, keys in `data` allow only letters, digits, hyphens, underscores, or dots; keys do not use the same rule set as resource names. See the [ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Secret](https://kubernetes.io/docs/concepts/configuration/secret/) documentation.

A project convention can be stricter than API limits so names work consistently with Services, namespaces, and deployment tools:

| Target | Suggested Convention for This Lesson |
| --- | --- |
| Application, instance, and resource names | Lowercase letters, digits, and `-`; start with a letter, end with a letter or digit |
| Project-generated name length | No more than 63 characters, including suffixes added by tooling |
| Configuration name structure | `<instance>-<purpose>` |
| Spring properties | Lowercase; dots separate groups, hyphens separate words |
| Custom labels | Use an intentionally owned organization DNS prefix or example domain |

For example, the project's resource names can follow the pattern:

```text
^[a-z][a-z0-9]*(-[a-z0-9]+)*$
```

This pattern must be checked together with length limits; it is a local convention, not a complete expression for all valid Kubernetes names. For instance, ConfigMap allows dots in its name, but the project intentionally uses only hyphens for consistency with other resource types.

| Name | Assessment Against Project Convention |
| --- | --- |
| `order-service-main-runtime` | Clear instance and purpose |
| `OrderService_Config` | Mixes uppercase, underscores, and word separators |
| `config-final-new` | Indicates neither owner nor role |
| `order-service-main-runtime-prod-latest-final` | Repeats environment, state, and hard-to-maintain terms |
| `order-service-main-partner-r3` | Reasonable if `r3` is an intentionally managed resource revision |

Words like `latest`, `new`, or `final` do not confer precedence in Spring and do not tell you precisely what content is deployed. Using them as version signals allows the name to stay unchanged while its meaning keeps shifting.

## 4. Naming by Role and Lifecycle Management Strategy

There is no need to cram every configuration entry into one resource just because the application has a single `spring.application.name`. Resources can be split by owner, data type, and update cadence:

| Name | Role |
| --- | --- |
| `order-service-main-runtime` | Non-sensitive timeouts, URLs, and feature flags |
| `order-service-main-partner` | Credentials used to call the partner |
| `order-service-main-database` | Database credentials if needed by the application |
| `checkout-platform-defaults` | Shared defaults with a clear scope and owner |

Suffixes must share a consistent vocabulary. If one team uses `runtime` and another uses `settings` for the same meaning, querying tools become harder to predict. Conversely, do not force every resource to use the same suffix if their lifecycles differ.

Choose one of two naming policies explicitly:

- **Stable name:** update the contents of `order-service-main-runtime`; track changes via revisions and rollout or refresh processes.
- **Versioned name:** create names like `order-service-main-runtime-r2`, update consumers to reference that revision, and retain older revisions for consumers still using them.

Either policy can work well. A stable name does not automatically cause running beans to update; a versioned name does not automatically move a Deployment to the new version either. Naming is only one part of the deployment contract.

When tooling generates names with hash prefixes or suffixes, inspect the rendered name and every reference to it. Do not assume a name string written inside Spring configuration will be rewritten automatically just because the tool updated standard manifest references.

## 5. Spring Keys Should Reflect Business Semantics

Standardize on canonical forms such as:

```text
order.partner.base-url
order.partner.connect-timeout
order.partner.read-timeout
order.partner.api-key
order.features.express-shipping.enabled
order.config-revision
```

The prefix identifies the business domain; the leaf expresses the property's meaning. The same prefix can span both ConfigMap and Secret: URL and timeouts live in the ConfigMap, while `api-key` lives in the Secret. Do not rename the property to `secret.order.partner.api-key` just because its storage mechanism is a Secret.

Top-level names like `url`, `timeout`, or `password` become hard to distinguish when an application calls multiple systems. Names like `v1-key` or `new-timeout` tie key names to a deployment phase, causing code and documentation to drift quickly out of sync.

For units of measurement, choose a clear contract:

| Representation | Corresponding Contract |
| --- | --- |
| `order.partner.connect-timeout: "2s"` | Binds to `Duration`, value carries its own unit |
| `order.partner.connect-timeout-ms: "2000"` | Number defined to mean milliseconds |
| `timeout: "2000"` | Unclear which system and unclear which unit |

Do not switch from milliseconds to seconds while keeping the old key's interpretation unchanged. That is a contract change even if the resource name stays the same.

Spring Boot supports relaxed binding, but you should maintain one canonical spelling across documentation and configuration sources. Variations in case, hyphens, underscores, or camelCase can map to the same Java property; do not use formatting differences to represent two configurations with different meanings.

Mapping example:

| Usage Context | Name |
| --- | --- |
| Canonical key in configuration | `order.partner.api-key` |
| Java field under prefix `order.partner` | `apiKey` |
| Environment variable per Spring Boot rules | `ORDER_PARTNER_APIKEY` |

The rule for converting to environment variables replaces dots with underscores, removes hyphens, and converts to uppercase. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 6. Distinguishing Property Keys from Document-Containing Keys

A ConfigMap can use flat keys:

```yaml
data:
  order.partner.base-url: "https://partner.example.invalid"
  order.partner.connect-timeout: "2s"
  order.partner.read-timeout: "5s"
```

Or contain a complete YAML document:

```yaml
data:
  application.yaml: |-
    order:
      partner:
        base-url: https://partner.example.invalid
        connect-timeout: 2s
        read-timeout: 5s
```

In the first form, each key is already a property name. In the second form, `application.yaml` is the name of a document containing properties. When mounted, the key also determines the filename unless `items` remaps the path.

The reading path must match how keys are structured:

| Volume Layout | Corresponding Spring Boot Import |
| --- | --- |
| Single `application.yaml` file containing YAML configuration | `file:/etc/order-config/application.yaml` |
| Multiple files, each holding one property value | `configtree:/etc/order-config/` |

Importing a directory with `configtree:` does not automatically parse the contents of an `application.yaml` file into its individual properties. If reading through Spring Cloud Kubernetes, document key names must also follow the handling rules of the loader and version in use; avoid mixing arbitrary document-naming styles within the same ConfigMap.

Choose one dominant style for a configuration group so operators know whether changing a key affects a Java property or a filename. The complete example below uses flat keys for both the ConfigMap and Secret.

## 7. Building a Consistent Set of Meaningful Labels

Use Kubernetes recommended labels for common dimensions:

| Label | Example Value | Meaning |
| --- | --- | --- |
| `app.kubernetes.io/name` | `order-service` | Logical application |
| `app.kubernetes.io/instance` | `order-service-main` | Specific installation |
| `app.kubernetes.io/part-of` | `checkout` | Larger system |
| `app.kubernetes.io/component` | `api` | Architectural role |
| `app.kubernetes.io/managed-by` | `kubectl` | Tool actually managing the resource in the example |
| `app.kubernetes.io/version` | `1.0.0` | Application version when meaningful for the object |

These are recommended labels for tooling and querying, not mandatory fields for Kubernetes to understand the concept of an application. See [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/).

For custom needs, define an owned vocabulary:

```yaml
labels:
  config.example.com/purpose: "runtime"
  config.example.com/owner-team: "checkout"
```

The `config.example.com` domain in this lesson is an illustrative name. In your organization, pick a prefix your team controls rather than inventing keys inside namespaces reserved for other tools. The `kubernetes.io/` and `k8s.io/` prefixes are reserved by Kubernetes.

A label key has a name segment, optionally prefixed with a DNS prefix and `/`. Both the name segment and the value have length limits; for example, the name segment is at most 63 characters, and the value is at most 63 characters. Labels are not for URLs, JSON, long notes, or credentials. Syntax details are in [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Write label values as strings, such as `"true"`, `"1"`, `"1.0.0"`, to prevent YAML from interpreting them as other types. Putting labels on a Deployment does not copy them onto Pods automatically; declare them properly under `spec.template.metadata.labels` when selectors or tools need to read Pod labels.

## 8. Using Annotations for Descriptive Information and Tool Contracts

Information such as configuration documentation, revisions, schema versions, or lists of apps receiving refreshes may fit annotations better than labels:

```yaml
annotations:
  config.example.com/schema-version: "1"
  config.example.com/revision: "cfg-20261124-01"
  config.example.com/description: "Timeouts and URL for the client calling the ordering partner"
```

Annotations are not used like regular label selectors. However, an annotation can influence behavior if a controller is designed to read it. Therefore, distinguish descriptive project annotations from control annotations interpreted by a tool.

`schema-version: "1"` is a metadata convention and does not cause Kubernetes or Spring to validate business schemas automatically. To enforce compatibility checks, a consumer or deployment pipeline must perform them. Configuration revision should also not be conflated with application image version.

Both labels and annotations are metadata, not places to store secret values. Resource names must likewise never contain tokens, passwords, or sensitive identifiers. See [Kubernetes Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/).

## 9. A Consistent Illustrative Manifest Set

The following example chooses **volume mounts and Spring Boot Config Data**. This approach clearly shows the link between resource names, keys, and files, while not requiring the Java process to call the Kubernetes API merely to receive configuration.

The credential values are dummy data; the `example.invalid` URL is an illustrative address that must be replaced with your practice environment's endpoint. The `image` field must also be replaced with your packaged application image.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce-staging
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service-main-runtime
  namespace: commerce-staging
  labels:
    app.kubernetes.io/name: "order-service"
    app.kubernetes.io/instance: "order-service-main"
    app.kubernetes.io/part-of: "checkout"
    app.kubernetes.io/component: "api"
    app.kubernetes.io/managed-by: "kubectl"
    config.example.com/purpose: "runtime"
    config.example.com/owner-team: "checkout"
  annotations:
    config.example.com/schema-version: "1"
    config.example.com/revision: "cfg-20261124-01"
data:
  order.partner.base-url: "https://partner.example.invalid"
  order.partner.connect-timeout: "2s"
  order.partner.read-timeout: "5s"
  order.config-revision: "cfg-20261124-01"
---
apiVersion: v1
kind: Secret
metadata:
  name: order-service-main-partner
  namespace: commerce-staging
  labels:
    app.kubernetes.io/name: "order-service"
    app.kubernetes.io/instance: "order-service-main"
    app.kubernetes.io/part-of: "checkout"
    app.kubernetes.io/component: "api"
    app.kubernetes.io/managed-by: "kubectl"
    config.example.com/purpose: "partner-credentials"
    config.example.com/owner-team: "checkout"
  annotations:
    config.example.com/schema-version: "1"
type: Opaque
stringData:
  order.partner.api-key: "training-only-api-key"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service-main
  namespace: commerce-staging
  labels:
    app.kubernetes.io/name: "order-service"
    app.kubernetes.io/instance: "order-service-main"
    app.kubernetes.io/part-of: "checkout"
    app.kubernetes.io/component: "api"
    app.kubernetes.io/managed-by: "kubectl"
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: "order-service"
      app.kubernetes.io/instance: "order-service-main"
      app.kubernetes.io/component: "api"
  template:
    metadata:
      labels:
        app.kubernetes.io/name: "order-service"
        app.kubernetes.io/instance: "order-service-main"
        app.kubernetes.io/part-of: "checkout"
        app.kubernetes.io/component: "api"
        app.kubernetes.io/version: "1.0.0"
      annotations:
        config.example.com/revision: "cfg-20261124-01"
    spec:
      containers:
        - name: application
          image: registry.example.com/training/order-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: kubernetes
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/order-config
              readOnly: true
            - name: partner-credentials
              mountPath: /etc/order-secrets
              readOnly: true
      volumes:
        - name: runtime-config
          configMap:
            name: order-service-main-runtime
        - name: partner-credentials
          secret:
            secretName: order-service-main-partner
---
apiVersion: v1
kind: Service
metadata:
  name: order-service-main
  namespace: commerce-staging
  labels:
    app.kubernetes.io/name: "order-service"
    app.kubernetes.io/instance: "order-service-main"
    app.kubernetes.io/part-of: "checkout"
    app.kubernetes.io/component: "api"
    app.kubernetes.io/managed-by: "kubectl"
spec:
  selector:
    app.kubernetes.io/name: "order-service"
    app.kubernetes.io/instance: "order-service-main"
    app.kubernetes.io/component: "api"
  ports:
    - name: http
      port: 80
      targetPort: http
```

In `application-kubernetes.yml` of the Spring application:

```yaml
spring:
  application:
    name: order-service-main
  config:
    import:
      - "configtree:/etc/order-config/"
      - "configtree:/etc/order-secrets/"
```

Because `items` is not used to rename files, the key `order.partner.api-key` is mounted as `/etc/order-secrets/order.partner.api-key`. After import, code continues to use the property `order.partner.api-key`. The Secret name does not become part of this property.

The revision appears in the ConfigMap annotation, the non-sensitive property, and the Pod template annotation because the example intentionally declares the same value in all three places. Kubernetes does not automatically synchronize the three locations. When using rendering tools, generate them from a single source of truth to reduce drift.

Example Java record illustrating contract names and data types:

```java
package com.example.orders;

import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "order.partner")
@Validated
public record OrderPartnerProperties(
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout,
        @NotBlank String apiKey
) {
}
```

Register the record with `@EnableConfigurationProperties(OrderPartnerProperties.class)` on the application configuration and include `spring-boot-starter-validation` so constraints are enforced. The example uses Java 17 or later and Jakarta annotations. Add business constraints if you want to enforce positive timeouts or URL schemes; `@NotNull` only checks presence.

Do not log the entire record because `apiKey` is a sensitive field. For tracing, use `order.config-revision` or chosen non-sensitive markers.

## 10. Selectors Must Remain Stable Across Releases

The Service in the manifest selects Pods by application, instance, and component. If `order-service-canary` is added later, the different instance label prevents the main Service from accidentally selecting canary Pods.

Do not put image versions or configuration revisions into a stable selector just for convenient querying:

```yaml
# Unsuitable example for a selector that must remain stable across releases:
selector:
  app.kubernetes.io/version: "1.0.0"
```

When Pods move to `1.0.1` while the Service selector remains `1.0.0`, the Service may fail to select the new Pods. You can keep the version label on Pods for observability, while selectors use identifying dimensions that do not change per release. For a Deployment, the selector must also match the Pod template labels and has its own immutability/update rules; do not treat changing a selector convention like editing a comment.

Labels do not guarantee uniqueness. A query by `app.kubernetes.io/name=order-service` can return multiple instances; add `app.kubernetes.io/instance=order-service-main` when you need that specific installation. Comma-separated conditions in a selector are combined with logical AND semantics.

Consistent label names also do not prove a Pod is healthy: readiness and liveness are still determined by probes, application state, and health design. Version or revision labels only aid tracing and do not replace probe results.

## 11. When Moving to Spring Cloud Kubernetes, Keep Source References Explicit

If you choose to read the ConfigMap via the API instead of a volume, you must specify the exact name `order-service-main-runtime`; default discovery based on `spring.application.name=order-service-main` will not guess the `-runtime` suffix.

One configuration option for the 3.3 branch, still receiving the Secret via volume, is:

```yaml
spring:
  application:
    name: order-service-main
  config:
    import:
      - "kubernetes:"
      - "configtree:/etc/order-secrets/"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: commerce-staging
        include-profile-specific-sources: false
        sources:
          - name: order-service-main-runtime
      secrets:
        enabled: false
```

This is an alternative ConfigMap reading path to the previous example. It requires the appropriate Spring Cloud Kubernetes config starter and ServiceAccount/RBAC permissions to read ConfigMaps in the target namespace. The Secret volume remains unchanged. Do not use both the API path and a volume simultaneously for the same ConfigMap group unless you intentionally design for duplicate loading and precedence.

`include-profile-specific-sources: false` keeps the chosen name list explicit. If you enable profile-specific sources, include names like `order-service-main-runtime-prod` in your convention. A name with a `-prod` suffix does not automatically activate the `prod` profile.

How source names and profile-specific sources are selected is described in [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

If using labels to select sources, agree on enough dimensions to distinguish instance and purpose. For example, conditions for a runtime source include the instance label and `config.example.com/purpose: "runtime"`; selecting only by logical application could pull configuration from multiple instances. A single selector can match multiple resources, so do not rely on the returned display order of resources to implicitly decide which source overrides another.

Label selectors also do not grant RBAC permissions. Putting a label meaning "belongs to checkout team" does not prevent a ServiceAccount with broad permissions from reading other resources. Names and labels serve identification, while actual read access is governed by policy.

## 12. Configuration Watcher Needs Metadata True to Its Semantics

The ConfigMap in the example is named `order-service-main-runtime`, whereas the application is discovered under service name `order-service-main`. If using Configuration Watcher, review the refresh target mapping; do not assume the watcher strips the `-runtime` suffix.

Example adding metadata once an appropriate watcher mechanism is designed and deployed:

```yaml
metadata:
  name: order-service-main-runtime
  namespace: commerce-staging
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "order-service-main"
```

This is the metadata fragment to merge into the existing ConfigMap, preserving the project's labels and annotations. The dedicated label lets the watcher identify the source per its configuration; the annotation explicitly specifies the target application name when the source name differs from the application name. Secrets have corresponding metadata keys according to the watcher documentation.

The `app.kubernetes.io/*` labels do not replace the control label `spring.cloud.kubernetes.config`. Adding labels also does not automatically deploy the watcher, grant RBAC, expose refresh endpoints, or guarantee that every bean will update. See [Configuration Watcher 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Similarly, in DiscoveryClient or Spring Cloud LoadBalancer, the object to look up is typically the Service and its corresponding service identifier, not the ConfigMap name. Using a shared naming family helps operators correlate objects; each mechanism still must reference the right resource kind.

## 13. Renaming Is a Breaking Change to the Reference Contract

Changing `metadata.name` actually requires a resource bearing the new name; do not treat it as editing the contents of the same object. Before migrating from `order-service-main-runtime` to `order-service-main-runtime-r2`, list the consumers that need updating:

| Reference Location | What to Check |
| --- | --- |
| `volumes[].configMap.name` | ConfigMap name mounted by the Pod |
| `volumes[].secret.secretName` | Secret name mounted by the Pod |
| `configMapKeyRef` or `secretKeyRef` | Resource name and key name |
| `spring.cloud.kubernetes.config.sources` | Source name and namespace read via API |
| `spring.cloud.kubernetes.secrets.sources` | Secret source if designed to be read via API |
| Watcher configuration or annotations | Watched source and target application |
| RBAC with `resourceNames` | Allowed names in the corresponding policy |
| Rendering tools, GitOps, or deployment docs | Generated names and post-render references |

A controlled rename sequence:

1. Create the new resource with complete data and metadata, verifying the target namespace.
2. Update the consumers moving to the new name, keeping property names unchanged if business semantics have not changed.
3. Deploy or restart per the chosen mechanism, confirming each instance uses the expected revision.
4. Keep the old resource while any consumer or rollback plan still needs it.
5. Decommission the old resource once you confirm no references remain.

If changing a key from `order.partner.connect-timeout` to another name, you must also coordinate with code versions and binding rules. Do not rely on relaxed binding to automatically migrate a renamed business concept. You may need a compatibility period or coordinated rollout, with source precedence and the deprecation timeline for the old key explicitly documented.

For Secrets, renaming or rotating data also requires checking whether consumers use files, environment variables, or the API. Environment variables of an already running process do not automatically pick up a new value just because a Secret was updated.

## 14. Verifying Conventions with Queries That Do Not Expose Credentials

The following commands illustrate how to verify conventions after deploying the manifest set through your workflow:

```shell
kubectl -n commerce-staging get configmap,secret -l app.kubernetes.io/instance=order-service-main --show-labels
kubectl -n commerce-staging get configmap -l app.kubernetes.io/instance=order-service-main,config.example.com/purpose=runtime
kubectl -n commerce-staging get pods -l app.kubernetes.io/name=order-service,app.kubernetes.io/instance=order-service-main,app.kubernetes.io/component=api --show-labels
kubectl -n commerce-staging get service order-service-main -o yaml
kubectl -n commerce-staging get deployment order-service-main -o yaml
```

The Secret listing command here does not print credential data. When checking Secret keys, use a controlled channel and inspect only the necessary information; do not dump full Secret contents into logs or metadata for comparison convenience.

Symptoms to analyze at the appropriate layer:

| Symptom | Where to Check |
| --- | --- |
| ConfigMap exists but Pod fails to mount it | Namespace, name in volume, and resource state |
| File is mounted but property is missing | Key name, `items` mapping, file vs. configtree import mode |
| Service lacks expected target Pods | Service selector and actual labels on Pods |
| API loader picks the wrong ConfigMap | `spring.application.name`, explicit source name, and namespace |
| Watcher detects change but targets wrong app | Control label and target-application annotation |
| Canary release appears in main queries | Missing instance filter or shared instance label |
| Revision on Pod mismatches value app uses | All places declaring revision, load timing, and rollout/refresh mechanism |

Conventions should be expressed through a short rule set, a vocabulary table of purposes, and a complete reference example. When automating checks in CI or rendering tools, validate final names, selector–Pod relationships, and configuration references together; validating a single resource-name regex is not enough to ensure applications receive the right configuration.
