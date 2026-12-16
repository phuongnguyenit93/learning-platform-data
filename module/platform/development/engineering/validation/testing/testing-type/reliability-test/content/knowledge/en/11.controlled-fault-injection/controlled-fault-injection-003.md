# Defining Blast Radius and Authorized Target Resources

## Lesson Objectives

Fault injection is valuable only when the team knows precisely where a fault will be introduced and which components are authorized to be impacted. If the scope is too broad or the target selector is too loose, an experiment intended to verify a single replica's fault tolerance can accidentally disrupt the entire service, affect other tenants, or impact shared dependencies.

*Blast radius* describes how widely a fault can propagate. The list of authorized resources defines the specific objects the experiment is permitted to modify. Both must be defined upfront, checked throughout execution, and enforced as mandatory preconditions before applying any fault.

After this lesson, you will be able to:

- Define experiment scope by environment, service, tenant, zone, workload, and time window.
- Distinguish fault point, target resource, dependency, and blast radius.
- Build a resource allowlist with stable identifiers, owners, and impact limits.
- Identify shared resources, failure domains, and propagation paths to other systems.
- Design guardrails, denylists, dry-runs, kill switches, and scope-expansion limits.
- Check which data, users, and functions may be affected before a fault begins.
- Verify that the fault affected only intended targets and the environment returned to the expected state after the experiment.

## 1. Impact scope and blast radius

Experiment scope is the set of components, data, business flows, and operating conditions that a scenario is authorized to affect. Blast radius is the actual or maximum possible impact when the fault is applied.

For example, the team wants to test traffic shifting when one Order Service replica stops. Scope might be restricted to a single replica in a test namespace, a synthetic tenant, and a defined workload. If the selector relies only on the label `app=order`, the tool might select all Order Service replicas, including ones in other namespaces. In that case, the fault exceeds the intended scope.

### 1.1. Distinguishing the concepts

| Concept | Question to answer | Example |
|---|---|---|
| Fault point | Where are we introducing the abnormal condition? | Connection between Order API and Inventory Service |
| Target resource (target) | Which specific object is authorized to be impacted? | A pod with a specific UID in the test namespace |
| Experiment scope | Within which boundaries is the test constrained? | Test cluster, reliability namespace, synthetic tenant |
| Dependency | Which components may be indirectly affected? | Database, broker, identity provider |
| Blast radius | If the fault propagates, what is the largest scope that could be affected? | One replica and the in-flight requests it is handling |
| Exclusion | Which components must never be selected? | Production namespace and shared databases |

Do not treat a service name as a complete scope description. You must specify concrete resources, dependency paths, and verifiable bounds.

### 1.2. Planned scope and observed scope

Before running, record the *planned scope*. During execution, monitor the *observed scope* through logs, metrics, traces, resource states, and fault injection tool events.

If a fault affects a target outside the allowlist, stop the experiment and treat it as a scope-control incident. Do not wait until the entire service degrades to assess blast radius.

## 2. Defining scope boundaries

A clear scope must describe multiple dimensions. Restricting only by environment name or service name is rarely sufficient.

### 2.1. Environment and deployment boundaries

Specify:

- Environment: local, development, staging, pre-production, or dedicated test environment.
- Cloud account/project/subscription and cluster.
- Region, availability zone, node pool, or failure domain.
- Namespace, workload, service, pod/instance, and deployment version.
- Network segment, gateway, service mesh, or relevant connection path.

Each boundary should have an identifier that tooling can verify. Display names can change or collide; account, cluster, namespace, and resource IDs are usually more reliable.

### 2.2. Business and traffic boundaries

Specify which functionality is included in the experiment:

- Specific endpoint or operation type.
- Tenant, test account, or synthetic user group.
- Percentage of traffic selected and request selection method.
- Workload generator and request origin.
- Start time, fault duration, and automatic expiration deadline.

For instance, an Inventory Service timeout test can apply solely to requests carrying a test tenant and a designated header/correlation marker. Avoid relying solely on URL or service name if the same endpoint serves multiple user groups.

### 2.3. Data boundaries

Specify which data may be created, read, updated, or deleted:

- Test dataset, snapshot, schema, table, bucket, or partition.
- Set of operation IDs and message IDs permitted to be generated.
- Authoritative data sources and downstream replicas.
- Personal data, sensitive data, or data belonging to other tenants to exclude.
- Reconciliation, restoration, and post-experiment cleanup procedures.

