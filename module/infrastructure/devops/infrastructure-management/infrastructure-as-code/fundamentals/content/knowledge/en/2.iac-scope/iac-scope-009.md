# Determining What Should Be Managed as Code vs. What Requires Other Workflows

Infrastructure as Code (IaC) helps describe desired infrastructure state in code, track changes through version control, and reproduce environments consistently. However, not every infrastructure-related activity should be performed directly by an IaC tool. A well-operated system must clearly define which parts are declared and managed as code, and which parts require a dedicated workflow, human approval, or another operational tool.

This decision directly affects environment reproducibility, dependency management, protection of state and secrets, configuration drift control, and CI/CD workflow safety. The goal is to choose the right management approach for each type of change while preserving auditability and traceability.

## 1. Principles for defining scope

A task is suitable for management as code when the desired state can be described clearly, verified by machine, and maintained consistently across multiple deployments or environments.

Common indicators:

- **Clear target state:** you can state precisely how the resource or configuration must exist—such as a network with a specific CIDR, a permission group with defined rights, or a service that must be enabled.
- **Repeatable:** applying the same declaration under equivalent inputs produces consistent results. Rerunning does not create duplicate resources or cause unnecessary changes.
- **Testable and reviewable:** changes show up in diffs, plans, test results, or policy reports before being applied.
- **Stable automation interface:** the platform provides predictable APIs, providers, modules, or execution mechanisms.
- **Defined owner and lifecycle:** it is clear who is accountable, who may modify it, and when the resource is updated or retired.
- **Manageable risk:** change impacts can be evaluated in advance, scoped cleanly, and routed through an appropriate approval workflow.

For example, virtual networks, subnets, routing rules, security groups, virtual machines, roles, and policies usually fit IaC well because their attributes are fairly explicit and managed via APIs. Operating system configuration such as software packages, users, services, and config files can also be managed as code, typically through configuration management tools.

Conversely, an operation requiring situational judgment, modifying active business data, or carrying hard-to-reverse impacts may require a separate workflow. That does not mean the activity cannot be automated. You can still describe the procedure, conditions, checks, and approval steps in code while delegating execution to a specialized tool.

## 2. Decision checklist

Before bringing a task into IaC, answer the following questions in order:

1. **Can the desired state be described?** If it can only be expressed as ad-hoc steps or situational decisions, clarify requirements before writing code.
2. **Can actual state be determined and drift detected?** Without a way to read current state, the tool struggles to tell what to create, update, or leave untouched.
3. **Is applying safe to rerun?** Determine whether the operation is idempotent or could create records, send notifications, incur charges, or trigger repeated side effects.
4. **Can changes be previewed and tested?** You need to know beforehand which objects will be affected and have ways to check syntax, policies, dependencies, or results.
5. **Does it require contextual human judgment?** If business, legal, security, or severity impact must be evaluated, design approval gates and required review evidence.
6. **Can secrets and sensitive data be handled properly?** Secret values should not sit in source code or logs; state may also contain sensitive data.
7. **Is the tool assigned the right responsibility?** Determine whether an IaC tool, configuration management tool, application deployment tool, migration tool, or runbook fits better.
8. **Is there a recovery plan?** For changes that cannot be simply rolled back, establish plans for backups, restoration, forward fixes, or controlled manual intervention.

If answers regarding target state, verifiability, and repeatability are clear, the task usually suits management as code. If situational decisions or irreversible impacts are involved, separate it into a controlled operational workflow. Many tasks sit between the two: the declarative portion can be managed as code, while final execution requires approval or another tool.

## 3. Matrix: manage as code or use a dedicated workflow?

