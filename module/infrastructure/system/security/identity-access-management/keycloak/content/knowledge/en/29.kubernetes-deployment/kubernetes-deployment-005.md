# Readiness, Liveness, Startup Probes, and Pod Lifecycle

A Keycloak Pod can show `Running` while still unable to accept logins. A Pod can also remain healthy while the database temporarily drops connectivity, or while waiting to finish in-flight requests before stopping. If Kubernetes treats every such condition as a reason to restart, a brief dependency blip can trigger simultaneous container restarts, spike database load, and prolong authentication downtime.

This lesson explains how to tie the three probe types to Keycloak's actual lifecycle: when initialization may continue, when traffic may be received, and when a restart is justified. The operational goal is to observe state transitions, drain Pods from request routing on time, and allow enough budget for orderly process termination.

Configurations below are illustrative examples for design and testing. Verify against your exact Keycloak, Kubernetes, Operator, ingress controller, and image versions before applying. Timing values are not guarantees for every environment.

## 1. Starting from a Login Outage Scenario

Suppose a system runs three Keycloak Pods serving the same authentication hostname. During peak hours, the database drops connectivity for about 20 seconds. Operations uses `/health/ready` for both readiness and liveness with short periods. When readiness reflects the database failure, liveness also fails and all three containers restart.

Once the database recovers, the Pods must reinitialize, reconnect, and warm needed state. Users experience not only the initial database outage window, but also the recovery gap while processes restart. Retries from browsers and applications add further pressure to the newly recovered system.

Incident analysis must answer three separate questions:

- Is the process initializing as expected and needing more time?
- Can the process accept new requests right now, or should it be temporarily removed from routing?
- Is the process broken in a way that restarting is likely to improve?

A probe is useful only when Kubernetes' action after failure matches the question being asked. Increasing timeouts without separating those three questions only makes faults harder to detect.

## 2. Distinguishing Pod, Container, and Serving States

Reading state at the right layer prevents adjusting probes for an error that happens before Keycloak even runs.

| Observation | Meaning to Check | Initial Investigation Direction |
| --- | --- | --- |
| Pod stays `Pending` | Prerequisites to run are unmet | Scheduling, resources, volumes, images, and events |
| Container `Waiting` | Container has not started the main process | Reason, image pull, config, or mounts |
| Container `Running` | Container process is executing | Proceed to check readiness and application errors |
| Pod has `Ready=False` | Not meeting conditions to receive traffic | Probes, other containers, and readiness gates if any |
| Restart count increases | Container has been restarted | Exit reason, events, and previous run logs |
| Shows `CrashLoopBackOff` | Container repeatedly fails, backoff applied | Exit cause or probe triggering termination |

`CrashLoopBackOff` is not an independent Pod phase. Do not infer root cause solely from the short status column in `kubectl get pods`; inspect container statuses and events. Kubernetes' [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) documentation distinguishes these state layers.

For example, if a certificate Secret fails to mount, increasing `startupProbe.failureThreshold` will not help the process start. If a container is `OOMKilled`, changing the health path does not add memory. If a Pod runs without becoming Ready, deleting it immediately destroys part of the evidence and may simply repeat the same configuration error.

A Pod may also contain sidecars. Readiness of the `keycloak` container alone does not guarantee the final Ready condition of the entire Pod. When logging incidents, record container name, Pod UID, and timestamps; a Pod name or IP alone does not uniquely identify a run.

## 3. Three Probes as Three Control Contracts

| Probe | Question | Upon Reaching Consecutive Failure Threshold |
| --- | --- | --- |
| Startup | Has the process passed the startup milestone defined by the probe? | Container is stopped and handled per restart policy |
| Readiness | Is the container currently ready to accept traffic? | Marked unready; this outcome alone does not request restart |
| Liveness | Is the container still in a state where it can keep running? | Container is stopped and handled per restart policy |

