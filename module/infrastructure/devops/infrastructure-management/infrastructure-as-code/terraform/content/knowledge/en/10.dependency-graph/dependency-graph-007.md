# Understanding Parallel Execution and Limits Imposed by APIs or Dependencies

**Chapter: Dependency Graph**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph. When a configuration contains many resources, Terraform must determine which operations have to wait for others and which operations can run concurrently. This mechanism directly impacts deployment time, API usage, error recovery, and change safety.

Terraform uses the dependency graph to schedule operations. Nodes whose dependency relationships are satisfied can be processed in parallel, within the run's concurrency limit. However, the number of independent operations is not the only constraint: provider APIs have quotas, providers have their own retry mechanisms and timeouts, and certain dependencies force Terraform to serialize work. Understanding these limits helps choose an appropriate parallelism level and design predictable configurations.

## 1. The Dependency Graph Controls Execution Order

Terraform constructs a Directed Acyclic Graph (DAG) from the configuration and relationships between resources. Each node represents an object or an operation during configuration evaluation and modification. An edge expresses a dependency relationship: if B needs A, Terraform must complete the necessary operation on A before executing the dependent operation on B.

For example, an application needs a VPC, two subnets, and two virtual machines:

~~~text
                 VPC
                /   \
          Subnet A   Subnet B
              |         |
          Instance A Instance B
~~~

Terraform must create the VPC before the two subnets. Once the VPC is ready, the two subnets can be created concurrently because they do not depend on each other. When each subnet is ready, its corresponding virtual machine can be created. The two branches can progress in parallel if no other limit applies.

The dependency graph is not based on the order blocks appear in `.tf` files. Placing resource A before resource B in text does not mean Terraform executes A before B. Terraform determines relationships from attribute references, `depends_on`, modules, and other constraints, then schedules based on the graph.

## 2. Implicit Dependencies Inferred from References

When a resource uses an attribute of another resource, Terraform automatically creates an implicit dependency. This is the preferred approach because the data relationship is expressed directly in the expression.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"
}

resource "aws_subnet" "a" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}

resource "aws_subnet" "b" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.2.0/24"
}
~~~

Both subnets reference `aws_vpc.main.id`, so both depend on the VPC. Terraform does not need an additional `depends_on` for this relationship. Once the VPC is created and its ID is available, the two subnets become operations eligible to run in parallel.

Direct references express both order and the data to be passed. Terraform knows which VPC ID the subnets need, and knows it cannot finish the subnets before that ID is determined.

## 3. Identifying Work That Can Run in Parallel

Nodes with no direct or indirect dependency relationship between them can qualify to run concurrently. In practice, Terraform can process many groups of operations at the same time:

- Creating independent subnets after the VPC is ready.
- Creating multiple independent security groups once their inputs are available.
- Reading multiple independent data sources during planning.
- Deploying modules that do not depend on each other.
- Deleting independent resources when dependency order permits.

For example, the two subnet resources in the previous section both wait on the VPC but not on each other. Once the VPC finishes, Terraform can issue creation operations for both subnets in the same execution phase. If one subnet takes longer, the other branch can still proceed.

Parallelism is an opportunity to shorten deployment time, not a guarantee that every independent operation will start at the exact same instant. Terraform must also respect the parallelism limit, individual node states, provider operations, API quotas, and runner machine resources.

## 4. Example of One Dependent Branch and Two Parallel Branches

The following example creates a VPC, two subnets, and two EC2 instances:

~~~hcl
variable "ami_id" {
  description = "Approved AMI ID for the application"
  type        = string
}

variable "instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_vpc" "application" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "a" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.70.1.0/24"
}

resource "aws_subnet" "b" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.70.2.0/24"
}

resource "aws_instance" "a" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.a.id
}

resource "aws_instance" "b" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.b.id
}
~~~

Logical graph of the example:

1. Terraform creates the VPC.
2. After the VPC is ready, subnet A and subnet B can be created in parallel.
3. Once subnet A is ready, instance A can be created; once subnet B is ready, instance B can be created.

Completion time depends on the slower branch, the allowed parallelism level, and API processing time. Increasing the number of independent nodes does not reduce the duration of a single operation constrained by the API.

## 5. Adjusting Parallelism with -parallelism

