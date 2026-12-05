# Pod Restarts Repeatedly Due to Probe or Configuration Errors

In the **Troubleshooting** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, this lesson explains how to find why a Spring application keeps restarting on Kubernetes. The focus is on probes, ConfigMap/Secret configuration, and Kubernetes API permissions, while clarifying impacts on `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher.

The running scenario is the `orders` service in the `sck-lab` namespace. Illustrative commands use PowerShell and assume you have read permissions for workloads in this namespace. Configuration snippets are meant to be merged into your corresponding application and Deployment; they are not a complete project or prebuilt application image.

After this lesson, you should be able to:

- Determine whether the container was stopped by kubelet due to a probe or exited on its own inside the Spring process.
- Read Events, termination status, and logs from the previous run to gather evidence.
- Fix the right probe path, startup budget, config source, or RBAC.
- Verify the application is stable, serves traffic, and stops accumulating restarts after changes.

## 1. Understand the Symptom Correctly Before Fixing

Operators often say "Pod restart", whereas kubelet typically restarts the **container inside the same Pod**. The Pod keeps its old UID and the container's `restartCount` increments. When a Deployment creates a replacement Pod, the new Pod gets a new UID; the new Pod's counter does not continue from the old counter. `CrashLoopBackOff` describes the backoff delay between restart attempts; it neither names the root cause nor represents a separate Pod phase. [Pod Lifecycle — Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)

Classify from evidence:

| Symptom | First investigation direction |
| --- | --- |
| Events show `Liveness probe failed`, followed by container killed | Liveness path, port, timeout, and response content |
| Events show repeated `Startup probe failed` then container killed | Startup endpoint or actual startup duration |
| `Readiness probe failed`, Pod NotReady, yet restarts do not increase | Traffic-serving readiness; look elsewhere for any restarts |
| Log ends with property binding error, missing placeholder, or bean creation failure | Configuration Spring actually received |
| `CreateContainerConfigError`, missing Secret/key message | Kubernetes has not created the container yet; Spring hasn't run |
| `FailedMount` | Volume, referenced ConfigMap/Secret, or mount mechanism |
| `lastState.terminated.reason=OOMKilled` | Memory; do not immediately blame probes |
| Old Pod disappears, new UID appears | Rollout, eviction, or controller creating a new Pod |

A container can hit consecutive errors. For example, fixing a missing Secret lets Java start, after which a wrong-port liveness probe surfaces. Always re-confirm the current cause after each change.

## 2. Three Probes Answer Three Different Questions

| Probe | Question to answer | When failing past threshold |
| --- | --- | --- |
| `startupProbe` | Has the application completed initial startup? | Container is killed; restarted per restart policy |
| `livenessProbe` | Is the process stuck in a state needing a restart? | Container is killed; restarted per restart policy |
| `readinessProbe` | Is this instance ready to receive requests? | Instance marked unready; container keeps running |

When a startup probe is present, kubelet holds off executing liveness and readiness probes until the startup probe succeeds. Readiness failure **does not directly restart the container**, nor does it delay liveness if you have not configured a startup probe. [Liveness, Readiness, and Startup Probes — Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

Example reasoning:

- `orders` needs about 70 seconds to open its HTTP server; liveness starts too early and kills the process before that mark: consider a startup probe.
- Spring exits after 4 seconds because `server.port=eighty`: increasing probe delays will not fix that bug.
- The app keeps running, yet one serving condition is unmet: readiness is more appropriate than forcing every instance to restart.

## 3. Collect Evidence Before Modifying the Workload

### 3.1. Pick the Right Pod and Container

Check the current context, then fetch the actual Pod name:

```powershell
kubectl config current-context

$ns = 'sck-lab'
kubectl -n $ns get pods -l app=orders -o wide

# Replace with the Pod name observed above.
$podName = 'orders-7c9b6b5d8f-abcde'
$containerName = 'orders'

$podSnapshot = kubectl -n $ns get pod $podName -o json | ConvertFrom-Json
$podSnapshot.metadata.uid
$podSnapshot.status.containerStatuses |
    Select-Object name, restartCount, state, lastState
```

Read `state` alongside `lastState.terminated`, especially `reason`, `exitCode`, `startedAt`, and `finishedAt`. In multi-container Pods, do not mistake a sidecar's restarts for the application container. If the app container has not been created yet, also check init containers in `status.initContainerStatuses`.

### 3.2. Correlate Events with Current and Previous Logs

```powershell
kubectl -n $ns describe pod $podName
kubectl -n $ns get events --field-selector "involvedObject.name=$podName" --sort-by=.lastTimestamp

