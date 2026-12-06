# Choosing to Update Code, Restore Desired Configuration, or Record an Exception

Configuration drift appears when actual infrastructure state differs from the state described in Infrastructure as Code (IaC) or approved by the organization. Drift can result from manual operations, another pipeline, self-adjusting services, changes from the cloud provider, or a resource being managed by multiple systems simultaneously.

When drift is detected, the team needs to decide how to handle it based on the intent and ownership of the change. There are three main directions:

- **Update IaC code:** when the actual change is intentional and should become the long-term desired state.
- **Restore desired configuration:** when the actual change is unauthorized or violates policy.
- **Record an exception:** when an attribute is permitted to be controlled by another system or needs to be kept temporarily for operational reasons; exceptions must have scope, an owner, and an expiration.

Do not apply a plan just because the tool proposes changes. First, understand where the drift came from, who owns the resource, and which state has been approved.

## 1. What Is Drift and How Does It Differ from a Configuration Change?

IaC code describes the desired state. Running platforms and services form the actual state. The IaC tool reads stored state and queries the provider to compare the attributes it manages.

Drift occurs when a change outside the IaC workflow causes actual state to differ from desired configuration. Examples:

- Someone changes a server's size directly in the cloud console.
- A firewall rule is opened outside source code.
- A tag is edited or deleted manually.
- A resource is deleted from the platform but remains in state.
- A service self-adjusts an attribute that IaC also pins.
- Another configuration management tool edits the same attribute.

Distinguish drift from a desired change made through code. If the team modifies `instance_type` in Terraform and the plan proposes updating the server, that is an intentional configuration change, not drift. Drift is when reality changed without the desired definition being updated accordingly.

~~~mermaid
flowchart TD
    CODE["IaC code / desired state"] --> COMPARE["Compare state and infrastructure"]
    STATE["Stored state"] --> COMPARE
    REAL["Actual state"] --> COMPARE
    COMPARE --> RESULT{"Any drift?"}
    RESULT -- "No" --> OK["State is consistent"]
    RESULT -- "Yes" --> TRIAGE["Identify root cause and intent"]
    TRIAGE --> DECISION{"Is change approved?"}
    DECISION -- "Yes, keep long-term" --> CODEFIX["Update IaC code"]
    DECISION -- "No" --> RESTORE["Restore desired state"]
    DECISION -- "Exception / other owner" --> EXCEPTION["Record controlled exception"]
    CODEFIX --> PLAN["Generate plan and review"]
    RESTORE --> PLAN
    EXCEPTION --> CONTROL["Monitor exception and expiration"]
~~~

State is not a complete replica of infrastructure. It is management data helping the tool map resource addresses to actual objects and store known attributes. Therefore, examine code, state, provider results, and change history together when investigating drift.

## 2. Common Causes of Drift

### Manual Operations Outside IaC

Operators may change configuration directly to troubleshoot an incident, experiment, or perform a quick fix. If the change is not ported back into code or rolled back after the incident, the environment drifts from its definition.

### Multiple Systems Managing the Same Attribute

Terraform may manage a resource's configuration while an autoscaler, Kubernetes controller, or another tool also adjusts the same attribute. Without clear boundaries between the two sides, they can continuously overwrite each other.

### Self-Adjusting Services

Some services modify attributes based on load, operational status, or internal policies. For example, a controller scales instance counts or the platform updates system-managed status fields. Determine which attributes are desired inputs and which are permitted to fluctuate.

### Unsynchronized Pipelines and Configurations

A pipeline may deploy from an old commit, use the wrong variable file, or write to a different backend. When multiple root configurations or workspaces coexist, picking the wrong scope also creates discrepancies.

### Provider-Driven Changes

Providers or cloud services may update default values, computed fields, or how attributes are represented. Not every difference on refresh is an unintended change. Read attribute details and provider documentation before concluding.

### Resources Outside Management Scope

A manually created resource may sit alongside IaC-managed resources without being imported into state. It is not necessarily drift on an already managed resource; it may be a resource not yet brought into management scope or one intentionally left outside IaC.

## 3. Detecting Drift

