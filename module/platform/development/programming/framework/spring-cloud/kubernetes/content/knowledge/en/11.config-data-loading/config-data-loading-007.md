# Distinguish Loading via API from Reading Mounted Pod Files

## Objectives and Scenario

In the **Config Data Loading** chapter of the **SPRING_CLOUD_KUBERNETES** module, the same ConfigMap or Secret can reach a Spring application through different paths. You must identify which component reads the data, which permissions it uses, and when the data becomes application configuration.

This lesson uses the `shipping-demo` service, which has a `shipping.banner` message and a `shipping.max-packages` limit. We deploy two variants: `shipping-api` reads the ConfigMap using a Kubernetes client; `shipping-volume` reads a YAML file mounted into the container by Kubernetes. The expected business result is identical, while dependencies, permissions, and diagnostics differ.

The goal is to pick the exact Spring integration needed. DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher address separate needs; receiving configuration from Kubernetes does not by itself require enabling all three.

## 1. Two Paths for Data

### Path A: Application Loads via the Kubernetes API

```mermaid
flowchart LR
    A[Spring Config Data] --> B[Spring Cloud Kubernetes client]
    B -->|Application identity and permissions| C[Kubernetes API server]
    C --> D[ConfigMap or Secret]
    D --> E[PropertySource in Environment]
    E --> F[Values bound to beans]
```

The Java process participates in API access. It needs a client, connection details, an accepted identity, and permissions on the target resource. Inside a Pod, identity is typically supplied via a ServiceAccount.

### Path B: Application Reads Files Mounted into the Pod

```mermaid
flowchart LR
    A[ConfigMap or Secret] --> B[Kubelet retrieves data]
    B --> C[Volume in container]
    C --> D[Spring Boot reads file or configtree]
    D --> E[PropertySource in Environment]
    E --> F[Values bound to beans]
```

Kubernetes prepares the volume; Java reads a path from the container filesystem. The fact that data originates in a Kubernetes object does not mean the Java process called the API to fetch it.

Kubernetes documentation distinguishes consuming a ConfigMap via a volume from an application accessing the API directly. A volume references a ConfigMap in the Pod's namespace; API access can read another namespace when configuration and permissions allow. [Ways a Pod consumes a ConfigMap](https://kubernetes.io/docs/concepts/configuration/configmap/).

| Criterion | Loading via API | Reading files mounted in the Pod |
| --- | --- | --- |
| Reader component for the app | Kubernetes client in the Java process | Spring Boot's file reader |
| Inputs the app knows | Resource name, namespace, client configuration | File or directory path |
| Typical import | `kubernetes:` | `file:` or `configtree:` |
| Kubernetes integration in Java | Required for this reading path | Not required solely to read files |
| Permissions to evaluate | Client authentication and RBAC | File read permissions; permissions of the volume-provisioning infrastructure |
| Initial troubleshooting focus | API access logs and PropertySource loading | Mount events, paths, and filesystem permissions |
| When source changes | Must design re-reading and bean updates | Must distinguish updated file from updated bean |

Both paths still depend on Kubernetes at the data-provisioning layer. The file path relieves Java from directly calling the API to read configuration; it does not make volume provisioning and updates independent of the cluster.

## 2. Prepare a Shared Data Source

Assume the `learning` namespace already exists. Shared ConfigMap for both variants:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shipping-config
  namespace: learning
data:
  application.yaml: |-
    shipping:
      banner: "Ready for shipping"
      max-packages: 12
```

There are two YAML layers: the outer layer describes the Kubernetes object; the string under `data.application.yaml` is the application configuration. With the API path, Spring Cloud Kubernetes interprets the configuration content via the PropertySource mechanism. With the volume path, Kubernetes creates a file containing that string, and Spring Boot parses the file.

The example picks a single key holding YAML content to avoid mixing single-file packaging with one-key-per-value packaging. Once read properly, the application environment should contain:

```properties
shipping.banner=Ready for shipping
shipping.max-packages=12
```

To observe the values, use a Spring Boot web application with Actuator and Bean Validation. Java example on Java 17 or later:

```java
package com.example.shipping;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
@EnableConfigurationProperties(ShippingApplication.ShippingSettings.class)
public class ShippingApplication {

