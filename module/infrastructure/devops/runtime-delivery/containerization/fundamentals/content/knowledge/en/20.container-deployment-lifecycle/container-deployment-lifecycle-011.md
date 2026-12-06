# Concepts of Blue-Green vs. Rolling and the Role of Proxies or Orchestrators

Blue-green deployment and rolling deployment are two application update strategies designed to minimize disruption when introducing a new version into production. Blue-green maintains two equivalent serving environments: one currently receiving traffic and a new one prepared in parallel. Once the new version is ready, the system shifts traffic to it. Rolling deployment updates groups of replicas in batches, keeping a portion of the old version serving while new replicas start up and pass checks.

A proxy or load balancer typically sits in front of the application to route requests to suitable instances, manage connections, and stop sending traffic to instances being drained from service. An orchestrator manages the workload's desired state, creates or replaces replicas, evaluates readiness, and paces rollouts. Proxies and orchestrators work together: the orchestrator spins up new endpoints, readiness confirms those endpoints are usable, and the proxy or service routing directs traffic to them.

Neither strategy guarantees zero downtime on its own. Outcomes depend on application and database compatibility, readiness checks, session handling, connection draining, spare capacity, proxy configuration, client behavior, and rollback readiness. In the **Safe Application Deployment and Update Lifecycle** chapter, learners need to understand these mechanisms to pick suitable release methods, verify running versions, and reduce update risk.

This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, distributing, and running images, managing networks, storage, resources, security, and the deployment lifecycle.

## 1. Why use a deployment strategy?

If you stop all old instances before starting new ones, the service becomes unavailable during:

1. Stopping old processes or containers.
2. Creating new containers and initializing the app.
3. Connecting to databases, caches, and dependencies.
4. Loading config, warming caches, or JIT compilation.
5. Confirming the app is ready to serve requests.

For applications with continuous user traffic, this outage window can drop requests, break connections, or disrupt active transactions. Deployment strategies organize version replacement to shrink service gaps and create verification checkpoints before shifting all traffic.

A deployment strategy must answer:

- Where and when is the new version started?
- How long does the old version keep serving?
- What criteria prove the new version is ready?
- Who or what component shifts traffic?
- How do we stop new requests while letting in-flight requests finish?
- If errors appear, how do we revert to the prior version?
- Are databases, message schemas, and data compatible between both versions?
- Is there enough CPU, memory, connections, and capacity to run both versions concurrently?

## 2. What is blue-green deployment?

Blue-green deployment maintains two equivalently configured deployment environments:

- **Blue:** the version currently serving live traffic.
- **Green:** the new version deployed and tested prior to receiving traffic.

At any moment, one environment usually handles most or all production traffic. Once Green is ready, a proxy, load balancer, router, or traffic controller directs requests to Green. Blue stays online temporarily to allow fast rollback if problems surface.

~~~text
                    Client
                       |
                       v
                Proxy / Load balancer
                       |
             traffic pointing to Blue
                       |
          +------------+------------+
          |                         |
          v                         v
      Blue v1                    Green v2
      serving                    deployed,
      production                 testing

After Green reaches readiness:

                    Client
                       |
                       v
                Proxy / Load balancer
                       |
             traffic shifted to Green
                       |
          +------------+------------+
          |                         |
          v                         v
      Blue v1                    Green v2
      retained for               serving
      rollback                   production
~~~

### 2.1. Blue-green workflow

1. Blue serves production traffic.
2. Deploy Green using the approved image digest and configuration.
3. Run smoke tests, readiness checks, and dependency checks against Green.
4. Verify database, session, queue, and data compatibility.
5. Update proxy or routing rules to switch traffic to Green.
6. Monitor error rates, latency, saturation, and logs post-switch.
7. If stable, keep Green as primary and place Blue on standby or decommission per retention.
8. If errors occur, switch traffic back to Blue if data state allows.

### 2.2. Strengths

- Lets you test the new version before exposing production users to it.
- Fast traffic switch when routing is properly prepared.
- Traffic-layer rollback is typically straightforward: point upstream or selector back to the old environment.
- Both environments can be verified independently.
- Can minimize service disruption during version cutover.

### 2.3. Limitations

