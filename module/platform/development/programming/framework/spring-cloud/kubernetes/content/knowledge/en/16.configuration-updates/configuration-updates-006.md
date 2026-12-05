# In-Process Reload and Version Support Status

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, a key question is: after a ConfigMap or Secret changes, does the running Spring application actually use the new value? The answer depends simultaneously on how configuration sources are loaded, the change-detection mechanism, bean refreshability, and library versions.

Spring Cloud Kubernetes previously provided a mechanism for each application to watch configuration sources itself and trigger updates right inside the process. The documentation refers to this as **PropertySource Reload** and marked it deprecated starting with the Spring Cloud **2020.0** release train, pointing to Configuration Watcher as an alternative. Deprecated does not mean removed from every subsequent version. [Warning in PropertySource Reload docs for branch 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html)

This lesson distinguishes that legacy mechanism from bean refreshing in Spring Cloud Context, compares several version milestones, and explains how to evaluate a running system. The hands-on example is `reload-demo` in namespace `learning`, changing only a non-sensitive message and revision code.

## 1. Separating change detection from applying changes

A configuration update passes through multiple steps:

```mermaid
flowchart LR
    A["ConfigMap or Secret changes"] --> B["Change detection"]
    B --> C["Re-read configuration source"]
    C --> D["Environment has new value"]
    D --> E["Rebind or recreate bean"]
    E --> F["Consumer uses new value"]
```

Each arrow is a relationship that must be verified. The Kubernetes API accepting an update only confirms the first step; it does not confirm the consumer changed behavior.

Distinguish three terms:

| Term in this lesson | Meaning |
| --- | --- |
| Spring Cloud Kubernetes internal reload | The application itself detects Kubernetes source changes and chooses an update strategy |
| In-process refresh | Updating the property environment and beans with supporting refresh mechanisms in the running application |
| Pod rollout | Kubernetes creates new Pods according to a new Pod template or rollout request |

Configuration Watcher moves detection and signaling to a controller outside the application. However, if the signal leads to a refresh, applying the change still happens inside the application process. Therefore, recommending moving away from the internal watcher does not mean every form of in-process bean refresh is deprecated.

Similarly, loading a ConfigMap at startup does not prove the application has a change detector. A library can provide a `PropertySource` while the application reads it only once during the startup lifecycle.

## 2. Reading version support status accurately

When viewing an example online, determine **which version of Spring Cloud Kubernetes** it targets, not just the Kubernetes cluster version.

A minimal information set includes:

- Spring Boot and Java.
- The Spring Cloud release train managed by the BOM.
- The actual resolved Spring Cloud Kubernetes version after dependency resolution.
- The client in use, such as Fabric8 or Kubernetes Java Client.
- Spring Cloud Context, Actuator, and configuration loading style.
- Standard JVM vs. AOT/native image environment.

