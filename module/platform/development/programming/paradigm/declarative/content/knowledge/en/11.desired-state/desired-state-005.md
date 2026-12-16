# Resource Dependency Graphs and Inferred Execution Order

## Objectives

After this article, you will be able to:

- Explain why a desired-state configuration may be executed in a different order than the order resources appear in the file.
- Model resources and dependency relationships using a Directed Acyclic Graph (DAG).
- Distinguish dependencies inferred from data references from behavioral dependencies that must be explicitly declared.
- Understand how engines build graphs, check for cycles, derive topological orders, and execute independent branches in parallel.
- Distinguish the ordering of create, update, replace, and delete operations.
- Recognize the difference between resource dependencies, readiness states, and reconciliation loops.
- Design, test, and observe graphs to avoid race conditions, redundant dependencies, and convergence failures.

## 1. Why Does Configuration Need a Dependency Graph?

In the desired-state model, operators describe the system state to achieve: which networks must exist, which hosts run applications, which services need addresses, and which policies must be attached to which identities.

A configuration may declare many resources:

- A virtual network.
- A subnet belonging to the virtual network.
- A security group applied to hosts.
- An application host residing in the subnet.
- A database the application needs to connect to.
- A service exposing the application.

These resources are not independent. The host needs the subnet and security group. The subnet needs the virtual network. The application needs database connection details. Creating the host before the subnet exists may fail.

A configuration can list resources in any order. The engine must infer dependency relationships to decide which operations run first.

For example:

~~~text
VirtualNetwork
      |
      v
   Subnet
      |
      +------------------+
      |                  |
      v                  v
Application VM       Database
      |
      v
Application Service
~~~

The graph describes necessary relationships among resources. It helps the engine determine a valid order, detect dependency cycles, and find operations that can run concurrently.

**Execution order is derived from dependency relationships and lifecycle rules**, rather than necessarily following the line order of declarations in the file.

## 2. What Is a Dependency Graph?

A *dependency graph* is a directed graph. Each vertex represents a resource, an operation, or a component the engine must manage. Each edge indicates that one vertex must wait for another vertex to finish a specific condition.

In this article, the edge direction convention is:

~~~text
A -> B
~~~

meaning **B depends on A**; A is a prerequisite and must complete before the corresponding operation of B.

For example:

~~~text
Network -> Subnet -> Instance
~~~

- Network must be created before Subnet.
- Subnet must be created before Instance.

The graph is usually modeled as a DAG (*Directed Acyclic Graph*), a directed graph containing no cycles. A DAG enables determining one or more valid topological orders.

### 2.1. Vertices and Edges

A graph may contain:

- **Resource vertices:** networks, VMs, databases, buckets, services, policies.
- **Operation vertices:** create, read, update, replace, or delete a resource.
- **Dependency edges:** data relationships or ordering conditions between vertices.

Depending on the engine, internal graphs may represent resources at a coarse level or split them into smaller operations. For example, replacing a VM can be represented as creating the new machine, switching references, and deleting the old machine.

Do not assume every tool displays the exact same graph form. A DAG is the shared mental model for understanding how engines orchestrate work.

### 2.2. Data Relationships vs. Ordering Relationships

Two common forms of dependency:

**Data dependency:** B needs a value produced by A.

For example, a host needs a subnet's ID. The engine must obtain the result from A before it can finish configuring B.

**Behavioral dependency:** B must wait for an operation of A to complete even though B does not directly consume any output value from A.

For example, a service should only be deployed after an access policy has been attached to the execution identity. If no data reference expresses this relationship, the configuration may need an explicit dependency declaration.

Data dependencies can usually be inferred automatically by the engine. Behavioral dependencies are easy to miss because they reside in operational requirements or provider side effects.

## 3. Implicit Dependencies Inferred from References

Many Infrastructure as Code (IaC) tools analyze references between resources to construct dependency edges.

Hypothetical example using Terraform-like syntax:

~~~hcl
resource "network" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "subnet" "application" {
  network_id = network.main.id
  cidr_block = "10.20.1.0/24"
}

resource "instance" "application" {
  subnet_id = subnet.application.id
}
~~~