kubectl -n $ns logs $podName -c $containerName --timestamps --tail=200
kubectl -n $ns logs $podName -c $containerName --previous --timestamps --tail=200
```

`--previous` fetches logs from the prior container run inside that Pod. It is helpful when current logs show only the Spring banner because the container just restarted. If no prior run exists, the command may report no previous container logs. Replacement Pods require querying centralized logs by old UID/time range. [Debug Running Pods — Kubernetes](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/)

An investigation note can be as concise as:

```text
Pod UID: 9d...; container: orders
restartCount: 6 -> 7, same UID
09:10:12: HTTP server starts initializing
09:10:20: Liveness probe failed: connection refused
09:10:40: Container orders failed liveness probe, will be restarted
Previous log: no config binding errors; startup not yet finished
Hypothesis: liveness cut off startup prematurely
```

This is illustrative data. Conclusions must rest on real chronological order; a single isolated `Unhealthy` line does not prove a probe caused restarts.

### 3.3. Do Not Treat Exit Code as the Sole Answer

`exitCode=1` only means the process exited with an error. `137` usually correlates with SIGKILL, yet does not prove OOM on its own. Combine exit codes with termination reasons, Events, and logs; a process can also be killed after exceeding its shutdown grace period.

If the reason is `OOMKilled`, shift to investigating memory: Java heap, metaspace, direct buffers, thread stacks, and container limits. CPU throttling can slow down startup or probes. Raising timeouts cannot cure insufficient memory. [Resource Management for Pods and Containers — Kubernetes](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)

## 4. Branch A: Kubelet Restarts the Container Due to a Probe

### 4.1. Check the Exact Endpoint, Port, and Protocol

For HTTP probes, inspect the configuration on the **failing Pod**, because the Deployment may have been updated after that Pod was created:

```powershell
$containerSpec = $podSnapshot.spec.containers |
    Where-Object { $_.name -eq $containerName }
$containerSpec.livenessProbe | ConvertTo-Json -Depth 8
$containerSpec.readinessProbe | ConvertTo-Json -Depth 8
$containerSpec.startupProbe | ConvertTo-Json -Depth 8
```

Kubelet normally sends HTTP probes to the Pod IP directly, bypassing Ingress and Services. Thus, a working Ingress does not prove probes are right. Declaring `containerPort: 8080` also does not make Spring listen on 8080. HTTP probes treat status codes from 200 up to below 400 as success; avoid login redirects because they can mask problems. [Configure Probes — Kubernetes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)

| Probe result | What to check next |
| --- | --- |
| `connection refused` | Server hasn't opened the port, wrong port, or bound only to loopback |
| HTTP 404 | Wrong path, context path, uncreated health group, or missing Actuator |
| HTTP 401/403 | Security filter blocking health endpoints |
| HTTP 503 | Health group reports unhealthy; inspect the matching indicator |
| Timeout | CPU, GC, thread starvation, networking, or slow dependency checks |
| TLS error | `scheme`, TLS config, and actual port mismatch |

To inspect live responses while the container is still running:

```powershell
# Keep this command running in the first terminal.
kubectl -n $ns port-forward pod/$podName 18080:8080
```

In a second terminal:

```powershell
curl.exe -i --max-time 3 http://127.0.0.1:18080/livez
curl.exe -i --max-time 3 http://127.0.0.1:18080/readyz
```

Port-forward helps verify HTTP content and paths. It does not reproduce the full kubelet-to-Pod network path; if this test succeeds while probes still time out, check bind addresses, CNI, policies, and sidecars per evidence. Minimal images do not need `curl` installed to use this method.

### 4.2. Separate Spring Boot Health Groups

The application needs Spring Boot Web and Actuator. Example configuration for an app supporting Kubernetes health groups:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

`add-additional-paths` exposes `/livez` and `/readyz` on the main application port. This is especially useful when the management server runs on a separate port: health on the management port could still respond even if the request-serving port fails. Permit kubelet access to just those two paths in your security chain; never open all Actuator endpoints to fix 401/403 errors. [Kubernetes Probes — Spring Boot 3.5](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

Do not point liveness at aggregate health just because `/actuator/health` is easy to remember. Aggregate health may include databases, Redis, or discovery. A transient Kubernetes API or database outage should not restart every instance.

Liveness should reflect instance liveness. Add external dependencies to readiness only when pulling instances out of traffic genuinely helps; if every replica depends on the same database, marking all of them NotReady can take down all serving capacity. [Checking External State With Kubernetes Probes — Spring Boot](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.external-state)

### 4.3. Allocate a Dedicated Budget for Startup

The snippet below goes inside `spec.template.spec.containers[]` of the Deployment:

```yaml
name: orders
ports:
  - name: http
    containerPort: 8080
startupProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

In this example, `36 × 5 = 180` seconds is an approximate planning startup budget, not a guarantee the container is always killed at exactly second 180. Choose thresholds from observed slow startup times plus margin. A passing startup probe simply hands monitoring over to liveness/readiness; the app might still not be ready for traffic yet. [Configure Probes — Kubernetes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)

These numbers are illustrative. If an app normally starts in 20 seconds and suddenly takes 5 minutes, investigate why that changed rather than endlessly raising thresholds. Probes also cannot keep alive a JVM that already exited due to a configuration error.

## 5. Branch B: Configuration Prevents the Application from Starting

### 5.1. Determine Whether Failure Occurs Before or After Java Starts

| Timing | Example | Where to find evidence |
| --- | --- | --- |
| Before container creation | `secretKeyRef` points to nonexistent mandatory key | Pod Events, waiting reason |
| During volume prep | Wrong ConfigMap name or mount failure | Events containing `FailedMount` |
| When Spring reads config | Invalid YAML, missing imported file | Java logs |
| During property binding | `server.port=eighty`, invalid data type | Binding error and property name in logs |
| During bean creation | Missing required placeholder, bad URL, auth failure | Root exception and `Caused by` chain |
| When reading Kubernetes API | 403, wrong namespace, or API timeout | Kubernetes client logs, resource name, and operation |

