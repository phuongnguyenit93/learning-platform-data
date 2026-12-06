# Organizing Old and New Server Groups by Version Identity

## 1. Why Organize Servers into Versioned Groups?

When deploying an application on virtual machines (VMs) or physical servers, a release typically runs across multiple machines. If each machine is updated in place by replacing binaries or modifying configurations directly on the host, the fleet can drift into an indeterminate version state: some machines run new code, some still run old code, and some have received new configuration but have not restarted yet.

This makes health checking, traffic routing, error investigation, and rollback difficult. Operators need to be able to answer:

- Which servers belong to which release?
- Which image and artifact was that server created from?
- Which configuration was applied during initialization?
- Which group is currently receiving traffic and at what percentage?
- If the new release fails, how quickly can traffic be shifted back to the old group?

A clear way to organize this is to divide the fleet into **versioned server groups**. The old group continues serving while the new group is provisioned, verified, and warmed up. Once the new group meets the criteria, the load balancer shifts traffic to the new group. The old group is retained during the rollback window before being retired.

This model is commonly implemented as Blue-Green on VMs, Auto Scaling Groups, Virtual Machine Scale Sets, Managed Instance Groups, or server pools in a data center. The two groups may be named Blue/Green, Stable/Candidate, or by release ID; what matters is that each group has a clear identity and members are never mixed between releases.

## 2. Server Groups and Version Identity

### 2.1. What Is a Server Group?

A server group (server group/pool) is a collection of VMs or servers that share the same serving role and a single managed release configuration. A group typically shares:

- The same workload or service type.
- The same base image or baked application image.
- The same application artifact version.
- The same configuration and bootstrap revision.
- The same security, network, and observability policies.
- The same target group/backend pool or traffic-receiving mechanism.
- The same lifecycle and autoscaling policy.

For example, an orders service has two groups:

| Attribute | Old Group – Blue | New Group – Green |
| --- | --- | --- |
| Group ID | orders-2026.11.18-01 | orders-2026.11.30-02 |
| Application | v2.7.4 | v2.8.0 |
| Machine image | img-linux-2026.10 | img-linux-2026.11 |
| Config revision | cfg-184 | cfg-191 |
| Desired capacity | 6 VMs | 6 VMs |
| Traffic | 100% before cutover | 0% before cutover |
| Lifecycle | Serving | Provisioning/Warm-up |

After Green is validated, traffic can be shifted in steps such as 5%, 25%, 50%, 100%. Blue is kept with sufficient capacity to receive traffic back if a rollback is needed.

### 2.2. Version Identity Is Not Hostname or Instance ID

Hostname, IP, and cloud instance ID identify a specific machine. They are not sufficient to determine which release a machine is running. A machine may be replaced while still belonging to the same release; conversely, a machine may be updated in place and no longer match its original image.

Version identity should be an immutable or traceable set of information:

| Component | Example | Purpose |
| --- | --- | --- |
| Release ID | orders-2026.11.30-02 | Identifies the release |
| Application artifact | registry/orders@sha256:... | Pinpoints the exact binary/container package |
| Machine image ID | image-ami-... / image-version-... | Identifies the OS and base packages |
| Launch template revision | lt-orders:42 | Defines machine type, disk, network, and bootstrap |
| Config revision | git:8a1c... | Identifies application configuration |
| Bootstrap revision | bootstrap-17 | Identifies the initialization script |
| Compatibility range | schema v12–v13 | Specifies the data versions supported by the code |
| Build provenance | pipeline run / commit SHA | Traces the build source and verification |

In production, images and artifacts should be pinned by immutable ID or digest. Mutable tags like `latest` or `stable` can point to different contents over time, destroying the ability to accurately reproduce the old group.

### 2.3. One Group Should Have Only One Release Identity

Machines updated in place should not be placed in the same group as machines still running an old artifact without changing the group identity. If a group contains multiple releases, group-level routing, error aggregation, and rollback lose accuracy.

