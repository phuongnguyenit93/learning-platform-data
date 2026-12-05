# Ways to Apply Changes: Refresh, Restart, and Redeploy

## Goals and context

In the **Configuration Updates** chapter of the **SPRING_CLOUD_KUBERNETES** module, a change is complete only when the component serving requests actually uses the new value. Editing a ConfigMap or Secret introduces data into the system; it does not determine how Spring and the clients inside the application adopt that data.

This lesson helps you:

- Distinguish among bean refresh, Spring context restart, process restart, and deploying new Pods.
- Choose an application approach based on configuration source, component mutability, and recovery requirements.
- Use a hands-on example to verify the effective value on each individual Pod.
- Design rolling deployments, monitor health, and roll back when an update fails.
- Determine when Configuration Watcher is needed and when Kubernetes' built-in mechanisms suffice.

Spring Cloud Kubernetes can provide ConfigMap/Secret PropertySources, `DiscoveryClient`, and Configuration Watcher. Spring Cloud LoadBalancer helps select target instances when calling services. These features address different parts of the system; none of them by itself guarantees that every in-memory object swaps configuration safely.

## 1. Four states of a configuration change

Suppose `catalog-service` has three Pods and a configuration setting limiting the number of featured products. The team updates the limit from `12` to `20`. You need to observe at least four states:

1. **Source changed:** The Kubernetes API has accepted the new ConfigMap.
2. **Pod input changed:** Mounted files have updated, or the client has re-read the source. For environment variables, creating a new process/Pod may be required.
3. **Configuration-consuming object changed:** The bean, connection pool, or HTTP client has received and applied the value.
4. **Behavior changed:** Real requests are handled according to the desired version across all instances in the deployment scope.

```mermaid
flowchart LR
    A[New ConfigMap or Secret] --> B[Input visible from Pod]
    B --> C[Spring Environment]
    C --> D[Serving bean or client]
    D --> E[Verified behavior]
```

For example, the file in Pod A may already contain limit `20` while the bean still holds `12`; Pod B has not received the new file yet; Pod C was just created so it already uses `20`. All three Pods can be `Running`. API status and container running status are not enough to conclude the change has taken effect.

You should include a non-sensitive version code, such as `display-v2`, in the same configuration group. When observing, distinguish **the version read from the source** from **the version used by the serving object**. Reading `Environment` directly only proves the configuration layer, not that a previously initialized client has changed.

## 2. Clarifying refresh, restart, and redeploy

| Application approach | What gets changed or recreated | Must Pod/JVM change? | When typically appropriate |
| --- | --- | --- | --- |
| Refresh | Reloads supported sources; rebinds or recreates eligible beans | No | Parameters that can change at runtime with a clear application design |
| Restart Spring `ApplicationContext` | Closes and recreates the context and its lifecycle-managed beans | Does not necessarily change JVM or Pod | Special cases where the entire application lifecycle is controlled |
| Restart process/container | Java restarts and reloads startup configuration | JVM changes; Pod may remain | Settings used only at startup, while accounting for how inputs are supplied |
| Rolling restart of Deployment | Creates replacement Pods according to Deployment strategy | New Pod and JVM | Need to re-read configuration with the same application version |
| Redeploy with new Pod template | Releases a new image, config reference, or Pod specification | New Pod and JVM | Need a release that can be tracked and rolled back |

In Kubernetes operations, a rolling restart is also executed via a rollout. The useful distinction is **release intent**: re-running the same application version to pick up configuration, versus releasing a new set of inputs comprising image, configuration, and Pod specification.