- Requires enough capacity to run both environments concurrently—sometimes nearly double the application resources.
- Both environments must stay compatible with shared databases, caches, queues, and systems.
- Switching traffic does not automatically migrate active sessions or in-flight requests.
- If both share a database, schema changes must remain backward- and forward-compatible during transition.
- Misconfigured proxies, DNS, or selectors can send traffic to an unready environment.
- Blue is not a safe fallback if Green has already mutated data into a format the old version cannot parse.

### 2.4. Blue-green does not require duplicating every component

Both application environments can share databases, message brokers, or object storage. However, sharing raises compatibility and data-isolation demands. If Green runs a schema-breaking migration, Blue may fail if traffic reverts.

If a separate database is needed for testing, prepare appropriate test data and sync rules. Never copy sensitive production data into test environments without access controls and data masking.

## 3. What is rolling deployment?

Rolling deployment updates replicas in small batches. Rather than stopping all old instances at once, the system launches new replicas, waits for readiness, brings them into service, and then replaces the next batch.

~~~text
Initial:
  [v1] [v1] [v1] [v1]     all replicas running old version

Batch 1:
  [v2] [v1] [v1] [v1]     one new replica is ready

Batch 2:
  [v2] [v2] [v1] [v1]     continue replacing a batch

Batch 3:
  [v2] [v2] [v2] [v1]

Complete:
  [v2] [v2] [v2] [v2]     all replicas running new version
~~~

During a rolling update, multiple application versions coexist within the same service. Therefore, old and new versions must remain mutually compatible throughout the transition.

### 3.1. Rolling workflow

1. Determine current replica count and minimum capacity to preserve.
2. Create one or a batch of new replicas with the new image digest.
3. Wait for readiness probes to succeed.
4. Add new endpoints to routing and stop sending traffic to old replicas slated for replacement.
5. Wait for in-flight requests on old replicas to complete within drain timeout.
6. Stop and delete old replicas.
7. Repeat until all replicas run the new version.
8. Verify rollout status and actual runtime versions across all replicas.

### 3.2. Rolling control parameters

Orchestrators typically expose parameters to tune rollout speed and capacity:

| Parameter | Meaning |
|---|---|
| maxSurge | Extra replicas allowed temporarily above desired replica count |
| maxUnavailable | Maximum replicas permitted unavailable during rollout |
| minReadySeconds | Duration a replica must remain ready before being deemed stable |
| progressDeadlineSeconds | Time window within which a rollout must show progress before being marked stalled |
| terminationGracePeriodSeconds | Time allotted for a process to shut down gracefully |

Exact parameter names and behavior vary by orchestrator. In Kubernetes Deployments, maxSurge and maxUnavailable govern the RollingUpdate strategy; readiness and termination settings govern Pod lifecycles.

### 3.3. Strengths

- Eliminates maintaining two completely separate environments.
- Updates with less extra capacity than blue-green.
- Rollout speed is tunable to traffic load and risk tolerance.
- Orchestrators automatically swap replicas, track readiness, and flag stalled rollouts.
- Fits stateless services with multiple replicas capable of running versions side by side.

### 3.4. Limitations

- Old and new versions run simultaneously for an interval.
- API, message, or database compatibility bugs can emerge when versions interact.
- Faulty readiness checks can route traffic to replicas not truly ready to serve.
- Rollouts slow or stall if new replicas fail readiness.
- Rollbacks get complicated if migrations or side effects already altered data.
- Does not guarantee zero downtime if replica counts are too low, capacity is tight, or draining is poorly implemented.

## 4. Comparing blue-green and rolling

| Criterion | Blue-green | Rolling |
|---|---|---|
| Replacement mechanism | Prepare new environment then switch traffic | Replace replicas in batches |
| Coexisting instances | Two equivalent environments | Old and new replicas coexist mid-rollout |
| Extra capacity | May require nearly a second full app environment | Usually requires capacity for maxSurge or one batch |
| Traffic shifting | Usually one relatively clean routing switch point | Traffic shifts gradually as endpoints become ready |
| Rollback | Switch routing back to old environment if data is compatible | Orchestrator rolls back to previous revision |
| Proxy reliance | Usually needs explicit traffic-switching mechanism | Needs routing to ready replicas and removal of old ones |
| Orchestrator reliance | Can be done manually or via orchestrator | Usually needs a controller orchestrating replicas |
| Version compatibility risk | Both environments may share dependencies and data | Multiple versions serve the same service together |
| Best suited for | Apps needing isolated pre-switch validation and spare capacity | Multi-replica stateless services with continuous rollouts |