An application-layer fault can affect data across multiple systems. For example, stopping a worker may leave unacknowledged messages; slowing a database may produce transaction timeouts while commits still occur. Scope must account for these side effects.

### 2.4. Time and intensity boundaries

Scope also covers permitted duration and intensity:

- Start time and expiration time.
- Maximum fault duration.
- Percentage of requests, replicas, or connections affected.
- Configured limits for latency, packet loss, CPU pressure, or queue delay.
- Stop thresholds and maximum time allowed to remove the fault.

A fault targeting the right resource but running indefinitely can still produce an unintended blast radius. Every fault should have an independent timeout/TTL regardless of whether the runner stays alive.

## 3. Mapping dependencies and failure domains

To predict blast radius, you need to know what the target depends on and what depends on the target. Component and call-path diagrams are key inputs for scope selection.

### 3.1. Direct and indirect dependencies

For each target, list:

- Direct callers that may receive timeouts or errors.
- Direct dependencies that the target calls.
- Downstream components receiving data or messages from the target.
- Other services sharing the same database, broker, DNS, identity provider, or network path.
- Background tasks that may continue running after the primary request is canceled.

Mark mandatory dependencies, degradable dependencies, and shared dependencies. A failure in a shared dependency can affect multiple flows even if they are not part of the same service.

### 3.2. Failure domains

A failure domain is a group of resources that can be impacted together by a single shared issue. Examples:

- Multiple replicas scheduled on the same node.
- Multiple nodes sharing one rack or zone.
- Multiple services passing through the same gateway or network appliance.
- Database primary and replica depending on the same storage system.
- Multiple workloads sharing a broker, DNS, or identity provider.

When choosing a target, check whether the fault could inadvertently affect an entire failure domain. Stopping a pod may be an instance-level fault; isolating a node can affect multiple pods; impacting a zone can affect multiple services simultaneously.

### 3.3. Scope illustration diagram

```mermaid
flowchart TB
    subgraph TestScope[Approved Scope]
        Client[Test workload / test tenant]
        Gateway[Test gateway route]
        subgraph App[Order Service - test namespace]
            A[Replica A]
            B[Replica B - target]
        end
        Inventory[Inventory dependency - test endpoint]
        DB[(Test database/schema)]
        Broker[Test topic]
        Client --> Gateway
        Gateway --> A
        Gateway --> B
        A --> Inventory
        B --> Inventory
        A --> DB
        B --> DB
        A --> Broker
        B --> Broker
    end
    Prod[(Production resources)]
    Shared[Shared identity / DNS]
    Gateway -. excluded route .-> Prod
    Inventory --> Shared
```

In this example, Replica B is the planned target. The test database and topic are within the observation/test data scope; production resources are excluded. Identity and DNS are shared dependencies, so their impact must be assessed even though they are not authorized fault targets.

## 4. Selecting authorized target resources

The list of authorized resources (*allowlist*) is the authoritative source defining eligible targets. Fault injection tooling must only select resources matching the conditions in the allowlist.

### 4.1. Stable target identifiers

Prefer verifiable and unambiguous identifiers:

- Cloud account/project/subscription ID.
- Cluster ID and namespace UID.
- Kubernetes object UID or current pod UID.
- VM/instance ID, node ID, or database instance ID.
- Resource ARN/URI or queue/topic/bucket ID.
- Tenant ID or test account ID.
- Specific network interface, security group, or route ID.

Labels or tags can assist target selection, but must be combined with hard boundaries such as account, cluster, namespace, and owner. Generic labels like `app=api` can match multiple environments.

### 4.2. Allowlist contents

Each entry should include:

| Field | Meaning |
|---|---|
| `resource_id` | Exact identifier of the resource |
| `resource_type` | Pod, VM, database, queue, network rule, etc. |
| `environment` | Permitted environment |
| `owner` | Responsible team |
| `run_id` | Test run owning the target |
| `allowed_action` | Permitted fault type(s) |
| `max_intensity` | Maximum intensity |
| `max_duration` | Maximum duration |
| `scope_limit` | Maximum count/percentage of resources |
| `expires_at` | Expiration timestamp of modification authorization |
| `rollback_ref` | Method to remove the fault or revert |

The allowlist should be stored with the run record so actual targets can be audited against approved targets.

### 4.3. Denylist and default-deny rule

A denylist explicitly states resources that must never be selected, such as production accounts, system namespaces, control planes, shared databases, or real tenants. However, a denylist does not replace an allowlist.

