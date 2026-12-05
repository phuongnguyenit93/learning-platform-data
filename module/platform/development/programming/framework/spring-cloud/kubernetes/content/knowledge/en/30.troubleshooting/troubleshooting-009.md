# Configuration Changed, but Beans Still Hold Old Values

In the **Troubleshooting** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson addresses situations where a ConfigMap or Secret has changed, yet the Spring application keeps executing old behavior. The goal is to determine where updates stop, fix how beans are managed, and prove that Pods picked up the intended configuration.

Examples use the `order-api` service in the `learning` namespace and non-sensitive configuration. Configuration properties follow Spring Cloud Kubernetes 3.3, Spring Cloud Commons 4.3, and standard JVM applications. When applying, use a Spring Cloud BOM compatible with your project's Spring Boot version and cross-check documentation for that release line. Resource-modifying commands in this lesson are intended for lab environments.

## 1. New Data Does Not Mean Objects Are Updated

Two flows must work together: the flow bringing new data into the application and the flow notifying the application to refresh.

```mermaid
flowchart TD
    A[ConfigMap or Secret changes] --> B{Delivery method}
    B -->|Kubernetes API| C[PropertySource re-reads API]
    B -->|Volume| D[Files in container update]
    B -->|Environment variable| E[Create new container]
    D --> F[PropertySource re-reads imported files]
    C --> G[Environment has new effective value]
    F --> G
    A -. event .-> W[Configuration Watcher]
    W -. HTTP or Bus .-> R[Refresh request sent to right instances]
    R --> C
    R --> F
    G --> H[Rebind ConfigurationProperties or recreate RefreshScope targets]
    H --> I[Business objects use new configuration]
```

| Observation layer | Question | Evidence |
| --- | --- | --- |
| Kubernetes | Do the right resource and namespace already hold the new value? | Key content, resource name, `resourceVersion` |
| Container | What do mounted files or environment contain? | Actual mount path, env declarations |
| Spring `Environment` | What is the effective property on this Pod? | Reading the exact key via `Environment` |
| Configuration beans | Rebound or new target created yet? | Bean getters or snapshot |
| Business behavior | Which revision do clients, caches, and tasks use? | An operation with observable output |
| All replicas | Have all serving Pods updated? | Revision per Pod name |

A changed `resourceVersion` only proves the Kubernetes resource updated. It is not a business revision and does not prove beans changed. Calling `Environment.getProperty(...)` on every request also does not call the Kubernetes API automatically; it reads the Spring environment held inside the process.

### Three Configuration Delivery Paths Require Different Update Flows

| Delivery path | Prerequisite before beans can change |
| --- | --- |
| Spring Cloud Kubernetes reads API | Right source, sufficient permissions, and active refresh flow |
| ConfigMap/Secret mounted as volume | New files reached container, imported and re-read by Spring |
| `env`, `envFrom`, `configMapKeyRef`, `secretKeyRef` | New container created with new values |