Neither choice fits every application. Blue-green suits cases requiring full pre-cutover environment testing and a clean switchover. Rolling suits multi-replica, version-compatible services updating incrementally without duplicating entire stacks.

## 5. Role of proxies or load balancers

A proxy or load balancer sits between clients and backends. It accepts requests, chooses backends, manages connections, and may perform TLS termination, host/path routing, rate limiting, or health-based selection.

In deployments:

- With blue-green, the proxy is typically the switch point shifting traffic from Blue to Green.
- With rolling, the proxy or service routing receives new endpoints as they turn ready and drops old endpoints as they drain or turn unready.
- Proxies can hold keep-alive, WebSocket, or HTTP/2 connections; switching routes does not make all existing connections vanish instantaneously.
- Proxies can perform weighted routing to split traffic by percentage if configured and supported.

### 5.1. Proxies do not know if a new version is safe

Proxies route based purely on configuration, health checks, or integrated signals. They cannot detect business logic bugs, incompatible migrations, or corrupted data in a new version.

Readiness endpoints must reflect real request-serving capability. If an endpoint returns 200 as soon as the process starts, the proxy may send traffic before the app connects to its database or loads configuration.

### 5.2. Switching upstreams in blue-green

A proxy can define two upstreams:

~~~nginx
upstream orders_blue {
    server orders-blue-1:8080;
    server orders-blue-2:8080;
}

upstream orders_green {
    server orders-green-1:8080;
    server orders-green-2:8080;
}

server {
    listen 80;
    location / {
        proxy_pass http://orders_blue;
    }
}
~~~

Here, traffic points to Blue. After Green passes checks, upstream configuration changes proxy_pass to orders_green, followed by a safe proxy reload per the proxy product's mechanism.

This configuration is illustrative; service names, DNS, reload steps, and connection draining depend on the environment. Never edit proxy files manually if a controller or pipeline manages configuration.

### 5.3. Weighted routing

Some proxies/load balancers split traffic by weight. For instance, route most traffic to Blue and a small percentage to Green, gradually increasing weight as metrics hold steady.

Weighted routing resembles canary releases more than pure blue-green. Traditional blue-green flips all traffic after a verification gate; combining blue-green with canary reduces risk before full cutover.

Traffic percentages should scale based on capacity, request types, user segmentation, and telemetry quality—never bump percentages solely on a timer while error rates or latency worsen.

### 5.4. Connection draining

When removing a backend from the pool, the proxy should stop sending new requests to it while letting in-flight requests finish within a reasonable grace window. This is connection draining.

Cases requiring attention:

- Long HTTP requests or large uploads/downloads.
- WebSockets and streaming connections.
- HTTP/2 multiplexing.
- Consumers holding broker or database connections.
- Write requests inside active transactions.

Drain durations must align across proxy, application, and orchestrator timeouts. Killing a container before requests finish causes client errors or forced retries.

## 6. Role of orchestrators

Orchestrators manage workloads toward a desired state. Operators declare replica counts, images, resource limits, health checks, and update strategies; the orchestrator creates, monitors, and replaces containers to converge on that state.

During rolling deployments, orchestrators typically:

- Create new replicas using the new revision.
- Wait for readiness before counting replicas as available.
- Cap surge replicas and unavailable replicas.
- Add new endpoints to service routing when ready.
- Terminate old replicas in order, honoring graceful shutdown periods.
- Track rollout progress and flag stalled/failed states.
- Support reverting to prior revisions within platform capabilities.

Orchestrators do not guarantee application data compatibility or safe rollbacks. They drive workload lifecycles per declarations; application teams remain responsible for readiness, shutdowns, schema migrations, and release policies.

### 6.1. Kubernetes Deployment rolling update

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api@sha256:FULL_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/app/drain"]
          terminationGracePeriodSeconds: 30
