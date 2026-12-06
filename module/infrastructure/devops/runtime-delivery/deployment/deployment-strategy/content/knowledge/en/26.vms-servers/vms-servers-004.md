# Configuring Warm-up and Pre-Service Checks for New Machines

> **Lesson scope:** Virtual machines and servers in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides preparing a new VM/server, starting the service, warming up caches and connection pools, verifying configuration/dependencies, validating request handling capability, and only then adding the machine to the Load Balancer. These steps apply to machine replacement under Rolling, Blue-Green, Canary, and Recreate strategies on cloud or self-managed infrastructure.

## 1. Why Should a New Machine Not Receive Traffic Immediately Upon Startup?

A VM in the `RUNNING` state does not mean the application on that machine is ready to serve. The machine may have received CPU/RAM and a network address while still:

- Running cloud-init or bootstrap scripts.
- Installing monitoring agents, security agents, and runtimes.
- Attaching volumes, mounting filesystems, or downloading artifacts.
- Fetching configuration and secrets.
- Initializing database connection pools.
- Loading models, schema caches, or reference data.
- Performing JIT compilation, initializing thread pools, and warming caches.
- Checking connectivity to databases, queues, DNS, and dependent services.
- Running smoke tests to catch configuration or compatibility errors.

If the Load Balancer sends traffic as soon as the process opens its port, users may encounter timeouts, 5xx errors, or high latency during cold start. Certain failures appear only on the very first request, when caches are empty or connection pools are not yet established.

Example of replacing a checkout machine:

~~~text
VM provisioned
    |
    v
OS boot / cloud-init
    |
    v
Agent, volume, network, config, secret
    |
    v
Application process starts
    |
    v
Dependency preflight
    |
    v
Cache / JIT / connection pool warm-up
    |
    v
Synthetic validation
    |
    v
Readiness = PASS
    |
    v
Register / enable target in Load Balancer
    |
    v
Receive production traffic
~~~

Warm-up and validation create a safety gate before a new machine joins serving capacity. The machine receives traffic only after passing checks appropriate for its role.

## 2. Distinguishing VM and Application States

Do not collapse every state into a single word "healthy". A deployment pipeline should distinguish at least the following layers:

| State | Meaning | Example Evidence |
| --- | --- | --- |
| Infrastructure provisioned | Cloud/provider created the VM and allocated resources | Instance ID, power state, NIC, disk |
| OS booted | Operating system has booted | Guest agent or boot status |
| Bootstrap complete | Foundational setup/configuration steps completed | cloud-init/configuration management status |
| Process running | Application is running | systemd service active, process exists |
| Application healthy | Process is not in a critical error state | Health endpoint, dependency status |
| Application ready | Application can accept real requests | Readiness endpoint succeeds |
| Warmed | Essential components have been initialized | Cache/pool/JIT warm-up finished |
| Validated | Functional and policy checks passed | Smoke/synthetic test report |
| In service | Load Balancer permits traffic | Target healthy and enabled |

Provider health checks typically prove only that the VM or guest agent is running. They do not verify application business logic. Conversely, an HTTP endpoint returning 200 is insufficient if it does not check configuration, dependencies, or warm-up state.

### 2.1. Health, Readiness, and Warm-up Answer Different Questions

- **Liveness/health:** is the process still alive and free of deadlocks, or does it need restarting?
- **Readiness:** can the machine accept new requests right now?
- **Warm-up:** have essential resources reached steady-state performance for serving?
- **Synthetic validation:** does a representative flow actually work properly?

A machine can be healthy yet not ready. For instance, an HTTP server may be running while the database pool has not established connections yet. Do not restart the process solely because a dependency is temporarily unavailable if restarting will not resolve the root cause.

## 3. Designing a Phased Warm-up Pipeline

An easily operable workflow splits into stages with separate states and timeouts:

1. **Provision:** create the VM, disks, network interfaces, security groups/firewalls, and identity.
2. **Bootstrap:** apply baseline configuration, install agents, mount volumes, and install runtimes.
3. **Configure:** fetch artifacts, config revisions, and secret references.
4. **Start:** start the service and wait for the process to stabilize.
5. **Preflight:** validate configuration, DNS, TLS, access permissions, and required dependencies.
6. **Warm:** open connection pools, populate caches, JIT/models, or reference data.
7. **Validate:** execute smoke tests/synthetic requests without unintended side effects.
8. **Admit:** register or enable the target in the Load Balancer.
9. **Observe:** monitor latency, errors, saturation, and business signals as traffic increases.

~~~text
Provision -> Bootstrap -> Configure -> Start
                                     |
                                     v
                                  Preflight
                                     |
                                     v
                                    Warm
                                     |
                                     v
                                  Validate
                                     |
                              all gates PASS?
                                  /      \
                                No        Yes
                                |          |
                             Hold /      Admit target
                             Repair          |
                                |             v
                                +--------> Observe
                                              |
                                      Stable under traffic?
                                         /       \
                                       No         Yes
                                       |           |
                                  Drain/Disable   Complete
                                  and investigate
~~~

Each stage should log timestamps, outcomes, and failure reasons. This distinguishes slow boot, slow artifact download, dependency failures, or prolonged warm-up.

## 4. Preparing Images and Bootstrap for New VMs

A standardized golden image or machine image reduces bootstrap time and limits divergence across instances. The image should include stable components:

- Tested OS baseline and security patches.
- Required runtimes, system libraries, and packages.
- Monitoring/logging/security agents.
- Baseline users, groups, directories, and permissions.
- Systemd unit or service supervisor.
- Bootstrap and preflight tooling.
- CA bundles and trust configurations without private keys.
- Agent versions and traceable metadata.

Environment-dependent values such as endpoints, regions, config revisions, and secrets should be injected at provisioning or service startup per policy.

### 4.1. Bootstrap Must Be Idempotent

Bootstrap may be re-invoked during provisioning retries or automated recovery. Scripts should check state before making changes:

- Create directories using commands safe when the directory already exists.
- Install version-pinned packages.
- Avoid appending duplicate lines to configuration files.
- Avoid creating duplicate users or credentials.
- Avoid deleting existing application data.
- Log per-step state and return explicit errors.

Do not use bootstrap scripts to execute business data migrations every time a VM starts. Migrations require a separate workflow, ledger, and locking mechanism.

### 4.2. Minimal cloud-init Example

~~~yaml
#cloud-config
package_update: true
packages:
  - curl
  - jq
  - ca-certificates
write_files:
  - path: /usr/local/bin/instance-preflight
    owner: root:root
    permissions: "0755"
    content: |
      #!/usr/bin/env bash
      set -euo pipefail
      test -x /opt/checkout/bin/server
      test -r /etc/checkout/application.yaml
      test -d /var/lib/checkout
      curl --fail --silent --show-error \
        --max-time 3 http://127.0.0.1:8080/bootstrap-ready
runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, checkout.service]
  - [systemctl, start, checkout.service]
~~~

This is an illustrative example; paths and endpoints must match the real image/service. `cloud-init` must finish its assigned steps before the pipeline marks bootstrap complete. A service starting successfully does not by itself prove warm-up has succeeded.

### 4.3. Monitoring cloud-init and systemd

On Linux VMs, you can inspect:

~~~bash
cloud-init status --long
systemctl status checkout.service
journalctl -u checkout.service --since "10 minutes ago"
journalctl -u cloud-init --since "10 minutes ago"
~~~

These commands help identify which bootstrap step or service is slow or failing. Service names and log paths vary across distros/images. Do not treat `cloud-init` completion as the sole condition for admitting a machine into the LB.

## 5. Verifying Configuration and Secrets Before Serving Traffic

A new machine must receive the right configuration for its environment, region, and release. Verify:

- Service name and application version.
- Image/package digest or release ID.
- Config revision and schema version.
- Environment/region/cluster identity.
- Required keys, types, ranges, and units.
- Secret references exist and the workload identity has read access.
- Certificates are valid, hostnames/SANs match, and trust chains verify.
- Dependency endpoints do not accidentally point to staging or another region.
- Firewalls/security groups allow the intended traffic flows.