ConfigMaps consumed via environment variables do not update inside running containers. Volumes update under eventual consistency; `subPath` mounts do not receive automatic ConfigMap updates. Identify the data delivery path before changing bean annotations. [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 2. Reproduce the Failure on One Pod

### 2.1. Declare the Source Explicitly

Assume namespace `learning` already exists. Sample ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-api
  namespace: learning
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yaml: |-
    demo:
      message: "Normal order processing"
      revision: "v1"
```

The application needs Spring Web, Actuator, and a Kubernetes config starter. The example picks the Kubernetes Java Client; do not simultaneously add the equivalent Fabric8 starter just to troubleshoot:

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
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-config</artifactId>
</dependency>
```

These are dependencies added to an existing Spring Boot project using BOM-managed versions, not a complete `pom.xml`. Startup configuration:

```yaml
spring:
  application:
    name: order-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        namespace: learning
        sources:
          - name: order-api
        fail-fast: true

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

`kubernetes:` is the Config Data import for Kubernetes sources. Do not enable legacy bootstrap simultaneously for the same config loading. [Kubernetes PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Name, namespace, profiles, prefixes, and source ordering affect which properties actually load. Watcher labels do not replace the application's source declaration. [ConfigMap PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

The application must use a ServiceAccount with appropriate read permissions; an RBAC example is in section 5.2. The fixed namespace here serves a single-namespace lab; multi-environment deployments must supply namespaces per system design.

### 2.2. Bean Intentionally Capturing Values at Initialization

Place the classes below in a package scanned by `@SpringBootApplication`, such as `com.example.orders`:

```java
package com.example.orders;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class MessagePolicy {
    private final String message;
    private final String revision;

    public MessagePolicy(
            @Value("${demo.message}") String message,
            @Value("${demo.revision}") String revision) {
        this.message = message;
        this.revision = revision;
    }

    public Snapshot snapshot() {
        return new Snapshot(message, revision);
    }

    public record Snapshot(String message, String revision) {
    }
}
```

The constructor receives both values when Spring creates the singleton bean. Neither `final` field is automatically reassigned when the config source changes. Reassignable `@Value` fields also do not turn an ordinary singleton into an object automatically tracking Kubernetes.

Lab endpoint comparing the bean against `Environment` on the same Pod:

```java
package com.example.orders;

import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigSnapshotController {
    private final Environment environment;
    private final MessagePolicy policy;

    public ConfigSnapshotController(Environment environment, MessagePolicy policy) {
        this.environment = environment;
        this.policy = policy;
    }

    @GetMapping("/internal/config-snapshot")
    public Map<String, String> snapshot() {
        MessagePolicy.Snapshot bean = policy.snapshot();
        return Map.of(
                "pod", environment.getProperty("HOSTNAME", "local"),
                "environmentMessage", environment.getProperty("demo.message", "<missing>"),
                "environmentRevision", environment.getProperty("demo.revision", "<missing>"),
                "beanMessage", bean.message(),
                "beanRevision", bean.revision());
    }
}
```

This endpoint only inspects non-sensitive properties in a lab. When adopting the idea operationally, protect it with authentication, authorization, and network boundaries. If revision alone suffices, do not return the message. Never use this pattern to return passwords, tokens, or entire configurations.

### 2.3. Pin Measurements to the Exact Pod

Commands use PowerShell and `curl.exe` to avoid shell alias confusion:

```powershell
kubectl -n learning get pods -l app=order-api -o wide
$podName = '<selected-Pod-name>'
kubectl -n learning get pod $podName -o jsonpath='{.spec.serviceAccountName}'
kubectl -n learning get configmap order-api -o yaml
kubectl -n learning port-forward "pod/$podName" 18080:8080
```

Replace the placeholder with the real Pod name. Keep port-forward open in one terminal; run HTTP commands in another terminal. The example assumes the app and Actuator share port `8080`. If management uses a separate port, forward the right port to call refresh.

```powershell
curl.exe --fail-with-body -sS http://127.0.0.1:18080/internal/config-snapshot
```

Initially, both `environmentRevision` and `beanRevision` must be `v1`. If not, fix initial loading first; no conclusions can be drawn about refresh yet.

In the lab, edit `demo.message` and `demo.revision` inside `data.application.yaml` to a new message and `v2`:

```powershell
kubectl -n learning edit configmap order-api
kubectl -n learning get configmap order-api -o yaml
curl.exe -i -X POST http://127.0.0.1:18080/actuator/refresh
curl.exe --fail-with-body -sS http://127.0.0.1:18080/internal/config-snapshot
```

Assuming no external refresh already ran and the API and read permissions work, expected output after POST:

```json
{
  "pod": "order-api-7c88d8d9b6-example",
  "environmentMessage": "Prioritizing order processing",
  "environmentRevision": "v2",
  "beanMessage": "Normal order processing",
  "beanRevision": "v1"
}
```

New data reached `Environment`, yet `MessagePolicy` holds the old snapshot. If `Environment` itself is still `v1`, follow the source-checking branch in section 4.

When Spring Security is present, POST must use the configured authentication mechanism. Port-forward creates a network tunnel; it does not bypass HTTP security.

## 3. Fix Based on How Beans Consume Configuration

### 3.1. Recreate Beans with `@RefreshScope`

Add the import and annotation to the existing `MessagePolicy` class:

```java
import org.springframework.cloud.context.config.annotation.RefreshScope;

@Component
@RefreshScope
public class MessagePolicy {
    // Keep the constructor, fields, and methods from the version above unchanged.
}
```

This modifies the existing class rather than creating another class of the same name. Build and deploy the new code once for the annotation to take effect; only then test config updates without restarting.

Refresh scope injects a proxy. Refresh evicts the target cached in scope; the next method call creates a target from the new configuration. Thus `final` fields of the new target receive the new values. Annotating a `@Configuration` class itself does not make every bean inside it refresh-scoped. [Spring Cloud Context Refresh Scope documentation](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#_refresh_scope).

When registering via a factory method, place the scope on the bean definition to recreate:

```java
@Configuration(proxyBeanMethods = false)
public class PolicyConfiguration {
    @Bean
    @RefreshScope
    MessagePolicy messagePolicy(
            @Value("${demo.message}") String message,
            @Value("${demo.revision}") String revision) {
        return new MessagePolicy(message, revision);
    }
}
```

This replaces `@Component` registration: remove `@Component` from `MessagePolicy` to avoid two beans. Imports are Spring's `Configuration`, `Bean`, `Value`, and `RefreshScope`.

When using a scoped proxy:

- Call the Spring-injected bean; objects created manually with `new` are not managed by the scope.
- With default class-based proxies, avoid `final` on classes or methods that must be intercepted.
- Do not unwrap the target from the proxy and store it long-term.
- Group operations needing consistency into a single call through the proxy to avoid reading across two targets during refresh.

These constraints belong to the scoped-proxy mechanism. [Spring Framework bean scopes documentation](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html).

### 3.2. Rebind Data with `@ConfigurationProperties`

When multiple properties belong to one group, use a configuration bean with setters:

```java
package com.example.orders;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

@Component
@ConfigurationProperties(prefix = "demo")
public class DemoProperties {
    private String message = "Not configured";
    private String revision = "local";

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public String getRevision() {
        return revision;
    }

    public void setRevision(String revision) {
        this.revision = revision;
    }
}
```

Spring Cloud's `ConfigurationPropertiesRebinder` reacts to `EnvironmentChangeEvent` to rebind matching beans. The annotation alone is not enough: you need Spring Cloud Context, updated data in `Environment`, and the update event. [ConfigurationPropertiesRebinder source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/properties/ConfigurationPropertiesRebinder.java).

The consumer holds a reference and reads when needed:

```java
@Service
public class OrderNoticeService {
    private final DemoProperties properties;

    public OrderNoticeService(DemoProperties properties) {
        this.properties = properties;
    }

    public String messageForNewOrder() {
        return properties.getMessage();
    }
}
```

`Service` is `org.springframework.stereotype.Service`. A sequence of getters on a mutable bean is not an atomic transaction. If multiple fields must always stay consistent together, design a validated snapshot and swap the whole object at an appropriate boundary, or choose a rollout.

### 3.3. Fix Consumers Holding a Copied Value

This bug persists even when `DemoProperties` updates:

```java
@Service
public class CachedNoticeService {
    private final String cachedMessage;

    public CachedNoticeService(DemoProperties properties) {
        this.cachedMessage = properties.getMessage();
    }

    public String messageForNewOrder() {
        return cachedMessage;
    }
}
```

`cachedMessage` is an independent string copied when the constructor ran. Rebinding the source object does not update this field. You can:

1. Hold a reference to `DemoProperties` and call the getter at point of use.
2. Put the consumer in refresh scope if its lifecycle and resources allow.
3. Swap snapshots/clients via a controlled mechanism or update via rollout.

`final DemoProperties properties` holds a reference to an updatable object; `final String cachedMessage` captures a snapshot string. Caches, lambdas, scheduled tasks, and SDK clients can similarly capture values.

For example, `new Client(properties.getTimeout())` usually locks in the timeout when creating the client. Updating the properties getter does not automatically reconfigure the client. Determine the library's actual API and lifecycle before recreating or updating resources.

## 4. Diagnose by Result on the Same Instance

| Result after refresh | Investigation direction |
| --- | --- |
| Kubernetes has `v2`, `Environment` still `v1` | Loading source, namespace, keys, profiles, read permissions, mounted files, higher-precedence sources |
| `Environment` has `v2`, bean still `v1` | Singleton `@Value`, missing scope/rebind, non-Spring bean, binding error, or bean type unsupported by refresh |
| Config bean has `v2`, behavior still old | Copy in consumer, cache, or client created from old config |
| Manual refresh works, automatic does not | Watcher, discovery, labels, namespace, RBAC, HTTP/Bus path |
| Requests return different revisions | Not all replicas updated, or routes hit different targets |

### 4.1. When `Environment` Still Holds the Old Value

Check in order:

1. **Right object:** namespace, ConfigMap/Secret name, application name, and `sources` match.
2. **Right key:** YAML parsed into `demo.message`; no prefix renaming keys?
3. **Right profile:** active profiles loading an additional source overriding the shared value?
4. **Right delivery mechanism:** does the app read API, import files, or use env? Do not inspect mounted files for an API-only app.
5. **Right winning source:** do multiple sources contain that key?
6. **Sufficient permissions and no load errors:** check logs of the exact app at the time of POST.

With Config Data loading, `DEMO_MESSAGE` from environment, Java system properties, or CLI arguments can beat imported configuration. Refreshing the same source will not remove that override. Inspect the property origin instead of editing the ConfigMap repeatedly. [Spring Boot config ordering documentation](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

`/actuator/env/demo.message` helps check property origin; `/actuator/configprops` helps inspect bound config beans. Use only when properly exposed and secured. Sanitized values are standard Actuator behavior; do not enable unsanitized display of all values just to view one non-sensitive revision. [Actuator endpoints documentation](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

### 4.2. When the Refresh Endpoint Fails

`/actuator/refresh` is provided by Spring Cloud; adding Spring Boot Actuator alone does not guarantee the endpoint exists. The example uses a Kubernetes Config starter integrating config with Spring Cloud Context.

| Symptom | Specific check |
| --- | --- |
| `404` | Classpath, endpoint enabled and exposed, right management port/base path? |
| `405` | Did you send POST instead of GET? |
| `401` or `403` | Authentication, HTTP permissions, CSRF; distinguish from Kubernetes API RBAC errors in logs |
| Timeout or connection refused | Port-forward, address, port, TLS, NetworkPolicy, and Pod state |
| `5xx` | Logs for source read, parse, validation, binding, or bean creation failures |
| `2xx` and list of keys | Continue checking beans and behavior; changed keys do not prove business logic changed |
| `2xx` and `[]` | No keys reported changed on this call; a previous refresh may have already run, source isn't new, or reading a different source |

Do not interpret `[]` as proof that refresh scope didn't run. On the standard path, `ContextRefresher.refresh()` refreshes the environment and calls `refreshAll()`; the return value is the set of keys detected as changed. [ContextRefresher source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java). The endpoint returns this key set, not a list of beans successfully updated. [RefreshEndpoint source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/endpoint/RefreshEndpoint.java).

### 4.3. When Using Volumes

If the app actually mounts a non-sensitive config file at `/etc/app-config/application.yaml`:

```powershell
kubectl -n learning exec $podName -- cat /etc/app-config/application.yaml
```

This requires `cat` inside the container and the right path. For minimal images, use an observation method supported by operations; a missing executable error does not prove the file is absent.

The file must be loaded by Spring, such as importing `file:/etc/app-config/application.yaml`. If using `configtree:/etc/app-config/`, the directory layout must match file-to-property mapping; it does not parse arbitrary YAML into nested property trees. [Spring Boot configuration trees documentation](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtree).

One hypothesis to test is Watcher receiving the event before kubelet updates the file. Refresh at that moment still reads the old file. Wait until the file changes and trigger manual refresh to test that hypothesis. If confirmed, measure the lag and tune `spring.cloud.kubernetes.configuration.watcher.refreshDelay` on Watcher; a fixed delay cannot guarantee every node always updates in time.

If receiving config via env, create new containers via controlled rollout. Adding `@RefreshScope` does not turn environment variables captured at container creation into a dynamic source.

## 5. Manual Refresh Works, but Watcher Does Not Update

### 5.1. Trace the Notification Path

In the 3.3 Watcher line, resources need label `spring.cloud.kubernetes.config: "true"` or `spring.cloud.kubernetes.secret: "true"`. The HTTP Watcher locates instances via `DiscoveryClient`, defaulting to the resource name, then calls refresh. The Bus path requires a broker and corresponding Bus configuration. [Configuration Watcher 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

In the lab, reuse `order-api` for the ConfigMap, `spring.application.name`, and Service to minimize variables. The Service needs a selector matching the right Pods and a port pointing to the running application. Once basic target selection works, add version-supported routing rules.

Trace the evidence:

1. Is Watcher running and which namespaces does it watch?
2. Did it observe changes on the right resource?
3. Which instances did it discover?
4. Which address, port, and path did it send to?
5. Did each application receive the POST or Bus event?
6. After the event, what are the `Environment` and bean revisions on each Pod?

Example observations assuming the Watcher Deployment is named `config-watcher`:

```powershell
kubectl -n learning get deployment config-watcher
kubectl -n learning logs deployment/config-watcher --since=10m
kubectl -n learning logs $podName --since=10m
kubectl -n learning get service order-api -o yaml
kubectl -n learning get endpointslices -l kubernetes.io/service-name=order-api
```

Correlate timestamps on both sides. If needed, enable Watcher's debug logger on the right package for your version during investigation. Record resource names, targets, and delivery outcomes; avoid logging Secret contents.

If management port or Actuator base path is non-default, configure Watcher's metadata/properties accordingly and check the actual URL. Being able to reach the business API via Service does not prove Watcher can reach the management endpoint.

### 5.2. Separate Application Permissions from Watcher Permissions

The config-reading application and Watcher are two separate subjects. Manual refresh succeeding does not prove Watcher's ServiceAccount has watch or discovery permissions.

Example RBAC for **an application only reading ConfigMaps** in the lab namespace:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: order-api-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: order-api-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: order-api
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: order-api-config-reader
```

The application Deployment must set `spec.template.spec.serviceAccountName: order-api`. This permission set excludes Secrets and is not a full permission set for all discovery/reload modes.

Watcher needs `get`, `list`, `watch` on watched sources; discovery may need permissions on `services`, `pods`, `endpoints`, or `endpointslices` depending on implementation. `endpointslices` belongs to `discovery.k8s.io`; the others named above belong to the core group. Grant permissions per the actual client and scope to namespaces; never grant `cluster-admin` to fix config-reading errors. [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Check each subject separately:

```powershell
kubectl auth can-i get configmap/order-api --as=system:serviceaccount:learning:order-api -n learning
kubectl auth can-i list configmaps --as=system:serviceaccount:learning:order-api -n learning
kubectl auth can-i watch configmaps --as=system:serviceaccount:learning:config-watcher -n learning
kubectl auth can-i list services --as=system:serviceaccount:learning:config-watcher -n learning
kubectl auth can-i list endpointslices.discovery.k8s.io --as=system:serviceaccount:learning:config-watcher -n learning
```

`config-watcher` here is an assumed ServiceAccount name; substitute the real Deployment's account. `--as` requires the operator to have impersonation permissions; an impersonation failure is not proof the target ServiceAccount lacks read rights. Read the full error message.

Kubernetes RBAC controls Kubernetes API permissions; it does not grant Actuator HTTP permissions. HTTP still depends on application authentication and network paths.

### 5.3. Check All Replicas

A regular HTTP request through a Kubernetes Service or Spring Cloud LoadBalancer normally hits only one instance. `DiscoveryClient`, LoadBalancer, and Watcher do different jobs; enabling discovery/load balancing does not broadcast config changes.

Port-forward individual Pods or use instance-specific routing to take snapshots. With HTTP Watcher, inspect resolved targets; with Bus, verify each replica actually receives events.

Pod `Ready` reflects only declared probes. If probes do not check configuration revision, readiness does not prove the application uses the new revision.

## 6. When Rollouts or Custom Lifecycle Management Are Needed

| Case | Remediation direction |
| --- | --- |
| Config via env | Create new containers after the source changes |
| `subPath` mount | Change mount method or replace Pods per process |
| Immutable/constructor-bound config | Verify support; use a rebindable model or swap the entire snapshot deliberately |
| Stateful pools, executors, SDK clients | Use library-supported update APIs or replace resources while closing old ones |
| Multiple values must change atomically | Consistent snapshot, validation, and version-transition strategy |
| AOT/native image | Choose startup configuration or rollouts per stack constraints |

Per Commons 4.3, Java-record `@ConfigurationProperties` do not support refresh, `HikariDataSource` is non-refreshable by default, and context refresh does not support AOT/native images. Do not slap one annotation onto every kind of resource. [Refresh limitations in Spring Cloud Context](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

For Secrets, consider both distribution and active clients/connections. Never log credentials; verify using a non-sensitive revision and authentication results on new connections. Secrets mounted via `subPath` also do not update automatically. [Kubernetes Secret documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

When a rollout is needed in the lab:

```powershell
kubectl -n learning rollout restart deployment/order-api
kubectl -n learning rollout status deployment/order-api
```

If investigating, record evidence before restarting. A restart clearing the error shows state reloaded at startup; still identify whether it lived in env, beans, caches, or clients.

Removing keys requires a dedicated test. Do not assume deleting a property and refreshing resets every field to default. For business flags that must be turned off, an explicit value like `false` is easier to verify than deleting keys.

Legacy apps may use `spring.cloud.kubernetes.reload.enabled`. Distinguish in-app reload from a separately deployed Watcher. Legacy PropertySource Reload has been deprecated since the 2020.0 release train; do not enable multiple mechanisms before confirming which path is active. [PropertySource Reload documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

## 7. Hands-On Verification Exercise

Use the lab namespace and non-sensitive `demo.revision`:

1. **Prove the failure:** with the initial singleton `MessagePolicy`, update ConfigMap to `v2`, manually refresh one Pod, and observe `environmentRevision=v2` while `beanRevision=v1`.
2. **Deploy the fix:** add `@RefreshScope`, build, and deploy the new code once. Confirm the app loads the current revision.
3. **Manual test:** change both message and revision to `v3`; POST refresh and take a snapshot on the same Pod. Both revisions must be `v3`, the message must match, and the Pod need not be replaced for this config change.
4. **Automatic test:** with Watcher properly deployed, change to `v4` without manual POST. Watch logs and snapshots until every serving Pod uses `v4` within the lab's agreed window.
5. **Create consumer bug:** in the `DemoProperties` variant, copy the string in the constructor. Confirm the config bean updates while the copied string stays stale; fix the consumer to read at point of use or recreate appropriately.
6. **Compare env:** in the env-delivered variant, update the source and observe refresh does not update running container env. Roll out and verify the new container has the new revision.

If automatic refresh is already enabled from the start and step 1 cannot be caught, reproduce in a separate lab deployment not receiving automatic notifications. Never disable a shared Watcher for a personal test.

Expected result template, not measured metrics:

| Pod | Source revision | Environment revision | Bean revision | Correct behavior | Pod replaced for this change |
| --- | --- | --- | --- | --- | --- |
| Pod A | v4 | v4 | v4 | Yes | No, when using supported refresh |
| Pod B | v4 | v4 | v4 | Yes | No, when using supported refresh |

Repeat the change one more time to catch mechanisms that only work on the first run. Record Pod name/UID, update timestamps, and post-refresh errors when proving the application was not unexpectedly replaced.

## 8. Criteria to Complete the Investigation

Close the incident only with evidence for all of the following:

- Confirmed the right source, namespace, data delivery path, and winning property.
- Pinpointed the layer holding the old value: container, `Environment`, bean, consumer, or another replica.
- Applied a fix matching object lifecycle, including releasing resources when swapping clients/pools.
- All serving Pods show the expected revision and behavior through the chosen update path.
- Checked readiness and post-update errors; did not treat `Ready` as proof of config revision.
- Scoped down diagnostic endpoints and debug logs to operational needs after investigation.

If the system only needs new configuration on the next deployment, a controlled rollout may already suffice. Keep Watcher, Bus, or other Spring Cloud Kubernetes features only when they solve a concrete operational requirement and can be verified reliably.