~~~

This manifest illustrates a four-replica Deployment allowing at most one extra replica and at most one unavailable replica during rollout. The readiness probe checks /ready; preStop and the grace period give the app time to stop taking traffic and drain active work. The /app/drain executable must exist in the image; avoid shell wrappers in shell-less distroless images.

In Kubernetes, Pod readiness determines whether the Pod enters Service endpoints. Liveness probes serve another purpose: detecting containers needing restart. Never substitute liveness for readiness.

### 6.2. Monitoring rollouts

~~~bash
kubectl rollout status deployment/orders-api
kubectl get deployment orders-api
kubectl get pods -l app=orders-api -o wide
~~~

These commands track rollout progress and replicas. Afterward, verify each Pod/container's image reference and imageID to confirm all run the intended artifact.

### 6.3. Kubernetes rollback

~~~bash
kubectl rollout history deployment/orders-api
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api
~~~

undo reverts to a prior revision from Deployment history. If policy requires rolling back to a specific digest, inspect the target revision's Pod template and actual image digest rather than relying on revision numbers alone.

### 6.4. Blue-green with Service selectors

Blue-green can be implemented using two Deployments and one Service. Blue and Green carry distinct labels; the Service selector initially points to Blue. Once Green passes readiness, update the selector so the Service targets Green.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
~~~

Once Green is ready, flip the selector's track to green. Ensure Pod template labels match the new selector and endpoints are ready before switching. Updating a Service selector changes routing only; it does not validate Green's business logic.

## 7. Docker Compose and proxies in blue-green deployments

Docker Compose is suited for defining and running container groups on one Docker host or in simple workflows. Compose is not a multi-node rolling-update orchestrator and does not provide built-in cluster rollouts, scheduling, health-aware traffic shifting, or rollbacks.

Blue-green can be simulated using two service groups or two Compose projects:

~~~yaml
services:
  api-blue:
    image: registry.example.com/team/orders-api@sha256:BLUE_DIGEST
    networks:
      - edge
      - app
  api-green:
    image: registry.example.com/team/orders-api@sha256:GREEN_DIGEST
    networks:
      - edge
      - app
  proxy:
    image: nginx:stable
    ports:
      - "80:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - edge
networks:
  edge:
  app:
    internal: true
~~~

This shows two versions running concurrently while the proxy picks the upstream. Production setups need health checks, proper DNS/service names, volume/config management, and safe proxy reload procedures. Never let both services publish the same host port.

### 7.1. Manual traffic switching

Simple workflow:

1. Start api-green with the new digest.
2. Check logs, health, and run test requests over the internal network.
3. Update nginx.conf to point upstream to api-green.
4. Validate proxy configuration syntax.
5. Reload the proxy safely.
6. Monitor metrics and errors.
7. Retain api-blue for rollback during the observation window.

The proxy must resolve backend DNS/service names. If containers are replaced and IPs change, ensure the proxy refreshes DNS or updates upstreams appropriately. Never assume container IPs remain static.

### 7.2. Limitations of manual switching

If proxy updates and app deployments are not coordinated within one workflow, inconsistent states arise: the proxy may point to Green before Green is ready, or Green may be removed while the proxy still routes traffic to it.

Pipelines should integrate validation, traffic switching, verification, and rollback. Across multiple hosts or many replicas, using an orchestrator or deployment platform with explicit rollout mechanisms gives far tighter control.

## 8. Readiness, health checks, and traffic acceptance criteria

Readiness determines whether an instance can serve requests. Liveness determines whether a process stays healthy against restart criteria. Startup probes shield slow-starting apps from premature liveness failures.

A solid readiness check verifies conditions actually needed to serve:

- Configuration loaded.
- Listeners opened.
- Mandatory dependencies connected (or degraded mode supported).
- Compatible migrations finished.
- Required workers or caches ready.

Avoid putting optional dependencies into readiness if one slow optional service would eject all replicas from traffic even when core functionality works. Readiness must match the actual service contract.

### 8.1. Health checks do not replace business testing

An endpoint returning HTTP 200 proves only that that handler succeeded. It does not prove complete request paths, payments, data writes, or external integrations work. Run bounded smoke tests and synthetic transactions before and after shifting traffic.