Do not wait for users to report changes. Drift should be detected via periodic plans, audit events, and platform status checks.

### Using Terraform Plan

A normal `terraform plan` command refreshes data from the provider before calculating changes. If a resource was edited outside Terraform and the provider can read that attribute, the plan can display differences between configuration and actual state.

~~~bash
terraform plan
~~~

Example code requiring a server with a fixed instance type:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = "t3.medium"

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

If an operator changes the server to `t3.large` in the console, the plan may propose bringing the attribute back to `t3.medium`. If the operator deletes the `ManagedBy` tag, the plan may propose adding that tag back.

Exact results depend on the provider's schema and ability to read attributes. Some attributes are computed, do not fully support refresh, or have service-specific behavior; not every change will be detected.

### Using Refresh-Only Plan

`terraform plan -refresh-only` focuses on updating state according to what the provider reads from actual infrastructure. It is useful for viewing external changes noticed by Terraform.

~~~bash
terraform plan -refresh-only
~~~

If reviewed and decided to update state to reflect reality, it can be applied:

~~~bash
terraform apply -refresh-only
~~~

Refresh-only apply updates state with the data read by the provider without modifying infrastructure to match configuration. Thus, it does not resolve drift by itself; it only records actual state into state. If the goal is to restore desired configuration, use a normal plan and inspect the reconciling operations.

Do not apply refresh-only automatically before determining whether the change is accepted. Updating state can alter the information that subsequent plans use to decide actions.

### Combining with Other Observation Sources

The following sources can add context:

- Cloud audit logs to know who changed an attribute and when.
- Configuration inventory or configuration management services to compare state.
- Cloud policy and compliance scanners to detect non-compliant configurations.
- Kubernetes events and controller status to find changes created by controllers.
- Pipeline logs to see the commit, variables, role, and backend of the latest deployment.

Plan shows which differences the IaC tool sees; audit logs and observability systems help explain why those differences appeared.

## 4. Triaging Drift Before Acting

When drift exists, identify at least four pieces of information:

1. **Which resource and attribute changed?** For example, ingress rule, instance type, replica count, tag, or retention.
2. **Who or what system made the change?** User, pipeline, autoscaler, controller, or provider.
3. **Was the change approved?** Is there a ticket, incident, change record, or owner decision?
4. **Who owns that attribute?** Current IaC, another module, or a self-adjusting service?

| Drift Type | Example | Initial Direction |
|---|---|---|
| Intentional, approved change | Increasing capacity to meet load | Update IaC code and review plan |
| Unintended change | Opening public SSH port | Assess risk and restore per policy |
| Emergency change during incident | Increasing capacity to restore service | Record change, stabilize system, then update code or roll back |
| Attribute controlled by another system | Autoscaler adjusting desired capacity | Clarify owner and design management boundaries |
| Dynamic or provider-computed value | ID, timestamp, or service status | Verify whether it is actionable drift or just a dynamic attribute |
| Unmanaged resource | Resource created outside IaC | Decide to import, leave out of scope, or remove via workflow |

Triaging first prevents two common mistakes: overwriting a valid change with old configuration, or keeping a dangerous change just because it happens to be working.

## 5. Decision 1: Updating IaC Code When the Actual Change Is Intentional

If the change is approved and needs to be maintained, IaC code must become the source describing the new state. If the change is kept only in the console, subsequent applies may revert it and other environments will not receive the same policy.

Workflow:

1. Confirm the owner and reason for the change.
2. Check whether the actual change meets security, cost, and architectural requirements.
3. Update the input or resource in IaC code.
4. Update documentation, environment variables, and related tests.
5. Generate a plan to confirm the new code does not propose unintended changes.
6. Review and apply via the standard workflow.
7. Run plan again to verify no corresponding drift remains.

Example: the operations team decided to upgrade the application server from `t3.medium` to `t3.large` due to increased load. The change is approved and needs to apply long-term. The team updates the variable:

~~~hcl
variable "instance_type" {
  description = "Application server instance type"
  type        = string
  default     = "t3.large"
}

resource "aws_instance" "application" {
  ami           = var.approved_ami_id
  instance_type = var.instance_type
}
~~~

