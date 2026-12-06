# Parallel Execution and Sequential Constraints

When applying Infrastructure as Code (IaC), the tool must determine which operations must complete first and which can run concurrently. Creating a network must happen before creating a subnet that depends on it, whereas two independent subnets within the same network can be created in parallel. If every operation is forced to run sequentially, deployments will be slow. If a genuine dependency is omitted, operations may run too early, fail, or produce an inconsistent state.

IaC tools solve this by building a dependency graph from the configuration and managed state. The graph defines valid ordering, while the executor selects ready nodes to run concurrently. Understanding how the graph drives execution helps configuration authors take advantage of parallelism while preserving the constraints needed for correctness and reliability.

In the `DEVOPS_IAC_FUNDAMENTALS` module, this content ties directly into describing dependencies, managing state, and reviewing change plans. Examples use syntax close to Terraform/HCL; exact graphing details and execution limits may vary across IaC tools.

## 1. The Dependency Graph Governs Execution Order

A dependency graph represents operations or resources as **nodes** and prerequisite relationships as **edges**. With the convention that an edge A → B means A must complete before B can start.

In an IaC workflow, a node may represent reading data, creating a resource, updating a resource, invoking a provider, or computing an output. The graph tells the tool:

- which operations cannot start yet because prerequisites are incomplete;
- which operations are ready to execute;
- which groups of operations are independent and can run in parallel;
- the appropriate order when updating or destroying resources.

A valid dependency graph for a normal deployment is a Directed Acyclic Graph (DAG): edges are directed and there is no path returning to the starting node. If dependencies form a cycle, the tool cannot find an execution order that satisfies all constraints.

For example, an application needs a network, two subnets, two servers, and a load balancer:

```mermaid
flowchart TD
    A[Create network] --> B[Create subnet A]
    A --> C[Create subnet B]
    B --> D[Create server A]
    C --> E[Create server B]
    D --> F[Configure target group]
    E --> F
    F --> G[Connect load balancer]
```

After the network is created, the two subnets can be created in parallel. Once each subnet is ready, its corresponding server can be created. The target group configuration step requires both servers, so it starts only after both branches complete.

## 2. Implicit Dependencies Inferred from References

Most IaC tools can automatically infer dependencies when a resource references an attribute of another resource. In Terraform, this is an **implicit dependency**.

```hcl
resource "example_network" "main" {
  cidr_block = "10.80.0.0/16"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  cidr_block = "10.80.1.0/24"
}

resource "example_server" "app" {
  subnet_id = example_subnet.app.id
  size      = "medium"
}
```

In this example:

- `example_subnet.app` references `example_network.main.id`, so the network must be created before the subnet.
- `example_server.app` references the subnet ID, so the subnet must be ready before the server.
- The tool can infer the dependency chain from the references without the author declaring any additional ordering.

Implicit dependencies are usually the most maintainable option because they reflect real data relationships. When an output attribute of resource A is used as an input to B, the reference expression simultaneously passes data and informs the tool of the required order.

Do not replace references with hardcoded platform-assigned IDs if the resources are managed within the same configuration. Hardcoded IDs erase the data relationship, make it difficult for the tool to know B must wait for A, and make configurations less reusable across environments.

## 3. Explicit Dependencies When Relationships Cannot Be Expressed Through Data

Sometimes a resource must wait for another operation even though it does not directly use an output attribute from that operation. In Terraform, an **explicit dependency** can be declared using `depends_on`.

For example, a server needs to wait for an access binding to be created before initialization:

```hcl
resource "example_service_identity" "app" {
  name = "application-identity"
}

resource "example_access_binding" "app" {
  identity_id = example_service_identity.app.id
  role        = "application-runtime"
}

resource "example_server" "app" {
  subnet_id = example_subnet.app.id

  depends_on = [example_access_binding.app]
}
```

The server does not use any attribute of `example_access_binding.app` in its configuration, yet the system requires the access binding to be created first. `depends_on` adds that ordering relationship.

Use explicit dependencies when:

- there is a real operational relationship not expressed through a referenced attribute;
- a resource must wait for a policy, binding, or foundational configuration to be applied;
- you need to clarify an ordering constraint that the tool cannot infer from data.

Do not use `depends_on` to sequence every resource into an arbitrary chain. Overly broad dependencies reduce parallelism, make plans more conservative, and can cause many values to remain unknown until apply time. Prefer direct data references and only add explicit constraints for specific technical reasons.

## 4. How Does the Tool Execute in Parallel?

A DAG can have multiple independent branches. The executor typically tracks the count of incomplete dependencies for each node. Once all dependencies of a node have completed, that node becomes **ready** and can be queued for execution.

General workflow:

1. Parse the configuration and state to build the graph.
2. Identify nodes with zero remaining incomplete dependencies.
3. Run ready nodes within resource limits and the configured parallelism level.
4. When a node finishes, update the dependency status of downstream nodes.
5. Continue until all nodes finish or an error halts the workflow.

For example, once the network finishes, subnet A and subnet B can run concurrently. When subnet A finishes, server A can start even if the subnet B branch is still running. The executor does not necessarily wait for every sibling branch to finish if one branch already satisfies its prerequisites.