If a rolling rollout on the same pool is needed, manage each instance by an explicit revision and track the instance ratio by version. With the blue-green model, create a separate new group so that shifting traffic and reverting to the old group are unambiguous.

## 3. Parallel Operation Model for Old and New Groups

### 3.1. Blue-Green on VMs

Blue is the currently serving group. Green is provisioned from the image and configuration of the new release. Both groups coexist during the transition phase:

~~~mermaid
flowchart TD
    U[Client traffic] --> LB[Load balancer]
    LB -->|100% before cutover| B[Blue group - old release]
    LB -.->|0% before cutover| G[Green group - new release]
    B --> D[(Shared database / services)]
    G --> D
    G --> H[Health checks and warm-up]
    H --> Q{Quality gates pass?}
    Q -->|Yes| C[Shift traffic to Green]
    Q -->|No| X[Keep Blue serving / fix Green]
    C --> LB
~~~

When Green passes readiness and smoke tests, traffic is shifted from Blue to Green. If metrics or business checks degrade, the load balancer can shift traffic back to Blue while that group is still ready.

### 3.2. Separating Groups at the Infrastructure Layer

Depending on the cloud, server groups can be created using:

| Platform | Common Organization |
| --- | --- |
| AWS | Two separate Auto Scaling Groups, each attached to a target group or listener rule |
| Azure | Two Virtual Machine Scale Sets or two separate backend pools |
| Google Cloud | Two Managed Instance Groups and backend service/URL map |
| VMware/private cloud | Two VM folders/resource pools or two server pools managed by a load balancer |
| Bare metal | Two sets of servers with separate inventory, release labels, and backend pools |

Specific service names and features vary by provider, but the principle is the same: each group has its own template/image revision and can have traffic enabled or disabled independently.

### 3.3. No Need for a New Group Just Because One Machine Is Replaced

Autoscaling may replace a failed VM with a new VM using the same image/template revision. The replacement machine still belongs to the same group and release identity. Group identity changes when the release content or base configuration is intentionally changed, not every time an instance ID changes.

## 4. Designing Immutable Release Identity

### 4.1. Image-Based Deployment

A common workflow is to build a machine image before deployment:

1. Select a security-patched base image.
2. Install the required runtime, agents, and packages.
3. Package the application artifact or configure digest-based artifact retrieval.
4. Configure users, service units, logging, monitoring, and bootstrap.
5. Scan for vulnerabilities, verify packages, and sign/record provenance if supported by the system.
6. Generate a new image ID/version.
7. Record the image ID, artifact digest, and config revision in the release record.

Do not modify a released image in place. When packages need changing or the OS needs patching, create a new image version and a new group so they can be reproduced and compared.

### 4.2. Launch Template or Instance Template

A launch template describes how to create a VM:

- Machine type/CPU/memory.
- Boot disk and machine image ID.
- Network/subnet/security group.
- Service account/managed identity.
- Startup script or bootstrap reference.
- Metadata and labels.
- Monitoring/logging agent.
- Disk encryption and security policy.

Every template change affecting runtime should produce a traceable revision. A new group must pin the exact revision rather than pointing to a mutable template alias.

### 4.3. Configuration Revision

The same image with different configuration can still produce different behavior. Therefore, version identity must include the config revision or a hash of the rendered configuration.

Distinguish between:

- Non-secret configuration: stored in Git or a versioned configuration artifact.
- Secrets: stored in a secret manager, with only the reference/version recorded in the release record.
- Runtime-generated values: recorded if needed for traceability, but not included in desired config if they vary per machine.

Do not write passwords, private keys, or tokens into labels, tags, startup script logs, or release metadata.

### 4.4. Group Declaration Example

