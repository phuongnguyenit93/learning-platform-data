# Updating Configuration via Refresh vs. Rolling Restart

In this **Comprehensive Hands-On Project** for **SPRING_CLOUD_KUBERNETES**, you will build a two-replica application, modify a ConfigMap, and apply the same kind of configuration change in two ways:

1. Calling `POST /actuator/refresh` against each Pod.
2. Performing a Deployment rolling restart.

You will observe values in the Spring `Environment`, values of a `@RefreshScope` bean, values retained by a startup singleton, and Pod/JVM identity. The goal is to select the right update strategy based on evidence, rather than merely seeing an endpoint return HTTP 200 or a Pod show Running.

## 1. Expected Outcomes

After this hands-on exercise, you should be able to prove that:

- Modifying a ConfigMap does not mean running applications have re-read the configuration.
- Refresh can update eligible beans while preserving the Pod and JVM.
- Regular singletons can retain old values after refresh.
- A refresh call to one Pod does not automatically refresh every replica.
- A rolling restart creates new Pods, reads configuration at startup, and recreates all beans.
- Both approaches have a window of inconsistency across replicas and require end-state verification.

This lab uses **Spring Boot 3.5, Spring Cloud release train 2025.0, and Spring Cloud Kubernetes 3.3** as its baseline. Pick a compatible patch version within that baseline and record the exact resolved version; this is not a recommendation to treat these branches as the latest releases. If using another baseline, consult the matching documentation version. Spring Boot/Spring Cloud compatibility is published at [Spring Cloud](https://spring.io/projects/spring-cloud/).

The commands below use PowerShell on a machine with `kubectl`. You need a test cluster, permissions to create resources in the lab namespace, and an application image pullable by the cluster. All code and manifests in this lesson are artifacts you create in your own hands-on project.

## 2. Architecture and Experiment Controls

| Component | Lab Value |
| --- | --- |
| Namespace | `sck-config-lab` |
| Application/Deployment/Service | `config-update-lab` |
| ConfigMap | `config-update-lab` |
| ServiceAccount | `config-update-reader` |
| Container | `app` |
| Replicas | 2 |
| Business port | 8080 |
| Management port | 9090, listening only on Pod loopback |
| Observation endpoint | `GET /lab/state` |
| Update endpoint | `POST /actuator/refresh` via port-forward to Pod |
| Demo data | `demo.revision`, `demo.message`, `demo.max-items` |

```mermaid
flowchart TD
    C["ConfigMap via Kubernetes API"] --> E["Each application's Environment"]
    E --> L["RefreshScope Bean"]
    E --> S["Singleton holding creation-time value"]
    P["POST refresh to target Pod"] --> E
    R["Deployment rolling restart"] --> N["New Pod and JVM"]
    N --> E
```

The lab reads the ConfigMap via the **Spring Cloud Kubernetes API**, without mounting files or injecting demo values as environment variables. Thus, there is no volume synchronization latency in the main experiment.

Disable built-in application reload and do not deploy Configuration Watcher/Bus for the lab source during the two measurement rounds. If an automated refresher runs outside the experiment, you will not be able to isolate the effect of the manual command.

Do not add DiscoveryClient or Spring Cloud LoadBalancer just for this exercise. A Kubernetes Service suffices for business traffic; targeting individual Pods proves the scope of refresh.

## 3. Preparing the Application

### 3.1. Dependencies

In a Maven Spring Boot project with Java 21, appropriate dependency management, and the Spring Boot Maven Plugin, add:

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
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

Dependency versions are managed by the Spring Boot parent/BOM and compatible Spring Cloud BOM. The config starter provides ConfigMap reading; do not add config starters from both Kubernetes client families simultaneously.

### 3.2. Packaged application.yaml

```yaml
spring:
  application:
    name: config-update-lab
  config:
    import: "kubernetes:"
  lifecycle:
    timeout-per-shutdown-phase: 20s
  cloud:
    kubernetes:
      config:
        enabled: true
        enable-api: true
        name: config-update-lab
        namespace: sck-config-lab
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
      reload:
        enabled: false

server:
  port: 8080
  shutdown: graceful

management:
  server:
    port: 9090
    address: 127.0.0.1
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

Use Config Data with `"kubernetes:"`; do not also enable legacy bootstrap. This mechanism is described in [Kubernetes PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Management listens only on Pod loopback, so the Service does not expose the refresh port. You need port-forward permissions to call the endpoint. When integrating Watcher later, you must redesign networking and authentication because a controller in another Pod cannot reach this loopback address.

The `/livez` and `/readyz` probes appear on the business port thanks to `add-additional-paths`. This lets kubelet probe port 8080 while management remains on a separate port. See [Spring Boot 3.5 Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Do not set default values for the three demo properties in the image. If a required source is missing, you should see an error rather than silently falling back to different data.

### 3.3. Main Application Class

All following Java classes live in package `vn.example.configupdate`; each public class is placed in a matching file name.

```java
package vn.example.configupdate;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ConfigUpdateApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigUpdateApplication.class, args);
    }
}
```

### 3.4. Observation Data Type

```java
package vn.example.configupdate;