The subnet resource references the network's ID. The instance resource references the subnet's ID. The engine can infer the graph:

~~~text
network.main
    |
    v
subnet.application
    |
    v
instance.application
~~~

The author does not need to order resource blocks in creation sequence. Data references express both the needed values and the execution relationship.

### 3.1. Why Do References Create Dependencies?

Suppose the engine needs to send a request to create a subnet with the `network_id` field. That value only exists after the network is created or read from current state.

Therefore:

1. The engine detects the reference to `network.main.id`.
2. The engine adds an edge from `network.main` to `subnet.application`.
3. During planning, the engine knows the subnet depends on the network.
4. During apply, the subnet creation operation is only ready after the network supplies the needed value.

If the network already exists and its ID is known from state or a data source, the engine still respects the data relationship without necessarily recreating the network.

### 3.2. Values Unknown Before Execution

Some values are only returned by the provider while creating a resource, such as a dynamic IP address or a database endpoint.

During planning, the engine can mark the value as *unknown* while still knowing which resource produces it. Thus, dependency edges can still be built before final values exist.

This is crucial: an engine does not need to know every value in advance to know the dependency order.

### 3.3. References Should Only Express Real Relationships

Do not create artificial references solely to force ordering. If B genuinely needs an attribute of A, reference that attribute. If B merely needs to wait for a hidden side effect of A, use an appropriate explicit dependency mechanism.

References with no business meaning make configuration hard to understand and add unnecessary edges, forcing independent resources to wait for one another.

## 4. Explicit Dependencies When No Data Reference Exists

Sometimes B must wait for A without consuming any output from A. For instance, an application deployment operation needs to wait for a permission policy to be attached to a service account.

In a tool supporting Terraform-like syntax, you can declare:

~~~hcl
resource "policy_attachment" "application" {
  # Attach policy to identity
}

resource "application_service" "backend" {
  # Application deployment config

  depends_on = [
    policy_attachment.application
  ]
}
~~~

The `depends_on` declaration expresses that `application_service` must wait for `policy_attachment` to complete per the engine's semantics.

### 4.1. When Are Explicit Dependencies Needed?

Use them when a genuine ordering condition exists that is not expressed by attribute references, such as:

- Policies or permissions must be attached before subsequent operations use the identity.
- An auxiliary configuration operation must complete before a deployment operation.
- A provider has a documented behavioral dependency.
- A resource must wait for another operation even without consuming direct outputs.

### 4.2. Overly Broad Explicit Dependencies Are Harmful

Adding `depends_on` across many unrelated resources causes:

- Loss of parallel execution opportunities for the engine.
- Longer deployment times.
- Changes in A forcing B to wait even when B is unaffected data-wise.
- Harder-to-read plans because the graph contains edges that do not reflect real relationships.

Only declare explicit dependencies when there is a specific operational reason. Before adding one, identify what would go wrong if B ran before A.

## 5. From Graph to Topological Order

A DAG can have multiple valid execution orders. Engines typically use *topological ordering* to find a sequence where every vertex appears after all its prerequisites.

For example:

~~~text
       Network
       /     \
      v       v
   Subnet   SecurityGroup
      \       /
       v     v
       Instance
           |
           v
       AppService
~~~

Some valid orders:

~~~text
Network
Subnet
SecurityGroup
Instance
AppService
~~~

Or:

~~~text
Network
SecurityGroup
Subnet
Instance
AppService
~~~

Subnet and SecurityGroup both depend on Network, but do not depend on each other. Thus, they can be processed in either order and remain valid.

### 5.1. Vertices Ready for Execution

At any given point, a vertex can execute if all its prerequisites have completed to the state required by the engine.

For example:

- Network completes.
- Subnet is ready.
- SecurityGroup is ready.
- Instance can start creating.

The engine does not need to process the entire graph via a strictly sequential queue. It can pick multiple ready vertices at the same time.

### 5.2. Topological Order Is Not a Single Unique Order

When two resources are independent, multiple topological orders exist. Actual execution order can vary based on:

- How the engine traverses the graph.
- Parallelism limits.
- Provider response times.
- Resources already present in state.
- Outcomes of prior operations.
- System load and API limits.