Never print secret values into `cloud-init` logs, process arguments, public metadata, or pipeline outputs. Logs should record only non-sensitive secret references/versions.

### 5.1. Fail Closed on Critical Configuration

If database credentials are missing, TLS verification is disabled against policy, or currency/region is wrong, the machine must not become Ready. Never fall back to dangerous defaults just to pass a health check.

### 5.2. Verify Compatibility Before Receiving Traffic

In Rolling or Blue-Green deployments, old and new machines may share access to databases, queues, and caches. Verify the new app is compatible with current schemas and messages. If rollback requires reverting to old machines, old machines must still be able to read data written by the new version.

## 6. Dependency Preflight Before Warm-up

Preflight confirms foundational requirements needed by the service. Not every dependency must be present for a machine to be Ready; classify dependencies as mandatory versus optional.

| Item | Check | Failure Example |
| --- | --- | --- |
| DNS | Resolves expected hostnames | Wrong resolver or unpropagated record |
| Network | Connects to required ports/endpoints | Missing firewall rule or route |
| TLS | Handshake and certificate validation | Invalid CA/SAN/expiry |
| Database | Authentication and read-only query | Invalid credentials or pool limit |
| Cache | Safe ping/read/write test | Wrong endpoint or auth error |
| Queue | Connection and role-appropriate consume/produce rights | Missing ACL |
| Object storage | Permitted read of a test object | Incorrect IAM policy |
| Secret manager | Reference resolution and permissions | Workload identity lacks access |
| Time sync | Clock skew within tolerance | Token/TLS or timestamp failure |

### 6.1. Avoid Turning Preflight into Outage-Inducing Load

- Use lightweight requests with bounded counts.
- Do not run full table scans to prove the database works.
- Do not publish real messages to production queues just for testing.
- Do not trigger real emails/payments/shipments.
- Do not retry infinitely when a dependency is experiencing an outage.
- Apply timeouts, backoff, and jitter.

### 6.2. Optional Dependencies

A service may still serve read endpoints even if an analytics sink is temporarily unavailable. Readiness policies should reflect core serving capability. If every dependency is gated into readiness, a secondary failure can eject the entire fleet from the LB.

## 7. Application Warm-up: Caches, Pools, JIT, and Reference Data

Warm-up brings a new instance close to steady-state performance before it takes substantial traffic.

### 7.1. Connection Pools

The application may establish a number of connections to databases or dependencies before becoming Ready. Control:

- Min/max pool size.
- Connection lifetime and idle timeout.
- TLS/authentication.
- Total connections when many VMs boot concurrently.
- Retries/backoff when the database is not yet accepting connections.
- Health handling when pools exhaust or connections go stale.

If 100 VMs launch simultaneously and each opens 50 connections, the database can suffer a connection storm. Use staggered startup, concurrency limits, and pool sizing aligned with database capacity.

### 7.2. Caches

Caches may hold:

- Low-churn catalogs or configuration.
- Routing tables.
- Permission/policy snapshots.
- Tenant/region metadata.
- Reference data needed for common requests.

Warm caches using a bounded dataset from an authoritative source. Verify versions/TTLs. Do not preload massive datasets if doing so inflates boot time, increases memory pressure, or overloads the database.

### 7.3. JIT and Runtime Initialization

Runtimes may require time for JIT compilation, thread pool creation, class/module loading, or model initialization. Synthetic workloads should represent critical code paths while limiting concurrency to avoid overloading the machine.

### 7.4. Local Caches vs. Shared Caches

Each VM's local cache must be warmed individually. Shared caches may already be warmed by the existing fleet, yet key/schema/namespace compatibility must still be verified. Never let two versions overwrite the same key name with incompatible formats during rollout.

### 7.5. Warm-up Must Be Safe to Repeat

Warm-up scripts may re-run after reboots or retries. Use read-only operations or test writes in an isolated namespace with TTL and cleanup. Never create real orders/payments, consume production queues, or emit business events solely to warm up a machine.

## 8. Designing a Readiness Endpoint for New Machines

The Load Balancer needs a signal reflecting request-serving readiness. The readiness endpoint should return success only once mandatory checks pass.

