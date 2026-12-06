# Implementing Blue-Green with Two Machine Groups and Controlling the Traffic Switch Point

Blue-Green is a deployment strategy that maintains two independent server groups: the **Blue** group serving the current version and the **Green** group running the new version. The deployment team prepares Green, verifies its health and business journeys, and then switches the routing point so traffic flows to Green. If the new release fails and data state remains compatible, traffic can be shifted back to Blue rapidly.

This lesson belongs to the **VMs and Servers** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. Learners will design two machine groups, build the Green environment from controlled images/configurations, select a traffic switch point via load balancer/reverse proxy/DNS, prepare health checks and connection draining, perform conditional cutover, observe post-switch behavior, and execute rollback.

## 1. How Does Blue-Green Work?

Blue-Green maintains two machine groups capable of running the same application:

- **Blue:** the group currently serving production traffic.
- **Green:** the newly provisioned group tested before receiving production traffic.

At any given moment, typically only one group is designated as the primary serving pool, though both groups coexist during preparation and the rollback window. The **traffic switch point** is the component deciding which group receives requests: a load balancer, reverse proxy, gateway, service discovery, or DNS.

~~~text
                         Users
                           |
                           v
                 Traffic switch point
                 (LB / Proxy / Gateway)
                           |
                 +---------+---------+
                 |                   |
              Blue pool           Green pool
              VM group            VM group
              App v1              App v2
                 |                   |
                 +---------+---------+
                           |
                    Shared dependencies
                 DB / Cache / Queue / APIs
~~~

Before cutover, the routing point directs production traffic to Blue. Green is provisioned from defined artifacts and configurations, warmed up, and tested over a private access path. Once gates pass, the traffic switch point is updated to send requests to Green. Blue is retained for a defined rollback window.

Blue-Green does not automatically guarantee safe rollback. If Green has written data Blue cannot understand, or emitted irreversible events/side effects, shifting traffic back to Blue can leave the system in an inconsistent state. Databases, caches, queues, and API contracts must remain compatible while both groups coexist.

## 2. Why Deploy Using Two Machine Groups?

For VMs or physical servers, machine groups can be:

- Two Auto Scaling Groups or Managed Instance Groups.
- Two sets of VMs managed by Terraform/Ansible or provisioning tools.
- Two server pools in a load balancer.
- Two independent clusters across subnets or availability zones.
- Two sets of instances launched from the same golden image structure but different release/config revisions.

Separating groups allows the team to prepare the new release while the current version keeps serving. It also creates a clean boundary for validation and traffic shifting. However, both groups require sufficient resources and consistent configuration across networking, IAM, firewalls, monitoring, certificates, and dependency access.

### Components of a Blue-Green Release

| Component | Role |
| --- | --- |
| Image/artifact | Defines the exact application version installed on VMs |
| Configuration revision | Specifies configuration, feature flags, and secret versions per group |
| Blue machine group | Stable group currently serving traffic |
| Green machine group | New group provisioned and warmed before cutover |
| Traffic switch point | Selects which backend pool receives production traffic |
| Health check | Verifies machines and application qualify to accept requests |
| Monitoring | Compares errors, latency, traffic, saturation, and business KPIs |
| Shared state | Database, cache, queue, object storage, or sessions |
| Release controller/runbook | Coordinates build, verification, cutover, rollback, and evidence retention |

## 3. Building Two Groups from One Standard Source

Blue and Green should be created from immutable images or repeatable provisioning workflows. Never configure individual machines manually, as drift between instances can make test results unrepresentative of the group.

A VM group must specify:

- Image ID, image version, or checksum.
- Application build/commit and package version.
- Operating system, kernel, and runtime.
- Startup service/systemd unit or Windows service.
- Config revision and secret references.
- Security group/firewall/network routes.
- IAM/service identity and dependency permissions.
- Disk layout, mounts, log paths, and certificates.
- Monitoring agents, log shipping, and alert labels.
- Instance type and CPU/memory/disk/network capacity.
- Health check endpoint and port.

