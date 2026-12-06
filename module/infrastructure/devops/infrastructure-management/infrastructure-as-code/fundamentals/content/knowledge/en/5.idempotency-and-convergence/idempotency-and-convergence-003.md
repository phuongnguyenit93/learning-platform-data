# Convergence from Actual State to Desired State

Infrastructure as Code (IaC) allows teams to describe the required infrastructure state and use tools to provision or adjust resources accordingly. However, infrastructure does not remain static after a deployment completes. Operators may modify resources directly, a service may scale its own replica count, a deployment may fail midway, or the platform may alter certain values over time.

Consequently, infrastructure management requires a mechanism to bring the system back to the agreed-upon state. This process is called **convergence**: observing the current state, identifying differences from the desired state, applying appropriate adjustments, and verifying the outcome. When well designed, repeated iterations reduce discrepancies and drive the system to a stable state.

## 1. Desired State and Actual State

To understand convergence, first distinguish between these two states.

**Desired state** is the configuration the team has decided the system must have. It is typically expressed in IaC code, input variables, policies, and deployment parameters. For example, a web service should have three replicas, reside in a private network, accept HTTPS traffic only from the load balancer, and run a specified image version.

**Actual state** is what currently exists on the platform at the time of observation. The system might be running two replicas because a server failed, a network rule might have been modified directly, or a VM might be using a different image than declared.

The two states can diverge for many reasons:

- An operator modifies resources through a management console or CLI.
- Another pipeline alters the same resources.
- Resources are deleted, fail, or are created outside the IaC workflow.
- An apply operation stops midway.
- A service automatically scales resources up or down.
- A code change has been committed but not yet deployed.
- The platform generates dynamic values such as dynamic IPs, statuses, or metadata.

The goal of convergence is to reconcile meaningful differences so the actual state approaches the desired state. Not every observable value must match the configuration file byte-for-byte: some attributes are platform-generated, dynamic, or intentionally delegated to another system to manage.

## 2. Where Does IaC Tool State Fit in the Model?

Beyond desired state and actual state, many IaC tools maintain their own **state**. State is data used by the tool to track the resources it manages, map logical addresses in code to platform identifiers, and store attributes needed for subsequent planning runs.

These three concepts serve distinct roles:

| Concept | Meaning | Question Answered |
|---|---|---|
| Desired state | Configuration and outcome requested by the team | What do we want the system to have? |
| Actual state | Resources and attributes currently existing on the platform | What does the system currently have? |
| IaC state | Information recorded by the tool about managed resources | Which objects is the tool tracking? |

State is not a complete, instantaneously updated mirror of the platform. It can become stale if resources are modified outside the tool. During planning, the tool may query providers to refresh observed information before comparing against the configuration. How and to what extent refreshes happen depends on the tool, provider, and chosen options.

For example:

- IaC code declares three servers.
- State records three servers and their corresponding IDs.
- In the cloud, one server was manually deleted.

Looking only at code and state, the team might assume all three servers still exist. When observing actual state, the tool discovers one server is missing and can propose recreating it. If state is lost or mislinked, the tool may also fail to recognize which existing resource belongs to which configuration block. In such cases, state must be restored or synchronized through supported mechanisms rather than blindly running new creations.

## 3. Convergence as a Feedback Loop

Convergence can be modeled as a control loop. The tool or operator observes the system, compares it against the target, decides on an action, executes it, and observes again.

~~~mermaid
flowchart TD
    A["Declare desired state"] --> B["Observe actual state"]
    B --> C["Compare and detect drift"]
    C --> D{"Differences to handle?"}
    D -- "No" --> E["Confirm stable state"]
    E --> B
    D -- "Yes" --> F["Compute remediation plan"]
    F --> G["Review risk and scope"]
    G --> H["Execute changes"]
    H --> I["Verify outcome"]
    I --> B
~~~

The loop can be understood as six steps:

1. **Declare the goal:** specify desired counts, attributes, relationships, and policies.
2. **Observe:** gather information from the platform and the tool's managed state.
3. **Compare:** identify what is compliant, missing, extra, or misconfigured.
4. **Plan:** decide which resources to create, update, replace, or delete.
5. **Execute:** apply changes within permitted privileges and processes.
6. **Verify:** re-observe to confirm whether the system reached the target or still has discrepancies.