Therefore, tests should assert required before-after constraints rather than always demanding a single fixed sequence across all resources.

## 6. Parallel Execution of Independent Branches

A major benefit of a DAG is enabling the engine to execute mutually independent vertices concurrently.

In the example above, once Network finishes, Subnet and SecurityGroup can be created in parallel:

~~~text
              Network
                 |
          +------+------+
          |             |
          v             v
        Subnet     SecurityGroup
          |             |
          +------+------+
                 |
                 v
              Instance
                 |
                 v
             AppService
~~~

If executed sequentially, duration approaches the sum of Subnet and SecurityGroup times. If executed in parallel, duration for the two branches approaches the slower branch, plus orchestration overhead.

### 6.1. Parallelism Limits

Engines typically enforce limits on concurrent operations. These limits help:

- Avoid exceeding cloud provider quotas.
- Reduce API or database load.
- Avoid resource contention.
- Ensure stability when deploying many resources.
- Respect tool or environment constraints.

Increasing parallelism does not always speed up deployment. If the provider rate-limits requests or multiple operations contend for the same resource, retries and wait times can increase.

### 6.2. Dependencies Reduce Parallelism

A graph with too many edges has fewer ready vertices at any moment. Unnecessary dependencies reduce concurrency.

When optimizing deployment speed, check whether edges reflect true constraints or were merely added to enforce a familiar ordering.

## 7. Dependency Cycles and How to Handle Them

A graph with a cycle is not a DAG. If A depends on B and B also depends on A, no topological order exists for both.

For example:

~~~text
Database -> Application
    ^           |
    |           v
    +---- Config
~~~

Suppose:

- Database needs configuration generated by Application.
- Application needs Database's endpoint.
- Config in turn needs Application's state.

If these relationships form a real dependency cycle, the engine cannot choose one resource to create first without violating an edge.

### 7.1. Signs of a Cycle

- The engine reports a cycle or dependency cycle.
- No remaining vertex in a component is eligible to start.
- References between resources form a loop.
- A group of resources waits on each other indefinitely.

A cycle can be detected when building the graph or during planning, before the provider performs any changes.

### 7.2. Model-Sound Ways to Break Cycles

Do not arbitrarily delete edges just to make the engine accept the configuration. Review the business relationship:

1. **Split resources:** break a large resource into parts with independent lifecycles.
2. **Split stages:** create foundational infrastructure first, then configure the application in a subsequent step.
3. **Use stable input values:** if one side does not truly need the other's dynamic output, use independently managed configuration or identifiers.
4. **Use a post-create update step:** create resources with minimal config, then update remaining links once both exist.
5. **Shift relationship to reconciliation:** if two controllers can converge gradually, avoid forcing an artificial synchronous creation order.

After making changes, verify that the system still reaches the desired state and introduces no new race conditions.

## 8. Dependency Graphs Across Resource Lifecycles

Graphs do not apply only to resource creation. Engines must also coordinate updates, replacements, and deletions.

### 8.1. Creating Resources

If B needs A, typical creation order is:

~~~text
Create A -> Create B
~~~

A must exist or supply needed values before creating B.

### 8.2. Deleting Resources

When deleting, order is usually reversed:

~~~text
Delete B -> Delete A
~~~

If B uses A, B must be deleted or detached first so dependent resources do not remain referencing a deleted underlying resource.

For example, delete hosts before deleting the subnet the hosts use.

### 8.3. Updating Resources

An update may need to wait for another resource to change. The engine must determine which edges affect update operations, not just creation.

If a Database endpoint changes, Application may need to update its connection config after the new endpoint is available. This depends on the provider and how the application receives configuration.

### 8.4. Replacing Resources

Some changes cannot be applied in-place and require replacing the resource.

Two general strategies exist:

- **Destroy then create:** delete the old resource, then create the new one. May cause downtime.
- **Create before destroy:** create the new resource first, switch dependencies to the new resource, then delete the old one. Can reduce downtime, but requires sufficient quota and avoiding name/address conflicts.

Lifecycle policies and supported capabilities depend on the engine/provider. Not every resource allows old and new instances to exist side by side.

