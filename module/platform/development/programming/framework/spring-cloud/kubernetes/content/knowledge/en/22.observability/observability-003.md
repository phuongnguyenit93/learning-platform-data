# Monitoring Kubernetes API Access Errors and Watch Lifecycle

A Spring application can still return HTTP 200 while `DiscoveryClient` fails to update backend addresses or Configuration Watcher fails to receive ConfigMap changes. Observing business requests alone is not enough: you need to know which component is calling the Kubernetes API, whether its watch can recover, and whether received data has actually been applied.

This lesson belongs to the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module. It focuses on Kubernetes API access errors and change-watch lifecycles, tied to service discovery, ConfigMap/Secret updates, and Pod operations. The signals below help decide whether to fix permissions, networking, the client, or the event-processing pipeline.

## 1. Identify the Right Component to Observe

Before searching for an error log line, trace the data path. Not every application using Spring Cloud Kubernetes directly opens a watch against the API server.

| Deployment Model | Where to Look for Kubernetes API Errors | Observable Impact |
| --- | --- | --- |
| `DiscoveryClient` using Fabric8 or Kubernetes Java Client directly | Process hosting the client and its corresponding API operations | Instance list stops updating; calls via Spring Cloud LoadBalancer pick stale addresses |
| HTTP `DiscoveryClient` via DiscoveryServer | Monitor HTTP on the application and Kubernetes API on DiscoveryServer | Application fails calling the server or the server returns stale data |
| Separately deployed Configuration Watcher | Watcher Pod and the clients inside it | Changes are missed or refresh notifications fail to send |
| Application reading mounted ConfigMap/Secret files | Volume update path and selected configuration loading mechanism | Files changed on disk, yet in-app values remain stale |