public record SettingsView(String revision, String message, int maxItems) {
}
```

This record is strictly response data for the lab, not a `@ConfigurationProperties` bean to be rebound.

### 3.5. Singleton Holding Startup Values

```java
package vn.example.configupdate;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class StartupSettings {
    private final SettingsView value;

    public StartupSettings(
            @Value("${demo.revision}") String revision,
            @Value("${demo.message}") String message,
            @Value("${demo.max-items}") int maxItems) {
        this.value = new SettingsView(revision, message, maxItems);
    }

    public SettingsView snapshot() {
        return value;
    }
}
```

This bean intentionally captures a snapshot in a final field. Once created, calling `snapshot()` does not re-read `Environment`.

### 3.6. Bean Recreated via RefreshScope

```java
package vn.example.configupdate;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class LiveSettings {
    private final SettingsView value;

    public LiveSettings(
            @Value("${demo.revision}") String revision,
            @Value("${demo.message}") String message,
            @Value("${demo.max-items}") int maxItems) {
        this.value = new SettingsView(revision, message, maxItems);
    }

    public SettingsView snapshot() {
        return value;
    }
}
```

Both beans receive configuration the same way, but `LiveSettings` has refresh scope. The controller calls it through a proxy instead of copying values from the proxy into a field.

RefreshScope caches target instances and can instantiate a new target on the next access after refresh. It does not restart the JVM and does not automatically place every singleton into this scope. See [Spring Cloud Context 4.3 Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope).

### 3.7. Pod and Application Instance Identity

```java
package vn.example.configupdate;

import java.lang.management.ManagementFactory;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class ProcessIdentity {
    private final String podName;
    private final String podUid;
    private final String applicationInstanceId = UUID.randomUUID().toString();
    private final String jvmStartedAt = Instant.ofEpochMilli(
            ManagementFactory.getRuntimeMXBean().getStartTime()).toString();

    public ProcessIdentity(
            @Value("${POD_NAME:local}") String podName,
            @Value("${POD_UID:local}") String podUid) {
        this.podName = podName;
        this.podUid = podUid;
    }

    public Map<String, String> snapshot() {
        return Map.of(
                "podName", podName,
                "podUid", podUid,
                "applicationInstanceId", applicationInstanceId,
                "jvmStartedAt", jvmStartedAt);
    }
}
```

`applicationInstanceId` is generated when this singleton is created, while `jvmStartedAt` records the JVM start time. Use them together with Pod UID to observe lifecycles; do not treat a lone UUID as a universal process identifier across all context-restart scenarios.

### 3.8. Endpoint Comparing Three Read Paths

```java
package vn.example.configupdate;

