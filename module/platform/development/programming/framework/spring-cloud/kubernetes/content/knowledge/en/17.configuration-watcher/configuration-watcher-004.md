# Linking Configuration Resources to the Applications to Notify

## 1. Proper Linking Is Part of the Configuration Contract

Suppose an application runs behind the Kubernetes Service `orders-api`, while its ConfigMap is named `orders-runtime`. You update the ConfigMap, the watcher sees the change, yet the application receives no notification. One possible cause is that the watcher is looking for a target named `orders-runtime`, whereas the Service discovered by DiscoveryClient is `orders-api`.

This is the problem of **linking source resources to notification targets**. It is separate from the application knowing which ConfigMap to read.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Configuration Watcher** chapter. The goal is to design, declare, and verify the relationship between ConfigMaps/Secrets and the applications that must be notified, even when a source is shared.

This lesson uses Spring Cloud Kubernetes **3.3.x**, specifically the **3.3.3** tag source code, as its reference for property names and concrete behaviors. The hands-on section focuses on the HTTP notification path; when using Spring Cloud Bus, also check Bus identifiers and routing mechanisms.

The manifests, commands, and responses in this lesson are examples along with expected outcomes. They are not evidence of having been deployed or tested on a live cluster.

## 2. Distinguishing Three Relationships Often Lumped Together

### 2.1. The Data-Reading Relationship

Where does the application read its configuration from?

For example, `orders-api` reads `orders-runtime` and `shared-checkout`. This relationship is established by the application's source configuration, volume mounts, Config Data imports, or an explicitly designed reading mechanism.

Without that read path, receiving a refresh notification does not automatically make the application aware of a new ConfigMap.

### 2.2. The Relationship Between Watcher-Processed Sources and Notification Targets

Does the watcher observe the source, does the source qualify to emit notifications, and what is the list of target applications?

This is the responsibility of watched namespaces, filters if enabled, source selection labels, and routing annotations. This metadata describes coordination; it is not data-reading configuration inside the application.

### 2.3. The Relationship From Service to Instances

On the HTTP path, the watcher must locate instances to send management requests. The Service, Pod selector, endpoints, port, and actuator path all participate in this step.

```mermaid
flowchart TD
    A[ConfigMap shared-checkout] -->|Apps actively choose source to read| B[orders-api reads data]
    A -->|Apps actively choose source to read| C[billing-api reads data]
    A -->|Watcher receives qualifying change| D[Read routing metadata]
    D --> E[Target names orders-api and billing-api]
    E --> F[DiscoveryClient finds instances of each target]
    F --> G[POST actuator refresh on each instance]
    G --> H[Applications reload and apply configuration]
```

These edges must align with each other by design. The watcher does not automatically infer a complete dependency graph from every volume mount or from all PropertySources across applications.

You can use three sets to review a design:

- **R(source):** applications that actually read the source.
- **D(source):** applications whose behavior must change when the source changes.
- **N(source):** targets the watcher is configured to notify.

The goal is for N to cover D accurately. Usually D is a subset of R, though an application that reads the source might still not need dynamic refresh if its policy is redeployment. Do not create fan-out simply because "it might be needed later."

## 3. Understanding the Names That Appear in a Link

| Name or Field | Responsibility | Automatically Substitutes for HTTP Target? |
| --- | --- | --- |
| ConfigMap/Secret `metadata.name` | Source resource identifier | Used as the default target when no valid target list exists |
| Key name like `application.yml` in `data` | Describes stored configuration data | No |
| `spring.application.name` | Spring identifier; may participate in default source selection or Bus | Does not create a Service with the same name |
| Service `metadata.name` | Service ID used by Kubernetes DiscoveryClient | Yes; this is the name to match on the HTTP path |
| Deployment `metadata.name` | Workload identifier managing Pods | No |
| Pod label like `app: orders-api` | Data used by selectors to match Pods | Does not automatically become a target name |
| `apps` annotation on source resource | List of target names for the watcher to process | Must align with the target resolution mechanism |