Safe design should default to deny: permit a target only when all allowlist conditions match. If metadata is missing, the owner cannot be verified, the resource ID changes, or the target simultaneously matches an exclusion condition, do not apply the fault.

### 4.4. Ownership and approval

Verify who owns the target and who has authority to approve faults. For shared resources, identify dependency owners and operational owners. A test worker having technical permission to call an API does not mean every resource accessible via that API is within the authorized scope.

Record the approver/team, purpose, validity window, and scope. Once authorization or approval expires, the fault must automatically stop or be rejected.

## 5. Classifying resources by fault type

Each fault type has a different way of determining targets and blast radius.

| Resource type | Example faults | Boundaries to verify |
|---|---|---|
| Compute/process | Stop an instance, pause a worker, limit CPU/memory | Instance ID, node, replica count, workload owner |
| Network | Latency, jitter, packet loss, partition | Source/destination, protocol, port, route, and network zone |
| Database/storage | Add latency, limit connections, controlled failover | Instance/schema/tenant, replica role, data, and backups |
| Message broker | Slow down consumer, throttle publish, disconnect one consumer | Topic/partition/group, message ownership, and offset |
| Dependency API | Timeout, small error percentage, rate limit | Endpoint, tenant, request class, quota, and caller |
| Scheduler/background job | Pause a job or reduce workers | Job ID, schedule, queue, and dependent tasks |
| Control plane/configuration | Modify routing, feature flag, or policy | Resource ID, version, owner, and rollback snapshot |

Not every resource is suitable for direct fault injection. For a shared dependency, you can introduce faults at an isolated proxy or test endpoint to simulate the behavior instead of impacting the real service.

## 6. Assessing blast radius before execution

Before applying a fault, predict which components and functions may be affected. Predictions should rely on the dependency map, failure domains, workload, and existing protection mechanisms.

### 6.1. Assessment questions

1. If the target fails completely, which callers fail?
2. If the target is merely slow, which resources on the caller side could be held too long?
3. Are there shared dependencies that could propagate errors to other services?
4. Could the fault affect data or messages outside the test tenant?
5. Could automatic retries, reconnects, or failovers amplify the blast radius?
6. Do standby replicas have sufficient capacity and reside in an independent failure domain?
7. Does any control plane or control tool depend on the target being faulted?
8. If the runner loses connectivity, will the fault auto-expire and can it be removed independently?

### 6.2. Blast radius tiers

Scope levels can be categorized to sequence testing safely:

| Tier | Example scope | Expansion criteria |
|---|---|---|
| R0 — isolated | One instance or one dedicated mock resource | Baseline, allowlist, and rollback verified |
| R1 — component | A small group of replicas in a test namespace | R0 passes, telemetry shows no leakage outside scope |
| R2 — service | One test service and bounded dependencies | Evidence of isolation and spare capacity |
| R3 — failure domain | One test node pool or zone | Explicit approval, failover plan, and impact limits |
| R4 — multi-service | Cross-service journey or multiple failure domains | Composite scenario evaluated separately with operational coordination |

These tiers are an illustrative classification, not a universal standard. Each organization must define names and limits suited to its architecture. Never automatically escalate to a higher tier merely because the lower tier finished running.

### 6.3. User and business impact analysis

Evaluate impact not just by resource count. A fault affecting one small database serving payments can be far more severe than a fault affecting many workers for a non-critical reporting job.

Specify:

- Affected business functions.
- Tenants or user groups likely to see errors.
- Expected percentage of traffic impacted.
- Data or transactions that may enter an indeterminate state.
- Which SLIs/SLOs may degrade.
- Expected fallback or graceful degradation behavior.

## 7. Designing guardrails to constrain impact

Guardrails are technical and operational controls that prevent faults from exceeding authorized scope.

### 7.1. Guardrails at target selection

- Check environment/account/cluster before selecting resources.
- Require the resource ID to be in an active allowlist.
- Verify owner, run ID, resource type, and mandatory tags.
- Verify the target is not in the denylist.
- Count selected targets and compare against `max_targets`.
- Abort if the selector returns 0 targets or more targets than expected.

### 7.2. Guardrails at fault application

- Bound intensity and duration.
- Apply in small batches rather than all at once.
- Enforce a TTL or automatic expiration independent of the runner.
- Provide a kill switch outside the failure domain under test.
- Disallow changing targets after a run starts without re-verification.
- Emit events when a fault is requested, becomes effective, changes, and is removed.

