# Blast Radius and Phased Change Rollout

An IaC change can impact more resources and services than what appears in a single pull request. Modifying a shared network module can affect multiple VPCs, workloads, and operations teams. Changing an IAM role can disrupt multiple applications sharing the same identity. Updating a database module can affect data, connections, and maintenance schedules across multiple environments.

Before deploying, teams must determine the **blast radius** and divide the change into controllable waves. A well-structured change wave has a clear scope, understood dependencies, owner agreement, success criteria, and stop conditions. If the first wave reveals an issue, teams can halt before the failure spreads to the rest of the system.

This article explains how to analyze blast radius, sequence changes, split rollouts into canary and waves, coordinate across teams, control concurrent changes, and prepare rollbacks or forward-fixes.

## 1. Impact Scope and Blast Radius

Blast radius is the scope of resources, services, users, and teams that can be affected if a change fails. This scope is not limited to directly modified resources. It also includes dependent components, shared consumers, network flows, identities, data, and related operational workflows.

For example, a pull request that only edits a security group module can affect:

- All workloads using that security group.
- Load balancers or databases relying on the modified rules.
- Environments sharing the same module version.
- Application teams responsible for connectivity testing.
- Security teams approving ingress or egress changes.
- End users if connectivity is disrupted.

Therefore, scope cannot be measured solely by diff line count or the number of resources in a plan. Relationships between resources and services must be understood.

### Dimensions to Consider

| Impact Dimension | Questions to Answer | Examples |
|---|---|---|
| Resources | Which resources are created, modified, replaced, or deleted? | Subnet, IAM role, database |
| Dependencies | Which components depend on this resource to function? | API depends on database |
| Environments | Does the change apply to dev, staging, or production? | Module shared across three environments |
| Users | Who could be affected? | Customers, internal teams |
| Data | Could data be lost, altered, or exposed? | Database, bucket, secret |
| Security | Are permissions or network boundaries changing? | IAM policy, firewall |
| Operations | Are alerts, backups, runbooks, or on-call procedures affected? | Changing monitoring endpoint |
| Organization | Which teams need to review or coordinate? | Platform, App, Security, Data |

A change may involve a small number of resources yet have a large blast radius. For instance, modifying an IAM policy attached to a shared role can affect dozens of workloads.

## 2. Identifying Directly and Indirectly Affected Resources

Start by reading the plan and identifying the exact actions Terraform expects to perform.

Common action categories:

- Create: create a new resource.
- Update in-place: modify an existing resource in place.
- Replace: destroy and recreate a resource per the provider lifecycle.
- Destroy: delete a resource.
- Read: read data or data sources.
- Import: bind an existing resource to state.

Pay close attention to replace and destroy operations, though update in-place can also cause major impact if it modifies routes, policies, listeners, or database configurations.

For example, a change that merely updates a route table in-place can break routing to multiple subnets. An IAM policy change might not replace any resource yet alters permissions for numerous principals.

### Reading the Plan by Action Category

Before approving, classify resources in the plan:

| Category | What to Verify |
|---|---|
| New resources | Created in the right account, region, network, and owner? |
| Updated resources | Which attributes change and which consumers depend on them? |
| Replaced resources | Is there downtime, IP loss, connection drop, or identity change? |
| Destroyed resources | Are there active data, dependencies, or consumers? |
| Data sources | Reading the right resource and environment? |
| Imports | Correct resource ID, state, and ownership? |

Do not read only the summary. Inspect attribute diffs for critical resources and cross-reference them with the dependency graph.

## 3. Building Dependency Graphs and Change Graphs

A dependency graph describes relationships between components. A change graph adds information about which components are impacted by a specific change.

Example of an application:

~~~mermaid
flowchart TD
    DNS["DNS zone / record"] --> LB["Load balancer"]
    LB --> APP["Application"]
    APP --> DB["Database"]
    APP --> CACHE["Cache"]
    APP --> SECRET["Secret manager"]
    APP --> QUEUE["Message queue"]
    NET["VPC / Subnets / Routes"] --> LB
    NET --> APP
    NET --> DB
    IAM["Runtime IAM role"] --> APP
    IAM --> SECRET
    OBS["Logging / Metrics"] --> APP
~~~

If the VPC or route table changes, the scope may include the load balancer, app, database, and internal services. If the runtime IAM role changes, the scope includes the application and the APIs that role is allowed to call.

### Data Sources for Building Graphs

You can combine:

- Terraform resource references and module inputs/outputs.
- State list and state show.
- Secured plan JSON or plan summaries.
- Cloud resource graphs and APIs.
- Network flows, route tables, and security policies.
- IAM trust relationships and policy attachments.
- Service catalogs, ownership registries, and architecture docs.
- Monitoring dependencies and alert routing.

`terraform graph` can help visualize dependencies within the configuration:

~~~bash
terraform graph
~~~

The output can be piped to a Graphviz visualization tool if appropriately installed in the environment. Terraform's graph shows configuration dependencies and does not automatically replace a complete operational relationship diagram. Relationships created by DNS, permissions, external systems, or organizational processes must be supplemented.

## 4. Identifying Affected Owners and Consumers

A shared resource may have an owner managing its lifecycle and multiple consumers depending on it. Before making changes, identify both groups.

| Role | Responsibility |
|---|---|
| Resource owner | Maintain configuration, security, and resource lifecycle |
| Service owner | Confirm impact on service functionality |
| Consumer team | Test compatibility and workload readiness |
| Platform/IaC team | Coordinate modules, state, plans, and rollouts |
| Security owner | Review IAM, network boundaries, and policies |
| Operations/SRE | Confirm monitoring, runbooks, and recoverability |
| Change approver | Confirm risk and deployment conditions |

For instance, the Platform team owns the VPC module while application teams are consumers. Platform is responsible for the module and foundational infrastructure; each application team must confirm routing, DNS, and connectivity for their workloads.

Do not assume a single pull request approval can represent all consumers. Changes with a wide blast radius require reviews from the owners of impacted services.

## 5. Risk Assessment Before Phasing

Risk assessment helps determine rollout size and sequence. A simple model can consider:

- Severity if the change fails.
- Number and criticality of consumers.
- Ability to detect failures.
- Ability to roll back or recover.
- Novelty of the module, provider, or deployment pattern.
- Extent of permission, network, and data changes.
- Degree of dependency on external services.

A qualitative matrix can be used:

| Risk | Blast Radius | Recoverability | Rollout Approach |
|---|---|---|---|
| Low | One non-critical workload | Easy | One small batch |
| Medium | One service or one environment | Clear rollback possible | Canary then expand |
| High | Multiple services or shared infrastructure | Difficult or requires coordination | Multiple waves, approvals, and soak time |
| Very High | Critical production, data, or security boundaries | Hard to reverse | Dedicated pilot, change window, senior owner, and detailed recovery plan |

This is a reference framework. Organizations must tailor it according to service tiers, SLAs, RTO/RPO, and change management workflows.

### Indicators Requiring Smaller Waves

- Replace or destroy operations are present.
- Changes to IAM, encryption, network boundaries, or shared DNS.
- Multiple consumer teams have not yet confirmed.
- Irreproducible data or state is involved.
- Rollback has not been tested.
- Module or provider recently underwent major changes.
- Automated tests for critical behavior are missing.

## 6. Splitting Changes Along Logical Boundaries

A change wave should be small enough to understand and large enough to produce a meaningful outcome. Changes can be split along several boundaries:

### By Environment

The common sequence is development, staging, then production. Each environment provides evidence before expanding.

### By Workload or Domain

Split by application, resource group, or business domain. This is useful when multiple services share a platform but have different release schedules.

### By Region or Cluster

For multi-region or multi-cluster systems, deploying one region/cluster at a time isolates failures to one part of the system.

### By Infrastructure Layer

Split by network, identity, compute, data, and observability. This works well when dependencies between layers are clear and each layer can be verified.

### By Risk Class

Separate easily reversible changes from changes that can cause data loss or resource replacement. Do not bundle destructive database changes with minor tag updates in a single apply simply because they reside in the same module.

| Split Boundary | When Appropriate | What to Watch Out For |
|---|---|---|
| Environment | Environments have separate configs and approvals | Do not share state between dev and prod |
| Workload/domain | Consumers have separate owners | Track shared dependencies |
| Region/cluster | System distributed across regions | Check failover and traffic routing |
| Layer | Network, IAM, compute changes are distinct | May require multiple deployments following dependencies |
| Risk class | Changes have different impact levels | Keep related changes under the same change record when needed |

Do not split a change in a way that breaks required atomicity. If two resources must change together for the system to function, deploy them in one wave or use a compatible transitional mechanism.

## 7. Designing Canary and Wave-Based Rollouts

A canary deploys a change to a small representative scope before expanding. Waves are subsequent deployment groups following a defined sequence.