| Task type | Typically appropriate approach | Rationale and notes |
|---|---|---|
| Creating VPCs, virtual networks, subnets, route tables | IaC | Clear attributes, explicit dependencies, and management APIs |
| Creating VMs, volumes, load balancers | IaC | Lifecycle and change plans can be managed; inspect replacement impacts |
| Security groups, IAM roles, policies | IaC and policy as code | Permissions can be reviewed, tested, and monitored for unexpected changes |
| Installing packages, creating users, managing server config files | Configuration as Code | Desired state can be declared and applied repeatably |
| Creating Kubernetes clusters and platform components | IaC combined with cluster management tools | IaC provisions the platform; manifests or Helm manage in-cluster workloads and resources |
| Deploying application versions | Application deployment pipeline | Requires artifact control, rollout ordering, health checks, and rollback capability |
| Database schema migrations | Migration tool and release workflow | Needs version ordering, compatibility checks, backups, and data transition plans |
| Restoring data from backups | Dedicated recovery procedure | Must verify restore point, data scope, authorization, and integrity |
| Rotating passwords, tokens, private keys | Secrets manager and rotation workflow | Secret values must be generated, distributed, replaced, and revoked securely |
| Approving production privilege escalation | Approval workflow combined with policy as code | Machines check rules; authorized humans decide on exceptions |
| Responding to an ongoing incident | Incident runbook and operational tools | Requires assessing live conditions, coordinating on-call responders, and controlling emergency actions |
| Scaling under load | Autoscaling policies and controllers | Declare thresholds, limits, and policies in code; controllers handle runtime decisions |
| Deleting expired resources | IaC combined with decommission workflow | Must confirm dependencies, data retention, and approval when risks exist |
| One-off experiments in temporary environments | Scoped scripts or experimental tools | May not warrant long-term IaC resources; still requires permissions and clear cleanup |

The matrix offers common choices. The same task may be structured differently depending on the platform, risk level, and tool capabilities. For example, a pipeline may invoke Terraform to create infrastructure, Ansible to configure servers, and a migration tool to update schemas. What matters is that each part has one clear management source and one accountable workflow.

## 4. Separating automation layers

A system can use multiple tools within the same workflow. Distinguish their roles to prevent overlapping ownership.

### Infrastructure provisioning

IaC such as Terraform or OpenTofu typically manages platform resources: networks, subnets, virtual machines, storage, load balancers, database services, and cloud access permissions. Code describes resources and dependencies; state helps the tool map declarations to managed resources.

Example:

~~~hcl
resource "aws_security_group" "web" {
  name        = "web-access"
  description = "Allow HTTPS to web tier"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.approved_https_sources
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
~~~

This declaration suits IaC because network policies can be represented as attributes, inspected in a plan, and reviewed via pull request. Source CIDR values should be managed per environment and security policy; do not arbitrarily widen network ranges just to make a deployment pass.

### Server configuration management

Tools such as Ansible can manage state inside the operating system. For example, ensuring a service is installed and running:

~~~yaml
- name: Configure application hosts
  hosts: app
  become: true

  tasks:
    - name: Ensure the application package is installed
      ansible.builtin.package:
        name: example-app
        state: present

    - name: Ensure the application service is running
      ansible.builtin.service:
        name: example-app
        state: started
        enabled: true
~~~

Tasks describe the state to reach. On subsequent runs, appropriate modules inspect state before modifying anything. Note that some actions such as running arbitrary scripts may not be idempotent; when using them, design pre-checks and safeguards against repeated execution.

### Application deployment

Application artifacts have their own versions, test suites, rollouts, and health checks. Therefore, creating servers with IaC does not mean IaC should be responsible for deploying every application release.

A pipeline can pull a built and tested artifact, deploy it to the environment, verify health, and shift traffic via rolling, canary, or blue/green strategies. Infrastructure provides the foundation and integration points; the release pipeline manages the application version lifecycle.

### Data operations and incident handling

Schema changes, data migrations, backup restores, clearing stuck queues, or isolating a machine during an incident can alter active business state. These tasks usually require tools and procedures that understand data semantics, with pre/post checks and recovery plans.

You can still store migration scripts, runbooks, and policies as code in a repository. Execution, however, must follow a dedicated procedure—for example, running only after backups, compatibility checks, and approval from the accountable owner.

## 5. Boundaries requiring special attention

### Source code, state, and secrets are three distinct types of data

Source code contains reviewable, version-controlled declarations. State records the link between configurations and actual resources; state may contain addresses, sensitive attributes, or secret values depending on providers and setup. Secrets such as passwords, tokens, private keys, and credentials belong in a secrets management system.

Do not commit state or secrets into a repository simply because they are produced during an IaC workflow. Use a state backend with access control, encryption, and locking where appropriate; restrict read/write permissions; protect backups. IaC code should reference secrets from a secrets manager or appropriate provisioning mechanism. Also inspect plans, CI logs, and outputs to avoid inadvertently printing sensitive values.

### Policies can be declared; exceptions require approval

Rules such as allowed deployment regions, accepted resource types, encryption requirements, or size limits can be expressed as policy as code. Tools automatically evaluate and reject violating changes.

A production exception may require an authorized person to review the reason, scope, duration, and evidence. Exception requests can be recorded via a ticket or approval workflow, letting the pipeline verify granted approval before proceeding. Do not turn a temporary exception into a permanent default configuration.

### Desired state vs. runtime decisions

IaC usually declares desired structure and bounds. A runtime controller or service may adjust replica counts, workload placement, or resource group sizes based on live load.

For example, code declares autoscaling with minimum, maximum, and CPU utilization thresholds. The controller automatically scales instance counts up or down as load fluctuates. Each scaling event does not require a new IaC commit; code owns the policy and bounds, while the controller owns runtime adjustments within those bounds.

### Resources and data have different lifecycles

Deleting a database instance, volume, or bucket can affect long-lived data. A destroy command may be structurally valid for infrastructure yet violate data retention policies.

For resources holding data, explicitly define backups, retention, snapshots, deletion permissions, protection conditions, and confirmation steps prior to retirement. Decommissioning can be split into: stopping writes, verifying backups, waiting out retention periods, approving deletion, and finally retiring the resource. Never assume recreating infrastructure restores lost data.

## 6. Integrating decisions into CI/CD workflows

A CI/CD workflow can perform multiple automated checks and pause at points requiring approval. Example:

~~~mermaid
flowchart TD
    A["Pull request for IaC change"] --> B["Format, validate, and test"]
    B --> C["Policy and secret checks"]
    C --> D["Generate plan and review diff"]
    D --> E{"Approval required?"}
    E -->|Yes| F["Authorized reviewer assesses impact"]
    E -->|No| G["Allow apply per policy"]
    F --> H{"Approved?"}
    H -->|No| X["Stop and update proposal"]
    H -->|Yes| G
    G --> I["Apply infrastructure"]
    I --> J["Verify readiness"]
    J --> K["Configure or deploy application"]
    K --> L["Smoke tests and observability"]
    L --> M["Record results and drift"]
~~~

Steps can be split across multiple pipelines. Some checks should run on every pull request; production apply operations may require separate deployment privileges and risk-based approvals.

A practical workflow should include these checkpoints:

1. **Code checks:** format, validate, lint, test modules, and check dependencies.
2. **Policy checks:** verify regions, tags, encryption, access permissions, cost limits, and allowed resource types.
3. **Secret scanning:** catch credentials accidentally added to diffs; ensure logs and artifacts do not leak sensitive data.
4. **Plan generation:** show resources created, updated, replaced, or deleted. Plans must correspond to the exact commit and validated inputs.
5. **Review and approval:** require authorized reviewers for high-impact changes, such as replacing a database, expanding permissions, or deleting storage.
6. **Controlled apply:** use proper state backends and locking, restrict runner permissions, and prevent concurrent pipelines from editing the same state.
7. **Post-apply verification:** confirm resources are ready, configured properly, and services function. Do not treat apply success as sole proof of correctness.
8. **Recording and monitoring:** save deployment logs, approvers, commit, plan, and test results; monitor drift and alert when out-of-band changes are detected.

For tasks delegated to specialized workflows, the IaC pipeline can stop after exporting needed outputs or signaling the next pipeline. For instance, after creating a database service, the migration workflow verifies backups and schema versions before running migrations. After creating servers, the configuration workflow installs packages and deploys services.

## 7. Handling drift and out-of-band changes

Drift occurs when actual state differs from the declared state or the state recorded by the tool. Causes include manual operations, changes from another tool, runtime controllers, or changes performed by the platform provider.

When drift is detected:

- Identify which attributes changed, when, and which identity or system made the change.
- Verify whether the change was intentional or an incident. Do not automatically overwrite without understanding the impact, especially on data and access permissions.
- If the change is valid and should be kept, update the corresponding source code or owning policy and review it as a normal change.
- If the change is unauthorized, plan to return the resource to the desired state after confirming recoverability and impact.
- If the attribute is managed by a runtime controller, adjust the authoritative policy or declaration source rather than repeatedly overwriting runtime values.

Each attribute needs one authoritative management source. If Terraform, Ansible, bootstrap scripts, and operators all write to the same file or attribute, runs can overwrite one another and create continuous drift.

## 8. Combined example: changing an application environment

Suppose a team needs to scale a production environment to serve a new application version. Responsibilities can be divided as follows:

| Task | Suggested owner | Required controls |
|---|---|---|
| Create new subnets and security groups | IaC | Plan, policy checks, review |
| Scale VM group | IaC or autoscaling controller by design | Min/max bounds, capacity checks |
| Install monitoring agent on machines | Configuration as Code | Version check, service status |
| Release application version | Deployment pipeline | Tested artifact, health checks, rollout |
| Change database schema | Migration pipeline | Backup, version compatibility, approval |
| Update connection credentials | Secrets manager | Rotation, distribution, and revoking old credentials |
| Temporary privilege escalation | Time-bound access workflow | Approver, least scope, automatic revocation |
| Post-release verification | Test and observability workflow | Smoke tests, metrics, logs, alerts |

The workflow starts with a pull request describing infrastructure and configuration changes. CI validates code, policies, and the plan. Once approved, the provisioning pipeline applies changes and verifies resource readiness. The deployment pipeline releases the artifact; the migration pipeline handles schema changes per approved plan. The secrets manager supplies credentials to the workload. Finally, smoke tests and observability confirm the service operates properly.

If post-deployment checks fail, operations uses the release workflow to roll back the application version or a runbook to handle the incident. Do not assume that rerunning Terraform will restore the previous application version or altered data.

## 9. Common mistakes

**Putting every operation into a single IaC configuration.** A tool may be able to call many APIs, yet is not necessarily the right place to manage every lifecycle. Bundling provisioning, data migrations, and application releases into one large state increases coupling and makes failures hard to isolate. Separate by clear responsibilities and interfaces.

**Putting secrets directly into variables or source code.** Input variables do not automatically make secret storage safe. Values can appear in state, plans, or logs. Use a secrets manager, restrict permissions, and inspect outputs.

**Automatically applying every change without assessing impact.** A plan may reveal that a small change triggers resource replacement or data deletion. Classify risk and require approval when needed.

**Using non-idempotent scripts in rerunnable workflows.** A script that creates a user or issues a migration command might repeat actions unintentionally. Check state first, track versions, or use dedicated tools with run-tracking mechanisms.

**Confusing policy declarations with exception decisions.** Policy as code enforces rules consistently. Exceptions still need justification, scope, duration, and an accountable owner; do not weaken shared policies to bypass a single case.

**Deleting resources without verifying data.** Recreating a volume or database does not mean old data recovers automatically. Backup, retention, confirmation, and recovery workflows are needed before retiring long-lived stateful resources.

**Failing to document the authoritative management source.** When multiple tools own the same attribute, drift and overwrites follow. Explicitly establish which code, state, or controller holds final authority over state.

## 10. Key takeaways

Manage as code those tasks with a clear desired state that can be verified, repeated, and lifecycle-tracked. Infrastructure, access permissions, policies, OS configuration, and runtime bounds generally fit this approach well.

Use dedicated workflows when work involves active data, artifact releases, secrets, exception approvals, recovery, or incident response. Those workflows can still be documented, tested, and automated; they simply require tools aligned to their responsibilities and matching checkpoints.

When designing boundaries, define the target state, authoritative management source, dependencies, execution permissions, review methods, drift handling, and recovery plans. That way, IaC code keeps environments consistently reproducible while operational changes remain controlled and traceable.
