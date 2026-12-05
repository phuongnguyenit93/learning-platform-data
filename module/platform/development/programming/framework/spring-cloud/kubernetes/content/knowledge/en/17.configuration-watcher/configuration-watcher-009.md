# Tuning Delay to Wait for Volume Data Synchronization

In the **SPRING_CLOUD_KUBERNETES** module, Configuration Watcher helps Spring applications receive notifications when a ConfigMap or Secret changes. If an application reads configuration through a volume, there is a timing gap to account for: the Kubernetes API has already accepted the new data, yet the file inside each Pod may still contain old data. A refresh during this window can succeed at the HTTP layer without applying the new configuration.

This lesson focuses on configuring the Watcher's delay, measuring volume synchronization time, and checking the configuration the application is actually using. Examples use Spring Cloud Kubernetes **3.3.x**, verified against source tag **3.3.3**, with a Spring Boot 3.5.x application running on the JVM and a compatible Spring Cloud BOM. When using another branch, verify properties against the deployed version.

## 1. Objectives

After this lesson, you will be able to:

- Explain why a ConfigMap change event does not prove the file inside every Pod has changed.
- Configure `refreshDelay` in the right place and unit, and distinguish example values from a release's default.
- Separately measure when the volume changes and when the application uses the new configuration on each replica.
- Distinguish latency issues from mount, config source, RBAC, discovery, and refresh endpoint issues.
- Choose between dynamic refresh and Pod redeployment based on configuration update requirements.

## 2. Two Independent Processing Paths

Consider `catalog-api` reading `demo.revision` from `/etc/runtime/application.properties` mounted via a ConfigMap. When the ConfigMap updates, two paths run:

~~~mermaid
flowchart TD
    A["Update ConfigMap on Kubernetes API"] --> B["Watcher observes event"]
    A --> C["Kubelet syncs each Pod's volume"]
    B --> D["Wait refreshDelay"]
    D --> E["Send refresh notification"]
    C --> F["File in Pod contains new revision"]
    E --> G["Spring reloads configuration sources"]
    F --> G
    G --> H["Beans and behavior use new revision"]
~~~

The two arrows entering the configuration-reloading step represent two conditions that must align. The diagram does not mean the Watcher checks whether volumes are ready. If the notification arrives before the file changes, Spring can still read the old version.

According to [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically), volume updates are eventually consistent. Latency depends on the kubelet sync period and cache propagation; the default change-detection mechanism is Watch. Do not treat a fixed number as a guaranteed deadline across every cluster.

### Example of Refreshing Too Early

The table below is a hypothetical scenario measured from API update time:

| Time | Event | Outcome |
| --- | --- | --- |
| 0 s | API stores revision `r2` | ConfigMap on API is fresh |
| 0.3 s | Watcher receives change | Volume is not necessarily updated yet |
| 10.3 s | Watcher sends refresh with 10s delay | Both Pods may still read `r1` |
| 16 s | Pod A's volume switches to `r2` | File is fresh, yet Spring state may still be stale |
| 32 s | Pod B's volume switches to `r2` | Both Pods now have the fresh file |

Never assume the Watcher will emit an extra refresh simply because a volume just finished updating. Resource events on the API and volume sync operations are two separate milestones. An HTTP `200` from the refresh endpoint does not replace checking the revision actively used by the application.

## 3. Configuring the Right Watcher Property

Property used in this lesson:

~~~properties
spring.cloud.kubernetes.configuration.watcher.refresh-delay=45000
~~~

Environment variable form used by Watcher docs:

~~~yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "45000"
~~~

Place this setting inside the container running **Configuration Watcher**. Putting it solely in the `catalog-api` application Deployment has no effect on the separately running Watcher.

In [ConfigurationWatcherConfigurationProperties for version 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigurationWatcherConfigurationProperties.java), `refreshDelay` has type `Duration`; a numeric value without a suffix uses milliseconds; the default is **120000 ms**, i.e., **120 seconds**. The `10000` value shown in reference guides is merely an example setting **10 seconds**, not this version's default.

| Numeric Value | Wait Duration |
| --- | --- |
| `10000` | 10 seconds |
| `45000` | 45 seconds |
| `120000` | 120 seconds |

Declare the chosen value explicitly in manifests or deployment config for easy comparison across environments and control during version upgrades.

`refreshDelay` creates a wait before emitting notifications. It does not make kubelet sync faster, is not an HTTP timeout, and does not verify all volumes are synchronized. Nor is it the `spring.cloud.kubernetes.reload.period` polling interval of the in-app reload mechanism.