Example with a shared module:

- Canary: a test environment or a low-risk workload.
- Wave 1: a staging group with representative consumers.
- Wave 2: a subset of production with a limited blast radius.
- Wave 3: remaining production workloads.

~~~mermaid
flowchart TD
    PREP["Pre-deployment review, plan, and tests"] --> CANARY["Canary: one workload / environment"]
    CANARY --> CHECK1{"Health, error rate, and policy pass?"}
    CHECK1 -- "No" --> STOP["Halt rollout, investigate, and recover"]
    CHECK1 -- "Yes" --> W1["Wave 1: small consumer group"]
    W1 --> CHECK2{"Wave 1 criteria met?"}
    CHECK2 -- "No" --> STOP
    CHECK2 -- "Yes" --> W2["Wave 2: next production scope"]
    W2 --> CHECK3{"Wave 2 criteria met?"}
    CHECK3 -- "No" --> STOP
    CHECK3 -- "Yes" --> ALL["Expand to remaining scope"]
    ALL --> VERIFY["Final verification and close change"]
~~~

### Selecting a Representative Canary

The canary should have representative enough dependencies and traffic to surface issues, while keeping the blast radius small enough to manage. An overly simple canary may miss failures that only appear in complex workloads. An overly large canary defeats the purpose of limiting scope.

### Defining Soak Time

After each wave, allow a monitoring period to catch delayed failures. Soak time depends on the service type and how failures manifest. Route changes may require inspecting traffic and flow logs; database changes may require monitoring connections, latency, and replication; IAM changes may require observing denied requests in live flows.

Do not open the next wave merely because apply finished successfully. Wait for required metrics and tests to pass.

## 8. Setting Continue, Stop, and Rollback Criteria

Each wave needs predefined go/no-go conditions.

Example:

| Check Group | Continue Condition | Stop Condition |
|---|---|---|
| Availability | Health checks meet threshold | Unhealthy targets or unreachable endpoints |
| Error rate | No increase beyond defined threshold | Significant spike in 5xx errors |
| Latency | Within SLO or change threshold | Latency exceeds threshold |
| Security | No unexpected permissions or exposure detected | Public access or abnormal privileges |
| Data | No signs of data loss or corruption | Replication lag, corruption, or write failures |
| Operations | Alerts, logs, and dashboards functioning | Unable to observe post-change state |

Specific thresholds should come from SLOs, baselines, and service policies. Do not use arbitrary identical numbers for every system.

### Halting the Rollout

When a stop condition is violated:

1. Do not start the next wave.
2. Preserve plans, apply logs, and evidence.
3. Identify the scope that has already changed.
4. Notify owners and the incident/change coordinator.
5. Decide between rollback, forward-fix, or containment.
6. Resume only after a new assessment and appropriate approval.

Halting a rollout does not necessarily mean immediate rollback. It may be necessary to hold the current state to prevent data loss or spreading the error, then choose a safe recovery approach.

## 9. Maintaining Compatibility Across Waves

Some changes must be rolled out in sequence so old and new versions operate concurrently during transition.

Example of changing a database endpoint or secret path:

1. Create the new endpoint or secret.
2. Grant workloads permission to use the new endpoint.
3. Update a canary to read from the new endpoint.
4. Verify connectivity and behavior.
5. Expand to remaining consumers.
6. Monitor until no consumers use the old endpoint.
7. Only then remove the old endpoint or permissions.

This is the expand-and-contract pattern. The expand phase adds the new component while preserving compatibility; the contract phase removes the old component after consumers have migrated.

Do not immediately delete the old resource in the same wave that creates the new one if consumers have not yet switched over. For database schemas, backward compatibility and a separate migration plan must be considered.

## 10. Managing State and Concurrency Across Waves

Splitting into waves does not mean pipelines can write to the same state concurrently. Terraform state is a critical management boundary; concurrent writes can cause lock conflicts or unpredictable states.

Principles:

- Only one apply stream per state at a time.
- Use supported backend locking.
- Limit concurrency by backend key/workspace.
- Do not run plan/apply from two independent pipelines on the same state without coordination.
- Generate a new plan if state or inputs change after a plan was created.
- Do not reuse an old plan after an incompatible state change.
- Separate state by ownership and lifecycle, not merely to speed up pipelines.

If two waves affect two independent states, they can run in parallel after verifying dependencies. If they modify the same resource or depend on a shared state, they must be serialized.