### 7.3. Guardrails during execution

Monitor stop thresholds such as:

- Error rate, latency, or goodput exceeding limits.
- Queue depth, message age, or retry rate spiking abnormally.
- Remaining replica capacity dropping below threshold.
- Fault impacting a target outside the allowlist.
- SLIs of out-of-scope functions beginning to degrade.
- Telemetry or the control channel becoming unavailable.

If any stop condition triggers, stop generating new faults, remove active faults per the runbook, and verify state. Do not rely solely on the dashboard of the component being faulted.

### 7.4. Kill switch and independent control plane

The kill switch must sit outside the target and the failure domain that the experiment can disrupt. For instance, if the fault disrupts a service's network path, the stop command should not traverse that same network path.

Verify permissions and the control path before running. A TTL, independent controller, or self-restoring configuration mechanism may be needed if the runner loses connectivity.

## 8. Dry-run and target verification before fault injection

Dry-run previews which resources would be affected without applying the fault. This is a critical step to catch overly broad selectors or the wrong environment.

### 8.1. Dry-run procedure

1. Load the Run ID's scope and allowlist.
2. Resolve the selector into concrete resource IDs.
3. Display environment, owner, resource type, and target count.
4. Compare the list against the allowlist and denylist.
5. Check expected blast radius and related dependencies.
6. Confirm intensity, duration, TTL, and rollback reference.
7. Save the dry-run result to the run's artifacts.
8. Permit the apply step only when all mandatory checks pass.

Dry-run must use the exact same target-selection logic as the apply step. If apply resolves selectors differently, dry-run results do not prove what the actual targets will be.

### 8.2. Re-checking immediately before apply

A resource can be replaced between dry-run and apply. For example, a pod restarts and receives a new UID while old labels still match the selector. Before apply, re-read the resource identity and verify the target still belongs to the allowlist.

If the resource ID, owner, namespace, or version changed, require a fresh dry-run. Never automatically shift a fault onto a new resource simply because it shares the same name or labels.

### 8.3. Target counting and cardinality checks

Specify an exact target count. For example, a scenario allows strictly one pod in a test namespace. If the selector returns two pods, reject apply rather than picking one randomly.

For traffic-percentage experiments, record the denominator, sampling method, and maximum cap. 5% of a single test tenant differs vastly from 5% of total system traffic.

## 9. Example scope and allowlist configuration

The YAML example below describes an experiment stopping one Order Service replica in a test namespace. This is an illustrative structure; field names and syntax must be adapted to actual tooling.

```yaml
experiment:
  id: REL-EXP-2026-021
  run_id: RUN-20261210-0042
scope:
  environment: staging-isolated
  cloud_project_id: project-test-01
  cluster_id: cluster-reliability-01
  namespace: reliability-order
  tenant_ids:
    - tenant-chaos-test
  max_targets: 1
  max_traffic_percent: 10
allowlist:
  - resource_id: pod-uid-7f2a
    resource_type: pod
    owner: order-platform-team
    namespace: reliability-order
    allowed_actions:
      - terminate_one_replica
    max_duration: 60s
    expires_at: "2026-12-10T04:00:00Z"
denylist:
  - resource_id: production-cluster
  - resource_id: shared-payment-database
fault:
  type: instance_unavailable
  target_ref: pod-uid-7f2a
  duration: 30s
  ttl: 60s
guardrails:
  require_dry_run: true
  require_target_count_exact: 1
  stop_if_outside_allowlist: true
  stop_if_test_tenant_mismatch: true
  kill_switch_ref: independent-chaos-controller
  rollback_ref: restore-replica-and-verify-routing
```

IDs, durations, and percentages are examples only, not safe defaults. Before running in practice, verify current resource IDs, approvals, environment limits, and fault injection tool behavior.

### 9.1. Why are both an allowlist and a denylist needed?

An allowlist states precisely what is permitted to be impacted. A denylist adds a protective layer for sensitive or shared resources. If a resource matches both the allowlist and the denylist, the deny rule must take precedence.

### 9.2. Why is `max_targets` needed?

A selector can return more objects than expected due to reused labels, newly created pods, or a misconfigured namespace. A count limit catches target selection errors before the fault is applied.

## 10. Monitoring actual scope while the fault is active

After applying the fault, continue verifying that it affects only the approved targets.

