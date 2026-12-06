# Distinguishing Syntax Validation from Live Infrastructure Reconciliation

An Infrastructure as Code (IaC) configuration can be syntactically valid yet still describe a change unsuitable for running infrastructure. Conversely, existing infrastructure might be running normally while IaC code contains errors that prevent the tool from parsing or generating a plan.

These are two types of checks that answer two different questions:

- **Syntax and configuration validity checks:** is the code structured properly, using valid attributes, and satisfying static rules?
- **Reconciliation against live infrastructure:** how do resources currently exist, how do they differ from the desired configuration, and what does the tool expect to change?

In a safe change workflow, both are necessary. Static checks catch errors before accessing infrastructure; plans clarify the impact of the configuration on real resources before apply.

## 1. Two Different Questions in an IaC Workflow

Suppose a team has a configuration declaring a web server, a private subnet, and a firewall rule allowing only HTTPS from the load balancer.

Syntax checking can confirm that:

- Configuration blocks are formatted properly.
- Resource names, variables, and attributes are validly referenced.
- Values match the data types expected by the provider schema.
- Required fields are declared.
- The configuration can be parsed and checked internally.

However, these checks cannot answer:

- Does the referenced subnet actually exist in the cloud?
- What additional ports does the existing security group currently open?
- Has someone else changed the server's size or image?
- Was a resource manually deleted outside IaC?
- Will the configuration change force replacement of the running server?
- Will a plan accidentally destroy a database or data-bearing volume?

To answer questions about live resources, the tool must use providers to query the platform, combining state information and desired configuration. The result is typically presented via a change plan.

## 2. Syntax and Configuration Validity Checks

Static checks analyze code without performing provisioning changes against infrastructure. Depending on the tool, checks may include formatting, syntax parsing, schema checking, linting, policy checking, and security scanning.

### Code Formatting

Formatting keeps code consistent and easy to review. With Terraform, you can run:

~~~bash
terraform fmt -check -recursive
~~~

This command checks whether Terraform files need reformatting. It does not prove that the configuration is business-correct, that providers can execute changes, or that live infrastructure is in the desired state.

To auto-format during development, you can run:

~~~bash
terraform fmt -recursive
~~~

In CI, check mode is usually more appropriate because the pipeline can fail when a contributor submits unformatted code.

### Initializing the Working Directory

Terraform needs to initialize the working directory to download required providers and modules before running certain checks. For a configuration validation step that does not need remote backend access, a pipeline can use:

~~~bash
terraform init -backend=false
~~~

Depending on the project, initialization may still need access to registries or module repositories to download dependencies. Therefore, this step is not completely network-independent. Locking provider and module versions makes initialization more consistent.

### Validating Configuration

After initialization, run:

~~~bash
terraform validate
~~~

The validate command checks Terraform configuration for syntax, structure, and internal consistency against the schemas of initialized providers and modules. It can detect invalid references, nonexistent attributes, or mismatched data types.

Validate does not query all running infrastructure to detect drift. Nor does it prove that a subnet ID, AMI, or database endpoint exists and is accessible in the target cloud account.

### Linting and Policy Checks

Linting and policy tools can check rules broader than syntax, such as:

- Resource naming and tagging conventions.
- Storage encryption configurations.
- Network rules prohibiting administrative ports open to the Internet.
- Production databases requiring backups enabled.
- Resources requiring owner and environment tags.
- Prohibiting images or modules not on an allowlist.

These checks typically analyze code and configuration values. They can detect a dangerous configuration before calling cloud APIs, but they do not independently confirm that the live platform complies with those policies. Knowing whether running resources were manually modified requires observing or checking live state.

## 3. What Is Live Infrastructure Reconciliation?

Live infrastructure reconciliation is the process of comparing the desired configuration against resource information managed by the IaC tool and observed from the target platform.

Three types of information must be distinguished:

| Component | Role |
|---|---|
| Desired configuration | Describes resources and attributes requested by the team |
| IaC state | Tracks resources, identifiers, and attributes recorded by the tool |
| Live infrastructure | Resources and attributes currently existing on the cloud or target platform |

State is not an instantaneous and complete mirror of infrastructure. An operator can modify a resource directly in the cloud without updating state. Therefore, the tool must use providers to read live information within supported scope before computing changes.

For example:

- IaC code declares a security group accepting only HTTPS from the load balancer.
- State records the security group with a specific ID.
- An operator added a rule allowing SSH from all IP addresses directly in the cloud.

If only syntax is checked, the code remains valid. When the tool queries live infrastructure and creates a plan, it can detect the existing rule that is not declared in configuration. The plan may propose deleting that rule to bring the resource back to the desired configuration.

## 4. How Does Plan Connect Configuration to Live Infrastructure?

In Terraform, plan is the step that computes the changes needed to bring managed resources closer to the desired configuration.

A typical plan run includes these high-level activities:

1. Read configuration and input values.
2. Read existing state.
3. Use providers to query resource information on the platform.
4. Compare observed information with the desired configuration.
5. Determine create, update, replace, or destroy actions.
6. Display the plan for operator review.

~~~mermaid
flowchart TD
    A["IaC code and inputs"] --> D["IaC tool"]
    B["Existing state"] --> D
    C["Live infrastructure via provider/API"] --> D
    D --> E["Compare and compute"]
    E --> F["Plan: create / update / replace / destroy"]
    F --> G["Review impact"]
    G --> H["Apply after approval"]
~~~

Plan helps answer operational questions:

- Which resources need to be newly created?
- Which attributes can be updated in-place?
- Which resources must be replaced?
- Will any resources be destroyed?
- Does a change cascade to dependent resources?
- Is there drift caused by changes outside IaC?
- Which actions might affect data or cause disruption?

Plan normally does not perform the proposed provisioning changes. However, it can query providers and data sources to gather information. This querying requires read permissions and connectivity to the platform.

## 5. Distinguishing validate, plan, and apply

These three steps serve different purposes:

| Step | Goal | Queries live infrastructure? | Modifies resources? |
|---|---|---|---|
| fmt | Check or standardize formatting | No | No |
| validate | Check structure and internal validity | Does not reconcile live resources | No |
| plan | Compute changes based on config, state, and observed provider info | Yes, within refresh and data source scope | Does not execute proposed provisioning changes |
| apply | Execute the computed plan | May continue reading/checking via provider | Yes |

A configuration that passes fmt and validate can still produce a dangerous plan. For instance, an image attribute may be schema-valid, yet changing the image can force replacement of a production server. A resource ID with a valid string type that does not exist in the cloud can also cause plan or apply to fail when the provider queries it.

Conversely, plan can detect drift but cannot fix syntax errors. If the configuration cannot be parsed, the tool cannot generate a reliable plan from that configuration.

## 6. Distinguishing Configuration Errors from Platform Access Errors

An IaC pipeline can fail at multiple stages. Properly classifying errors helps teams know whether to fix code, permissions, connectivity, or resource state.

| Error Category | Example | Where Usually Detected |
|---|---|---|
| Formatting | File not formatted per conventions | fmt check |
| Syntax | Missing brace, invalid block structure | Parser / validate |
| Schema and data types | Nonexistent attribute, wrong type passed | validate |
| Dependency | Invalid module or output reference | init / validate |
| Authentication | Expired credentials or missing read permissions | plan |
| Connectivity | Runner cannot reach cloud API | plan |
| Missing resource | Referenced ID was deleted | plan or apply |
| Drift | Actual attributes differ from desired configuration | plan / drift check |
| Unexpected replacement | Attribute change forces resource recreation | plan |
| Execution error | API rejects operation or quota exceeded | apply |
| Service readiness | Resource created but application not working | Post-apply checks |

Do not lump every plan error into syntax errors. Plan requires real-time information and access permissions, so a cloud authentication failure can occur even when the code is completely valid.

## 7. Example: Valid Syntax While Infrastructure Has Drift

Suppose Terraform code declares a security group:

~~~hcl
resource "aws_security_group" "web" {
  name        = "web-ingress"
  description = "HTTPS from load balancer"
  vpc_id      = var.vpc_id

  ingress {
    description     = "HTTPS from load balancer"
    from_port       = 443
    to_port         = 443
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

The configuration can pass fmt and validate if variables and the provider schema are valid.

Later, an operator adds an SSH rule from the Internet directly in the cloud. Source code has not changed, yet the actual state now differs from the desired state.

When running plan, the provider reads the current security group and the tool may propose removing the out-of-band SSH rule. Reviewers need to verify:

- Was the rule added by mistake or as an incident response measure?
- Is there an alternative secure administrative access path?
- Will removing the rule disrupt an active administrative session?
- Does IaC code need updating to reflect a new decision?

The plan shows the proposed action. Operators still need to understand the context before applying.

## 8. Example: Valid Code Where Plan Detects Resource Replacement

Suppose a production server is running image version v1. The team changes the input variable to image v2:

~~~hcl
variable "web_image_id" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.web_image_id
  instance_type = "t3.small"
}
~~~

The code remains syntactically valid with correct data types. However, the provider may require replacing the instance when the AMI changes. The plan will show a replace action.

Before applying, evaluate:

- Does the server store local data?
- Is there enough quota to create a new server before deleting the old one?
- Are IP addresses or IDs directly referenced by other systems?
- Can the load balancer shift traffic to the new server?
- Are health checks and a fallback plan in place?

This example shows that static checks cannot replace reading the plan. Plan provides lifecycle behavior information that schema and syntax alone cannot fully convey.

## 9. Drift Detection and Refresh-Only Mode

Drift detection identifies differences between the accepted configuration and live resources. In Terraform, a normal plan can refresh resource information via providers and propose changes to converge infrastructure back to the declared configuration.

In some situations, teams want to update state to reflect changes that occurred outside Terraform without modifying infrastructure. Refresh-only mode can be used:

~~~bash
terraform plan -refresh-only
~~~

This mode plans updates to state and outputs based on information observed from current resources. To record the results into state, review and apply the corresponding refresh-only plan.

Refresh-only does not automatically revert infrastructure to the configuration in code. It records live state into state. If code still declares old values, a subsequent normal plan may continue proposing changes to bring infrastructure back to that configuration.

Before accepting drift into state, determine whether the out-of-band change was approved. If it was an intentional change, update code so desired configuration and infrastructure reflect the new decision. If it was an unintended change, review a normal plan to restore the agreed configuration.

## 10. Limitations of Plan When Reconciling Infrastructure

Plan is a prediction based on configuration, state, information readable by providers, and data queryable at runtime. It is not a guarantee that infrastructure will stay unchanged until apply.

Several limitations must be understood:

**Information can change after planning.** Another operator or pipeline may modify resources after a plan is generated. When that happens, a saved plan may no longer align with state or the new actual state.

**Read permissions may be incomplete.** If credentials lack permissions to describe certain resources or attributes, the tool may fail to fully observe live state or throw errors while querying.

**APIs may have eventual consistency delays.** Right after a change occurs, some APIs may not immediately reflect new results. A plan run too early might read unsynchronized data.

**Some values are only known during apply.** Data sources or attributes depending on newly created resources may hold unknown values during planning. The plan may display unknown values until execution.

**Plan does not verify full application behavior.** Resources may exist with valid configurations while a database refuses connections, DNS has not resolved, or the app fails health checks. Runtime checks are needed after apply.

**Providers and APIs have specific behaviors.** Whether an attribute can be updated in-place or forces replacement depends on resource type, provider, and platform. Read the specific plan rather than inferring from attribute names alone.

## 11. Validation Workflow in CI/CD

A safe pipeline should divide checks into stages aligned with permissions and risk.

~~~mermaid
flowchart TD
    A["Pull request / code change"] --> B["Format check"]
    B --> C["Init dependencies"]
    C --> D["Validate, lint, policy, security checks"]
    D --> E{"Static checks pass?"}
    E -- "No" --> F["Return error to fix code"]
    E -- "Yes" --> G["Plan with platform read permissions"]
    G --> H{"Plan and drift review"}
    H -- "Needs fixes" --> A
    H -- "Approved" --> I["Environment-based approval"]
    I --> J["Apply with identity having change permissions"]
    J --> K["Runtime checks and observability"]
~~~

A practical sequence:

1. **Pull request:** inspect code diff and assign reviewers.
2. **Format:** run fmt check to keep code consistent.
3. **Init:** initialize providers and modules at locked versions.
4. **Validate:** verify structure and schema.
5. **Lint/policy/security:** catch naming rule violations, risky configs, and policy breaches.
6. **Plan:** use read-only credentials to observe infrastructure and compute changes.
7. **Review:** examine create, update, replace, destroy, drift, and data impacts.
8. **Approval:** require approval based on risk level and environment.
9. **Apply:** use an identity with change permissions to apply the approved plan.
10. **Verify:** check resource state, connectivity, health checks, and operational metrics.

Read credentials and write credentials can be separated to limit permissions. A pipeline for a pull request from an untrusted branch should not automatically receive credentials authorized to modify production infrastructure.

### Saving and Using a Saved Plan

Terraform can save a plan to a file:

~~~bash
terraform plan -out=tfplan
terraform apply tfplan
~~~

This ensures the exact reviewed plan is applied. However, plan files can contain sensitive data or internal configuration values. Store them as sensitive artifacts: restrict access permissions, retention duration, and download methods.

If code, state, inputs, or infrastructure change such that the plan is no longer valid, generate a new plan and review it again. Do not apply an outdated plan solely because it was previously approved.

## 12. Permissions Required for Each Step

Static steps normally do not require cloud access permissions. Plan requires credentials to read the state backend, query resources, and read data sources. Apply additionally requires permissions to create, update, or delete resources.

| Stage | Commonly Needed Permissions | Security Objective |
|---|---|---|
| Format | Read code | Check formatting |
| Validate | Read code and downloadable dependencies | Validate configuration |
| Lint/policy | Read code and policies | Detect violations |
| Plan | Read state and read required resources/APIs | Observe and predict changes |
| Apply | Modify resources and update state | Execute approved changes |
| Runtime verification | Read endpoints, health, and metrics | Confirm service operates |

Do not grant broad write permissions to all steps simply because the pipeline needs to run plan. Using workload identities or short-lived credentials scoped by environment and resource boundaries reduces risk if a check step or pipeline code is exploited.

## 13. Reading Plan Output and Deciding Whether to Apply

When reviewing a plan, do not only check the count of resources changing. Examine the nature of the action and its impact scope.

- **Create:** is it creating the right resource in the right environment?
- **Update in-place:** will it cause restarts, connection drops, or disruption?
- **Replace:** which attribute forces replacement? Is data or are dependencies affected?
- **Destroy:** does the resource contain data, serve traffic, or get used by another system?
- **Drift:** was the out-of-band change approved?
- **Unknown values:** which values are only determined during apply?
- **Dependencies:** is the order of operations appropriate?
- **Policy:** does the change expand permissions or attack surface?

A plan without technical errors may still be unsuitable for operational goals. The decision to apply must rest on change contents, policy, and system context.

## 14. Common Misconceptions

**"Validate passing means deployment will succeed."** Validate checks internal configuration. Cloud APIs, access permissions, quotas, and resource states are only checked in steps that perform corresponding queries or executions.

**"Plan is just advanced syntax checking."** Plan also reads state and queries providers to reconcile live resources, then computes proposed actions.

**"A plan with no changes means the application is healthy."** Plan does not replace health checks, connectivity tests, or business logic checks.

**"Drift is always an error."** Drift is a difference that needs evaluation. It might be an emergency change or valid operational decision not yet reflected in code.

**"Refresh-only fixes drift."** Refresh-only updates state to match actual state; it does not modify cloud resources to match code.

**"A reviewed plan can be used indefinitely."** State, inputs, and infrastructure can change after a plan is created. A plan must remain valid for the state at apply time.

**"Every pipeline needs cloud write permissions."** Format, validate, and many static checks can run without credentials authorized to modify resources.

## 15. Self-Check Questions

When inspecting a pipeline or an IaC change, try answering:

- What do format check and validate verify?
- Why can validate not detect all drift in the cloud?
- How does plan use configuration, state, and provider information?
- What permissions are required to run plan?
- Which resources can be created, updated, replaced, or destroyed?
- Which drift is an unintended change and which was approved?
- Does refresh-only modify state or modify infrastructure?
- Under what circumstances can a plan become stale?
- Why should a saved plan be reviewed before apply?
- Which runtime checks need to run after apply?
- How can read and write permissions be separated across CI/CD stages?

Syntax validation confirms that configuration can be parsed and checked against schemas; live infrastructure reconciliation reveals what the tool intends to do with existing resources. Combining static checks, plan, review, apply, and runtime verification helps teams catch errors early, understand impact before making changes, and maintain consistent infrastructure aligned with the accepted configuration.