### 8.5. Operation Graphs May Differ from Resource Graphs

A resource-level graph only shows high-level relationships. When planning a replacement, the engine may generate multiple operation nodes:

~~~text
Create new A
     |
     v
Update B to use new A
     |
     v
Destroy old A
~~~

This is why you should not deduce the entire lifecycle solely from resource declaration order.

## 9. Resource Dependency Does Not Equal Readiness State

One of the most important misconceptions is assuming that once resource A is created, service A is ready for B to use.

For example:

- A database instance has been confirmed created by the cloud API.
- Yet the database engine inside is still starting up.
- Schemas have not been migrated yet.
- Users or roles have not been created yet.
- The application cannot connect successfully yet.

A resource-creation dependency edge only guarantees that creating A finished per the provider contract. It does not automatically guarantee all services inside A are healthy.

### 9.1. Distinguishing Milestones

| Milestone | Meaning |
|---|---|
| Declared | Desired configuration describes the resource |
| Accepted | API or engine received the configuration |
| Created | Resource exists per provider-reported state |
| Ready | Resource satisfies defined readiness conditions |
| Converged | Actual state matches desired state within the monitored scope |

If B requires A to be ready, a readiness check mechanism or explicit synchronization condition is needed. A plain create-order edge may not be enough.

### 9.2. Readiness Gates

A readiness gate can check:

- Health endpoint returns success.
- Database accepts connections.
- Migrations have completed.
- Secrets or certificates have been issued.
- Controller reports a Ready condition.
- An initialization job has completed.

Implementation depends on the system. Health checks, wait conditions, init containers, init jobs, or dedicated controllers can be used.

Do not use a fixed sleep as a way to guarantee readiness when actual conditions can be checked. Startup duration varies with load, environment, and service state.

## 10. Desired State and Reconciliation

Desired-state systems generally maintain two views:

- **Desired state:** the state requested by the user.
- **Observed/current state:** the state currently observed in the system.

Controllers or engines compare the two states and perform actions to reduce discrepancy (*drift*).

High-level loop:

~~~text
Desired state
     |
     v
Observe current state
     |
     v
Compare / calculate difference
     |
     v
Determine required actions
     |
     v
Execute or reconcile
     |
     v
Observe again
     |
     +------> continue if drift remains
~~~

In an IaC engine, a graph may orchestrate a single planned apply pass. In controller systems like Kubernetes, reconciliation usually repeats continuously upon events or observation intervals.

### 10.1. Dependency Graphs in Controllers

A controller may need to wait for a referenced resource to exist or check another resource's condition before proceeding. However, Kubernetes does not enforce a simple global ordering based on object order in a manifest.

For example, a Service can be created before a Deployment. The Service exists even without matching Pods; endpoints will be populated once Pods appear and meet conditions. Creating the Service does not necessarily wait for the Deployment to be created.

This illustrates that **resource association relationships are not always creation-order relationships**.

### 10.2. Owner References Are Not Readiness Dependencies

In Kubernetes, owner references express ownership relationships and support garbage collection. They do not guarantee child resources are only created after the owner is Ready, nor do they replace readiness checks.

Distinguish:

- Ownership relationships.
- Reference relationships.
- Ordering dependency relationships.
- Readiness conditions for usage.

These relationships may overlap in certain designs, but they are not synonymous.

### 10.3. Convergence May Happen Across Multiple Passes

A controller can create foundational resources, observe results, and only then create or update subsequent resources. The system may temporarily be in an incomplete state while still converging.

Applications must handle intermediate states, retries, and transient failures. Never assume submitting a manifest once means the entire system is ready.

## 11. Drift and Changes Outside the Planned Graph

Drift occurs when actual state differs from desired state or from the state tracked by the engine.

For example:

- An operator edits a security group directly in the cloud console.
- A VM is deleted outside the IaC system.
- A database config field is manually changed.
- Another controller creates or modifies a shared resource.

When drift is detected, the engine can propose or perform actions to bring state back to desired. Exact actions depend on policy and execution mode.

### 11.1. Drift Can Alter the Plan

A resource the graph expected to exist may actually have been deleted. An output may change value, requiring dependent resources to update.

