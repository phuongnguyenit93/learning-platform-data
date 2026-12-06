# From Provisioning to Updating, Replacing, and Decommissioning

A service in a production environment has a lifecycle longer than a single deployment. Initially, the development team provisions runtime resources, configures networking and access permissions, delivers the artifact to the target environment, and verifies that the service can serve users. Afterward, the service continuously receives updates, configuration or infrastructure changes, may need a running component replaced, and is eventually retired and safely decommissioned.

Managing this full lifecycle is a core part of **DEVOPS_DEPLOYMENT_FUNDAMENTALS**. Every change must be tied to its artifact, configuration, target environment, health status, traffic policy, and post-release verification evidence. The goal is to move the system from its current state to the desired state in a repeatable, observable, and recoverable manner.

## 1. Lifecycle of a Deployed Service

The deployment lifecycle describes the states through which a service and its supporting resources pass. A typical lifecycle includes:

1. **Preparation:** define requirements, owner, service contracts, dependencies, security requirements, and operational targets.
2. **Provisioning:** allocate compute, identities, networking, storage, and runtime environments.
3. **Configuration:** place environment configuration, secrets, access policies, and operational parameters in the right locations.
4. **Deployment:** install the artifact, start processes or workloads, and connect dependencies.
5. **Verification and activation:** run health checks, execute smoke tests, and open traffic according to policy.
6. **Operations:** monitor, back up, patch, scale, and handle incidents.
7. **Update or replacement:** change artifacts, configuration, or resources while preserving compatibility and recoverability.
8. **Decommissioning:** stop receiving traffic, handle data, revoke permissions and resources, and archive necessary evidence.

Stages can repeat. A service operating for years may go through dozens of updates and replacements before being decommissioned.

~~~mermaid
flowchart TD
    A[Prepare requirements and design] --> B[Provision resources]
    B --> C[Configure environment]
    C --> D[Deploy artifact]
    D --> E[Health checks and smoke tests]
    E --> F{Ready to serve?}
    F -->|Not met| G[Investigate or roll back]
    G --> D
    F -->|Met| H[Operate and observe]
    H --> I{Any changes?}
    I -->|Update| J[Update]
    I -->|Replace resources| K[Replace]
    J --> E
    K --> E
    I -->|Retire service| L[Decommission]
    L --> M[Revoke resources and verify]
~~~

Distinguish the lifecycle of a service from the lifecycle of an application version. A service can persist long-term while artifacts change many times. An image update does not necessarily create a new service; conversely, replacing a database, subnet, or cluster can be a major change even when application code stays the same.

## 2. Defining Desired State Before Provisioning

Before allocating resources, the deployment team must clearly describe what the service should do and which conditions prove it is ready. Starting merely by spinning up a VM or container risks overlooking factors required for safe operation.

### Questions to Answer

- **Purpose and owner:** which business capability does the service support? Which team is responsible for operations and handling alerts?
- **Interfaces:** do clients call over HTTP, gRPC, a message queue, or another protocol? What are the API contracts and timeouts?
- **Environment:** does the service run in development, staging, or production? Are there regional or network segmentation requirements?
- **Load and scalability:** what are the expected traffic, growth rate, CPU/memory limits, connection counts, and data volume?
- **Availability:** what are the SLOs, recovery time, recovery point for data, and behavior when dependencies are unavailable?
- **Security:** how are workload identities, access permissions, secrets, encryption, and sensitive data flows managed?
- **Data:** where does data reside, who owns it, how long must backups be retained, and should data be kept or deleted when the service is retired?
- **Observability:** what logs, metrics, traces, dashboards, and alerts must be in place before opening traffic?

These answers form the deployment requirements. They should be captured in inspectable configuration or operational documentation so environments do not rely on a single individual's memory.

### Describing the Desired State

Infrastructure as Code (IaC) and declarative configuration make it possible to describe the target state: replica count, image, ports, resources, health checks, network policies, and dependencies. Deployment tools compare the actual state against the declared state and generate a change plan.

The YAML example below only illustrates desired structure, not a manifest directly applicable as-is to a specific platform:

~~~yaml
service:
  name: orders-api
  owner: commerce-platform
  environment: production
  release:
    image: registry.example/orders-api
    digest: sha256:0123456789abcdef
  replicas:
    min: 3
    max: 10
  resources:
    cpu: "1"
    memory: "1Gi"
  health:
    readiness: /health/ready
    liveness: /health/live
  traffic:
    exposure: internal
  dependencies:
    - orders-database
    - message-broker
~~~

A good declarative configuration separates values safe to commit into a repository from secrets. It also records the owner, environment, and dependencies so automation tools can detect unmanaged resources.

## 3. Provisioning a Service and Deployment Resources

Provisioning is more than starting an application. A service may require multiple layers of resources before handling its first request.

### 3.1. Preparing the Artifact

The CI pipeline fetches source code, installs dependencies, compiles, and packages the artifact. The artifact can be a container image, package, binary, or static bundle. Before deployment, appropriate checks such as unit tests, integration tests, dependency vulnerability scans, and packaging config validation must run.

Each artifact should have an immutable identifier, such as a container image digest. A tag like `1.4.0` helps humans identify a release; the digest ensures the system deploys the exact tested content. Never rebuild the same tag with different content between staging and production.

### 3.2. Provisioning Foundation Resources

Depending on the architecture, a service may need:

- Compute: VMs, nodes, containers, serverless functions, or tasks.
- Network: subnets, routes, firewall rules, load balancers, and DNS.
- Storage: volumes, object storage, databases, or message brokers.
- Identity: service accounts, roles, certificates, and access permissions.
- Observability: log destinations, metric collectors, trace exporters, and alert rules.

Create resources in dependency order. For example, a workload needs networking and identity before accessing a database; a load balancer needs valid backends before receiving traffic. IaC preserves change history and makes environments reproducible, yet you still must review the plan before applying because a small change in declaration can trigger resource replacement or deletion.

### 3.3. Configuring the Environment

Artifacts should remain independent of environment-specific configuration. The same image can run in staging and production with different endpoints, resource limits, and feature flags.

Configuration is typically divided into:

- **Non-secret parameters:** dependency endpoints, log levels, timeouts, retry limits, and feature flags.
- **Secrets:** passwords, API tokens, private keys, and credentials.
- **Policies:** access permissions, network policies, resource quotas, and retention rules.

Secrets should be fetched from a secret manager or controlled provisioning mechanism rather than stored directly in repositories or images. Permissions should follow the principle of least privilege: each workload accesses only the resources it requires.

### 3.4. Startup and Verification

Once resources and configuration are ready, the system deploys the artifact. The application may need to run compatible migrations, load configuration, connect to dependencies, warm caches, or register with service discovery.

Do not admit a workload into the traffic pool merely because the process exists. Distinguish:

- **Startup:** the process is initializing.
- **Readiness:** the process can accept requests.
- **Liveness:** the process is alive and not deadlocked.
- **Dependency health:** whether dependent services satisfy required conditions.

Readiness should reflect request-serving capability. Liveness should detect hung processes; if liveness checks depend on every external system, a database outage could cause all instances to restart continuously and worsen the incident.

After health checks, run smoke tests through an access path close to real clients. Verify a critical business flow, access permissions, API responses, and data connectivity. Only after all conditions pass should traffic be opened according to policy.

## 4. Updating a Service: Classifying Changes Before Deploying

Not all updates carry the same risk. An image change may only modify application code; a configuration change may increase database load; an infrastructure change may replace a resource holding data.

Classifying changes helps select the right deployment and verification approach:

| Change Type | Example | Risks to Consider |
|---|---|---|
| Artifact | Upgrading image from 1.4.0 to 1.5.0 | Code bugs, dependencies, performance |
| Runtime config | Changing timeouts, worker count, feature flags | New behavior, load on dependencies |
| Secret/certificate | Rotating tokens or certificates | Old and new versions may need credentials simultaneously |
| Network/routing | Changing ingress, DNS, or firewalls | Dropped connections, misrouting, DNS caching |
| Compute | Changing CPU, memory, node pool, or instance type | Restarts, replacements, or insufficient capacity |
| Storage/data | Changing schema, volume, or database | Data loss, downtime, hard rollback |
| Identity/policy | Changing roles or access permissions | Workload unable to access dependencies |