~~~yaml
# Example internal data model, not a standard cloud provider schema.
service: orders
serverGroups:
  - id: orders-2026.11.18-01
    color: blue
    release:
      applicationVersion: 2.7.4
      artifactDigest: sha256:1111...
      machineImageId: image-linux-2026-10
      launchTemplateRevision: "41"
      configRevision: git:7b21c4a
    capacity:
      min: 4
      desired: 6
      max: 12
    targetGroup: orders-blue
    trafficWeight: 100
    lifecycle: serving
  - id: orders-2026.11.30-02
    color: green
    release:
      applicationVersion: 2.8.0
      artifactDigest: sha256:2222...
      machineImageId: image-linux-2026-11
      launchTemplateRevision: "42"
      configRevision: git:8a1c9e0
    capacity:
      min: 4
      desired: 6
      max: 12
    targetGroup: orders-green
    trafficWeight: 0
    lifecycle: warming
~~~

This example illustrates the data that needs to be managed. Do not apply it directly as a Terraform, CloudFormation, ARM/Bicep, or Kubernetes manifest.

## 5. Lifecycle of a Server Group

A group should have clear states so the pipeline, load balancer, and operators understand what stage the machines are in:

| State | Meaning | Receives Production Traffic? |
| --- | --- | --- |
| Planned | Release record and plan created | No |
| Provisioning | Creating VMs from image/template | No |
| Bootstrapping | Configuring agents, secret references, and services | No |
| Warming | App is running, warming caches/connections and checking | No, or synthetic only |
| Ready | Health checks and pre-production tests passed | Eligible for canary |
| Serving | Receiving production traffic | Yes |
| Draining | Stopped receiving new requests, waiting for in-flight requests to finish | Not receiving new requests |
| Standby | Not receiving traffic, retained for rollback | No |
| Retiring | Decommissioning group after rollback window | No |
| Retired | Lifecycle ended | No |

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Provisioning
    Provisioning --> Bootstrapping
    Bootstrapping --> Warming
    Warming --> Ready: health and smoke tests pass
    Warming --> Planned: rebuild after failure
    Ready --> Serving: traffic assigned
    Serving --> Draining: traffic moved away
    Draining --> Standby: in-flight work complete
    Standby --> Serving: rollback
    Standby --> Retiring: rollback window expired
    Retiring --> Retired
    Retired --> [*]
~~~

State transitions must be recorded with the release ID and timestamp. Do not treat a VM in the `Running` state as the group being `Ready`; the operating system may have booted successfully while the application has not finished initializing or cannot reach its dependencies.

## 6. Process for Creating a New Server Group

### Step 1 – Prepare the Release

Before creating the new group:

- Confirm the immutable image ID and artifact digest.
- Record the config revision, launch template revision, and build provenance.
- Verify compatibility with databases/schemas and dependent services.
- Determine the capacity required for Blue and Green to coexist.
- Identify the target group/backend pool and routing plan.
- Define the rollback target, old group retention duration, and approvers.

### Step 2 – Provision Green

Create VMs in the new group from the exact image/template revision. Attach traceable metadata such as service, environment, region, zone, group ID, release ID, and owner. Do not use tags containing secrets or sensitive information.

Ensure network policies, security groups, service accounts, disk encryption, and monitoring agents match production environment requirements.

### Step 3 – Bootstrap and Verify

Bootstrap must be idempotent so VMs can be recreated without duplicate side effects. Verify:

- Logging/metrics agents are active.
- Secret references are accessible using the proper identity.
- The application artifact matches the expected digest.
- The service unit/container runtime starts successfully.
- DNS, TLS, and dependency network paths are working.
- Clock synchronization and certificates are valid.

### Step 4 – Health Check and Warm-up

Perform startup checks, application readiness, dependency checks, and synthetic tests. Warm up caches, connection pools, or runtime JIT if needed. Only register Green into the production backend when all conditions pass.

Health checks must reflect the ability to serve real requests. Do not just ping a port or check whether a process exists.

### Step 5 – Shift Traffic Gradually

Traffic can be shifted at 1%, 5%, 25%, 50%, 100% depending on routing capabilities and traffic volume. After each step, wait long enough for stabilization and sufficient samples to evaluate:

- 5xx responses, timeouts, and retries.
- p50/p95/p99 latency.
- CPU, memory, network, and connection pools.
- Dependency errors/latency.
- Business KPIs such as order completion or payment success.
- Unhealthy target count and actual traffic distribution.

If a gate is inconclusive, hold the current weight. If critical errors occur, shift traffic back to the old group per the runbook.

### Step 6 – Drain and Retain Blue

After Green receives full traffic and passes quality gates, Blue transitions to Draining. The load balancer stops sending new requests to Blue; in-flight requests, WebSockets, gRPC streams, or background tasks must be handled according to the drain policy.

Keep Blue in the Standby state during the rollback window. Do not delete the group immediately when traffic reaches 100% on Green.

## 7. Shifting Traffic Between Groups

### 7.1. Load Balancer as the Primary Control Point

Each group has its own backend pool/target group. A listener or routing rule determines the proportion of requests routed to each group. Traffic shifting should be centrally controlled and observable.

Common routing methods:

- Weighted target groups: split traffic percentages between Blue and Green.
- Separate listener/rule: switch the entire route to the new backend once qualified.
- Header/cookie routing: direct test cohorts or internal staff to Green.
- DNS cutover: point the endpoint to the new group, while accounting for TTL and DNS caching.

A weighted load balancer typically enables faster shifting and faster rollback than DNS-only cutover. DNS may still be used at the global routing or regional failover layer.

### 7.2. Canary Before Blue-Green Cutover

It is not mandatory to shift 100% of traffic in a single step. Green can serve as a candidate with weights increased incrementally. Once canary checks pass, shift all traffic to Green. If canary fails, set weight back to 0 and continue serving from Blue.

Canary needs sufficiently representative traffic. Sending only lightweight GET requests or a single tenant group cannot produce results representative of the entire workload.

### 7.3. Sticky Sessions and Long-Lived Connections

Sticky sessions can keep users pinned to Blue even after weights shift to Green. Keep-alive connections, HTTP/2, WebSockets, and gRPC streams can also persist after routing rules change.

The cutover plan must determine:

- Are existing sessions allowed to continue on the old group?
- Is the session store shared and compatible between the two versions?
- How long are long-lived connections drained?
- Which group will reconnecting clients land on?
- Is it necessary to notify clients or actively close connections?

Do not delete Blue while sessions or long-running requests remain unhandled.

### 7.4. Measuring Actual Traffic by Group

Do not rely solely on configured weights. Monitor request counts, bytes, active connections, and errors per group/version. The load balancer may distribute traffic differently than intended due to keep-alive, hashing, zone imbalance, or low request volume.

## 8. Version-Aware Health Checks and Quality Gates

Each group needs health checks capable of distinguishing versions:

| Check Layer | Question | Example |
| --- | --- | --- |
| VM/OS | Is the machine running? | Agent heartbeat, disk, memory, network |
| Bootstrap | Is the machine configured properly? | Secret reference, config checksum, service unit |
| Application startup | Has the app finished starting? | Startup endpoint or systemd readiness |
| Application readiness | Can the app accept requests? | Readiness endpoint and essential dependencies |
| Load balancer target | Can the target receive traffic? | Health check on the proper port/path |
| Synthetic/business | Are business flows working correctly? | Creating/reading synthetic orders, checking invariants |

A VM health check does not prove the application works properly. An application health check also does not prove all business flows are correct. Combine health checks, synthetic tests, and metrics.

Quality gates should be segmented by group ID/release ID. Looking only at service-wide metrics allows high Blue traffic to mask Green errors or vice versa.

### 8.1. Version Endpoint Check Example

~~~http
GET /internal/version

HTTP/1.1 200 OK
Content-Type: application/json

{
  "service": "orders",
  "releaseId": "orders-2026.11.30-02",
  "applicationVersion": "2.8.0",
  "artifactDigest": "sha256:2222...",
  "configRevision": "git:8a1c9e0"
}
~~~