Spring Cloud publishes a compatibility matrix between release trains and Spring Boot, and recommends managing dependencies via the `spring-cloud-dependencies` BOM. Do not pick versions independently merely because individual artifacts are downloadable. [Spring Cloud version selection guide](https://spring.io/projects/spring-cloud/)

### Reference milestones verified

The table below presents milestones with concrete citations; do not extrapolate that every patch or client behaves identically:

| Spring Cloud Kubernetes milestone | Evidence regarding internal reload | Interpretation |
| --- | --- | --- |
| `1.1.10.RELEASE` | Docs describe PropertySource Reload and the switch to enable it | Mechanism that appeared in older systems; do not use historical docs as a current upgrade guide |
| `2.1.9` | Docs still include this mechanism with a deprecation warning since release train `2020.0` | Being documented does not mean it remains the preferred path for new designs |
| `3.3.3` | Branch 3.3 docs still warn deprecated; source tag still has Fabric8 reload auto-configuration | Cannot conclude the mechanism was deleted just because the app uses 3.x |
| `5.0.5` | Branch 5.0 docs still warn deprecated; source tag still has Fabric8 reload auto-configuration | Cannot conclude all newer versions removed it; check the exact deployed version and classpath |

Evidence for the historical milestones appears in [1.1.10.RELEASE documentation](https://docs.spring.io/spring-cloud-kubernetes/docs/1.1.10.RELEASE/reference/html/#_propertysource_reload) and [2.1.9 documentation](https://docs.spring.io/spring-cloud-kubernetes/docs/2.1.9/reference/html/#_propertysource_reload). The two tags can be inspected directly in [Fabric8 v3.3.3 auto-configuration](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/reload/Fabric8ConfigReloadAutoConfiguration.java) and [Fabric8 v5.0.5 auto-configuration](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v5.0.5/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/reload/Fabric8ConfigReloadAutoConfiguration.java). [Branch 5.0 reload documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/property-source-config/propertysource-reload.html) states the deprecated status explicitly.

There are three distinct conclusions:

1. **Still present:** docs or source code for a version still contain the mechanism.
2. **Activatable in the app:** the classpath, auto-configuration, config sources, and runtime conditions meet requirements.
3. **Still maintained or supported:** the corresponding release branch and support policy remain active.

An existing class does not automatically prove all three. Conversely, an application failing to reload does not prove the library removed the feature.

The `2020.0` milestone in the warning is the Spring Cloud release train name, not a `2020.0` version number of the Spring Cloud Kubernetes library. When planning upgrades, check the maintenance status of the release train at the time of execution rather than inferring from the milestone table here.

## 3. Two configuration dimensions of the legacy reload mechanism

The legacy mechanism separates two questions:

- **When are changes detected?** Controlled by `mode`.
- **Once detected, what happens?** Controlled by `strategy`.

### Detection modes: event and polling

| Mode | How it works | What to verify |
| --- | --- | --- |
| `event` | Watches events from the Kubernetes API and checks for changes in relevant sources | API connectivity, namespaces, watch/list permissions, and observed sources |
| `polling` | Periodically re-reads sources and compares | Check interval, read overhead, and whether the loader actually re-reads the source |

In tag `3.3.3`, the default values in `ConfigReloadProperties` are: reload disabled, ConfigMap monitoring enabled, Secret monitoring disabled, `EVENT` mode, `REFRESH` strategy, and a 15-second polling period. This describes a specific tag, not a promise across all future versions. [ConfigReloadProperties v3.3.3 source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/reload/ConfigReloadProperties.java)

Example polling selection:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        enabled: true
        mode: polling
        period: 15s
        strategy: refresh
```

This is only a **legacy mechanism configuration snippet**, not enough on its own to make an application reloadable. It does not add dependencies, register configuration sources, or grant RBAC.

In particular, switching to polling does not mean the application escapes all API permission requirements. If polling still reads ConfigMaps via the API, the application still needs permissions for that read path. Polling is also not an arbitrary watcher for every file on the filesystem.

### Application strategies: refresh, restart_context, and shutdown

| Strategy | Main effect | What must not be assumed |
| --- | --- | --- |
| `refresh` | Refreshes beans or properties according to Spring Cloud Context capabilities | Does not recreate every singleton or update every external resource |
| `restart_context` | Closes and recreates the Spring `ApplicationContext` via the restart mechanism | Does not mean Kubernetes created a new Pod |
| `shutdown` | Closes the context so the process and deployment platform perform an appropriate restart cycle | Does not guarantee a clean exit if unmanaged threads remain |

Legacy version docs describe these three strategies; `restart_context` also requires enabling the corresponding restart endpoint. Do not treat exposing an endpoint as the sole condition for a strategy to work properly. [Reload strategy description in 2.1.9 docs](https://docs.spring.io/spring-cloud-kubernetes/docs/2.1.9/reference/html/#_propertysource_reload)

With a standard Deployment, an exiting container can be restarted by kubelet inside the **same Pod**. Then the Pod UID may remain unchanged while the restart count increments. A Deployment rollout, by contrast, creates new Pods. Therefore, record UID, start time, and restart count when determining how an application updated.

Do not label every outcome broadly as “zero-downtime reload.” Recreating a context, closing clients, interrupting schedulers, or restarting containers can affect in-flight requests and in-memory state.

## 4. Configuration sources must have a compatible reload path

Identify where the application gets its values:

| Source in use | What to distinguish |
| --- | --- |
| ConfigMap PropertySource read via API | Reading at startup vs. detecting/re-reading at runtime are two separate capabilities |
| File mounted from ConfigMap | Kubelet updating the file vs. Spring reloading properties are two different steps |
| Environment variables from ConfigMap or Secret | Values inside a running process do not automatically track source updates |
| Secret file | A changed file does not automatically rotate already-initialized connections or clients |
| Values copied into fields, caches, or client objects | The consumer must have a mechanism to reapply changes |

Kubernetes updates ConfigMap volume contents via delayed propagation; ConfigMaps used via environment variables require restarts for processes to receive new values. `subPath` mounts also do not receive ConfigMap updates the way regular volume mounts do. [Kubernetes ConfigMap usage behavior](https://kubernetes.io/docs/concepts/configuration/configmap/)

Accordingly, a watcher seeing a new event before the file updates inside the Pod can cause a refresh to re-read old content. Observe the full timeline until data reaches the consumer rather than merely sending more refresh signals.

### Do not mix bootstrap and Config Data by trial and error

Spring Cloud Kubernetes branch 3.3 documentation describes two ways to load Kubernetes sources: using `spring.config.import: "kubernetes:"` or using the bootstrap mechanism. The docs require picking one approach, not combining both. [Kubernetes PropertySource implementations branch 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html)

Example for the **Config Data approach**:

```yaml
spring:
  application:
    name: reload-demo
  config:
    import: "kubernetes:"
```

This snippet enables loading Kubernetes sources via the corresponding mechanism; by itself it does not turn on the legacy reload detector.

A property like `spring.cloud.kubernetes.reload.enabled=true` may bind without creating a detector if conditional beans are missing. In Fabric8 tag `3.3.3`, auto-configuration checks the Kubernetes platform, required refresh classes, and the corresponding `PropertySourceLocator` when constructing a detector. This illustrates concretely why “property present” is not enough to conclude “mechanism running.” [Detector creation conditions in Fabric8 v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/reload/Fabric8ConfigReloadAutoConfiguration.java)

Do not pile on multiple starters or enable multiple loading paths simultaneously just to make errors go away. Choose a configuration loading model and verify that the detector for your exact client works with that model in your pinned version.

## 5. Which beans actually receive changes?

`Environment` having a new value does not mean every previously created object follows suit.

| Property usage pattern | Behavior to evaluate |
| --- | --- |
| Reading directly from `Environment` at handling time | Can receive new values if the source in `Environment` genuinely updated |
| `@ConfigurationProperties` JavaBean with setters | Supports rebinding; consider validation and concurrent reads |
| Bean in `@RefreshScope` | Target is invalidated and recreated per scope lifecycle when accessed |
| `@Value` in an ordinary singleton | Not re-injected by default just because a source changed |
| Value copied into a `static` variable or other field | The copy does not synchronize automatically |
| HTTP client, executor, connection pool | Changes only if that resource has an appropriate reconfiguration or recreation mechanism |

Spring Cloud Context describes refresh scope as a proxy with a lazily created and cached target. Refreshing the scope invalidates the old target so the next access creates a new target; it is not a patch across every object on the heap. The docs also note that placing `@RefreshScope` on a `@Configuration` class does not automatically put all beans from that class into this scope. [Refresh Scope in Spring Cloud Commons 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope)

A common mistake:

```java
public final class PartnerCaller {
    private final PartnerClient client;

    public PartnerCaller(PartnerProperties properties) {
        this.client = PartnerClient.create(properties.getTimeout());
    }
}
```

Even if `PartnerProperties` updates, `client` in the example remains the object created with the old timeout unless the client library or code actively replaces it. The `PartnerClient` class name here simply illustrates a consumer that captured a configuration value.

For active connections or running tasks, you must also decide when to close old resources, whether in-flight tasks may finish, and how to prevent consumers from holding stale references too long.

### Limitations to verify in Spring Cloud Context

Commons 4.3 documentation lists notable limitations: records using `@ConfigurationProperties` cannot be refreshed via the described mechanism; `HikariDataSource` belongs to the non-refreshable group; context refresh is unsupported for AOT/native images. [Refresh limitations in Commons 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html)

Do not turn these statements into a rule that “no Java record can ever be replaced.” They describe the framework's refresh mechanism under discussion. Code that manages snapshots itself can replace records in its own way, though that is a different design responsible for its own lifecycle, validation, and synchronization.

When a value is meaningful only at resource initialization, choosing a Pod rollout may be easier to control than building extra in-process reconfiguration logic.

## 6. Hands-on identification of the legacy mechanism on branch 3.3

The goal of this example is to observe a bean updating in-process without replacing the Pod. This is an **experiment for a deprecated mechanism**, not a recommended default configuration for new applications.

The example is scoped to a standard JVM, Java 17+, Fabric8, and a compatible dependency set pinned to Spring Cloud Kubernetes `3.3.3`. Do not reuse this exact dependency set to infer configuration for `5.0.5`; each branch must pair with its compatible Spring Boot and Spring Cloud versions.

### 6.1. Dependencies required for the experiment

In a project whose versions are managed by a compatible BOM, illustrative dependencies are:

```xml
<dependencies>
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
        <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bootstrap</artifactId>
    </dependency>
</dependencies>
```

This is a dependency snippet, not a complete POM. Confirm the actual artifact versions selected by the BOM; do not force a single artifact to `3.3.3` while related artifacts belong to another branch.

The experiment selects **bootstrap**, so do not also declare `spring.config.import: "kubernetes:"`.

### 6.2. Bootstrap configuration inside the application

```yaml
spring:
  application:
    name: reload-demo
  cloud:
    kubernetes:
      config:
        enabled: true
        name: reload-demo
        namespace: learning
      secrets:
        enabled: false
      reload:
        enabled: true
        mode: event
        strategy: refresh
        monitoring-config-maps: true
        monitoring-secrets: false
        namespaces:
          - learning

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Place detector control switches in stable deployment configuration. Do not alter the application's self-watching mechanism through the very ConfigMap being reloaded in the experiment.

The application runs in a Pod to satisfy Kubernetes platform conditions. Running the same configuration on a personal machine also requires API connectivity, namespace, identity, and matching auto-configuration conditions; you cannot merely flip `enabled` and assume the environment behaves like a cluster.

In this sample, refresh is triggered by the in-app detector, so there is no need to expose the HTTP `/actuator/refresh` endpoint for the detector to call itself. Actuator still serves to provide required components on the classpath. Using an external controller calling HTTP is a different architecture.

### 6.3. ConfigMap containing only experiment data

Namespace `learning` is assumed to exist already.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reload-demo
  namespace: learning
data:
  application.yaml: |
    demo:
      revision: r1
      message: Initial configuration
```

The experiment does not enable label-based reload filtering and does not deploy Configuration Watcher. Do not attach labels meant for an external Watcher just to test the internal detector.

Keeping `revision` alongside `message` in the same configuration payload helps observe which value set the application loaded. This is an application-defined revision, not Kubernetes' `resourceVersion` and not a token controlling watch behavior.

### 6.4. Refresh-scope bean and consumer reading through proxy

```java
package com.example.reload;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
@ConfigurationProperties(prefix = "demo")
public class DemoSettings {
    private String revision = "unconfigured";
    private String message = "Configuration source not yet read";

    public String getRevision() {
        return revision;
    }

    public void setRevision(String revision) {
        this.revision = revision;
    }

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public Snapshot snapshot() {
        return new Snapshot(revision, message);
    }

    public record Snapshot(String revision, String message) {
    }
}
```

The bean class is not declared `final` to remain compatible with scope proxying. The `Snapshot` record is only a return value, not a `@ConfigurationProperties` record requiring rebinding.

The consumer calls one method to retrieve the pair of values:

```java
package com.example.reload;

import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoController {
    private final DemoSettings settings;

    public DemoController(DemoSettings settings) {
        this.settings = settings;
    }

    @GetMapping("/demo/config")
    public Map<String, String> config() {
        DemoSettings.Snapshot snapshot = settings.snapshot();
        String pod = System.getenv().getOrDefault("POD_NAME", "local");

        return Map.of(
                "pod", pod,
                "revision", snapshot.revision(),
                "message", snapshot.message());
    }
}
```

Application entry point:

```java
package com.example.reload;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ReloadDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ReloadDemoApplication.class, args);
    }
}
```

The controller holds the `DemoSettings` proxy and fetches a snapshot when handling requests. It does not copy the message into its own field in the constructor. The `snapshot()` method bundles the pair into a single call to the target; this is not a cross-bean or cross-Pod update transaction.

### 6.5. Identity and permission to read ConfigMaps

The Role below covers only ConfigMaps in the lab namespace. It grants no Secret read permissions, no write permissions, and does not use `cluster-admin`.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: reload-demo
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: reload-demo-config-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: reload-demo-config-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: reload-demo
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: reload-demo-config-reader
```