## 4. Choosing the Delay From Measurements

Let:

- `E`: time the Watcher observes the change.
- `Vᵢ`: time the file inside the `i`-th Pod contains the target revision.
- `D`: Watcher delay.
- `M`: buffer margin for jitter and measurement error.

A conservative design guideline is:

~~~text
D >= time waiting for the slowest Pod to receive the new file, measured from E + M

For a single update:
D >= max(0, max_i(V_i - E)) + M
~~~

This is reasoning for choosing configuration, not a synchronization verification algorithm inside the Watcher. Notification dispatch and refresh execution time add further delay before configuration takes effect.

Measure across multiple updates, multiple nodes, and varied load levels. With sufficient samples, pick a high percentile of the slowest Pod time per update, then add a safety margin. With just a few lab samples, use the observed maximum for experimentation only; do not call it a statistically significant p99.

Illustrative data **example**, not benchmark results:

| Update Run | Pod A Has New File | Pod B Has New File | Slowest Pod |
| --- | --- | --- | --- |
| 1 | 12 seconds | 19 seconds | 19 seconds |
| 2 | 18 seconds | 32 seconds | 32 seconds |
| 3 | 29 seconds | 38 seconds | 38 seconds |
| 4 | 24 seconds | 31 seconds | 31 seconds |

If measured starting just before sending the API update, those figures also include API write time and thus serve as a conservative estimate for elapsed time since `E`. With this sample set, `45000 ms` is a candidate for testing, providing roughly 7 seconds of margin over the slowest observed sample. It does not yet prove safety for production.

Evaluate two competing requirements together:

1. Long enough to avoid reading stale files.
2. Fast enough to meet the configuration update turnaround acceptable to the business.

If a 5-second rollout is required while volumes regularly take tens of seconds, lowering the delay to 5 seconds does not solve the conflict. Revisit the configuration delivery mechanism or use a deployment workflow with revision verification.

Re-measure after changing node pools, kubelet configuration, replica counts, or config reading mode. Never treat one Pod's timing as representative of the entire Deployment.

## 5. Preparing the Lab

The lab uses the following names:

| Component | Name or Value |
| --- | --- |
| Namespace | `sck-lab` |
| Deployed Watcher Deployment | `configuration-watcher` |
| Application, Service, ConfigMap | `catalog-api` |
| Application replicas | 2 |
| Application container | `app` |
| Config file inside container | `/etc/runtime/application.properties` |
| Observation endpoint | `GET /demo/config` |
| Internal refresh endpoint | `POST /actuator/refresh` |

Prerequisites before starting:

- A running Watcher 3.3.x watching namespace `sck-lab`.
- Watcher's ServiceAccount has `get`, `list`, `watch` permissions on ConfigMaps and required discovery permissions to find instances. If Secret watching is enabled, grant Secret permissions within the required scope.
- Watcher can call each instance's refresh endpoint over the internal network.
- The JVM application includes Spring Web, Actuator, and Spring Cloud Context; Context can be pulled in via `spring-cloud-starter`. Manage versions with compatible Spring Boot and Spring Cloud BOMs.
- The lab application image includes `cat` to read files via `kubectl exec`. For distroless images, prepare an equivalent inspection method via a utility container mounting the same volume.
- Two replicas are Ready. To compare across nodes, check placement with `kubectl get pods -o wide`.

These assumptions isolate the experiment to volume latency; no broker is needed. The lesson uses HTTP rather than deploying Spring Cloud Bus.