In real projects, production values are typically provided via protected variable files or pipelines rather than shared defaults. The key point is that the desired change must be recorded in code and go through review.

Do not update code simply to legitimize every manual action. Before accepting, verify the change complies with policy and was approved by the right owner.

## 6. Decision 2: Restoring Desired Configuration When Drift Is Unacceptable

If the actual change is unapproved, violates policy, or introduces risk, the goal is to return the resource to the confirmed desired state.

For example, a security group has a rule allowing HTTPS from the internal network. Someone accidentally adds a rule opening SSH from `0.0.0.0/0`. If the code does not declare that rule, the plan can propose removing the out-of-band rule when the provider fully manages the `ingress` attribute.

~~~hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id

  ingress {
    description = "HTTPS from approved network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.approved_cidr_blocks
  }
}
~~~

Restoration workflow:

1. Assess the risk level and determine whether urgent handling is required.
2. Verify current IaC code is the approved configuration.
3. Generate a plan and inspect the exact resources and attributes to be modified.
4. Examine impacts on the application and legitimate connections.
5. Approve per workflow; severe violations may require incident/break-glass procedures.
6. Apply the reviewed plan.
7. Re-check the configuration on the platform and run plan again.

If the change might cause disruption, coordinate with the service owner and follow incident or change management processes. Do not apply a large plan simply because it removes drift; understand every create, update, replace, and destroy action in the plan.

## 7. Decision 3: Recording a Controlled Exception

Some differences are valid because the attribute is controlled by another system or needs to be kept for a limited time. In that case, the team can record an exception instead of continually trying to fix an attribute that IaC does not own.

An exception should not just be a code comment or a skipped plan. A controlled exception needs:

- Specific resource and attribute.
- Business or technical justification.
- Accountable owner.
- System permitted to modify the attribute.
- Applicable environment scope.
- Risks and compensating controls.
- Start date, expiration date, or review condition.
- Detection mechanism if the exception exceeds scope.

### Using Limited Lifecycle `ignore_changes`

In Terraform, `lifecycle.ignore_changes` can be used when an attribute is intentionally managed by another system. For example, an autoscaling service adjusts capacity and Terraform only manages the remaining configuration attributes:

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = "application"
  min_size            = var.min_size
  max_size            = var.max_size
  desired_capacity    = var.initial_desired_capacity
  vpc_zone_identifier = var.subnet_ids

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

In this example, `desired_capacity` is delegated to the autoscaling mechanism to adjust. Terraform continues managing other attributes such as `min_size`, `max_size`, and subnets. Confirm that the specific resource/provider supports the attribute and behavior as expected.

`ignore_changes` is not a general drift fix. Ignoring an entire block or too many attributes can hide unsafe changes. Only ignore the exact attribute assigned to another owner, state the reason clearly, and set a review date.

### Exceptions Do Not Replace Authorization

If a team is permitted to modify an attribute, record that authority in the ownership model and access controls. Do not rely on `ignore_changes` to resolve conflicts between two systems that both have write permissions to a resource.

## 8. Distinguishing Valid Exceptions from Ignored Drift

Not every difference should become an exception. A valid exception has an owner, reason, scope, and expiration. Ignored drift usually lacks decision evidence or has no one accountable.

| Criterion | Valid Exception | Ignored Drift |
|---|---|---|
| Reason | Technical or business decision exists | Unclear or simply no time to handle |
| Owner | Accountable individual/team assigned | Owner unidentified |
| Scope | Specifies exact resource and attribute | May cover overly broad scope |
| Duration | Has expiration date or review schedule | No review point |
| Controls | Compensating controls and monitoring exist | No supplementary controls |
| Code state | Represented or noted per convention | Code and reality diverge without explanation |

An expired exception must be handled like a change: update code to take management ownership, return control to IaC, or re-approve through the workflow.

## 9. Drift Handling Workflow from Detection to Closure

A consistent workflow helps teams avoid skipping the intent-verification step.