This Role can read ConfigMaps in the `learning` namespace, not just a single name. Choose the lab namespace with that scope in mind. If the client or detector performs namespace-wide list/watch calls, do not add `resourceNames` and assume every list/watch call will automatically be compatible; verify how requests are constructed.

A minimal Deployment to observe multiple instances:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reload-demo
  namespace: learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: reload-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: reload-demo
    spec:
      serviceAccountName: reload-demo
      containers:
        - name: reload-demo
          image: registry.example.com/reload-demo:legacy-lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
```

The image is an illustrative placeholder to replace with the image containing the application and bootstrap config above. The sample does not configure complete probes, resource limits, or endpoint protection for a production environment. The message content here is non-sensitive; do not create similar endpoints returning real Secrets or the entire `Environment`.

### 6.6. Observing updates on each Pod

The commands below are for the lab environment, not pre-executed results:

```shell
kubectl -n learning get pods -l app.kubernetes.io/name=reload-demo
kubectl -n learning get configmap reload-demo
```

First call `/demo/config` on each Pod and record revision `r1`, Pod UID, and restart count. You can port-forward to each Pod individually to avoid a Service or LoadBalancer hiding which instance is being observed:

```shell
kubectl -n learning port-forward pod/<pod-a-name> 18081:8080
```

From another terminal:

```shell
curl http://localhost:18081/demo/config
```

Then edit the ConfigMap manifest to keep all keys intact while changing the contents to:

```yaml
data:
  application.yaml: |
    demo:
      revision: r2
      message: Updated in process