Example response:

~~~json
{
  "status": "ready",
  "service": "checkout",
  "version": "2.4.1",
  "config_revision": "checkout-config-v2",
  "warmup": {
    "database_pool": "ready",
    "reference_cache": "ready",
    "runtime": "ready"
  }
}
~~~

This example illustrates an internal payload. Public-facing endpoints exposed to the LB may return only a status code without leaking dependency or configuration details.

### 8.1. Three Endpoints Can Be Separated

- `/livez`: process is alive.
- `/readyz`: instance can accept new traffic.
- `/warmup-status`: warm-up progress for internal automation/monitoring.

If warm-up is incomplete, `/readyz` returns an unsuccessful code per the LB contract. Upon completion, the application transitions its ready state consistently.

### 8.2. Do Not Use Liveness to Wait on Dependencies

If the database becomes temporarily unreachable, readiness can turn false to halt new traffic. Liveness should not fail solely due to transient external dependency outages if restarting the process will not help recovery. Avoid inducing restart loops across all VMs during a dependency outage.

### 8.3. Readiness Must Update When an Instance Starts Draining

When preparing to replace or shut down a machine:

1. Mark the instance as not accepting new requests.
2. Wait for the LB to stop sending new traffic.
3. Finish in-flight requests within the grace period.
4. Flush telemetry/queue checkpoints if needed.
5. Stop the service and shut down the VM.

Readiness and LB deregistration must work together; merely returning not-ready does not guarantee existing connections disappear immediately.

## 9. Admitting Machines to the Load Balancer in a Controlled Manner

Machines should receive traffic only after preflight, warm-up, and validation succeed. Target registration flows vary by cloud provider:

- Create instance/target group association.
- Register target in an initially unhealthy state.
- Run LB health checks against the readiness endpoint.
- Wait for consecutive healthy checks as required.
- Enable traffic or increase weight.
- Monitor errors/latency and saturation.

### 9.1. Health Checks Do Not Replace Synthetic Validation

Health checks are typically simple periodic probes. They confirm endpoint availability but do not replace business-flow smoke tests. The pipeline should run internal synthetic tests before exposing targets to production traffic.

### 9.2. Slow Start and Gradual Traffic

Some Load Balancers/service meshes support slow start or weighted routing. Traffic can ramp in steps, for example:

~~~text
New target healthy
      |
      v
  1% traffic
      |
   Observe
      |
      v
  5% traffic
      |
   Observe
      |
      v
  25% traffic
      |
   Observe
      |
      v
  50% traffic
      |
   Observe
      |
      v
  100% traffic
~~~

These percentages are illustrative. Choose the ramp based on blast radius, capacity, sample size, and guardrails. A new VM might tolerate 1% of requests yet still saturate if requests are heavy or pool sizes are small.

### 9.3. Connection Draining

When removing old machines from the fleet, the LB must stop sending new requests and allow in-flight requests to finish during the drain period. Check keep-alive, WebSockets, gRPC streams, and long-running requests. Drain timeouts must match request duration, and the application must handle graceful shutdown.

## 10. Functional Verification with Synthetic Tests

Synthetic validation sends controlled requests to verify representative behavior. It can run from a pipeline runner or an internal probe targeting the VM's private address prior to LB registration.

Example checklist:

- GET the health/readiness endpoint.
- Read a test record or reference data.
- Call read-only dependencies.
- Validate response schema and version.
- Verify TLS and authentication.
- Run a cleanable sandbox transaction if allowed in the environment.
- Verify logs/traces are emitted with the correct release metadata.

### 10.1. Never Trigger Production Side Effects in Smoke Tests

Do not create real payments, send real emails, create real shipments, or publish real business events just to prove a new machine works. If end-to-end tests are needed, use a test tenant/account and provider sandbox, or design idempotent operations that can be reconciled.

### 10.2. Synthetic Tests Need Timeouts and Cleanup

Each test needs:

- Overall timeout and per-request timeout.
- Correlation ID.
- Test data with owner and TTL.
- Safe cleanup.
- Results traceable by instance ID/release ID.
- No credentials or sensitive payloads written into reports.