A missing mandatory Secret can prevent the container from ever being created; in that case there are no Spring logs to read yet. Do not lump every missing-config error under the `CrashLoopBackOff` label. [Secrets — Kubernetes](https://kubernetes.io/docs/concepts/configuration/secret/)

### 5.2. Map Configuration Sources

Before editing a value, record where it comes from:

| Delivery method | Who fetches the data? | Investigation direction |
| --- | --- | --- |
| `env`, `envFrom` | Kubernetes prepares container environment | References, keys, and when Pod was created |
| ConfigMap/Secret volume | Kubelet mounts data | Volume name, `mountPath`, import path |
| Spring Cloud Kubernetes PropertySource | Application client calls API | Import, source name, namespace, ServiceAccount |
| JVM flags/custom env vars | Spring Boot reads at startup | Overriding sources and data types |

Do not assume editing a ConfigMap will beat an environment variable for the same property. Spring Boot has a configuration source precedence order; check active profiles, command-line arguments, and environment variables. Full YAML files should be imported as config files, whereas directories containing one property per file use the `configtree:` model. [Externalized Configuration — Spring Boot](https://docs.spring.io/spring-boot/reference/features/external-config.html)

Example mounting a ConfigMap containing a file:

```yaml
# ConfigMap section.
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config
  namespace: sck-lab
data:
  application.yml: |
    server:
      port: 8080
    orders:
      retry-limit: 3
```

Corresponding snippets in the Pod template:

```yaml
spec:
  containers:
    - name: orders
      env:
        - name: SPRING_CONFIG_ADDITIONAL_LOCATION
          value: "file:/etc/orders/"
      volumeMounts:
        - name: orders-config
          mountPath: /etc/orders
          readOnly: true
  volumes:
    - name: orders-config
      configMap:
        name: orders-config
```

This is a Spring Boot file-mount reading path. It does not require the app to call the Kubernetes API for the ConfigMap. Additional locations supplement default locations; the trailing `/` matters when specifying a directory. The example intentionally treats this config as mandatory, so `optional:` is omitted.

### 5.3. If Using Spring Cloud Kubernetes to Read the API

With the Config Data mechanism supported by your library version, source discovery config can look like:

```yaml
spring:
  application:
    name: orders
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        name: orders-config
        namespace: sck-lab
        fail-fast: true
```

Place source-locator settings in existing application config or startup environment, not solely inside the unreadable ConfigMap itself. Pick the Config starter matching Kubernetes Java Client or Fabric8 and your active BOM. Never mix legacy bootstrap and Config Data imports in the same application. [Kubernetes PropertySource Implementations — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html)

`fail-fast=true` lets config-loading failures fail startup. If retries are enabled, check activation conditions and dependencies for your version; include retry duration in the startup budget. Bounded retries help transient outages, whereas 403 errors or wrong source names must have their root cause fixed. Disabling fail-fast does not prove the app has all mandatory configuration. [ConfigMap PropertySource — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html)

## 6. Branch C: ServiceAccount or RBAC Mismatch

Your admin account succeeding with `kubectl get configmap` does not prove the application can read the data. First retrieve the ServiceAccount of the **failing Pod**:

```powershell
$saName = $podSnapshot.spec.serviceAccountName
$saName
$saIdentity = "system:serviceaccount:" + $ns + ":" + $saName

kubectl auth can-i get configmaps/orders-config -n $ns --as=$saIdentity
kubectl auth can-i list configmaps -n $ns --as=$saIdentity
```

`--as` requires the caller to have impersonation rights. If impersonation is denied, the output does not answer what the ServiceAccount is allowed to do; ask an authorized operator to run the check rather than concluding the app lacks read permissions. [kubectl auth can-i — Kubernetes](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

Read the API error for the actual verb/resource/namespace, then check Roles and RoleBindings. For a client listing ConfigMaps in a namespace, a Role granting only named `get` is insufficient. `watch` permissions apply to whichever component watches changes; Watcher's ServiceAccount may differ from the application's ServiceAccount.

For Secrets, do not open API read permissions just to silence errors: determine whether the app uses volumes or Secret PropertySource. Spring Cloud Kubernetes has separate settings for reading Secrets via API; `list` on Secrets can allow reading data across many Secrets in the namespace. [Secrets PropertySource — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html)

Fixes must match the feature actually used:

- Config via mounted files: fix volume/import; the app needs no API permissions just to read those files.
- ConfigMap PropertySource via API: grant needed read verbs in the right namespace.
- `DiscoveryClient`: check discovery resources queried by your client type/version.
- Configuration Watcher: check the separate controller's identity and watch permissions.

Never grant `cluster-admin` to the app to solve config-reading failures. After fixing a RoleBinding, verify both the previously 403 operation and the next startup.

## 7. Config Changes, Refresh, and Restart Are Different Actions

ConfigMaps exposed as environment variables do not automatically update a running process's environment. ConfigMap volumes update via Kubernetes sync mechanisms; `subPath` mounts do not receive updates that way. Changed files on disk also do not prove Spring beans picked up the new values. [ConfigMaps — Kubernetes](https://kubernetes.io/docs/concepts/configuration/configmap/)

Configuration Watcher can emit refresh notifications when matching ConfigMaps/Secrets change. With HTTP notifications, verify the controller finds the right instances, calls the refresh endpoint, and the app supports refreshing the target values. With file mounts, account for projection lag onto the volume. A successful refresh does not mean every resource such as HTTP connectors or connection pools rebuilt against the new config. [Configuration Watcher — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html)

When investigating restart loops right after a config update, build a timeline table:

| Milestone | What to record |
| --- | --- |
| Config changed | Resource name, namespace, `resourceVersion`, or internal config revision |
| Watcher processed | Target instance, timestamp, response code; never record Secret values |
| App received change | Refresh/rebind logs or bean recreation failures |
| Probe failed | Probe type and timestamp |
| Process stopped | Reason, exit code, UID, and `restartCount` |

Do not conclude "Watcher restarted the Pod" simply because two events occurred close together. The app may have failed after refresh, or a deployment tool may have updated the Pod template and triggered a rollout.

When a property requires restarting the process, run a controlled rollout after fixing the source:

```powershell
kubectl -n $ns rollout restart deployment/orders
kubectl -n $ns rollout status deployment/orders --timeout=240s
```

`rollout undo` restores the Pod template to an earlier revision; it does not automatically roll back contents of a referenced mutable ConfigMap/Secret. Full rollback requires restoring the right config revision or using versioned resource names. [Deployments — Kubernetes](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

## 8. Impact on DiscoveryClient and Spring Cloud LoadBalancer

In standard Kubernetes Service routing, readiness determines which endpoints are ready to receive traffic. Readiness is not a firewall blocking every request to a Pod IP.

When callers report "no instances" or LoadBalancer finds no target, check readiness and discovery data before tuning client-side retries:

```powershell
kubectl -n $ns get pods -l app=orders
kubectl -n $ns get service orders
kubectl -n $ns get endpointslices -l kubernetes.io/service-name=orders -o yaml
```

Cross-check the Service selector against Pod labels, target port, endpoint addresses, and `conditions.ready`. Instance querying/filtering also depends on `DiscoveryClient` type, unready-address options, and client-side caching. Never enable including unready instances just to hide startup failures. [DiscoveryClient for Kubernetes — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

Spring Cloud Kubernetes is not required for kubelet to run probes; Spring Boot Actuator and Pod specs handle that. Include Config PropertySource, `DiscoveryClient`, LoadBalancer, or Watcher in your design only when the application needs those respective features. Kubernetes Service DNS and volume configuration may already satisfy a simple deployment.

## 9. Practice Distinguishing Three Scenarios

Use a lab namespace and a working `orders` Deployment with Actuator and the probes from section 4. After each Pod template change, fetch the new Pod name and UID before comparing restarts. Change only one factor per trial.

### Scenario 1: Liveness Uses Wrong Path

Run:

```powershell
kubectl -n $ns edit deployment/orders
```

Change only `livenessProbe.httpGet.path` from `/livez` to `/livez-does-not-exist`; keep the startup probe right.

Observe the new Pod:

1. Startup probe passes.
2. Liveness receives 404; Events record repeated failures.
3. Past threshold, kubelet kills the container; `restartCount` increments under the same UID.

Restore the path to `/livez`, watch the rollout, and verify the new Pod stabilizes. The bug belonged to the probe contract; neither ConfigMap nor RBAC needed changes.

### Scenario 2: Spring Exits Due to Invalid Config Type

Set an environment variable overriding the port:

```powershell
kubectl -n $ns set env deployment/orders SERVER_PORT=eighty
```

Inspect logs and `--previous` of the new Pod. Expected clue is a failure binding `server.port` to an integer; the process may exit before health endpoints ever appear. Do not raise the startup budget to treat this error.

Recover:

```powershell
kubectl -n $ns set env deployment/orders SERVER_PORT=8080
kubectl -n $ns rollout status deployment/orders --timeout=240s
```

If the Deployment originally lacked `SERVER_PORT`, remove the variable to hand control back to the original config source:

```powershell
kubectl -n $ns set env deployment/orders SERVER_PORT-
```

### Scenario 3: Only Readiness Fails

Use `kubectl edit deployment/orders` to change only `readinessProbe.httpGet.path` to `/readyz-does-not-exist`. Keep liveness and startup right.

After startup finishes, the new Pod is NotReady while the container keeps running. With no other faults present, `restartCount` does not increase because of readiness. Inspect the EndpointSlice and call the health endpoint directly via port-forward to see the difference between a live process and Service traffic eligibility.

Restore the readiness path to `/readyz`. If restarts still increase during this test, return to logs/Events for an independent cause; readiness does not trigger container restarts.

## 10. Post-Fix Verification Criteria

A single HTTP 200 is not enough to confirm resolution. Verify both the workload and serving behavior:

- Record each application container's UID and initial `restartCount` after rollout; observe longer than one full probe failure cycle plus the previously failing operation.
- Confirm desired replicas are Ready, rollout completed, and Events show no related errors.
- Check `/livez` and `/readyz` on the right port; send business requests through the Service too.
- Confirm the intended config source is effective using non-sensitive data such as a config revision code; never expose Secrets via logs or Actuator.
- If refresh was used, confirm every required instance received the change. If rolled out, confirm all run the expected config revision.

Additional observation commands:

```powershell
kubectl -n $ns get pods -l app=orders -w
kubectl -n $ns rollout status deployment/orders --timeout=240s
kubectl -n $ns get endpointslices -l kubernetes.io/service-name=orders
```

Stop watching with `-w` via Ctrl+C after an adequate window. If a replacement Pod appeared, note the new UID; a counter resetting to 0 on a new Pod does not by itself prove the root cause was fixed.

## 11. Workarounds That Hide the Root Cause

| Hasty workaround | Problem | Evidence-based approach |
| --- | --- | --- |
| Increase all timeouts | Masks binding/403 bugs; slows detection of real failures | Measure startup; separate transient from permanent errors |
| Delete the Pod immediately | Destroys logs and state needed for diagnosis | Gather evidence first, fix root cause, then roll out |
| Make liveness check all dependencies | Shared outage can restart the whole fleet | Use purpose-built health groups |
| Disable fail-fast so app starts | Can put misconfigured instances into traffic | Identify mandatory config; check source and types |
| Grant cluster-wide admin permissions | Exceeds config-reading requirements | Scope permissions by actual namespace, resource, and verb |
| Assume ConfigMap file change means refresh finished | Spring may still use stale values | Verify effective values and the update mechanism |

A good diagnosis connects three things: **evidence showing why the container stopped**, **the change fixing that exact cause**, and **an observation window showing the app serves stably**. Probes, configuration, and discovery interact, yet each mechanism must be verified using its own signals.