### Immutable Images and Revisioned Configuration

Prefer building a new image for Green rather than updating packages directly on running VMs. Immutable images establish exactly which components were tested.

Example metadata for a group:

~~~yaml
release:
  id: checkout-2026-11-30.2
  application_version: v5.2.1
  image_id: img-checkout-0521
  config_revision: R42
  secret_versions:
    database: S9
    tls_bundle: T12
  group: green
~~~

This metadata is illustrative, not a mandatory cloud provider format. Never store secret values in metadata; record only safe version IDs or references.

If Green changes OS patches, runtime, certificates, or instance type compared to Blue, document and test those differences explicitly. A single cutover changing both application and infrastructure simultaneously makes root-cause analysis harder on failure.

## 4. Capacity Planning for Two Groups

Blue-Green typically requires enough capacity to keep Blue operating while Green is provisioned. If Green must handle all production traffic post-cutover, Green must support the target peak load.

Simple estimate:

$$
C_{total} = C_{Blue} + C_{Green}
$$

During the rollback window, both groups consume compute, disk, network, and licensing costs. Keeping Blue at 100% capacity while provisioning Green at equivalent capacity can temporarily nearly double compute costs for that application tier, excluding shared dependencies.

### Capacity Checklist

- Does Green have sufficient instances and instance types for expected load?
- Are there enough IPs, subnet addresses, VM quotas, and disk quotas?
- Does the load balancer have backend/target/connection limits?
- Does the database have enough connections and query capacity while both Blue and Green run?
- Can caches, brokers, and downstream APIs withstand Green's warm-up?
- Is Green's autoscaling policy configured and tested?
- Do licenses permit running both groups concurrently during the overlap window?
- Is capacity sufficient if all traffic must revert to Blue or move to Green?

Do not use Blue-Green if Green is sized only for smoke tests and lacks production capacity. To save cost, Green can initially run smaller for partial checks, provided it is scaled to target capacity and Ready before cutover.

## 5. Selecting the Traffic Switch Point

The traffic switch point determines whether requests route to Blue or Green. Choose it based on architecture and cutover requirements.

| Switch Point | How It Works | Pros | Limitations |
| --- | --- | --- | --- |
| Layer 7 load balancer | Switches backend pool/target group or listener rule | Health checks, host/path routing, fast cutover | Depends on control-plane propagation and connection draining |
| Reverse proxy | Switches upstream pool in Nginx/HAProxy/Envoy | Edge control, supports config reload | Requires syncing multiple proxies and safe reloads |
| API gateway | Changes route/backend or service destination | Supports rules, auth, per-route observability | Must check propagation and caching |
| DNS | Points record to Green's IP/hostname | Simple, fits domain-level endpoint switches | DNS caching/TTL prevents instantaneous cutover and rollback |
| Virtual IP/floating IP | Reassigns virtual IP to the new group | Clients keep same hostname/IP | Requires network/failover control and IP conflict prevention |
| Service discovery | Updates instance/endpoint list queried by clients | Updates per service | Client caches and connection pools may retain old endpoints |

### Prefer an Observable, Controllable Switch Point

For web/API applications, a load balancer or gateway is usually the most observable switch point because it can:

- Check individual backend health.
- Select backend pools explicitly.
- Keep the listener/public endpoint stable.
- Control connection draining.
- Log which backend handled each request.
- Switch routes and verify results right after cutover.

DNS may suit region-wide endpoint moves or major migrations, but never treat TTL as a guarantee that all clients switch addresses on schedule.

## 6. Preparing Blue and Green in the Load Balancer

A common setup defines two backend pools:

- **checkout-blue:** VMs running v4.
- **checkout-green:** VMs running v5.

The production listener initially forwards to Blue. Green is validated via an internal listener, test hostname, or restricted route. Once gates pass, the production listener switches to Green.

### Conceptual Configuration Pattern

~~~text
Production listener :443
        |
        +---- current target group: checkout-blue
        |
        +---- standby target group: checkout-green