    private final ShippingSettings settings;

    public ShippingApplication(ShippingSettings settings) {
        this.settings = settings;
    }

    public static void main(String[] args) {
        SpringApplication.run(ShippingApplication.class, args);
    }

    @GetMapping("/shipping-settings")
    public ShippingSettings shippingSettings() {
        return settings;
    }

    @Validated
    @ConfigurationProperties(prefix = "shipping")
    public record ShippingSettings(
            @NotBlank String banner,
            @Positive int maxPackages) {
    }
}
```

Shared dependencies are `spring-boot-starter-web`, `spring-boot-starter-actuator`, and `spring-boot-starter-validation`. The record holds the configuration bound at bean creation; the example does not yet include a refresh mechanism.

Base `application.yaml` packaged with the application:

```yaml
spring:
  application:
    name: shipping-demo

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

No defaults are set for the two business properties in the example. Validation helps catch cases where required configuration has not reached the application. The endpoint returns only non-sensitive exercise data; do not use this pattern to display Secrets.

## 3. API Variant: Java Actively Fetches the ConfigMap

### Dependencies and Import Declaration

Add the following starter to a POM whose versions are managed by a compatible Spring Boot and Spring Cloud release train:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

If the project chooses the official Kubernetes Java Client, replace it with `spring-cloud-starter-kubernetes-client-config`. Pick one client family; do not mix the two. The `*-config` starter handles configuration reading, distinct from discovery or `*-all` starters. [Spring Cloud Kubernetes starters](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html).

Append the following document to the base `application.yaml`:

```yaml
---
spring:
  config:
    activate:
      on-profile: api
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: shipping-config
        namespace: ${POD_NAMESPACE}
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        enabled: false
```

`kubernetes:` selects Spring Cloud Kubernetes' import mechanism. There is no need to mount `shipping-config` into the container for this read path. Name and namespace are passed separately; do not turn the import string into a filesystem path or append the ConfigMap name to it yourself.