Terraform provides the command-line option **-parallelism=n** to limit the number of concurrent operations when walking the graph. The default value is **10**. This option is commonly used with plan, apply, and destroy.

For example:

~~~bash
terraform plan -parallelism=5
terraform apply -parallelism=5
terraform destroy -parallelism=2
~~~

With **-parallelism=5**, Terraform limits concurrent graph operations to a maximum of five during that run. Dependencies are still respected: if a node is not ready because another node has not finished, it will not run merely because there is room in the limit.

Lower parallelism can be helpful when:

- APIs frequently return throttling or rate-limit errors.
- An account or region has low quotas.
- The provider or target service does not handle many simultaneous changes well.
- The system needs reduced load on the control plane during maintenance.

Higher parallelism can shorten duration when there are many independent operations and the API still has capacity. However, increasing the value does not guarantee faster deployment: the API may throttle, the provider may have to retry, or operations may still be serialized by dependencies. Adjust based on measurements and observed errors.

**-parallelism** is a limit at the Terraform run level, not a precise API rate limiter. A single resource operation may invoke the API multiple times, poll status, or retry. Thus, even **-parallelism=1** does not guarantee only one API request at a time.

## 6. API Limits and Throttling

Cloud providers and API services typically enforce limits by account, region, service, request type, or time window. When many operations call the API simultaneously, the system may:

- Reject requests for exceeding the allowed rate.
- Return throttling errors, rate exceeded, HTTP 429, or equivalent messages.
- Temporarily lack capacity to provision additional resources.
- Respond slowly due to queueing or high load.
- Enforce total resource quotas, causing new creation operations to fail even at low request rates.

For example, a single apply might create many security groups, policies, instances, and load balancers at once. Even though the resources are independent in terms of dependencies, the service API can still limit the number of creation operations within a time interval.

Distinguish between two types of limits:

| Limit Type | Meaning | Common Mitigation |
|---|---|---|
| Rate limit / throttling | Number of requests or operations in a time window exceeds threshold | Reduce concurrency, rely on provider retry/backoff, split change batches |
| Service quota / capacity | Total allowed resources or capacity has hit its ceiling | Check quotas, clean up unused resources, or request a quota increase |

Lowering parallelism can ease concurrent request pressure, but it will not solve an exhausted total quota. Conversely, requesting a quota increase will not fix a dependency cycle or an API enforcing a request-rate limit.

## 7. Provider Retries, Backoff, and Eventual Consistency

Terraform delegates specific operations to providers. The provider calls APIs, handles responses, and may wait for the service to finish an asynchronous task. Depending on the provider and resource, the provider may implement retries, exponential backoff, polling, or waiters to handle transient errors and wait for the desired state.

Not every API error is safe to retry. Authentication failures, misconfigurations, permission denials, or exhausted quotas generally require fixing the root cause. Retrying continuously will not make credentials valid or create additional quota.

Another issue is **eventual consistency**. An API may report that a create operation succeeded, yet another read API does not immediately see the object. For example, after creating an IAM policy or permission, another query or service may not observe the change for a brief period.

When encountering this situation:

- Check whether the provider has waiters or retries for the relevant resource and data source.
- Use `timeouts` attributes if supported by the provider resource and default durations are unsuitable.
- Verify actual state via the API or appropriate observability tools.
- Avoid adding `depends_on` solely in hopes of introducing a fixed delay; dependencies only control order, not external system consistency.
- Avoid using fixed sleeps as a default workaround when the provider has a better state-waiting mechanism.

A correct dependency only guarantees that the preceding operation is considered complete by Terraform based on the provider's response. It does not by itself guarantee that all downstream systems have synchronized or all replicas see the change.

## 8. Scoping depends_on Properly

Terraform automatically infers most dependency relationships from references. **depends_on** is used to add behavioral dependency relationships that Terraform cannot infer directly from expressions.

For example, a virtual machine needs to wait for a policy to be attached to an IAM role before initializing its workload:

The configuration snippet below assumes the IAM role and instance profile are already declared elsewhere in the module. Referencing the instance profile creates a data dependency; `depends_on` adds a behavioral dependency on the policy attachment operation.

~~~hcl
resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.application_policy_arn
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

The instance already references the instance profile, but that does not necessarily express that attaching the policy must finish before creating the instance. **depends_on** adds this ordering requirement.

