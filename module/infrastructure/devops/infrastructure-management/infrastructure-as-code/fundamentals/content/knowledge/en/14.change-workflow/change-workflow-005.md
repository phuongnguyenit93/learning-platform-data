# Reading Impact Scope Before Approving a Change

An infrastructure change plan may list only a few resources to be updated, yet the actual impact can propagate across multiple applications, operational teams, or environments. Modifying a shared route table can disrupt multiple subnets; narrowing an IAM policy can prevent workloads from reading data; replacing a database can affect data integrity and service availability. Therefore, before approving an Infrastructure as Code (IaC) change, you need to understand both what the tool intends to change and which components depend on them.

In the **DEVOPS_IAC_FUNDAMENTALS** module, IaC describes desired infrastructure state and uses state, dependency relationships, and change plans to manage resource lifecycles. Reading impact scope helps reviewers accurately assess risk, identify stakeholders who need to participate, prepare mitigations, and approve only when the plan aligns with the change objective.

## What Is Impact Scope?

**Impact scope** is the set of resources, services, data, users, processes, and environments that may be affected by a change. This scope comprises three layers:

- **Direct impact:** resources that the plan expects to create, update, replace, or delete.
- **Indirect impact:** workloads, dependent resources, or users that may be affected due to changes at the foundation layer.
- **Impact outside state scope:** systems, other states, scripts, third-party services, or manual processes involved that are not fully represented in the current plan.

For instance, a plan may only update a security group. The direct impact is the security group; the indirect impact may be virtual machines, load balancers, or services using that security group; and the impact outside state scope may be an operations team relying on the current connectivity path. Reviewers need to evaluate all three layers.

A small number of lines in a diff does not equate to low risk. Conversely, a plan with many metadata or tag updates may have far less impact than deleting a single critical storage resource. Evaluate based on the role and consequences of the resources, not just the number of operations.

## Start from the Change Objective and Boundaries

Before reading the plan line by line, identify:

1. **Problem to solve:** bug fix, feature request, security, performance, cost, or architectural change?
2. **Desired outcome:** which state must differ after apply, and what must keep functioning?
3. **Environment and ownership scope:** development, staging, or production; which account, project, subscription, region, and workspace/state?
4. **Critical resources:** are data, shared networks, identities, encryption keys, DNS, backups, or shared platform components involved?
5. **Deployment conditions:** are there maintenance windows, dependencies from other teams, extra approvals, or change freeze constraints?

A clear objective helps reviewers spot when a plan goes beyond the request. If a ticket asks to add one object read permission for a workload, yet the plan replaces a role, updates a trust policy, and alters several network resources, an explanation is needed for why those changes are necessary.

## Reading a Terraform Plan

With Terraform, `terraform plan` compares configuration, state, and resource status read by providers to propose actions. A common review workflow:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

`terraform plan -out=tfplan` saves the plan so that exact plan can be reviewed and applied. `terraform show tfplan` displays the saved plan contents. Verify that the plan was generated from the exact repository revision, workspace, backend, provider versions, and inputs of the intended target environment.

Common symbols in text-based plans:

| Symbol | Action | Implications to Evaluate |
| --- | --- | --- |
| `+` | Create | New resource; check permissions, connectivity, cost, and side effects |
| `~` | Update in-place | Resource updated; check whether changed attributes cause disruption or alter behavior |
| `-` | Destroy | Resource deleted; check data, dependencies, and recoverability |
| `-/+` | Destroy then create | Resource replaced; evaluate downtime, data, and destroy/create ordering |
| `+/-` | Create then destroy | New resource created before deleting old when lifecycle permits; check parallel coexistence and name/IP/quota conflicts |
| `<=` | Read | Data source read; check if read data influences decisions or the plan |

Symbols and formatting can vary across Terraform versions and contexts. Read the specific action messages rather than relying on a symbol alone. An in-place update can still cause downtime if the API or service applies the configuration in a connection-disrupting way.

### Distinguishing Update and Replacement

Update in-place means the provider expects to modify an existing object. That does not guarantee the operation has zero user impact. For example, changing policies, routes, or database settings can alter connectivity or permissions immediately upon update.

Replacement means the tool must swap the object for another object. Common causes include attributes that cannot be updated in-place, identifier changes, or specific provider rules. Check which attribute the plan indicates forces replacement, when the old resource gets deleted, and whether data is retained.

`create_before_destroy` can help create the new object before deleting the old object in suitable cases. However, not every resource can coexist simultaneously: name collisions, quota limits, IP addresses, unique keys, or data conflicts may arise. This lifecycle also does not automatically guarantee safe traffic shifting or data synchronization.