import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class StateController {
    private final Environment environment;
    private final StartupSettings startupSettings;
    private final LiveSettings liveSettings;
    private final ProcessIdentity processIdentity;

    public StateController(
            Environment environment,
            StartupSettings startupSettings,
            LiveSettings liveSettings,
            ProcessIdentity processIdentity) {
        this.environment = environment;
        this.startupSettings = startupSettings;
        this.liveSettings = liveSettings;
        this.processIdentity = processIdentity;
    }

    @GetMapping("/lab/state")
    public Map<String, Object> state() {
        SettingsView environmentView = new SettingsView(
                environment.getRequiredProperty("demo.revision"),
                environment.getRequiredProperty("demo.message"),
                environment.getRequiredProperty("demo.max-items", Integer.class));

        return Map.of(
                "instance", processIdentity.snapshot(),
                "environment", environmentView,
                "refreshBean", liveSettings.snapshot(),
                "startupBean", startupSettings.snapshot());
    }
}
```

The endpoint returns only demo data and identity info. Do not expand it into an endpoint dumping all properties, especially when the application uses Secrets.

The returned fields support observation in sequential experiments. They do not form an atomic transaction across the entire `Environment` and all beans if multiple configuration changes occur concurrently.

Build the executable JAR and container image using your hands-on project's workflow. The image should run Java in a form that receives termination signals properly, such as an exec-form entrypoint. Put the built image in the placeholder in the next manifest.

## 4. Kubernetes Resources

Save the manifest below as `lab.yaml` in your hands-on project. Replace `BUILT_APP_IMAGE` with your actual image, using a pinned tag or verified digest.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-config-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-update-reader
  namespace: sck-config-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-update-reader
  namespace: sck-config-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-update-reader
  namespace: sck-config-lab
subjects:
  - kind: ServiceAccount
    name: config-update-reader
    namespace: sck-config-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-update-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: config-update-lab
  namespace: sck-config-lab
data:
  demo.revision: "r1"
  demo.message: "baseline"
  demo.max-items: "20"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-update-lab
  namespace: sck-config-lab
spec:
  replicas: 2
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: config-update-lab
  template:
    metadata:
      labels:
        app: config-update-lab
    spec:
      serviceAccountName: config-update-reader
      terminationGracePeriodSeconds: 40
      containers:
        - name: app
          image: BUILT_APP_IMAGE
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: config-update-lab
  namespace: sck-config-lab
spec:
  selector:
    app: config-update-lab
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The Role grants read permissions only on ConfigMaps in the lab namespace. There are no permissions to edit sources, read Secrets, or watch, because the experiment uses startup/refresh reads and does not enable change watchers. Required starter permissions by feature are documented in [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

Pod name and UID are injected into the container via the [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/), avoiding extra Pod read permissions just to know its own identity.

The ConfigMap uses direct keys with string values. Spring Cloud Kubernetes turns them into Spring properties; source rules are described in [ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

## 5. Starting Up and Recording the r1 State

```powershell
kubectl config current-context
kubectl apply -f .\lab.yaml
kubectl -n sck-config-lab rollout status deployment/config-update-lab --timeout=180s
kubectl -n sck-config-lab get pods -l app=config-update-lab -o wide
```

Wait until both Pods are Ready. Record their names and UIDs:

```powershell
kubectl -n sck-config-lab get pods -l app=config-update-lab -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
```

Store the two Pod names in variables for use in their respective terminals:

```powershell
$podA = 'CHOSEN_POD_A_NAME'
$podB = 'CHOSEN_POD_B_NAME'
```

In the first terminal, set `$podA` and open:

```powershell
kubectl -n sck-config-lab port-forward pod/$podA 18080:8080 19090:9090
```

In the second terminal, set `$podB` and open:

```powershell
kubectl -n sck-config-lab port-forward pod/$podB 28080:8080 29090:9090
```

Keep both terminals open. In a third terminal:

```powershell
$beforeA = Invoke-RestMethod 'http://127.0.0.1:18080/lab/state'
$beforeB = Invoke-RestMethod 'http://127.0.0.1:28080/lab/state'
$beforeA | ConvertTo-Json -Depth 6
$beforeB | ConvertTo-Json -Depth 6
```

PowerShell variables are scoped per terminal session; if you open a new terminal, re-define the needed variables.

Expected result from both Pods:

```json
{
  "environment": {
    "revision": "r1",
    "message": "baseline",
    "maxItems": 20
  },
  "refreshBean": {
    "revision": "r1",
    "message": "baseline",
    "maxItems": 20
  },
  "startupBean": {
    "revision": "r1",
    "message": "baseline",
    "maxItems": 20
  }
}
```

The JSON above omits `instance` because IDs vary per run. Save the actual `instance` info from both variables for later comparison.

**You must call the endpoint on both Pods before editing the ConfigMap.** This call also ensures `LiveSettings`'s lazy target is initialized at r1; if skipped, you might misinterpret first-time initialization as a refresh.

Port-forwarding to a Pod is the exact way to observe that specific Pod. Port-forwarding to a Service also selects just one Pod for the connection session and does not measure load balancing across the whole Service. See [Use Port Forwarding](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/).

## 6. Round One: Updating to r2 via Refresh

### 6.1. Editing Only the Source Data

From the control terminal, replace the three keys of the lab ConfigMap with r2 data:

```powershell
kubectl -n sck-config-lab create configmap config-update-lab --from-literal=demo.revision=r2 --from-literal=demo.message=after-refresh --from-literal=demo.max-items=30 --dry-run=client -o yaml | kubectl apply -f -
kubectl -n sck-config-lab get configmap config-update-lab -o yaml
```

The command generates YAML client-side and applies it without deleting the ConfigMap in use. The lab source contains only these three keys, so the command is tailored specifically for this exercise's ConfigMap.

Call both endpoints again:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/lab/state' | ConvertTo-Json -Depth 6
Invoke-RestMethod 'http://127.0.0.1:28080/lab/state' | ConvertTo-Json -Depth 6
```