## 11. Warm-up During Rolling Updates on VMs/Servers

Rolling replacement swaps individual machines or small batches across the fleet. A general flow:

1. Provision a new VM from the tested image.
2. Bootstrap and configure.
3. Warm up, validate, and wait for LB target health.
4. Admit the new machine to ramped traffic.
5. Observe SLIs and business metrics.
6. Only after the new machine stabilizes, deregister the old machine.
7. Drain connections and terminate the old machine.
8. Repeat for the next batch.

### 11.1. Maintain Sufficient Capacity During Machine Replacement

If the fleet needs four machines for peak traffic, never remove old machines before new machines deliver sufficient capacity. Provision surge capacity or replace in small batches. Account for VM boot, image pull, warm-up, and LB health check times.

### 11.2. Batch Size and Max Unavailable

Some VM fleet managers provide settings akin to minimum healthy percentage, maximum batch size, or maximum unavailable. These are tool/provider policies, not Kubernetes PDBs. Explicitly define how many machines may be out of service concurrently.

### 11.3. Do Not Confuse Target Healthy with Fleet Healthy

One healthy new target does not prove the entire fleet has enough capacity. When replacing multiple machines, watch total healthy target count, traffic distribution, CPU/memory, and dependency pools.

## 12. Warm-up in Blue-Green

Blue-Green runs two separate pools:

~~~text
                Load Balancer
                      |
                 traffic switch
                  /       \
                 /         \
          Blue pool       Green pool
          old image       new image
          warm/serving    warm/validate
          Config C1       Config C2
~~~

Sequence:

1. Blue continues serving traffic.
2. Provision Green from the new image/config revision.
3. Bootstrap all Green VMs.
4. Warm up each machine and verify targets are healthy.
5. Run synthetic tests via Green's private route.
6. Confirm Green has capacity for expected traffic.
7. Shift traffic incrementally or cut over.
8. Retain Blue during the rollback window.
9. If Green fails, shift traffic back to Blue and verify data/config compatibility.

Do not delete Blue right after Green becomes healthy. Blue serves as the rollback path until the release clears the observation window and retirement is approved.

## 13. Warm-up in Canary

Canary directs only a fraction of traffic to a candidate VM group. Separate warm-up traffic from user traffic:

- Warm-up requests can be sent internally before opening the target.
- Canary user traffic begins only after readiness and synthetic gates pass.
- Monitor candidate and stable separately by version, region, and instance pool.
- Do not lump warm-up failures into user traffic error rates without labeling.
- Halt traffic increases if errors, latency, saturation, or business guardrails degrade.

An insufficiently warmed Canary can still receive traffic if the LB checks only a TCP port. Use readiness endpoints and target registration policies to prevent this.

## 14. Recreate and Warm-up Before Reopening Service

Recreate stops old machines or pools before starting the new version. This strategy incurs downtime during boot and warm-up.

To minimize disruption:

- Prepare images and configs ahead of the change window.
- Create verified snapshots/images.
- Run preflight checks on staging or test machines.
- Pre-stage artifacts and dependencies if policy permits.
- Separate boot time from warm-up time.
- Open the LB only once targets are healthy and synthetic tests pass.
- Keep a plan to restore the old image/config.

If downtime is unacceptable, Recreate may be unsuitable. Regardless of strategy, never skip validation merely to shorten the time before a new machine joins the fleet.

## 15. Observing Warm-up and Making the Admit Decision

Record duration and results for each stage to locate bottlenecks:

| Signal | Purpose |
| --- | --- |
| `vm_boot_duration_seconds` | Time from creation to OS boot |
| `bootstrap_duration_seconds` | Time for cloud-init/configuration to finish |
| `artifact_fetch_duration_seconds` | Time to download artifacts |
| `app_start_duration_seconds` | Time for process startup |
| `dependency_preflight_failures_total` | Connectivity/permission/dependency failures |
| `warmup_duration_seconds` | Warm-up duration |
| `warmup_cache_entries` | Number of cache entries loaded |
| `db_pool_ready_connections` | Number of ready connections |
| `synthetic_validation_total` | Synthetic test outcomes |
| `lb_target_healthy` | Target health state |
| `time_to_first_successful_request` | Time until first successful request |
| `instance_cpu/memory` | Saturation during warm-up and post-admit |