### Paying Attention to Unknown Values in the Plan

A plan may display `(known after apply)` when a value is only determined during apply. Unknown values can affect dependent resources, policies, or application configuration. If a reviewer cannot accurately determine impact from the plan, trace the source of the value, add checks, or split the change into steps that can be evaluated more clearly.

Unknown values should not be treated as errors by default. Some values like a new resource ID only existing after creation are normal. What matters is identifying whether sensitive decisions or destructive actions depend on unknown data.

## Tracing the Dependency Graph and Cascading Impact

A plan shows Terraform's actions on managed objects in the current scope. To understand ordering and relationships among them, you can inspect the dependency graph:

```bash
terraform graph
```

The graph helps identify which resource depends on which and the expected execution order. However, it only reflects relationships Terraform knows from configuration and state. Logic inside scripts, local files, other states, external APIs, or operational conventions may not appear in the graph.

When reviewing, trace these questions:

- Is the modified resource used by multiple workloads or modules?
- Will any dependent resources be replaced, re-read, or updated alongside it?
- Are there hidden dependencies via scripts, files, DNS, IAM, secret managers, or external services?
- Are other states or teams consuming outputs from this resource?
- Is execution ordering sufficient to guarantee readiness, or are separate health checks/waiters required?
- If the operation fails midway, which resources could be left in an incomplete state?

For example, changing a shared network's CIDR or route can affect multiple workloads even though the plan only updates one or two resources. Changing a role can affect every workload using that role. Changing DNS can impact client caches and dependent services. Reviewers need to understand usage relationships, not just the dependency links rendered by the tool.

## Evaluating by Resource Type

### Networking and Connectivity

When changing VPCs, subnets, route tables, security groups, firewalls, load balancers, or DNS, check:

- Address ranges and potential CIDR overlaps.
- Ingress/egress flows before and after the change.
- Subnets, workloads, and services using those routes or security groups.
- Connectivity to databases, internal APIs, private endpoints, and on-premises systems.
- DNS records, TTLs, caching, and propagation times.
- Ability to maintain traffic during the change.

Deleting a single firewall rule can disrupt multiple services without deleting any servers. Therefore, identify affected business communication flows and test connectivity after the change.

### Identity and Access Management

When changing IAM roles, policies, service accounts, trust relationships, or runner permissions, evaluate:

- Which principals gain or lose permissions?
- Do new permissions exceed what is needed?
- Are workloads or pipelines currently using that role?
- Is there a risk of locking operations teams out of administrative or recovery permissions?
- Does the trust policy allow only the intended identities and execution sources?
- Have permissions propagated and can they be verified with an actual operation?

Reducing permissions can be a necessary security improvement, yet revoking permissions currently used by a workload can halt the service. Increasing permissions can lower operational friction while unintentionally expanding access scope. Both directions must be checked.

### Storage and Data

For buckets, volumes, databases, snapshots, backups, and encryption keys, check:

- Are there any destroy or replacement actions?
- Is data preserved, backed up, or migrated?
- Do encryption keys and key usage permissions change?
- Are retention, versioning, lifecycle, and deletion protection affected?
- Is a backup/restore test required before the change?
- Are RTO/RPO and recovery windows still met?

Do not approve deleting or replacing data-bearing resources solely because the plan shows no errors. Confirmation of backups, recoverability, and data ownership is required.

### Compute, Platforms, and Workloads

When changing virtual machines, autoscaling groups, clusters, node pools, or Kubernetes configurations, check:

- Instance/node counts before and after the change.
- Do resources have sufficient capacity to create new instances before deleting old ones?
- Can workloads be rescheduled and retain state?
- Are runtime, image, kernel, or API versions compatible?
- Are maintenance windows, node drains, rollouts, or rollbacks required?
- Will health checks and readiness probes detect failures after the change?

A capacity change can increase costs or hit quotas. A cluster version change can affect deprecated APIs and incompatible workloads. Both operations and application compatibility must be examined.

## Reviewing Impact Outside the Plan

Not all consequences are visible in Terraform. Certain aspects must be checked outside the plan:

- Provisioner scripts or CI scripts calling CLIs/APIs to change other systems.
- Files created, modified, or deleted on runners and servers.
- Services owned by other teams or external providers.
- Resources managed by other states or tools.
- Manual changes not yet reflected in state or code.
- Business impacts such as transaction disruption, user notifications, or operational schedule changes.

To inspect these scopes, reviewers may need to read source code diffs, scripts, pipelines, architecture documentation, outputs of other states, service diagrams, and information from owning teams. If evidence is insufficient to determine impact, explicitly note what remains unknown and require clarification before approval.

