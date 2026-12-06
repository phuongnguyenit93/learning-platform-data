# Translating a Small Infrastructure Request into a Resource Model

An infrastructure request is often described in operational language: "we need an internal service," "no direct Internet access," "the application needs to read a secret," or "logs must be retained for 30 days." To implement this with Infrastructure as Code (IaC), a team must translate those statements into resources, attributes, dependency relationships, management boundaries, and verifiable conditions.

Modeling helps avoid writing code by guesswork. Before choosing resource types or modules, clarify the goals, scope, and constraints. Then list the resources, define input/output data, express dependencies, and review the plan to ensure the model accurately reflects the requirements.

## 1. Start from Requirements, Not Resource Types

Suppose a team receives the following request:

> Deploy a server for the internal API of the `orders` application in the dev environment. The server sits in a private subnet of an existing VPC, with no public IP. Only the internal load balancer is allowed to send traffic to application port 8080. The application needs to read an existing secret from Secret Manager and send logs to CloudWatch. The root disk must be encrypted. Resources need tags identifying the service, environment, and owning team.

This request states the desired behavior but is not yet sufficient to write configuration. You need to ask or confirm:

- Which existing VPC, private subnet, and load balancer security group will be used?
- Which AMI/image is approved? Does the image already include the runtime and log agent?
- Which instance type, disk size, and CPU architecture are appropriate?
- Which secret is read, what is the specific ARN/path, and what permissions does the application need?
- Should a new log group be created? What is the retention period?
- Which outbound endpoints does the server need to reach? Are VPC endpoints available or must traffic go through NAT?
- Who owns the resources and who approves dev environment changes?
- Are there backup, patching, monitoring, or autoscaling requirements outside the initial scope?

Do not fill in values affecting security, cost, or connectivity without justification. If something is unknown, document it as an assumption to confirm and keep it as an explicit input.

## 2. Turn Prose into Verifiable Criteria

Break requirements down into desired outcomes and verification methods:

| Requirement | Technical interpretation | Verification criterion |
|---|---|---|
| Internal API | An EC2 instance running the orders application | Instance is in running state and application is ready |
| Placed in private subnet | Instance uses a private subnet of the existing VPC | Subnet ID is correct; no public IP |
| Only load balancer accesses port 8080 | Ingress rule references the load balancer's security group | Traffic from LB is allowed; other sources are blocked |
| Read one secret | Instance profile has permission to read the exact secret ARN | Workload identity can read the required secret and cannot read others |
| Send logs to CloudWatch | Log group exists and instance has log-writing permissions | Log agent delivers logs; retention is correct |
| Encrypted root disk | EBS root volume has encryption enabled | Encryption attribute is enabled and uses an allowed key |
| Ownership tags present | Resources carry mandatory metadata | Check tags on managed resources |

Criteria should describe observable states rather than merely repeating the original wording. "Secure" or "fast enough" are overly broad goals without thresholds, verification sources, and sign-off owners.

## 3. Classify Mandatory Constraints, Parameters, and Assumptions

A request typically contains three types of information:

- **Mandatory constraints:** no public IP, only LB can access port 8080, encrypted disk, least-privilege secret access.
- **Variable parameters:** AMI ID, instance type, subnet ID, secret ARN, retention, resource names, and tags.
- **Assumptions to verify:** VPC and subnet already exist, LB is already deployed, image has log agent, DNS and outbound endpoints are ready.

This classification determines how items are represented in IaC:

| Type | How to represent |
|---|---|
| Mandatory constraint | Resource argument, validation, policy-as-code, or post-apply check |
| Environment parameter | Input variable or configuration object |
| Shared value managed elsewhere | Input ID/ARN or read-only data source |
| Unverified assumption | Documented explicitly in design and never turned into an implicit default |

Avoid creating boolean variables for every mandatory requirement. For example, if a server must never have a public IP in this module, fix `associate_public_ip_address = false` rather than letting callers toggle it freely. Security constraints should be enforced at the appropriate layer.