When a startup probe is defined, Kubernetes holds off running readiness and liveness probes until startup succeeds. Afterward, the startup probe stops running for the rest of the lifecycle; readiness and liveness take over their respective roles. This mechanism is described in [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Visualize the control flow as:

```text
Container starts
        |
        v
Startup not yet succeeded ---- exceeds failure threshold ---> stop container
        |
        | succeeded
        v
Readiness and liveness active
        |
        +-- readiness fails --> removed from traffic endpoints
        |
        +-- liveness fails to threshold --> stop container
```

Both post-startup probes retain distinct responsibilities. Passing readiness does not disable liveness; passing liveness does not force readiness to pass. Sound design allows a process to stay alive while temporarily unready rather than treating that state as contradictory.

## 4. Choosing the Right Keycloak Health Endpoints

Keycloak provides dedicated endpoints:

| Endpoint | Intended Purpose |
| --- | --- |
| `/health/started` | Startup probe |
| `/health/live` | Liveness probe |
| `/health/ready` | Readiness and eligibility to receive traffic |
| `/health` | Aggregated health checks |

Success returns `200`; failure returns `503`. Enable health during image build; also enable metrics if database connection pool checks are needed:

```bash
/opt/keycloak/bin/kc.sh build --health-enabled=true --metrics-enabled=true
```

This is a step in image creation, not a command to re-run on every Pod boot using an optimized image. The list of checks can vary by configuration and version. A `UP` response with `checks: []` does not prove the database was checked. See [Tracking instance status with health checks](https://www.keycloak.org/observability/health).

Do not point every probe at the aggregate `/health` endpoint merely because its name sounds comprehensive. An aggregated result can be affected by checks that should never trigger restarts. When reviewing manifests, verify both the path and the failure action rather than checking only that a URL returns HTTP.

Health endpoints also do not validate all login business flows. A synthetic OIDC test through the public hostname can detect broken redirects or misconfigured clients while internal health remains green. Such functional results support monitoring and troubleshooting; evaluate carefully before turning them into container restart triggers.

## 5. Understanding Startup Milestones with Asynchronous Bootstrap

Under current asynchronous startup behavior, when health is enabled, Keycloak may open HTTP and management listeners while continuing initialization. Startup and liveness can report `UP` early while readiness remains `DOWN` until initialization finishes. Hence, startup success does not mean database migrations have completed. [Configuring Keycloak for production](https://www.keycloak.org/server/configuration-production) documents this behavior and the `server-async-bootstrap=false` option when blocking listener opening until startup completes is desired.

A valid sequence can look like:

```text
t0  Keycloak process starts
t1  Management accepts connections; /health/started succeeds
t2  Liveness succeeds; readiness still fails during initialization
t3  Initialization completes; readiness succeeds
t4  Routing components update and begin sending requests
```

The interval from `t1` to `t3` is not automatically an error. If a dashboard watches only the startup probe, operators might mistakenly assume the Pod is ready for logins. If a load balancer only checks TCP port reachability, it may send traffic too early.

With port opening deferred until after initialization or in other versions, the startup budget may need to cover longer wait times. Measure milestones separately: container start, listener open, startup pass, readiness pass, and first successful functional request. A single aggregate metric named "startup time" easily obscures where delays occur.

Initialization taking longer than expected warrants alerting and investigation even while liveness passes. Lack of automatic restarts does not mean no intervention is needed; inspect logs, migration locks, database connectivity, and actual progress.

## 6. Illustrative Probe Configuration for a Self-Managed Workload

The following snippet belongs in `spec.template.spec` of an operator-independent workload managed by the operations team. It assumes health is built into the image, management serves HTTPS on port `9000` at root path `/`, and probes do not require client certificates. Image, database, hostname, TLS, resources, and remaining fields must be configured separately.

```yaml
terminationGracePeriodSeconds: 60
containers:
  - name: keycloak
    image: registry.example.invalid/identity/keycloak:approved-version
    args:
      - start
      - --optimized
      - --shutdown-delay=10s
      - --shutdown-timeout=30s
    ports:
      - name: management
        containerPort: 9000
    startupProbe:
      httpGet:
        scheme: HTTPS
        path: /health/started
        port: management
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 60
      successThreshold: 1
    readinessProbe:
      httpGet:
        scheme: HTTPS
        path: /health/ready
        port: management
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 2
    livenessProbe:
      httpGet:
        scheme: HTTPS
        path: /health/live
        port: management
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
      successThreshold: 1
```

The image name is illustrative and not a pullable image. Production deployments should pin approved images and immutable identifiers per release policy.

Readiness requires two consecutive successes to dampen premature re-entry after a single healthy response. This also slows routing recovery; retain it only if measurements show value. Startup and liveness use `successThreshold: 1` per Kubernetes rules.

Adding a large `initialDelaySeconds` across everything is unnecessary when an appropriate startup probe is configured. Still, omitting initial delay in this example does not replace measuring in a real environment. When endpoints, TLS, or paths differ from assumptions, fix the connection contract before adjusting timeouts.

## 7. Designing Timings with Budgets and Evidence

A simple rule of thumb for the startup budget is:

```text
Approximate startup retry budget = failureThreshold × periodSeconds
```

With `60 × 5`, we budget roughly 300 seconds for consecutive startup failures in the example. This is a design calculation, not an exact stopwatch guarantee; initial delay, probe execution duration, and scheduler timing all play a part. Do not sum these into a rigid SLA without measuring.

For readiness, balance both sides. Removing a Pod too slowly sends more requests to a failing target. Removing it too quickly on a few timeouts under load can shift all traffic onto remaining Pods. If the whole cluster is near CPU limits, progressive removal can overload remaining replicas and trigger cascading unready states.

Document configuration parameters alongside evidence:

| Parameter | Evidence to Collect |
| --- | --- |
| Startup budget | Time to open health on cold start, restart, and valid low-resource conditions |
| Readiness failure threshold | Typical transient failure duration and acceptable error budget |
| Readiness success threshold | Post-recovery flapping rate and time to restore capacity |
| Liveness timeout, threshold | Health latency under supported load and useful hang detection time |
| Probe period | Pod count, probe overhead, and required reaction speed |

`timeoutSeconds` must cover the actual probe round-trip under normal load. If health takes 800 ms under valid CPU throttling, setting timeout too tight produces false failures. Increasing timeout also cannot fix deadlocks or sustained database slowness; monitor latency, CPU throttling, memory, and wait reasons together.

Every configuration change should record a concrete rationale, such as: "Increased startup budget because measured cold-start management open time exceeded the prior threshold." Saying "increased to reduce errors" is not sufficient basis for future reviews.

## 8. Verifying the Actual Probe Path

Kubelet HTTP probes generally connect directly to the Pod IP and declared port; they do not route through the public hostname or ingress just because the app uses that hostname. Hence, proving the public login URL works does not prove kubelet can reach management.

Management defaults to port `9000`; scheme and relative path must be checked against actual configuration, as they can inherit main server settings. If you change the prefix, probe paths must change accordingly. Client certificate requirements may also be inherited. See [Configuring the Management Interface](https://www.keycloak.org/server/management-interface).

Notably, native Kubernetes HTTPS probes skip server certificate verification. Passing probes do not verify expiration, CA chain, or SANs. `httpGet` probes also lack arbitrary client-certificate configuration to satisfy mTLS. HTTP probe details are documented in [Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Verify each layer independently:

1. Can kubelet connect to the management address, port, and scheme?
2. Does the path reach the actual health handler rather than a login or proxy page?
3. Does mTLS permit the client executing the probe?
4. Do network policies, node firewalls, or service mesh allow that path?
5. Is TLS on the user-facing path monitored by tools that actually verify certificates?

If mandatory mTLS causes probes to fail, design an allowed check path aligned with the chosen network and security model. Changing management from `required` to `none` is an access-control change requiring design review, not a default trick to turn probes green.

Never expose management through the login ingress just to make probes easier to reach. Identify exact clients needing management access. Likewise, do not assume a namespaced NetworkPolicy definitely blocks or allows all node traffic; behavior depends on cluster networking and policy enforcement.

## 9. Keeping Dependency Outages Out of Unnecessary Restart Loops

Liveness should represent whether the process can continue functioning. Forcing liveness to perform a login against an external IdP means a network outage to that IdP could kill every Keycloak Pod even though restarting cannot fix the network.

For database failures, inspect actual checks and how readiness responds in your active version. If readiness already detects inability to serve, let routing handle that status while investigating the dependency. Do not copy database checks into liveness just to get another error indicator.

| Scenario | Operational Reasoning |
| --- | --- |
| External IdP unresponsive | Check IdP, network, and affected realm/client scope |
| Database briefly unavailable | Monitor readiness, pools, and recovery time; avoid mass restarts |
| Single Pod stops answering health | Liveness may help if endpoint and network paths are confirmed valid |
| Health passes, OIDC redirects fail | Investigate hostname, proxy, or client configuration |
| Health times out only under overload | Check resources and capacity before lowering restart thresholds |

This is operational reasoning from cause and effect. No generic health table automatically determines incident scope for every Keycloak setup.

Do not treat readiness as the sole load-shedding mechanism either. Systems still need request limits, headroom, timeouts, and bounded retries across tiers. If all Pods turn unready, the service may have zero serving targets; that must alert clearly. Never force them Ready just to turn dashboards green.

## 10. Readiness Changes Routing Across a Chain of Components

Readiness status propagates through kubelet, Pod status, EndpointSlices, and routing consumers. It is not an instantaneous global switch across every active connection.

EndpointSlices expose `ready`, `serving`, and `terminating` conditions. Terminating endpoints are normally excluded as ready targets for new traffic; some routing behaviors have exceptions, such as when all endpoints are terminating. Services with `publishNotReadyAddresses` also alter how readiness is exposed. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Therefore, when a Pod turns unready, distinguish:

- Are new requests still being assigned to that Pod?
- Are previously opened connections being reused by a proxy?
- Are in-flight requests allowed to finish?
- Is any consumer caching Pod IPs directly or using a separate endpoint list?

For Keycloak, a failure at the callback step can break an ongoing login flow even if new login requests shift to another Pod. You cannot conclude there is zero user impact simply because the Ready endpoint count dropped as expected.

Experiments should timestamp both readiness transitions and actual traffic observations at each tier. If EndpointSlices updated promptly while ingress continued sending new requests too long, raising startup thresholds has no effect. If ingress drained properly while clients still hit Pod IPs directly, fix the access path.

Passing probes, accurate endpoints, and successful user experience are three correlated pieces of evidence—none substitutes for the others.

## 11. Pod Termination: Draining Traffic and Allowing Time to Stop

During normal Pod deletion, Kubernetes starts the grace period timer, executes `preStop` if configured, and sends a termination signal to the process, typically `SIGTERM`. If the process is still running when the period expires, it can be forcibly killed. `preStop` execution time counts inside the grace period budget, not as extra time on top. Details are documented in [Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

Endpoint updates and process termination happen across separate components. Never assume every load balancer has removed the Pod before the application receives the termination signal.

```text
Pod termination requested
       |
       +--> update endpoint status --> routing tiers update
       |
       +--> hook if present --> stop signal --> application finishes work
                                                 |
                                       deadline exceeded
                                                 v
                                          forcibly terminated
```

Keycloak offers `shutdown-delay` for pre-shutdown preparation, giving load balancers time to reconfigure and keepalive connections to drain; `shutdown-timeout` governs in-flight HTTP requests and distributed cache stabilization. Option definitions are in [All configuration](https://www.keycloak.org/server/all-config). Confirm these options exist in your chosen image version.

With an illustrative 10s delay, 30s timeout, and 60s grace period, operations can budget:

```text
Grace period budget
  > actual hook duration if present
  + pre-shutdown preparation time
  + time allotted to complete work
  + buffer for execution and orchestration
```

This is a conservative planning budget, not a claim that every phase consumes its maximum or runs strictly sequentially across all versions. If a hook sleeping 30 seconds is added, recalculate the initial budget. Do not add `preStop: sleep` by habit and assume graceful shutdown is solved.

Operations should measure when the last new request reached the Pod, when the last in-flight request finished, and process shutdown logs. An overly short grace period nullifies timeouts configured inside the application.

## 12. Ensuring Signals Reach the Process and Understanding HA Limits

If an image uses a custom entrypoint script, the Keycloak launch step should replace the shell using `exec`:

```bash
#!/bin/bash
# Prepare only steps genuinely needed before starting the server.
exec /opt/keycloak/bin/kc.sh start "$@"
```

[Running Keycloak in a container](https://www.keycloak.org/server/containers) notes that a shell remaining as PID 1 without forwarding signals can prevent Keycloak from receiving `SIGTERM`. A long grace period does nothing if the process never learns it should begin shutting down. Inspect exit logs and exit timing during controlled tests.

Graceful shutdown handles only scenarios where an orderly stop is possible. Sudden node loss, power loss, or forced kills may bypass those steps. HA architecture still requires replicas, failure-domain distribution, sufficiently available database capacity, and an appropriate session/cache model.

Do not promise that no ongoing logins will be impacted simply because user sessions are persisted. An in-progress authentication flow holds different state and dependencies than an established session. Test starting login, callbacks, token refreshes, and active operations during Pod termination according to features actually used.

PDBs help limit certain voluntary disruptions through the eviction API; they do not prevent node failures and do not cover all deletions or rollouts. Workload controllers follow their own update rules. These limits are documented in [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

If three Pods require two Pods to handle peak load, tolerating the loss of one Pod makes sense only if the remaining two Pods and database actually have capacity. Manifest replica counts alone do not prove this. New Pod startup time, scheduling headroom, and cross-version compatibility must also be part of rollout planning.

## 13. With the Operator, Edit the Managed Configuration Source

If the Keycloak Operator owns the workload, do not patch self-managed probe snippets directly onto generated resources expecting them to persist. Subsequent reconciliation can reset them to the Custom Resource.

Current Operator docs provide top-level fields for the period and failure threshold of all three probes, for example:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: identity
spec:
  startupProbe:
    periodSeconds: 5
    failureThreshold: 60
  readinessProbe:
    periodSeconds: 5
    failureThreshold: 3
  livenessProbe:
    periodSeconds: 10
    failureThreshold: 3
```

This is an illustrative snippet, not a complete deployable CR. Verify the installed CRD schema and Operator version. Do not assume all Kubernetes Probe fields are supported on the CR. `unsupported.podTemplate` carries limited support without the same guarantees as official fields. See [Keycloak Operator Advanced configuration](https://www.keycloak.org/operator/advanced-configuration).

Change processes must clearly establish probe ownership: self-managed manifests or the Operator. After reconciliation, inspect the created Pod to confirm effective values and observe behavior. Comparing only against Git files without inspecting applied cluster resources can miss defaults, merges, or rejected fields.

Shutdown parameters, management TLS, and paths must also go through Operator-supported configuration mechanisms for the matching version. Never rely on direct workload edits as the final step in a long-term runbook.

## 14. Investigating via Events, Logs, and Routing Paths

The commands below are read-only inspection examples. Replace namespace, selector, Pod name, and Service with real values; run only with authorized access.

```bash
kubectl get pods -n identity -l app=keycloak -o wide
kubectl describe pod -n identity keycloak-0
kubectl get events -n identity --sort-by=.metadata.creationTimestamp
kubectl logs -n identity keycloak-0 -c keycloak --timestamps
kubectl logs -n identity keycloak-0 -c keycloak --previous --timestamps
kubectl get endpointslice -n identity \
  -l kubernetes.io/service-name=keycloak -o yaml
```

`--previous` helps when a container has restarted, provided the previous run's logs are still retained by the node/system. The name `keycloak-0` is illustrative; your workload may use another naming convention. Never share full logs publicly if they contain user data, tokens, or sensitive configuration.

A practical investigation sequence:

1. Determine start time and blast radius: one Pod, several Pods, or the entire service.
2. Read container reasons and events to distinguish probe timeouts, failing HTTP codes, connection errors, or self-exits.
3. Correlate current logs with the previous run, restart count, and resource limits.
4. Check whether endpoints, scheme, port, and prefix match effective configuration.
5. Inspect endpoint conditions and verify whether routing layers consume them as expected.
6. Correlate with database metrics, network, CPU, and functional errors over the same timeline.

If seeing `connection refused`, check listener and target before raising timeouts. On TLS handshake failures, check scheme and mTLS. On `404`, check prefix or endpoint. On `503`, inspect health check status rather than treating every `503` as a network fault.

An important signal is failing readiness while restart count stays flat—this can be exact intended behavior. Conversely, rising restart counts during a database connection outage require investigating why liveness or the process caused restarts.

## 15. Practicing End-to-End Lifecycle Validation

Run fault-injection scenarios in a test environment with appropriate test data and authorization. This lesson does not execute these actions on a live cluster. Each scenario needs a prior hypothesis, timestamps, observed evidence, and acceptance criteria.

| Test Scenario | Evidence to Observe |
| --- | --- |
| Cold start | Milestones for container start, startup pass, readiness pass, and first request |
| Slower-than-normal initialization | No premature traffic; distinguish steady progress from deadlock |
| Wrong probe port, scheme, or prefix | Events pinpoint misconfiguration; avoid misdiagnosing as DB failure |
| Brief database interruption | Appropriate readiness and functional errors; no unintended mass restarts |
| High load within design envelope | Probes do not flap due to tight timeouts; remaining capacity holds |
| Orderly Pod termination | Signal reaches process, new requests drain, shutdown completes within budget |
| Abrupt Pod kill or loss | Measure affected auth flow scope and recovery duration |
| Controlled node drain | Observe eviction, PDB, replica spread, and replacement scheduling |
| Supported version rollout | New Pods take traffic only after readiness; track errors, capacity, and compatibility |
| All endpoints unready | Alerts fire with accurate scope and routing tier behavior is understood |

In every test, collect at minimum: Ready Pod count, restart count, state transition timestamps, errors and latency of representative auth flows, database latency, and Pod resources. Align measurements on a shared timeline so cause and effect are not reversed.

One design exercise is explaining why startup already succeeded while readiness still fails during a valid migration. Another is budgeting a Pod with a 5-second hook, 10-second pre-shutdown delay, up to 30 seconds to finish in-flight work, and an operations-defined buffer. Do not provide just a number; specify which telemetry would confirm or refute that budget.

Verification passes when operators can explain the action triggered by each failure type, prove routing layers genuinely drain Pods, and show evidence of orderly process shutdown. Probe settings and grace periods must stay tied to recorded versions, environments, and measurements so future adjustments remain evidence-based.