Spring Cloud Kubernetes DiscoveryClient queries Services by name; the documentation describes `serviceId` as based on Service `metadata.name`. See [DiscoveryClient for Kubernetes 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

The following example is completely valid, though it requires explicit configuration:

```text
Spring application name: orders-application
Deployment name:         orders-server
Service name:            orders-api
ConfigMap name:          orders-runtime
HTTP notification target: orders-api
```

Making these names identical simplifies operations, but it is not a mandatory rule for every architecture. When they differ, deployment documentation must state clearly which name serves which step.

In particular, a label `app: orders-api` on a Pod does not create the `orders-api` Kubernetes Service. The Service must still exist with a matching selector. Kubernetes uses the Service selector to link to the relevant Pods/endpoints. See [Kubernetes Service](https://kubernetes.io/docs/concepts/services-networking/service/).

## 4. Routing Rules in Configuration Watcher 3.3

### 4.1. Separating Source Selection Labels From Target Annotations

Key metadata names:

| Source Type | Label Allowing Notification Emission | Annotation Specifying Target Applications |
| --- | --- | --- |
| ConfigMap | `spring.cloud.kubernetes.config: "true"` | `spring.cloud.kubernetes.configmap.apps` |
| Secret | `spring.cloud.kubernetes.secret: "true"` | `spring.cloud.kubernetes.secret.apps` |

The corresponding constants are declared in [ConfigurationWatcherConfigurationProperties 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigurationWatcherConfigurationProperties.java).

The label answers "should this source be processed to emit notifications?". The annotation answers "which target names should be notified?". Having the right annotation while the source fails the selection condition is still not enough.

If the watcher's informer filter is enabled per the 3.3 docs, the source also needs the label `spring.cloud.kubernetes.config.informer.enabled: "true"`. This is a separate source-selection step; it does not replace the `config`/`secret` labels in the table above. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

### 4.2. Default Target and Explicit List

In `WatcherUtil` 3.3.3:

- Missing corresponding annotation or whitespace-only value: the target list has zero elements, so the watcher falls back to the source's `metadata.name`.
- Present list: split by comma, trim each name, and use that set of names.
- The source name is not automatically added to an explicit list.

See [WatcherUtil 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/WatcherUtil.java).

For example, if `shared-checkout` has the annotation `"orders-api,billing-api"`, the declared targets are `orders-api` and `billing-api`; not three targets including `shared-checkout`.

To stop allowing a source to emit notifications, manage the source selection label according to deployment policy. Do not set an empty `apps` annotation hoping it means "notify nobody," because it may fall back to the default naming rule.

List names explicitly; do not treat the annotation as a label selector expression, wildcard, actuator URL, or `namespace/name` syntax when the implementation does not define it as such. Avoid empty elements, trailing commas, and non-existent names.

### 4.3. Metadata Must Be in the Right Place and Format

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: watcher-link-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api"
data:
  orders-config.revision: "o1"
```

In this example:

- Labels and annotations live on the source ConfigMap.
- The annotation is not inside `data` or inside the Pod template.
- A multi-target list is a comma-separated string, not a YAML array.
- The label value `"true"` is written as a string.

Kubernetes annotations are string key/value metadata. Putting the `apps` key into `data` turns it into application data, not an annotation read by the watcher. See [Kubernetes Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/).

## 5. Complete Dependency Graph Example With Two Applications

### 5.1. Placing Read Relationships and Notification Relationships Side by Side

In the `watcher-link-lab` namespace, assume two Spring JVM applications:

| Source | Applications Actually Reading It | Designed Notification Targets |
| --- | --- | --- |
| `orders-runtime` | `orders-api` | `orders-api` |
| `billing-runtime` | `billing-api` | `billing-api` |
| `shared-checkout` | `orders-api`, `billing-api` | `orders-api`, `billing-api` |

Each application may run multiple replicas. The target name represents the application group via Service ID, not the name of a specific Pod.

The read path is illustrated using Kubernetes Config Data. Applications need a Config starter compatible with the chosen client family, Spring Boot Actuator, and appropriate Spring Cloud Context. Dependency versions must be managed by a compatible project BOM.

Configuration for **orders-api**:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: watcher-link-lab
        include-profile-specific-sources: false
        sources:
          - name: orders-runtime
          - name: shared-checkout
      secrets:
        enabled: false
      reload:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

Corresponding configuration for **billing-api**:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: watcher-link-lab
        include-profile-specific-sources: false
        sources:
          - name: billing-runtime
          - name: shared-checkout
      secrets:
        enabled: false
      reload:
        enabled: false

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

The two blocks belong to two separate applications. Because the example uses ConfigMaps only, Secret sources are disabled; each application still needs appropriate API permissions for the chosen ConfigMap read path. Legacy in-app reload is disabled so the watcher acts as the trigger in the baseline.

The `config.sources` list is the contract for loading multiple ConfigMaps; it does not create notification annotations on those sources. See [Using a ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

The `kubernetes:` import belongs to the Config Data path. Do not enable `bootstrap` alongside it as a parallel loading path for the same example. See [Kubernetes PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

An alternative approach is volume file mounting and file import. When switching approaches, keep the same alignment rule: every target receiving notifications must have a path to read and apply the exact sources it depends on.

### 5.2. Manifests for Sources and Target Services

The manifest below describes **the sources and Services**, excluding the application Deployments or watcher Deployment/RBAC. The prerequisite is that applications are already serving HTTP on port 8080 and Pods carry matching `app` labels.

Create the lab namespace first, then save the practice manifest as `links.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: watcher-link-lab
  labels:
    spring.cloud.kubernetes.config: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api"
data:
  orders-config.revision: "o1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-runtime
  namespace: watcher-link-lab
  labels:
    spring.cloud.kubernetes.config: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "billing-api"
data:
  billing-config.revision: "b1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: shared-checkout
  namespace: watcher-link-lab
  labels:
    spring.cloud.kubernetes.config: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api,billing-api"
data:
  checkout.policy-revision: "s1"
  checkout.max-items: "10"
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: watcher-link-lab
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: billing-api
  namespace: watcher-link-lab
spec:
  selector:
    app: billing-api
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

Distinct revision keys are chosen to make it clear which source is taking effect. Do not share a single identical key across all sources and then confuse an override with a routing error.

The one-to-many annotation on `shared-checkout` does not copy data into `orders-runtime` or `billing-runtime`. Both applications actively choose to read `shared-checkout`; the watcher only uses the metadata to select notification targets.

### 5.3. Profile-Specific or Release-Named Resources

A source named `orders-runtime-prod` does not imply looking up an application named `orders-runtime-prod`. If that source is actually used by `orders-api`, declare the target explicitly:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime-prod
  namespace: watcher-link-lab
  labels:
    spring.cloud.kubernetes.config: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders-api"
data:
  orders-config.revision: "prod-o1"
```

This is a variant outside the baseline: Section 5.1 disabled profile-specific sources to keep the exercise straightforward. Before using this variant, verify that the application selects this source via its actual profile/source list; adding the annotation alone does not cause it to be loaded.

The same principle applies to ConfigMaps with version or hash suffixes. The notification target is usually a stable application name, whereas the source the application actually references may vary per release.

### 5.4. Secrets Use the Same Idea With Different Metadata Keys

Illustrative metadata portion of a Secret managed by a separate secret-provisioning process:

```yaml
metadata:
  name: checkout-client-token
  namespace: watcher-link-lab
  labels:
    spring.cloud.kubernetes.secret: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
  annotations:
    spring.cloud.kubernetes.secret.apps: "orders-api,billing-api"
```

This is only a metadata snippet, not a full manifest for provisioning credentials. Use the `secret.apps` key for Secrets; do not mistakenly copy `configmap.apps`.

The two-target list is valid only if both applications must apply credentials from this source. It does not grant Secret read permissions, create mounts, or enable Secret API reading inside the applications. Spring Cloud Kubernetes does not enable API-based Secret consumption by default; the consumption path must be configured and authorized separately. See [Secrets PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

## 6. HTTP Targets Must Resolve to the Right Instances

### 6.1. From Target Name to Actuator Request

In `HttpRefreshTrigger` 3.3.3, `appName` is passed to `getInstances(appName)`; the watcher constructs an actuator URI for each `ServiceInstance` and sends a `POST`. This is why the annotation must match the Service ID rather than the Deployment name. See [HttpRefreshTrigger 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java).

An existing Service without suitable endpoints still yields no instances to notify. A discovered instance with the wrong port, wrong path, or blocked network access likewise will not receive a successful request.

Do not replace per-instance delivery with an arbitrary `POST` to the Service address and assume all replicas refreshed. A load-balanced call is normally handled by a single instance.

### 6.2. Source Watch Namespace and Discovery Namespace Are Two Separate Scopes

In the baseline, configure the watcher so both scopes point exclusively to `watcher-link-lab`. The illustrative environment variables belong on the **watcher's** Deployment, not on the receiving applications:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
    value: "watcher-link-lab"
  - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
    value: "watcher-link-lab"
  - name: SPRING_CLOUD_KUBERNETES_CONFIG_INFORMER_ENABLED
    value: "true"
```

A source in namespace A can be watched by the watcher while discovery searches Services only in namespace B. That must be an intentional, authorized, and verified choice—not an accidental outcome merely because the annotation contains a name.

DiscoveryClient supports its own namespace scope, and the Service ID is the Service name. When multiple namespaces contain identically named Services, verify the exact instances returned. See [DiscoveryClient: namespaces and Service names](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

`HttpRefreshTrigger` 3.3.3 does not pass the source resource's namespace into the `getInstances(appName)` call. Therefore, do not treat a bare target name as a namespace-isolation boundary tied to the source. When serving multiple environments, restrict watcher/discovery scopes by design and guard against name collisions.

Do not fix missing instances by blindly enabling `all-namespaces`. First verify the exact namespace, Service, selector, permissions, and active discovery filters.

### 6.3. Actuator Ports and Paths Have Dedicated Metadata

If an application uses management port 9090 and base path `/manage`, the metadata on the **Service** may be:

```yaml
metadata:
  name: orders-api
  namespace: watcher-link-lab
  annotations:
    boot.spring.io/actuator: "http://:9090/manage"
```

The snippet above only shows Service metadata. It does not configure `management.server.port` or the base path inside Spring; the application must actually serve that management route, and the watcher must be able to reach it.

The annotation value is the management base path, without appending `/refresh`. The watcher appends the endpoint according to the configured strategy. `HttpRefreshTrigger` uses the instance host together with the metadata port/path, so this annotation is not an arbitrary URL for forwarding notifications to external systems either.

With the baseline port 8080 and `/actuator`, the customization above is unnecessary. If authentication or network restrictions protect actuator, configure a supported access mechanism for the watcher; exposing the endpoint alone does not resolve authorization to call it.

### 6.4. When Using Spring Cloud Bus

In tag 3.3.3, `BusRefreshTrigger` uses `appName` to build the remote application event destination. Therefore, when switching transports, verify Bus identifiers and consumer scope rather than mechanically applying HTTP Service checks. See [BusRefreshTrigger 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/BusRefreshTrigger.java).

The following hands-on section keeps the HTTP path to clearly observe sources, target names, instances, and POST results. Do not enable multiple notification paths simultaneously without defining how to prevent duplicate triggers.

## 7. Hands-On Verification of Links Per Instance

### 7.1. Preparing an Observable Baseline

With a fresh lab namespace, create the namespace and apply the sources and Services before starting the applications that read configuration:

```powershell
kubectl create namespace watcher-link-lab
kubectl apply -f ./links.yaml
```

Next, you need:

- Both `orders-api` and `billing-api` applications configured as in Section 5.1, optionally running two replicas each to observe fan-out.
- Pod labels matching Service selectors, HTTP port 8080, and a working actuator refresh endpoint.
- Watcher 3.3.x running on the HTTP path with watch/discovery namespaces per Section 6.
- Application source-read permissions and watcher watch/discovery permissions granted separately as needed.
- A way to read non-sensitive configuration state on each Pod.

The `links.yaml` manifest does not supply these remaining prerequisites on its own. If the namespace already exists, use it only after confirming it is a dedicated practice environment for this lesson.

The refresh endpoint requires an appropriate access policy. In an isolated lab, a controlled internal management path can be used; when applying to production systems, the watcher must access actuator in a way compatible with the system's authentication and network policies.

### 7.2. An Endpoint to Observe Post-Refresh Values

You can add the following class to a component-scanned package in both applications:

```java
package example.checkout;

import java.util.Map;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RefreshScope
public class CheckoutConfigStateController {
    private final String application;
    private final String policyRevision;
    private final int maxItems;
    private final String targetId = UUID.randomUUID().toString();

    public CheckoutConfigStateController(
            @Value("${spring.application.name}") String application,
            @Value("${checkout.policy-revision}") String policyRevision,
            @Value("${checkout.max-items}") int maxItems) {
        this.application = application;
        this.policyRevision = policyRevision;
        this.maxItems = maxItems;
    }

    @GetMapping("/internal/config-state")
    public Map<String, Object> state() {
        return Map.of(
            "application", application,
            "policyRevision", policyRevision,
            "maxItems", maxItems,
            "targetId", targetId
        );
    }
}
```

This is a custom endpoint defined for this lesson, not a built-in Spring Cloud Kubernetes endpoint. It shows the values bound when the controller target was initialized and lets you observe the target after refresh.

A refresh-scoped bean can be recreated when accessed after a refresh. Business consumers still must be verified individually; a single controller returning new values does not prove every HTTP client or connection pool has updated. See [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

The endpoint returns no credentials and does not substitute for full business configuration validation.

### 7.3. Cross-Checking Sources, Targets, and Endpoints Before Editing Data

```powershell
kubectl -n watcher-link-lab get configmap orders-runtime billing-runtime shared-checkout -o yaml
kubectl -n watcher-link-lab get service orders-api billing-api -o wide
kubectl -n watcher-link-lab get pods -l app=orders-api -o wide
kubectl -n watcher-link-lab get pods -l app=billing-api -o wide
kubectl -n watcher-link-lab get endpoints orders-api billing-api -o yaml
```

For clients using EndpointSlice, inspect the corresponding Service resources:

```powershell
kubectl -n watcher-link-lab get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n watcher-link-lab get endpointslices -l kubernetes.io/service-name=billing-api -o yaml
```

Verify which endpoint resource type the discovery version actually uses. Seeing an EndpointSlice does not automatically prove every implementation/client reads instances from it.

Record a baseline for each Pod. In a separate PowerShell window, choose an actual Pod name and run:

```powershell
$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n watcher-link-lab port-forward pod/$podName 18080:8080
```

Keep that window active. From another window:

```powershell
Invoke-RestMethod -Uri 'http://localhost:18080/internal/config-state'
```

Repeat for every Pod, using different local ports if keeping multiple port-forward sessions open. Record Pod name, `policyRevision`, and `targetId`. The shared source baseline has `s1` and `maxItems` equal to `10`.

### 7.4. Updating the Shared Source While Keeping Links Intact

```powershell
kubectl -n watcher-link-lab edit configmap/shared-checkout
```

Change only the `data` section per the example:

```yaml
data:
  checkout.policy-revision: "s2"
  checkout.max-items: "12"
```

Keep the labels and annotations as in the baseline. Then inspect watcher logs using the exact Deployment name in your environment. For instance, if the Deployment is named `configuration-watcher`:

```powershell
kubectl -n watcher-link-lab logs deployment/configuration-watcher --since=10m
```

To see scheduling and HTTP dispatch details in the ConfigMap lab, configure an appropriate log level for package `org.springframework.cloud.kubernetes.configuration.watcher`. Log strings and levels must be checked against the running version.

Distinguish the pieces of evidence:

| Evidence | What It Confirms |
| --- | --- |
| Resource shows `s2` data | API server stored the new data |
| Watcher resolves targets `orders-api`, `billing-api` | Source → target-name link was read |
| Target instances and POST requests exist | Discovery and dispatch proceeded |
| HTTP results exist for each instance | Management endpoint responded accordingly |
| Each Pod returns `s2` and `12` | Observed target received the new config |
| Business consumer enforces the new limit | Actual behavior applied as required |

Do not equate a "scheduled" log entry with "successfully delivered." If the watcher has a refresh delay, wait per configuration and observe real outcomes; do not treat a fixed sleep duration as proof that all steps completed.

For applications reading mounted files, also confirm the Pod's file updated before reloading. Kubernetes updates ConfigMap volumes with eventual consistency; environment variables and `subPath` mounts have their own update limitations. See [ConfigMaps: Mounted updates](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

### 7.5. Testing Intentional Misalignments in the Lab

Perform each case separately, note timestamps, and restore the baseline after each run:

| Change | Expectation to Verify |
| --- | --- |
| `orders-runtime` changes `o1` to `o2` | Target name for this source is `orders-api` |
| `shared-checkout` changes `s1` to `s2` | Both `orders-api` and `billing-api` are in the target list |
| Remove `apps` annotation on `shared-checkout`, then edit data | Target falls back to `shared-checkout`; baseline has no such Service |
| Set annotation to `orders-api` only, then edit shared source | `orders-api` is in the list; `billing-api` is excluded from the link |
| Disable `config` label, then edit data | Source is no longer eligible to emit notifications via this label |
| Keep valid annotation, but leave Service without matching endpoints | Must detect the break at the instance resolution step |
| Valid annotation, but application does not read the source | May receive refresh without changing the desired business value |

Example removing the annotation:

```powershell
kubectl -n watcher-link-lab annotate configmap shared-checkout spring.cloud.kubernetes.configmap.apps-
```

After editing metadata, make a new data change with a distinct revision to test the processing path. Do not assume every annotation edit automatically triggers the exact same behavior as a data edit.

Restore the target list before publishing a subsequent revision:

```powershell
kubectl -n watcher-link-lab annotate configmap shared-checkout 'spring.cloud.kubernetes.configmap.apps=orders-api,billing-api' --overwrite
kubectl -n watcher-link-lab label configmap shared-checkout spring.cloud.kubernetes.config=true --overwrite
kubectl -n watcher-link-lab label configmap shared-checkout spring.cloud.kubernetes.config.informer.enabled=true --overwrite
```

Editing a single source can still cause refresh scope to reprocess targets on notified instances, even when checkout values did not change. Therefore, evaluate links using receive/send logs and the exact revision of the source under test—not merely by counting `targetId` changes.

Do not assume that removing `billing-api` from the annotation controls read access to the source. If `billing-api` still has a read path to `shared-checkout`, it can pick up the new data upon restart or when another mechanism triggers a refresh.

## 8. Data-Read Permissions, Watch Permissions, and Notification Permissions Differ

Three common identities:

| Identity | Responsibility |
| --- | --- |
| Application's ServiceAccount | Read sources via API if using that path |
| Watcher's ServiceAccount | Observe ConfigMaps/Secrets and required discovery resources |
| Identity accessing actuator | Authorized to invoke management operations on the application |

For applications receiving mounted files only, do not grant Kubernetes API permissions to the container just because it is an HTTP target. For applications reading ConfigMaps via the API as in the baseline, their read permissions must align with their `sources` list.

RBAC controls permissions by resource, verb, and scope; source selection labels do not enforce read boundaries on the API server. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Sample diagnostic commands if an operator has impersonation privileges and the watcher ServiceAccount is named `configuration-watcher`:

```powershell
kubectl auth can-i watch configmaps -n watcher-link-lab --as=system:serviceaccount:watcher-link-lab:configuration-watcher
kubectl auth can-i list services -n watcher-link-lab --as=system:serviceaccount:watcher-link-lab:configuration-watcher
kubectl auth can-i list endpoints -n watcher-link-lab --as=system:serviceaccount:watcher-link-lab:configuration-watcher
```

`can-i` results only answer the exact action queried; they do not validate all permissions needed for every client or resource type. If watching Secrets, review their policy separately; do not grant cluster-wide permissions just to bypass a missing-permission error.

Routing annotations are also part of orchestration configuration with operational impact. Anyone allowed to edit them can change which applications receive refreshes within the watcher's execution scope. Source-owning teams should control changes to this list alongside configuration content.

## 9. Diagnosing Broken Links Step by Step

| Symptom | Priority Area to Inspect |
| --- | --- |
| Watcher ignores source | Source namespace, selection label, and informer filter if enabled |
| `apps` present, yet target is wrong | Is the annotation key correct for ConfigMap/Secret, in metadata, and a valid string? |
| Watcher uses unexpected ConfigMap name | Missing or empty annotation, or configuration placed in wrong location |
| Target name is Deployment name | Re-verify the Service ID on the HTTP path |
| No target instances found | Discovery scope, Service, selector, endpoints, and RBAC |
| Right instance found, yet POST fails | Actuator port/path, endpoint exposure, authentication, and network connectivity |
| POST succeeds, yet values stay stale | Is source loaded by app, overridden, or bound to refresh-capable beans/clients? |
| One shared-source app misses update | Dependency graph changed, yet annotation or app source config was not updated |
| Some replicas remain stale | Per-instance dispatch results, Pod lifecycle, and actual applied state |
| Notifications leak to another env | Multi-namespace discovery scope and identically named Services |
| Excessive unnecessary refreshes | Broad target list, multiple watchers, or overlapping triggers |

A shared source can affect many replicas. When adding an application to the list, weigh the number of instances receiving operations, resource recreation cost, and the risk that those apps have different configuration contracts.

Do not widen the target list as a blanket fix for "update not seen." Locate the break using evidence, then fix the reading, selection, routing, or application mechanism accordingly.

## 10. Keeping Links Consistent Across Release Lifecycles

A source's mapping sheet should clearly record:

- Namespace, kind, and resource name.
- Applications reading it and their reading method.
- Applications requiring dynamic updates and their transport target names.
- Labels/annotations managed in manifests.
- Discovery scope, management route, and authorized identities.
- Evidence required to confirm each replica applied the new version.

When adding or removing a consumer, update both the source list/mount and the notification list per the updated contract. When renaming a Service, re-check annotations; when renaming a ConfigMap, re-check the read path and name fallback behavior. The two changes do not substitute for one another.

If a configuration source is versioned, transition the application reference and notification metadata via a controlled release process. Notifying an application still referencing the old source does not switch it to the new source.

Linking succeeds when you can trace a change from **the right resource**, through **the right target name**, to **the right set of instances**, and verify **the right behavior changed**. DiscoveryClient helps find instances, Configuration Watcher helps emit notifications, and the application remains responsible for reading and applying data via supported mechanisms. Add only the Spring Cloud Kubernetes features that the deployment path actually requires.