Per [Configuration Watcher 3.3 docs](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#_http_implementation), HTTP is the default method: the Watcher uses DiscoveryClient to find instances and POSTs to the refresh endpoint. The example reuses `catalog-api` for both ConfigMap and Service to keep target mapping simple.

## 6. Application Reading the File and Exposing the Revision

### Static Application Configuration

Place in `application.yml` packaged inside the application:

~~~yaml
spring:
  application:
    name: catalog-api
  config:
    import: "file:/etc/runtime/application.properties"

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
~~~

Per [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#importing-additional-data), `spring.config.import` loads external files. The example uses a mandatory path to detect missing volume mounts early.

Do not set `DEMO_REVISION` or command-line arguments overriding `demo.revision` during the experiment. A higher-precedence source can mask the value coming from the file.

### Observation Endpoint

Place the following class in a package scanned by the Spring Boot application:

~~~java
package example.catalog;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RefreshScope
public class ConfigProbeController {

    @Value("${demo.revision}")
    private String revision;

    @Value("${HOSTNAME:local}")
    private String pod;

    @GetMapping("/demo/config")
    public Map<String, String> config() {
        return Map.of("pod", pod, "revision", revision);
    }
}
~~~

The endpoint returns values injected into the bean, checking what Spring actively uses. Reading the file with `cat` checks a different layer.

[Spring Cloud Context 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#refresh-scope) describes how `@RefreshScope` beans are recreated upon next use after refresh clears the scope cache. After a refresh notification, call the observation endpoint to see the re-initialized bean's values.

Keep the management endpoint internal and apply appropriate access controls. If the cluster enforces authentication, the Watcher must make valid authenticated calls; increasing delay cannot fix authentication failures.

### Initial ConfigMap

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api
  namespace: sck-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.properties: |
    demo.revision=r1
~~~

The label opts the source into the Watcher's notification flow in the 3.3.x example. If a separate informer filter is enabled, also satisfy the label selector the Watcher uses.

### Application Deployment and Service

Replace `YOUR_REGISTRY/catalog-api:lab` with the image built with the configuration and controller above:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: sck-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: app
          image: YOUR_REGISTRY/catalog-api:lab
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/runtime
              readOnly: true
      volumes:
        - name: runtime-config
          configMap:
            name: catalog-api
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: sck-lab
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Mount the entire `/etc/runtime` directory; do not use `subPath`. Do not add another API source for the same `demo.revision`: this lesson specifically observes Spring reading data from the volume.

## 7. Setting Delay and Confirming Baseline

The following commands use PowerShell and the prepared lab environment. Set the 45-second candidate:

~~~powershell
kubectl -n sck-lab set env deployment/configuration-watcher SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY=45000

kubectl -n sck-lab rollout status deployment/configuration-watcher
kubectl -n sck-lab rollout status deployment/catalog-api
kubectl -n sck-lab get pods -l app=catalog-api -o wide
~~~

With GitOps, edit the source manifest and sync. `set env` fits quick experiments; prevent a controller from reverting the value mid-measurement.

Changing the environment variable triggers a Watcher rollout. Wait for the Watcher to become Ready before updating the ConfigMap. Do not include the Watcher's startup phase in measurement samples.

If logs are needed to pinpoint when changes are observed, you can temporarily enable:

~~~powershell
kubectl -n sck-lab set env deployment/configuration-watcher LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_CONFIGURATION_WATCHER=DEBUG

kubectl -n sck-lab rollout status deployment/configuration-watcher
kubectl -n sck-lab logs deployment/configuration-watcher --timestamps --since=5m
~~~

Exact log messages vary across versions. Look for records of source change detection, instance discovery, and refresh dispatch.

### Accessing Each Pod

In the first PowerShell terminal:

~~~powershell
$podA = kubectl -n sck-lab get pods -l app=catalog-api -o jsonpath='{.items[0].metadata.name}'
kubectl -n sck-lab port-forward ("pod/" + $podA) 18081:8080
~~~

In the second terminal:

~~~powershell
$podB = kubectl -n sck-lab get pods -l app=catalog-api -o jsonpath='{.items[1].metadata.name}'
kubectl -n sck-lab port-forward ("pod/" + $podB) 18082:8080
~~~

In the third terminal:

~~~powershell
Invoke-RestMethod http://localhost:18081/demo/config
Invoke-RestMethod http://localhost:18082/demo/config
~~~

Both responses must report `r1` with distinct Pod names. Keep port-forwards active throughout the measurement run. If a Pod is replaced, re-establish forwarding and start a fresh run.

Calling through a Service or Spring Cloud LoadBalancer can send multiple requests to the same instance. Hence each Pod must be checked individually. Health `UP` or Pod `Ready` does not prove revisions are uniform.

## 8. Updating and Measuring Both State Layers

In the third terminal, capture the start timestamp and apply `r2`. The here-string is piped directly to `kubectl`, avoiding intermediate files:

~~~powershell
$updateStarted = [DateTimeOffset]::UtcNow

@'
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api
  namespace: sck-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.properties: |
    demo.revision=r2
'@ | kubectl apply -f -

$apiCommandFinished = [DateTimeOffset]::UtcNow
$updateStarted.ToString("o")
$apiCommandFinished.ToString("o")
~~~

The actual API write occurred between those timestamps. `updateStarted` gives a conservative baseline before the update; it is not the exact Watcher event timestamp.

Immediately afterward, run the observation loop in the same terminal:

~~~powershell
$pods = (kubectl -n sck-lab get pods -l app=catalog-api -o json | ConvertFrom-Json).items.metadata.name
$portsByPod = @{}

foreach ($port in @(18081, 18082)) {
    $probe = Invoke-RestMethod -Uri ("http://localhost:" + $port + "/demo/config")
    $portsByPod[$probe.pod] = $port
}

$volumeSeen = @{}
$appSeen = @{}
$deadline = [DateTimeOffset]::UtcNow.AddSeconds(180)

do {
    foreach ($podName in $pods) {
        $fileText = kubectl -n sck-lab exec $podName -c app -- cat /etc/runtime/application.properties
        $fileReadOk = $LASTEXITCODE -eq 0
        $elapsed = [math]::Round(([DateTimeOffset]::UtcNow - $updateStarted).TotalSeconds, 1)

        if ($fileReadOk -and (($fileText -join "`n") -match '(?m)^demo\.revision=r2\r?$')) {
            if (-not $volumeSeen.ContainsKey($podName)) {
                $volumeSeen[$podName] = $elapsed
                "volume: pod=$podName revision=r2 observedAfter=$($elapsed)s"
            }
        }

        if (-not $portsByPod.ContainsKey($podName)) {
            throw "Pod changed or port-forward does not match: $podName"
        }

        try {
            $uri = "http://localhost:" + $portsByPod[$podName] + "/demo/config"
            $live = Invoke-RestMethod -Uri $uri -TimeoutSec 3 -ErrorAction Stop

            if ($live.pod -ne $podName) {
                throw "Unexpected Pod identity"
            }

            if ($live.revision -eq "r2" -and -not $appSeen.ContainsKey($podName)) {
                $elapsed = [math]::Round(([DateTimeOffset]::UtcNow - $updateStarted).TotalSeconds, 1)
                $appSeen[$podName] = $elapsed
                "application: pod=$podName revision=r2 observedAfter=$($elapsed)s"
            }
        }
        catch {
            "probe failed for pod=$podName : $($_.Exception.Message)"
        }
    }

    if ($volumeSeen.Count -eq $pods.Count -and $appSeen.Count -eq $pods.Count) {
        break
    }

    Start-Sleep -Seconds 2
} while ([DateTimeOffset]::UtcNow -lt $deadline)

foreach ($podName in $pods) {
    [pscustomobject]@{
        Pod = $podName
        VolumeObservedSeconds = $volumeSeen[$podName]
        ApplicationObservedSeconds = $appSeen[$podName]
    }
}
~~~

The sampling interval is 2 seconds plus command execution time. This captures **first-observed** times, not millisecond-accurate measurements. Blank cells in the output table mean the corresponding state was not confirmed before the timeout.

Fill a table from real measurements:

| Pod | Time Until File Shows `r2` | Time Until App Returns `r2` | Did UID/Restarts Change? |
| --- | --- | --- | --- |
| Pod A | Fill measurement | Fill measurement | Fill observation |
| Pod B | Fill measurement | Fill measurement | Fill observation |

Verify further with `kubectl -n sck-lab get pods -l app=catalog-api`. If the application restarted or a Pod was replaced, the new revision may have come from startup loading; do not use such a run as proof of dynamic refresh.

With a 45-second delay, the experimental expectation is that the file updates before the application receives the refresh. The time until the app returns `r2` also includes discovery, HTTP dispatch, refresh processing, and the next polling probe.

## 9. Interpreting Results and Testing Another Delay

| File Inside Pod | App Endpoint | Initial Interpretation |
| --- | --- | --- |
| `r1` | `r1` | New data has not reached the volume yet or mount is wrong |
| `r2` | `r1` | Possible premature refresh, missed refresh, or misconfigured bean/source |
| `r2` | `r2` | This Pod has converged; check remaining Pods |

You can try a follow-up run with `1000 ms` to increase the chance of reproducing an early refresh. Change only one variable at a time, wait for the Watcher to become Ready, and use a fresh revision such as `r3`. Update the expected revision in the observation loop as well.

A short delay does not guarantee failure on every run: the volume may happen to sync quickly that time. Rely on the actual ordering of observed milestones. Avoid firing rapid consecutive updates while measuring, as it becomes hard to tell which revision each notification read.

If the file is already updated while the endpoint stays stale, you can diagnose with a manual refresh after confirming the volume:

~~~powershell
Invoke-RestMethod -Method Post -Uri http://localhost:18081/actuator/refresh
Invoke-RestMethod http://localhost:18081/demo/config
~~~

If Pod A subsequently returns the new revision, the result points to timing or the automated notification path. Check logs to distinguish them. A run involving a manual refresh no longer proves the automated Watcher flow.

Once a candidate value is found, repeat with fresh revisions, representative load, and sufficient samples. Report how many Pods converged, the maximum observed time, and any budget overruns—rather than reporting averages alone.

## 10. Failures That Cannot Be Fixed by Increasing Delay

### subPath Mounts or Environment Variables

Kubernetes explicitly states that ConfigMaps mounted via `subPath` do not receive automatic updates; values injected as environment variables also require a Pod restart to update. Waiting longer does not change these delivery mechanics. See [ConfigMap update limits](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

For Secrets, similar `subPath` limits are described in [Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod). When observing Secrets, use non-sensitive version markers or appropriate checks; never print secret values to measure latency.

### Watcher Misses Events or Finds No Instances

Check labels, namespaces, RBAC permissions, Service name mapping, and Ready endpoints. Without valid notifications, waiting longer cannot produce a refresh.

Grant permissions strictly for the resources and namespaces truly required. An application reading a volume does not mean it should call the Kubernetes API itself; Watcher API permissions and application file consumption are two separate concerns.

### Refresh Endpoint Cannot Be Called

HTTP `401/403` requires checking access permissions; `404` requires checking classpath, exposure, path, and management port; timeouts require checking connectivity and NetworkPolicies. Do not misread these errors as proof the volume needs more time.

### Misconfigured Source or Bean Lifecycle

A file that updates while properties remain stale may be overridden by environment variables, profiles, or another source. A plain singleton `@Value` field is not re-injected simply because a file changed.

If configuration feeds into a cache or startup-created client, a simple observation endpoint is not enough to prove business logic switched. Inspect where values are actually consumed.

### Multiple Resources Updated Close Together

Separate updates to ConfigMap A and Secret B do not form an atomic transaction across both resources and all Pods merely because of a delay. Nor does this property promise event coalescing or guarantee every intermediate revision is observed by the app.

If values must transition together, design a shared revision with compatibility checks, or use version-named resources combined with rollouts. For immutable ConfigMaps, in-place updates are not an applicable deployment path.

## 11. Operations and Feature Selection

Track non-sensitive revisions per instance: expected revision, number of converged Pods, and convergence latency. Never use a single load-balanced response to conclude an entire Deployment updated.

Large delays increase wait time after edits. Under frequent updates, monitor load and Watcher processing queues; do not infer event deduplication or cancellation from the delay property alone.

If a configuration change can break contracts between replicas, design backward compatibility during the transition window. Readiness probes can be extended with business criteria when needed, though default probes do not inspect configuration revisions.

Use the Watcher when applications must change configuration at runtime, relevant beans support refresh, and operations accepts the measured convergence window. If configuration only changes at release time, rollouts with versioned config are often simpler. For clients that do not refresh safely, a controlled restart is usually easier to verify than continually raising the delay.

Do not add Spring Cloud LoadBalancer or DiscoveryClient into the application simply to wait on volumes. In this HTTP flow, the Watcher uses discovery to find targets; application library choices should still follow actual needs.

## 12. Self-Check

1. **The API already has `r2`, yet the file inside the Pod is still `r1`. Will an immediate refresh definitely apply `r2`?**  
   No. When reading from a volume, Spring can still read the stale file.

2. **Does setting `SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY=45` mean 45 seconds?**  
   In the 3.3.3 example, unitless numbers are interpreted as milliseconds. Use `45000` for 45 seconds.

3. **Does one Pod returning the new revision prove the whole Service is synchronized?**  
   No. You must inspect every replica and identify which Pod served each request.

4. **The file updated, manual refresh updates the app, yet the automated flow fails. What should you inspect?**  
   Compare the refresh timestamp against the file update timestamp, and check discovery, networking, endpoint, and Watcher logs.

5. **With a `subPath` mount, waiting 5 minutes still shows no change—should you increase the delay further?**  
   Switch mount type or redeploy Pods using a proper mechanism; delay cannot overcome `subPath` limits.

6. **Does picking 45 seconds after a few measurements give an absolute guarantee?**  
   No. It is an operational candidate that must be validated with representative data and monitored whenever the environment changes.

Completion criteria for the exercise are confirming the new revision in both the file and the behavior of every Pod, and explaining the timestamps and rationale behind the chosen delay. Receiving HTTP success or seeing the ConfigMap change on the API alone does not meet those criteria.