### 8.2. Avoiding readiness flapping

If readiness toggles rapidly due to short timeouts or flaky dependencies, endpoints repeatedly enter and leave routing. Tune timeouts, periods, failure thresholds, and success thresholds appropriately; monitor transition frequency and sustained ready time.

## 9. Graceful shutdown and connection draining

When replacing a replica, it must stop taking new requests while finishing active ones. Typical sequence:

1. Mark the instance unready or instruct the proxy to stop sending new traffic.
2. Wait for the endpoint to drop out of routing.
3. Let in-flight requests complete within the drain window.
4. Send SIGTERM to the main process.
5. App closes listeners, finishes transactions, flushes logs, and closes connections.
6. If the grace period expires before exit, the runtime sends SIGKILL.

Drain windows, proxy timeouts, and termination grace periods must be designed together. If the proxy waits 60 seconds while the orchestrator kills containers after 10 seconds, long requests still break.

### 9.1. PID 1 and signals

Applications must receive runtime signals and shut down cleanly. Use exec form in ENTRYPOINT/CMD so the app receives signals directly. With wrapper scripts, use exec to replace the shell with the application process when suitable.

Do not assume shells or init processes exist in distroless images. If the app spawns child processes, handle child reaping and shutdown explicitly.

## 10. Database and data compatibility during rollouts

In both blue-green and rolling deployments, old and new versions may access the database simultaneously. Schema-breaking migrations can break the old version even when rolling back traffic.

A standard approach is expand-contract:

1. **Expand:** add new columns/tables/indexes compatibly with the old version.
2. **Deploy:** ship the new app reading/writing both schemas as phased.
3. **Migrate:** move or backfill data via controlled jobs.
4. **Switch:** transition the entire workload to the new code and verify.
5. **Contract:** drop old columns or structures only after zero old consumers remain.

Never run breaking migrations before confirming no old replicas or consumers remain. Application rollback does not roll back database data; keep separate migration and data plans.

### 10.1. Message schema and event compatibility

If old and new versions share message queues, message schemas must stay compatible during rollout. Use additive changes, versioning, and consumers tolerant of unknown fields. Never deploy producers emitting formats that still-running old consumers cannot parse.

### 10.2. Sessions and caches

In-memory container sessions break when traffic shifts between environments. Use external session stores, stateless tokens, or deliberate affinity. Sticky sessions reduce backend flips, yet do not survive instance deletion or rollbacks.

Caches may store version-specific formats or semantics. When two versions share a cache, address key versioning and compatibility.

## 11. Capacity and resource limits

Blue-green needs enough capacity for the new environment while the old environment serves. Rolling needs enough capacity for extra maxSurge replicas and warm-up overhead.

Before rolling out, calculate:

- CPU and memory requests/limits for new replicas.
- Total database connections and connection pools with both versions active.
- File descriptor, thread, and process limits.
- Network bandwidth, storage I/O, and cache warm-up.
- Proxy/load balancer capacity.
- Added load from health checks, smoke tests, and traffic replay.

If hosts sit near memory limits, extra replicas can trigger OOM kills. Orchestrators may fail to schedule new Pods if capacity runs short, delaying or stalling rollouts.

### 11.1. Do not trade away minimum capacity for rollout speed

Overly high maxUnavailable can drop serving capacity below load demands. Overly high maxSurge can starve schedulers or spike dependency load. Tune values based on replica counts, redundancy, real traffic, and resilience.

For a single-replica service, rolling updates can cause outages if maxUnavailable stops the old replica before the new one is ready. Add at least one extra replica, configure surge capacity, or use blue-green behind a proxy. Account for resource capacity and session/data compatibility.

## 12. Rollbacks and rollout-halt criteria

Trigger rollbacks on measurable criteria, not gut feeling. Key signals:

- Error rate exceeds threshold.
- p95/p99 latency spikes significantly.
- Readiness failures or repeated replica restarts.
- Synthetic test success rate drops.
- Queue lag or processing duration climbs.
- CPU/memory saturation or throttling crosses limits.
- Database errors, connection exhaustion, or deadlocks rise.

