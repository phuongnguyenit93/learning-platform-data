# Event Watching and Periodic Polling When Supported

## 1. Before choosing a mechanism, identify which component supports it

A ConfigMap is edited at 10:00:00, yet the application only starts using the new value at 10:00:20. That latency can come from the polling interval, volume propagation, notification delivery, or bean updates. To explain it accurately, you must know who detects changes and who applies them.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Configuration Updates** chapter and focuses on two change-detection approaches:

- **Event watching (`event/watch`):** subscribing to notifications when a source changes.
- **Periodic polling (`polling`):** actively re-reading the source on a schedule and comparing state.

The phrase **“when supported”** matters greatly. Not every starter, Kubernetes client, configuration delivery path, and version provides the same modes or uses the same property names.

This lesson uses Spring Cloud Kubernetes **3.3.x** as the reference point for concrete properties. That line's documentation still describes PropertySource Reload with event and polling, yet that feature has been deprecated since the 2020.0 release; Configuration Watcher is the alternative pointed to by the documentation. Do not take examples from the legacy mechanism to infer configuration switches for the watcher. See [PropertySource Reload 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

| Component or data path | Question to answer before configuring |
| --- | --- |
| Legacy PropertySource Reload inside the app | Do your version and client still construct the corresponding event/polling detector? |
| Separately deployed Configuration Watcher | Which sources does the watcher observe, how does it notify, and which apps receive it? |
| Mounted ConfigMap/Secret files | Who updates the file, who re-reads the file, and who updates Java objects? |
| Process environment variables | Is there a plan to start new processes to pick up new values? |
| Custom watcher written by the dev team | Who handles retries, diffing, validation, and applying configuration? |

The examples below are instructions along with expected outputs, not reports from a live cluster run.

## 2. Event watching: receive a signal then check state

### 2.1. An event is not yet applied configuration

