# Observing Events From Resource Change to Effective Configuration

## Objectives and Practice Scenario

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, observing a configuration update means connecting evidence from the Kubernetes API to Spring application behavior on every Pod. This step is essential for operating ConfigMap, Secret, DiscoveryClient, and notification-channel integrations without mistaking an intermediate operation for the final outcome.

After this lesson, you will be able to:

- Distinguish resource updated, Watcher received, notification arrived, and configuration in active use.
- Tie a configuration release to resource identity, Pod identity, and business check outcomes.
- Measure convergence latency, detect a replica still serving stale configuration, and pinpoint the slow stage.
- Design useful logs, metrics, and alerts without recording Secret values.
- Verify configuration updates independently from Pod restarts and health status.

The example uses `pricing-service` with three Pods in the `shop-apps` namespace. The discount limit changes from `10` to `15`; a `12%` discount request must switch from rejected to accepted. A Watcher in `watcher-system` sends HTTP notifications. The JVM application reads a mounted ConfigMap file; Secret watching and Spring Cloud Bus are not enabled in the primary flow.

This lesson is about designing observational evidence, not a complete deployment manifest bundle. You should already have a Spring MVC, Actuator, and Spring Cloud Context application on compatible Spring Boot/Spring Cloud versions, with the Watcher deployed, RBAC authorized, and discovery scoped to the right namespace. The terminal commands below use Bash syntax and are intended strictly for authorized practice environments.

## 1. Defining Effective Configuration

A successfully saved ConfigMap proves only that Kubernetes accepted the new data. For this lesson, the final outcome is defined concretely:

> Every serving Pod returns the expected revision and evaluates the discount check using the new limit within the same call to the business bean.

Separating evidence into levels prevents premature conclusions:

| Observation Level | Evidence to Collect | What Remains Unproven |
| --- | --- | --- |
| Resource updated | API write result, UID, `resourceVersion`, release revision | Watcher received the change |
| Watcher saw source | Logs showing resource observed, namespace, name, resource version | Source was selected to emit notifications |
| Targets resolved | List of instances and actual selected addresses | Every required instance is in that list |
| Notification handled | HTTP status or event-receipt evidence on the application | Business bean is using the new values |
| Source ready on Pod | Revision inside mounted file or matching API source | Spring reloaded that source |
| Application state changed | Revision in `Environment` and related beans | Every config-dependent behavior works |
| Behavior confirmed | Business probe matches right revision, right outcome, right Pod | Untested business flows |

Never treat the count of successful refresh log lines as the count of converged Pods. One Pod can receive multiple notifications while another Pod received none.

## 2. Drawing Both Branches of the Update Process

```mermaid
flowchart TD
    C[Pipeline updates ConfigMap] --> K[Kubernetes API accepts]
    K --> W[Watcher receives and selects source]
    W --> D[Discovery resolves each instance]
    D --> N[Refresh notification to application]
    K --> V[Kubelet updates file on each Pod]
    V --> F[Fresh source becomes readable]
    N --> R[Spring executes refresh]
    F --> R
    R --> E[Environment and eligible beans updated]
    E --> B[Business probe confirms revision and behavior]
```

The notification branch and file-update branch do not form a single atomic transaction. A notification can be observed arriving before the new file appears on a Pod.

