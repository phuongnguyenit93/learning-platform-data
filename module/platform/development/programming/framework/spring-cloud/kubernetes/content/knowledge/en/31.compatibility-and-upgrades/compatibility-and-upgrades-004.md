# Reviewing Legacy Reload Mechanisms and the Configuration Watcher Option

In the **Compatibility and Upgrades** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson guides you through reviewing an application that watches ConfigMaps/Secrets itself to reload configuration, and then deciding how to transition to Configuration Watcher or deploy configuration via rollout.

The goal of the transition is to preserve proper business behavior when configuration changes, while making clear which component needs Kubernetes permissions, which component sends notifications, and which beans actually get updated. Simply having the application start up after upgrading dependencies does not prove the configuration update mechanism still works.

After this lesson, you will be able to:

- Identify the legacy reload mechanism, its change-detection mode, and its impact scope.
- Separate the configuration loading path from the change notification path.
- Evaluate HTTP, Spring Cloud Bus, and rollouts against operational requirements.
- Design a verifiable transition that limits blast radius and provides a rollback path.

## 1. Identifying Versions and What Deprecated Means

Spring Cloud Kubernetes documentation notes that the **PropertySource Reload** mechanism was marked deprecated starting in release train **2020.0** and introduces Configuration Watcher as the replacement. Deprecated does not automatically mean the feature was removed from every subsequent version. See [PropertySource Reload on the 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

Before changing configuration, record:

| Component | Information to lock down |
| --- | --- |
| Application | Actually resolved Spring Boot, Spring Cloud release train/BOM, and Spring Cloud Kubernetes |
| Kubernetes client | Fabric8, Kubernetes Java Client, or remote discovery component |
| Runtime | Standard JVM or AOT/native image |
| Controller | Version and image digest of Configuration Watcher |
| Kubernetes | Discovery API in use, mount mechanism, NetworkPolicy, and granted permissions |
| Loading mechanism | Config Data, legacy bootstrap, direct API, mounted files, or environment variables |
| Update mechanism | Built-in reload, refresh via HTTP/Bus, context restart, shutdown, or rollout |

The Configuration Watcher examples in this lesson follow the **3.3 branch**, used to illustrate transitioning on a fixed version baseline. Do not treat this branch as a recommendation to pick the latest release. For a different target version, check the documentation and image configuration for that exact version; do not copy defaults interchangeably across branches.

In particular, the configuration of the **target application** and the configuration of the **Watcher controller** are two separate configurations. The Watcher 3.3.3 image still uses several properties under the `spring.cloud.kubernetes.reload` group internally. That does not mean the target application must continue reloading itself. You can inspect [the controller's application.yml at tag v3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/resources/application.yml) directly.

## 2. Reviewing the Legacy Mechanism by Actual Behavior

### 2.1. Identifying Configuration Inside the Application

A common example of built-in reload looks like this:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        enabled: true
        mode: event
        strategy: refresh
        monitoring-config-maps: true
        monitoring-secrets: false
        namespaces:
          - learning
```

Do not search only inside packaged configuration files. Values may come from Deployment environment variables, Helm values, base ConfigMaps, JVM arguments, or command-line arguments. When reviewing a system, gather both declared configuration and the Pod's effective configuration.

Distinguish two independent dimensions:

| Dimension | Legacy option | Operational question |
| --- | --- | --- |
| Change detection | `event` | Is every replica maintaining a watch to the API server? |
| Change detection | `polling` | What is the polling period, and is the polled source the API or files? |
| Applying changes | `refresh` | Which beans get rebound or recreated? |
| Applying changes | `restart_context` | Is the `ApplicationContext` restarted and are resources closed properly? |
| Applying changes | `shutdown` | Does the process exit and does the container restart as expected? |

Switching from `event` to `polling` only changes how changes are detected; it does not expand the set of refreshable beans. Similarly, `refresh` does not mean every Java resource in the process is recreated.

### 2.2. Building a Profile for Each Application

A concise profile like the following helps avoid applying a one-size-fits-all template across the entire system:

| Item | Sample record |
| --- | --- |
| Application/namespace | `catalog-service / learning` |
| Active sources | `catalog-common`, `catalog-service`, `prod` profile-specific source |
| Loading method | Kubernetes API via config starter |
| Legacy detection method | Event inside each replica |
| Legacy strategy | Refresh |
| Replicas | 3 |
| Dynamically mutable keys | Banner, UI flags |
| Keys needing a separate flow | Database URL, TLS, consumer configuration |
| Affected beans | Configuration beans, clients, caches, or related pools |
| Success evidence | All 3 Pods report the new configuration revision |
| Rollback option | Restore known-good data and previous detection mechanism |

Also check `get/list/watch` permissions, `refresh/restart/shutdown` endpoints, custom schedulers, and external controllers watching the same sources. A system can accidentally have multiple actors triggering refreshes simultaneously.

### 2.3. Legacy Properties Requiring a Handling Decision

| Property in the application | Decision required during transition |
| --- | --- |
| `reload.enabled` | Disable the self-watching path once the application moves fully to external notifications |
| `reload.mode` | Do not copy the value verbatim into a Watcher property with a different meaning |
| `reload.period` | Do not confuse with waiting delay for volume updates |
| `reload.strategy` | Map by the behavior to preserve, not just by name |
| `reload.monitoring-config-maps/secrets` | Define which source types the controller is allowed to watch |
| `reload.namespaces` | Set the Watcher's namespace and discovery namespaces separately |
| `reload.enable-reload-filtering` | Re-check the source filtering rules of the target Watcher version |

Do not edit the reload-control properties themselves inside a source being reloaded and expect them to always reconfigure safely at runtime. The 3.3 branch documentation also notes that deleting a key or deleting a ConfigMap does not guarantee restoring bean state to what it was before reload. See [namespace, label filtering, and caveats of legacy reload](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-label-filtering.html).

## 3. Separating Three Responsibilities Before Choosing a New Approach

```mermaid
flowchart LR
    C["ConfigMap or Secret"] --> L["Application loads data"]
    C --> W["Watcher detects change"]
    W --> N["HTTP or Spring Cloud Bus"]
    N --> R["Application handles refresh"]
    L --> E["Environment"]
    R --> E
    E --> B["Beans and business resources"]
```

The three responsibilities are:

1. **Loading data:** the application reads ConfigMaps/Secrets via the API or reads mounted files.
2. **Detecting and notifying:** Watcher receives changes and locates target applications to notify.
3. **Applying:** the application reloads sources, processes the refresh, and updates eligible beans.

Watcher does not replace the config starter if the application still uses that starter to read from the API. Conversely, an application that only reads mounted files via Spring Boot does not necessarily need the Kubernetes config starter or a dedicated `DiscoveryClient`.

Nor is there any need to add Spring Cloud LoadBalancer just to receive refreshes. The HTTP Watcher uses discovery to find target instances; that responsibility belongs to the controller and its configured discovery path. This is why you should select only the Spring Cloud Kubernetes features needed for your deployment model rather than adding every starter.

## 4. Choosing HTTP, Bus, or Rollout

| Option | Suitable when | Main conditions | Aspects to evaluate |
| --- | --- | --- | --- |
| Watcher sends HTTP refresh | Want to change some dynamic settings, moderate number of apps | Accurate discovery, management endpoint reachable on each instance | Authentication, network path, port/path, and unready Pods |
| Watcher sends events over Bus | System already operates Spring Cloud Bus/broker | Both Watcher and apps share matching Bus configuration | Broadcast scope, broker, redelivery, and per-instance observability |
| Rollout from controlled configuration | Need process recreation or live updates unnecessary | Appropriate deployment pipeline and readiness | Apply duration, capacity, and rollback approach |
| Keep legacy mechanism short-term | Not enough evidence yet for safe transition | Still compatible and verified | Assign owner, scope, and next milestone |

### 4.1. HTTP Refresh Is Not Solved by One Call Through a Service

Watcher's HTTP implementation uses `DiscoveryClient` to find instances, then notifies their refresh endpoints. The Kubernetes Service name and instance metadata play a role in routing. See [DiscoveryClient on the 3.3 branch](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

If you make a single manual call to a load-balanced Service address, the request may hit only one Pod. Evidence that "one request returned 200" does not prove every replica in the pool received the new configuration.

### 4.2. Bus Is Not a Namespace Isolation Boundary

On the 3.3 branch, Watcher supports `bus-amqp` or `bus-kafka` profiles. Target applications also need Spring Cloud Bus components and matching broker configuration; switching Watcher's profile does not install Bus into applications automatically.

When using broadcast events, identify every application connected to the same Bus infrastructure that could be affected. Do not use a Kubernetes namespace as the sole proof of event delivery scope. Channel choices, permissions, and routing must be verified on the exact version in use.

### 4.3. Do Not Mechanically Map restart_context to shutdown

`restart_context` in the legacy mechanism and Watcher's `shutdown` strategy do not share the same lifecycle. `shutdown` stops the application so Kubernetes restarts the container; it is not a Deployment-orchestrated rolling update.

If multiple replicas receive `shutdown` simultaneously, multiple available instances may be lost at once. Do not expect a rolling update's `maxUnavailable` to throttle shutdown commands sent to running applications. For changes requiring full process recreation, consider a controlled rollout. [Deployment documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) describes rolling update orchestration.

## 5. Confirming Beans Are Refreshable Before Deploying Watcher

Separate three signals:

- The refresh endpoint received the request successfully.
- The source in `Environment` has the new value.
- Beans and business behavior are using the new value.

These signals do not imply one another. For instance, a singleton bean that copied a timeout into a private field upon construction will not update just because a new file appears on disk.

| Configuration/resource type | How to evaluate |
| --- | --- |
| `@ConfigurationProperties` bean | Check rebinding capability for the exact bean type and version |
| `@RefreshScope` bean | Check proxy, recreation on next invocation, and closing old target resources |
| `@Value` in a normal singleton | Not re-injected by default |
| Static fields, custom caches | Require explicit update/invalidation design |
| Pools, consumers, schedulers, or TLS contexts | Check lifecycle, active resources, and consistency |
| AOT/native image | Cross-check refresh limitations on the exact branch |

Spring Cloud Commons 4.3 notes limitations such as `@ConfigurationProperties` records not being refreshable, `HikariDataSource` belonging to the non-refreshable group by default, and Context Refresh not being supported with Spring AOT/native images. These are conditions to verify when upgrading, not a reason to annotate every class with `@RefreshScope`. See [Spring Cloud Context 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

For configuration that must change atomically as a whole, use a single revision and a consistent configuration snapshot within one business operation. Refreshing multiple beans does not create an atomic transaction across the whole application.

## 6. Hands-On Model: File Mount and HTTP Watcher

The lab uses a small application in the `learning` namespace:

| Component | Name/path |
| --- | --- |
| Application, Deployment, and Service | `catalog-refresh-demo` |
| ConfigMap | `catalog-live-settings` |
| Mounted file | `/etc/catalog-config/application.yaml` |
| Business port | `8080` |
| Management port | `9090` |
| Controller | `config-watcher` |
| Verification data | `demo.banner` and `demo.config-revision` |

This is a JVM lab using Spring Boot 3.5, Spring Cloud Commons 4.3, and Watcher 3.3 on a compatible dependency baseline. The namespace must be prepared beforehand. Manifest snippets must be adapted to your lab environment; placeholder images must be replaced with built/version-pinned images.

The application uses mounted files, so it only needs web, Actuator, and Spring Cloud Context capabilities:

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
    <artifactId>spring-cloud-starter</artifactId>
</dependency>
```

Dependency versions are managed by the project's BOM. Neither the Fabric8 nor the Kubernetes Java Client config starter is required for this file-reading path alone.

### 6.1. Packaged Application Configuration

```yaml
spring:
  application:
    name: catalog-refresh-demo
  config:
    import: "file:/etc/catalog-config/application.yaml"

server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
```

Do not use `optional:` in the lab so that missing required files surface immediately at startup. The imported file holds business data; loading path, management, and controller settings live where they do not depend on refreshing themselves.

If migrating an application that still keeps Kubernetes dependencies to read the API, turn off the reload path in the **target application** with appropriate startup configuration, such as:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        enabled: false
```

Merge into the existing YAML tree without creating duplicate root `spring` keys. This snippet is not configuration to disable the Watcher controller. For a lab using only file mounts and no Kubernetes dependencies, there is no in-app Kubernetes reload module to disable.

### 6.2. ConfigMap With Source-Selection Labels and App Mapping

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-live-settings
  namespace: learning
  labels:
    spring.cloud.kubernetes.config: "true"
    spring.cloud.kubernetes.config.informer.enabled: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "catalog-refresh-demo"
data:
  application.yaml: |-
    demo:
      banner: "Catalog version one"
      config-revision: "r1"
```

There are three roles to read separately:

- The `spring.cloud.kubernetes.config` label selects the notification-emitting source.
- The `spring.cloud.kubernetes.config.informer.enabled` label is used when Watcher 3.3's informer filter is enabled.
- The `spring.cloud.kubernetes.configmap.apps` annotation maps this source to the target application.

The ConfigMap name is intentionally different from the Service name, so the annotation makes that relationship explicit. For shared or profile-specific sources, declare the applications that should receive notifications; do not expect a profile-suffixed name to always resolve automatically to the right Service.

These two label-filtering layers and mapping rules follow the [Watcher 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html). Do not assume labels or defaults on newer branches are completely identical.

### 6.3. Refreshable Bean and Verification Endpoint

Main application class:

```java
package vn.example.configwatcher;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class WatcherDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(WatcherDemoApplication.class, args);
    }
}
```

Bean holding only demo configuration; both values come from the same refresh-scope target:

```java
package vn.example.configwatcher;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class BannerView {
    private final String banner;
    private final String revision;
    private final String pod;

    public BannerView(
            @Value("${demo.banner}") String banner,
            @Value("${demo.config-revision}") String revision,
            @Value("${HOSTNAME:local}") String pod) {
        this.banner = banner;
        this.revision = revision;
        this.pod = pod;
    }

    public Map<String, String> snapshot() {
        return Map.of(
                "pod", pod,
                "configRevision", revision,
                "banner", banner);
    }
}
```

The controller accesses the bean through its proxy without keeping a startup copy of the banner:

```java
package vn.example.configwatcher;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BannerController {
    private final BannerView bannerView;

    public BannerController(BannerView bannerView) {
        this.bannerView = bannerView;
    }

    @GetMapping("/demo/banner")
    public Map<String, String> banner() {
        return bannerView.snapshot();
    }
}
```

The endpoint returns only non-sensitive demo configuration. This business revision is for observation; it is not Kubernetes `metadata.resourceVersion` and must not be used as a numeric comparison across resources.

### 6.4. Application Deployment and Service

Replace `BUILT_APP_IMAGE` with the image of the application above:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-refresh-demo
  namespace: learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-refresh-demo
  template:
    metadata:
      labels:
        app: catalog-refresh-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: BUILT_APP_IMAGE
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          volumeMounts:
            - name: live-settings
              mountPath: /etc/catalog-config
              readOnly: true
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            initialDelaySeconds: 5
            periodSeconds: 5
      volumes:
        - name: live-settings
          configMap:
            name: catalog-live-settings
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-refresh-demo
  namespace: learning
  annotations:
    boot.spring.io/actuator: "http://:9090/actuator"
spec:
  selector:
    app: catalog-refresh-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Mount the entire directory without `subPath` so files can receive updates. The application does not call the Kubernetes API, so it does not need a ServiceAccount token for this lab alone. Kubelet still handles projecting the volume.

The Service declares only the business port; the annotation supplies the management path Watcher needs to call each instance. Port 9090 must still be reachable on the Pod and restricted with appropriate network/authentication controls. Do not bind the management server to loopback only if the controller must call it from another Pod.

### 6.5. Controller Permissions and Configuration

The lab watches only ConfigMaps, uses discovery via Endpoints, and places Watcher in the same namespace. The manifest below keeps the controller at **0 replicas** before testing the refresh path separately:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-watcher
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-watcher
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps", "pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-watcher
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: config-watcher
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-watcher
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-watcher
  namespace: learning
spec:
  replicas: 0
  selector:
    matchLabels:
      app: config-watcher
  template:
    metadata:
      labels:
        app: config-watcher
    spec:
      serviceAccountName: config-watcher
      containers:
        - name: watcher
          image: springcloud/spring-cloud-kubernetes-configuration-watcher:3.3.3
          ports:
            - name: management
              containerPort: 8888
          env:
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
              value: "learning"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
              value: "learning"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_INFORMER_ENABLED
              value: "TRUE"
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_MONITORINGSECRETS
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHSTRATEGY
              value: "refresh"
            - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
              value: "10000"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
```

The image tag is used as a fixed example matching the 3.3.3 documentation; before actual deployment, verify your environment's registry and pin a verified digest. Do not use `latest` as a substitute for specifying the controller version.

The two Secret-related variables disable both Secret watching on the reload path and unused Secret sources in the lab. Therefore, the Role does not grant Secret read permissions. When extending the lab to Secrets, review controller permissions, how the application loads Secrets, and the lifecycle of resources using that data.

The change-source namespace and the discovery namespace are declared separately. Letting the controller see ConfigMaps in one namespace does not guarantee it can find target Services in another namespace. If switching to EndpointSlices, add permissions for the `discovery.k8s.io` API group per client/version; the Role above is for the lab's Endpoints choice.

### 6.6. Restricting Management Access in the Lab

With a CNI that enforces `NetworkPolicy`, you can restrict port 9090 on application Pods to Watcher Pods in the same namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog-refresh-demo-ingress
  namespace: learning
spec:
  podSelector:
    matchLabels:
      app: catalog-refresh-demo
  policyTypes:
    - Ingress
  ingress:
    - ports:
        - protocol: TCP
          port: 8080
    - from:
        - podSelector:
            matchLabels:
              app: config-watcher
      ports:
        - protocol: TCP
          port: 9090
```

The first rule keeps business port 8080 open within existing network scope; the second rule restricts management port 9090. `NetworkPolicy` is a network control, not a replacement for endpoint authentication. Other policies can also grant access, so evaluate them cumulatively.

The example omits Spring Security to focus on the transition flow in an isolated lab. In a system with secured management, Watcher must authenticate with an accepted identity; exposing the endpoint does not automatically configure credentials for the controller. If receiving 401/403 from management, fix a supported authentication flow instead of opening all of Actuator. Refer to [Spring Boot Actuator Endpoint Access and Exposure](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

## 7. Verifying Each Stage Separately

The following commands use PowerShell on a machine with `kubectl`, targeting the lab resources created above. Do not apply them directly to business Deployments without preparing the transition scope.

### 7.1. Prove the Application's Loading and Refresh Path First

With Watcher still at 0 replicas:

```powershell
kubectl -n learning rollout status deployment/catalog-refresh-demo
kubectl -n learning get pods -l app=catalog-refresh-demo -o wide
```

Pick a specific Ready Pod from the list, then forward two ports to that exact Pod:

```powershell
$podName = 'SELECTED_POD_NAME'
kubectl -n learning port-forward pod/$podName 18080:8080 19090:9090
```

In another terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/demo/banner'
```

Initially you should see revision `r1` and catalog version one banner. Next, edit the ConfigMap in the lab:

```powershell
kubectl -n learning edit configmap catalog-live-settings
```

Keep metadata intact and change data to:

```yaml
demo:
  banner: "Catalog version two"
  config-revision: "r2"
```

Wait until the **file inside that exact Pod** already has `r2`. If the image includes `cat`, you can check:

```powershell
kubectl -n learning exec $podName -c app -- cat /etc/catalog-config/application.yaml
```

If a minimal image lacks this tool, use an observation method permitted in the environment; an error about missing `cat` does not prove the volume failed to update.

Before refresh, the endpoint may still return `r1` because the `BannerView` target has already been instantiated. Once you confirm the file is updated, call:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:19090/actuator/refresh'
Invoke-RestMethod 'http://127.0.0.1:18080/demo/banner'
```

Expect the selected Pod's endpoint to switch to `r2` without restarting the container. This is evidence for the file-reload path and bean lifecycle, not yet evidence that Watcher works.

If there are multiple Pods, manually refreshing this Pod does not mean other Pods updated as well. When management is authenticated, test requests need appropriate credentials.

### 7.2. Enable Watcher and Verify Automatic Notifications

```powershell
kubectl -n learning scale deployment/config-watcher --replicas=1
kubectl -n learning rollout status deployment/config-watcher
kubectl -n learning logs deployment/config-watcher -c watcher --tail=200
```

Once the controller is Ready, change the two demo values in the ConfigMap to banner version three and revision `r3`. Keep labels and annotations intact. Observe:

1. Did Watcher receive the change for the right ConfigMap?
2. Is the mapped application name `catalog-refresh-demo`?
3. Did discovery find all Ready instances?
4. Did the request reach port 9090 and path `/actuator/refresh`?
5. Does each Pod return `r3`?

Open `port-forward` sequentially to **each Pod** to check `/demo/banner`; stop the previous session before reusing the same local port. Record Pod name, returned revision, and restart count. Do not use a series of requests through the Service as definitive proof that all replicas were checked.

The expected outcome for the refresh lab is that all notified Pods return `r3` after convergence, with no increase in restart count caused by refresh. Latency may vary; if it exceeds the system's acceptable window, investigate each stage.

### 7.3. Understanding Refresh Delay Properly

The mounted path has two processes happening in parallel:

- Watcher receives the event from the API.
- Kubelet syncs ConfigMap contents into the file inside the Pod.

Illustrative example:

| Time | Event |
| --- | --- |
| 0 seconds | ConfigMap is edited |
| 1 second | Watcher receives the change |
| 11 seconds | Watcher sends refresh after a 10-second delay |
| 15 seconds | File inside one Pod receives the new content |

In this example, the refresh at second 11 may re-read stale data. The 10,000 ms value in the manifest is a test value, not a Kubernetes synchronization guarantee.

Measure propagation times in your actual cluster, choose an appropriate delay, and observe revisions after refresh. Do not assume Watcher will always retry automatically right when a file updates late. For strict enforcement requirements, design a dedicated verification/reconciliation mechanism or use a rollout from pinned configuration sources.

Kubernetes documents that mounted ConfigMaps update via periodic sync, whereas container `env` variables do not auto-update and `subPath` mounts do not receive ConfigMap updates. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 8. Scenarios That Must Be Included in the Transition Plan

| Scenario | Evidence to verify |
| --- | --- |
| Changing a dynamically mutable value | `Environment`, beans, and business endpoints converge to the new revision |
| Source not selected by labels | No notifications sent outside intended scope |
| Shared ConfigMap | Exactly the mapped applications receive the change |
| Profile-specific source | The right application receives the event and loads the profile's data |
| One Pod temporarily unready | Upon returning, the Pod is not left on stale configuration unexpectedly |
| Watcher temporarily paused | Applications keep serving current configuration; catch-up procedure is defined |
| API/broker/management connection lost | Error evidence, blast radius, and recovery procedure verified |
| File updates slower than refresh delay | Detected that notification arrived while file data was still stale |
| Key deleted or ConfigMap deleted | Do not assume beans revert to default values |
| Environment variable overrides changing key | Distinguish successful notification from unchanged effective value |
| Two consecutive changes | Verify final state and convergence, without relying on exactly-once delivery |
| Reverting to known-good data | Each Pod confirms right data via the recovery's new revision |

Do not use real Secret data to test diagnostic output. For Secret rotation, success also depends on the downstream system accepting the new credentials and the client recreating connections properly; a refresh event alone does not prove credential rotation succeeded.

Readiness and configuration revision answer two different questions. A Ready Pod proves declared readiness conditions are met, not necessarily that the Pod is running the desired configuration revision. If revision is a serving prerequisite, build that criterion into the application or deployment workflow.

## 9. Transitioning in Phases

### Phase 1: Lock Down Baseline State

Record versions, data, permissions, legacy strategy, source list, and per-replica behavior. Pre-select keys allowed for hot updates and keys requiring a rollout.

Avoid combining Kubernetes client replacement, Spring Boot major upgrades, bootstrap-to-Config-Data migration, and reload mechanism changes into a single step without a clear reason. Separating changes helps isolate causes when behavior diverges.

### Phase 2: Prove Application Apply Capability

In a test environment, verify the configuration loading path and manual refresh first. If the application uses legacy bootstrap or a custom `PropertySource`, re-verify that exact path after refresh; do not treat the file-mount lab as proof for all other loading modes.

If beans do not support refresh as required, shift the decision toward resource recreation or rollout. Do not deploy Watcher to mask an unresolved bean lifecycle problem.

### Phase 3: Scope Watcher to a Small Subset

Select a dedicated namespace, sources, and test application group. For legacy applications with multiple replicas, prefer a separate test Deployment/Service if notifications cannot be isolated to the test group.

An annotation pointing to the same Service can affect every instance behind that Service. Disabling legacy reload on just one Pod does not automatically create a safe canary if Watcher still sends refreshes to all Pods sharing the Service.

### Phase 4: Transfer Change-Detection Ownership

At cutover time:

1. Freeze configuration data changes during the agreed cutover window.
2. Disable built-in reload across all applications in the cutover group, or update startup configuration and roll out if needed.
3. Confirm new Pods no longer retain the old self-detection mechanism.
4. Enable Watcher routing for that group.
5. Make one demo configuration change and verify all replicas.
6. Remove `watch` permissions from the application if those permissions only served legacy reload.

If the application still reads the API at startup/refresh, keep necessary read permissions. If the application still uses `DiscoveryClient` or another watch feature, review per feature before narrowing permissions.

The goal is one owner responsible for change detection per source/application group. Do not treat running both mechanisms in parallel as HA assurance; they can cause duplicate refreshes or multiple shutdown commands.

### Phase 5: Expand and Clean Up Legacy Configuration

After the pilot group passes requirements:

- Expand across groups with similar configuration characteristics.
- Remove unused legacy reload properties from applications.
- Remove `restart/shutdown` endpoints if no longer part of the operational plan.
- Update permissions, dashboards, alerts, and runbooks for revision drift.
- Finalize how to run Watcher when HA is needed for your exact version.

The lab uses one Watcher replica to simplify verification. When multiple controller replicas are needed, check the leader-election/coordination mechanism of the target version; do not assume scaling replicas automatically produces exactly-once delivery or zero duplicate events.

## 10. Controlled Rollback

Separate two types of rollback:

| Type | What is restored |
| --- | --- |
| Data | Known-good banner, limits, or business settings |
| Mechanism | Controller, endpoints, dependencies, and previous detection method |

If only the new data has an issue, you can restore prior content under a new business revision to mark the recovery. For example, after `r3`, publish `r4` carrying known-good banner values; that way a newly applied rollback is not confused with an un-updated old revision.

If you must roll back the mechanism:

1. Stop Watcher from sending notifications to the application group being rolled back.
2. Confirm no unintended refresh/shutdown flows remain for that group.
3. Restore the verified startup configuration or image.
4. Re-enable the exact legacy mechanism along with required permissions.
5. Restore known-good data and confirm on every Pod.

With a shared controller, do not scale the entire Watcher to 0 just to handle one application without evaluating the remaining applications. Use appropriate source-selection/routing rules, and verify behavior when changing selection metadata itself.

Rolling back a Deployment does not automatically restore existing ConfigMap contents. Manage both application versions and configuration data versions; otherwise, an older image may still read incompatible new configuration.

## 11. Failure Symptoms and Troubleshooting Directions

| Symptom | First thing to check |
| --- | --- |
| New application starts but does not auto-update | Are both change detection and the refresh path fully deployed? |
| Watcher sees no changes | Namespace, informer, labels, and `list/watch` permissions |
| Receives events but finds no target | `apps` annotation, Service name, and discovery scope |
| HTTP 404 | Management port/path, exposure, and whether the endpoint actually exists |
| HTTP 401/403 | Management authentication/authorization; do not confuse with Kubernetes RBAC |
| Successful POST yet endpoint remains stale | File not updated yet, higher-precedence source, or bean not refreshable |
| Only some Pods have the new revision | Instance list, Ready status, and per-Pod notification delivery |
| Continuous refreshes or repeated restarts | Multiple actors, overly broad source scope, or config change causing a loop |
| Missing Secret permissions despite not using Secrets | Image defaults, watch flags, and Secret sources still enabled |
| Disabling a reload flag stops the controller | Flag was accidentally placed on Watcher instead of the target application |

You can temporarily enable `DEBUG` logging for Watcher and config-reload packages specified in the target version's documentation. Log source name, application name, Pod, send outcome, and revision; avoid logging full configuration values. Property names in the [3.3 configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html) help cross-reference settings but do not replace checking actual dependencies/images.

## 12. Upgrade Completion Criteria

A transition is considered complete when:

- The legacy mechanism and support status of current/target versions have been identified.
- A refresh-vs-rollout decision exists for every critical configuration group.
- Data loading and notification paths are proven independently.
- Namespaces, labels, application mappings, discovery, and management endpoints align.
- Every replica converges to new revisions within acceptable time.
- Slow volume syncs, Pods missing notifications, and invalid data cases are handled.
- Application and controller permissions match remaining active features.
- Two mechanisms are no longer detecting simultaneously by accident.
- Recovery procedures for both data and mechanism exist and have been verified in a test environment.

The outcome of the review may be HTTP Watcher, Bus, or rollout. The right choice is the one that preserves required behavior, makes configuration convergence observable, and keeps Pod health impact under control during upgrades.