~~~mermaid
flowchart TD
    A["Plan, scanner, or audit detects drift"] --> B["Record resource and attribute"]
    B --> C["Identify change source and owner"]
    C --> D{"Is change approved?"}
    D -- "Yes, keep long-term" --> E["Update IaC code"]
    D -- "No, unauthorized" --> F["Create plan to restore desired state"]
    D -- "Exception / other owner" --> G["Record time-bound exception"]
    E --> H["Review, test, and plan"]
    F --> H
    G --> I["Set monitoring and review schedule"]
    H --> J["Apply per workflow"]
    J --> K["Verify reality and next plan"]
    K --> L["Close item and update evidence"]
~~~

Steps should be tracked in a ticket or change record:

1. **Detection:** record timestamp, detection source, environment, resource address, and differing attributes.
2. **Triage:** determine severity, change source, owner, and service impact.
3. **Decision:** update code, restore configuration, or create an exception.
4. **Execution:** change via pull request, pipeline, and appropriate approvals.
5. **Verification:** check actual state, plan, and policies.
6. **Closure:** record root cause, preventive measures, and evidence.

For high-risk drift such as opening public networks, disabling encryption, or reducing backups, evaluate and handle via the incident workflow. Do not wait for the scheduled plan if there is already evidence of a severe violation.

## 10. Scheduling Drift Detection and Alerting

A pipeline can run scheduled plans to look for drift. The detection job should use a read-only identity if possible and should not auto-apply changes outside approved workflows.

| Scope | Suggested Frequency | How to Handle |
|---|---|---|
| Production and sensitive resources | Multiple times per day or per policy requirement | Rapid alerts, triage by severity |
| Staging | Daily or per deployment schedule | Create tickets for unexplained drift |
| Development | Schedule matching rate of change | Batch deviations and handle within work cycles |
| Shared services | Based on impact and SLA | Notify owner and check consumers |

Actual frequency depends on API cost, resource scale, provider limits, and detection requirements. Do not run too frequently if the provider has low quotas or plans are expensive; equally, do not use a sparse schedule for high-risk resources.

A drift detection job should:

- Select the right root configuration, workspace, backend, and provider identity.
- Use specified commits and variables.
- Generate a plan and store results in a controlled location.
- Separate access errors from real drift.
- Send alerts including resource address and differing attributes.
- Never auto-apply solely because drift was detected.
- Avoid putting secrets or full state into notifications.

## 11. Preventing Drift in Operational Workflows

### Restrict Direct Changes

Use the IaC pipeline as the standard path for changes. Direct edit permissions in the console should be restricted. For incidents, break-glass access may be used, but it must include audit logging, a reason, an approver, and a code-sync step.

### Separate Permissions by Responsibility

Separate read, plan, and apply permissions. People with read permissions can help investigate; write permissions should be granted to pipelines or approved groups. Limit broad administrative permissions to reduce out-of-band IaC changes.

### Define One Owner per Attribute

A resource may be observed by multiple tools, but each attribute needs a primary management source. For example, Terraform manages min/max capacity while the autoscaler adjusts desired capacity. This boundary must be documented in code and documentation.

### Review Plans Before Applying

Plans must be reviewed to catch unexpected changes. Pay special attention to replace and destroy operations, as well as changes to IAM, networking, encryption, backups, and public exposure.

### Record Every Emergency Change

After a break-glass action, create a ticket and update code or roll back. If the change is kept, update code before the next deployment. If not, restore desired configuration and verify a clean plan.

### Test Shared Modules and Policies

Shared modules need clear policies, tests, and owners. Module changes can affect multiple environments; identify consumers and generate plans for relevant root configurations.

## 12. Drift in Environments with Multiple Controllers

In a modern system, Terraform, Ansible, Kubernetes controllers, autoscalers, and cloud services can all participate in management. This is not necessarily wrong, provided each tool owns a clear slice of work.

Example of a Kubernetes cluster:

- Terraform creates the cluster, network, and node pools.
- Kubernetes controllers manage workload replicas.
- Helm manages releases and charts.
- An autoscaler adjusts node or replica counts per policy.
- Ansible configures servers outside the cluster if needed.

If Terraform pins an attribute that an autoscaler needs to modify, plans may keep proposing to reset the attribute to the old value. Identify which tool manages that attribute, use appropriate interfaces, and prevent two controllers from competing for authority.