Spring Cloud Kubernetes supports different discovery implementations; namespaces and configuration locations also differ between direct clients and DiscoveryServer. Cross-check the actual implementation before choosing loggers, hooks, or API permissions. [DiscoveryClient Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Do not treat the word "watch" as a protocol guarantee. In the 3.3 discovery documentation, catalog watch also describes a scheduled heartbeat mechanism. This heartbeat is not a Kubernetes API `BOOKMARK` and does not prove all low-level watch connections are healthy. Specific properties must be checked against the version in use; do not arbitrarily mix client versions outside the project's compatible BOM.

Running scenario: `orders` runs in the `apps` namespace; a Watcher needs to monitor ConfigMaps for this service. After a configuration change, the application still uses the old values. Distinguish at least four stages:

```mermaid
flowchart LR
    API[Kubernetes API server] -->|LIST / WATCH| Client[Client or informer]
    Client --> Cache[Cache and processing queue]
    Cache --> Decision[Select applications to notify]
    Decision -->|HTTP refresh or Bus| Orders[orders application]
    Orders --> Applied[Configuration applied]
```

An active watch confirms only part of the path. Mismatched labels, failed refresh notifications, or configurations that do not support dynamic updates can all produce the same symptom at the end of the chain.

## 2. Understand the LIST-then-WATCH Lifecycle

For illustration, this lesson uses the common pattern: the client takes a snapshot via LIST, then watches changes from that snapshot's `resourceVersion`. Some Kubernetes/client versions support alternative stream initialization patterns; do not assume every implementation always emits these exact illustrative requests.

```text
1. LIST ConfigMaps in apps with the same scope and selector to watch.
2. Apply the full snapshot to the cache.
3. Capture the collection's metadata.resourceVersion as the starting cursor.
4. Open WATCH from that cursor.
5. Receive changes, update the cache, and hand work off to the handler.
6. If the stream closes, decide whether to resume or take a fresh snapshot.
7. When the application stops, cancel the watch and recovery tasks gracefully.
```

Illustrative requests:

```http
GET /api/v1/namespaces/apps/configmaps

GET /api/v1/namespaces/apps/configmaps?watch=true&resourceVersion=81234&timeoutSeconds=300&allowWatchBookmarks=true
```

`81234` is only an example value returned by the API server. Never manually increment the cursor or pick an arbitrary object's cursor in place of the initial snapshot collection's version. This lesson only uses `resourceVersion` as a cursor; do not subtract two values to compute latency in seconds. [Kubernetes API Efficient Detection of Changes](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

The observable states can be modeled as follows:

```mermaid
stateDiagram-v2
    [*] --> Listing
    Listing --> Watching: snapshot applied and watch opened
    Listing --> Backoff: retryable error
    Listing --> Blocked: permission or config error requiring intervention
    Watching --> Backoff: stream closed or network error
    Watching --> Listing: cursor expired
    Watching --> Degraded: handler error or queue stalled
    Backoff --> Watching: resume from still-valid cursor
    Backoff --> Listing: snapshot rebuild required
    Backoff --> Blocked: permission or config error confirmed
    Degraded --> Listing: designed reconciliation
    Blocked --> Listing: root cause fixed and client recovers
    Watching --> Stopped: application stopping
    Listing --> Stopped: application stopping
    Backoff --> Stopped: application stopping
    Blocked --> Stopped: application stopping
    Degraded --> Stopped: application stopping
    Stopped --> [*]
```

This is a model for designing logs and metrics, not mandatory state names inside a library. An initialized snapshot does not mean the stream is currently connected; an open stream does not mean callbacks have drained the queue.

### Events That Must Not Be Misinterpreted

- `ADDED`, `MODIFIED`, and `DELETED` describe object changes within the watched scope. They do not themselves confirm that the target application applied the configuration.
- `BOOKMARK` provides a stream progress checkpoint, not a business data change. The server does not guarantee sending it on a fixed cadence, even when requested by the client.
- An `ERROR` event requires inspecting the inner status object. A successful initial connection does not mean the stream will not report an error later.
- Long periods with no changes can be completely normal. Do not alert on "dead watch" solely because no `MODIFIED` event arrived for several minutes.

When using an informer, periodic resync callbacks can originate from cached data. They are not necessarily a fresh LIST over the network. Thus, callback counts or a "resync succeeded" log alone do not prove the API server connection was recently verified. [Fabric8 SharedInformer Example](https://github.com/fabric8io/kubernetes-client/blob/main/doc/CHEATSHEET.md#sharedinformers).

## 3. Classify Errors Before Deciding to Retry

Errors must be tagged with operation and phase: `get`, `list`, opening the watch, reading the stream, or running the callback. The same HTTP status on different requests can require different fixes.

| Signal | Initial Interpretation | What to Verify or Do |
| --- | --- | --- |
| DNS, connect timeout, connection refused | Cannot establish connection to target | In-Pod DNS, API endpoint, port, route, egress policy, proxy, or mesh |
| TLS handshake/certificate error | Cannot verify secure connection | CA, hostname/SAN, system clock, and trust configuration |
| `401 Unauthorized` | Credentials rejected | Token/certificate, audience, expiration, and how the client reloads credentials |
| `403 Forbidden` | Request denied for current identity/scope | Server-recognized user, verb, API group, resource, and namespace |
| `404 Not Found` | Request target does not exist or is not served | Specific object, namespace, group/version/resource, and APIs supported by the cluster |
| `400 Bad Request` | Invalid request | Selector, parameter, or invalid value; retrying the identical request usually will not help |
| `410 Gone` / `Expired` watch status | History needed to resume from cursor is no longer available | Rebuild snapshot and open watch with the new cursor |
| `429 Too Many Requests` | Request throttled or rejected due to load/policy | Respect `Retry-After` if present, back off, and check aggregate client load |
| `5xx` or gateway error | Possible transient server or intermediary failure | Controlled retry and cross-check control plane signals |
| EOF/stream closed | Could be watch timeout, shutdown, or connection drop | Close reason, session duration, and subsequent recovery |
| Callback throws exception or queue grows continuously | Client-side processing failure even if transport is healthy | Handler, deadlock, thread pool, backpressure, and reconciliation |

If credentials are not sent, the server may process the request as anonymous and return `403`; do not rely solely on the HTTP status code to conclude authentication succeeded. For `404`, distinguish a GET for a nonexistent ConfigMap from a LIST/WATCH against the wrong API collection.

A useful `403` error should lead to a concrete description, such as:

```text
Identity system:serviceaccount:apps:orders-runtime
is not permitted to watch configmaps in the core API group in namespace apps.
```

Do not replace this diagnosis with "Kubernetes is broken" and grant `cluster-admin`. If a deployment accidentally widened its watch to all namespaces, fixing the scope may be more accurate than expanding permissions.

### Handling `410 Gone` Properly

When a cursor is too old, reopening the stream with that same cursor can create an error loop. Under the LIST-then-WATCH model, recovery must fetch the current state again, replace/reconcile the cache per the client's contract, and open a watch from the new snapshot's version. Inspect both connection-open errors and `ERROR` events inside the stream. [Kubernetes: Recovering from Expired Watch History](https://kubernetes.io/docs/reference/using-api/api-concepts/#efficient-detection-of-changes).

Relisting must detect objects deleted during the disconnection window. Merely adding objects currently on the server into an old cache can retain deleted objects. When using a library informer, let the standard mechanism manage the cache; never mutate its internal structures directly from an external monitoring thread.

### Handling Credentials and Load Properly

Modern ServiceAccounts typically use time-bound tokens projected into the Pod and rotated by the kubelet. Clients must use a credential provider compatible with that lifecycle; copying a token once into a static configuration string will eventually break. Never print tokens to logs for debugging. [ServiceAccounts and Tokens](https://kubernetes.io/docs/concepts/security/service-accounts/).

`429` errors may relate to API Priority and Fairness. Operations teams can inspect control plane metrics such as `apiserver_flowcontrol_rejected_requests_total` and queue wait times if they have access. Do not assume increasing client-side retries will help the server recover faster. [API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/).

## 4. Designing Logs for Both Errors and Recovery

Each log line should correlate an error to a specific watch, without containing Secret payloads or entire configurations. A custom-designed schema might include:

| Field | Example or Meaning |
| --- | --- |
| `component` | `configuration-watcher`, `discovery-server`, `orders-runtime` |
| `client` | `fabric8` or `kubernetes-java` |
| `watch_scope` | Stable name such as `apps-configmaps`; not a random ID |
| `operation`, `phase` | `watch` / `open`, `stream`, `callback` |
| `api_group`, `resource`, `target_namespace` | `core`, `configmaps`, `apps` |
| `outcome`, `http_status`, `reason` | Standardized classification; status may be absent on transport errors |
| `attempt`, `retry_delay_ms`, `elapsed_ms` | Distinguishes tight loops from backed-off recovery |
| `watch_session` | Connection session ID used in logs to link milestones |
| `resource_version` | Cursor when truly needed for investigation; never use as a metric label |

The JSON lines below are illustrative formats emitted by an application or an added observability layer, not default logs guaranteed by Spring Cloud Kubernetes:

```json
{"event":"watch_open_failed","component":"configuration-watcher","watch_scope":"apps-configmaps","operation":"watch","phase":"open","resource":"configmaps","target_namespace":"apps","http_status":403,"reason":"forbidden","attempt":1}
{"event":"watch_closed","component":"configuration-watcher","watch_scope":"apps-configmaps","phase":"stream","reason":"transport","retry_delay_ms":2400,"watch_session":"w-17"}
{"event":"relist_completed","component":"configuration-watcher","watch_scope":"apps-configmaps","reason":"expired","snapshot_applied":true,"elapsed_ms":340}
{"event":"watch_recovered","component":"configuration-watcher","watch_scope":"apps-configmaps","disconnected_ms":2800,"watch_session":"w-18"}
```

Set log level policies according to operational meaning:

- `INFO`: initialization completed, key state transitions, recovery, and requested shutdown.
- `DEBUG`: expected reconnect details or frequent events during bounded investigations.
- `WARN`: transient disconnects, required relists, or abnormally rising retry counts.
- `ERROR`: persistent permission/configuration errors, inability to synchronize, or loss of required processing capacity per system policy.

Do not log full stack traces on every reconnect with the same cause. Log the first occurrence, count repetitions, emit summaries over a time window, and always keep recovery logs. In particular, closing a watch upon receiving SIGTERM must be recognized as shutdown to avoid false alerts during rolling deployments.

A starting log level configuration could be:

```yaml
logging:
  level:
    org.springframework.cloud.kubernetes: INFO
    io.fabric8.kubernetes.client: WARN
    io.kubernetes.client: WARN
    com.example.platform.kubernetes: INFO
```

The last package is a logger owned by your project. Enable DEBUG temporarily only for the exact package in use; never enable wholesale HTTP wire logging or dump request/response bodies. For Watcher, the documentation provides dedicated loggers for investigating configuration source selection and notification dispatch. [Configuration Watcher Logging](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Logger names, callbacks, and interceptor hooks depend on client version. Keep a compatible BOM, verify actual dependencies, and do not add a second client just to obtain loggers. For Kubernetes Java Client, `ReflectorRunnable` is one place that explicitly shows the list/watch flow and error handling; check the exact tag matching your project version when integrating hooks. [ReflectorRunnable Source](https://raw.githubusercontent.com/kubernetes-client/java/master/util/src/main/java/io/kubernetes/client/informer/cache/ReflectorRunnable.java).

## 5. Metrics Must Answer Concrete Questions

The `platform_k8s_*` names in this section are **proposed custom-instrumented metrics**, not a built-in metric suite from Spring Cloud Kubernetes. Unless you wire a log adapter, listener, or instrumentation into the actual client, these series will not appear automatically in Actuator.

| Proposed Metric Exported to Prometheus | Type | Measurement Contract |
| --- | --- | --- |
| `platform_k8s_api_calls_total` | Counter | API calls by `operation` and `outcome`; for watches, count only session-open outcomes, not each event as a request |
| `platform_k8s_watch_connected` | Gauge 0/1 | Client observes an open watch session; does not prove the entire pipeline is making progress |
| `platform_k8s_watch_disconnects_total` | Counter | Number of times an open session was lost, classified by bounded `reason` |
| `platform_k8s_watch_reconnects_total` | Counter | Number of sessions successfully reopened after an interruption |
| `platform_k8s_relist_total` | Counter | Number of relists executed, separating reason and outcome |
| `platform_k8s_cache_initialized` | Gauge 0/1 | Initial/recovery snapshot fully applied per cache contract; does not assert data is always fresh |
| `platform_k8s_watch_disconnected_seconds` | Gauge | Continuous duration without an open session; 0 once reconnected |
| `platform_k8s_callback_duration_seconds` | Timer/histogram | Callback execution duration, separated from connection wait time |
| `platform_k8s_event_queue_depth` | Gauge | Pending work waiting to be processed if an observable queue exists |

Attach `resource`, `target_namespace`, and `watch_scope` from a finite configuration set. The `outcome` label can be standardized to `success`, `unauthorized`, `forbidden`, `expired`, `throttled`, `server_error`, `transport`, `invalid_request`, `other`. Infrastructure labels such as Pod/instance can be added by the scraping system.

Never put `resourceVersion`, tokens, raw exception messages, object UIDs, full URLs, or watch session IDs into metric labels. They explode time-series cardinality and can leak data. Session IDs belong in access-controlled logs instead.

With Micrometer, counters record occurrence counts and are typically analyzed via rate of increase; gauges represent instantaneous state at sample time. Timers already include a count for timed invocations, so do not create a duplicate counter for the same samples. [Micrometer Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html), [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

### Signal Update Rules

The pseudocode below describes the observation contract; specific hooks must be wired into the implementation in use:

```text
when starting a required scope:
    connected = 0
    cache_initialized = 0
    start tracking disconnected duration

when LIST returns:
    record API outcome
    set cache_initialized = 1 only after the snapshot is fully applied

when WATCH actually opens:
    record session-open outcome
    connected = 1
    end interruption duration
    if recovery session: increment reconnects

when an open stream closes:
    connected = 0
    start interruption duration if not already started
    increment disconnects by standardized reason
    let the client/informer own recovery

when cursor expires:
    mark cache consistency as no longer guaranteed
    track relist and new snapshot application
    do not pretend data is fresh merely because an open-session request succeeded

when callback fails:
    record processing error and queue/reconciliation state
    do not automatically infer transport was disconnected

when stopping:
    cancel watch and retry tasks
    distinguish shutdown from an outage needing recovery
```

If the cache has not initialized, combine that signal with startup duration to alert. If a snapshot exists but connectivity drops, retain the last snapshot according to application policy while marking a degraded state. Never update a "data refreshed" timestamp on failed retry cycles.

## 6. Do Not Confuse Event Age with Data Freshness

A low-churn namespace might see no events for hours. Last event age, last LIST age, and object age have different meanings:

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| No recent `MODIFIED` | No change of that kind was observed | That the watch is broken |
| `BOOKMARK` received | Stream confirmed progress up to that checkpoint | That downstream handlers finished or future bookmarks will arrive on schedule |
| Watch currently open | Client has not observed session termination | That there is no half-open connection or hung callback |
| Recent successful LIST | API returned a snapshot at that read time | That the final application applied the snapshot |
| `cache_initialized=1` | Cache built per measurement contract | That the cache stays accurate indefinitely if connectivity drops |

Do not use `metadata.creationTimestamp` to measure propagation time of a ConfigMap edit. That field is the object's creation time, not the timestamp of individual updates. Do not interpret numeric differences in `resourceVersion` as milliseconds.

If end-to-end proof is needed, design a dedicated canary in a test environment or approved operational workflow: modify a harmless annotation on a canary ConfigMap matching the exact namespace/selector, then confirm the processing pipeline sees the new version. Use the measurer's own clock from change emission to confirmation receipt; never put Secret values in canary signals.

A canary proves only the scope it actually traverses. A ConfigMap canary does not prove Secret watches in another namespace are healthy; a callback receiving an object does not prove every application replica refreshed. Systems not requiring dynamic refresh do not need extra configuration-change canaries for that purpose.

## 7. Alerting on Disconnection Duration and Recovery Capacity

The PromQL examples below assume the custom metrics from section 5 are implemented. Thresholds are illustrative and should be tuned to your system's acceptable recovery window.

Detect permission errors occurring within a five-minute window:

```promql
sum by (watch_scope, target_namespace, resource, outcome) (
  increase(platform_k8s_api_calls_total{outcome=~"unauthorized|forbidden"}[5m])
) > 0
```

This signal is for investigation and does not itself prove the error is still ongoing: requests may have recovered afterward. For alerting, combine current state with outage duration; avoid simply slapping `for` onto a historical counter and treating it as a continuous failure check.

Example alert for a required scope disconnected for an extended period:

```yaml
groups:
  - name: kubernetes-client-watch
    rules:
      - alert: KubernetesWatchDisconnected
        expr: platform_k8s_watch_disconnected_seconds > 120
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Kubernetes watch has not recovered within the allowed window"
```

With the measurement above, the condition begins right after two minutes of interruption and must hold for one more minute to fire. Apply this only to scopes expected to stay active; intentionally disabled watches or shutting-down applications must be handled in alert design.

Dashboards should place side by side:

1. API errors by operation/outcome, reconnect rates, and relist rates.
2. Disconnection duration, cache initialization state, queue depth, and callback duration.
3. Changes in discovered instance count or application notification target selection.
4. Refresh dispatch outcomes and per-replica apply status, if the system uses that flow.

Monitor missing metrics as well: when a Pod dies or an exporter cannot be scraped, rules built on a vanished series may not fire as expected. Maintain separate scrape/workload health alerts. Do not increase API server polling on every `/health` request just to generate extra connectivity evidence.

## 8. Runbook for Verifying Permission and Scope Errors

The commands below are for learners to run against a cluster they are authorized to inspect. They do not require reading Secret contents.

### 8.1. Identify the Real Pod and ServiceAccount

```shell
kubectl -n apps get pods -l app=orders -o wide
kubectl -n apps get pod orders-xxxxx -o jsonpath='{.spec.serviceAccountName}'
kubectl -n apps get pod orders-xxxxx -o jsonpath='{.spec.automountServiceAccountToken}'
kubectl -n apps get serviceaccount orders-runtime -o yaml
```

Replace Pod and ServiceAccount names with real values. If the Pod does not declare `automountServiceAccountToken`, also inspect the ServiceAccount configuration and actual projected volumes; an empty field alone cannot prove whether a token is mounted.

When the error occurs in Watcher or DiscoveryServer, run this step on that component's Pod. Checking `orders`'s ServiceAccount will not explain a watch owned by the Watcher Pod.

### 8.2. Check Each Verb on the Exact Resource

Assuming a RoleBinding is attached directly to ServiceAccount `orders-runtime`, test:

```shell
kubectl auth can-i get configmaps -n apps --as=system:serviceaccount:apps:orders-runtime
kubectl auth can-i list configmaps -n apps --as=system:serviceaccount:apps:orders-runtime
kubectl auth can-i watch configmaps -n apps --as=system:serviceaccount:apps:orders-runtime
kubectl auth can-i list services -n apps --as=system:serviceaccount:apps:orders-runtime
kubectl auth can-i watch endpointslices.discovery.k8s.io -n apps --as=system:serviceaccount:apps:orders-runtime
```

`get`, `list`, and `watch` are distinct permissions. `get=yes` does not guarantee an informer can initialize or watch. The last resource applies only if your actual implementation uses `EndpointSlice`; clients using `Endpoints` must check the corresponding resource.

The `--as` flag requires the operator to have impersonation permissions. If permissions are granted via groups, simulate the relevant groups with `--as-group` when permitted; otherwise perform checks using the workload's actual credentials via an approved diagnostic tool. A passing result from your personal admin account does not verify workload permissions. [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Valid permissions also do not prove the Pod's network path, TLS, and runtime credentials are all healthy. Conversely, an impersonation error on the checking user's account is not a `watch` error of the target ServiceAccount.

### 8.3. Narrow Down Namespace and Resource

Example rule needed for a component that only reads/watches ConfigMaps in namespace `apps`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-observer
  namespace: apps
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
```

A Role must be bound via an appropriate RoleBinding to take effect. This is only the ConfigMap rule for the example, not a complete permission set for deploying every type of `DiscoveryClient` or Configuration Watcher. Never add Secret permissions if the component does not use them.

If the watch is opened cluster-wide while only a Role in `apps` exists, re-check the namespace selection intent. Permissions restricted by `resourceNames` must also be checked against actual LIST/WATCH requests and field selectors—do not assume GET permission for one name automatically applies to a collection watch.

## 9. Runbook for Verifying Transport, Stream, and Handler

After confirming identity and scope, proceed in order:

1. **Transport:** verify the API endpoint the client actually uses, DNS, port, CA, egress policy, and proxy from the exact Pod. Use authorized diagnostic tools; never disable TLS verification to mask CA errors.
2. **Session open:** determine the HTTP status or transport error. Record request timestamp, operation, and standardized reason.
3. **Stream read:** determine how long the session stayed open, whether it closed on expected timeout or abnormal reset, and whether an `ERROR` event appeared.
4. **Recovery:** look for a successful reopen or completed relist. Do not stop investigating at a `"will retry"` line.
5. **Processing:** inspect callbacks, executors, queues, and cached data actually used by the component.
6. **Application:** for Watcher, verify whether the source was selected, which applications received notifications, and per-instance outcomes.

Read logs and Kubernetes events using:

```shell
kubectl -n apps logs pod/orders-xxxxx --since=15m
kubectl -n apps logs pod/orders-xxxxx --previous
kubectl -n apps describe pod orders-xxxxx
kubectl -n apps get events --sort-by=.metadata.creationTimestamp
```

`--previous` is only useful when a previous container exists; for multi-container Pods, specify `-c`. Kubernetes Events do not automatically capture every HTTP error received by a Java library. Cross-check client logs and API server operational telemetry if authorized.

Signs of callback trouble typically include an open watch paired with growing queues, lengthening processing times, or missing apply confirmations. Avoid slow requests or long business logic directly inside callbacks if they block the event-processing thread. Callbacks should be idempotent and paired with reconciliation; never treat a watch stream as an exactly-once business delivery queue.

## 10. Retries, Timeouts, and Probes Must Support Recovery

For transient errors, the general rule is bounded backoff with jitter; if the server provides `Retry-After`, honor that wait directive. Never wrap an outer infinite retry loop around an informer that already handles reconnects, as that can spawn duplicate watches and amplify load.

```text
transient transport or server error:
    use retry/backoff supported by the implementation
    track outage duration and attempt count

expired cursor:
    let list/watch rebuild the snapshot
    confirm cache and stream recovery

persistent permission or invalid request error:
    emit a signal requiring intervention
    fix credentials, RBAC, scope, or request
    do not rapidly repeat an unchanged request
```

Connection timeout, HTTP client read timeout, server-side watch timeout, and callback processing timeout are separate budgets. A watch is inherently a long-lived request; applying a short timeout meant for normal GETs can trigger continuous reconnects. Property names and timeout semantics depend on the implementation: never copy Fabric8 settings verbatim to Kubernetes Java Client or vice versa. [Spring Cloud Kubernetes Client Properties](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html), [Fabric8 Configuration](https://github.com/fabric8io/kubernetes-client#configuring-the-client).

Probes should also reflect business needs:

- Do not tie liveness directly to API server reachability. A control plane hiccup is not necessarily cured by restarting the entire application.
- If a required backend list or safe configuration is not yet present to serve traffic, readiness can remain unready per designed policy.
- If the application can continue serving safely with the last snapshot for a period, keeping service up while emitting degraded status/alerts may be better than evicting all replicas immediately.

Staleness tolerance must be defined by data type. Stale backend addresses, UI settings, and Secrets requiring rotation carry different risks; do not apply a single threshold without a clear operational decision.

## 11. Exercises and Criteria for Proving Recovery

In an isolated test environment, design the following tests using a mock server, fault-injecting proxy, or reversible permission/scope changes. Never generate load to force a production API server to return `429`.

| Scenario | Signal to Observe | Completion Evidence |
| --- | --- | --- |
| GET allowed but WATCH denied | Permission error on exact verb/phase, not misreported as DNS | After fixing permissions, stream opens and test change is processed |
| Stream closes at expected timeout | Session close, controlled reconnect, low log noise | New session operates without restarting the Pod |
| Cursor expired | Classified as `expired`, relist tracked | New snapshot applied, deleted objects removed from cache |
| Brief network disruption | Disconnected duration rises, retries wait between attempts | Reconnect/relist runs as needed and pipeline resumes progress |
| Namespace produces no changes | No data events, yet no false alerts fired | Connectivity/scope-check signals remain healthy |
| Slow or failing handler | Abnormal queue/callback signals even while watch remains open | Queue drains or reconciliation completes |
| Watcher receives ConfigMap update but refresh is rejected | Watch stage succeeds, notification dispatch stage fails | Target app and required replicas apply the change |

A concise investigation note should record: the component owning the API client, client version, watch scope, identity, failing operation, root cause, outage/recovery timestamps, and proof that data was processed. "Pod restarted" or "error logs stopped" alone does not prove recovery.

Finally, observe only the mechanisms actually chosen for your deployment. If an application uses DNS Services and updates configuration via rolling restarts, do not add direct watches or grant Kubernetes API permissions solely to populate a dashboard. When dynamic discovery or Configuration Watcher is used, clear visibility into desynchronization and recovery is part of operating that feature.