### 12.1. Blue-green rollback

If Green fails after taking traffic, the proxy can revert routing to Blue provided:

- Blue is still running with sufficient capacity.
- Blue remains compatible with current database and message state.
- Green did not write data or break schemas in ways Blue cannot understand.
- Open connections and sessions are handled properly.

Do not delete Blue immediately after traffic switchover if fast rollback is required. Equally, do not leave old environments running indefinitely without patches, access reviews, and cleanup schedules.

### 12.2. Rolling rollback

Orchestrators can redeploy a previous revision or apply the old image digest. Verify the prior revision remains compatible with current schemas, secrets, and configs. If a rollout stalls, pause it and collect status, events, and logs before retrying.

### 12.3. Rollbacks do not undo side effects

If the new version sent emails, processed payments, wrote records, or emitted messages, shifting traffic back does not erase those side effects. Applications need idempotency, transactions, outboxes, or compensating workflows when required by the domain.

## 13. What is canary deployment and how does it relate to blue-green/rolling?

Canary deployment shifts a small percentage of traffic to the new version before ramping up. It bounds risk by limiting the slice of users or requests exposed to the new release.

Canary can leverage weighted proxy routing, service meshes, or traffic-splitting orchestrators. It differs from pure rolling updates because traffic percentages are explicitly weighted; in rolling updates, new replicas normally join the pool as they turn ready while old replicas are replaced incrementally.

Blue-green extends into canary when a proxy shifts partial traffic to Green before full cutover. Clearly define ramp-up criteria, user cohorts, rollback paths, and ways to prevent metric bias.

## 14. Roles and limitations of each component

| Component | Primary responsibility | Does not guarantee on its own |
|---|---|---|
| Reverse proxy | Accept requests, select upstreams, TLS, connection draining, weighted routing if supported | Business logic correctness or schema compatibility |
| Load balancer | Distribute traffic and eject backends by health/config | Creating or replacing containers without orchestrator integration |
| Orchestrator | Desired state, scheduling, replica lifecycle, readiness, rollouts, and platform rollbacks | Data migrations or application compatibility |
| Service discovery | Publish endpoints and update backend addresses | Verifying endpoints serve business requests properly |
| Application | Readiness, graceful shutdown, backward compatibility, side-effect safety | Orchestrating entire infrastructure |
| CI/CD pipeline | Build, test, publish, update configs, store release evidence | Runtime health without post-rollout verification |

Safe deployment systems weave these components into one controlled workflow.

## 15. Observing rollouts in production

During rollouts, track at least:

- Desired vs. available replica counts.
- Image/digest running on each replica.
- Readiness status and time-to-ready.
- Request count, error rate, and latency per version.
- CPU, memory, throttling, and restart counts.
- Connection counts, queue lag, and database errors.
- Draining connections and timeouts.
- Container create, start, die, stop, destroy, or rollout events.
- Deployment ID, source revision, and start/end timestamps.

Do not monitor only aggregate Deployment status. Mid-rollout, some replicas run the new image while others still run the old one. Verify every container or Pod against the target digest.

### 15.1. Correlation IDs and application versions

Logs and traces should carry service name, deployment ID, version/revision, and instance identity. As proxies route across replicas, traces pinpoint which backend version handled each request. Never log secrets or unnecessary personal data.

### 15.2. Detecting stalled rollouts

Rollouts can stall due to image pull failures, lack of capacity, failed readiness, crash loops, quotas, or admission policies. Check events, Pod/container statuses, logs, and scheduler messages to diagnose. Never inflate maxSurge or disable readiness merely to force a rollout status to complete.

## 16. Strategy selection examples

### 16.1. Stateless multi-replica API

An 8-replica API using stateless tokens and a database schema supporting two versions fits rolling updates:

- Spin up one or two new replicas per batch.
- Wait for stable readiness.
- Replace old replicas after connection draining.
- Monitor error rates and latency by revision.
- Halt rollout if new replicas fail readiness or errors spike.

### 16.2. Application needing full-environment testing

A system comprising web, API, and workers with coupled configuration fits blue-green when capacity allows:

- Stand up the full Green stack using pinned digests.
- Run smoke tests over an internal path.
- Verify workers do not double-process messages alongside Blue.
- Confirm compatible database migrations.
- Switch proxy to Green.
- Keep Blue ready for rollback on error.

### 16.3. Single-replica service

Rolling a single replica with maxUnavailable permitting old-replica shutdown before the new replica is ready creates downtime. Increase replicas, allow surge capacity, or deploy blue-green behind a proxy—factoring in resource capacity and session/data compatibility.

## 17. Common errors

| Symptom | Possible cause | Fix |
|---|---|---|
| Traffic hits new version and requests fail | Switched before readiness or insufficient smoke tests | Enforce readiness and test business flows |
| Proxy keeps routing to old containers | Slow DNS/upstream or endpoint updates | Check service discovery, reloads, and draining |
| In-flight requests severed during rollout | Short grace period or proxy lacks draining | Align timeouts across proxy, app, and orchestrator |
| Rolling rollout makes no progress | New Pods unready, low capacity, or image pull failure | Inspect events, readiness, scheduler, and registry |
| Blue rollback succeeds yet old app hits DB errors | Breaking schema migration | Use expand-contract and check schema compatibility |
| User sessions drop after cutover | In-memory instance sessions | Use external session stores or stateless tokens |
| Old and new versions process messages incompatibly | Breaking message schema changes | Use versioning and compatible schema updates |
| Two blue-green stacks conflict on ports | Both publish same host port | Publish port only on proxy or use distinct backend ports/networks |
| Rollout complete yet users see errors | Shallow readiness or metrics lack version breakdown | Add smoke tests, synthetic checks, and version-aware telemetry |
| Rollback fails to restore prior state | Side effects or mutated data | Design idempotency, migrations, and compensating flows |

## 18. Controlled deployment workflow

1. Pick blue-green or rolling based on topology, capacity, and compatibility.
2. Pin image digests and record release IDs.
3. Validate configs, secret references, resource limits, and networks.
4. Confirm migrations are compatible with both old and new versions.
5. Build purpose-specific readiness/liveness/startup checks.
6. Prepare proxy routes, service selectors, or orchestrator strategies.
7. Set maxSurge, maxUnavailable, drain timeouts, and grace periods for rolling updates.
8. Deploy the new version within bounded scope.
9. Run smoke tests and confirm readiness.
10. Switch traffic or advance replica batches incrementally.
11. Monitor metrics, logs, traces, and events by version.
12. Pause rollout or roll back if error thresholds trip.
13. Verify every replica runs the target digest.
14. Retain the old version for the required rollback window.
15. Clean up old resources once data and traffic stabilize.

## 19. Pre-release checklist

- Blue-green or rolling strategy matches replica count and capacity.
- Images are pinned by digest and release IDs recorded.
- Old and new versions stay database/schema-compatible through transition.
- Message schemas, cache keys, and sessions handle coexistence cleanly.
- Readiness reflects genuine request-serving capability.
- Proxy or service routing cleanly removes backends and drains connections.
- Graceful shutdown and termination grace periods are tested.
- Rolling updates set appropriate maxSurge/maxUnavailable when orchestrator-managed.
- Blue-green includes Green verification and a clear traffic-switching point.
- Measurable rollout-halt and rollback criteria exist.
- Metrics distinguish versions and replicas.
- Every replica/pod image digest is verified post-rollout.
- Plans cover side effects and migrations if rolling back.
- Old versions stay retained long enough yet follow a cleanup schedule.
- Deployment evidence and cutover timestamps are securely stored.

## 20. Concluding principles

Blue-green prepares a parallel environment and shifts traffic through a proxy, load balancer, or service routing. Rolling replaces replicas in batches, typically managed by an orchestrator handling desired state, readiness, capacity, and container lifecycles. Proxies route requests and drain connections; orchestrators manage workloads and pace rollouts. Both cooperate for controlled updates, yet neither replaces verifying application and data compatibility.

Minimizing downtime requires accurate readiness, graceful shutdown, connection draining, spare capacity, version-aware telemetry, and rollback planning. Database migrations, sessions, caches, message schemas, and side effects must support coexisting versions. Post-rollout, verify the digest and state of every individual replica rather than trusting aggregate service status alone.