### Controlled Update Workflow

1. **Read current state:** identify active releases, configurations, resources, traffic, and dependencies.
2. **Assess the change:** review diffs of artifacts, IaC, and configurations; determine which components will be restarted, created, replaced, or deleted.
3. **Pre-deployment checks:** run tests, validate schemas, policies, configurations, and migration plans.
4. **Deploy with the appropriate strategy:** rolling, canary, or blue-green depending on risk and ability to sustain two versions.
5. **Verify at each stage:** readiness, smoke tests, error rates, latency, and business KPIs.
6. **Complete or roll back:** expand scope only when conditions pass; if failed, revert traffic to a stable state and address the root cause.
7. **Read back actual state:** confirm release, configuration, and resources match the desired state.

A deploy command returning success only proves the control operation was accepted. It does not prove the application is serving properly, traffic is flowing to the right place, or data is being processed accurately.

## 5. Replacing Resources When In-Place Updates Are Not Possible

Some resources support modifying attributes directly. Others do not allow in-place changes, or modifying them in place carries high risk. In those cases, you must create a new resource, migrate workloads or data over, and only then retire the old resource.

Examples:

- Replacing a VM with an instance type that has more CPU or memory.
- Moving workloads to a new node pool.
- Replacing a load balancer or gateway.
- Moving a volume or database to another storage class.
- Replacing a certificate authority or secret management system.
- Migrating a service to a new cluster or geographic region.

### The Create–Migrate–Cutover–Retire Pattern

~~~mermaid
flowchart TD
    A[Assess old resource and dependencies] --> B[Create replacement resource]
    B --> C[Configure and test independently]
    C --> D[Sync data or state]
    D --> E[Verify equivalence]
    E --> F{Meets requirements?}
    F -->|No| G[Keep old resource, troubleshoot]
    G --> C
    F -->|Yes| H[Switch traffic or ownership]
    H --> I[Monitor after cutover]
    I --> J{Stable?}
    J -->|No| K[Switch back if still safe]
    J -->|Yes| L[Drain and retire old resource]
    L --> M[Read back and verify cleanup]
~~~

These steps create an overlap period where both resources exist simultaneously. Overlap duration must be factored into cost and capacity planning. For stateful resources, define how data stays synchronized and when writes at the source pause to prevent data loss or divergence.

### Replacing Stateless Resources

Stateless workloads are usually easier to replace. You can provision a new instance group, deploy the same artifact, verify readiness, and shift traffic. Once the new group stabilizes, drain the old group.

Even without holding persistent business data, the old instance group may still hold active requests, connections, or running tasks. Allow them to finish within a defined timeout, or transfer tasks to a queue mechanism that can resume safely.

### Replacing Stateful Resources

Databases, volumes, and message brokers hold state that cannot be trivially recreated. The replacement workflow requires additional steps:

1. Check the latest backup and verify restore capability.
2. Create the target resource with appropriate capacity, version, and security policies.
3. Perform initial data sync; if the system still receives writes, use replication or an appropriate change-capture mechanism.
4. Verify record counts, checksums, or key business invariants.
5. Choose the cutover window, throttling or pausing writes during the transition if needed.
6. Switch connection strings, endpoints, or routes to the new resource.
7. Monitor errors, latency, and replication lag; retain the old source during the recovery window.
8. Retire the old source only after confirming applications, background jobs, and consumers have all switched over.

Do not assume you can roll back simply by reverting an endpoint if data has already been written to the new system in a format the old source does not understand. Clearly define replication direction, dual-write capabilities, conflict resolution, and the point of no return.

## 6. Compatible Data Changes

Database and message schemas often outlive a single application version. When old and new applications run together, both may read or write the same data. A breaking change can cause one version to fail even when artifacts and health checks appear normal.