## 4. Build the Required Resource Inventory

From the sample request, an initial resource inventory can be constructed:

| Resource | Role | Managed in this module? |
|---|---|---|
| VPC | Foundational network | No, use existing VPC ID |
| Private subnet | Server deployment location | No, use provided subnet ID |
| Load balancer and security group | Internal entry point | No, accept security group ID as input |
| Application security group | Allow traffic only from LB on port 8080 | Yes |
| IAM role and instance profile | Server runtime identity | Yes |
| IAM policy to read secret | Grant access to exact secret ARN | Yes |
| CloudWatch log group | Store application logs | Yes, if app team owns log group lifecycle |
| EC2 instance and root volume | Run the application | Yes |

This list helps define module boundaries. The application module should not recreate the VPC or load balancer if those components are managed by a platform team. Passing IDs from existing resources clarifies dependencies without creating overlapping ownership.

## 5. Identify Dependency Relationships

A resource model is not just a flat list of resources. Ordering and data relationships between them must be shown.

```mermaid
flowchart TD
    VPC[Existing VPC] --> SUBNET[Existing private subnet]
    LB[Existing load balancer SG] --> APP_SG[Application security group]
    SUBNET --> EC2[EC2 application]
    APP_SG --> EC2
    ROLE[IAM role] --> PROFILE[Instance profile]
    SECRET[Existing secret ARN] --> SECRET_POLICY[Policy to read secret]
    ROLE --> SECRET_POLICY
    LOG[CloudWatch log group] --> LOG_POLICY[Policy to write logs]
    ROLE --> LOG_POLICY
    PROFILE --> EC2
    SECRET_POLICY --> EC2
    LOG_POLICY --> EC2
```

In Terraform, referencing another resource's attribute usually creates an implicit dependency. For example, `subnet_id = var.private_subnet_id` is an externally supplied input; Terraform does not know how to create the subnet and does not manage its lifecycle. `iam_instance_profile = aws_iam_instance_profile.app.name` creates a dependency between the instance and the instance profile.

Only use `depends_on` when a necessary relationship cannot be expressed through data references. Avoid scattering `depends_on` everywhere because it complicates the dependency graph and can make plans less accurate.

## 6. Choose Module and State Boundaries

A good module encapsulates a meaningful capability. In this example, the `internal-app-instance` module can be responsible for creating the instance, security group, runtime role, log group, and related policies. The VPC, subnet, and load balancer are external dependencies.

Example structure:

```text
infra/
  modules/
    internal-app-instance/
      main.tf
      variables.tf
      outputs.tf
  environments/
    dev/
      main.tf
      backend.tf
      terraform.tfvars
```

The `environments/dev` root module calls the module and provides the foundational infrastructure IDs. The dev root module's state should be isolated by environment and backend key. Do not put systems with different lifecycles, ownership, or blast radii into the same state just because they belong to one application.

If the VPC and load balancer are managed in another state, the application module simply consumes outputs or input IDs. Splitting state requires accounting for deployment order and output read permissions, while avoiding circular dependencies between root modules.

## 7. Design Inputs and Outputs

Inputs should represent values callers actually need to decide. Do not expose every provider attribute as a variable if it does not need customization.

Example `variables.tf`:

```hcl
variable "name" {
  description = "Workload name"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "vpc_id" {
  description = "ID of the existing VPC"
  type        = string
}

variable "private_subnet_id" {
  description = "ID of the approved private subnet"
  type        = string
}

variable "load_balancer_security_group_id" {
  description = "Security group of the internal load balancer"
  type        = string
}

variable "ami_id" {
  description = "Tested and approved AMI"
  type        = string
}

variable "instance_type" {
  description = "Approved instance type sizing"
  type        = string
  default     = "t3.small"
}

variable "secret_arn" {
  description = "ARN of the secret the workload is permitted to read"
  type        = string
}
```