This internal endpoint confirms requests actually reach the intended release. Protect the endpoint with appropriate network policies or authentication; do not expose sensitive information in public responses.

### 8.2. Illustrative Gate

A gate might require:

- All Green targets healthy for consecutive checks.
- Synthetic tests through the load balancer succeed.
- Minimum sample count met.
- Errors/timeouts and p95/p99 within SLO.
- No business invariant violations.
- Headroom remaining for capacity and dependency saturation.

Thresholds must be tailored to the service's SLO and baseline rather than using a single generic set of numbers for every server group.

## 9. Capacity and Cost When Retaining Two Groups

Blue-Green requires resources for two coexisting groups. If Blue has 10 VMs and Green also needs 10 VMs, nearly double the compute may be needed during the overlap period, plus load balancers, disks, IPs, licenses, and quotas.

### 9.1. Capacity Planning

Before rollout, calculate:

- Desired/min/max capacity of each group.
- Peak load and required headroom.
- Number of zones needed for fault tolerance.
- Cloud quotas, IP/subnet capacity, and instance family availability.
- Per-core/VM licensing and disk/snapshot costs.
- Capacity of shared databases and dependencies while both versions run concurrently.

Do not assume Green can handle 100% traffic simply because it has the same VM count as Blue. Workload, cache state, and request mix may differ.

### 9.2. Retaining Rollback Capacity

During the rollback window, Blue needs enough capacity to take traffic back. If Blue has been scaled down to 0 or its VMs deleted, rollback may require provisioning and warm-up time, increasing downtime.

Blue can be scaled down to a cost-saving standby level after Green stabilizes, but scale-up time and recovery SLO limits must be factored in. For critical services, keeping part or all of Blue warm may outweigh the cost.

### 9.3. Scaling Independently by Group

Blue and Green should have separate autoscaling policies or metrics labeled by group/version. Merging both groups into a single autoscaler without distinguishing capacity can cause the controller to scale the wrong group or fail to preserve sufficient rollback capacity.

When shifting traffic, scale Green according to actual load while maintaining Blue according to rollback requirements. Set maximum limits to prevent both groups from scaling aggressively together and exhausting quotas or dependencies.

## 10. Data and Dependency Compatibility During Concurrent Operation

Both old and new groups may access the same databases, caches, queues, and external services. This must be designed before parallel deployment.

### 10.1. Expand-Contract Database Schema

While Blue and Green coexist:

- The new schema must remain compatible with the old code throughout the rollback window.
- Add columns/indexes or tables additively first.
- New code can read both old and new data formats if needed.
- Only drop columns or change semantics after all old instances have retired and the rollback window has closed.
- Data backfills must have checkpoints and be safely re-runnable.

Do not run destructive migrations right before cutover if Blue code still relies on the old schema. Binary rollback cannot automatically restore dropped columns or deleted data.

### 10.2. Cache and Session

If two versions use different cache keys or serialized session formats, a request might hit Blue and then Green and read incompatible data.

Solutions:

- Maintain backward/forward compatibility during the overlap period.
- Version cache keys or payloads.
- Use a shared session store with a compatible schema.
- Avoid full cache invalidation if it creates a sudden load spike.
- Have a cache warm-up strategy before ramping traffic.

### 10.3. Queues and Background Jobs

If both groups run schedulers or consumers simultaneously, a job may be processed twice. Leader election, distributed locks, or worker role separation is needed to prevent both releases from running singleton tasks concurrently.

Message schemas must remain compatible between old and new producers/consumers during coexistence. Consumers should handle messages idempotently; do not assume rolling back code will undo published messages or executed side effects.

### 10.4. External APIs and Side Effects

Blue and Green may both call payment, email, or partner APIs. Verify API contracts, idempotency keys, rate limits, irreversible side effects, and the ability to disable new behavior separately via feature flags.

Synthetic tests must avoid creating real transactions or sending unintended notifications.

## 11. Managing Configuration and Security Across Groups

Both groups need equivalent security baselines while allowing release-specific settings. Manage configuration by version:

- Images and packages are pinned.
- Config bundles are revisioned.
- Secrets are retrieved from a secret manager via managed identity/service account.
- Certificates have a rotation plan.
- Firewalls/security groups and IAM policies follow least privilege.
- Logging/metrics/tracing agents follow the same standard.
- Tags/labels support owner, environment, release, and cost allocation.

Do not manually modify a subset of VMs in Green while leaving the rest on old configuration. When changes are needed, update the configuration source and create a new revision or re-roll the group through the standard process.

### 11.1. Configuration Drift

Periodically compare actual images/configs against the release record. If a VM has a different revision than its group, mark it unhealthy or remove it from the backend pool until remediated. Do not automatically alter the identity to mask drift.

### 11.2. OS Patching and Base Images

An OS security patch also creates a new machine image identity. Patching only some VMs in an old group without recording a revision makes the fleet difficult to reproduce. Build a new image, generate build provenance, and roll out by group just like an application release.

## 12. Rollback by Shifting Traffic Back to the Old Group

Blue-Green rollback typically means shifting traffic back to Blue. This is only fast if Blue is still running, has sufficient capacity, passes health checks, and remains data-compatible.

### 12.1. Rollback Preconditions

Before shifting traffic:

1. Confirm Blue is still healthy and its artifact/image remains available.
2. Verify Blue is compatible with the current database/schema.
3. Ensure Blue has capacity or can scale up within an acceptable timeframe.
4. Check session/cache/message compatibility.
5. Identify side effects created by Green and how to reconcile them.
6. Record the release ID, rollback reason, and decision-maker.

### 12.2. Executing Rollback

1. Stop increasing traffic to Green.
2. Raise Blue's weight according to the routing plan.
3. Monitor target health and actual request distribution.
4. Drain Green once traffic leaves it, unless keeping it for investigation.
5. Monitor error rates, latency, business KPIs, and dependencies.
6. Reconcile data and retain Green for investigation per retention policy.

### 12.3. When Rolling Back to Blue Is Not Possible

If Green has written incompatible data, a destructive schema change occurred, or irreversible external side effects took place, shifting traffic back to Blue may worsen failures. In that case:

- Disable the new feature via a feature flag if safe.
- Roll forward with a compatible fix.
- Isolate the failing route or functionality.
- Run a compensating migration according to data procedures.
- Keep the old group to aid investigation, but do not route traffic to it if unsafe.

Do not run a down migration merely to make Blue start up if there is a risk of data loss.

## 13. Retiring the Old Group After the Rollback Window

Only retire Blue when:

- Green has served stably across critical load cycles.
- Quality gates and business KPIs pass.
- No remaining requests/sessions/streams/jobs require Blue.
- Database and message schemas no longer require backward compatibility with Blue.
- The rollback window has ended and the release owner approves.
- Images/artifacts and release records are archived per retention policy.

Retirement procedure:

1. Ensure Blue's traffic weight is 0.
2. Drain connections and background tasks.
3. Deregister targets from the load balancer.
4. Revoke credentials/identities that are no longer needed.
5. Terminate VMs or scale the group to 0 per policy.
6. Clean up disk/snapshot/network resources per retention.
7. Retain necessary release metadata, logs, and audit records.

Do not delete the machine image or artifact immediately upon deleting the VMs; they may be needed for investigation or release reproduction.

## 14. Comparing Server Fleet Update Strategies

| Deployment Method | Machine Replacement Approach | Downtime | Overlap Resources | Rollback |
| --- | --- | --- | --- | --- |
| In-place update | Updates individual machines in the existing group | Can be low, but fleet mixes versions | Low | Harder if old artifacts/configs are not kept |
| Rolling replacement | Replaces instances sequentially with a new revision | Usually low if capacity suffices | Low to moderate | Reverse replacement in batches, slower |
| Blue-Green groups | Creates a new group and shifts traffic between two groups | Near-zero if routing and data are compatible | High during overlap | Fast if old group remains warm |
| Recreate | Stops the old group, then creates a new group | Downtime during replacement window | Low | Slow if the old group must be re-provisioned |