Do not add `depends_on` to every resource just to “be safe.” Unnecessary dependencies reduce the number of nodes that can run in parallel, make plan/apply slower, and can defer data sources to apply. With module-level `depends_on`, the dependency scope can be broad: resources and data sources inside the module depend on resources in the specified module. Only use it when that entire boundary genuinely needs to wait.

## 9. Dependencies in Modules and Data Sources

### 9.1. Modules

Modules can receive data from other resources or modules via input variables. When a module argument references a resource attribute, Terraform infers the corresponding dependency.

~~~hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  vpc_id = module.network.vpc_id
}
~~~

The application module needs the `vpc_id` output from the network module, so Terraform must complete the portion producing that output value before executing dependent operations inside the application module.

If a module must wait for another module for behavioral reasons without a data reference, `depends_on` can be used on the module block. However, module-level dependencies are typically broader than a specific resource reference; consider passing the required output to describe the dependency more precisely.

### 9.2. Data Sources

Data sources are normally read during plan when query arguments are already known. If arguments or dependencies involve a resource that is changing, Terraform may defer reading until apply. Then the data source result and dependent attributes may appear as unknown in the plan.

For example:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.80.0.0/16"
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
~~~

The VPC ID is only available after the provider creates the VPC. Terraform may have to wait for VPC creation to complete before querying subnets. If subnets are created by another step outside this configuration, ensure the API already returns them before the data source reads.

## 10. Dependency Cycles and How to Handle Them

A DAG must contain no cycles. If A depends on B, B depends on C, and C in turn depends on A, Terraform cannot find a valid execution order. In that case, plan usually reports a cycle error.

Example of a circular relationship:

~~~text
Resource A -> Resource B
     ^             |
     |             v
     +---------- Resource C
~~~

Cycles can arise from:

- Two resources referencing each other through attributes.
- `depends_on` declared bidirectionally.
- Module A depending on module B while module B depends on module A.
- Module designs combining two lifecycle stages that should be separated.

How to resolve:

1. Read the cycle message to identify nodes participating in the cycle.
2. Determine which data relationships are mandatory and which were added redundantly.
3. Remove unnecessary `depends_on` declarations; prefer properly directed data references.
4. Split resources or modules into stages if two groups genuinely need information from each other at different times.
5. Use explicit inputs/outputs or managed IDs to establish boundaries between stages.

Do not resolve a cycle by increasing or decreasing parallelism. Parallelism only limits concurrent operations; it does not alter the validity of the graph.

## 11. Ordering During Resource Replacement and Deletion

The dependency graph also controls order when Terraform replaces or deletes resources. If B depends on A, Terraform usually must handle B before deleting A so as not to break existing relationships. Creation order and destruction order can therefore be opposite.

The lifecycle meta-argument **create_before_destroy** can instruct Terraform to create the replacement object before deleting the old object:

~~~hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Depending on dependency relationships, Terraform may propagate create-before-destroy behavior to related dependencies. This mechanism is useful when minimizing disruption, but requires the system to allow two versions to coexist temporarily. If a resource name or quota only allows a single object, creating the new one first may fail.

When reviewing a plan, carefully inspect which resources are newly created, which are deleted, and the expected order. Do not assume that every replacement can happen in parallel or is always zero-downtime.

## 12. Multiple Terraform Runs and State Locking

**-parallelism** limits operations within a single Terraform run. It does not coordinate all other Terraform processes, other pipelines, or operators calling the same APIs.

Distinguish two situations:

- **Same state:** a remote backend supporting locking can lock the state during write operations, preventing two concurrent applies from overwriting each other's state.
- **Different states:** one run may not lock the state of another run, even if both operate on the same cloud account or service. They can still compete for API quotas or modify shared resources.

State locking is not an API rate limiter and does not limit concurrency across an entire cloud account. It only coordinates state access via the backend mechanism. If multiple stacks manage or modify related objects, design clear ownership boundaries and coordination processes.

Do not run multiple concurrent applies against the same state just to save time. With separate states, consider limiting concurrency at the CI/CD level if pipelines share quotas or resources.

## 13. Reading and Visualizing the Graph

Terraform has the **terraform graph** command to export the graph in DOT format. You can use Graphviz to convert DOT into an image, helping view complex dependency relationships.

For example:

~~~bash
terraform init
terraform graph -type=plan > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
~~~

The **dot** command belongs to Graphviz and must be installed separately. Large graphs can contain many internal nodes and dependency edges, so focus on a single module or group of resources when analyzing.

When reading the graph, look for:

- Root nodes on which many branches depend.
- Independent branches that can execute in parallel.
- Dependency edges added by `depends_on`.
- Long dependency chains slowing down the critical path.
- Cycles or circular relationships if the configuration is invalid.

The critical path is the longest chain of dependent operations determining the earliest time a set of changes can finish. Increasing parallelism does not shorten the duration of sequential operations on the critical path; to improve it, reduce individual operation times or redesign dependencies sensibly.

## 14. Tuning Parallelism Based on Operational Data

There is no single optimal parallelism level for every module. You can start with the default, then measure duration and errors in representative runs.

A practical approach:

1. Run plan/apply in a test environment with the default level.
2. Record completion time, number of independent operations, throttling errors, retries, and timeouts.
3. If repeated throttling occurs, decrease concurrency step by step, for example from 10 to 5 then 3.
4. If the API is stable and many independent operations are still waiting due to too low a limit, test stepping up in a controlled environment.
5. Compare both completion time and stability, not just the speed of a single run.
6. Put the appropriate level into the pipeline and continue monitoring as resource scale or quotas change.

Example of lowering concurrency in a pipeline:

~~~bash
terraform plan -parallelism=4 -out="deployment.tfplan"
terraform apply -parallelism=4 deployment.tfplan
~~~

In environments with strict API limits, lower levels can be used. However, if a provider makes many requests per operation or multiple other pipelines call the API concurrently, adjustments are needed across provider, pipeline, and service quotas. Do not use low parallelism as a way to mask configuration or permission errors.

## 15. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Apply is slow despite many resources | Many sequential dependencies or overly broad `depends_on` | Inspect the DAG, remove redundant dependencies |
| API returns throttling errors | Too many concurrent operations or requests | Lower `-parallelism`, check retry/backoff and pipeline limits |
| Resource creation fails due to quota | Total resource limit or capacity reached | Check quotas and request limit increases if needed |
| Data source cannot find newly created resource | API not yet consistent or query runs too early | Use provider waiters/retries, check supported dependencies and timeouts |
| Plan reports a cycle | Resources/modules have circular dependencies | Identify the cycle, remove redundant edges, or split stages |
| Increasing parallelism does not speed up | Long critical path, slow API, or provider retries | Analyze individual operation durations and dependencies |
| Two pipelines cause state conflicts | Writing to the same state or unclear ownership | Use backend locking and coordinate apply schedules |
| Two stacks with different states still hit throttling | Sharing account/service API quotas | Coordinate concurrency at the CI/CD or provider level |
| Replacement causes disruption | Creation/deletion order or naming/quota limits | Review lifecycle, coexistence capability, and rollout plan |

## 16. Pre-Optimization Deployment Checklist

- Are data dependencies expressed through attribute references?
- Is `depends_on` used only for genuinely necessary behavioral dependencies?
- Are any independent branches being serialized by overly broad dependencies?
- Are there API throttling errors, timeouts, or exhausted quotas in provider logs?
- Is the `-parallelism` level suited to the API, provider, and runner?
- Does the provider have appropriate retries, backoff, waiters, or timeouts for the involved resources?
- Can data sources be read during plan or are they deferred to apply?
- Are multiple pipelines or states operating on shared resources and quotas?
- Does the plan have replacements or destroys whose order and coexistence need review?
- Does the graph have cycles or long critical paths that can be redesigned?

## 17. Conclusion

Terraform executes in parallel by walking the dependency graph and processing ready nodes, within the run's concurrency limit. Attribute references create implicit dependencies; **depends_on** adds behavioral relationships that cannot be inferred directly. The more accurately a configuration expresses dependencies, the greater Terraform's opportunity to handle independent branches concurrently.

Parallelism is also bounded by API rate limits, service quotas, provider retries, eventual consistency, wait times, and other runs sharing the system. Use **-parallelism** as a tunable concurrency limit, read the graph to find the critical path, fix cycles at their root cause, and combine state locking with CI/CD coordination. These steps make plan/apply faster where possible while keeping deployments stable and controlled.