## Assessing Risk, Not Just Counting Resources

Change risk depends on incident probability and impact severity. It can be evaluated across these dimensions:

| Dimension | Question | Example High-Risk Signal |
| --- | --- | --- |
| Impact severity | If wrong, which services or data are affected? | Production, critical data, shared networking |
| Disruption likelihood | Does the change require restarts, replacements, or cutovers? | Destroy/create, route changes, endpoint swaps |
| Recoverability | Can it be rolled back or data restored? | No tested backups, irreversible operations |
| Permission scope | How broadly are permissions expanded or restricted? | Broad admin privileges, public access, trust policy changes |
| Uncertainty | Are there unknown values or out-of-scope dependencies? | Unverified cross-state outputs, hidden scripts |
| Observability | Will failures caused by the change be caught quickly? | Missing health checks, metrics, or logs |
| Cost impact | How do recurring or transition costs change? | Scaling up nodes, enabling expensive services, long-term storage |

A simple matrix can categorize risk into low, medium, or high levels. Classification rules must align with organizational policy; a single numerical score should not replace expert judgment for data, security, or production changes.

## Using Plan Data to Assist Review

Beyond text format, Terraform can export plans to JSON for automated checking tools or policy engines to analyze:

```bash
terraform show -json tfplan > tfplan.json
```

In JSON data, `resource_changes` describes changes by resource address; the `change.actions` field shows the type of planned action. The `before`, `after`, and `after_unknown` fields help compare before/after values and identify unknown values. `replace_paths` can show which attributes led to replacement in the corresponding plan structure.

Conceptual check logic example:

```text
Read plan JSON
For each resource change:
    Extract address and actions
    If actions contain delete or replacement:
        Flag for enhanced review
    If resource belongs to data or shared network group:
        Tag owner and dependencies needing verification
    If after_unknown affects critical attribute:
        Require clarification before approval
Generate impact report for reviewers
```

JSON plans can contain sensitive data, including values marked sensitive in display UI. Protect plan files and JSON plans as sensitive artifacts: restrict read access, avoid public uploads, never print sensitive content to logs, and delete per retention policy. Automated analysis tools only assist triage; they do not replace understanding architecture and business impact.

## Preparing Rollback and Recovery

Before approval, define how to handle failures caused by the change. Not every change can be rolled back by rerunning an older commit.

- For reversible configurations, identify the recovery code version and plan.
- For databases or data-bearing resources, verify backups, snapshots, restore tests, and authorized recovery personnel.
- For DNS or traffic changes, determine how to switch endpoints back and how long caches may remain valid.
- For IAM, ensure a safe administrative identity remains available to restore permissions.
- For replacements, determine whether the old resource remains alive during transition and conditions for deleting it.
- For irreversible operations, consider staged migrations, backups, and additional confirmations.

Rollback procedures also need testing or drills when risk is high. A recovery plan existing only on paper without proper permissions, data, or execution time is insufficient.

## Review and Approval Workflow

A review workflow can be organized into the following steps:

1. **Confirm objective:** match the change request against the code diff and target environment.
2. **Generate a traceable plan:** record commit, workspace, provider versions, inputs, and plan generation timestamp.
3. **Classify actions:** identify create, update, replace, destroy, data reads, and unknown values.
4. **Trace impact:** inspect dependency graphs, shared resources, other states, scripts, and external services.
5. **Assess risk:** examine security, data, availability, cost, quotas, and recoverability.
6. **Identify reviewers:** invite owners of networking, identity, data, or applications when their resources are affected.
7. **Set deployment conditions:** select maintenance windows, canary, staged rollouts, backups, health checks, or extra approvals.
8. **Approve the exact artifact:** ensure the applied plan is the reviewed plan; if code, state, or inputs change, generate and review a new plan.
9. **Monitor after apply:** verify resource status, metrics, logs, connectivity, and business metrics.
10. **Store evidence:** retain plans, approvals, commits, apply results, and post-deployment checks per policy.

```mermaid
flowchart TD
    A[Pull request and change request] --> B[Validate and generate Terraform plan]
    B --> C[Classify create/update/replace/destroy]
    C --> D[Trace dependencies and out-of-scope resources]
    D --> E[Assess security, data, availability, and cost]
    E --> F{Sufficient evidence and controls?}
    F -- Not yet --> G[Request fixes or additional review]
    G --> B
    F -- Sufficient --> H[Approve specific plan]
    H --> I[Apply saved plan]
    I --> J[Health checks and monitoring]
    J --> K{Result passes?}
    K -- No --> L[Rollback or recover per runbook]
    K -- Yes --> M[Save evidence and close change]
```