This is the Config Data mechanism described in the Spring Cloud Kubernetes 3.3 branch documentation; cross-check the docs for your active version set. Do not combine it with loading Kubernetes PropertySources via legacy bootstrap. [Kubernetes PropertySource and Config Data](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

### ServiceAccount and Read Permissions

Manifest for the API path, using an image containing the config starter and Java code above:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: shipping-api
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: shipping-api-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: shipping-api-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: shipping-api
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: shipping-api-config-reader
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shipping-api
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: shipping-api
  template:
    metadata:
      labels:
        app: shipping-api
    spec:
      serviceAccountName: shipping-api
      containers:
        - name: app
          image: YOUR_REGISTRY/shipping-api:demo
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: api
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
```

Replace the placeholder image with a real image. The Role is scoped to the `learning` namespace, while `list` permits listing ConfigMaps in that namespace; this is not a policy restricted to a single resource name. Actual permissions must match the call path used by the client. Because the example does not watch changes yet, it grants neither `watch` nor Secret read permissions.

`config.fail-fast: true` handles ConfigMap loading errors. It does not replace validation for required properties; how a source missing data is handled also depends on the loader and version. [Source configuration and ConfigMap loading error handling](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

When loading only at startup, there is no basis to claim every business request re-calls the Kubernetes API. Once a bean has received configuration, it can continue using those values; other features may have their own API call loops.

## 4. Volume Variant: Java Only Reads Files

### Choose the Right File Reader

This variant shares the same Java code and common dependencies, but does not need a Kubernetes config starter for file reading. Append the following document to the base `application.yaml`, or package it in a separate image for the volume variant:

```yaml
---
spring:
  config:
    activate:
      on-profile: volume
    import: "file:/etc/shipping/application.yaml"
```

When using a YAML file containing multiple properties, `file:` is the matching choice. The path must be the path visible to the process inside the container, not a path on the developer's machine or on the node.

Manifest for the second Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shipping-volume
  namespace: learning
spec:
  replicas: 1
  selector:
    matchLabels:
      app: shipping-volume
  template:
    metadata:
      labels:
        app: shipping-volume
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: YOUR_REGISTRY/shipping-volume:demo
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: volume
          volumeMounts:
            - name: shipping-settings
              mountPath: /etc/shipping
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
      volumes:
        - name: shipping-settings
          configMap:
            name: shipping-config
            optional: false
            items:
              - key: application.yaml
                path: application.yaml
```

Expected layout inside the container:

```text
/etc/shipping/
└── application.yaml
```

File contents:

```yaml
shipping:
  banner: "Ready for shipping"
  max-packages: 12
```

The volume path in the example has no active `kubernetes:` import and uses no Kubernetes client. If keeping both the `api` and `volume` documents in the same artifact, activate only the corresponding profile; do not activate both at once and make it hard to tell which source supplied a value.

### Why Does Java Not Need a ConfigMap-Reading Role?

The kubelet supplies the data according to the Pod declaration; fetching this data is not a ConfigMap read request sent by the Java process under its ServiceAccount. Therefore, do not grant a `get/list configmaps` Role to the application just to fix an issue reading a mounted file.

`automountServiceAccountToken: false` prevents automatically injecting ServiceAccount credentials into the Pod. This is appropriate when the example workload does not need to use that identity to call the API. It does not block the ConfigMap volume in the manifest from being provisioned. However, do not apply this mechanically if the workload also uses DiscoveryClient or another component requiring a token. [ServiceAccount identity in a Pod](https://kubernetes.io/docs/concepts/security/service-accounts/).

Protecting permissions to create and edit workloads remains essential: anyone able to modify a Pod template can change referenced resources and how they are mounted. Having no API-reading Role for Java does not put mounted data outside the cluster's authorization and governance model.

## 5. YAML Files and configtree Are Two Different Shapes

Both `file:` and `configtree:` can serve the filesystem reading path, yet they do not interpret the same input data.

| Shape in container | Values to bring into Environment | Import |
| --- | --- | --- |
| File `/etc/shipping/application.yaml` containing YAML tree `shipping: ...` | Keys parsed from YAML | `file:/etc/shipping/application.yaml` |
| File `/etc/shipping-values/shipping.banner` containing a message; file `shipping.max-packages` containing `12` | Filenames form property names; contents form values | `configtree:/etc/shipping-values/` |

Example of the second structure:

```text
/etc/shipping-values/
├── shipping.banner          # content: Ready for shipping
└── shipping.max-packages    # content: 12
```

Corresponding configuration:

```yaml
spring:
  config:
    import: "configtree:/etc/shipping-values/"
```

Do not point `configtree:` at a directory containing only `application.yaml` and expect the YAML content to be parsed into `shipping.*` keys automatically. Likewise, `file:` does not turn a directory of individual value files into a filename-keyed property tree. [Two volume shapes and Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html#features.external-config.files.configtrees).

### Applying to Secrets

Suppose the `shipping-credentials` Secret is managed separately in the `learning` namespace and has the `partner.token` key. You can mount that data as a file instead of enabling API Secret reading in Java:

```yaml
# Addition in Deployment's spec.template.spec
volumes:
  - name: partner-credentials
    secret:
      secretName: shipping-credentials
      optional: false
      items:
        - key: partner.token
          path: partner.token
```

The container needs to mount this volume at a dedicated directory:

```yaml
volumeMounts:
  - name: partner-credentials
    mountPath: /etc/shipping-secrets
    readOnly: true
```

The application configuration can declare:

```yaml
spring:
  config:
    import:
      - "file:/etc/shipping/application.yaml"
      - "configtree:/etc/shipping-secrets/"
```

In this case, `partner.token` becomes a property from the file content. Secret data in the volume has already been materialized into usable content by Kubernetes; the application does not Base64-decode it again just because the source is a Secret.

A Secret volume restricts which containers receive the mount, yet a container receiving the mount can read the data per filesystem permissions. Review actual user/group IDs, file modes, and mount scope; never print tokens to verify the reading path. Nor does a Secret become encrypted data merely because its `data` field uses Base64 encoding. [Secrets and volume delivery](https://kubernetes.io/docs/concepts/configuration/secret/).

## 6. When Configuration Changes, What Data Actually Changes?

There are at least three states to observe:

1. Values in the ConfigMap or Secret on the API server.
2. Values in the source the application reads: client responses or mounted files.
3. Values currently used by business beans.

The API path does not automatically gain a bean-update mechanism just by declaring an import. Nor does the volume path automatically update the `ShippingSettings` record held by the controller.

| Delivery method | After editing the Kubernetes source | What is not yet guaranteed |
| --- | --- | --- |
| API, initial import config only | Object on the cluster has changed | Application has re-read and rebound beans |
| ConfigMap/Secret directory volume | Projected contents may update after a delay | All Spring beans have received new values |
| Single-file mount via `subPath` | Object on the cluster has changed | Mounted file receives automatic updates |
| Environment variables from ConfigMap | Object on the cluster has changed | Environment of the running container changes along |

Kubernetes documents that ConfigMap volume updates happen via an eventual-delay mechanism; ConfigMaps consumed via environment variables require restarting the Pod to receive changes. Mounts using `subPath` do not receive automatic ConfigMap updates. [Updating ConfigMap data in a Pod](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

Secret volumes also have an eventual-consistency update mechanism and the `subPath` exception. When rotating sensitive values, also check which application components or connection pools hold the old copy in memory. [Secret volume updates](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

With the current example, the way to receive new configuration is a rollout restart of the Deployment. When dynamic updates are needed, design an appropriate source re-read mechanism and compatible bean lifecycle. Configuration Watcher can send refresh notifications via HTTP or Spring Cloud Bus; it is a separate component with its own permissions and source-selection rules. Notifications must arrive after the data the application will read is ready, especially with volumes subject to propagation delay. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Do not use a health endpoint returning `UP` as a substitute for checking business configuration. Readiness coordinates traffic based on configured health groups; it does not by default prove beans are using the latest configuration version.

## 7. Missing Data: Identify Which Layer Holds the Error

A mount error can happen before the Java process runs. Conversely, a successfully mounted file can still have the wrong name, wrong contents, or be unreadable by the user running Java.

| Symptom | Layer to check first | What to inspect |
| --- | --- | --- |
| Java reports `403 Forbidden` while loading config | Kubernetes API client | ServiceAccount, RoleBinding, namespace, and actual permissions |
| Client timeout or TLS error | Application's API connectivity | Network, certificates, and client configuration |
| Container waiting, Pod has `FailedMount` event | Kubelet and volume | Source name, namespace, keys in `items`, and Pod events |
| Boot reports missing `file:` location | Spring Config Data and filesystem | `mountPath`, `items.path`, filename, and import value |
| File exists but permission denied on read | Filesystem inside container | UID/GID, mode, volume mount, and security context |
| YAML reads fine but validation fails | Business configuration binding | Property names, data types, and constraints |
| Value differs from expected despite right source | PropertySource merging | Environment variables, CLI args, profiles, and other sources with the same key |

### Two Kinds of optional Do Not Substitute for Each Other

In the volume manifest:

```yaml
configMap:
  name: shipping-config
  optional: false
```

This is a requirement that Kubernetes provide the referenced source. With a non-optional Secret, Kubernetes does not start the container until the required source is available; missing a required key can also cause setup to fail. [Required and optional Secret sources](https://kubernetes.io/docs/concepts/configuration/secret/#optional-secrets).

In Spring Boot configuration:

```yaml
spring:
  config:
    import: "optional:file:/etc/shipping/local-overrides.yaml"
```

This prefix lets Spring continue when an auxiliary file location does not exist. It does not let a container bypass Kubernetes failing to mount a required source, because Spring may not even have started yet. Nor does it replace business data validation. [Optional Config Data locations](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.optional-locations).

For required data in this exercise, keep the volume non-optional, the file import non-optional, and property validation active. These are three checks at three distinct points in the configuration delivery pipeline.

## 8. Practice Observing Both Read Paths

The commands below are for learners to execute in a test cluster after preparing images and applying the corresponding manifests. They do not require the application to print the full Environment or Secret contents.

### Step 1: Check Deployment Status

```powershell
kubectl get configmap shipping-config -n learning
kubectl rollout status deployment/shipping-api -n learning
kubectl rollout status deployment/shipping-volume -n learning
kubectl get pods -n learning
```

Both Deployments must use different profiles. Check logs for the API path:

```powershell
kubectl logs deployment/shipping-api -n learning
kubectl get deployment shipping-api -n learning -o jsonpath='{.spec.template.spec.serviceAccountName}'
kubectl auth can-i get configmaps -n learning --as=system:serviceaccount:learning:shipping-api
kubectl auth can-i list configmaps -n learning --as=system:serviceaccount:learning:shipping-api
```

`auth can-i --as` requires the caller's identity to have appropriate impersonation permissions. If impersonation is denied, you cannot deduce the application ServiceAccount's permissions.

For the volume path, inspect declarations and events instead of immediately adding an API-reading Role:

```powershell
kubectl get deployment shipping-volume -n learning -o yaml
kubectl describe pod -n learning -l app=shipping-volume
kubectl logs deployment/shipping-volume -n learning
```

You can inspect the non-sensitive configuration file if the image includes `cat`:

```powershell
kubectl exec -n learning deployment/shipping-volume -- cat /etc/shipping/application.yaml
```

Minimal images may omit this tool; lacking `cat` does not prove the volume failed. In that case, use environment-approved debugging tools or controlled observability inside the application.

### Step 2: Compare Bound Values

Open two terminals and keep each port-forward command running:

```powershell
kubectl port-forward -n learning deployment/shipping-api 8081:8080
```

```powershell
kubectl port-forward -n learning deployment/shipping-volume 8082:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://localhost:8081/shipping-settings'
Invoke-RestMethod -Uri 'http://localhost:8082/shipping-settings'
```

Both should return matching data:

```json
{
  "banner": "Ready for shipping",
  "maxPackages": 12
}
```

Identical outputs show the application can receive the same configuration via both paths. To prove which reading path was used, also verify profiles, dependencies, imports, and manifests; looking at JSON alone does not distinguish the underlying mechanism.

### Step 3: Observe an Intentional Change

In the learning environment's configuration source, change `max-packages` from `12` to `20` and apply the ConfigMap. Observe in sequence the object on the cluster, the file contents in `shipping-volume` after the delay, and the endpoint responses of both applications.

Because the example binds only at startup, endpoints are not expected to change immediately when the object or file changes. To reload according to this lesson's design:

```powershell
kubectl rollout restart deployment/shipping-api -n learning
kubectl rollout restart deployment/shipping-volume -n learning
kubectl rollout status deployment/shipping-api -n learning
kubectl rollout status deployment/shipping-volume -n learning
```

Once the new Pods are Ready, re-establish port-forwards if previous sessions closed and verify `maxPackages=20`. This tests startup configuration reading; it does not prove dynamic refresh is deployed.

## 9. Choose a Mechanism Based on Deployment Needs

| Real requirement | Potentially fitting choice | What to confirm |
| --- | --- | --- |
| Platform already provides configuration as files | Spring Boot `file:` or `configtree:` | Data shape, paths, file permissions, and update lifecycle |
| Need to select sources by name/namespace via Kubernetes client | Spring Cloud Kubernetes Config Data via API | Dependencies, identity, permissions, and error handling |
| Application does not need to call the Kubernetes API | Volumes and file reader | Do not accidentally enable importers or other client components |
| Need to receive new configuration without restarting | Add a refresh design matching the chosen read path | Source is ready, notifications reach the right target, and beans actually update |
| Need service instance discovery or client-side load balancing | Evaluate DiscoveryClient/LoadBalancer separately | Whether that need exists beyond configuration loading |

If switching from API to volume, do not change just a single import line: add mounts, check filename conventions, adjust dependencies, and re-evaluate permissions. If switching the other way, files already inside the container do not provide an identity or RBAC for the client.

When encountering legacy configuration using `spring.cloud.kubernetes.config.paths`, recognize it as Spring Cloud Kubernetes' path-reading approach marked deprecated in the 3.3 branch documentation. This lesson's examples use `spring.config.import` for files to explicitly express the corresponding reader. [Notes on the legacy paths mechanism](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

To identify which mechanism is operating, trace the chain: which Kubernetes source, which component retrieves the data, which identity is used, which location Spring reads, and which bean holds the final value. This chain helps pick the right Spring Cloud Kubernetes features and pinpoint errors at the right layer.