Thus, the graph does not replace state observation. The engine must combine configuration, stored state, and provider status to determine current operations.

### 11.2. Manual Changes and Ownership

If multiple systems manage the same resource, they may continuously overwrite each other's configurations.

Clarify:

- Which component owns each configuration field.
- Which fields may be changed manually.
- When drift appears, which system has authority to remediate.
- Whether resources should be split or management scopes partitioned.

A desired-state controller can only converge stably when ownership and change-recording rules are clearly defined.

## 12. Failures, Retries, and Execution Safety

A graph can execute partially. If one branch fails, other independent branches may have already completed. Do not assume an entire apply process is an atomic transaction.

For example:

~~~text
Network --------> Subnet --------> Instance
   |
   +------------> SecurityGroup
   |
   +------------> LoggingBucket
~~~

If Instance fails, Network, Subnet, SecurityGroup, or LoggingBucket may have already been created successfully.

The engine must record each operation's result so subsequent runs can resume, update, or recover according to tool capabilities.

### 12.1. Retries and Idempotency

Provider APIs can time out after creating a resource but before the caller receives a response. If retries are unsafe, the system may create duplicates or orphaned resources.

Operations should have stable resource identification and be safe to repeat:

- Use resource identifiers or request tokens when supported by the API.
- Re-read state before recreating.
- Check state after ambiguous timeout errors.
- Do not assume a timeout means the operation did not happen.
- Design controllers so repeated reconciliation does not produce duplicate side effects.

### 12.2. Handling Partial Failures

When an operation fails:

1. Record the error and affected resource.
2. Identify directly or indirectly dependent vertices that must halt.
3. Allow independent branches to continue if the engine and policy permit.
4. Persist state for completed operations.
5. Retry or replan once the root cause is addressed.
6. Check for orphaned resources and drift.

One engine may halt the entire apply upon error; another may complete independent branches. Behavior depends on product and configuration, so do not assume universally.

## 13. Observing Graphs and Execution Order

When deployments are slow or fail, inspect both the graph and operation logs.

Useful information:

- Which vertex depends on which vertex?
- Which edges are inferred from references, and which are explicitly declared?
- Which vertices are waiting on prerequisites?
- Which vertices are running in parallel?
- Duration of each operation and provider wait times.
- Are there cycles or overly broad dependencies?
- Which operation failed and which vertices are impacted?
- Which resources are created but not yet Ready?

### 13.1. Reading Graphs by Critical Paths

A long path through multiple resources can determine the minimum completion time. The longest path by operation duration is typically called the critical path.

For example:

~~~text
Network (2s) -> Subnet (3s) -> Instance (8s) -> Service (4s)
       \
        +-> LoggingBucket (2s)
~~~

LoggingBucket can run in parallel after Network. Yet Service must wait for the chain Network → Subnet → Instance.

If the total dependency chain takes 17 seconds, optimizing LoggingBucket from 2 seconds to 1 second will not noticeably change total completion time. Optimizing along the critical path has greater impact.

This is a useful analysis technique when deployment time needs to be shortened.

### 13.2. Distinguishing Waiting on Dependencies vs. Waiting on Readiness

An operation may be waiting because:

- A dependency has not completed yet.
- The provider is still processing.
- Readiness conditions are not yet met.
- Rate limits or retry delays are active.
- External resources have not converged yet.

Logs should distinguish these causes to avoid fixing the graph when the actual issue is an unready service.

## 14. Testing Dependency Graphs

Testing must verify both graph structure and execution behavior.

### 14.1. Testing Required Edges

For every dependency where B depends on A, verify:

- The graph contains edge A → B.
- Operation B does not start before condition A completes.
- B's data references receive the right outputs from A.

There is no need to assert ordering between two independent resources unless the contract specifies one.

### 14.2. Testing Parallelism

Create two mutually independent branches and verify the engine can run them concurrently within configured limits. Do not assert exact wall-clock timings since system load and providers fluctuate.

### 14.3. Testing Cycles

Construct a model with dependencies A → B → A. Verify the engine reports a cycle or rejects the plan before performing unsafe changes.