Do not interpret `kubectl apply` as “restart.” If the manifest does not change the Pod template, the Deployment does not trigger a Pod replacement just because you re-ran the command. In particular, editing the contents of a ConfigMap with the same name does not automatically change `.spec.template` of the Deployment. Rollout triggers are described in [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

### Strategy names in legacy documentation

Some projects use the in-process PropertySource Reload mechanism and the names `refresh`, `restart_context`, and `shutdown`. These are strategy names within that mechanism, not three equivalent Kubernetes commands. `restart_context` does not mean creating a new Pod; `shutdown` also depends on the process actually exiting and how the platform recovers it.

Spring Cloud Kubernetes documentation marks legacy PropertySource Reload as deprecated and recommends Configuration Watcher as the replacement. When maintaining legacy projects, read the docs matching the exact version in use; do not copy `spring.cloud.kubernetes.reload.enabled=true` as a default configuration for every new project. See [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/propertysource-reload.html).

## 3. Choosing a mechanism by data delivery path

| How the app receives data | Does editing the source immediately change a running process's input? | Application approach |
| --- | --- | --- |
| `env` or `envFrom` from ConfigMap/Secret | Does not automatically change environment variables in a running process | Create new Pods to receive new values and re-verify |
| Files via regular volume | Can update after propagation delay | Wait for new input then refresh if supported, or replace Pods |
| Files mounted via `subPath` | Does not receive automatic updates from the mounted source | Replace Pods or change the mount design |
| PropertySource read via Kubernetes API | Depends on when the client re-reads and change-detection mechanism | Add an appropriate trigger and application mechanism |
| Configuration packaged inside JAR/image | Does not change in a running process when editing only an external source | Build and deploy a new image, or redesign external configuration sources |
| JVM options and container resources | Cannot be changed by refreshing beans | Release updated process/Pod configuration |

For ConfigMaps, volume updates have propagation delay; environment variables do not update automatically, and `subPath` has its own exception. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/). Secrets have similar delivery caveats; verify against [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

If `SPRING_DATASOURCE_PASSWORD` is overriding a property read from a file, refreshing the file will not remove that override layer. Therefore, before choosing refresh or restart, determine the **authoritative source for each key** and the actual precedence order. Spring Boot's externalized configuration mechanism is described in [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 4. When is refresh appropriate?

Refresh fits a group of values that can switch independently and have verifiable behavior—for example, a display title or result limit that the application was designed to change at runtime.

Three conditions must hold simultaneously:

1. The new source is reloaded into the configuration environment by the application's mechanism.
2. Consuming beans can accept the new configuration, such as beans in `@RefreshScope` or `@ConfigurationProperties` groups supporting rebinding.
3. The component actually serving requests uses the new object, rather than holding an old copy elsewhere.

`@Value` inside an ordinary singleton does not automatically re-run its constructor when you edit a ConfigMap. Likewise, a service that copies a property into a `final` field during initialization can retain the old value even if the configuration bean was rebound.

`@RefreshScope` provides a proxy and allows recreating the target object when accessed after a refresh. Consequently, a successful response from the refresh endpoint can arrive before the bean is actually recreated. Initialization failures may surface only on the subsequent call. The mechanism and limitations are described in [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

### What refresh does not guarantee on its own

- It does not create an atomic transaction across all beans and all Pods.
- It does not automatically switch the state of in-flight requests, business caches, or background tasks.
- It does not make every library recreate clients from new properties.
- Putting an annotation on a `@Configuration` class does not guarantee that every bean inside it will be refreshed.
- It does not provide an overall rollback mechanism when some beans have updated and others encounter errors.

For immutable property groups, constructor binding, or records, verify support for your specific version and design; do not assume `@ConfigurationProperties` always implies runtime mutability. In AOT/native applications, likewise do not assume refresh has the same capabilities as a standard JVM.

`HikariDataSource` is an example requiring caution: Spring Cloud lists it among defaults excluded from refresh. Changing URL or password in `Environment` is not enough to guarantee the connection pool has switched. In such cases, rolling replacement is usually easier to verify than trying to refresh a subset of the system.

## 5. Example: refreshing a display policy

This example illustrates non-sensitive configuration only. Do not place tokens, passwords, or personal data in diagnostic endpoints.

### 5.1. Lab prerequisites

- A lab namespace `training-config` and permissions to deploy applications in it.
- A JVM application with Spring Web, Actuator, and Spring Cloud Context compatible with Spring Boot; one dependency option is `spring-cloud-starter` alongside the corresponding Spring Boot starters, managed via a compatible BOM.
- An image `catalog-service` containing the code snippets below; replace the image address in the manifest with your built image.
- No Watcher automatically triggering refresh for this source during the lab, so each step can be observed individually.
- The lab namespace exposes no public route to management endpoints. If the application uses Spring Security, the practitioner uses the configured authentication mechanism.

The sample reads a file using Spring Boot Config Data, so the application itself does not need permissions to read ConfigMaps via the Kubernetes API. If your project already includes other Spring Cloud Kubernetes starters, identify which features are enabled to avoid introducing an unexpected configuration source.

### 5.2. ConfigMap with an observable version

Illustrative content for the practitioner's `catalog-config.yaml` file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
  namespace: training-config
data:
  application.yaml: |
    catalog:
      display:
        version: display-v1
        title: "Featured Products"
        featured-limit: 12
```

This ConfigMap is mutable to test in-place updates. Do not add `immutable: true` and expect refresh from editing that same object's contents.

Application startup configuration:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "file:/etc/catalog/application.yaml"
  lifecycle:
    timeout-per-shutdown-phase: 20s

server:
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

`refresh` is an endpoint provided by Spring Cloud components; merely adding its name to the exposure list does not create the endpoint if the application lacks the corresponding dependency. Exposure also does not replace authentication and authorization. Verify endpoint protection in [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### 5.3. Bean holding one configuration per generation

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class DisplayPolicy {
    private final String version;
    private final String title;
    private final int featuredLimit;

    public DisplayPolicy(
            @Value("${catalog.display.version}") String version,
            @Value("${catalog.display.title}") String title,
            @Value("${catalog.display.featured-limit}") int featuredLimit) {
        if (version.isBlank() || title.isBlank()) {
            throw new IllegalArgumentException("Missing display policy information");
        }
        if (featuredLimit < 1 || featuredLimit > 100) {
            throw new IllegalArgumentException("catalog.display.featured-limit must be between 1 and 100");
        }
        this.version = version;
        this.title = title;
        this.featuredLimit = featuredLimit;
    }

    public Snapshot snapshot() {
        return new Snapshot(version, title, featuredLimit);
    }

    public record Snapshot(String appliedVersion, String title, int featuredLimit) {
    }
}
```

Classes and methods requiring proxying are left non-`final`. `Snapshot` is an application return value, not a `@ConfigurationProperties` record expected to rebind.

The application must obtain the snapshot through the bean when processing requests. If the controller stores `policy.snapshot()` in a field right inside its constructor and returns only that field, it will hold an old copy outside the refresh scope.

The following lab endpoint observes the same policy bean used by the display layer of the application:

```java
import java.lang.management.ManagementFactory;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DisplayPolicyController {
    private final DisplayPolicy policy;
    private final String podName;
    private final long jvmStartedAtMillis;

    public DisplayPolicyController(
            DisplayPolicy policy,
            @Value("${HOSTNAME:local}") String podName) {
        this.policy = policy;
        this.podName = podName;
        this.jvmStartedAtMillis = ManagementFactory.getRuntimeMXBean().getStartTime();
    }

    @GetMapping("/internal/display-policy")
    public AppliedPolicy current() {
        DisplayPolicy.Snapshot snapshot = policy.snapshot();
        return new AppliedPolicy(podName, jvmStartedAtMillis, snapshot);
    }

    public record AppliedPolicy(
            String pod,
            long jvmStartedAtMillis,
            DisplayPolicy.Snapshot policy) {
    }
}
```

Place these classes in a package scanned by Spring. The `internal` endpoint is a controlled observation path for the lab and administration; the path name by itself does not provide security. The snapshot ensures a single response reads fields from the same policy object, but it does not create a shared transaction across other beans or other requests.

### 5.4. Deployment using a regular volume

Illustrative content for `catalog-deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: training-config
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-service
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 60
      containers:
        - name: catalog-service
          image: registry.example.com/training/catalog-service:1.0.0
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: application-config
              mountPath: /etc/catalog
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
        - name: application-config
          configMap:
            name: catalog-service
            items:
              - key: application.yaml
                path: application.yaml
```

Mounting the whole directory avoids the update exception of `subPath`. The timeout values here are examples; measure startup, shutdown, and request-processing times of your actual application to choose appropriate values. The Pod is not automatically granted a token because the sample does not call the Kubernetes API from the application.

### 5.5. Observing before and after refresh on a single Pod

Apply the manifests once the practitioner has prepared the image and namespace:

```powershell
kubectl -n training-config apply -f ./catalog-config.yaml
kubectl -n training-config apply -f ./catalog-deployment.yaml
kubectl -n training-config rollout status deployment/catalog-service
kubectl -n training-config get pods -l app=catalog-service
```

Select a specific ready Pod. In the first terminal window, replace the variable value below with the observed Pod name and keep port-forward running:

```powershell
$selectedPod = 'SELECTED_POD_NAME'
kubectl -n training-config port-forward pod/$selectedPod 18080:8080
```

In a second PowerShell window, set the same Pod name in the variable for subsequent verification steps:

```powershell
$selectedPod = 'SELECTED_POD_NAME'
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18080/internal/display-policy'
```

The expected output includes `display-v1`, limit `12`, the Pod name, and the JVM startup timestamp. Then edit the lab's ConfigMap source to:

```yaml
catalog:
  display:
    version: display-v2
    title: "Recommended for You"
    featured-limit: 20
```

This is replacement content inside the `data.application.yaml` key, not a standalone Kubernetes manifest. Re-apply `catalog-config.yaml`, then wait until the file inside the Pod reflects the new version. If the image includes `cat`, you can inspect this non-sensitive config file:

```powershell
kubectl -n training-config apply -f ./catalog-config.yaml
kubectl -n training-config exec $selectedPod -- cat /etc/catalog/application.yaml
```

Do not use a fixed sleep interval as proof that the file has changed; check for the `display-v2` marker. If the image lacks `cat`, use the diagnostic capability permitted in the lab. Do not extend this file-reading practice to directories containing Secrets.

Call the endpoint again before refreshing: since the bean was already created in the initial step, the policy is still `display-v1`. Next, send a refresh through the same port-forward:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/actuator/refresh' -ContentType 'application/json' -Body '{}'
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18080/internal/display-policy'
```

After a successful refresh and invoking the new bean, the response should contain `display-v2` and limit `20`; the Pod name and JVM startup timestamp stay the same. This signals an in-process refresh, as opposed to a restart.

A list of changed keys returned by `/actuator/refresh` is not behavioral certification. An empty list must also be interpreted relative to the source state and previous refreshes. Compare the snapshot the application actually uses and run a product-display request to verify the limit.

## 6. Refreshing one Pod does not update the whole service

Port-forwarding directly to a Pod gives the test a deterministic target. Replacing it with a single `/actuator/refresh` call through a Service lets Kubernetes or a load balancer route that request to just one instance. Calling repeatedly does not prove all Pods were hit either.

For manual updates, you must list the in-scope instances, apply to each, and verify each individually. This list can change due to autoscaling or Pod replacement during the operation. Your observation method must distinguish replaced Pods from older un-updated Pods.

Configuration Watcher can automate broadcasting notifications. The HTTP path uses service discovery information to send requests to instances; the Spring Cloud Bus path uses events over a broker. You must correctly configure the source, target application, namespace, endpoint, and permissions for the deployed version. With volumes, refresh timing must account for file propagation delay to Pods. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

The watcher is a detection and signaling component. It does not make an ordinary singleton change on its own, does not replace Pods using environment variables, and does not turn multiple refreshes into a distributed transaction. `refreshDelay` helps accommodate propagation delay, but it does not replace checking the applied version.

If using a Watcher, grant watch permissions to the Watcher's ServiceAccount within the required scope. Do not grant every application cluster-wide Secret read access just because the Watcher needs to discover instances. Protect the refresh endpoint with appropriate network controls and authorization; do not expose it publicly for operational convenience.

## 7. Restart: choosing the right scope

### 7.1. Restarting the context differs from restarting the JVM

Restarting `ApplicationContext` can recreate more beans than a refresh, but it does not create a new OS environment and does not change the Pod specification. Static objects, manually created threads, state outside the context, or tasks not properly bound to the lifecycle may not be cleaned up as expected.

Therefore, do not use a context-restart endpoint as a catch-all button for every change. You must control thread lifecycles, caches, consumers, connection resources, and request acceptance behavior while the context is closing or opening. In most Kubernetes workflows, creating replacement Pods provides a cleaner lifecycle boundary.

Restarting a process also cannot fix a misconfigured source. If the process still receives stale environment variables from the launch configuration, it may repeat the same error. For configuration delivered at the Pod level, replacing Pods via the controller is easier to audit than closing the context yourself or sending arbitrary signals to a running container.

### 7.2. Rolling restart to pick up configuration

Suppose `catalog-service` uses a set of settings read only at startup. After updating and verifying the source, you can ask the Deployment to gradually replace Pods:

```powershell
kubectl -n training-config get pods -l app=catalog-service
kubectl -n training-config rollout restart deployment/catalog-service
kubectl -n training-config rollout status deployment/catalog-service --timeout=180s
kubectl -n training-config get pods -l app=catalog-service
```

`kubectl rollout restart` modifies an annotation timestamp in the Pod template to trigger a rollout; it does not require a new application image. See the command reference at [kubectl rollout restart](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_restart/).

After this cycle, Pods have new identities and JVMs have new startup timestamps. The `RESTARTS` column is not the sole indicator: new Pods can show `RESTARTS = 0` while replacement still took place. Compare Pod names/UIDs and application snapshots.

Port-forwards to old Pods terminate when those Pods are deleted. Select new Pods, recreate port-forwards, and verify `appliedVersion`, configuration values, and functionality. Do not treat a closed old port-forward connection as proof of a failed rollout.

`--timeout=180s` is only the wait limit for the observation command. If the command times out, the controller can still continue processing. Inspect Deployment status, Pods, and events before concluding or retrying; do not fire multiple consecutive restarts merely because the wait command timed out.

### 7.3. Maintaining service availability during Pod replacement

In the three-replica sample, `maxUnavailable: 0` and `maxSurge: 1` allow creating an extra replacement Pod before reducing the number of ready Pods. The cluster must have sufficient resources for the surge. If the new Pod stays `Pending` or fails readiness, the rollout cannot progress.

These parameters do not guarantee zero disruption on their own. You must also consider traffic distribution, open connections, startup duration, readiness accurately reflecting serving capability, and how the application shuts down.

The sample enables graceful shutdown with a single-phase timeout of `20s` and a Pod termination grace period of `60s`. Actual budgeting must account for shutdown phases, background tasks, any `preStop` hooks, and the delay in removing the Pod from traffic routing. Do not assume a `20s` phase always finishes every operation in exactly `20s`.

Spring Boot supports graceful shutdown to give in-flight requests time to finish before closing the service; behavior for rejecting new requests depends on the web server. See [Spring Boot Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

Default readiness does not prove that a `@RefreshScope` bean not yet invoked will initialize successfully. In real applications, verify or warm up essential components according to startup design, alongside functional checks after changes. Liveness identifies unrecoverable process states; do not use it as a configuration rollout tool or for arbitrary external dependency failures.

## 8. Redeploying with versioned configuration

A rolling restart after editing a fixed-name ConfigMap reloads values, but it does not preserve the full configuration content in Deployment history. If you need clear reproducibility and rollback, release versioned inputs.

For example, create `catalog-config-v3` instead of continuing to edit `catalog-service`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v3
  namespace: training-config
immutable: true
data:
  application.yaml: |
    catalog:
      display:
        version: display-v3
        title: "This Week's Collection"
        featured-limit: 16
```

In the full Deployment manifest, update the corresponding volume reference. The snippet below shows only the modified part, not a complete standalone manifest:

```yaml
spec:
  template:
    spec:
      volumes:
        - name: application-config
          configMap:
            name: catalog-config-v3
            items:
              - key: application.yaml
                path: application.yaml
```

Keep `mountPath` and the application import path unchanged. Because the ConfigMap name in the Pod template changed, applying the Deployment triggers a rollout without needing an extra `rollout restart` for the same change.

```powershell
kubectl -n training-config apply -f ./catalog-config-v3.yaml
kubectl -n training-config apply -f ./catalog-deployment.yaml
kubectl -n training-config rollout status deployment/catalog-service --timeout=180s
kubectl -n training-config rollout history deployment/catalog-service
```

The image can stay the same if only configuration changed. When changing code or libraries, release a new image together with a compatible configuration reference. Identify images using immutable tags or digests so you know the exact code being re-run.

A release can be described by a metadata bundle:

```text
applicationImage = a specific image version
configurationReference = catalog-config-v3
appliedConfigurationVersion = display-v3
secretReference = a still-valid secret version, if required by the app
podTemplateRevision = revision observed from the Deployment
```

Do not put secret values into this metadata bundle. Retain older ConfigMaps for as long as rollback is needed; do not immediately delete resources still referenced by an earlier revision.

### Using annotations to link configuration changes

Another approach is having the pipeline update an annotation in `.spec.template.metadata.annotations` when configuration changes, such as a revision ID or a checksum of non-sensitive configuration. The annotation value must actually change to affect the Pod template. An annotation on the Deployment's top-level metadata does not have the same effect.

When using a fixed ConfigMap name, a changed annotation only triggers Pod replacement; it does not store old contents in Deployment history. Do not confuse a rollout signal with a configuration version store. Never put tokens, passwords, or derivations that can leak secrets into annotations, labels, or logs.

There is no need to build an extra automation mechanism if changes are infrequent and the pipeline already manages explicit versioned references. When multiple controllers edit the Pod template, define ownership for each field to prevent unexpected mutations.

## 9. Decision table for common changes

| Change | Approach to consider first | Condition to conclude application succeeded |
| --- | --- | --- |
| Title or display limit backed by a refreshable bean | Refresh | Same Pod/JVM, snapshot and behavior reflect the new version |
| Timeout read once by an HTTP client at creation | Controlled client recreation or rolling replacement | New client actually uses the new timeout; old requests follow policy |
| Database password with a pool lacking a rotation design | Rolling replacement combined with credential rotation | New Pods authenticate before revoking old credentials |
| Environment variables from ConfigMap/Secret | Create new Pods | New Pods receive exact values; no instances remain using unexpected sources |
| Mount path, Secret name, or startup flags | Edit Pod template and deploy | Workload references the right source and starts cleanly |
| JVM options such as heap or GC | Start new JVM with new options | New process has desired settings and sufficient resources |
| Code, library, or incompatible config schema change | Release compatible application and configuration | Verify compatibility between versions during transition |
| Property that must switch simultaneously across all requests on multiple Pods | Design a version-switch protocol or cutover window | Business-level consistency rules exist; simultaneous refresh alone is insufficient |
| AOT/native app or non-refreshable bean | Fresh startup or redeploy according to supported capabilities | Verified under the actual packaging mode |

Prefer lifecycle boundaries the application already controls. Accepting new Pod creation can be more sensible than maintaining a complex refresh mechanism for a rarely changed parameter.

For access secrets, coordinate with the credential issuer. A Kubernetes Secret is only a data-delivery step: creating a new Secret does not make the peer accept the new token, and refreshing does not revoke the old token. If the issuer does not allow two credentials to coexist, design a transition or an acceptable maintenance window.

## 10. Layer-by-layer troubleshooting

### 10.1. API accepted the change, behavior stays old

Check in order:

1. Are the object name, namespace, and key referenced by the application correct?
2. Does the Pod use environment variables, volume, `subPath`, or an API client?
3. Does the input inside the specific Pod under inspection already carry the new version?
4. Is another PropertySource overriding it, such as an environment variable or command-line argument?
5. Was the bean refreshed or recreated? Does a consumer hold a previous copy?
6. Which Pod received the test request, and are other Pods still serving the old version?

Do not start by exposing all Actuator endpoints, enabling debug logging across all libraries, or dumping `Environment`. Collect only evidence relevant to the layer under inspection, especially when the same source may contain sensitive data.

### 10.2. Refresh returns success, next request fails

In the example, `featured-limit = -1` is invalid. If the source reloaded successfully but the target bean is recreated only on subsequent use, the constructor may throw when the functional endpoint is called. An HTTP success code from the earlier refresh call does not rule out this error.

Validate values before release and invoke the functionality after applying. If you need to retain the old configuration when the new one is invalid, design a validation step prior to swapping objects or keep a store of the last valid bundle. Do not assume `@RefreshScope` automatically provides an application-wide rollback transaction.

### 10.3. Rollout does not complete

Compare against these symptom groups:

| Symptom | Question to answer |
| --- | --- |
| New Pod `Pending` | Does the cluster have enough resources for `maxSurge`, matching node selectors, and scheduling constraints? |
| Mount failure | Do the required ConfigMap/Secret and keys exist in the same namespace? |
| Container starts then exits | Is the configuration valid, are required sources readable, and is the app compatible? |
| Readiness never passes | Is the app unable to serve, or is the probe wrongly depending on an external system? |
| New Pod is Ready but functionality fails | Did the probe miss an uninitialized client or bean? |
| Old Pod terminates slowly | Are there long-running requests, unmanaged threads, or an insufficient termination grace budget? |

Trigger additional restarts only after identifying a specific cause. Repeated restarts cannot fix a wrong reference or an incompatible configuration.

## 11. Rolling back using the same mechanism applied

### 11.1. Rolling back after a refresh

With a mutable ConfigMap, restore the good version's content stored in your source control, wait for the data to reach Pods, and refresh the required instances again. Then verify the snapshot and functionality on each instance.

Reverting `version` alone without reverting the related properties is not a complete rollback. Similarly, deleting a key does not necessarily restore the old value after a refresh; explicitly specify required fields, default values, and reset behavior. For cases where state is hard to reconstruct, replacing Pods with a known-good configuration set is a recovery path to keep ready.

A configuration rollback does not automatically undo business side effects that already occurred, such as cached results, sent notifications, or data written under the new policy.

### 11.2. Rolling back after a rolling restart with a fixed source name

Suppose ConfigMap `catalog-service` was edited from `display-v1` to `display-v2`, and the Deployment underwent a rolling restart. Running `rollout undo` may restore the previous Pod template, yet new Pods will still read the `catalog-service` object containing `display-v2`.

Therefore, to revert to the old values, you must restore the configuration source content and apply the appropriate reload mechanism. Deployment history is not a versioned backup of ConfigMaps or Secrets.

### 11.3. Rolling back after releasing a versioned source

If an earlier revision references a separate ConfigMap that still exists with intact contents, reverting to that Pod template can bring new Pods back to the previous configuration. Inspect history before acting:

```powershell
kubectl -n training-config rollout history deployment/catalog-service
kubectl -n training-config rollout undo deployment/catalog-service
kubectl -n training-config rollout status deployment/catalog-service --timeout=180s
```

`undo` without a revision selects the previous revision retained in Deployment history. That previous revision might have been a restart, so compare configuration references rather than relying solely on revision numbers. You can also explicitly re-apply the saved, verified manifest of a known-good release.

In the lab, the initial older revisions used the mutable ConfigMap `catalog-service`. To test reproducible versioned rollback, create at least two separate ConfigMaps with preserved contents and release them sequentially. Do not assume earlier revisions from the mutable-test sequence became immutable just because you added `catalog-config-v3`.

For Secrets, also verify that the credentials referenced by the old revision are still accepted by the target system. An existing Secret whose token has been revoked is not a usable rollback target.

## 12. Operating a verifiable change rollout

A practical workflow can follow six steps:

1. **Define scope:** list modified keys, sources, consuming beans/clients, target Pods, and impact on background jobs.
2. **Choose mechanism:** refresh if a runtime-change contract exists; otherwise select an appropriate startup or release boundary.
3. **Prepare recovery:** retain the good version and referenced sources; verify older credentials remain valid if recovery relies on them.
4. **Apply incrementally:** use a canary group or appropriate replacement order; avoid changing configuration, image, and delivery mechanism simultaneously when unnecessary.
5. **Verify:** compare applied versions, health, and behavior; monitor errors, latency, and related authentication activity.
6. **Conclude:** confirm all in-scope instances have transitioned, record non-sensitive evidence, and clean up old sources according to retention rules.

You can emit logs in a format like the following once the application has actually adopted the configuration:

```text
service=catalog-service pod=catalog-service-example appliedVersion=display-v3 applyMethod=rolling-deployment result=success
```

Clearly define what produces the `success` marker and based on what check. Do not log “applied” the moment the API accepts the ConfigMap if the application has not used it yet. Pod names and version codes in logs aid correlation; avoid putting sensitive values into metrics, traces, or error messages.

Do not rely on all three Pods showing a marker as the sole proof if that marker is read directly from the source while the client still holds old values. Stronger evidence ties the marker to the object actually in use and a corresponding behavioral check.

### Consistency during transition

Refreshing across three Pods or running a rolling deployment can both create a window where multiple versions serve concurrently. If a single request must use one policy version throughout, obtain the snapshot at the start of the unit of work and pass it along the execution flow instead of reading disjoint fields multiple times.

If multiple services must agree on the same version, a broader business design is needed: attach the version to requests, maintain backward/forward compatibility, or coordinate a cutover time. Configuration Watcher and Spring Cloud LoadBalancer do not solve that consistency requirement by themselves.

## 13. Hands-on exercise comparing three application methods

Use a dedicated lab namespace and image. The filenames in this lesson are materials the learner prepares for the lab, not a requirement to use a pre-existing repository or directory layout.

### Part A: In-process refresh

1. Run three replicas with the mutable ConfigMap `display-v1`.
2. Call the endpoint on one Pod so the bean initializes; record the Pod name, JVM start time, and non-sensitive snapshot.
3. Edit to `display-v2`, wait for the file in that Pod to reflect the new data, and call the endpoint before refreshing.
4. Refresh that exact Pod, call the functional endpoint again, and record evidence that configuration changed within the same JVM.
5. Inspect the remaining two Pods to observe that an operation targeting one Pod does not update the whole service.

### Part B: Rolling restart

1. Prepare a next valid version in the ConfigMap referenced by the Deployment.
2. Run `rollout restart` and observe Pods appearing and terminating.
3. Re-establish port-forward to a new Pod and verify the applied version.
4. Note why a change in Pod name differs from an increment in the `RESTARTS` column within the same Pod.

### Part C: Releasing versioned configuration

1. Create two ConfigMaps with distinct names and preserved contents for two versions.
2. Release them sequentially by updating the reference in the Pod template while keeping the image unchanged.
3. Compare Deployment history with the configuration references and snapshots on Pods.
4. Roll back to a chosen good input set, then re-verify behavior.
5. Contrast this with running `undo` when all revisions reference the same mutable ConfigMap.

An evidence table you can use:

| Trial | Configuration source | Applied version per Pod | Did Pod/JVM change? | Behavioral check | Recovery method |
| --- | --- | --- | --- | --- | --- |
| Refresh | Updated mutable object | Recorded per Pod | No for the refreshed instance | New display limit | Restore source and refresh or replace Pods |
| Rolling restart | Currently referenced source | Recorded on new Pods | Yes | Post-startup functionality | Restore good inputs and re-apply |
| Versioned source deployment | Explicit ConfigMap name in Pod template | Recorded with released reference | Yes | Verification per release | Revert to earlier usable manifest and source |

The lab is complete when the learner can explain the mechanism that changed the value, the scope of instances that applied it, the limitations of health checks, and the prerequisites for rollback. Choosing between refresh, restart, or redeploy must rest on the lifecycle of the component consuming configuration and the ability to verify after the change.