Before cutover:
  production -> checkout-blue
  validation -> checkout-green

After cutover:
  production -> checkout-green
  rollback standby -> checkout-blue
~~~

Target group names and configuration mechanics depend on the load balancer. Public DNS need not change if the listener and hostname remain stable.

### What Should Health Checks Verify?

Load balancer health checks should verify that the application can accept traffic. Depending on the service, the endpoint can check:

- Process and HTTP listener are active.
- Critical configuration/secrets are loaded.
- Required dependencies are reachable or fallbacks are ready.
- Critical warm-up is complete.
- The instance is not in a Draining state.

Do not perform heavy queries or side effects in health checks. If an endpoint returns 200 merely because the port is open, the load balancer may route traffic to unready machines.

### Health Check vs. Readiness

VM agents/monitoring may report a machine as running while the application is not yet Ready. Similarly, load balancer health checks can succeed while a business journey fails. Combine verification layers: VM health, application readiness, synthetic journeys, and production metrics.

## 7. Preparing Green Before Cutover

Green must be built and verified while Blue continues serving. Preparation sequence:

1. Provision VMs from the approved image.
2. Attach networks, firewalls, IAM, and service identities.
3. Install or launch the application package.
4. Load the config revision and secret versions.
5. Verify certificates, DNS, TLS, and dependency connectivity.
6. Establish connection pools and warm required caches.
7. Register Green in the backend pool without production traffic.
8. Wait for health checks to stabilize.
9. Run smoke tests and critical business journeys over the private test path.
10. Compare Green's metrics against baseline and confirm capacity.

Never let synthetic requests create real transactions. Use test tenants, provider sandboxes, or read-only flows. If data must be written, use idempotency keys and prepared cleanup/reconciliation.

### Warm-up Without Overloading Shared Systems

Green may access the same database, Redis, or APIs as Blue. Aggressive warm-up can overload shared dependencies prior to cutover.

Limit:

- Concurrent connections opened.
- Cache keys loaded and batch sizes.
- Database read/query rates.
- Parallel smoke requests.
- Green autoscaling speed.
- Active workers or schedulers permitted.

If Blue and Green both run workers, ensure neither processes the same job or triggers duplicate side effects. Disable schedulers/consumers on Green until cutover or use appropriate leader/lease/idempotency mechanisms.

## 8. Checking Versions and Data Compatibility Before Cutover

Blue-Green allows two versions to coexist, so shared state must remain compatible.

Check:

- Do Blue and Green read/write the same database schema during the overlap window?
- Does Green write fields or enums that Blue cannot parse?
- Can current consumers process events emitted by Green?
- Are cache keys/formats namespaced by version?
- Do sessions/tokens work across both groups?
- Can jobs/workers run safely on both groups?
- Can migrations roll back, or do they require rolling forward?
- Are side effects like payments, emails, and shipments idempotent?

### Expand–Migrate–Contract

When modifying database schemas:

1. Expand the schema so both Blue and Green operate properly.
2. Deploy Green with code supporting both old and new schemas as planned.
3. Backfill data with checkpoints and reconciliation.
4. Cut over traffic once invariants hold.
5. Keep the old schema throughout the rollback window.
6. Contract only after Blue is no longer a rollback target and all old consumers have stopped.

If Green has written incompatible data, Blue may no longer be a valid rollback target. Keeping Blue VMs alive does not guarantee the ability to revert.

## 9. Cutover: Shifting Traffic from Blue to Green

Cutover requires an accountable owner, measurable gates, and a halt plan. Never switch traffic merely because Green booted successfully.

### Pre-Cutover Checklist

- Green's release ID, image digest, and config revision are verified.
- All required Green VMs are healthy.
- Green has capacity for expected traffic.
- Application readiness and smoke tests pass.
- Critical business journeys pass.
- Database/API/event/cache compatibility is confirmed.
- Shared dependencies retain sufficient headroom.
- Monitoring/alerts distinguish Blue from Green.
- Rollback target Blue remains healthy and state-compatible.
- Connection draining and session behaviors are verified.
- Cutover decision-maker and post-cutover observers are ready.