| Component | Suggested Owner | Attributes / Lifecycle |
|---|---|---|
| Cluster and network | Terraform | Creating, updating, and destroying the foundation |
| Workload Deployment | Kubernetes/Helm | Replicas, images, and rollouts |
| Dynamic desired capacity | Autoscaler | Adjusting based on load and policy |
| OS configuration on VMs | Ansible | Packages, services, and config files |
| Logging/metrics platform | Observability or platform IaC team | Collection infrastructure and access permissions |

If ownership needs to change, perform a controlled handoff. Do not leave two tools writing to the same resource over a long period.

## 13. Assessing Drift Severity

Not all drift carries the same level of risk. A mislabeled description tag has less impact than exposing a database to the Internet or disabling encryption.

Severity can be classified by criteria such as:

- Level of data or access exposure.
- Impact on service availability and integrity.
- Scope of affected resources and environments.
- Recoverability.
- Whether the change is approved and has an owner.
- Whether it violates policy or compliance requirements.

| Level | Example | Action |
|---|---|---|
| Critical | Opening public access, disabling encryption, granting unapproved admin privileges | Incident response, isolate or restore urgently per workflow |
| High | Changing network routes, backup retention, or IAM policies | Priority triage, owner review, and prompt remediation |
| Medium | Misconfigured capacity, logging, or operational tags | Schedule code fix or reconciliation |
| Low | Non-operational metadata | Fix on regular cycle or record if permitted |

This table is only an example. Organizations need to define severity according to their own incident classification system and compliance requirements.

## 14. Common Mistakes When Handling Drift

| Mistake | Consequence | How to Handle |
|---|---|---|
| Applying plan immediately before identifying drift source | May overwrite valid changes or cause outages | Triage, identify owner and intent first |
| Updating code to legitimize every console change | Introduces unsafe configuration into the source of truth | Verify approval and policy before editing code |
| Running refresh-only and thinking drift is fixed | State reflects new reality while infrastructure still diverges from desired config | Create a normal plan and reconcile when needed |
| Using `ignore_changes` too broadly | Hides critical drift | Ignore only exact attributes owned by another system |
| Failing to record break-glass actions | Cannot trace changes and root causes | Audit, ticket, and sync code after incident |
| Multiple tools managing the same attribute | Controllers continuously overwrite each other | Define owners and management boundaries |
| Treating every provider diff as drift needing repair | Generates unnecessary changes | Check computed attributes and provider behavior |
| Not checking resource replacement | Can cause downtime or data loss | Review plan, backups, and appropriate rollout |
| Detecting drift only via manual schedules | Drift can persist too long | Integrate scheduled plans, audits, and policy scanners |
| Exceptions without expiration | Temporary config becomes permanent state | Assign owner, expiry, and review schedule |

## Checklist When Handling Configuration Drift

- [ ] Identify resource, attribute, environment, and detection timestamp.
- [ ] Check plan and supplementary observation sources like audit logs or events.
- [ ] Distinguish actual drift from intentional code changes and dynamic attributes.
- [ ] Identify the person or system that made the change.
- [ ] Identify the owner of the resource and each related attribute.
- [ ] Assess severity and impacts on security, data, and availability.
- [ ] Clearly choose one direction: update code, restore desired state, or record an exception.
- [ ] Review plan before applying; pay special attention to replace and destroy.
- [ ] If using refresh-only, understand that it updates state rather than fixing infrastructure.
- [ ] If using `ignore_changes`, limit to exact attributes and document reasons.
- [ ] Exceptions have an owner, scope, compensating controls, and expiration.
- [ ] Verify actual state after remediation and run the next plan.
- [ ] Record root cause and preventive measures.
- [ ] Integrate periodic drift detection and risk-based alerting.

Configuration drift signals that code, actual infrastructure, and change ownership are no longer aligned. Proper handling begins with identifying intent: if approved, update code; if unintended, restore desired state; if delegated to another system or needed temporarily, record a controlled exception. This workflow keeps IaC as the source of truth while supporting real operational needs.