Outputs should publish values needed by the root module or verification steps, such as instance ID, private IP, and security group ID. Never output passwords, tokens, or private keys. If an output may contain sensitive data, mark it `sensitive` and still protect the state/backend.

## 8. Model Core Resources in HCL

The snippets below illustrate how to map part of the request to AWS resources. This is the core for learning how to model, not a complete production module; provider configuration, outbound rules, logging agent, AMI bootstrap, and organizational policies must be added before real deployment.

### 8.1. Security Group for the Application

```hcl
resource "aws_security_group" "app" {
  name        = "${var.name}-${var.environment}-app"
  description = "Allow application traffic only from the internal load balancer"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Application traffic from internal load balancer"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  tags = {
    Name        = "${var.name}-${var.environment}-app"
    Service     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
```

Ingress references the load balancer's security group rather than opening port 8080 to the entire Internet. Verify that the load balancer actually sits within the approved network design and can reach the instance.

The example omits egress rules. In a real configuration, identify required outbound destinations such as Secret Manager, CloudWatch Logs, DNS, and dependent services. Prefer VPC endpoints or restricted network destinations; avoid opening all outbound traffic without an explicit requirement and review.

### 8.2. Runtime Role Reading Only One Secret

```hcl
resource "aws_iam_role" "app" {
  name = "${var.name}-${var.environment}-runtime"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "read_secret" {
  name = "read-one-secret"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue"]
      Resource = var.secret_arn
    }]
  })
}

resource "aws_iam_instance_profile" "app" {
  name = "${var.name}-${var.environment}-profile"
  role = aws_iam_role.app.name
}
```

The policy grants `GetSecretValue` only for a single ARN. If the secret is encrypted with a customer-managed KMS key, `kms:Decrypt` permission on the exact key and corresponding key policy may be needed. Do not pass secret values into Terraform variables or user data; the instance should use its instance profile to read the secret at runtime.

### 8.3. Log Group and Log-Writing Permissions

```hcl
resource "aws_cloudwatch_log_group" "app" {
  name              = "/apps/${var.environment}/${var.name}"
  retention_in_days = 30

  tags = {
    Service     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_iam_role_policy" "write_logs" {
  name = "write-application-logs"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ]
      Resource = "${aws_cloudwatch_log_group.app.arn}:*"
    }]
  })
}
```

The IAM policy references the log group's ARN, so Terraform understands the dependency between the log group and policy. Verify that the agent on the AMI can create log streams and ship logs in the right format; creating a log group does not install or configure the agent.

### 8.4. EC2 Instance

```hcl
resource "aws_instance" "app" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = var.private_subnet_id
  vpc_security_group_ids      = [aws_security_group.app.id]
  iam_instance_profile        = aws_iam_instance_profile.app.name
  associate_public_ip_address = false

  metadata_options {
    http_tokens = "required"
  }

  root_block_device {
    encrypted = true
  }

  tags = {
    Name        = "${var.name}-${var.environment}"
    Service     = var.name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  depends_on = [
    aws_iam_role_policy.read_secret,
    aws_iam_role_policy.write_logs
  ]
}
```

The instance has no public IP assigned and requires IMDSv2. The root volume is encrypted. `depends_on` ensures the role policies are attached before creating the instance; in practice, IAM propagation can still take time, and bootstrap logic must handle retries.

If the organization requires a customer-managed KMS key, add a key ARN input and configure encryption accordingly. Do not assume `encrypted = true` always selects the right key under organizational policy.

## 9. Identify Inputs, Data Sources, and Module-Owned Resources

When turning requirements into a model, choose the right way to reference resources:

- **Input variable:** use when the caller supplies a confirmed value or identifier, such as subnet ID and load balancer security group ID.
- **Data source:** use when the module needs to read information from the provider without owning the resource lifecycle, such as querying a subnet by ID or fetching details of an existing AMI.
- **Managed resource:** use when the module is responsible for creating, updating, and deleting the resource, such as the application security group and EC2 instance.
- **Output:** use to publish results needed by the calling module or verification steps, such as instance ID and private IP.

Do not create a managed resource for a VPC already managed by a platform team. Likewise, do not use a data source merely to bypass clarifying ownership if the resource genuinely belongs to the module's responsibility. Ownership boundaries must be explicit.

## 10. Review State and Resource Lifecycle

The dev root module's state will manage the resources created by the application module. Passed-in foundational resources such as the VPC, subnet, and load balancer security group remain in another state or management system.

Before deploying, confirm:

- Separate backend and key for the dev environment.
- CI identity has read/write permissions for the right state and lock.
- Provider permissions are scoped only to resources within the application's boundary.
- Backup and protection procedures for state, as state may contain sensitive attributes.
- Who is allowed to destroy the instance, role, security group, and log group.
- Whether log retention aligns with operational and compliance requirements.

Do not share a single state across dev and production merely to reuse a module. The same module can be called from multiple root modules, each with its own state and parameters.

## 11. Run Checks and Review the Plan

After writing configuration, run checks against the proper root module and environment:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

These commands verify formatting and configuration validity; they do not prove resources can be created successfully in the cloud. For an actual plan, initialize the right backend and use approved identities and parameters:

```bash
terraform init
terraform plan \
  -var-file="terraform.tfvars" \
  -out="dev.tfplan"
```

Review the plan against each requirement:

- Only expected resources within module scope are created.
- Instance belongs to the right private subnet and has no public IP.
- Security group allows port 8080 only from the LB security group.
- IAM policy reads only the exact secret ARN and writes only to the right log group.
- Root volume enables encryption and metadata service requires tokens.
- No foundational or out-of-scope resources are destroyed or replaced.
- Outputs do not expose secrets.

A plan is a projection, not proof that the system works. A saved plan may contain sensitive data; store it in an access-controlled artifact store and apply the exact reviewed artifact.

## 12. Post-Deployment Testing

After apply, verify actual state using the criteria translated from the initial requirements:

| Check | How to verify |
|---|---|
| Instance in right subnet | Check subnet ID via provider/API |
| No public IP | Check public IP attribute and Internet reachability |
| Only LB can connect | Check security group rules and test connectivity from allowed/blocked sources |
| Secret access | Use instance profile to read the target secret; confirm reading other secrets is denied |
| Log delivery | Check log stream and new events in the log group |
| Disk encryption | Check root volume encryption and key used |
| Application readiness | Health/readiness endpoint and smoke test via internal LB |
| Metadata | Check mandatory tags on resources |

When testing secret access, never print secret values to logs or terminals. Simply verify the application can read the value and use it as required. For connectivity tests, verify both allowed and blocked paths.

## 13. Assessing Drift and Unintended Changes

After deployment, actual resources may be modified via the console or another tool. Run plans periodically to detect discrepancies, while distinguishing unauthorized drift from attributes managed by runtime controllers.

For example:

- If someone opens ingress from `0.0.0.0/0`, the plan may propose deleting that rule; inspect audit logs and revert per procedure.
- If an autoscaler manages instance counts, Terraform should not continuously overwrite desired capacity; attribute ownership must be delineated.
- If a team manually swaps an AMI or instance type, the decision to keep or revert it must be codified and reviewed.

The resource model must be updated when requirements change intentionally. Avoid broad `ignore_changes` rules to hide diffs that are not yet understood.

## 14. From Requirements to Resource Model: Practical Workflow

You can apply the following workflow to a small infrastructure request:

1. **Rewrite requirements:** express desired outcomes in verifiable statements.
2. **Clarify scope:** environment, account/project, region, data, and related systems.
3. **Classify information:** mandatory constraints, variable parameters, and assumptions to confirm.
4. **Build inventory:** distinguish existing resources from resources to create.
5. **Select resources:** map each requirement to a resource, data source, input, or output.
6. **Define ownership:** which tool is allowed to write each resource/attribute.
7. **Map dependencies:** show which resources must exist first and what data flows between them.
8. **Choose module/state boundaries:** group resources sharing responsibility and lifecycle.
9. **Write HCL:** declare minimal necessary inputs, resources, policies, and outputs.
10. **Check the plan:** verify actions and attributes align with requirements.
11. **Test post-apply:** verify state, connectivity, permissions, and application behavior.
12. **Document operations:** record owners, backend, drift detection method, and change workflow.

## 15. Worksheet Template for Modeling New Requests

Before writing HCL, you can fill out this table:

| Question | What to record |
|---|---|
| Business goal | Service or capability to deliver |
| Environment/scope | Account, project, region, dev/staging/production |
| Mandatory constraints | Network, IAM, encryption, availability, data retention |
| Parameters | Sizing, counts, IDs, names, endpoints, retention |
| Existing infrastructure | VPC, subnet, identity, DNS, registry, shared services |
| Resources to create | Resource types and rationale |
| Dependencies | Ordering relationships and inputs/outputs between components |
| Owners | Service owner, resource owner, data owner, and approver |
| Management tool | Terraform, GitOps, Ansible, controller, or other tool |
| State/backend | Root module, state key, read/write permissions, and backup |
| Plan criteria | Allowed actions, actions requiring review/blocking |
| Testing criteria | How to verify resources, security, connectivity, and behavior |
| Drift handling | How to detect and decide whether to keep or revert changes |

The worksheet does not replace detailed design, but surfaces unanswered questions early before decisions are encoded into HCL.

## 16. Common Mistakes When Translating Requests into Resource Models

| Mistake | Consequence | How to improve |
|---|---|---|
| Writing HCL straight from vague prose | Implicit assumptions on networking, permissions, or cost | Clarify criteria and inputs first |
| Recreating existing foundational resources | Duplication or ownership conflicts | Inventory and pass IDs/data sources |
| Putting everything into one large module | Hard to reuse and hard to review | Draw boundaries by capability/lifecycle |
| Not mapping dependencies | Wrong ordering or broken references | Build dependency graph and use resource references |
| Opening broad ingress/egress for convenience | Increases attack surface | Restrict sources, destinations, protocols, and ports |
| Passing secret values into Terraform unnecessarily | Secrets may appear in plans/state | Use secret references and workload identity |
| Only running `terraform validate` | Unknown whether plan replaces/destroys resources | Review plan and run post-apply checks |
| Not defining the state owner | Multiple tools might write the same resource | Pick one authoritative writer |
| No post-apply criteria | Resources exist yet service fails to function | Write smoke tests and acceptance criteria |

## 17. Model Completion Checklist

- [ ] Requirements have been converted into verifiable technical criteria.
- [ ] Mandatory constraints, parameters, and assumptions are clearly classified.
- [ ] Existing infrastructure is separated from resources to be created.
- [ ] Every resource has a clear role and owner.
- [ ] Dependency graph expresses required relationships.
- [ ] Inputs/outputs contain only information needed by module callers.
- [ ] Secrets are referenced safely and permissions are scoped.
- [ ] State/backend is isolated by environment and ownership.
- [ ] Plan contains no unexpected actions or unexplained replacements.
- [ ] Policy, network, IAM, encryption, and tagging are verified.
- [ ] Post-apply criteria cover resources, connectivity, and application behavior.
- [ ] Drift tracking and post-deployment change workflow are established.

Translating a small infrastructure request into a resource model is the process of clarifying intent before picking tools and resource types. When a request is broken down into constraints, parameters, resources, dependencies, ownership, and testing criteria, IaC code accurately reflects the system to be built. Planning and post-apply verification validate that model before and after touching real infrastructure.