Blue-Green fits when clear version boundaries and fast rollback are needed, at the cost of maintaining two groups. Rolling replacement is more resource-efficient, though multiple versions may coexist within the same service fleet during rollout; each instance must be tracked by revision.

## 15. Group/Version Observability and Auditing

Metrics and logs should carry labels for service, environment, region, group ID, release ID, image ID, and application version:

- Desired/healthy/unhealthy instance counts per group.
- Traffic requests/bytes/connections per backend group.
- p50/p95/p99 latency and 4xx/5xx/timeouts per version.
- CPU, memory, disk, network, and connection pools.
- Dependency latency/errors and database connection counts.
- Bootstrap duration, time-to-ready, and instance replacements.
- Drain duration, active connections, and unfinished jobs.
- Rollback/cutover events, actor, and reason.

Avoid excessive cardinality by not attaching instance IDs to every metric unless necessary. Instance-level detail can be kept in logs/traces while metrics use group-level labels.

Every traffic change should emit an audit event:

~~~json
{
  "service": "orders",
  "releaseId": "orders-2026.11.30-02",
  "fromGroup": "orders-blue",
  "toGroup": "orders-green",
  "oldWeight": 100,
  "newWeight": 5,
  "action": "canary_step",
  "actor": "release-controller",
  "timestamp": "2026-11-30T11:00:00Z"
}
~~~

This example event helps trace who or which controller changed weights, at what time, and between which groups.

## 16. Common Pitfalls in Managing Server Groups

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Using mutable image tags | Unable to reproduce the old group | Pin image IDs and artifact digests |
| Mixing multiple releases in one group | Ambiguous metrics and rollback | One group tied to one release identity |
| Checking only VM Running state | Unready apps still receive traffic | Startup/readiness/synthetic checks |
| Shifting 100% traffic immediately | Regressions impact all users | Canary/weighted cutover |
| Deleting Blue immediately after cutover | Loss of fast rollback path | Maintain rollback window and capacity |
| Autoscaler unaware of groups | Scales wrong group or loses rollback capacity | Group/version-scoped scaling policies |
| New schema incompatible with old code | Application rollback causes data errors | Expand-contract and compatibility tests |
| Both groups running singleton jobs | Duplicate job/message processing | Leader election, leases, or role separation |
| Sticky sessions keeping traffic on Blue | Incomplete cutover | Measure actual traffic and drain sessions |
| Different secrets/configs across VMs | Bugs appear only on certain machines | Version configuration and check for drift |
| Retiring group with active streams/jobs | Dropped requests or in-flight work | Drain and confirm in-flight work finishes |

## 17. Runbook for Deploying a New Group

### Before Rollout

1. Record the release ID, image ID, artifact digest, template revision, and config revision.
2. Verify schema/data compatibility and the rollback target.
3. Confirm capacity/quotas for Blue and Green coexistence.
4. Verify routing rules, health checks, and monitoring labels.
5. Confirm the owner and rollback decision authority.

### During Rollout

1. Provision Green from the pinned image/template.
2. Bootstrap and verify security/agents/configuration.
3. Wait for startup, readiness, synthetic tests, and warm-up.
4. Register Green in the target group receiving zero traffic or canary traffic.
5. Increase weight incrementally and evaluate metrics by group/version.
6. HOLD when samples are insufficient; abort on severe regressions or invariant violations.

### After Rollout

1. Transition Blue to Draining and complete remaining requests/streams/jobs.
2. Keep Blue on Standby during the rollback window.
3. Monitor Green and dependencies across critical load cycles.
4. Retire Blue after compatibility requirements and the rollback window end.
5. Archive release metadata, audit logs, and rollout outcomes.

### On Rollback

1. Halt promotion and verify whether Blue is still safe to serve.
2. Check schema, sessions, queues, and side effects.
3. Shift traffic back to Blue per the routing plan.
4. Drain Green and retain it for investigation if needed.
5. Reconcile data, log the incident, and open a new release attempt after fixing.