Under controlled lab conditions, all three read paths on each Pod still show r1. The Kubernetes API holds r2, but the application has not been instructed to re-read the source. If values change automatically, check whether a reload/Watcher/Bus agent or an unexpected restart occurred outside the experiment.

### 6.2. Refreshing Only Pod A

```powershell
$changedA = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:19090/actuator/refresh'
$changedA
$afterA = Invoke-RestMethod 'http://127.0.0.1:18080/lab/state'
$stillB = Invoke-RestMethod 'http://127.0.0.1:28080/lab/state'
$afterA | ConvertTo-Json -Depth 6
$stillB | ConvertTo-Json -Depth 6
```

The refresh response may list changed keys. Use it as supporting info, not as the sole criterion. An empty list or HTTP 200 does not prove business beans hold the desired data.

Values to compare:

| Item | Pod A After POST | Pod B Without POST |
| --- | --- | --- |
| `environment.revision` | r2 | r1 |
| `refreshBean.revision` | r2 | r1 |
| `startupBean.revision` | r1 | r1 |
| `maxItems` in Environment/refresh bean | 30 | 20 |
| Pod UID | Unchanged | Unchanged |
| `applicationInstanceId` | Unchanged | Unchanged |
| `jvmStartedAt` | Unchanged | Unchanged |

You can quickly verify Pod A's identity:

```powershell
$beforeA.instance.podUid -eq $afterA.instance.podUid
$beforeA.instance.applicationInstanceId -eq $afterA.instance.applicationInstanceId
$beforeA.instance.jvmStartedAt -eq $afterA.instance.jvmStartedAt
```

These expressions should return `True`. Also check Kubernetes restart count, making sure you are comparing the same Pod UID.

The conclusions from this step have two distinct points:

1. Refreshing Pod A affects only the application inside Pod A; Pod B remains at r1.
2. Inside Pod A itself, the refresh-capable bean now uses r2, whereas the singleton that captured configuration retains r1.

The second difference is intentional behavior of the lab code. In a real application, if those two beans jointly govern a business transaction, a mixed state may be unacceptable.

### 6.3. Refreshing Pod B and Confirming Full Scope

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:29090/actuator/refresh'
$afterB = Invoke-RestMethod 'http://127.0.0.1:28080/lab/state'
$afterB | ConvertTo-Json -Depth 6
```

Once complete:

| Value Group | Pod A | Pod B |
| --- | --- | --- |
| Environment | r2 / after-refresh / 30 | r2 / after-refresh / 30 |
| Refresh bean | r2 / after-refresh / 30 | r2 / after-refresh / 30 |
| Startup bean | r1 / baseline / 20 | r1 / baseline / 20 |

Record evidence for both Pods. Do not call the Service once and extrapolate that all replicas updated.

### 6.4. What Just Happened?

This baseline's refresh path re-reads configuration data and refreshes eligible components in the application. The `LiveSettings` target is recreated on access, picking up r2 from the new source. `StartupSettings` is not in refresh scope and has no update logic, so it retains its r1 snapshot.

This does not mean every resource using `@Value` cannot be updated, nor that merely adding an annotation makes every resource safe. You must examine each bean's lifecycle, proxies, in-flight operations, and how old targets are closed.

Limitations such as record-based configuration beans, HikariDataSource, or AOT/native must be checked against your Spring Cloud Context version. Do not generalize results from a simple demo bean to connection pools, TLS contexts, consumers, or schedulers.

## 7. Round Two: Updating to r3 via Rolling Restart

### 7.1. Preparing Source r3 Without Calling Refresh

```powershell
kubectl -n sck-config-lab create configmap config-update-lab --from-literal=demo.revision=r3 --from-literal=demo.message=after-rolling-restart --from-literal=demo.max-items=40 --dry-run=client -o yaml | kubectl apply -f -
kubectl -n sck-config-lab get configmap config-update-lab -o yaml
```

Do not POST refresh in this round. On both current Pods, expected state remains:

- Environment and refresh bean: r2.
- Startup bean: r1.
- Pod/JVM identity: unchanged.

Before rolling out, record a table with Pod UID, `applicationInstanceId`, `jvmStartedAt`, revisions, and restart count for both Pods. Keep ConfigMap data steady at r3 throughout the rollout so new Pods do not read different versions.

### 7.2. Watching the Deployment Create New Pods

Stop both port-forward sessions to Pod A/B before they terminate. In an observation terminal:

```powershell
kubectl -n sck-config-lab get pods -l app=config-update-lab -w
```

In the control terminal:

```powershell
kubectl -n sck-config-lab rollout restart deployment/config-update-lab
kubectl -n sck-config-lab rollout status deployment/config-update-lab --timeout=180s
```

The restart command requests a workload restart; for the Deployment in this lab, the Pod template changes and the Deployment executes according to its configured RollingUpdate strategy. It is not a POST refresh inside the Pods. See [kubectl rollout restart](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_restart/).

With `replicas: 2`, `maxUnavailable: 0`, `maxSurge: 1`, and sufficient resources:

- The Deployment can create one extra Pod during replacement.
- The new Pod must become Ready and satisfy `minReadySeconds` before counting as available.
- Old Pods are replaced gradually rather than deleting both Pods at once.

Do not treat this description as an absolute guarantee of zero request errors. Quotas, scheduling, capacity, endpoint propagation time, open connections, and application behavior all affect outcomes.

Graceful shutdown gives the application time to finish in-flight requests per the web server's mechanism. Kubernetes's grace period must also suffice for the entire termination sequence; Spring's timeout for a single shutdown phase is not a cap on all phases combined. See [Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

### 7.3. Checking Both Replacement Pods

```powershell
kubectl -n sck-config-lab get pods -l app=config-update-lab -o wide
kubectl -n sck-config-lab get pods -l app=config-update-lab -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,RESTARTS:.status.containerStatuses[0].restartCount'
```

Pick the two new Ready Pods. Reopen port-forward using the new names, then query `/lab/state` on each Pod as in Section 5.

Expected results:

| Item | After Rolling Restart |
| --- | --- |
| Environment | r3 / after-rolling-restart / 40 |
| Refresh bean | r3 / after-rolling-restart / 40 |
| Startup bean | r3 / after-rolling-restart / 40 |
| Pod name/UID | Different from old Pods |
| `applicationInstanceId` | New |
| `jvmStartedAt` | New |
| New container restart count | May still be 0 |

**A restart count of 0 does not contradict a rolling restart having occurred.** The Deployment replaced Pods with brand-new Pods; container restart counters belong to the new Pod and do not inherit counts from old Pods.

During the transition window, one request might hit an old Pod still at r2/r1 while another hits a new Pod with r3 everywhere. After rollout, check every serving Pod rather than checking only one response.

## 8. Recording Results and Comparing the Right Metrics

Use the following table with data you collected—do not fill in hypothetical timings:

| Metric | Per-Pod Refresh | Rolling Restart |
| --- | --- | --- |
| Source revision before/after | r1 → r2 | r2 → r3 |
| Final Environment | r2 | r3 |
| Final refresh bean | r2 | r3 |
| Final startup-captured singleton | Still r1 | r3 |
| Pod UID | Unchanged | Changed |
| JVM | Unchanged | New JVM |
| Blast radius / scope | Applications receiving refresh | Deployment Pods replaced |
| Completion point | Enough target Pods reach desired state | Rollout finished and enough new Pods hold right config |
| Convergence time | Measure yourself | Measure yourself |
| Request errors/latency | Requires a client over real serving path | Requires a client over real serving path |

### 8.1. Do Not Compare POST Time Against Full Rollout Time

If measuring from source change until all replicas serve the new revision:

```text
Refresh convergence time =
  detection/command time
  + time for instances to re-read source and update beans
  + time to verify enough instances