### 15.1. Labeling by Release and Instance

Telemetry should include service, application version, image/build digest reference, config revision, environment, region, instance ID, and deployment batch. Never use secrets or user identifiers as metric labels.

### 15.2. Set Baseline-Driven Thresholds

For instance, if warm-up normally takes 90 seconds but a new machine takes 8 minutes, the pipeline should alert or hold the target out of admission. Thresholds should reflect instance type, image, workload, and dependencies—not one universal timeout for all services.

### 15.3. Post-Admission Observation

A machine can pass smoke tests yet fail under real load. Initially, monitor:

- 5xx/timeouts and request rate.
- p95/p99 latency.
- CPU, memory, disk I/O, and network.
- Connection pool exhaustion.
- Cache hit ratio and evictions.
- Queue lag/retries if the machine runs workers.
- Business success/error rates.
- LB target health and connection resets.

## 16. Handling Warm-up Failures and Timeouts

If any step fails, keep the machine out of traffic. Classify the failure:

| Failure Category | Example | Action |
| --- | --- | --- |
| Bootstrap | Package/configuration failure | Keep out of service, inspect logs, retry idempotent step |
| Config/secret | Missing key, permission denied | Fix config source/identity; never fall back to unsafe defaults |
| Network | DNS/TLS/firewall failure | Check routes, SGs/firewalls, certificates |
| Dependency | Database/queue unavailable | Bounded backoff, check dependency health |
| Warm-up | Cache load/JIT/pool timeout | Identify bottleneck, keep readiness false |
| Synthetic test | Wrong response or side effect | Do not admit, preserve evidence, investigate |
| LB health | Target unhealthy | Check port/path/protocol/SG and readiness |
| Capacity | CPU/memory overload | Change instance type, cap warm-up concurrency, or scale capacity |

### 16.1. Overall and Per-Stage Timeouts

Set deadlines for each stage and for overall provisioning. For example:

- OS boot deadline.
- Bootstrap deadline.
- Application start deadline.
- Dependency preflight deadline.
- Warm-up deadline.
- Synthetic validation deadline.
- LB health stabilization window.

Total duration must fit within the RTO or rollout deadline. Retries must not run indefinitely.

### 16.2. Retries with Backoff

Apply retries only to transient errors. Use exponential backoff, jitter, and maximum attempts. Config syntax errors, permission denied, or certificate mismatches usually require fixing the root cause rather than endless retries.

### 16.3. Do Not Admit When Status Is UNKNOWN

If the pipeline loses connectivity after registering a target or enabling traffic, query the LB/provider state before retrying. When unsure whether a target already receives traffic, reconcile state before proceeding.

## 17. Security and Operational Safety

- Prefer instance identities/roles over static credentials whenever possible.
- Restrict bootstrap permissions to the minimum required.
- Do not put secrets into widely readable user-data or long-retained logs.
- Sign/verify artifacts or enforce image provenance per policy.
- Pin package/image versions; avoid fetching mutable scripts from unverified URLs.
- Enable appropriate disk encryption and network policies.
- Expose readiness/management endpoints only on internal networks.
- Protect warm-up endpoints against public requests that could cause load.
- Audit who creates, admits, drains, or terminates instances.
- Clean up temporary credentials and workspaces once bootstrap finishes.
- Prevent synthetic tests from triggering real side effects.

## 18. Runbook for Bringing a New VM into Service

### Before Creating the Machine

- Select a tested image/version.
- Record release ID, image digest, and config revision.
- Confirm capacity and placement.
- Confirm firewalls, IAM/instance roles, and secret access.
- Define the readiness contract and warm-up checklist.
- Identify the rollback pool/image and old machine retention duration.

### During Bootstrap