### Conditions for Two Operations to Run in Parallel

Two operations can run in parallel when:

- there is no direct or indirect dependency between them;
- they do not modify the same external object in conflicting ways;
- the provider and API allow concurrent requests;
- the execution environment has enough resources such as CPU, memory, and connections;
- operational policies do not require serializing them.

The absence of a dependency edge in the graph only means the tool inferred no ordering constraint. Designers still need to account for external interactions not described in code, such as two operations updating a shared file or modifying the same configuration system simultaneously.

## 5. Parallelism Limits

The number of concurrent operations is usually bounded by the tool, runner, provider, and target platform. With Terraform, the CLI flag `-parallelism=n` caps the number of resource operations executed simultaneously; a common default value is `10`.

Example:

```shell
terraform apply -parallelism=5
```

This command illustrates capping execution to at most five concurrent operations during an apply run. Lowering the limit helps when an API is rate-limited, a provider does not handle high concurrency well, or the runner has limited resources. Raising the limit can shorten execution time when there are many independent branches and the platform can handle the load.

Higher parallelism does not guarantee faster deployments. It can increase:

- concurrent API requests and the risk of hitting rate limits;
- CPU, memory, socket, and bandwidth usage on the runner;
- load on backing services or shared systems;
- the number of operations left mid-flight when an error occurs.

Conversely, setting the limit too low forces independent branches to wait despite having no technical dependency. Choose an appropriate level by measuring duration, observing API errors, and considering platform limits.

`-parallelism=1` can be useful for diagnosing concurrency-related errors or reproducing operation ordering. It is not a long-term fix for a broken graph, missing dependencies, or data conflicts.

## 6. When Is Serialization Necessary?

Some tasks must run sequentially due to data constraints, operational requirements, or external system limits.

| Scenario | Why ordering is needed | How to express or control |
|---|---|---|
| Creating network before subnet | Subnet needs network ID and configuration | Reference network ID in subnet |
| Creating subnet before server | Server needs subnet to exist | Reference subnet ID in server |
| Granting permissions before starting service | Service needs permissions already attached | Reference permission resource or use `depends_on` if no suitable binding attribute exists |
| Migrating data before shifting traffic | New application needs synced data | Separate migration, verification, and cutover steps in the workflow |
| Updating schema before deploying dependent app version | New version requires compatible schema | Orchestrate pipeline in stages with verification conditions |
| Rate-limited API or exclusive operation | Concurrent runs may be rejected or conflict | Limit concurrency, batch operations, or lock at target system |
| Infrastructure changes in a maintenance window | Impact control and operational coordination needed | Use approval gates and deployment schedules |

Not every constraint should be encoded using `depends_on`. When health checks, waiting for data sync, or shifting traffic across multiple systems are needed, a pipeline/workflow may be a better place to orchestrate. The IaC tool's graph should describe dependencies among the resources it manages; higher-level workflows describe deployment stages of the system.

## 7. Ordering During Resource Updates and Destruction

Dependencies affect creation, updates, and destruction. If A must exist before B, creation typically requires creating A before B. During destruction, B typically must be destroyed before A so no resource remains dependent on A.

Example:

```mermaid
flowchart LR
    A[Network] --> B[Subnet] --> C[Server]
    C -. On destroy: before .-> B
    B -. On destroy: before .-> A
```

In Terraform, the tool normally reverses dependency order during destruction to handle dependent objects before the objects they rely on. However, resource replacements can be affected by lifecycle meta-arguments such as `create_before_destroy`. When enabled, the tool attempts to create the replacement before deleting the old instance, if the provider and resource constraints permit.

Before applying a plan that replaces or destroys resources, check:

- which resources will be destroyed or replaced;
- whether any services still depend on those resources;
- whether unique naming constraints or quotas prevent creating the new one before deleting the old one;
- whether data must be backed up or migrated before destruction;
- whether traffic shifting, health checks, or operational approvals are required.

## 8. Dependencies Between Modules and Across Deployments

A module can create multiple internal resources. Another module can take outputs from that module as inputs. When outputs are directly referenced, the tool can infer data flow and the dependency relationship between the two modules.

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source    = "./modules/application"
  subnet_ids = module.network.subnet_ids
}
```

The application module needs the subnet IDs provided by the network module, so the dependency is expressed via inputs. Some tools allow explicit dependencies at the module level, which should be used when modules have an ordering relationship not represented by outputs/inputs.

When two parts of infrastructure are managed by separate states or workspaces, cross-references are not always represented within a single DAG. In such cases, the pipeline must orchestrate deployment runs: apply the foundation first, publish required outputs, and then run the dependent part. You must define how outputs are passed safely and how changes in the source state are handled.

Avoid creating circular dependencies between two states—for example, a network state waiting on application outputs while the application state waits on network outputs. Separate responsibilities, define foundational and application layers, or design a unidirectional data interface.

## 9. Dependency Cycles and Missing Dependencies

### Dependency Cycles

A cycle occurs when A requires B to complete first, B requires C, and C ultimately requires A. No linear ordering can satisfy all those conditions.

```mermaid
flowchart LR
    A[Resource A] --> B[Resource B]
    B --> C[Resource C]
    C --> A