The **Expand–Migrate–Contract** pattern breaks data changes into small steps:

- **Expand:** add new structures while old code still works, such as adding a nullable column or a new table.
- **Migrate:** update the application to read both old and new structures; backfill data; gradually shift writes and reads.
- **Contract:** only after confirming no version or consumer still uses the old structure, delete the old column, table, or field.

For example, a service stores delivery addresses in a single `address` field. The new version wants to split it into `street`, `city`, and `postal_code`. You can add the new fields, backfill from `address`, deploy code capable of reading both formats, and then switch write logic. Only once all versions and consumers have migrated do you delete the old field.

With message queues, new producers and old consumers may coexist. Message schemas should follow compatibility rules, consumers must safely ignore or handle unknown fields, and messages already sitting in the queue must be accounted for before dropping the old format.

## 7. Configuration, Drift, and Cross-Environment Consistency

Deployment configurations evolve over time. An engineer might manually adjust replicas or firewalls during an incident; if this change is not recorded in the canonical config source, the next deployment may overwrite it or produce inconsistent behavior across environments.

**Configuration drift** is the divergence between actual state and declared desired state. Drift can arise from manual edits, out-of-band tools, automation bugs, or unrecorded changes.

A drift management process should:

- Store canonical configuration in a version-controlled repository or management system.
- Run plan/diff before applying changes.
- Clearly define which emergency changes are permitted outside the pipeline.
- After emergency mitigation, update the canonical config source to reflect the approved state.
- Periodically detect drift and assess impact before reconciling.
- Separate configuration by environment while maintaining consistent structure and principles.

Do not automatically "fix" every drift without reading the diff. A live change might be an active incident mitigation; overwriting it immediately could disrupt the system. Reconciliation requires review and clear understanding of the create/update/replace/delete actions the tool plans to take.

## 8. Decommissioning Services and Reclaiming Resources Safely

Decommissioning is a production change carrying risks similar to provisioning or updating. Deleting a workload prematurely can cause data loss, break consumers, or leave clients calling non-existent endpoints.

### 8.1. Confirming Zero Remaining Dependencies

Before decommissioning, inventory:

- Clients, applications, and internal services calling the API.
- Scheduled jobs, workers, cron tasks, and background processes.
- Producers/consumers and subscriptions on message brokers.
- DNS records, routes, load balancers, and firewall rules.
- Databases, volumes, object storage, and backups.
- Secrets, certificates, service accounts, and roles.
- Dashboards, alerts, log pipelines, and on-call runbooks.

Zero traffic over a short window is insufficient to conclude a service has no remaining users. Monthly jobs, emergency flows, or external clients may generate requests infrequently. Combine logs, owners, and business calendars to verify.

### 8.2. Stopping New Work

The decommission sequence typically includes:

1. Announce the retirement date and confirm clients have migrated to replacement endpoints.
2. Stop routing new traffic or mark the endpoint as retiring.
3. Stop accepting new jobs and messages if supported by the system.
4. Drain in-flight requests, connections, and active tasks.
5. Wait for or process remaining queued messages, dead-letter queues, and upcoming scheduled runs.
6. Verify no active workloads remain and no data is still being written.

If compatibility must be maintained for a transition period, keep the old endpoint returning a redirect notice or an instructive error instead of removing it immediately.

### 8.3. Handling Data and Retention Obligations

Data should not be deleted alongside the workload if retention, auditing, or recovery requirements remain. Before deletion, determine:

- What data must be kept, for how long, and who has access.
- Which backups must be retained and whether restore has been tested.
- What data is allowed or required to be deleted by policy.
- Which secrets and encryption keys must be revoked or retained to decrypt archives.
- Which logs and release evidence must be kept for future investigations.

You can set a database to read-only, archive data, or isolate administrative permissions before tearing down runtime infrastructure. Backup deletion must also follow retention policies rather than ad-hoc deletion to save space.

### 8.4. Revoking Resources and Access Permissions

Once workloads have stopped and data is handled, revoke in dependency order:

- Remove unused routes, ingresses, load balancer targets, and DNS records.
- Delete workloads, autoscaling rules, tasks, and compute resources.
- Revoke service accounts, roles, tokens, certificates, and service-specific secrets.
- Delete network rules, security groups, and subnets only when no other workload uses them.
- Handle volumes, databases, and object storage according to data retention decisions.
- Delete unneeded dashboards, alerts, and log routing, or archive them if evidence must be preserved.
- Update the service catalog, IaC, and operational documentation.

Never delete shared resources simply because one service retired. Verify the owner and dependencies of each resource before revoking.

### 8.5. Post-Decommission Verification

After cleanup, inspect the actual state: endpoints have stopped receiving traffic, workloads are no longer running, access permissions are revoked, dedicated resources are deleted or archived per policy, and no dependencies still point to the old address.

If using IaC, remove resource definitions within the confirmed scope, inspect the plan to verify exactly what will be destroyed, and then apply. For stateful resources, use deletion protection or an explicit confirmation step to prevent accidental erasure. Close out with a decommission record capturing the reason, timestamp, owner, retained/deleted data, and verification results.

## 9. Automating the Lifecycle with CI/CD and IaC

CI/CD can orchestrate from provisioning to decommissioning, but pipelines must distinguish operations with different impacts. Building artifacts, updating configurations, replacing resources, and destroying resources should not be treated as the same class of action.

A reference pipeline:

| Phase | Purpose | Evidence to Store |
|---|---|---|
| Validate | Check manifests, IaC, policies, and dependencies | Lint/validation results |
| Plan | Preview create/update/replace/delete | Plan and diff |
| Approve | Confirm change scope per policy | Approving person/role |
| Apply | Create or update resources | Apply output, resource IDs |
| Deploy | Install artifact and configuration | Release ID, image digest |
| Verify | Health checks, smoke tests, business checks | Metrics, logs, test results |
| Promote | Expand traffic or complete cutover | Readback routing policy |
| Reconcile | Compare actual state with desired state | Drift report |
| Retire | Drain, archive, and revoke resources | List of retired resources |

### Idempotency and State Management

An idempotent operation can be rerun without producing unintended extra changes when the state is already correct. For example, a request to "ensure three replicas" should converge the system to three replicas rather than creating three additional replicas on every run.

With IaC, state stores the mapping between declarations and real resources. State must be kept in a suitable backend with access control, locking during concurrent writes, and backups. Never edit state manually without understanding the impact; corrupted state can cause tools to duplicate or accidentally delete resources.

Pipelines should retain plans, apply results, configuration commits, artifact digests, and release IDs. This allows operations teams to trace what state was requested and what state was actually created.

### Distinguishing Rollback and Decommission

Rollback returns the system to a prior operational state after a failed change. Decommission ends the lifecycle of a service or resource. The two operations have different purposes and preconditions.

Rollback typically requires preserving resources and data to restore service. Decommission may delete permissions, endpoints, and resources once zero dependencies are confirmed. If data has been erased or unrecoverable keys revoked, rollback may no longer be possible. Therefore, decommissioning pipelines require stricter checks on dependencies, data, and destroy scope than standard deployment pipelines.

## 10. Real-World Example: Lifecycle of a Notification Service

Suppose the platform team needs to build `notification-api` so internal applications can submit email and push notification requests.

**Provisioning:** the team defines the owner, API contract, SLOs, and dependencies. The pipeline provisions network rules, service identity, compute pool, secret references, logs/metrics, and an internal endpoint. The image is built once, tagged with a digest, and deployed to staging first.

**Promoting to production:** production configuration is supplied from a secret manager. Workloads start up, and readiness checks confirm connectivity to the required queue and database. Smoke tests send a test notification to a test sink. Once verified, the gateway opens traffic to authorized clients.

**Updating:** version `1.1.0` adds support for a new notification provider. The pipeline verifies dependencies, credential configs, and retry limits. Canary receives a small share of requests; per-release metrics show error rate and latency remain within thresholds. Traffic is gradually increased until the release completes.