### Cutover Sequence

1. Freeze changes outside the active release.
2. Capture Blue/Green state, routing weights, and baseline metrics.
3. Confirm Blue is serving stably and Green remains Ready.
4. Update the listener/backend target so production shifts to Green.
5. Verify new requests actually arrive at Green.
6. Monitor errors, latency, traffic, saturation, and business metrics.
7. Drain existing connections on Blue within the defined timeout.
8. Keep Blue ready during the rollback window.
9. Close the release only when soak gates pass and ownership is handed over.

### Full Switch or Weighted Shift?

Blue-Green is often described as switching 100% of traffic at once. Some load balancers support weighted or gradual shifts. Shifting partially combines Blue-Green with Canary: Green handles a fraction of traffic for validation before taking 100%.

If using canary percentages, verify the load balancer truly supports weighted routing and exposes traffic share metrics. Switching a target group does not automatically produce a 10%/50% step.

## 10. Controlling the Traffic Switch Point with a Reverse Proxy

In some self-managed VM setups, a reverse proxy such as Nginx or HAProxy sits in front of both machine groups, forwarding client traffic to either the Blue or Green upstream.

### Nginx Upstream Example

~~~nginx
upstream checkout_blue {
    server 10.20.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.1.12:8080 max_fails=3 fail_timeout=10s;
}