Mounted ConfigMap files update with eventual consistency; `subPath` mounts receive no updates. Use this fact to distinguish source-path failures from refresh failures. [Kubernetes: mounted ConfigMap updates](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/#mounted-configmaps-are-updated-automatically).

Configuration Watcher supports HTTP or Spring Cloud Bus. With HTTP, the Watcher uses discovery to send `POST` requests to instances' refresh endpoints—`/actuator/refresh` by default. ConfigMap selection labels and delay parameters are described in [Configuration Watcher docs](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For applications loading directly via the Kubernetes API, replace the file evidence column with evidence of the reloaded API source. Do not hunt for volume latency in a flow that uses no volumes. When multiple PropertySources exist, state clearly which source is expected to win for the property under test.

## 3. Using a Business Revision to Connect Evidence

In the example, each release carries a non-sensitive identifier:

```text
cfg-001: max-discount-percent = 10
cfg-002: max-discount-percent = 15
```

`pricing.revision` is a custom convention designed by the application and pipeline. Spring Cloud Kubernetes does not generate this code or attach it to logs and requests automatically.

Three kinds of identifiers serve distinct purposes:

| Field | Purpose |
| --- | --- |
| Namespace + kind + name + UID | Uniquely identifies the source object; distinguishes delete-and-recreate |
| `metadata.resourceVersion` | Records the observed Kubernetes version of the resource |
| `pricing.revision` | Compares the expected config snapshot against what business logic actually uses |
| Pod name + Pod UID | Distinguishes replicas and a new Pod replacing an old Pod |
| Application version/image | Distinguishes configuration updates from application code changes |

Store `resourceVersion` verbatim as a string. This lesson does not subtract or sort it to measure latency; a Kubernetes resource version is neither a timestamp nor a business revision. Version comparison rules depend on resource scope and the API in use. [Kubernetes API: resource versions](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions).

Release conventions must ensure revision and related content update together in the same ConfigMap write. Never reuse `cfg-002` for two different payloads. If configuration comes from multiple ConfigMaps/Secrets, a marker inside one source does not prove the others are synchronized; use per-source revisions or a composite configuration version verified by the application.

## 4. Preparing the Configuration Source and Observation Points

### 4.1. ConfigMap With a Non-Sensitive Marker

Initial manifest for the practice exercise:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: pricing-service
  namespace: shop-apps
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yaml: |
    pricing:
      revision: cfg-001
      max-discount-percent: 10
```

Naming both ConfigMap and Service `pricing-service` keeps the exercise free of extra name mapping. Before measuring, verify that discovery actually returns all three expected instances; matching names alone is insufficient if the client searches the wrong namespace or filters out an instance.

Pod template excerpt for the application:

```yaml
spec:
  template:
    metadata:
      labels:
        app: pricing-service
    spec:
      containers:
        - name: app
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          volumeMounts:
            - name: pricing-config
              mountPath: /etc/pricing
              readOnly: true
      volumes:
        - name: pricing-config
          configMap:
            name: pricing-service
```

`POD_NAME` and `POD_UID` identify the replica; they contain no refreshable configuration payload. Do not add `subPath` to the mount in this lesson.

Application configuration packaged inside the image:

```yaml
spring:
  application:
    name: pricing-service
  config:
    import: "file:/etc/pricing/application.yaml"

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

The example keeps Actuator on the same port `8080` with the default path. This configuration describes exposure only; the practice environment must still authorize the Watcher to call refresh and protect diagnostic paths with existing authentication/authorization mechanisms. Exposure, endpoint access permissions, and HTTP auth are separate layers to check independently. [Spring Boot Actuator: endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

The file-reading application in this example does not need Kubernetes API access solely to serve the observation endpoint. Do not grant it or the Watcher broad Secret read permissions just to run a ConfigMap measurement exercise.

### 4.2. Enabling Selective Logging on the Watcher

Environment variable snippet inside the Watcher container:

```yaml
env:
  - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_CONFIGURATION_WATCHER
    value: DEBUG
  - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_CLIENT_CONFIG_RELOAD
    value: DEBUG
  - name: LOGGING_LEVEL_ORG_SPRINGFRAMEWORK_CLOUD_KUBERNETES_COMMONS_CONFIG_RELOAD
    value: DEBUG
  - name: SPRING_CLOUD_KUBERNETES_RELOAD_NAMESPACES_0
    value: shop-apps
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
```

`10000` is an illustrative delay in milliseconds, not a guarantee that files update within ten seconds. Logger names depend on implementation and version; use the package names matching your real image. These settings are documented in [Configuration Watcher: configuration and logging](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Discovery scope must be configured separately for `shop-apps`. The variables above do not replace discovery configuration or RBAC required in the prerequisites. After collecting evidence, return log levels to normal to reduce overhead and exposure risk.

## 5. Generating Evidence From the Business Bean Itself

Returning only a revision read from `Environment` can miss a bean still holding stale values. We create a policy bean returning both the revision and the decision from the same internal state.

`@RefreshScope` uses a proxy; targets are initialized upon invocation and evicted from cache on refresh. Therefore, perform an invocation exercising the bean after refresh, including cases where the new target has not yet been constructed when the HTTP refresh finishes. [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

### 5.1. Policy Bean

Sample code uses Java with `record` support; place classes in a component-scanned package:

```java
package example.pricing;

import java.time.Instant;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class PricingPolicy {
    private final String revision;
    private final int maxDiscountPercent;
    private final Instant snapshotCreatedAt;

    public PricingPolicy(
            @Value("${pricing.revision}") String revision,
            @Value("${pricing.max-discount-percent}") int maxDiscountPercent) {
        if (revision.isBlank()) {
            throw new IllegalArgumentException("pricing.revision is required");
        }
        if (maxDiscountPercent < 0 || maxDiscountPercent > 100) {
            throw new IllegalArgumentException("discount must be between 0 and 100");
        }
        this.revision = revision;
        this.maxDiscountPercent = maxDiscountPercent;
        this.snapshotCreatedAt = Instant.now();
    }

    public Decision evaluate(int requestedPercent) {
        boolean allowed = requestedPercent >= 0
                && requestedPercent <= maxDiscountPercent;
        return new Decision(revision, maxDiscountPercent, allowed,
                snapshotCreatedAt);
    }

    public record Decision(
            String revision,
            int maxDiscountPercent,
            boolean allowed,
            Instant snapshotCreatedAt) {
    }
}
```

Revision and limit belong to the same `PricingPolicy` target instance. The output of `evaluate` never mixes a revision from an external source with business values held in another bean.

For the probe to reflect the real system, the pricing flow must call this exact bean or share the same policy mechanism. If the system keeps a separate copy in another cache, the illustrative endpoint alone does not prove that cache updated.

### 5.2. Internal Observation Endpoint

```java
package example.pricing;

import java.time.Instant;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigObservationController {
    private final PricingPolicy policy;
    private final Environment environment;
    private final String podName;
    private final String podUid;

    public ConfigObservationController(
            PricingPolicy policy,
            Environment environment,
            @Value("${POD_NAME:local}") String podName,
            @Value("${POD_UID:local}") String podUid) {
        this.policy = policy;
        this.environment = environment;
        this.podName = podName;
        this.podUid = podUid;
    }

    @GetMapping("/internal/config-observation")
    public Map<String, Object> observe(
            @RequestParam(name = "requestedPercent", defaultValue = "12")
            int requestedPercent) {
        PricingPolicy.Decision decision = policy.evaluate(requestedPercent);
        return Map.of(
                "pod", podName,
                "podUid", podUid,
                "environmentRevision",
                    environment.getProperty("pricing.revision", "unknown"),
                "effectiveRevision", decision.revision(),
                "maxDiscountPercent", decision.maxDiscountPercent(),
                "probeRequestedPercent", requestedPercent,
                "probeAllowed", decision.allowed(),
                "snapshotCreatedAt", decision.snapshotCreatedAt(),
                "observedAt", Instant.now());
    }
}
```

The endpoint reads only selected non-sensitive fields; it never dumps the whole `Environment`. `environmentRevision`, `effectiveRevision`, and this path are custom conventions defined for this lesson, not a standard Spring Cloud Kubernetes endpoint.

Two limitations must be noted in operational documentation:

- Calling the observation endpoint may itself trigger instantiation of the new `@RefreshScope` target. It confirms state upon access rather than independently timing when all beans auto-initialize.
- `Environment` and the bean are read closely in time, yet not within a single transactional snapshot. While a refresh is in progress, capture additional settled samples before concluding a fault. Revision and decision inside `Decision` form the true evidence pair for this business check.

`snapshotCreatedAt` is when the target was constructed; `observedAt` is when the sample was returned. Neither tells you when Kubernetes received the update.

## 6. Executing a Controlled Change

### Step 1: Record Each Pod's Baseline

Deploy `cfg-001` and wait for the application to stabilize before measuring. List Pods, UIDs, and restart counts:

```bash
kubectl -n shop-apps get pods -l app=pricing-service \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,READY:.status.containerStatuses[*].ready,RESTARTS:.status.containerStatuses[*].restartCount'
```

Record the three serving Pods. Using an actual name from the output, open a tunnel to one specific Pod:

```bash
kubectl -n shop-apps port-forward pod/<pod-name> 18080:8080
```

In another terminal, using diagnostic credentials provisioned in an environment variable:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${DIAGNOSTIC_TOKEN}" \
  'http://127.0.0.1:18080/internal/config-observation?requestedPercent=12'
```

If the environment uses mTLS or another authentication mechanism, supply credentials accordingly. Port-forward does not bypass application authorization.

Record the baseline for each Pod: `effectiveRevision=cfg-001`, `maxDiscountPercent=10`, `probeAllowed=false`. Close port-forward with `Ctrl+C` before reusing the same port for the next Pod. Calling through the `Service` repeatedly can hit the same Pod multiple times, so never rely on it to claim all three replicas were checked.

### Step 2: Start Evidence Capture Before Editing

Stream Watcher logs; substitute the Deployment name if your environment uses another name:

```bash
kubectl -n watcher-system logs deployment/config-watcher \
  --follow --timestamps=true --since=5m
```

Record the start timestamp on the observer machine and source metadata:

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
kubectl -n shop-apps get configmap pricing-service \
  -o jsonpath='{.metadata.uid}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

In centralized logging, filter by namespace, source name, application, and time window. Do not search only for the keyword `refresh` and miss source-selection lines, discovery failures, or API permission errors.

### Step 3: Update Both Revision and Limit in a Single Write

Illustrative command replacing the config file section in the practice ConfigMap:

```bash
kubectl -n shop-apps patch configmap pricing-service --type merge --patch '{
  "data": {
    "application.yaml": "pricing:\n  revision: cfg-002\n  max-discount-percent: 15\n"
  }
}'
date -u +%Y-%m-%dT%H:%M:%SZ
kubectl -n shop-apps get configmap pricing-service \
  -o jsonpath='{.metadata.uid}{"\t"}{.metadata.resourceVersion}{"\n"}'
```

The sample file contains only two properties; the command above replaces the entire `application.yaml` value. For real configurations, publish from your official configuration management source to retain all other properties. With concurrent writers, use conflict control; a `get` after writing may already reflect someone else's subsequent edit.

The timestamp after `patch` is when the client received confirmation, serving as an approximate anchor with documented precision limits. For exact API-server timestamps, rely on properly configured audit logs.

### Step 4: Observe Each Stage and Each Replica

Within the same time window, collect these pieces of evidence:

1. Watcher receives the right ConfigMap and selects it for processing.
2. Discovery finds the target instances; note any skipped Pod/address.
3. Each HTTP dispatch records a concrete response or error.
4. The fresh source file appears on each Pod when isolating the volume path.
5. Each Pod's internal endpoint returns the new revision and decision.

To inspect the non-secret file in the exercise, you can run:

```bash
kubectl -n shop-apps exec <pod-name> -c app -- \
  cat /etc/pricing/application.yaml
```

This command requires operator `pods/exec` diagnostic privileges and `cat` inside the image; that is not a permission to grant to the Watcher. If the image lacks tools or policy forbids `exec`, use a platform-supported diagnostic mechanism. Never use this printing technique on Secrets.

Repeat the Step 1 call for each Pod. Example expected output:

```json
{
  "pod": "pricing-service-7c9d7f8d6b-a1b2c",
  "podUid": "demo-pod-uid-a",
  "environmentRevision": "cfg-002",
  "effectiveRevision": "cfg-002",
  "maxDiscountPercent": 15,
  "probeRequestedPercent": 12,
  "probeAllowed": true,
  "snapshotCreatedAt": "2026-11-24T03:00:13Z",
  "observedAt": "2026-11-24T03:00:14Z"
}
```

UIDs and timestamps in this JSON are illustrative only. Do not treat this sample as output captured from a live environment.

### Step 5: Draw a Conditional Conclusion

Build an evidence table instead of writing a single blanket success line:

| Pod/UID | Revision Before | Revision After | 12% Request Result | Restarts Increased? | Converged? |
| --- | --- | --- | --- | --- | --- |
| Pod A / UID A | cfg-001 | cfg-002 | Allowed | No | Yes |
| Pod B / UID B | cfg-001 | cfg-002 | Allowed | No | Yes |
| Pod C / UID C | cfg-001 | cfg-001 | Rejected | No | Not yet |

The illustrative table above must conclude **not yet fully converged**, even though the Watcher logged successful dispatches to two Pods.

If a Pod was replaced or a container restarted mid-measurement, record that event. A new Pod reading `cfg-002` at startup does not prove the old Pod refreshed successfully. Never mix those two flows into the same non-restart update measurement.

## 7. Measuring Convergence Time and Convergence Ratio

Name your milestones so operators share one definition of the measurement:

| Milestone | Meaning |
| --- | --- |
| `t_api_ack` | Client receives confirmation that source update succeeded |
| `t_watcher_seen` | Watcher logs receiving the matching resource |
| `t_notify_start(pod)` | Start of notification dispatch to an instance |
| `t_notify_end(pod)` | Receipt of outcome from notification channel |
| `t_source_seen(pod)` | First observation of fresh source on the Pod |
| `t_effective_seen(pod)` | First business probe confirming the new configuration |

Never fabricate a value for an uncaptured milestone. If framework logs lack needed timestamps or identities, mark `unknown` or add instrumentation; never infer an exact timestamp from a different stage's log.

Useful calculations:

```text
notification_duration(pod) = t_notify_end(pod) - t_notify_start(pod)
observed_convergence(pod) = t_effective_seen(pod) - t_api_ack
observed_convergence_all = max(observed_convergence(pod))
convergence_ratio = confirmed compliant serving Pods / serving Pods requiring confirmation
```

Compute `observed_convergence_all` only for a Pod set that has fully converged. If any Pod lacks evidence, the status is pending or timed out—never take the maximum across successful Pods and declare full success.

When polling every two seconds, the detection timestamp is an observed upper bound on when state actually flipped, plus request latency. Across clocks from multiple hosts, synchronize clocks and note skew, or have a single observer record start and sample timestamps using its own monotonic clock.

Two diagnostic examples:

- File on Pod C lacks the new revision when notification arrived: suspect projection delay relative to refresh timing.
- File has been fresh for a while yet probe stays stale: focus on PropertySource reload, higher-precedence overrides, refresh scope, and business caches.

To measure the ratio, clearly define the serving Pod set at evaluation time. During scaling or rollouts, track membership churn by UID; a new Pod is a new target requiring verification. At the same time, retain initial findings so evidence of a failed old Pod does not vanish.

## 8. Designing Logs, Metrics, and Trace Correlation

### 8.1. Log Only What Is Actually Known

A custom-designed schema might include:

```json
{
  "event": "config_effect_verified",
  "application": "pricing-service",
  "namespace": "shop-apps",
  "pod_uid": "demo-pod-uid-a",
  "desired_revision": "cfg-002",
  "effective_revision": "cfg-002",
  "result": "matched",
  "probe": "discount-policy"
}
```

Event names like `config_source_observed`, `config_notification_completed`, and `config_effect_verified` are a proposed observation contract, not built-in Watcher log formats. Add instrumentation or normalize logs from each component; retain raw logs alongside mappings for auditability.

Emit fields where that component genuinely knows the value. An app reading only a volume may not know the ConfigMap's UID or `resourceVersion`; the pipeline/observer stores the mapping from release revision to source metadata. Never write a guessed source UID into application logs.

Separate `attempt_id` of a dispatch from the release revision: one revision may have multiple retry attempts. With distributed tracing, actively propagate context over HTTP or messages. An API resource edit and a Watcher callback do not automatically share the same trace merely because they happen close in time.

### 8.2. Metrics Answering Operational Questions

The following metrics are **custom implementation suggestions**, not default Spring Cloud Kubernetes metrics:

| Proposed Metric | Type | Question Answered |
| --- | --- | --- |
| `app_config_notification_attempts_total` | Counter with bounded outcomes | Are errors or duplicate sends spiking abnormally? |
| `app_config_notification_duration_seconds` | Histogram | How slow is the notification path? |
| `app_config_convergence_duration_seconds` | Histogram | How long from source change to business evidence? |
| `app_config_converged` | Gauge 0/1 per target | Does the Pod match the expected configuration? |
| `app_config_observation_success` | Gauge 0/1 per target | Can the observer retrieve valid samples? |

`app_config_converged` requires the observer to know both the expected revision and actual result; measuring only the Pod's revision is insufficient. An internal synthetic monitor can manage that comparison. Use bounded labels such as application, namespace, channel, and outcome group; rely on scrape target identity to distinguish Pods.

Keep revisions, `resourceVersion`s, attempt IDs, and detailed error messages in logs/traces instead of continuously minting new metric labels. Never encode full URLs or configuration values into labels.

Example alerting rule for a custom metric:

```yaml
- alert: PricingConfigurationNotConverged
  expr: app_config_converged{application="pricing-service"} == 0
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "pricing-service Pod does not yet match expected configuration"
```

Two minutes is a practical threshold to tune from measurements, not a framework-guaranteed bound. Add separate checks for missing metrics or unreachable Pods; a vanished target does not mean `app_config_converged=1`.

### 8.3. Secrets Require a Different Observation Approach

When extending to Secrets, retain metadata and approved functional check results; never log passwords, tokens, connection strings, or file contents. Do not publish unsalted hashes of low-entropy secrets as public markers, since they can be guessed. Use a non-sensitive version marker or verify connectivity with the new credentials, per system policy.

## 9. Isolation Table Based on Final Evidence

| Final Evidence or Symptom | Next Investigation Path |
| --- | --- |
| Resource write command fails | Write permissions, namespace, resource name, validation, write conflicts |
| API has new revision, Watcher has no trace | Watch scope, selector, RBAC, API connectivity, Watcher process state |
| Watcher sees source, finds no instances | App name/source mapping, discovery namespaces, Service, endpoint list, instance filters |
| Three serving Pods exist, yet discovery sees two | Why the third Pod was skipped; check readiness, selector, and endpoint state |
| HTTP call gets 401/403 | Caller identity, endpoint permissions, security proxies, HTTP security config |
| HTTP call gets 404 or wrong port | Exposure, Actuator base path, port, and actual discovery address |
| HTTP call times out | NetworkPolicy, DNS, routing, TLS handshake, target request capacity |
| HTTP succeeds, file on one Pod stays stale | Projection, right source mounted, `subPath`, notification timing |
| File fresh, `Environment` stays stale | Whether source is imported/reloaded, profiles, higher-precedence config sources |
| `Environment` fresh, business policy stale | Whether bean supports refresh, whether data was copied into another cache |
| Newly created bean throws error | Validation, data types, dependent resources; check error on first invocation |
| Only some Pods run new revision | Compare dispatch target list with all Pods needing check; inspect per UID |
| All Pods Ready, yet probe shows wrong revision | Does current readiness probe check this config condition or only other health checks? |

An `UP` health status or `Ready` Pod is useful only within the scope actually checked by the health probe. If a revision is mandatory for serving, design a dedicated check with bounded timeouts and defined behavior when the observer fails. Never turn every configuration delay into a liveness failure that triggers mass restarts.

## 10. Distinguishing State Observation From Full Event History

Kubernetes watch streams and Kubernetes `Event` objects are two different things. Do not expect `kubectl get events` to contain an entry for every ConfigMap edit; application logs, API evidence, and probe outputs form the audit record for this lesson.

Watches may reconnect and re-list; when resource history is no longer retained, clients must handle `410 Gone`. Therefore, never use a watch stream as a long-term release history store. [Kubernetes API: efficient detection of changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

Several scenarios require explicit criteria:

- **Rapid consecutive updates:** `cfg-002` and `cfg-003` appear close together. Clarify whether the requirement is convergence to the current revision or proof every intermediate revision executed. State-based refresh does not satisfy per-revision execution auditing on its own.
- **Duplicate notifications:** count dispatch attempts separately from confirmed Pods; keep check logic idempotent so repeated calls cause no business side effects.
- **Watcher outage:** after recovery, verify active state via probes rather than assuming every change during the outage was applied.
- **Rollback:** publish a new revision, such as `cfg-004`, restoring limit `10`; measure convergence like a fresh change and expect `12%` requests to be rejected again.
- **Delete and recreate source:** verify UID and the application's read path; never conflate two objects simply because they share a name.

If using Spring Cloud Bus, replace HTTP dispatch milestones with publish, broker receipt, and consumer processing milestones. Broker message acceptance is not proof every Pod refreshed; per-Pod revision and behavioral checks remain mandatory.

## 11. Practice Exercise and Completion Criteria

Execute each scenario in your practice environment, restoring configuration after each run:

1. Normal update from `cfg-001` to `cfg-002`; record each Pod's convergence time and `12%` test result.
2. Induce an authentication failure on one controlled target's refresh channel; use evidence to separate `401/403` errors from ConfigMap read failures.
3. Force refresh to arrive earlier than the file source; record the ordering of evidence instead of merely raising delay and declaring success.
4. Publish two revisions close together; verify the final version takes effect and document whether the intermediate revision was observed.
5. Roll back via a new revision; confirm behavior reverts to the prior limit and is not confused with a stale-config bug.

The exercise is complete when you have:

- Before/after source metadata and expected revisions free of secrets.
- The list of Pods/UIDs under check, explaining any membership changes or restarts.
- Evidence of the Watcher observing the source, resolving targets, and notification outcomes within actual log scope.
- Per-Pod results proving identical revision and behavior—not merely a screenshot of HTTP `200`.
- Convergence latency noting timing method, sampling interval, and any unconverged cases.
- Failure conclusions pinpointing the unproven stage alongside the next diagnostic step.

The value of observing Configuration Watcher lies in answering: which configuration revision reached where, which replicas are using it, and which behavior confirms it. This evidence base also helps decide whether Watcher/dynamic refresh is warranted for a configuration type, or whether a controlled rollout is better suited for startup-only changes.
