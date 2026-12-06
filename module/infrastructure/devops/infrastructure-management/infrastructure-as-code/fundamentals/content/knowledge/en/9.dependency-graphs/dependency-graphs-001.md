# Dependency Graphs in Infrastructure as Code

An infrastructure environment typically consists of many interrelated resources. Servers need networks and subnets before being created; load balancers need target groups; DNS records need service addresses or names; applications need permissions and connection details for backing services. If an Infrastructure as Code (IaC) tool executes operations in an improper order, a resource may be created before its prerequisites exist, or a component currently in use may be destroyed too early.

A **dependency graph** represents these relationships so the tool can determine the order of operations, identify tasks that can run in parallel, and detect invalid dependency cycles. Understanding the graph helps learners design configurations that are easy to modify, read deployment plans, and troubleshoot errors when a resource is not yet ready.

## 1. What Is a Dependency?

A dependency is a relationship in which an operation or resource requires another component to exist, be configured, or complete before it can be safely executed.

For example, to create an application server in a private network, the workflow might need to:

- Create the virtual network.
- Create the subnet inside the network.
- Create the necessary routing rules or gateways.
- Create the security group.
- Create the server attached to the subnet and security group.
- Register the server into the load balancer's target group.

If the server is created before the subnet exists, the platform API may reject the request. If the load balancer is configured before the target group is available, some steps may fail or the service may not yet be able to receive traffic.

A dependency expresses an ordering or data constraint. It does not necessarily mean the dependent resource will be operational the moment its prerequisite resource finishes creating. For example, a database creation API may return success before the database finishes initializing and is ready to accept connections.

## 2. What Does a Dependency Graph Represent?

A graph is a collection of **nodes** and **edges**. In IaC, a node typically represents a resource, data source, module, or operation that the tool needs to perform. An edge represents a dependency relationship between nodes.

In this article, the convention is that an edge goes from the prerequisite component to the dependent component:

- A → B means B requires A to be processed first.
- If A → B and B → C, then A must be processed before both B and C.
- If A and B have no dependency relationship, the tool can consider executing them in parallel.

Example of a web application:

~~~mermaid
flowchart TD
    VPC["Virtual network"] --> SUBNET["Application subnet"]
    VPC --> ROUTE["Route table"]
    SUBNET --> VM["Application server"]
    SG["Security group"] --> VM
    ROUTE --> VM
    VM --> TARGET["Target group"]
    TARGET --> LB["Load balancer"]
    LB --> DNS["DNS record"]
~~~

The graph shows the relationships required to create the environment. The network, security group, and route table can be prepared independently if there are no other relationships between them. The server needs the related network components before it is created. The target group needs the server or server registration details; the DNS record can reference the stable name of the load balancer.

The graph allows the tool to determine a valid order without requiring the author to list a fixed sequence of commands for every resource.

## 3. Directed Acyclic Graph (DAG)

Many IaC tools represent dependency relationships using a **Directed Acyclic Graph (DAG)**, which is a graph that is directed and contains no cycles.

- **Directed:** each edge has a direction, expressing the dependency order.
- **Acyclic:** there is no path that starts at a node and returns to that same node by following directed edges.
- **Graph:** a set of nodes and the relationships between them.

A DAG makes it possible to determine an execution order using a topological sort algorithm. There can be multiple valid orders if nodes are independent.

Example:

~~~mermaid
flowchart LR
    A["Create network"] --> C["Create server"]
    B["Create security group"] --> C
    C --> D["Register with load balancer"]
    A --> E["Create database subnet"]
    E --> F["Create database"]
~~~

In this graph, the network and security group can be created in any order if they do not depend on each other. The server is only created after both are ready. The database branch can run in parallel with the server branch if there is no edge connecting them.

A DAG does not force the tool into a single execution order. It defines the constraints; the scheduler chooses a suitable order and can take advantage of independent units of work.

## 4. Implicit Dependencies and Explicit Dependencies