upstream checkout_green {
    server 10.20.2.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.2.12:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 443 ssl;
    server_name checkout.example.internal;

    location / {
        proxy_pass http://checkout_blue;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

In this example, production forwards to Blue. To cut over, change the upstream in `proxy_pass` to `checkout_green`, validate configuration, and reload following a tested procedure. Real production configs require TLS, timeouts, logging, retry policies, active health checks, and endpoint protection.

### Safe Proxy Reload

Before reloading:

1. Validate syntax using the proxy's config test command.
2. Confirm all proxy nodes receive the same revision.
3. Verify the Green upstream is reachable from every proxy.
4. Save the pre-cutover config for fast restoration.
5. Perform a graceful reload per proxy mechanics.
6. Verify new requests and existing connections.

With multiple reverse proxies, updating one node does not switch the entire edge. Track revisions and status across every proxy/region.

## 11. DNS Cutover and Its Limitations

DNS cutover changes the production hostname's record from Blue's endpoint to Green's. This can be simple for public or global endpoints, but propagation is asynchronous.

Influencing factors:

- Record TTL.
- DNS caching in resolvers, OSes, and applications.
- Connection pooling and keep-alive.
- Clients hard-coding IPs or using custom resolvers.
- DNS negative caching.
- Global load balancers and health-based routing.

Lowering TTL ahead of cutover helps some clients switch faster, but does not guarantee every client drops cached entries when the TTL expires. Test from multiple resolvers and measure actual requests hitting each group.

### Rolling Back via DNS

Switching the record back to Blue faces the same caching delays. During convergence, some clients may still hit Green. Thus, Blue and Green must coexist long enough and both must process valid requests throughout the overlap window.

For rapid cutover/rollback, load balancers or gateways generally provide direct backend control and better observability than pure DNS.

## 12. Connection Draining, Sessions, and In-Flight Requests

After switching routing, existing connections may stay open to Blue:

- HTTP keep-alive.
- HTTP/2 multiplexed streams.
- Long-lived gRPC connections.
- WebSockets.
- Client or service-to-service TCP connections.
- Cookie- or source-IP-based sticky sessions.

Connection draining allows current requests to complete while blocking new requests to Blue. Define a maximum timeout and rules for long-lived connections.

### Session State

If sessions are stored in each VM's local memory, users can lose sessions upon switching to Green. Solutions:

- Use a shared session store.
- Use stateless signed tokens with compatible key rotation.
- Synchronize sessions via a tested mechanism.
- Preserve affinity during transition if appropriate, without pinning users to a failing backend.

Local caches may start cold on Green; warm them up or ensure safe fallback. Never flush a shared cache merely for a version switch.

### In-Flight Requests

Before stopping Blue:

1. Stop accepting new requests.
2. Wait for current requests to finish within limits.
3. Ensure transactions commit or roll back cleanly.
4. Prevent workers from acking messages before processing completes.
5. Handle request timeouts/cancellations and idempotency.
6. Terminate machines only after drain gates pass or timeouts are handled per runbook.

## 13. Workers, Schedulers, and Background Tasks in Blue-Green

Blue-Green is straightforward for web/API tiers, but poses distinct risks for workers:

- If Blue and Green run schedulers simultaneously, jobs can be enqueued twice.
- If both groups consume the same queue, messages may be processed concurrently.
- If Green runs cron migrations or cleanups, data can be altered before cutover.
- If new workers ack messages with different semantics, reverting to old consumers can corrupt state.

Controls:

- Keep schedulers/consumers disabled on Green while building standby.
- Enable Green workers at cutover in a defined sequence.
- Use leader election, leases, or queue consumer groups with proper semantics.
- Use idempotency keys and deduplication.
- Keep event schemas compatible between Blue and Green.
- Monitor lag, retries, DLQs, and oldest message age.

Never assume switching HTTP traffic transfers ownership of background jobs. Worker cutover requires a separate gate.

## 14. Rolling Back from Green to Blue

Rollback can be fast if Blue remains running, healthy, and state-compatible. Distinguish:

- **Traffic rollback:** routing new requests back to Blue.
- **Application rollback:** restarting the old artifact if Blue was stopped.
- **Data recovery:** repairing/restoring state if Green wrote incompatible data.
- **Compensation:** resolving business side effects that already occurred.

### When to Shift Traffic Back to Blue?

- Green's error rate or timeouts breach gates.
- p95/p99 latency violates SLOs.
- Green causes saturation or overloads shared dependencies.
- Business journeys or data correctness fail.
- A critical dependency proves incompatible.
- The release introduces a severe regression while Blue remains safe.

### Traffic Rollback Sequence

1. Pause all promotion steps and preserve telemetry.
2. Confirm Blue is still healthy with sufficient capacity.
3. Check schemas, events, and side effects created by Green.
4. Route production traffic back to Blue through the same traffic switch point.
5. Verify new requests hit Blue and Green's traffic drops.
6. Drain remaining connections on Green per policy.
7. Monitor SLOs and business metrics on Blue.
8. Reconcile transactions, queues, and data produced while Green served.
9. Keep Green isolated for investigation; do not delete before collecting evidence.

### When Rolling Back to Blue Is Impossible

If Green contracted schemas, wrote new enums, altered session formats, or emitted events Blue cannot parse, shifting traffic back to Blue can worsen outages. In that case:

- Keep traffic in a safe state or limit exposure.
- Disable the offending feature if possible.
- Roll forward a compatible fix.
- Deploy adapters/consumers supporting the new schema.
- Perform controlled data repair or compensation.

Keeping Blue running does not mean Blue is always a valid recovery target.

## 15. Retaining Blue During the Rollback Window

Post-cutover, do not terminate Blue immediately if rollback capability is needed. Determine the rollback window based on:

- Soak duration and SLO observation.
- Critical batch/cron/queue cycles.
- Session/token/cache TTLs.
- Replication lag and data reconciliation.
- Schema/event compatibility.
- Business risk level.
- Cost of running two machine groups.

During the rollback window:

- Retain Blue's image/artifact and config revision.
- Keep VMs capable of receiving traffic if needed.
- Maintain health checks without running duplicate jobs/consumers.
- Watch for drift, patches, and certificate expiration.
- Verify Blue has not lost credentials or network access.
- Clearly define exit criteria for closing the rollback window.

To cut costs, Blue can be scaled down to standby after evaluating restart time and capacity. That slows rollback; document the actual RTO and test it beforehand.

## 16. Observing Blue and Green with Identical Metrics

Compare both groups using identical metric semantics and time windows:

| Signal | Metric | Question |
| --- | --- | --- |
| Errors | 4xx/5xx by semantics, timeouts, business failures | Does Green introduce new errors compared to Blue? |
| Latency | p50/p95/p99 by route and dependency | Does Green show worse tail latency? |
| Traffic | Request rate, route mix, response bytes, connections | Has traffic actually shifted to Green? |
| Saturation | CPU, memory, disk, network, pools, queues | Does Green have headroom and avoid overloading shared dependencies? |
| Business | Checkout success, order state, payment outcomes | Are users completing business workflows properly? |

Tag telemetry with release ID, machine group, image digest, config revision, region, and backend pool. Avoid high-cardinality labels like user ID, order ID, or request ID.

### Fair Comparisons

If Green handles only synthetic traffic, total RPS/CPU cannot be compared fairly with Blue serving production. Use smoke test latency/errors to validate functionality, then observe Green under controlled production or representative traffic. Normalize by route mix and request volume.

### Cutover Dashboard

Dashboards should display:

- Blue/Green traffic share per minute.
- Healthy/unhealthy VMs per backend pool.
- Error rates and latency per group/release.
- CPU/memory/network/disk per instance group.
- Database connections and query latency from both groups.
- Cache hit/miss ratios and warm-up progress.
- Queue lag, consumer status, and DLQs.
- Business success rates and reconciliation.
- Cutover/rollback event annotations on the timeline.

## 17. Automating Cutover with Gates and Approvals

Pipelines can automatically build Green, run checks, and propose cutover. The production switch should enforce gates and appropriate orchestration approvals.

~~~text
Build immutable image
        |
        v
Provision Green VM group
        |
        v
Apply config and secret revisions
        |
        v
Wait for all required health checks
        |
        v
Run smoke and business tests
        |
        v
Evaluate SLO/capacity/data gates
        |
     +--+--+
     |     |
     v     v
   PASS   FAIL
     |     |
     v     v
Approve   Hold / repair
cutover   / destroy Green
     |
     v
Switch production traffic
     |
     v
Soak and monitor
     |
  +--+--+
  |     |
  v     v
PASS   FAIL
  |     |
  v     v
Accept  Route back to Blue
release and reconcile
~~~

### Automated Gates Can Verify

- All Green VMs in target inventory are healthy.
- Image digest/config revision matches the release record.
- Smoke tests and critical journeys pass.
- Green errors/latency stay within thresholds.
- Capacity and shared dependencies have headroom.
- Database migration and compatibility gates pass.
- Traffic switch point is updatable with an active rollback path.
- Blue retains sufficient capacity and compatible state.

Do not trigger automated rollback off a single noisy metric. For severe defects such as data corruption or duplicate payments, immediate containment and incident escalation may be required. Thresholds, windows, and actions must be defined upfront.

## 18. Common Risks in VM Blue-Green Deployments

| Risk | Cause | Control |
| --- | --- | --- |
| Green healthy yet cutover fails | Misconfigured listener/route/target group | Test private route and verify backends/listeners beforehand |
| Some proxies still route to Blue | Proxy fleet out of sync on config | Track proxy revisions and actual backend request logs |
| Uneven DNS cutover | Resolver/client caching | Keep both endpoints active throughout convergence window |
| Green lacks capacity | Provisioned only for smoke tests | Scale and load/capacity-test prior to cutover |
| Shared DB overloaded | Blue and Green warm or open large pools together | Budget connections and throttle warm-up |
| Lost sessions | Unshared local sessions | Shared session store or compatible tokens |
| Duplicate jobs | Workers/schedulers active in both groups | Coordinate ownership, leases, and idempotency |
| Rollback corrupts data | Green wrote schema/events unreadable by Blue | Expand–migrate–contract and enforce compatibility windows |
| Old connections fail to drain | Keep-alive, gRPC, WebSockets, or long timeouts | Explicit drain policies and deadlines |
| Blue fails to serve on rollback | Secrets/certificates/network revoked | Preserve dependencies and test standby periodically |
| Two groups drift | Different manual updates | Immutable images/configs and configuration inventory |
| Unexpected cost spike | Retaining both groups and licenses too long | Set rollback window, owner, and cleanup gates |

## 19. Lab: Blue-Green for Checkout API on Two VM Groups

**Context:** Checkout API v4 runs on a 4-VM Blue group. The team is releasing v5 on a 4-VM Green group. Both groups share the same database and Pricing Service. The load balancer can route between Blue and Green backend pools. Green must warm caches and verify connection pools before taking traffic.

### Part A — Prepare Both Groups

1. Record Blue's image digest, application version, and config revision.
2. Provision Green from the immutable v5 image with verified config/secret revisions.
3. Verify networking, IAM, firewalls, certificates, and dependency access.
4. Confirm Green has 4 healthy VMs matching target capacity.
5. Rate-limit warm-up to avoid overloading the database/cache.
6. Ensure workers/schedulers on Green do not cause duplicate side effects.

### Part B — Verify Green

1. Register Green in the standby backend pool.
2. Run load balancer health checks.
3. Run smoke tests over an internal route to Green.
4. Execute the checkout journey using a test identity and safe data.
5. Reconcile order records, events, and payment sandbox entries if present.
6. Inspect errors, latency, CPU, memory, pools, and queues.
7. Confirm both v4 and v5 are compatible with the current database schema.

### Part C — Cutover

1. Record Blue baseline and release ID.
2. Confirm Blue remains healthy and ready to accept traffic back.
3. Switch the listener/backend pool from Blue to Green.
4. Verify production requests arrive at Green via backend logs/metrics.
5. Monitor traffic share, error rates, p95/p99, and dependency load.
6. Drain existing connections to Blue.
7. Retain Blue throughout the rollback window.

### Part D — Rollback Drill

1. In the lab environment, simulate a Green failure using a test flag or controlled dependency fault.
2. Identify the failing gate and decide to roll back.
3. Verify Blue remains compatible with state created by Green.
4. Switch the listener back to Blue and verify new requests.
5. Monitor SLOs, sessions, queues, and data reconciliation.
6. Record switch duration, in-flight requests, and rollback limits.

### Record Sheet

| Item | Evidence to Retain |
| --- | --- |
| Blue inventory | VM IDs, image digest, config revision, and health |
| Green inventory | VM IDs, image digest, config revision, and health |
| Capacity | Instance count/type, CPU/memory, DB connections, shared dependency headroom |
| Traffic switch | Listener/route/backend pool before and after cutover |
| Readiness | Health checks, smoke tests, and critical journeys |
| Data compatibility | Schemas, events, caches, sessions, and side effects |
| Cutover | Timestamp, traffic convergence, drain, and metrics |
| Rollback | Trigger condition, return route, duration, and verification |
| Soak | Errors, latency, traffic, saturation, and business SLIs |
| Closure | Rollback window, cleanup gate, owner, and release evidence |

## 20. Lab Completion Criteria

Learners complete the lesson when they can:

1. Explain the two-group Blue and Green model.
2. Build both groups from traceable images and configuration revisions.
3. Estimate capacity and cost while both groups run concurrently.
4. Select an appropriate traffic switch point among load balancer, reverse proxy, gateway, DNS, or service discovery.
5. Configure health checks and verify Green prior to cutover.
6. Ensure database, API, cache, session, and event compatibility across both groups.
7. Execute cutover using checklists, gates, and actual backend observation.
8. Handle connection draining, in-flight requests, and worker ownership.
9. Roll back traffic to Blue and verify state/side effects.
10. Maintain the rollback window and decide when to clean up the old group.
11. Read dashboards by group/release and record cutover evidence.

Blue-Green with two machine groups allows preparing the new version while the current version continues serving, then switching traffic at an observable control point. Its effectiveness depends on Green's capacity, health gates, routing convergence, connection draining, and shared-state compatibility. Close a release only after Green is verified under appropriate load, the rollback window is resolved, and operations has complete evidence for handover.