A single successful apply does not prove the system has converged. A provider may report resource creation succeeded while the application is not yet ready; a dependency might not be operational yet; or another system might immediately overwrite the updated attribute. Verification should happen at a level appropriate to the goal, from resource attributes to health checks and operational signals.

## 4. Differences Between Convergence and Idempotence

These two concepts are closely related but distinct.

**Idempotence** describes the behavior of an operation: executing an operation multiple times under the same conditions produces the same result as executing it once. For instance, an operation that ensures a network rule exists with a specified configuration will not create duplicate rules on each run.

**Convergence** describes the process by which a system progresses toward the desired state. The tool observes drift, adjusts, and repeats until reaching a stable condition or stopping due to a limit or error.

An idempotent operation makes a convergence loop safer, but does not by itself guarantee convergence. If another team continually modifies the same attribute in the opposite direction, the system may oscillate. If an operation cannot complete due to missing permissions or quota exhaustion, the loop will not reach the goal. Conversely, a workflow can converge over several steps even if individual steps are not strictly idempotent, provided state, side effects, and recovery are controlled.

Example of a non-idempotent operation:

~~~text
On each run:
    create another new firewall rule
~~~

Running five times may result in five duplicate rules.

Example of an operation aiming for idempotence:

~~~text
On each run:
    find rule with the desired identifier
    if missing, create it
    if present with wrong config, update it
    if already compliant, make no change
~~~

When the second operation is executed multiple times under the same conditions, the result remains a single properly configured rule.

## 5. Steady State and Convergence Point

A system can be considered converged when attributes within the managed scope match the desired state according to defined comparison rules and no further corrective actions are needed.

In practice, not all attributes must match byte-for-byte. Some values are normalized or dynamically generated, such as creation timestamps, cloud-assigned IDs, time-varying health statuses, or replica counts controlled by an autoscaler.

Therefore, the team must determine:

- Which attributes have IaC as their source of truth?
- Which attributes are observe-only and must not be overwritten?
- Which values are allowed to vary within a range or policy?
- What conditions count as a compliant state?
- Should verification occur at the resource, service, or full-application level?

For example, a desired configuration specifies three application servers. If an autoscaler is authorized to manage instance count based on load, temporarily having four instances can be valid under scaling policy. If IaC simultaneously forces the count back to three on every run, the two controllers will continually overwrite each other. A single owner for the count or a coordinated policy must be defined.

## 6. Causes of Failure to Converge

A remediation loop may fail to reach the desired state. Common causes include:

### Multiple Sources Managing the Same Attribute

IaC sets replicas to three, while an autoscaler scales up to five. If the next IaC run reduces it back to three, the autoscaler may scale back to five in the next cycle. The system continually changes without settling into a steady state.

The solution is to assign clear ownership per attribute. If an autoscaler manages replica count, IaC can manage the autoscaler configuration, min/max bounds, and policies rather than enforcing the live count.

### Missing Permissions or Exhausted Quotas

A tool may detect that an additional server is needed, but the account lacks permissions or the deployment region has hit a quota limit. The plan may be valid, yet execution cannot complete.

Distinguish errors caused by configuration, permissions, quotas, or platform services. Do not retry apply indefinitely before addressing the root cause.

### Dependencies Not Ready

A new server may require subnets, DNS, secrets, databases, or access permissions. If dependencies do not yet exist or are not ready, resource creation may fail or yield a non-functional resource.

The dependency model must capture both creation relationships and readiness conditions. An API returning a resource ID does not necessarily mean the service is ready to serve traffic.

### Operations with Side Effects

A command may create new resources, send notifications, initiate transactions, or write data. When re-run after an error, side effects can repeat. Operations should be designed with identifier keys, pre-creation checks, or deduplication handling.

### State Changing Mid-Execution

Another operator or pipeline may alter resources after a plan is calculated but before apply completes. The plan then no longer reflects the actual state accurately. For critical changes, minimize the window between plan and apply, lock shared state, and replan if concurrent changes occur.