Rolling restart convergence time =
  detection/command time
  + scheduling, startup, readiness, and Pod replacement time
  + time to verify enough instances
```

A fast POST response is only one part of the measurement. With a lazy refresh scope, the new target might only be created on the next call; therefore, business endpoints must be included in verification.

In a manual lab, reading instructions or switching terminals skews timing comparisons. If measuring performance, run repeated trials with identical scope via automated scripts, recording command time and convergence time separately; never incorporate human interaction delays into conclusions about mechanism speed.

Revisions r2 and r3 share the same structure and only change simple data to compare behavior. Timing results still apply only under the measured cluster, replica count, and load conditions.

### 8.2. Measuring Availability Through the Service

Port-forwarding to a Pod is a lifecycle observation tool, not a Service availability benchmark during a rolling restart. When that Pod terminates, its port-forward drops even if the Service still has another Ready Pod.

If you want to assess disruption, use an in-cluster client or real ingress path to continuously call:

```text
http://config-update-lab.sck-config-lab.svc:8080/lab/state
```

The test client should log timestamps, request outcomes, latencies, and Pod/revision from responses. Set reasonable timeouts, open connections similarly to real clients, and document retry behavior because retries mask first-attempt errors.

Do not use a port-forward session to a Service as proof of load balancing: that session still binds to a single selected Pod. Also do not conclude all Pods are healthy just because a short burst of requests happened to touch a few Pods.

### 8.3. Consistency Is a Separate Criterion

Refresh does not form an atomic transaction across all beans or across all replicas. Rolling restart also has a window where old and new Pods coexist.

If a change requires every request to use a uniform ruleset, design further: config revisions, cross-version compatibility, taking a consistent snapshot per operation, or shifting traffic across prepared cohorts. Do not treat "keeping the JVM vs. recreating the JVM" as proof of business consistency.

## 9. Follow-Up Experiments After the Two Main Rounds

Perform these only in the lab and revert each change before the next round so causes do not mix.

### 9.1. Higher-Precedence Source

Add an environment variable to the Deployment template:

```powershell
kubectl -n sck-config-lab set env deployment/config-update-lab DEMO_MESSAGE=forced-by-env
kubectl -n sck-config-lab rollout status deployment/config-update-lab --timeout=180s
```

This command modifies the template and triggers a rollout; re-select a Pod and port-forward before checking. Edit `demo.message` in the ConfigMap and refresh a test Pod.

Expect the effective `message` to remain `forced-by-env` in this lab's Config Data setup. Refresh does not override environment variable precedence. See [Spring Boot PropertySource order](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

Remove the override and wait for rollout to return to the baseline experiment:

```powershell
kubectl -n sck-config-lab set env deployment/config-update-lab DEMO_MESSAGE-
kubectl -n sck-config-lab rollout status deployment/config-update-lab --timeout=180s
```

This tests source precedence, not in-place Pod refresh behavior.

### 9.2. Type Mismatch Values

In a separate trial, change `demo.max-items` to a string that cannot parse as an integer. Observe the difference:

- With refresh, `LiveSettings`'s new target may only throw an error on the next endpoint call invoking the bean.
- With rolling restart, failure constructing the `StartupSettings` singleton can prevent the new Pod from starting, while old Pods continue serving according to the rollout strategy.

Do not treat Ready or a successful POST as validation across every lazy path. Inspect logs, source states, and actual business requests.

Restore all three keys using a known-good dataset. Then use refresh or rollout as appropriate to bring the entire lab back to a clean state; do not leave invalid sources in place while continuing measurements.

### 9.3. If Replacing API Loading with Env or Volumes

The main experiment uses the API. When switching to other delivery methods, adjust your predictions:

| Delivery Path | What to Know When Applying New Config |
| --- | --- |
| `env`/`envFrom` from ConfigMap | Running container environment does not change automatically; POST refresh does not recreate those variables |
| Standard ConfigMap volume | Files sync via kubelet; you must know the new file arrived before re-reading |
| `subPath` mount | Does not receive ConfigMap updates like a normal volume mount |
| ConfigMap API as in lab | Check read permissions and reloaded data rather than assuming volume sync delays |

The env, volume, and `subPath` rules are documented in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 10. Role of Configuration Watcher in Automated Setups

Once you understand and have proven manual refresh, you can add Configuration Watcher to detect changes and notify applications by design.

In the 3.3 branch, Watcher can use HTTP or Spring Cloud Bus. When using HTTP, discovery and management routes to each target instance are required; a single POST via a Service does not replace notifying all instances.

To add Watcher to this lab, separately prepare:

1. Label-based source selection mapped to the right applications.
2. Namespace, list/watch permissions, and discovery for the controller.
3. Management endpoints reachable by the controller with proper authorization.
4. Verification that each Pod receives the right revision.
5. A way to pause the automated agent when running controlled rolling restart experiments.

In particular, you must replace the current loopback-only management binding with a protected internal channel. Do not simply expose port 9090 publicly and consider integration finished.

Watcher automates notifications; it does not expand which beans support updates. The lab's singleton still lacks update logic even when notifications originate from a controller rather than a terminal. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

If using a shutdown strategy in a controller, distinguish it from a Deployment rolling restart: sending shutdown to multiple instances does not automatically honor the `maxSurge/maxUnavailable` bounds of a Deployment-orchestrated rolling update.

## 11. When to Choose Refresh vs. Rolling Restart

| Requirement | Direction | What Must Be Proven |
| --- | --- | --- |
| Changing banners or simple limits designed dynamically | Refresh may fit | Beans use new values and all target instances updated |
| Singletons/resources without safe update mechanisms | Rolling restart or lifecycle redesign | Restart builds clean state while preserving availability |
| Changing container environment variables | Recreate Pods via rollout | New Pods carry correct variables |
| Changing deep initialization config, libraries, or image | Rollout via deployment pipeline | Version compatibility, readiness, and new state |
| Rotating connection credentials/Secrets | Dedicated workflow, possibly refresh or rollout | New credentials work and clients/connections switch cleanly |
| Changes requiring multi-service coordination | Phased/revisioned rollout | Both versions can coexist with a rollback plan |

Refresh generally avoids process startup overhead, but requires more careful resource lifecycle design. Rolling restart recreates processes cleanly, but requires startup time, surge capacity, and handling for in-flight connections/tasks.

Choose based on change type and verified guarantees. Avoid blanket rules like "configuration should always refresh" or "restart is always safe."

## 12. Diagnosing and Recovering in the Lab

| Symptom | First Check |
| --- | --- |
| POST refresh returns 404 | Correct port 9090, endpoint path, Actuator/Cloud Context dependencies, and exposure |
| Cannot reach 9090 from another Pod | Lab management intentionally binds only to loopback |
| Pod reports 403 reading ConfigMap | ServiceAccount, RoleBinding, verbs, and target namespace |
| ConfigMap edit takes effect before POST | Automated reload/Watcher/Bus agent or unexpected Pod replacement outside the experiment |
| `startupBean` still old after POST | Expected control behavior of the singleton |
| Environment updated but refresh bean fails | Value/binding, lazy target, and bean creation logs |
| Pod A updated, Pod B old | Not all replicas notified or hitting the wrong Pod |
| Rolling restart stalled | Quotas, image pull, API access, probes, and startup config errors |
| Port-forward drops during rollout | Target Pod terminated; insufficient to conclude the Service lost all capacity |
| Image rolled back but data remains new | ConfigMap is a separate resource and was not reverted |

When a rollout stalls, `progressDeadlineSeconds` can trigger `ProgressDeadlineExceeded`; the Deployment does not automatically roll back just because this condition appears. See [Failed Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

To restore previous demo content, re-publish all three known-good keys and choose how to apply them to the target beans. `kubectl rollout undo` only reverts the stored Pod template; it does not revert mutable ConfigMap contents.

For clearer rollback paths in real deployments, consider versioned ConfigMap names referenced in the Pod template while keeping old ConfigMaps available. Do not delete a key and expect every bean to revert to defaults.

## 13. Deliverables and Completion Criteria

Deliverables should include:

- Spring Boot, Spring Cloud, Spring Cloud Kubernetes, and image versions used.
- r1 state of both Pods, including UID and JVM start time.
- State after refreshing only Pod A, proving Pod B remained old.
- State after refreshing both Pods, proving the singleton retained r1.
- r3 state on both new Pods after rolling restart.
- Comparison table of scope, lifecycle, measured convergence times, and measurement caveats.
- Decisions for at least two real configuration types: one allowed to refresh and one requiring rollout/dedicated workflow.

The lab succeeds when evidence matches application lifecycle behavior and you can explain the differences, not merely when every command returns success.

## 14. Cleaning Up Hands-On Resources

Stop port-forward sessions and watch processes. Inspect the namespace before cleaning up:

```powershell
kubectl -n sck-config-lab get deployment,service,configmap,serviceaccount,role,rolebinding
```

If the namespace was created solely for this exercise and holds no resources to keep, you can delete the entire lab:

```powershell
kubectl delete namespace sck-config-lab
```

If sharing a namespace, delete only this exercise's resources per your environment workflow; never delete a shared namespace.

The key takeaway is a concrete observation chain: **source changed → application re-read → eligible beans updated → all serving replicas reached desired state**. Refresh and rolling restart traverse this chain through different lifecycles.