```

When the tool reports a cycle, do not just delete an edge to make the plan run. Identify why the resources need each other and redesign the boundaries:

- split a resource into more independent parts;
- create the foundational resource first and update the dependent part in a subsequent pass if justified;
- use IDs or intermediate outputs to represent a unidirectional data flow;
- separate two states or two modules with different lifecycles;
- remove redundant `depends_on` declarations if they do not reflect a real constraint.

### Missing Dependencies

A missing dependency occurs when the real system requires one operation to finish first, but the configuration does not express it. For example, a server needs a policy attached, yet the configuration creates the role and server separately with no reference or ordering constraint. The two operations can run in parallel; the server starts before permissions take effect and encounters errors.

To resolve:

1. Identify which resource or operation actually needs to wait.
2. Prefer attribute references if a data relationship exists.
3. If no suitable reference exists, declare an explicit dependency with the smallest necessary scope.
4. If waiting for an operational condition rather than just the creation API returning, use health checks or workflow readiness checks.
5. Re-run `plan` and test again to confirm the ordering and verify no new cycles are introduced.

## 10. Dependency Does Not Equal Service Readiness

Completion of a resource creation operation does not always mean the service is ready. The API may return success once a virtual machine is provisioned, while the OS is still booting; a binding may be created yet permissions have not propagated across all services; a database may exist yet data restoration is still incomplete.

IaC graphs generally control the order of resource management operations. They do not automatically verify all health or application readiness conditions. When waiting for actual state is needed:

- use appropriate health checks or readiness probes;
- check endpoints, connectivity, service status, or business conditions;
- configure bounded retries with backoff for transient errors;
- set clear timeouts and error messages;
- proceed to the next step only after readiness conditions are met.

Avoid adding fixed `sleep` commands as the sole method for handling eventual consistency. Fixed waits may be too short in one run and wasteful in another. Checking actual conditions is far more reliable.

## 11. Observing and Optimizing Execution Time

Deployment duration depends not only on the number of resources, but also on the length of the critical path, API response times, and parallelism limits.

The **critical path** is the chain of dependencies with the longest total execution time. Even with many independent resources, a long sequential branch can dictate when the entire deployment finishes. Increasing parallelism does not shorten mandatory sequential work along the critical path.

To optimize:

1. Review logs or execution graphs to find slow-waiting nodes and branches that can run independently.
2. Remove unnecessary explicit dependencies.
3. Split modules along meaningful boundaries while avoiding excessive state and workflow layering.
4. Check API rate limits, quotas, and provider latency.
5. Choose a parallelism level suited to runner capacity and the target platform.
6. Use readiness checks precisely where waiting on a service is needed instead of serializing all resources.
7. Record stage durations to compare after each change.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Hardcoding IDs instead of referencing resources | Tool cannot infer data dependencies | Reference output attributes of the source resource |
| Missing dependency for operational relationships | Two operations run concurrently even though one must wait | Use references or tightly scoped `depends_on` |
| Using `depends_on` on every resource | Graph becomes overly serialized; plans may be less accurate | Only declare justified constraints; prefer implicit dependencies |
| Increasing parallelism to fix ordering errors | Race conditions or missing dependencies persist | Fix the graph and constraints before adjusting concurrency |
| Dropping parallelism to 1 as a permanent fix | Slow deployments and masked root causes | Use only for diagnosis; then fix dependencies or conflicts |
| Treating resource creation success as service readiness | Subsequent steps may run before the service works | Add health/readiness checks and bounded retries |
| Ignoring a dependency cycle by arbitrarily removing an edge | May create wrong ordering or hard-to-reproduce errors | Redesign data flow and resource boundaries |
| Allowing multiple concurrent applies on the same state | Update conflicts or state contention | Use state locking and limit workspace concurrency |

## 13. Recommended Practice Workflow

When designing or reviewing an IaC configuration, follow these steps:

1. List the resources and operations to be performed.
2. Identify input/output data between them and create direct references.
3. Note ordering constraints that cannot be expressed through data.
4. Check the graph for cycles or missing dependencies.
5. Identify independent branches that can run in parallel.
6. Evaluate API limits, quotas, and runner capacity to choose appropriate parallelism.
7. Distinguish resource creation operations from actual service readiness conditions.
8. Review create, update, replace, and destroy order in the plan.
9. Apply via the approval process, then verify state and actual resource status.

## 14. Self-Check

For a system containing a network, subnets, servers, access permissions, and a load balancer, answer:

- Which resources have implicit dependencies through attribute references?
- Are there ordering relationships not expressed via data that require `depends_on`?
- Once the network is created, which operations can run in parallel?
- When should parallelism be limited? How do you distinguish rate limits from missing dependencies?
- Which operations need to wait for service readiness rather than just resource creation?
- If destroying the system, how will dependency order reverse and what data needs protection?
- If a cycle appears, how should resource boundaries or data flows be changed?

When dependencies are accurately modeled and appropriate execution limits are selected, IaC tools can run independent operations in parallel, preserve order for constrained operations, and produce more predictable deployments.