### Dynamic Values or External Dependencies

A configuration might reference a mutable image tag, the latest software package, or a dynamic endpoint. Two runs of identical code can produce different outcomes. Pinning versions and controlling inputs makes repeated runs more predictable.

## 7. Drift Detection and Handling Discrepancies

Drift is the difference between the accepted configuration and the existing infrastructure. Detecting drift is part of the convergence loop, but detection does not mean automatic remediation.

For example, an operator opens an SSH port from the Internet during an incident. IaC code allows SSH access only from a management network. During a drift check, the tool detects that the actual rule is broader than the desired configuration.

Before fixing it, the team must determine whether the out-of-band change was intentional:

1. **Unintended drift:** restore infrastructure to the approved configuration after verifying impact.
2. **Valid operational change:** update code or policies to reflect the new decision, then plan and apply.
3. **Unreviewed emergency change:** preserve evidence, verify with the owner, and follow a break-glass workflow before synchronizing.

Do not assume every piece of drift should be overwritten immediately. A change may be an active incident mitigation, and automatic rollback could sever access or cause an outage. Convergence workflows must combine detection, evaluation, and impact-appropriate approval.

## 8. Convergence in IaC Tools vs. Continuous Control Systems

IaC tools do not all operate using the same loop pattern.

With tools like Terraform, operators or pipelines typically trigger intentional runs: reading configuration, observing resources, generating a plan, reviewing, and applying. Afterward, teams may re-run plans or schedule periodic checks to detect drift. This loop is operator- or pipeline-initiated.

With continuous control systems such as Kubernetes controllers, a controller continuously reads desired state from the API, observes actual state, and takes action to move objects toward the target. The controller continues acting if resources are deleted or altered externally.

For example, a Deployment declares three replicas. If a Pod fails and disappears, the controller observes fewer ready Pods than desired and creates a replacement Pod. Once the new Pod is ready, the actual state moves back to the desired state.

| Characteristic | Run-Based IaC Loop | Continuous Controller |
|---|---|---|
| When does observation happen? | When an operator or pipeline runs | Continuously via a control loop |
| How changes are decided | A plan is generated and can be reviewed before apply | The controller acts autonomously within granted permissions |
| Approval | Typically includes a review step depending on workflow | Typically governed by configured permissions and policies |
| Focus | Managing infrastructure resources and controlled changes | Maintaining runtime state of services/resources |
| Risks to manage | Stale plans, concurrent changes, partial applies | Oscillation, continuous retries, overlapping controller ownership |

Both models can coexist in one system. For example, IaC provisions clusters, networks, and permissions; in-cluster controllers manage Pod counts, rollouts, and workload recovery. Clear boundaries are needed so IaC and controllers do not overwrite the same attributes.

## 9. Handling Partially Failed Applies

An execution may complete several changes and then fail at a subsequent step. For example, networks and subnets were created, but server creation failed due to quota exhaustion. Infrastructure is left in an intermediate state.

When encountering a partial failure:

1. Preserve error details, logs, and the plan that was used.
2. Inspect actual state and tool state after the run.
3. Identify which operations succeeded, which did not run, and which have unknown outcomes.
4. Check whether partially created resources should be kept, fixed, or cleaned up.
5. Resolve root causes such as permissions, quotas, dependencies, or configuration errors.
6. Recompute a new plan based on the latest state.
7. Review the impact again before resuming apply.
8. Verify at the end that resources and services meet desired conditions.

Do not assume re-running the exact same command is always safe. For idempotent operations, re-running can continue moving the system toward the desired state. However, if non-idempotent side effects, out-of-state resources, or data writes are involved, inspect carefully before retrying.

If state becomes out of sync after a run, use tool-supported refresh, import, or state management mechanisms. Do not delete state to hide errors or force the tool to recreate everything.

## 10. End-to-End Example: Converging a Web Environment

Suppose a team declares a web environment with:

- One private network and two application subnets.
- Three application servers in a load balancer target group.
- HTTPS allowed only from the load balancer to the servers.
- One database on a private network.
- An application image pinned to a release version.