### 10.1. Evidence at the target

Record:

- Resource ID and owner at the time of apply.
- Fault event ID, fault type, intensity, and TTL.
- Requested time, effective time, and removal time.
- Resource state before, during, and after the fault.
- Output from tooling confirming the actual target.

### 10.2. Evidence outside the target

Observe related callers, dependencies, zones, and tenants. The goal is to detect fault leakage outside scope, not merely confirm the target was faulted.

Monitor:

- Availability, latency, goodput, and error rate by tenant/endpoint.
- Remaining replicas, routing, and capacity.
- Queue depth, retries, connection pools, and replication lag.
- Signs of degradation in shared services.
- Requests or traces outside the test tenant exhibiting abnormal errors.

### 10.3. When out-of-scope impact is detected

If a target outside the allowlist is observed being impacted or out-of-scope functionality degrades abnormally:

1. Stop expanding the fault and stop creating new fault events.
2. Activate the kill switch or prepared fault-removal procedure.
3. Identify affected resource IDs, tenants, services, and timestamps.
4. Preserve logs, metrics, traces, and the fault timeline.
5. Escalate to the environment's incident response process.
6. Do not resume testing until scope and root cause are clarified.

## 11. Verification after fault removal

Fault removal is a distinct event and must be confirmed on both the target and affected components.

### 11.1. Confirming targets and configuration

- The fault rule or impairment has expired or been removed.
- The target has returned to its expected state or been replaced per deployment mechanisms.
- Routing, replica count, and policies match the desired state.
- No overrides or run-control jobs remain.

### 11.2. Confirming functionality and data

- Run end-to-end transactions within the test tenant.
- Check operation IDs for timed-out or indeterminate operations.
- Reconcile data at authoritative sources and downstream.
- Verify messages, retries, and backlogs were processed according to policy.
- Measure goodput, latency, and availability post-recovery.

### 11.3. Final scope verification

Compare the list of actually impacted resources against the allowlist. Separately document every resource retained for investigation, every deviation, and its reason. A non-allowlisted resource must not be dismissed as a minor discrepancy; it is a scope violation that must be recorded and addressed.

## 12. Common mistakes

- **Scoping only by service name:** selectors can match multiple environments or multiple replicas.
- **Using generic labels as sole identifiers:** labels can collide or change.
- **Ignoring shared dependencies:** a local fault can impact multiple services.
- **Ignoring failure domains:** seemingly independent replicas may depend on the same node/zone.
- **Relying only on a denylist:** does not prove selected targets are authorized resources.
- **Not bounding target count:** broad selectors can cause mass disruption.
- **Omitting TTL:** faults persist if the runner stops or loses connectivity.
- **Dry-run and apply using different selectors:** previewed list does not reflect actual targets.
- **Not re-checking resource identity:** a resource gets replaced between dry-run and apply.
- **Monitoring only the target:** misses out-of-scope callers, tenants, or dependencies being impacted.
- **Lacking an independent kill switch:** the control path fails along with the target.
- **Not saving the actual target list:** impossible to prove the fault impacted only approved resources.

## 13. Completion checklist

- [ ] Environment, account/project, cluster, namespace, and region/zone defined.
- [ ] Authorized functions, tenants, workloads, and traffic defined.
- [ ] Potentially affected data, messages, and side effects identified.
- [ ] Dependency map built and shared failure domains identified.
- [ ] Blast radius predicted and impact tier classified.
- [ ] Allowlist built with resource ID, owner, action, intensity, duration, and expiry.
- [ ] Denylist established and default-deny rule enforced.
- [ ] Approval, access permissions, rollback, and kill switch verified.
- [ ] Dry-run uses the same target-selection logic as apply and returns the expected count.
- [ ] Resource identity re-verified immediately before applying the fault.
- [ ] Target and non-target components monitored throughout the fault window.
- [ ] Experiment aborted if impact exceeds the allowlist.
- [ ] Fault removed, functionality/data verified, and actual targets compared against allowlist.
- [ ] Scope, dry-run result, fault events, deviations, and recovery evidence saved under Run ID.

Blast radius is controlled when every target has a clear identifier, belongs to a valid allowlist, is bounded by action/intensity/duration limits, and is monitored throughout the experiment. Combining a dependency map, denylist, dry-run, kill switch, and post-fault verification lets teams test reliability while knowing precisely which resources are authorized to be impacted and whether actual scope stayed within approved limits.