```

Apply the edited manifest using your lab workflow, wait for the detector to process it, and call each Pod again. Expected results for the `refresh` strategy are:

| Observation | Expectation |
| --- | --- |
| ConfigMap | Contains `r2` and the new message |
| Pod A endpoint | Returns revision `r2` |
| Pod B endpoint | Returns revision `r2` after that instance updates |
| Pod UID | Unchanged by this refresh |
| Container restart count | Did not increase due to this refresh |

Do not call through a Service a few times and conclude every Pod has updated. Instance selection can route consecutive requests to the same Pod.

If the endpoint still returns `unconfigured`, check the startup source-loading path first. Do not keep tweaking the detector while the application cannot yet read the initial ConfigMap.

## 7. Refresh is not a system-wide configuration transaction

Suppose there are two related properties:

```yaml
payment:
  base-url: https://partner-v2.example.com
  api-version: v2
```

If a consumer reads individual values at different moments while a refresh is occurring, or values live in two beans with different lifecycles, an unwanted combination can arise. Some rebind paths also update existing objects incrementally.

`ConfigurationPropertiesRebinder` is responsible for rebinding relevant configuration beans upon receiving environment changes; do not infer atomicity across all consumers from the word “rebind.” [ConfigurationPropertiesRebinder v4.3.3 source](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-context/src/main/java/org/springframework/cloud/context/properties/ConfigurationPropertiesRebinder.java)

For property groups that belong together, consider:

- Keeping the property group as a contract with an explicit revision.
- Validating full compatibility of the value set before use.
- Reading a single snapshot for the entire operation requiring consistency.
- Transitioning resources under a managed lifecycle rather than closing old clients while requests still use them.
- Accepting and explicitly designing for windows where Pods run different revisions, or choosing a different release strategy.

Refresh scope manages target destruction and re-initialization according to bean definitions; lifecycle callbacks remain meaningful. That helps organize certain in-process changes, but it does not create a transaction with partner services or databases. [Target lifecycle in RefreshScope v4.3.3](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java)

Do not assume failed validation leaves all old state intact. Depending on the rebind or recreation path, errors may appear when handling the event or on the next bean invocation. If retaining the last valid version is required, build corresponding validation, snapshot publication, and recovery logic.

Key deletion must also be tested separately. Never use “delete key and refresh” as a guaranteed reset to defaults; Spring Cloud Context docs note limitations around removing properties during refresh. [Notes on removing config on refresh](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope)

## 8. Migrating to Configuration Watcher or rollout

Deprecation is a reason to plan an evaluation of alternatives. It does not require ripping out a working mechanism hastily before verifying the new update path.

### Configuration Watcher moves detection, not bean limitations

Reference flow:

```mermaid
flowchart LR
    K["Kubernetes configuration source"] --> W["Configuration Watcher"]
    W --> S["HTTP refresh or signal via Bus"]
    S --> P1["App A: re-read and refresh"]
    S --> P2["App B: re-read and refresh"]