After deployment, the environment runs stably. Days later, an operator modifies a network rule directly and one server is terminated due to a platform incident.

### Observe

A tool or inspection workflow fetches actual state. The team finds:

- The network rule allows an additional source not in the configuration.
- The server group only has two instances remaining.
- The database and other components remain healthy.

### Compare and Plan

The desired configuration still requires three servers and the restricted network rule. The plan proposes creating a replacement server and narrowing the rule. Operators verify that the new server has required dependencies, images, secrets, and permissions, and confirm that narrowing the rule will not block legitimate administrative access.

### Execute and Verify

Once the plan is approved, the team applies the changes. The new server is created and added to the target group after passing health checks. The network rule is updated. The team verifies server count, allowed traffic sources, database connectivity, logs, and application health.

### Repeat

A subsequent check detects no further changes required. At that point, attributes within the managed scope have converged. If new drift occurs, the loop restarts after identifying the cause and remediation authority.

This example illustrates that convergence is more than running apply. It involves observing, understanding discrepancies, choosing the right action, assessing impact, and verifying outcomes.

## 11. Designing a Safe Convergence Workflow

To keep a convergence loop reliable, teams should follow these principles:

- **Clear single owner per attribute:** avoid multiple tools controlling the same value.
- **Explicit target descriptions:** declare only attributes the team genuinely intends to manage.
- **Repeatable operations:** minimize actions that create duplicates or have uncontrolled side effects.
- **Pin versions and inputs:** fix modules, providers, images, and required packages.
- **Observe before fixing:** detect drift and understand its cause before applying remediation.
- **Review plans by risk level:** pay special attention to deletions, replacements, permission changes, and data.
- **Manage shared state:** control access, concurrent locking, and backups.
- **Limit retries:** define attempt counts, wait intervals, and stop conditions; do not loop indefinitely on configuration or permission errors.
- **Verify outcomes across layers:** resources may exist while the application is not yet ready.
- **Maintain history:** record plans, approvers, configuration versions, outcomes, and reasons for emergency changes.

A workflow can set thresholds or stop conditions to avoid infinite loops. For example, if three consecutive attempts fail to create a server due to quota limits, the system should raise an error and wait for intervention rather than continuing to send requests. If every run detects the same drift due to two controllers competing for control, fix the ownership boundary rather than increasing run frequency.

## 12. Common Misconceptions

**"A successful apply means we have converged."** A successful apply only indicates the operations were reported complete. You still need to re-observe and verify readiness at the appropriate layer.

**"State is the actual state."** State is data tracked by the tool; it may not reflect out-of-band changes or the latest platform state.

**"Any detected drift must be fixed immediately."** Always evaluate intent, impact, and ownership before reverting.

**"Retrying continuously will self-heal any error."** Retries cannot solve missing permissions, exhausted quotas, broken dependencies, or controller conflicts. Infinite retries can also increase load and create additional side effects.

**"Idempotence and convergence are the same thing."** Idempotence is a property of an operation; convergence is the process of driving a system toward its target state.

**"Desired state must fix every single value."** Some attributes belong to autoscalers or specialized controllers. Desired state can also describe policies or bounds rather than enforcing a point-in-time runtime value.

## 13. Self-Check Questions

When evaluating an IaC workflow or a self-healing system, try answering:

- Where is desired state declared and who has permission to change it?
- From what source is actual state observed?
- Which resources does tool state track, and when can it become stale?
- Which discrepancies are considered drift requiring remediation?
- How does the observe, compare, plan, execute, and verify loop operate?
- Which attributes are managed by more than one tool or controller?
- Can operations be safely re-run after a partial failure?
- Are there dependencies or quota limits preventing convergence?
- What conditions confirm the system has stabilized?
- When should automated remediation stop and require operator review?

Being able to answer these questions clarifies why IaC must track actual state over time. Convergence is the outcome of a controlled feedback loop: declaring targets, observing, assessing discrepancies, adjusting, and verifying. Good design helps infrastructure stay consistent, recover from drift, and remain reproducible against approved configurations.