IaC tools commonly support two ways of declaring dependency relationships.

### Implicit Dependency

Implicit dependencies are inferred by the tool from data references between resources. When one resource uses an output attribute of another resource, the tool knows that the resource providing the data must be created or read first.

Terraform example:

~~~hcl
resource "aws_vpc" "app" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.20.1.0/24"
}
~~~

The expression `aws_vpc.app.id` creates a dependency relationship: the subnet needs the VPC ID. Terraform can infer that the VPC must be created before the subnet. The author does not need to declare an extra `depends_on` for a relationship already expressed through a reference.

Implicit dependencies are usually easier to read and more accurate because the data relationship is expressed right where the value is used.

### Explicit Dependency

There are ordering relationships that the code cannot express through an attribute reference. In those cases, the author can declare an explicit dependency using the mechanism supported by the tool.

For example, a server needs an IAM policy attached to a role before starting up. The server configuration might reference the role, but that reference only proves the role exists; it does not necessarily indicate that the policy attachment operation must complete before the server is created.

~~~hcl
resource "aws_iam_role" "app" {
  name               = "web-app-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
~~~

This example illustrates an additional ordering relationship: the server should only be created after the policy attachment has been processed. A complete configuration needs the referenced resources and data sources such as `aws_iam_policy.app` and `aws_iam_instance_profile.app`; the snippet focuses on illustrating the role of `depends_on`.

`depends_on` should be used when there is genuinely an ordering relationship that a data reference cannot express. Overusing explicit dependencies makes the graph tighter than necessary, reduces parallelism, and can make plans more conservative, especially when applied at the module level.

## 5. Creation Order and Destruction Order

The dependency graph affects both resource creation and destruction.

If a server depends on a subnet, the subnet must exist before creating the server. When destroying, the server must be removed before the subnet. Therefore, destruction order is typically the reverse of creation order.

~~~mermaid
flowchart TD
    subgraph CREATE["Creation order"]
      direction TB
      A["Create VPC"] --> B["Create subnet"]
      B --> C["Create server"]
      C --> D["Add server to target group"]
    end
    subgraph DESTROY["Destruction order"]
      direction BT
      D2["Remove server from target group"] --> C2["Destroy server"]
      C2 --> B2["Destroy subnet"]
      B2 --> A2["Destroy VPC"]
    end
~~~

In practice, the tool may have intermediate steps such as detaching volumes, deleting associations, waiting for connections to drain, or handling resource replacements. You should not assume that simply reversing the order of lines in code controls the lifecycle. Read the plan and the dependency relationships the tool actually computes.

Resources with persistent data need separate consideration. Databases or volumes may need to be retained after application servers are destroyed. The dependency graph only describes the ordering the tool knows about; retention and data protection policies must be declared and verified appropriately.

## 6. Leveraging Parallel Execution

An important benefit of a dependency graph is identifying work that can run in parallel.

Suppose an environment needs to create:

- One VPC.
- Two independent subnets in the VPC.
- One security group.
- Two servers, one in each subnet.
- One load balancer.

After the VPC is created, the two subnets and the security group can be created concurrently if there are no additional dependencies. Once the subnets and security group are ready, the two servers can also be created in parallel. The load balancer is configured at the appropriate step with the target resources.

~~~mermaid
flowchart TD
    A["VPC"] --> B["Subnet A"]
    A --> C["Subnet B"]
    A --> D["Security Group"]
    B --> E["Server A"]
    C --> F["Server B"]
    D --> E
    D --> F
    E --> G["Target Group"]
    F --> G
    G --> H["Load Balancer"]
~~~

The tool can execute independent nodes concurrently, within the limits of parallel task settings and the platform API's capabilities. This reduces deployment time, especially when the environment has many independent branches.

Increasing the number of parallel tasks does not always make deployments faster. APIs may rate-limit requests, quotas may be exceeded, some providers may encounter conflicts during concurrent operations, and logs can become harder to read. Concurrency should be tuned according to platform limits and observed errors.

## 7. Data Dependencies and Ordering Dependencies

Not all dependencies are the same.

A **data dependency** arises when a resource needs an output value from another resource. For example, a subnet needs a VPC ID; a DNS record needs the load balancer's hostname.

An **ordering dependency** arises when one operation must complete before another even without directly using an output value. For example, a service needs a policy attachment to complete before the server starts so the server has permission to access a storage service.

A **readiness dependency** relates to whether a service is actually ready for use. A resource may have been successfully created by the API, yet the service is still initializing, syncing data, or waiting on health checks.

Data dependencies are usually expressed through references. Ordering dependencies may require explicit declaration. Readiness dependencies may require health checks, polling, readiness probes, state conditions, or separate verification steps. Having an edge in the creation graph does not automatically guarantee that the service is ready at the application layer.

## 8. Dependencies Between Modules

Modules encapsulate multiple resources into a reusable component. A module can accept inputs and export outputs for other modules to use.

Example:

- The network module creates the VPC and subnets, exporting the VPC ID and subnet IDs.
- The security module creates the security group, exporting the security group ID.
- The compute module takes the subnet IDs and security group ID to create servers.
- The load balancer module takes the target server group information and exports the hostname.

Dependency flow:

~~~mermaid
flowchart LR
    N["Network module"] --> C["Compute module"]
    S["Security module"] --> C
    C --> L["Load balancer module"]
    L --> D["DNS configuration"]
~~~

A module should expose the necessary inputs and outputs while keeping internal details encapsulated. When another module references an output, the tool can infer the dependency relationship between them.

Avoid creating one giant module containing every resource if that couples independent changes together. Also avoid splitting modules so finely that readers struggle to understand the overall architecture. Module boundaries should reflect logical component responsibilities and lifecycles.

## 9. Dependency Cycles

A cycle occurs when a node depends on itself through a chain of relationships.

Example:

~~~mermaid
flowchart LR
    A["Resource A"] --> B["Resource B"]
    B --> C["Resource C"]
    C --> A
~~~

If A needs B before being created, B needs C, and C in turn needs A, no node can be processed first. The graph is no longer a DAG, and the tool typically reports a dependency cycle error.

A practical example can arise when two security groups reference each other: group A needs group B's ID to declare a rule, while group B also needs group A's ID. If each rule is embedded directly inside its corresponding group resource, the configuration can create a circular relationship.

The resolution depends on the provider's resource model:

1. Separate security group creation from rule declaration.
2. Create both groups first so that both IDs are available.
3. Create the rules referencing both group IDs afterward.
4. Re-check the graph to ensure relationships only flow in one direction.

Other approaches include intentionally splitting deployment into stages, passing a stable value as an input, or redesigning module boundaries. Do not arbitrarily add `depends_on` to "fix" a cycle; an extra dependency edge only makes the graph tighter and the loop harder to resolve.

## 10. Hidden Dependencies and Avoiding Race Conditions

A hidden dependency is a real-world relationship that is needed but not expressed in the configuration or inferred by the tool.

For example, a server configuration script assumes that DNS has already been updated and can resolve the database name. If the script only references the server ID without expressing a dependency on the DNS record or DNS readiness condition, the tool may run the script too early.

When two operations have an actual dependency but the graph lacks an edge, they can run in parallel. If the prerequisite operation has not finished, the other operation may fail. This is a form of race condition.

Ways to reduce hidden dependencies:

- Use direct references to outputs instead of hardcoding IDs or names.
- Declare `depends_on` when there is a real ordering relationship without a data reference.
- Add health checks or bounded wait steps when service readiness must be confirmed.
- Place initialization operations inside the responsible resource or module.
- Explicitly document external dependencies such as DNS, secrets, APIs, or shared services.
- Avoid letting scripts rely on undocumented manual steps.

Do not add edges for every imagined relationship. Only declare meaningful dependencies to keep the graph understandable and allow safe parallelism.

## 11. Inspecting the Graph and Reading the Plan

When a deployment encounters ordering errors, or a change cascades across more resources than expected, inspecting the graph helps identify the cause.

With Terraform, you can generate a DOT representation of the graph:

~~~bash
terraform graph
~~~

The output is a graph description in DOT format. It can be rendered into an image using Graphviz if installed in the environment:

~~~bash
terraform graph | dot -Tsvg > dependency-graph.svg
~~~

The graph may contain internal nodes used for computation rather than strictly one node per resource. Therefore, treat it as an analysis aid rather than a complete architecture diagram.

In addition to the graph, read the plan to see the actual actions:

- Which resources will be created first?
- Which resources depend on the outputs of other resources?
- Will any operations replace or delete resources?
- Does one change trigger updates across many dependent resources?
- Which independent tasks can run in parallel?
- Are there dependencies that only appear after expanding modules or data sources?

The plan tells you what the tool intends to do in the current run; the graph helps you understand the overall ordering relationships. The two complement each other.

## 12. Comprehensive Example: Deploying a Three-Tier Application

Suppose a team needs to create an application consisting of a network tier, an application tier, and a data tier.

**Network tier:**

- VPC.
- Two application subnets.
- Two database subnets.
- Route tables and security groups.

**Data tier:**

- Database placed in private subnets.
- Rules allowing application servers to connect to the database port.
- Secret containing credentials provisioned through a secure mechanism.

**Application tier:**

- Application server group.
- Load balancer.
- DNS record pointing to a stable endpoint.

Overall dependency graph:

~~~mermaid
flowchart TD
    V["VPC"] --> SA["Application subnet"]
    V --> SD["Database subnet"]
    V --> RT["Route tables"]
    SA --> APP["Application server"]
    SGAPP["Application Security Group"] --> APP
    SD --> DB["Database"]
    SGDB["Database Security Group"] --> DB
    APP --> TG["Target Group"]
    TG --> LB["Load Balancer"]
    LB --> DNS["DNS record"]
    DB --> SECRET["Secret / app connection"]
    SECRET --> APP
~~~

A reasonable deployment sequence could be:

1. Create the VPC and subnets.
2. Create route tables, associations, and security groups.
3. Create the database and wait for the platform's ready state.
4. Create the secret or reference a provisioned secret.
5. Create the application servers with network details, permissions, and database connection info.
6. Register the servers in the target group and wait for health checks.
7. Configure the load balancer and DNS record.
8. Verify connectivity from the client to the application and from the application to the database.

Some steps can run in parallel if there is no direct dependency. For example, independent subnets can be created simultaneously after the VPC; the database can initialize in parallel with certain application resources if dependencies are properly defined. However, whether the application can start successfully still depends on the database, secret, and network being ready.

When destroying the environment, handle it in reverse order and protect the database or snapshots according to the retention policy. If the database must be preserved, explicitly represent its separate lifecycle rather than letting network or application module destruction inadvertently delete data.

## 13. Dependency Graph Design and Review Checklist

Before applying IaC changes, review the following questions:

- Which resources must exist before each resource?
- Which relationships are inferred from data references?
- Are there ordering relationships not yet expressed in the code?
- Is `depends_on` used at the right scope and only when necessary?
- Are there dependency cycles preventing a valid ordering?
- Which resources can be created in parallel without causing conflicts?
- Are there API rate limits, quotas, or concurrency limits to consider?
- Does resource creation success equate to service readiness?
- Which operations require health checks or readiness conditions?
- When destroying, which resources must be deleted first?
- Are there volumes, databases, or data that must be retained?
- Can module outputs change and affect dependent modules?
- Does the plan trigger unexpected replace or destroy actions?
- If a step fails, how will state and partially created resources be handled?

The dependency graph is the foundation that enables IaC tools to execute changes in a valid order and leverage parallelism. When data, ordering, readiness, and lifecycle relationships are clearly modeled, configurations become easier to read, less prone to race conditions, and safer when deploying or tearing down environments.