## 18. Lab Exercise: Deploying Orders with Two Server Groups

**Context:** The orders API is running on 6 VMs in the Blue group, application v2.7.4. The new Green group needs to run v2.8.0 with a new OS image. The load balancer supports weighted target groups. The database is shared and must remain compatible with both versions.

### Part A – Define Release Identity

1. Create a release ID for Green.
2. Record the application artifact digest, machine image ID, launch template revision, and config revision.
3. Tag each VM with its group ID.
4. Define schema compatibility and the rollback window.
5. Create release records for both Blue and Green.

**Required output:** inventory table and release identities for both groups.

### Part B – Provision and Verify Green

1. Provision 6 VMs from the new image/template.
2. Verify bootstrap, secret references, monitoring agents, and network policies.
3. Check the application version endpoint.
4. Run startup/readiness and synthetic tests.
5. Register Green in the target group with weight 0.

**Required output:** list of healthy targets and version evidence.

### Part C – Canary and Cutover

1. Shift 5% of traffic to Green.
2. Wait for sufficient samples and evaluate latency/errors/business KPIs.
3. Increase to 25%, 50%, and then 100% if gates pass.
4. Check actual traffic distribution and sticky sessions.
5. Transition Blue to Draining after Green receives all traffic.

**Required output:** traffic timeline and metrics by release group.

### Part D – Rollback Drill

1. Simulate p95 latency or business errors exceeding guardrails on Green.
2. Verify Blue is still healthy, has sufficient capacity, and is schema-compatible.
3. Shift traffic back to Blue.
4. Drain Green and inspect side effects.
5. Record the audit event, root cause, and plan for the next release attempt.

**Completion criteria:** learners create two groups with clear version identities; prove each VM belongs to the right group; shift traffic incrementally; verify health and compatibility; roll back to the old group; and retire the old group only after the rollback window closes.

## 19. Checklist for Organizing Versioned Server Groups

### Identity and Inventory

- [ ] Each group has a unique ID tied to a release.
- [ ] Image ID, artifact digest, template revision, and config revision are pinned.
- [ ] Instances carry service, environment, region, group, and release tags/labels.
- [ ] Build provenance and owner are traceable.

### Provisioning and Health

- [ ] New group is created from an immutable image/template.
- [ ] Bootstrap and configuration are safely repeatable.
- [ ] Secrets are fetched from a secret manager, not stored in metadata.
- [ ] Startup, readiness, load balancer, and synthetic checks are in place.
- [ ] Only healthy targets receive traffic.

### Traffic and Capacity

- [ ] Blue/Green have separate backend pools.
- [ ] Routing plan, canary weights, and rollback path exist.
- [ ] Capacity/quotas for coexisting groups have been calculated.
- [ ] Autoscaling is tracked separately per group/version.
- [ ] Sticky sessions, streams, and long-lived connections have a drain plan.

### Data Compatibility and Rollback

- [ ] Database schema remains compatible throughout the rollback window.
- [ ] Cache/session/message formats are compatible between both versions.
- [ ] Singleton jobs do not run concurrently across both groups.
- [ ] Blue retains sufficient capacity and its artifact/image remains available.
- [ ] Side effects are checked before rollback.
- [ ] The old group is retired only after the rollback window ends.

### Observability and Audit

- [ ] Metrics are segmented by group/release/version.
- [ ] Actual traffic distribution, latency, errors, and saturation are tracked.
- [ ] Cutovers/rollbacks emit audit events.
- [ ] Runbooks, owners, and release records are maintained.

**Key takeaway:** old and new server groups need clear version identities tied to reproducible images, artifacts, templates, and configurations. Keeping two independent groups enables fast traffic shifting and rollback, but requires planning for overlap capacity, health checks, session/connection draining, and data compatibility. Retire the old group only once the new release is stable and the rollback window has closed.