```

Branch 3.3 Watcher docs describe the controller triggering refresh via HTTP or Spring Cloud Bus. For file-mounted sources, the docs also describe a refresh delay to account for volume update latency. [Configuration Watcher branch 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Moving detection outside does not magically make `@Value` in arbitrary singletons, connection pools, or configuration records refreshable. Consumer evaluation stays the same.

Do not copy the legacy app's `spring.cloud.kubernetes.reload.enabled` configuration verbatim onto the controller and assume migration is done. You must match the configuration, source-selection labels, target-app resolution, and notification protocol of your exact Watcher version.

In a migration plan:

1. Confirm the configuration sources and revisions each instance currently uses.
2. Choose HTTP or messaging and design corresponding identities and access controls.
3. Set up the controller, watch scope, and notification route to the application.
4. Test in a small scope with non-sensitive values.
5. Disable the internal detector once detection ownership moves to the new mechanism.
6. Monitor actual adoption per instance and retain a recovery plan.

Avoid letting both the old detector and the Watcher trigger refreshes unintentionally. Two streams can generate duplicate notifications, obscure diagnostics, or recreate resources multiple times.

### Rollout fits startup-read configuration

When you need to change environment variables, swap hard-to-refresh resources, run native images, or obtain a clean initialization cycle, choose versioned configuration and rollout.

A common deployment pattern is creating a new ConfigMap, updating the reference in the Pod template, and watching new Pods pass readiness. Editing a ConfigMap with an unchanged name does not make a Deployment create a rollout.

Rollouts must account for startup, cache warm-up, readiness, and the window where old and new Pods coexist. Nor does this guarantee cluster-wide simultaneous revision switching, though it cleanly ties a configuration set to new Pod lifecycles.

`DiscoveryClient` and Spring Cloud LoadBalancer can affect how instances are discovered or selected when calling services; they do not replace configuration update mechanisms. When diagnosing, inspect individual Pods directly before drawing conclusions from behavior observed through discovery or load balancing.

## 9. RBAC, endpoints, and health status matching the architecture

| Approach | Principal needing permission to observe Kubernetes sources | Points to protect or monitor |
| --- | --- | --- |
| Internal detector via API | Each application running a detector | Read/list/watch scope, detector error handling, and API connectivity |
| Watcher + app reading config via API | Controller and application, per their separate roles | Controller permissions, loader permissions, refresh caller identity |
| Watcher + app reading mounted files | Controller; app may need no API permissions just to read files | File update timing and refresh route |
| Rollout with file mounts or env vars | Deployment permissions belong to the workload manager | New Pods receive right source, readiness, and rollout progress |

Never grant write or delete permissions on Secrets merely because an application needs to detect changes. Do not treat built-in role names as a guarantee of least privilege; required permissions depend on resource types and actual client requests.

If using HTTP refresh, expose only the necessary endpoint and protect it with appropriate identity and access policies. Exposing `/actuator/refresh` to public networks is not a requirement of the refresh feature.

When an update fails, distinguish:

- Process hung or unresponsive: evaluate the liveness signal.
- Process running yet new config or resources unusable: evaluate serving capability and readiness.
- Detector lost connectivity while consumers still hold a valid config set: monitor sync status and staleness policy rather than restarting every Pod by default.

If a context or container restarts, background tasks must shut down cleanly per lifecycle rules. A crash/restart loop caused by bad configuration can take down availability faster than a detected and controlled refresh error.

## 10. Diagnosing along the chain, not by a single property

| Symptom | Verification step |
| --- | --- |
| ConfigMap changed, yet no detector logs | Right version, starter, runtime platform, namespace, auto-configuration conditions, and RBAC? |
| Event fired, yet Environment stays old | Did the loader re-read the right source, is a higher-precedence source overriding, or is the file stale? |
| Environment is new, yet endpoint stays old | Is the bean refreshable, or does the consumer hold a copy or pre-built client? |
| Only some Pods changed | Per-instance detector or notification route, API connectivity, and apply errors on that Pod |
| New revision appears, yet requests fail | Validation, compatibility of the property group, and new resource lifecycle |
| Restart count increases | Was `shutdown` used, did the process crash, did probes fail, or did another change occur simultaneously? |
| Reload stops working after upgrade | Actual dependencies, condition classes, bootstrap/Config Data path, and client changes |
| Native image does not refresh | Check Spring Cloud Context AOT/native limits and pick an appropriate update mechanism |

A minimal observation record should capture: Pod, timestamp, expected revision, active revision, detection method, apply result, and error cause if any. Never log full Secrets or dump the entire `Environment` as a way to confirm updates.

Test edge cases separately: valid value change, wrong type, deleted key, API disconnect, permission error, and one Pod missing an update. These are behaviors of the update mechanism you need to understand before putting it into a release workflow.

## 11. Making decisions for a concrete system

When taking over an application that uses internal reload, write down a short summary covering:

| Item | Content to lock down |
| --- | --- |
| Version stack | Boot, release train, Kubernetes client, Context, and actual reload artifact |
| Feature status | Deprecated, which tag still includes it, whether activation conditions are met |
| Config source | API, file mount, or env vars; bootstrap or Config Data |
| Consumers | Which beans are refreshable, which resources need recreation or rollout |
| Permission scope | Who reads ConfigMaps/Secrets, who sends signals, and who deploys |
| Adoption evidence | How to verify the active revision of each individual instance |
| Recovery | What to do if refresh fails or only a subset of instances update |

You can temporarily retain the legacy mechanism in an already-verified system while planning its replacement. For new designs, evaluate Configuration Watcher if refresh is needed, or rollout if applying configuration belongs to application startup.

Final decisions must rest on pinned versions and consumer lifecycles: knowing a property still appears in documentation is not enough; you must trace the detection, reloading, and application paths that actually execute in that application.