At the Kubernetes API level, a watch provides a stream of resource change notifications. Clients typically establish an initial state and maintain watching from an appropriate `resourceVersion`. These are API object change notifications, distinct from Kubernetes `Event` resources viewed with `kubectl get events`. See [Kubernetes API: Efficient detection of changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

A processing pipeline can be designed as follows:

```mermaid
flowchart TD
    A[API server stores ConfigMap or Secret change] --> B[Watch or informer receives signal]
    B --> C[Check namespace and filters]
    C --> D[Re-read relevant configuration set]
    D --> E{Did content change meaningfully?}
    E -->|No| F[Do not perform unnecessary update]
    E -->|Yes| G[Validate and apply via chosen mechanism]
    G --> H[Re-check app behavior or appliedVersion]
```

The diagram describes responsibilities to distinguish, not a claim that every implementation runs the exact same algorithm. Some components only emit notifications; others both re-read and trigger refresh.

In the Fabric8 implementation of PropertySource Reload 3.3.3, the detector creates a namespaced informer, supports label filtering, and processes updates only when the ConfigMap's `data` changes. Thus, a metadata-only update seen on the watch does not necessarily trigger a reload. See [Fabric8EventBasedConfigMapChangeDetector 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/reload/Fabric8EventBasedConfigMapChangeDetector.java).

### 2.2. Benefits and costs of watch

Watch fits well when relatively fast reaction is needed and sources change infrequently compared to scheduled re-reads. The system does not have to repeatedly ask “did it change?” every cycle only to receive identical data.

Even so, watches carry costs: persistent connections, in-memory caches, callback processing, re-establishing watches, and distributing notifications to replicas. If every Pod opens its own watchers across many namespaces and resource types, the total number of watchers can grow large.

A shared controller can reduce the number of applications directly watching sources, though it still must solve instance discovery and notification delivery. Do not count only connections to the API server while ignoring fan-out load to applications.

### 2.3. Disconnection is an operational state to handle

Do not design consumers assuming every configuration edit will be processed exactly once under all conditions. When a stream ends, reconnects, caches resync, or processes restart, the system must recover observation and reconcile current state.

Kubernetes can return `410 Gone` when the requested `resourceVersion` is too old; clients must handle this by fetching fresh state and re-establishing the watch. Do not increment `resourceVersion` arithmetically or use it as a business version number. See [Kubernetes API: handling expired watch history](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

For configuration, the central question is usually “have we converged on the currently accepted value set?” If the business requires auditing every state transition, maintain a separate release history or audit system. A configuration callback does not replace a business event queue with persistence guarantees.

## 3. Polling: reading snapshots on a schedule and comparing

### 3.1. A cycle involves more than a sleep

A poller may execute:

```text
Wait for next read cycle
    -> fetch source dataset
    -> check whether read succeeded and data is complete
    -> compare against relevant baseline
    -> if needed, validate and apply configuration
    -> record outcome
    -> schedule next cycle
```

Polling does not mean “restart every cycle.” Reading, detecting differences, and choosing an action after detecting a difference are separate steps.

In the 3.3.3 source code, `PollingConfigMapChangeDetector` schedules a task, re-reads via `PropertySourceLocator`, and invokes the update strategy only when the comparison function reports a change. See [PollingConfigMapChangeDetector 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/reload/PollingConfigMapChangeDetector.java).

`ConfigReloadUtil` also checks that matching `PropertySource`s already exist in `Environment`. Lacking a source of the watched kind, or having an incompatible source structure, does not mean the detector will build a complete configuration loading path on its own. See [ConfigReloadUtil 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/reload/ConfigReloadUtil.java).

### 3.2. Detection latency and application latency differ

Let `P` be the wait interval between reads in a simple model. If reads are fast and scheduling is steady, a change typically waits from near `0` to near `P` before being observed. This is an estimation model, not a hard SLA of Spring Cloud Kubernetes.

Example `P = 15` seconds:

```text
Read cycle:       00s                  15s                  30s
Source:          v1 ---- v2 ---- v3 ----------------------- v3
Observed sample:  v1                   v3                   v3
```

`v2` can appear and be replaced by `v3` between two reads. Polling can still converge on `v3` without ever observing `v2`. Watch must likewise be evaluated alongside recovery after interruptions; do not assume it provides a durable log of every release.

To estimate when the application actually changes behavior, add the remaining components:

```text
Application latency
≈ latency for source data to become visible
+ detection wait time
+ read and validation time
+ notification delivery time if applicable
+ consumer update time
```

With volume mounts, “readable source” means content that has appeared in the Pod's file. Reducing the polling interval to 1 second does not eliminate volume propagation latency.

### 3.3. Estimating load before reducing the interval

If there are `N` pollers, each cycle actually issues `q` API requests, and the period is roughly `P` seconds, the baseline read rate can be estimated as:

```text
R ≈ N × q / P    requests per second
```

For example, 30 applications with 3 replicas each, each replica issuing 2 requests per 15-second cycle:

```text
N = 30 × 3 = 90
R ≈ 90 × 2 / 15 = 12 requests/second
```

This is an illustrative calculation, excluding retries, relists, synchronized startup bursts, or administrative commands. Measure `q` against your real client and cache; do not assume one request corresponds to one configuration key.

If all processes poll at the exact same instant, peak load can be high even when average `R` is small. For custom mechanisms, consider staggered schedules, jitter, and backoff; for built-in libraries, use only options genuinely supported by that version.

## 4. Event and polling configuration in the still-supported legacy reload mechanism

### 4.1. Distinguishing three property groups

The names below belong to **PropertySource Reload**, not a universal configuration interface across all watchers:

| Property under `spring.cloud.kubernetes.reload` | Meaning | Default in 3.3.3 |
| --- | --- | --- |
| enabled | Enables the reload mechanism | false |
| mode | Detection method: `event` or `polling` | event |
| strategy | Action: `refresh`, `restart_context`, or `shutdown` | refresh |
| period | Interval used for polling | 15s |
| monitoring-config-maps | Watch ConfigMaps | true |
| monitoring-secrets | Watch Secrets | false |

These types and defaults appear in [ConfigReloadProperties 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/reload/ConfigReloadProperties.java).

You can combine `mode = polling` with `strategy = refresh`: check periodically and refresh when differences exist. `mode = event` does not mean Pods must restart; it only specifies detection.

### 4.2. Event-based configuration example

The following example assumes:

- A JVM project using a Spring Boot/Spring Cloud set compatible with Spring Cloud Kubernetes 3.3.x.
- A Fabric8-family Config starter is present, loading the ConfigMap as a Kubernetes `PropertySource`.
- The ServiceAccount has read and watch permissions in the target namespace.
- Consumers are designed to apply configuration on refresh.

This is an integration configuration snippet, not a complete application you can run just by copying YAML:

```yaml
spring:
  application:
    name: observer-demo
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        name: signal-demo
        namespace: config-observe-lab
        include-profile-specific-sources: false
      reload:
        enabled: true
        mode: event
        strategy: refresh
        monitoring-config-maps: true
        monitoring-secrets: false
        namespaces:
          - config-observe-lab
        enable-reload-filtering: true
```

The source must match the example's informer filter:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: signal-demo
  namespace: config-observe-lab
  labels:
    spring.cloud.kubernetes.config.informer.enabled: "true"
data:
  demo.version: v1
  demo.message: alpha
```

Config Data import and bootstrap are two loading paths to pick per project; do not enable both as “belt and suspenders.” In the example above, the source is selected explicitly by name and namespace. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

Watched namespaces and data-loading namespaces must align. Observing a ConfigMap does not mean that ConfigMap was selected as a `PropertySource` for the application.

### 4.3. Polling variant

If a system maintains the legacy reload mechanism and your actual version supports the polling detector, keep the configuration source declaration and replace the reload block with:

```yaml
spring:
  cloud:
    kubernetes:
      reload:
        enabled: true
        mode: polling
        strategy: refresh
        period: 15s
        monitoring-config-maps: true
        monitoring-secrets: false
```

These two reload blocks are mutually exclusive alternatives. Do not create two `spring` keys at the same level in one YAML document when combining examples.

Specify an explicit unit for `period`. Shorten the interval only after measuring latency and load. With polling, the scope of data read must be determined from the source configuration and implementation in use; do not assume a `namespaces` list intended for `event` turns into a command polling all namespaces.

Per `ConfigReloadProperties` 3.3.3, `namespaces` and `enable-reload-filtering` are event-related options. Switching `mode` while keeping the same expectations for those filters is a common design mistake.

Properties controlling reload should reside in controlled startup configuration, not inside the very ConfigMap/Secret being reloaded. The documentation also notes that deleting a key or deleting the whole ConfigMap does not automatically restore beans' initial state at the refresh level. See [Reload namespace and label filtering](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-label-filtering.html).

### 4.4. Confirming the detector was created before measuring outcomes

In the referenced source version, you can look for log messages such as:

```text
Kubernetes event-based configMap change detector activated
Kubernetes polling configMap change detector activated
```

These are reference log strings from the implementation, not logs captured from a live run in this lesson. Match class names and messages against your exact running version.

An “activated” log only confirms the detector was constructed; it does not prove the right source was selected, the next read succeeded, or consumers adopted new data.

## 5. Configuration Watcher is a different architecture

Configuration Watcher is a separate controller that watches sources and sends refresh notifications via HTTP or Spring Cloud Bus. In the 3.3 line, labels selecting sources for notification are `spring.cloud.kubernetes.config` or `spring.cloud.kubernetes.secret` with value `"true"`; HTTP uses `DiscoveryClient` to find target instances. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Three settings commonly confused:

| Setting | Responsibility |
| --- | --- |
| `reload.mode` of the legacy mechanism | Selects the event/polling detector in that mechanism |
| Watcher source-selection label | Identifies which sources are allowed to emit notifications |
| Watcher refresh delay | Delays notifications, useful when waiting for mounted files |

Refresh delay is not a polling period. Putting `reload.mode = polling` in an application does not prove the watcher controller switched to polling.

Similarly, an informer resync option, if supported by the client, should not be interpreted as equivalent to “re-read configuration via API every P seconds.” Inspect the implementation behavior: whether it makes network reads, reads cache, or merely replays callbacks.

Do not enable both an external watcher and the legacy detector in every application by default. When multiple triggers exist, you must know how to avoid duplicate actions and trace the origin of each update.

`DiscoveryClient`'s role is finding instances; Spring Cloud LoadBalancer's role is distributing calls. Adding those two features to an application does not automatically create a ConfigMap or Secret watcher.

## 6. Access permissions and data sources determine observability

### 6.1. Polling does not mean RBAC is unnecessary

| Access path | Permissions or conditions to verify |
| --- | --- |
| Watch via Kubernetes API | Client identity, namespace, `list`/`watch` permissions, and read operations performed |
| Polling via Kubernetes API | `get`/`list` permissions matching the actual retrieval path |
| Polling mounted files | File read permissions; no need to grant API permissions just to read files |
| External Watcher | Permissions of the watcher ServiceAccount, plus controller's discovery/delivery needs |
| Lab command operator | Permissions of the active kubeconfig, independent of the Pod's ServiceAccount |

Example Role for a **client reading and watching ConfigMaps** in an existing namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-observer
  namespace: config-observe-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-observer
  namespace: config-observe-lab
subjects:
  - kind: ServiceAccount
    name: observer-app
    namespace: config-observe-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-observer
```

ServiceAccount `observer-app` must be created and assigned to the corresponding Pod if using this example. The Role does not include Secrets or discovery resources, so it is not a complete permission manifest for Configuration Watcher.

Label filtering does not replace authorization boundaries: limiting which resources a client asks to watch differs from limiting what the API server permits that identity to read. See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 6.2. Watching the right source the application can actually use

Kubernetes updates standard ConfigMap volumes via eventual consistency. Environment variables of a running container do not change automatically, and mounts via `subPath` do not receive automatic ConfigMap updates. See [ConfigMaps: mounted data updates](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

Therefore:

- An API watch can detect a changed resource before the Pod's file updates.
- File polling sees only data that has appeared at the path the application reopens.
- Polling `Environment` does not automatically refresh a `PropertySource` that already captured old data.
- Checking an environment variable every second still reads the current process's fixed value.

Do not handle transport errors or missing permissions by assuming an automatic fallback from watch to polling. You can rely on fallback only if the exact component and version in use genuinely provide that contract.

## 7. Hands-on observation of the same source with watch and polling

### 7.1. Experiment goal and scope

This experiment uses `kubectl` and PowerShell to observe a **Kubernetes resource** in two ways. It does not deploy a Spring application, does not prove beans refreshed, and does not simulate the full informer logic of the library.

By isolating observation, you can see latency behavior and skipped intermediate states without needing a Java project first. When connecting to Spring, add the verifications in Section 8.

Prerequisites:

- A cluster and kubeconfig permitted to create namespaces, ConfigMaps, and read/watch lab resources.
- `kubectl` and PowerShell.
- A dedicated namespace for this lesson, with no sensitive data.

Create the baseline in a fresh namespace dedicated to practice:

```powershell
kubectl create namespace config-observe-lab
kubectl -n config-observe-lab create configmap signal-demo --from-literal=demo.version=v1 --from-literal=demo.message=alpha
kubectl -n config-observe-lab get configmap signal-demo -o yaml
```

If the resources already exist, verify the namespace's purpose and contents before proceeding; do not delete resources belonging to another lab just to reset the baseline.

### 7.2. Window A: watching object change events

```powershell
kubectl -n config-observe-lab get configmap signal-demo --watch --output-watch-events -o json
```

Keep this window running. Observe the `type`, `object.metadata.resourceVersion`, and `object.data` fields.

The initial state may be emitted as an existing object when the watch starts. Do not treat every initially displayed object as a new publish occurring after you started the command.

This command uses the identity in the operator's kubeconfig. Success here does not prove the application's ServiceAccount also has watch permissions.

### 7.3. Window B: polling on a finite schedule

Run the following in another window:

```powershell
$lastObserved = $null

1..6 | ForEach-Object {
    try {
        $raw = & kubectl -n config-observe-lab get configmap signal-demo -o json
        if ($LASTEXITCODE -ne 0) {
            throw 'Failed to read ConfigMap'
        }

        $cm = ($raw -join [Environment]::NewLine) | ConvertFrom-Json -ErrorAction Stop
        $version = $cm.data.'demo.version'
        if ([string]::IsNullOrWhiteSpace($version)) {
            throw 'Missing demo.version'
        }

        if ($null -eq $lastObserved) {
            $state = 'BASELINE'
        }
        elseif ($version -ceq $lastObserved) {
            $state = 'UNCHANGED'
        }
        else {
            $state = 'CHANGED'
        }

        Write-Output ('{0} version={1} rv={2} state={3}' -f
            (Get-Date).ToString('o'),
            $version,
            $cm.metadata.resourceVersion,
            $state)

        $lastObserved = $version
    }
    catch {
        Write-Warning ('Read failed; keeping lastObserved. {0}' -f $_.Exception.Message)
    }

    Start-Sleep -Seconds 15
}
```

This is a finite loop waiting 15 seconds after each iteration. The interval between read starts also includes command execution time; do not treat this as a precision sampling clock.

The script compares `demo.version` for readable output. It assumes you update `version` whenever contents change; this is not a full diffing algorithm for every configuration field.

### 7.4. Window C: making two updates close together

Define an illustrative data-update helper:

```powershell
function Set-LabConfig {
    param(
        [ValidateSet('v1', 'v2', 'v3')]
        [string]$Version,
        [string]$Message
    )

    $manifest = & kubectl -n config-observe-lab create configmap signal-demo --from-literal="demo.version=$Version" --from-literal="demo.message=$Message" --dry-run=client -o yaml
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to generate manifest'
    }

    $manifest | kubectl apply -f -
    if ($LASTEXITCODE -ne 0) {
        throw 'Failed to update ConfigMap'
    }
}

Set-LabConfig -Version v2 -Message beta
Set-LabConfig -Version v3 -Message gamma
```

Run two rapid updates right after Window B records a sample. Depending on timing and API call duration, Window B may see only `v1` then `v3`; if it happens to see `v2`, that run landed on a different sampling alignment. That outcome is timing-dependent, not a guarantee that `v2` must be skipped.

While the watch command runs continuously, compare the notifications received against the polling samples. Do not use line counts in the two windows as the sole criterion; verify the final version and state.

### 7.5. Observations to record

| Action | Question to answer |
| --- | --- |
| No data changes across multiple cycles | Does polling keep reading while reporting UNCHANGED? |
| Switch v1 to v2 and hold long enough | When does watch see it, and when does polling see it? |
| Switch quickly from v2 to v3 | Did any polling sample observe v2? |
| Edit only an annotation without changing data | Is there a resource notification, and is there a config change to apply? |
| Stop the watch window, edit config, reopen it | Which current state does the new observer see? |
| Simulate one failed polling read | Does the script keep the previous observed marker and report an error? |

To create a metadata-only change without changing data:

```powershell
kubectl -n config-observe-lab annotate configmap signal-demo lab-note=metadata-only --overwrite
```

Stopping and reopening `watch` tests losing the observer process, not full verification of Spring Cloud Kubernetes or Fabric8 reconnect algorithms.

Recording timestamps on the same machine simplifies comparing results. When measuring across multiple nodes and Pods, account for clock skew and define clearly which moment you are measuring.

## 8. Connecting detection outcomes to a Spring application

### 8.1. Watching changes alone is still not enough

To experiment with a Spring application using your chosen update mechanism, also check:

1. The `signal-demo` source is actually loaded into `Environment`, not merely watched.
2. Effective keys are not shadowed by a higher-precedence source.
3. Consumers receive configuration through a refresh-supporting mechanism or are redeployed.
4. Valid values and business behavior are verified on each instance.

Spring Cloud Context provides mechanisms to rebind `@ConfigurationProperties` and recreate `@RefreshScope` targets in the appropriate refresh flow. However, `@ConfigurationProperties` records are not refreshed in the Commons 4.3 line; a singleton that captured a string via its constructor also does not receive the new value just because a resource changed. See [Spring Cloud Context 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

For the event example with `enable-reload-filtering` in Section 4, the lab ConfigMap must carry the matching label before testing integration:

```powershell
kubectl -n config-observe-lab label configmap signal-demo spring.cloud.kubernetes.config.informer.enabled=true --overwrite
```

This label serves the legacy detector filter configured in the example. If replacing it with Configuration Watcher, use the watcher's exact source-selection condition rather than assuming one label applies to every mechanism.

### 8.2. Distinguishing observed marker from applied marker

A monitoring design can distinguish:

| App-designed marker | Meaning |
| --- | --- |
| observedVersion | Which version was read from the source |
| lastObservationAt | Most recent successful observation |
| appliedVersion | Version currently serving business logic |
| lastApplyStatus | Outcome of the most recent apply attempt |
| lastApplyError | Error category permitted to expose, free of secrets |

This is a proposed diagnostic contract, not default actuator attributes or metrics provided by Spring Cloud Kubernetes.

For example, suppose `v3` was observed but validation failed: `observedVersion` can be `v3`, while `appliedVersion` remains `v2` **if the application already implements preserving the previous valid state**. If you have not designed that mechanism, inspect the actual runtime state instead of claiming “last known good” is preserved.

A self-controlled application workflow can be structured as:

```text
candidate = read current source
record observation result

if candidate equals active configuration:
    end processing cycle

validate candidate
prepare new consumer or resource
publish new configuration set per app concurrency contract
only after success update applied marker
```

This is a recommended algorithm, not a built-in automatic transaction of reload. Avoid the bug of marking “`v3` processed” before applying succeeds, which causes subsequent retries to skip `v3`.

### 8.3. Multiple replicas require separate evidence

One watcher seeing `v3` or one Pod applying `v3` does not prove the entire application has converged. Another replica may lack permissions, lose connectivity, read a different source, or fail when recreating beans.

If measuring through a Service or Spring Cloud LoadBalancer, record which Pod/instance served each request. A string of correct responses from the same instance does not substitute for checking the remaining replicas.

Pod readiness and liveness must be interpreted properly. A process may remain healthy enough to serve its current configuration while the watch path is failing; conversely, some systems require stopping traffic if configuration grows too stale. That policy must be designed explicitly, not inferred from whether watching uses events or polling.

## 9. Choosing a mechanism based on requirements and operability

| Condition | Path to consider | What must be proven |
| --- | --- | --- |
| Need fast reaction and client supports stable watch | Event/watch or external watcher | Recovery after disconnects, right source selection, right target instances |
| Latency acceptable and component supports polling | Polling with calculated interval | Background load, actual schedule, retries, and convergence |
| App reads only mounted files | Supported file-reload mechanism or rollout | File updated before reload; consumer actually applies it |
| Config safe only at startup | Controlled rollout | Startup validation, readiness, config version tied to release |
| Library/version lacks desired mode | Choose another mechanism with a clear contract | Do not rely on properties read by no consumer |

Watch does not guarantee zero latency. Polling does not become reliable automatically just by having fewer components. Quality depends on the entire read, compare, validate, apply, and recovery chain.

With Secrets, also evaluate client and credential lifecycles. Receiving a Secret change event or reading a new file does not prove connection pools, authorization headers, or TLS contexts have switched to the new material. Never write Secret contents to logs to measure convergence time.

## 10. Diagnosing at each point in the update path

| Symptom | Where to check |
| --- | --- |
| No active detector logs | Starter, auto-configuration conditions, `enabled`, `mode`, and version |
| Watch gets Forbidden | Real identity, namespace, and corresponding `list`/`watch`/read permissions |
| Polling reads fail | `get`/`list` permissions, API or file path, connectivity, and error handling |
| Events arrive yet no refresh | Filters, whether `data` changed, whether source is a loaded `PropertySource` |
| Period changed yet cadence unchanged | Is the right detector using that property; was startup configuration updated? |
| ConfigMap new yet file old | Projection latency, volume name, `subPath`, and which Pod is inspected |
| New data read yet behavior old | Overrides, binding, bean/client lifecycle, and apply errors |
| Watcher sends notifications yet only some Pods change | Discovery, target instances, actuator access permissions, and per-instance results |
| Heavy read traffic despite few changes | Replica count, source count, polling period, retries, and duplicate detectors |

A sufficiently clear design documents which component owns observation, the supported mechanism and version, selected sources, permission boundaries, acceptable latency, and how `appliedVersion` is confirmed. When failures occur, you must be able to distinguish **change not seen**, **seen but not applied**, and **applied on only a subset of replicas**.

Select Spring Cloud Kubernetes features only for the steps that actually need them: reading configuration, detecting changes, finding instances, or sending notifications. Choosing event vs. polling becomes meaningful once the full application path and completion evidence are defined.