After fixing the model, re-verify that data and readiness relationships remain preserved.

### 14.4. Testing Lifecycles

Test separately:

- Creation in prerequisite-before-dependent order.
- Deletion in dependent-before-prerequisite order.
- Replacement with create-before-destroy if supported.
- Output updates triggering dependent resource updates.
- Handling an operation failing mid-way.

### 14.5. Testing Reconciliation and Drift

For controller-based systems:

- Manually create resources to induce drift.
- Delete or edit an attribute outside the controller.
- Verify the controller detects and handles drift per policy.
- Invoke reconciliation repeatedly and verify no duplicate side effects occur.
- Check Ready status and convergence conditions.

### 14.6. Testing Readiness Separately from Dependencies

Simulate a scenario where resource A is created but not yet Ready. Verify B only starts once true readiness conditions are met if business logic requires it.

This is an important test because a graph that creates resources in the right order can still be insufficient to guarantee the application works.

## 15. Common Misconceptions

**"Resources written earlier will be created first."** Not necessarily. Engines typically derive order from the dependency graph and lifecycle.

**"Having a reference always means creating the source resource."** Incorrect. The source may already exist in state or be read from a data source; what matters is that values and dependency conditions are satisfied.

**"More `depends_on` is safer."** Incorrect. Extra edges reduce parallelism, lengthen execution time, and obscure the true dependency model.

**"All independent resources will always run in parallel."** Not guaranteed. Engines have concurrency limits, quotas, rate limits, and provider constraints.

**"If there are no cycles, deployment is guaranteed to succeed."** Incorrect. Providers can fail, quotas can run out, resources may fail to become Ready, or configurations may be invalid.

**"A finished creating means A is ready."** Incorrect. Resource creation and service readiness are two distinct conditions.

**"Kubernetes applies manifests in line order."** Do not rely on this assumption. The API server and controllers process resources asynchronously; relationships between objects do not automatically create global readiness ordering.

**"Owner reference equals dependency."** Incorrect. Owner references serve ownership and garbage collection; they do not guarantee readiness order.

**"If apply fails, all changes are rolled back."** Incorrect. Execution can often complete partially; state, retries, and recovery procedures are required.

**"One topological order is the only correct order."** Incorrect. Multiple orders can be valid as long as all dependency edges are respected.

## 16. Designing and Reviewing a Dependency Graph

When building a desired-state configuration, follow these steps:

1. **List resources and operations:** identify which components are created, updated, replaced, or deleted.
2. **Identify input data:** which resources need outputs or identifiers from other resources?
3. **Draw dependency edges:** use direction A → B when B needs A to complete.
4. **Separate behavioral relationships:** identify ordering conditions that cannot be inferred from data references.
5. **Add explicit dependencies only with reason:** avoid adding edges to force arbitrary ordering.
6. **Verify DAG:** detect cycles and confirm every edge reflects a real constraint.
7. **Evaluate parallelism:** find independent branches and check whether concurrency fits quotas.
8. **Review readiness:** determine whether resources merely need to exist or actually be healthy before use.
9. **Check lifecycle:** verify create, update, replace, and destroy ordering.
10. **Design retries and partial-failure handling:** ensure operations are safe when repeated and observable.
11. **Test graph and convergence:** verify dependency ordering, readiness, drift, and final state.
12. **Inspect the critical path:** optimize branches that determine total completion time rather than just reducing operation counts.

## Conclusion

A dependency graph expresses the prerequisite conditions between resources and operations in a desired-state system. The engine analyzes data references, explicit dependencies, and lifecycle rules to build the graph, check for cycles, and derive topological orderings. Independent branches can run in parallel within resource limits.

Resource creation order does not equal service readiness. In controller systems, reconciliation can span multiple cycles and actual state can converge gradually. Therefore, good design must distinguish dependencies, ownership, readiness, and data relationships; and test ordering, parallelism, partial failures, retries, and drift.

When reviewing a configuration, ask for each edge what data or operational condition justifies it, whether it could be removed safely, and whether B truly needs A to be created or needs A to be Ready. These questions help the graph accurately reflect business requirements, leverage parallelism, and yield predictable deployments.