### Approval Must Bind to the Exact Plan

Approving a pull request does not automatically mean approving every plan that might be generated later. A plan can change when state, input variables, providers, workspaces, or source code change. For production workflows, bind approval to a specific plan artifact and apply that exact reviewed artifact.

If the plan is no longer valid or Terraform refuses to apply the saved plan because state changed, generate a new plan and review again. Do not ignore stale plan warnings or run a fresh apply solely because the pull request was previously approved.

## Pre-Approval Checklist

| Question | Required Evidence |
| --- | --- |
| Does the plan target the right environment and state? | Workspace, backend, account/project, region, and commit |
| Are create/update/replace/destroy actions understood? | Saved plan and explanations for every critical change |
| Does it affect shared resources? | Dependency graph, service map, and owner confirmation |
| Are there hidden or out-of-state dependencies? | Review of scripts, files, other states, APIs, and pipelines |
| Are permissions, public access, or encryption changed? | Policy diff, identities, and security checks |
| Is there data needing protection or migration? | Backups, snapshots, retention, and restore plan |
| Could service disruption occur? | Maintenance window, rollout, health checks, and notifications |
| Are there critical unknown values? | Data source and post-apply verification method |
| Can it recover upon failure? | Runbook, recovery permissions, tested backups |
| Have accountable owners reviewed? | Approvals and sign-off from relevant owners |
| Does the applied plan match the approved plan? | Plan artifact, commit, and state status |

If a critical question remains unanswered, reviewers should request more evidence or narrow the change scope. Conditional approvals must clearly specify conditions, verifiers, and verification timing.

## Example: Changing a Shared Route Table

Suppose a pull request removes a route to a partner network from a route table used by multiple production subnets. The Terraform plan only shows one update operation for the route table. Counting resources alone makes the change appear small.

Impact scope review must determine:

- Which subnets are attached to that route table?
- Which applications in those subnets need to connect to the partner network?
- Do any batch jobs, backups, monitoring, or administrative connections use this route?
- Is the route declared in another state or additionally managed by scripts?
- Will deleting the route immediately break connectivity, or is there a redundant path?
- Can this be tested in staging or a representative subnet first?
- If an error occurs, can the old route be restored quickly and accurately?

If the route is only used by a decommissioned application, the team can proceed after confirming with the owner and monitoring. If multiple services still use it, coordinate with relevant teams, use a change window, and verify connectivity after apply. The same plan carries different impact scope and risk levels depending on the actual architecture.

## Common Mistakes

- **Looking only at the count of changed resources.** One shared resource can affect dozens of services.
- **Assuming in-place updates are non-disruptive.** APIs may restart, reset connections, or apply policies immediately.
- **Overlooking replacement and destroy.** Understand the attribute triggering replacement, destroy/create order, and data impact.
- **Reading only the plan without reading code diffs.** Plan shows intended actions; diffs help explain intent and root causes.
- **Ignoring unknown values.** Unresolved values can prevent reviewers from fully assessing part of the impact.
- **Assuming the dependency graph captures all relationships.** Scripts, files, other states, and external services may be omitted.
- **Approving a pull request instead of a specific plan.** A new plan may differ after state or inputs change.
- **Lacking a realistic recovery plan.** Untested backups or missing restore permissions do not constitute a reliable recovery plan.
- **Ignoring costs and quotas.** Creating extra resources or enabling new features can alter recurring costs.
- **Skipping post-apply monitoring.** Apply succeeding does not guarantee applications and business flows behave normally.

## Self-Check Exercise

A production plan has three changes: updating a shared IAM role's policy, replacing an instance running an internal service, and deleting an old ingress rule. List the evidence needed before approval:

1. Which workloads and pipelines use the IAM role? Which permissions are added or removed?
2. Why must the instance undergo replacement? What local data or configuration must be preserved?
3. Does the deleted ingress rule still serve any active traffic flows?
4. Are there dependencies or out-of-state resources that need verification?
5. Can phased deployment, health checks, or a maintenance window be used?
6. If any of these changes cause an error, how will rollback or recovery be executed?
7. Who needs to review, and which plan artifact must approval bind to?

A good reviewer does more than confirm a plan is syntactically valid. They must understand which components the change affects, how severe the impact is, what evidence supports the decision, and how to detect and recover when outcomes deviate from expectations. Reading impact scope before approval keeps IaC changes controlled, reduces cascading outages, and maintains consistent infrastructure operations.