**Replacing:** the team needs to migrate the message broker to a new cluster. The new cluster is provisioned, permissions and replication configured; the team checks consumer lag, message counts, and throughput. After the cutover window, producers switch to the new endpoint. Consumers finish processing in-flight messages on the old cluster; the old cluster is kept for a verification window before being retired.

**Decommissioning:** months later, the capability is consolidated into a shared messaging platform. The team inventories clients, migrates remaining clients, stops accepting new requests, drains the queue, archives required logs, and confirms zero active subscriptions. They then revoke endpoints, workloads, identities, and dedicated resources. The audit database is retained per retention policy. The decommission record is logged in the service catalog.

This example shows how a single service can go through multiple types of changes: provisioning workloads, updating artifacts, replacing stateful infrastructure, and finally decommissioning. Each state transition requires its own verification criteria and evidence.

## 11. Common Lifecycle Management Mistakes

- **Provisioning without dependencies:** workloads run but cannot reach databases, DNS, queues, or secret managers.
- **Configuration divergence across environments:** staging works fine while production fails due to mismatched endpoints, permissions, or feature flags.
- **Direct updates without inspecting diffs:** a minor edit causes tools to unexpectedly replace or delete resources.
- **Replacing stateful resources without synchronization:** target data is missing records or has unprocessed lag at cutover.
- **Opening traffic before readiness:** requests hit initializing instances and cause intermittent errors.
- **Not detecting configuration drift:** the next deployment overwrites a critical emergency fix.
- **Decommissioning workloads before migrating dependencies:** clients, jobs, or consumers continue calling the old endpoint.
- **Deleting data alongside the application:** loses recoverability or violates retention policies.
- **Revoking permissions too early:** drain, backup, or archive tasks cannot complete.
- **Not reading back after operations:** the pipeline reports success while resources still linger or routes have not changed as expected.

These mistakes commonly arise when teams only monitor deploy commands instead of managing target state, dependencies, and post-change evidence.

## 12. Checklists for Each Lifecycle Phase

### Provisioning

- [ ] Owner, purpose, service contract, and target environment are defined.
- [ ] Dependencies, networking, identity, and access permissions are specified.
- [ ] Artifact has an immutable release ID and digest.
- [ ] Configuration is decoupled from the artifact; secrets come from an appropriate manager.
- [ ] Logs, metrics, traces, dashboards, and alerts are ready.
- [ ] Readiness, liveness, and smoke tests pass before opening traffic.

### Updating

- [ ] Change is classified as artifact, config, data, network, or compute.
- [ ] Diff/plan has been reviewed to identify updated, replaced, or deleted resources.
- [ ] API, schema, message, and configuration compatibility are verified.
- [ ] Rollout strategy, stop thresholds, and rollback plan are in place.
- [ ] Per-release metrics are monitored and post-release verification completed.

### Replacing

- [ ] Old resource, new resource, and dependencies are clearly identified.
- [ ] New resource has been configured and tested independently.
- [ ] Data/state is synchronized and verified.
- [ ] Cutover, drain, and observation window plans are ready.
- [ ] Old resource is retired only after confirming the new system is stable.

### Decommissioning

- [ ] Owner and remaining dependent clients, jobs, consumers, and routes are verified.
- [ ] New traffic and work are stopped; in-flight requests/messages are drained.
- [ ] Data, backups, logs, and keys are handled per retention policy.
- [ ] Destroy plan contains only resources within the confirmed service scope.
- [ ] Identities, secrets, endpoints, and dedicated resources are revoked in order.
- [ ] Actual state has been read back and the decommission record archived.

## Conclusion

Managing deployments means managing the entire lifecycle of a service and its supporting resources. Provisioning starts from desired state and dependencies; updating requires classifying changes, previewing impact, and verifying each stage; replacing requires creating the new target, syncing data, cutting over, and only then retiring the old source; decommissioning requires migrating clients, handling data, revoking permissions, and verifying cleanup.

When CI/CD and IaC preserve desired state, plans, artifacts, apply outputs, and post-release evidence, operations teams can reproduce environments, control changes, and know precisely which resources exist, why they exist, and when they can be safely removed.
