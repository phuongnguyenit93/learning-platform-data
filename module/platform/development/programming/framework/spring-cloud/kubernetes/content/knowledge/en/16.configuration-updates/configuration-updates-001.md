# Distinguishing Resource Updates from Running Bean Updates

## 1. Two changes can happen at two different times

You update a ConfigMap from the message “alpha” to “beta”, the apply command succeeds, yet the application still returns “alpha”. That alone is not enough to conclude that Kubernetes or Spring is broken: the operation you just performed only confirms that the resource has been updated. The application may not have received the new data yet, may not have reloaded its configuration source, or may still be using an object that captured the value at startup.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Configuration Updates** chapter and focuses on that boundary. The goal is to identify where the data currently resides and which component must act next, before choosing between ConfigMap, Secret, Configuration Watcher, or a rollout.

After this lesson, you should be able to explain three scenarios:

- The API server has stored the new ConfigMap, but the bean still uses the old value.
- The Environment already has the new value, but the business client still retains the previous configuration.
- One Pod has applied the new configuration, while other replicas have not.

The hands-on example uses a JVM application, Java 17, Spring Boot 3.5.x, and Spring Cloud 2025.0.x. This is an illustrative version set, not a recommendation to always use the latest version. The 2025.0 release train aligns Spring Cloud Commons 4.3 and Spring Cloud Kubernetes 3.3; select compatible patch versions via the project BOM. See [Spring Cloud 2025.0 reference](https://docs.spring.io/spring-cloud-release/reference/2025.0/index.html).

The source code, manifests, and results in this lesson are instructions and expected hands-on outcomes; they are not reports of an actual build or run on a cluster.

## 2. Tracking configuration across six states

Instead of asking broadly “has the configuration changed?”, name the exact state you need to verify:

| State | Example | Appropriate evidence |
| --- | --- | --- |
| 1. Resource in Kubernetes | ConfigMap has message = beta | Read the exact namespace, name, and data of the resource |
| 2. Data readable by the application | Mounted file has beta; or API client has read the new version | Re-read the exact file or check the API retrieval result |
| 3. Effective value in Spring Environment | Key demo.message resolves to beta | Read the non-sensitive key via a controlled diagnostic endpoint |
| 4. Configuration object / bean | Bean has bound beta or a new target was created | Read getter, configuration version, target identifier |
| 5. Executing consumer | HTTP client actually sends requests to the new destination | A controlled business request and corresponding telemetry |
| 6. All replicas converged | Every serving Pod uses version v2 | Compare results per individual Pod |

```mermaid
flowchart TD
    A[ConfigMap or Secret is modified] --> B[API server stores the resource]
    B --> C{Path delivering data to the app}
    C -->|Volume| D[Kubelet updates files after a delay]
    C -->|API| E[App or integration component re-reads]
    C -->|Environment variables| F[Current process values remain unchanged]
    D --> G[Reload configuration source when triggered]
    E --> G
    G --> H[Environment holds effective value]
    H --> I[Rebind bean or recreate appropriate target]
    I --> J[Consumer uses new configuration]
    F --> K[Start a new process to receive new env]
    J --> L[Verify each replica]
    K --> L
```

The arrows represent steps that require an execution mechanism; not every path is wired up out of the box. For example, an application that reads a file directly on every request can use the new content without going through `Environment`. Conversely, reading `Environment` on every request will not help if the `PropertySource` still holds old data.

A single write to a resource does not create an end-to-end transaction across the API server, filesystem, `ApplicationContext`, and replicas. Therefore, evidence at an earlier state does not substitute for evidence at a later state.

## 3. The configuration delivery path determines what can change automatically

### 3.1. ConfigMap via env, volume, and API

| Consumption method | After modifying ConfigMap | Remaining work to address |
| --- | --- | --- |
| env or envFrom | Environment variables of the running container keep the values received at startup | Create a new process/container through the deployment workflow |
| Full-directory volume mount | Content is projected into the volume after a delay | The application must re-read and apply the data |
| Volume mount via subPath | Does not automatically receive ConfigMap updates in that mount | Change the mount method or redeploy |
| Reading via Kubernetes API | Depends on the next read, cache, or client watch mechanism | Load into Spring and update consumers if needed |
| Only declaring the resource name in manifests/docs | Does not create a read path inside the application | Configure the proper consumption mechanism first |

Kubernetes documents that regular volume mounts are updated via eventual consistency, whereas `env` and `subPath` have the limitations noted above. Do not pick a fixed wait time and treat it as a guarantee across all clusters. See [ConfigMaps: volume and environment variable updates](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

For example, suppose the application reads a file once in a constructor: even if the file on disk has changed, the already-assigned Java field retains its initial value. To change it, you must design a re-read mechanism or replace the object using that field.

### 3.2. Secrets add credential lifecycle concerns

Regular Secret mounts are also updated via eventual consistency; Secret mounts using `subPath` do not receive automatic updates. See [Secrets: using Secrets as files](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

However, “the new token file is present” is different from “the client has authenticated with the new token.” A client may have already built an authorization header, TLS context, or connection pool from the old credential. A rotation workflow must define how to create new clients, handle in-flight connections, and determine when to revoke the previous credential.

This hands-on lab uses only a ConfigMap with non-sensitive data. Do not apply the pattern of returning file contents from the demo endpoint to a Secret.

### 3.3. Precedence order can mask changes

Spring resolves the effective value from multiple `PropertySource`s. With standard Config Data, environment variables and command-line arguments can override values in files. See [Spring Boot: configuration source order](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config).

For instance, a file may already contain `demo.message = beta`, but the process was started with the argument `--demo.message=forced`. Reloading the file will not cause the effective key to switch to `beta`. When diagnosing, you need to know both the **value** and the **winning source**, not just inspect the edited manifest.

## 4. Running beans have their own lifecycle

### 4.1. Source reload, rebind, and bean recreation are three distinct operations

- **Reloading the configuration source:** reading the new data and updating the relevant `PropertySource`s.
- **Rebinding:** binding the effective data into configuration objects managed by the corresponding mechanism.
- **Recreating the target/bean:** re-running object initialization so constructor parameters or client settings are applied anew.

In Spring Cloud Context, `ContextRefresher` updates the `Environment`, publishes an `EnvironmentChangeEvent`, and then refreshes the refresh scope. This is a concrete sequence of operations inside the application, not a direct side effect of editing a ConfigMap. See [ContextRefresher 4.3.3](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java).

| How the bean uses configuration | Once the source has been reloaded |
| --- | --- |
| Reads Environment on demand | Can read the new effective value; does not detect file changes on its own |
| Singleton receiving a string via @Value at creation | The captured string usually remains unchanged if the bean is not recreated |
| Mutable JavaBean with @ConfigurationProperties | Can be rebound when Spring Cloud Context handles the appropriate event |
| Bean with @RefreshScope | The old target is invalidated; the next call through the proxy can create a new target |
| Client holding a copy of timeout/token | Must check the update path of the client itself, even if properties beans changed |

`ConfigurationPropertiesRebinder` listens for `EnvironmentChangeEvent` and rebinds tracked beans. Adding `@ConfigurationProperties` only describes binding; it does not register a ConfigMap watcher. See [ConfigurationPropertiesRebinder 4.3.3](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-context/src/main/java/org/springframework/cloud/context/properties/ConfigurationPropertiesRebinder.java).

### 4.2. Holding a proxy differs from holding a copy of a value

With `@RefreshScope`, consumers typically hold a stable proxy; the underlying target can be recreated. If the consumer invokes the proxy on every operation, it gets a chance to use the new target. If the consumer copies the result into its own field and only uses that field, the copy does not update on its own.

`RefreshScope` invalidates targets in the scope and reapplies initialization on the next access. Do not use the proxy's identity to prove the target changed; you can record a UUID in the target's constructor to observe it. See [RefreshScope 4.3.3](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

### 4.3. Limitations to identify upfront

Spring Cloud Commons 4.3 explicitly notes that Java records annotated with `@ConfigurationProperties` are not refreshed; `HikariDataSource` belongs by default to the group that cannot be refreshed; and context refresh is also unsupported for Spring AOT/native images. Do not extrapolate from a simple JavaBean that every infrastructure bean can be updated safely. See [Spring Cloud Context 4.3: Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

The exercise below uses a mutable JavaBean for binding and a simple message bean for refresh scope. It does not promise hot updates for arbitrary datasources, HTTP clients, or stateful connection resources.

## 5. Hands-on: same ConfigMap, multiple states within the same Pod

### 5.1. Preparing a minimal application

Create a Spring Boot 3.5.x, Java 17 project using the compatible Spring Cloud BOM 2025.0.x. Add the following dependencies to the POM's dependencies section; do not assign individual versions manually to each Spring Cloud artifact:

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
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter</artifactId>
</dependency>
```

The experiment uses kubelet to mount files, Spring Boot to load the file, and Spring Cloud Context for manual refresh. Because the application does not read the Kubernetes API, this step does not need the DiscoveryClient, LoadBalancer, or Kubernetes Config starters. That allows testing each boundary in isolation.

Place `application.yml` in the application's resources:

```yaml
spring:
  application:
    name: runtime-demo

management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
  endpoint:
    health:
      probes:
        enabled: true
```

The imported file path will be passed via an environment variable in the Deployment. Do not put `demo.message` or `demo.config-version` into the JAR so fallbacks cannot mask lab errors.

### 5.2. Mutable configuration bean

File `DemoProperties.java`:

```java
package example.runtime;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "demo")
public class DemoProperties {
    @NotBlank
    private String message;

    @NotBlank
    private String configVersion;

    public String getMessage() {
        return message;
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public String getConfigVersion() {
        return configVersion;
    }

    public void setConfigVersion(String configVersion) {
        this.configVersion = configVersion;
    }
}
```

These are two independent fields to observe binding. They do not yet form an immutable snapshot with atomic guarantees for concurrent business threads.

### 5.3. Two beans receiving the same configuration with different lifecycles

File `DemoApplication.java`:

```java
package example.runtime;

import java.util.Map;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableConfigurationProperties(DemoProperties.class)
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }

    @Bean
    public SnapshotMessage snapshotMessage(
            @Value("${demo.message}") String message) {
        return new SnapshotMessage(message, UUID.randomUUID().toString());
    }

    @Bean
    @RefreshScope
    public RefreshableMessage refreshableMessage(
            @Value("${demo.message}") String message,
            @Value("${demo.config-version}") String configVersion) {
        return new RefreshableMessage(message, configVersion);
    }

    public record SnapshotMessage(String message, String instanceId) {
    }

    public static class RefreshableMessage {
        private final String message;
        private final String configVersion;
        private final String instanceId = UUID.randomUUID().toString();

        public RefreshableMessage(String message, String configVersion) {
            this.message = message;
            this.configVersion = configVersion;
        }

        public Map<String, String> view() {
            return Map.of(
                "message", message,
                "configVersion", configVersion,
                "instanceId", instanceId
            );
        }
    }
}
```

`SnapshotMessage` is a DTO that receives a value once, not a record annotated with `@ConfigurationProperties`. `RefreshableMessage` is a class that can be proxied, and the annotation is placed directly on the bean factory method that needs refreshing.

### 5.4. Data comparison endpoint

File `StateController.java`:

```java
package example.runtime;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

import example.runtime.DemoApplication.RefreshableMessage;
import example.runtime.DemoApplication.SnapshotMessage;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class StateController {
    private final Environment environment;
    private final DemoProperties properties;
    private final SnapshotMessage snapshot;
    private final RefreshableMessage refreshable;

    public StateController(
            Environment environment,
            DemoProperties properties,
            SnapshotMessage snapshot,
            RefreshableMessage refreshable) {
        this.environment = environment;
        this.properties = properties;
        this.snapshot = snapshot;
        this.refreshable = refreshable;
    }

    @GetMapping("/demo/state")
    public Map<String, Object> state() throws IOException {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("pod", System.getenv("POD_NAME"));
        result.put("podUid", System.getenv("POD_UID"));
        result.put("processStartedAt",
            ManagementFactory.getRuntimeMXBean().getStartTime());
        result.put("envMessage", System.getenv("ENV_MESSAGE"));
        result.put("fileContents",
            Files.readString(Path.of("/etc/demo-config/application.properties")));
        result.put("environmentMessage",
            environment.getRequiredProperty("demo.message"));
        result.put("bound", Map.of(
            "message", properties.getMessage(),
            "configVersion", properties.getConfigVersion()
        ));
        result.put("snapshot", snapshot);
        result.put("refreshable", refreshable.view());
        return result;
    }
}
```

Each request opens and re-reads the file path, then queries the different objects. This endpoint only serves to compare non-sensitive data in the lab; the fields are not captured in a single transaction if a refresh occurs concurrently.

Spring Cloud provides `ConfigDataContextRefresher` to reprocess Config Data during a refresh, instead of turning every `Environment` lookup into a file read. See [ConfigDataContextRefresher 4.3.3](https://github.com/spring-cloud/spring-cloud-commons/blob/v4.3.3/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ConfigDataContextRefresher.java).

### 5.5. Deployment receiving the same resource through two paths

Build the application into an image exposing HTTP port 8080 and push it to a registry accessible by your cluster. Replace `YOUR_REGISTRY/runtime-demo:lab1` with the actual image before using the manifest.

Save the lab manifest as `runtime-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-update-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: runtime-demo
  namespace: config-update-lab
data:
  env-message: alpha
  application.properties: |
    demo.message=alpha
    demo.config-version=v1
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: runtime-demo
  namespace: config-update-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: runtime-demo
  namespace: config-update-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: runtime-demo
  template:
    metadata:
      labels:
        app: runtime-demo
    spec:
      serviceAccountName: runtime-demo
      containers:
        - name: app
          image: YOUR_REGISTRY/runtime-demo:lab1
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/demo-config/application.properties"
            - name: ENV_MESSAGE
              valueFrom:
                configMapKeyRef:
                  name: runtime-demo
                  key: env-message
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          volumeMounts:
            - name: configuration
              mountPath: /etc/demo-config
              readOnly: true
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
      volumes:
        - name: configuration
          configMap:
            name: runtime-demo
---
apiVersion: v1
kind: Service
metadata:
  name: runtime-demo
  namespace: config-update-lab
spec:
  selector:
    app: runtime-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
```

`ENV_MESSAGE` is intentionally not mapped to `demo.message` so the environment variable serves strictly as a control reference without overriding the key under test. The volume mounts the entire directory and does not use `subPath`.

The file import omits the `optional:` prefix so a missing file is not silently ignored. See [Spring Boot: importing additional data and optional locations](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.importing).

Do not deploy Configuration Watcher in the baseline. That keeps automatic file updates separate from a component automatically calling refresh. The lab uses a dedicated namespace and accesses management operations via port-forward. When applying to a real system, the refresh endpoint requires proper authentication and access restrictions.

## 6. Observing before and after the update

### 6.1. Recording the baseline of a specific Pod

Apply the manifest using a lab account that has permission to deploy to the cluster:

```powershell
kubectl apply -f ./runtime-demo.yaml
kubectl -n config-update-lab rollout status deployment/runtime-demo --timeout=120s
kubectl -n config-update-lab get pods -l app=runtime-demo -o wide
```

Pick one Pod name from the output. In a separate PowerShell window, run port-forward and keep that window active:

```powershell
$podName = 'REPLACE-WITH-ACTUAL-POD-NAME'
kubectl -n config-update-lab port-forward pod/$podName 18080:8080
```

In another window, fetch the state:

```powershell
$baseline = Invoke-RestMethod -Uri 'http://localhost:18080/demo/state'
$baseline | ConvertTo-Json -Depth 6
kubectl -n config-update-lab get configmap runtime-demo -o yaml
```

The initial expectation is `alpha` everywhere and `v1` for `configVersion`. Save `podUid`, `processStartedAt`, `snapshot.instanceId`, and `refreshable.instanceId` to distinguish target replacement from process replacement.

### 6.2. Updating only the resource without calling refresh

Edit the exact ConfigMap:

```powershell
kubectl -n config-update-lab edit configmap/runtime-demo
```

Replace the `data` section while keeping the rest of the resource intact:

```yaml
data:
  env-message: beta
  application.properties: |
    demo.message=beta
    demo.config-version=v2
```

Read the resource back, then call the endpoint repeatedly to observe propagation to the volume:

```powershell
kubectl -n config-update-lab get configmap runtime-demo -o yaml
$observed = Invoke-RestMethod -Uri 'http://localhost:18080/demo/state'
$observed | ConvertTo-Json -Depth 6
```

Proceed to the next step only once `fileContents` on **this exact Pod** shows `beta` and `v2`. If not yet visible, re-check the Pod, volume source, and mount method; do not use a single `sleep` as proof that the file has definitely changed.

When the file has updated but refresh has not been called yet, expect:

| Observation on the selected Pod | Expected result |
| --- | --- |
| ConfigMap data | beta / v2 |
| fileContents | beta / v2 |
| envMessage | alpha |
| environmentMessage | alpha |
| bound.message, bound.configVersion | alpha / v1 |
| snapshot.message | alpha |
| refreshable.message | alpha |
| podUid, processStartedAt | Unchanged |

This is direct evidence that **updating a resource and file does not mean updating the beans**. If the table does not match, first look for factors outside the baseline such as a running watcher, an override source, or a process restart.

Modifying a ConfigMap's `data` does not change the Deployment's Pod template. Kubernetes triggers a Deployment rollout only when the Pod template changes. See [Deployments: Updating a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

### 6.3. Calling refresh on a single instance

After confirming the new file, invoke:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://localhost:18080/actuator/refresh' -ContentType 'application/json' -Body '{}'
$afterRefresh = Invoke-RestMethod -Uri 'http://localhost:18080/demo/state'
$afterRefresh | ConvertTo-Json -Depth 6
```

With valid data and the dependencies listed above, expect:

| Observation | After refresh and verification request |
| --- | --- |
| environmentMessage | beta |
| bound.message, bound.configVersion | beta / v2 |
| snapshot.message | Still alpha |
| snapshot.instanceId | Unchanged |
| refreshable.message, refreshable.configVersion | beta / v2 |
| refreshable.instanceId | Different from baseline |
| envMessage | Still alpha |
| podUid, processStartedAt | Unchanged |

The demo endpoint calls `view()` through the proxy, so this is also the access that lets you observe the post-refresh target. Do not just look at the list of keys returned by actuator and conclude that every consumer has updated.

`snapshot` staying `alpha` is by design: that bean is a singleton that received the string at creation time and is not placed in refresh scope. Refresh also does not rewrite environment variables of the current JVM.

### 6.4. Checking the remaining replica

Open a port-forward to the second Pod on a different local port, such as `18081`, then call `/demo/state` on that port. Check the `pod` field to be sure you are observing a different instance.

Without an auto-refresh component and if the second Pod has not restarted, its file may already be `beta` while its `Environment` and beans remain `alpha`. The POST sent through the first port-forward affects only the first instance.

When investigating convergence, calling through a Service or LoadBalancer without recording the instance may show alternating `alpha` and `beta` responses without telling you which replica has not updated.

### 6.5. Comparing with a rollout

To create new processes and reload configuration at startup:

```powershell
kubectl -n config-update-lab rollout restart deployment/runtime-demo
kubectl -n config-update-lab rollout status deployment/runtime-demo --timeout=120s
kubectl -n config-update-lab get pods -l app=runtime-demo -o wide
```

Old port-forwards may terminate as old Pods are replaced. Select the new Pods, recreate port-forwards, and inspect each Pod.

With the current ConfigMap, expect `envMessage`, `snapshot`, and all beans to use `beta`, and `configVersion` to be `v2`. Pod UID and process start time also change. This is startup configuration loading in a new process, distinct from refreshing beans inside a running process.

## 7. Putting Spring Cloud Kubernetes in its proper place

### 7.1. Reading via API is a different option from mounting files

If you choose to read ConfigMaps using Spring Cloud Kubernetes 3.3, add the Config starter matching a Kubernetes client family, for example `spring-cloud-starter-kubernetes-fabric8-config`. Config Data import uses `kubernetes:`, specifying the name and namespace of the source to read.

This is a **different deployment variant**: it replaces the file import in the baseline and requires ServiceAccount/RBAC setup for the API client. Do not copy these configurations in and still assume the original experiment has only one source. Spring Cloud Kubernetes also requires choosing one of the two paths—Config Data or bootstrap—without mixing both. See [Kubernetes PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

API import solves the **reading configuration** step. It does not prove that the application is watching for changes, refreshing the right beans, or applying values to business clients. Re-verify the states in Section 2 whenever you change how data is supplied.

### 7.2. Configuration Watcher is the component that triggers updates

Configuration Watcher 3.3 is a separate controller. It selects sources by the label `spring.cloud.kubernetes.config` or `spring.cloud.kubernetes.secret` set to `"true"`. Over HTTP, the watcher uses `DiscoveryClient` to find instances and POSTs to actuator refresh; there is also a Spring Cloud Bus option. Mounted sources must account for file update latency via a refresh delay. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

From the chain of states in this lesson, you can deduce: an event arriving earlier than the new file can cause the refresh pass to still read old data. Therefore, you must verify the applied version rather than merely noting that the watcher sent an event. A fixed delay value is an operational parameter to measure, not a shared transaction between kubelet and Spring.

`DiscoveryClient` in the watcher serves to locate instances that should receive notifications. Spring Cloud LoadBalancer serves to distribute calls across instances; adding it does not turn a ConfigMap into a watched and automatically applied configuration source.

### 7.3. Do not confuse with the legacy PropertySource Reload

Examples using `spring.cloud.kubernetes.reload.enabled` and strategies `refresh`, `restart_context`, and `shutdown` belong to the legacy PropertySource Reload mechanism, deprecated since the 2020.0 release. It is not a mandatory global switch for Configuration Watcher. See [PropertySource Reload 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

When reading documentation, identify which component is actually running: an in-app listener, a separate watcher controller, Spring Cloud Bus, or a rollout orchestrator. Sharing the word “refresh” does not mean the same change-detection and distribution path.

### 7.4. Granting permissions based on the component that actually reads the API

| Component | Permission question to answer |
| --- | --- |
| App receiving only files/env in the baseline | Does the container actually need an API access token? |
| App reading ConfigMaps via the Kubernetes API | Which ServiceAccount reads, in which namespace, and does it need `get` or also `list`/`watch`? |
| Watcher observing config and discovering instances | Does it have permissions for the watched sources and the discovery resources the client uses? |
| Component watching Secrets | Is there a business reason to read Secrets, and is the scope tightly bounded? |
| Operator/pipeline running rollouts | Does it have Deployment permissions appropriate to the task? |

RBAC distinguishes resources, verbs, and namespace scope; having read permission does not imply having watch permission. Before granting permissions, verify how the client actually accesses resources; do not copy a broad example Role and assign it by default to every application. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

A diagnostic command for an API-reading identity, if the operator has impersonation permissions:

```powershell
kubectl auth can-i get configmaps -n config-update-lab --as=system:serviceaccount:config-update-lab:runtime-demo
kubectl auth can-i watch configmaps -n config-update-lab --as=system:serviceaccount:config-update-lab:runtime-demo
```

The baseline creates no RoleBinding for the `runtime-demo` ServiceAccount and mounts no token into the application. Expanding permissions is unnecessary merely for mounted files to update.

## 8. Choosing refresh vs. redeployment by behavioral contract

| Need | Typically easier-to-control approach | Condition to verify |
| --- | --- | --- |
| Changing a message, threshold, or flag designed to be dynamic | Refresh the appropriate object | Source reloaded, types valid, consumer uses new value |
| Changing a client with a connection lifecycle | Dedicated client-replacement mechanism or rollout | Clean open/close of resources, handling in-flight requests |
| Changing process env | Start a new process via the deployment workflow | New container receives the right env |
| Changing startup config, native image, or non-refreshable beans | Rollout | Startup validation, readiness, and rollback capability |
| Releasing config coupled to an application version | Versioned configuration resource tied to the release | Reference control and per-Pod verification |

This is a design choice, not a promise that every setting in a given row can be hot-reloaded. A seemingly small timeout change may still require creating a new client if the library accepts timeouts only at initialization.

Distinguish lifecycle events:

- Refresh scope replaces targets inside the same `ApplicationContext`.
- Restarting `ApplicationContext` recreates the context inside the process, depending on supporting mechanisms; it is not the same as creating a new Pod.
- Container restart creates a new process, though potentially still within the same Pod.
- Deployment rollout replaces Pods according to the Pod template and deployment strategy.

To roll back a release, you must manage both the application and the configuration data. A Deployment rollback only restores the corresponding Pod template; it does not automatically revert the contents of a mutable ConfigMap that keeps the same name. You can design versioned ConfigMap names and update the reference in the Pod template to make that relationship explicit. See [Deployments: Rolling Back](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

## 9. Valid values and Pod health are separate checks

### 9.1. Refresh does not automatically provide a “last known good value”

In the lab, supplying a blank `message` violates `@NotBlank`. With dynamic updates, do not assume the framework automatically rolls back the entire `Environment`, every bean, and every client to their previous state when one step fails.

An application policy with strict requirements may need a custom workflow:

```text
Read candidate configuration set
    -> bind into a new object
    -> validate types, constraints, and relationships
    -> prepare dependent resources
    -> publish valid snapshot to consumers
    -> reclaim old resources according to request lifecycle
```

This is a recommended design, not a description of built-in atomicity in actuator refresh. Without such a workflow, clearly define how errors are reported, the blast radius, and recovery via redeployment.

Deleting a key also needs separate testing with your framework version and bean types. Do not treat “remove from ConfigMap and refresh” as guaranteed to reset every field to its default. Commons 4.3 documentation notes limitations when removing values during a refresh. See [Refresh Scope: notes on removing properties](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

### 9.2. There is no cluster-wide configuration transaction

Two replicas can apply `v2` at different times. Even within one process, reading two mutable getters during an update does not automatically become an atomic snapshot read.

For related properties such as endpoint and credential, define a versioned bundle and require consumers to use a consistent bundle. Store `desiredVersion` and `appliedVersion` if you need to track convergence; do not log tokens or passwords to prove rotation.

A verification request should record the Pod, image/release, `appliedVersion`, and key behavior. If testing only through a load balancer, ensure you have a way to trace which instance served that request.

### 9.3. Probes check conditions published by the application

Readiness decides whether a Pod is ready to receive traffic; liveness handles container states requiring a restart; startup probes support the startup phase. Probes do not automatically reload ConfigMaps or rebind beans. See [Kubernetes: liveness, readiness, and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

If the business requirement is “receive traffic only when an accepted configuration version is applied,” the application must expose that condition via readiness or an appropriate orchestration mechanism. A default probe returning UP does not prove the new credential works or that all replicas have received `v2`.

Do not use misconfiguration as a default reason for liveness to repeatedly kill the process. The decision to stop accepting traffic, keep the old configuration, or redeploy must come from the operational contract.

## 10. Diagnosing by break point in the update chain

| Symptom | Next point to check |
| --- | --- |
| Apply succeeds, yet app returns old value | Right resource/namespace? Does the app consume via env, file, or API? |
| API server has new value, yet file has not changed | Volume name, Pod being observed, subPath, propagation mechanism, and delay |
| File is new, yet Environment is old | Has Config Data reload actually run, or was only the file replaced? |
| Environment is new, yet properties bean is old | Binding style, rebind mechanism, events, and validation errors |
| Properties are new, yet client is old | Did the client capture values at creation? Is it behind a proxy or client-replacement mechanism? |
| Refresh returns an error | Logs of the exact instance; source read, binding, or initialization errors; and post-error state |
| One replica is new, another is old | Event distribution path, target instances, applied version per Pod |
| Pod is Running/Ready, yet behavior is wrong | Do probe conditions cover the business requirement you need to prove? |

In the hands-on lab, the key evidence is the pair of observations: **the file is already `beta` while beans are still `alpha`**, and then **the `Environment` and refreshable target switch to `beta` while the singleton snapshot remains `alpha`**. Compare next with a rollout to see a new process receive both updated env and startup configuration.

When designing for a real system, document who detects changes, who re-reads the source, which objects get updated, when consumers apply them, and how you verify that all replicas have converged. Add Spring Cloud Kubernetes features only when they fulfill a specific step in that chain.