1. Provision the VM and record the instance ID.
2. Wait for OS boot.
3. Wait for `cloud-init`/configuration management to finish.
4. Verify agents, disks, mounts, and network.
5. Fetch artifacts/configs/secret references.
6. Start the application service.
7. Run dependency preflight checks.
8. Warm up caches, pools, and runtime.
9. Run synthetic validation.
10. Verify readiness and version metadata.

### On Admission

- Register or enable the target per provider mechanism.
- Wait for consecutive LB health checks to pass.
- Ramp traffic in steps if supported.
- Monitor errors, latency, saturation, and business metrics.
- Retire old machines only once new capacity is verified.

### On Failure

- Keep the new target out of service.
- Save bootstrap logs, systemd journal, preflight reports, and instance metadata.
- Do not terminate the machine immediately if investigation is needed.
- Fix the issue or replace with a new machine from a verified image/config.
- If it already received traffic, drain the target and verify in-flight requests.
- Route traffic back to the stable pool if guardrails fail.
- Record warm-up duration and root cause.

## 19. Lab Exercise: Warming Up a Checkout VM Before Receiving Traffic

### Objectives

- Provision a VM from a standard image.
- Observe bootstrap and application startup.
- Verify configuration, secret references, and dependencies.
- Warm up the database pool and reference cache.
- Run synthetic validation.
- Register the target in the LB once readiness passes.
- Simulate failures and keep the target out of service.
- Practice Rolling and Blue-Green cutover/rollback.

### Lab Prerequisites

- Sandbox cloud account or local VM hypervisor.
- Two checkout images: v1 and v2.
- A test Load Balancer/target group.
- Sandbox database/cache.
- Readiness endpoint and synthetic test script.
- Monitoring dashboard.
- No customer data or production credentials.

### Lab A — Provision VM and Bootstrap

1. Launch a VM from the pinned image.
2. Record instance ID, image version, and config revision.
3. Monitor `cloud-init status`.
4. Verify agents, disk mounts, network, and systemd service.
5. Inspect bootstrap logs.
6. Confirm the application process runs while readiness remains false.

### Lab B — Preflight and Warm-up

1. Verify DNS, TLS, and database connectivity.
2. Confirm secret references resolve.
3. Open the connection pool within limits.
4. Load the reference cache with the lab dataset.
5. Run warm-up requests over the internal network.
6. Verify cache/pool/runtime states pass.
7. Record warm-up duration and config revision.

### Lab C — Synthetic Validation and Admission

1. Send read-only requests via the private endpoint.
2. Check response schemas and service version.
3. Run a cleanable sandbox transaction test.
4. Confirm readiness returns success.
5. Register the target with the LB.
6. Wait for health checks to stabilize.
7. Ramp traffic gradually and watch metrics.

### Lab D — Failure Drill

1. Create a config missing a required key.
2. Confirm preflight fails and the target is not admitted.
3. Restore valid config and re-run idempotent steps.
4. Simulate database unavailability during warm-up.
5. Confirm readiness stays false without entering a process restart loop.
6. Restore the database and verify warm-up retries.
7. Simulate a synthetic test returning an invalid response and keep the target out of service.

### Lab E — Rolling and Blue-Green

1. Keep v1 serving traffic.
2. Provision the v2 VM group.
3. Warm up and validate each v2 machine.
4. Shift partial traffic to v2.
5. Monitor errors, latency, and business success.
6. If gates fail, drain v2 and route back to v1.
7. If gates pass, ramp traffic and retire v1 after the rollback window.
8. Record release, image, config, warm-up, and decision evidence.

### Lab Log

| Milestone | Instance Group | Stage | Readiness | LB Traffic | Outcome |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | In service | PASS | 100% v1 | Stable |
| Provision | v2 | OS/bootstrap | Not met | 0% v2 | Hold |
| Configure | v2 | Preflight | Not met | 0% v2 | Dependency/config check |
| Warm | v2 | Cache/pool/JIT | Not met | 0% v2 | Warm-up |
| Validate | v2 | Synthetic | PASS | 0% v2 | Ready to admit |
| Canary | v1/v2 | Observe | PASS | 95/5 | Monitor |
| Failure drill | v2 | Synthetic fail | FAIL | 100% v1 | Drain/rollback |
| Complete | v2 | Stable | PASS | 100% v2 | Retire v1 after window |