Example coordination diagram:

~~~mermaid
flowchart TD
    A["Wave A: network state"] --> LOCKA["Lock network state"]
    B["Wave B: application state"] --> CHECK{"Depends on network?"}
    LOCKA --> APPLYA["Apply network"]
    APPLYA --> UNLOCKA["Complete and unlock"]
    UNLOCKA --> CHECK
    CHECK -- "Yes" --> PLANB["Generate new plan for application"]
    CHECK -- "No" --> PARALLEL["Allow parallel run if independent"]
    PLANB --> APPLYB["Apply application"]
~~~

Concurrency control in CI/CD should be configured per state key or environment. Using a single global concurrency group for the entire repository slows down independent changes; having no controls risks collisions.

## 11. Splitting Plans and Applies by Scope

A consolidated plan can include many resources and change types. When the blast radius is large, consider splitting root configurations or pipelines along ownership boundaries for independent review and deployment.

Do not split state solely because a plan is long. State splitting must be based on lifecycle, ownership, dependencies, and operability. Splitting improperly can create complex cross-state dependencies or lose the ability to manage resource relationships.

Before splitting plans, check:

- Which resources must change together?
- Are there strict ordering dependencies?
- Are there outputs or remote state references between roots?
- Who owns each state?
- Are there shared resources needing a single owner?
- If one part fails, can the remaining parts operate safely?

Each plan scope needs an explicit commit, variables, backend, workspace, and approval. Evidence from one plan must not be used to approve a different scope.

## 12. Coordinating Change Reviews and Approvals

Reviews must reflect blast radius, not just code style.

Pull requests may require different types of reviews:

| Change | Appropriate Reviewers |
|---|---|
| Shared module | Module owner and representative consumers |
| Network route/firewall | Network owner and security |
| IAM role/policy | IAM/security owner and service owner |
| Database/storage | Data owner and application owner |
| Backend/state layout | IaC/platform owner |
| Monitoring/alerting | Operations/SRE |
| Production wave | Change approver or release manager |

An approval must confirm:

- Resource scope and consumers have been identified.
- The plan matches the pull request content.
- Risks and impacts have been described.
- Tests and go/no-go criteria are ready.
- Owners of dependent components have been notified.
- Stop and recovery plans are executable.
- Deployment timing aligns with the change window.

Approval must not be a rubber-stamp checkbox. Approvers need enough information to evaluate the specific actions in the plan.

## 13. Managing Emergency Changes and Exceptions

During an incident, changes may be needed faster than the standard process allows. A break-glass workflow requires:

- Trigger conditions.
- Authorized personnel.
- Special identity and expiration.
- Audit logging.
- Approvers or notified parties.
- How out-of-band IaC changes are recorded.
- Deadline to update code or revert.

Once the service is stabilized, every emergency change must be reconciled with IaC. If the change is retained, update the code via pull request and review. If it is only a temporary workaround, record the owner and expiration date and schedule its removal.

Exceptions must not exist indefinitely. Document the resource, attribute, environment, reason, compensating controls, owner, and review date.

## 14. Preparing Rollback and Forward-Fix per Wave

Each wave needs to know how to proceed if tests fail.

Rollback may be appropriate when the previous version is compatible with current state and data. Forward-fix is appropriate when the change created a new state that cannot be safely reversed or when fixing in place carries less risk.

Before rollout, document:

- Which resources might be replaced or destroyed.
- Whether data or schema migrations are involved.
- Backup/restore points.
- How to restore endpoints, routes, and permissions.
- Previous module version and commit.
- Rollback trigger conditions.
- Decision-maker and executor.
- Tests to run after recovery.

With IaC, do not simply check out an old commit and apply. Generate a new plan from the current state, read every operation, and verify impact. State may have changed after the previous wave.

If one wave fails, do not automatically roll back all previously succeeded waves. Evaluate dependencies and compatibility; it may suffice to halt un-deployed waves and forward-fix the affected scope.

## 15. Example: Phased Rollout of a Shared Network Module Change

Suppose a network module is updated to change egress rules. The module is used by multiple environments and multiple workloads.

### Step 1: Scope Analysis

List:

- Root configurations using the module.
- Impacted VPCs/subnets/security groups.
- Workloads connecting to databases, APIs, and external services.
- DNS, proxy, or NAT dependencies.
- Owners of each workload.
- Traffic flows to allow and deny.

### Step 2: Prepare Tests

Create a test matrix:

| Test | Expected Result |
|---|---|
| App to database over authorized port | Allow |
| App to secret endpoint | Allow |
| App to unauthorized destination | Deny |
| DNS lookup for dependencies | Success |
| App health endpoint | Success |
| Flow logs show no unexpected denied traffic | None |

### Step 3: Rollout

- Canary on a test workload.
- Wave 1 on staging.
- Wave 2 on one low-risk production workload.
- Wave 3 on remaining production workloads per owner approval.

After each wave, monitor error rates, connection failures, latency, flow logs, and alerts.

### Step 4: Stop Conditions

Stop if any of the following occur:

- App cannot connect to the database.
- DNS or external dependencies fail.
- Denied traffic spikes abnormally.
- Health checks or SLOs breach thresholds.
- An un-inventoried workload is affected.

### Step 5: Close the Change

Once all waves pass, archive plan/apply evidence, update the module version, notify owners, and close the change record.

## 16. Monitoring and Communication During Rollout

Communication must happen before, during, and after each wave.

Before rollout:

- Announce scope, timing, and affected services.
- Share go/no-go criteria.
- Confirm owners and on-call responders.
- Explicitly note actions that may cause downtime.
- Ensure dashboards and incident channels are active.

During rollout:

- Record start and end timestamps for each wave.
- Monitor metrics and test results.
- Update go/no-go status.
- Report immediately if a stop condition triggers.
- Do not start the next wave before reaching a conclusion.

After rollout:

- Confirm consumers are operating normally.
- Announce results and known issues.
- Update documentation, inventory, and dependency maps.
- Archive evidence and remaining action items.

A change record should link the pull request, plan, pipeline run, approvals, test artifacts, and incident records if any.

## 17. Common Mistakes in Phased Change Rollouts

| Mistake | Consequence | Improvement |
|---|---|---|
| Measuring blast radius by lines of code | Missing indirect consumers and dependencies | Use dependency graphs and ownership inventories |
| Bundling unrelated changes | Hard to isolate root cause on failure | Split by lifecycle and risk boundaries |
| Canary too small and unrepresentative | Fails to catch bugs in real workloads | Pick a canary with representative dependencies and traffic |
| Opening next wave immediately after apply | Missing delayed or propagation errors | Enforce soak time and health criteria |
| No stop conditions | Rollout continues despite failure signals | Define go/no-go criteria before the change |
| Multiple pipelines writing same state | Lock conflicts or state races | Apply per-state concurrency control |
| Splitting state just to run faster | Complex cross-state dependencies | Split by ownership and lifecycle |
| Not notifying consumers | App teams discover changes too late | Review and notify relevant owners |
| Rolling back without checking new state | Risk of unintended replace or destroy | Generate and review a new plan from current state |
| Not recording emergency changes | Drift and lack of audit trail | Break-glass records and follow-up PRs |
| No post-rollout monitoring | Issues surface only under real load | Soak periods, metrics, and synthetic tests |
| Not saving evidence per wave | Hard to trace deployed scope | Tie wave IDs to plans, runs, and test artifacts |

## Pre-Rollout Checklist for Phased Changes

- [ ] Directly and indirectly affected resources identified.
- [ ] Dependency graph and change graph built.
- [ ] Owners, consumers, and required review groups identified.
- [ ] Impacts on environments, users, data, security, and operations assessed.
- [ ] Create, update, replace, destroy, and import actions classified.
- [ ] Split boundary chosen by environment, workload, region, layer, or risk.
- [ ] Canary is representative and has a small blast radius.
- [ ] Each wave has tests, soak time, and go/no-go criteria.
- [ ] Stop conditions and authority to halt rollout defined.
- [ ] Pipeline enforces concurrency control per state/backend.
- [ ] Dependent changes deployed in a compatible sequence.
- [ ] Consumers and operators notified.
- [ ] Approvals match exact scope and risk.
- [ ] Rollback or forward-fix evaluated against current state.
- [ ] Backups and recovery plan prepared for sensitive data.
- [ ] Plans, apply logs, and test evidence linked to each wave.
- [ ] Rollout expands only when the previous wave meets criteria.

Blast radius must be understood before choosing a deployment strategy. Dependency graphs and ownership reveal who and what may be affected; risk assessment determines batch sizes; canaries and waves contain consequences; concurrency control and stop conditions keep the rollout under control. When each wave has clear evidence, owners, and recovery plans, teams can deploy IaC changes across shared infrastructure in a coordinated and predictable manner.