Percentages and states in this table are illustrative. Record instance IDs, image digests, config revisions, stage timestamps, test reports, and LB target states for reproducibility.

## 20. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating VM RUNNING as Ready | Traffic hits machines still bootstrapping | Separate infrastructure, process, and application readiness |
| Checking only TCP ports | Process binds port before dependencies/caches are ready | Readiness endpoint and synthetic tests |
| Warming up with production transactions | Creates real orders/payments/events | Read-only or cleanable sandbox tests |
| All VMs warming up simultaneously | Connection/cache storm on dependencies | Stagger and bound concurrency |
| Readiness depending on every secondary service | An optional dependency takes the whole fleet out of service | Classify critical vs. optional dependencies |
| Failing liveness on transient DB errors | Restart loops and added load | Use readiness for dependency availability |
| Updating config post-boot without reload | Machine runs stale config | Pin revisions or deploy verified reloads |
| Admitting on the very first passing probe | Cold caches/latency spikes | Require consecutive successes and soak/ramp |
| Ignoring total fleet capacity | New target healthy but fleet under-provisioned | Watch healthy count and traffic distribution |
| Skipping old machine draining | In-flight requests severed | Deregistration delay and graceful shutdown |
| Not retaining old pool in rollback window | No fast failback path | Retain Blue/stable pool per policy |
| Infinite retries on preflight failure | Adds load and hides config errors | Deadlines, backoff, and error classification |
| Omitting version/config revision tags | Hard to tell which machines serve traffic | Release metadata and telemetry |
| Deleting failed VMs immediately | Lost logs/evidence | Preserve forensic evidence per retention |
| Using mutable bootstrap scripts | Same image produces divergent machine states | Pin artifacts/scripts and provenance |

## 21. Self-Check Questions

1. Why is a VM in the `RUNNING` state insufficient to receive traffic?
2. Distinguish infrastructure health, application health, readiness, and warm-up.
3. Why must bootstrap scripts be idempotent?
4. Which dependencies should undergo preflight checks before admission?
5. Why should connection pools not be opened simultaneously across all new VMs?
6. How should cache/JIT warm-up be performed without side effects?
7. How do readiness and liveness differ when a database becomes temporarily unavailable?
8. Why should synthetic validation run before a target receives production traffic?
9. What goals do Load Balancer slow start and connection draining serve?
10. When should the Blue/stable pool be retained during the rollback window?
11. Why must Canary warm-up traffic be distinguished from user traffic?
12. If the pipeline times out after registering a target, what must happen before retrying?
13. Why does one healthy target not prove the whole fleet has enough capacity?
14. Which signals help locate bottlenecks during warm-up?

**Check answers:** (1) OS may boot before app/config/dependencies/caches are ready; (2) provider/OS, process, request-accepting ability, and steady-state optimization are distinct layers; (3) retries/reboots must not create duplicate or corrupted state; (4) DNS, network, TLS, database, cache, queue, object storage, and secrets per role; (5) avoid connection storms and dependency overload; (6) use bounded requests, read-only queries, or cleanable test data; (7) readiness turns false to halt traffic, while liveness should not restart on external outages; (8) catch functional/config defects before impacting users; (9) slow start ramps load gradually, while draining stops new requests and finishes existing ones; (10) whenever a fast failback path is needed during the observation/rollback window; (11) to separate preparation traffic from user traffic and measure true error/latency rates; (12) query target/provider state and reconcile before retrying; (13) total capacity also depends on healthy count, request mix, and saturation; (14) boot/bootstrap/artifact/app/preflight/warm-up durations, pools/caches, CPU/memory, and dependency errors.

---

**Operational principle:** admit a machine to service only after bootstrap, configuration, dependency preflight, warm-up, and synthetic validation all pass. Readiness must reflect the ability to handle real requests; the Load Balancer should ramp traffic only after targets remain stably healthy. Maintain adequate capacity and rollback pools throughout the observation window, and record image, config revision, and stage timings to enable diagnosis and reproducibility.
