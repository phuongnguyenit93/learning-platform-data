# Analyzing the impact of resource counts, data sources, and the dependency graph

Terraform execution time depends on more than HCL line count. A configuration with just a few resource blocks—where each block creates hundreds of instances—can still require many provider reads and writes. A configuration with few resources but many data sources querying remote APIs can also be slow. Conversely, a large configuration with many independent branches sometimes runs faster than a small one with a long dependency chain.

To optimize effectively, view Terraform as a graph of operations. Resources and data sources generate the operations to execute; dependency edges dictate which operations must wait for others; providers and cloud APIs determine latency, rate limits, and concurrency capacity. State, backend, module boundaries, and input declarations also shape the scope of work.

This lesson explains the impact of resource counts, data sources, and dependency graph structure; shows how to spot bottlenecks, eliminate redundant queries, control concurrency, design modules/state, and measure performance before and after optimization. The goal is to shorten plan/apply cycles while preserving accuracy, traceability, and change safety.

## 1. Timing model of a Terraform run

A Terraform run typically goes through several stages:

1. Initialize the working directory, backend, and providers.
2. Read HCL configuration, modules, and dependencies.
3. Read current state.
4. Refresh resources and evaluate data sources as needed.
5. Build the graph and compute changes.
6. Execute planned operations during apply.
7. Write state and complete backend operations.

Not every command executes all steps to the same degree. `terraform init` mainly prepares the backend, providers, and modules; `terraform plan` reads state, calls providers to refresh/read data, and builds the plan; `terraform apply` performs changes and updates state.

Runtime can be dominated by:

| Component | Potentially expensive work |
| --- | --- |
| Resource instance count | Refreshing, reading attributes, computing diffs, and running create/update/delete |
| Data sources | API queries, pagination, filtering, and waiting on dependencies |
| Dependency graph | Waiting on upstream operations and concurrency limits |
| Provider/API | Network latency, throttling, retries, and timeouts |
| State/backend | Reading, locking, writing state, and data transfer |
| Init/dependencies | Downloading providers, modules, and checking versions |
| Expressions/configuration | Evaluating locals, expressions, dynamic blocks, and outputs |

Therefore, resource count is only one indicator. To identify the root cause, measure init, plan, and apply times separately alongside API call counts, retries, and dependency graph shape.

## 2. A resource block does not equal a single resource instance

One resource block can create one or multiple instances. The instance count depends on `count` or `for_each`.

Example:

```hcl
resource "aws_instance" "worker" {
  count         = 20
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

This single block creates 20 resource instances. When Terraform manages many instances, it tracks every address in state and may call the provider to refresh each object. The actual number of API calls depends on the provider, resource type, and how the service API works; do not assume every instance always corresponds to exactly one HTTP request.

Large resource instance counts can increase:

- Refresh time and status reads from the cloud.
- State size and data volume handled by the backend.
- Graph node count and diffs to evaluate.
- Create/update/delete operations during apply.
- Likelihood of hitting provider/API quotas or rate limits.
- Plan review time and risk of overlooking important changes.

Nested blocks like `ebs`, `network_interface`, or `ingress` are typically attributes within a single resource and do not create independent resource instances. `dynamic` blocks generate nested block configurations; they do not create a separate Terraform resource graph node per element.

## 3. Choosing count or for_each to manage resource collections

`count` is appropriate when instances can be stably identified by index or when quantity is the primary goal. `for_each` is appropriate when each object has a stable key and distinct configuration data.

Example using a map with `for_each`:

```hcl
variable "workers" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))
}

resource "aws_instance" "worker" {
  for_each = var.workers

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id
}
```

Instance addresses look like `aws_instance.worker["batch-a"]`. Map keys identify objects meaningfully. If an item is removed from the middle of a list using `count`, subsequent element indices shift and can cause unexpected diffs or replacements. With `for_each`, remaining elements keep their addresses as long as their keys stay unchanged.

Optimizing resource addressing mainly reduces churn and makes plans easier to understand; it does not eliminate the refresh cost of managed instances. Avoid building map keys from unstable data or values only known after apply.

## 4. Resource count and refresh cost

During plan, Terraform normally refreshes managed resources to compare state against remote infrastructure. A resource may require one or multiple read operations depending on the provider. Some providers batch attributes into a single API call; others require supplemental queries.

As resource counts grow, monitor:

- Which resources have slow read APIs.
- Which resource types are refreshed most frequently.
- Which APIs return large payloads or require pagination.
- Whether multiple resources read the same shared object.
- Whether resources exist in state that no longer need management.

Do not remove resources from configuration just to speed up plans if Terraform still needs to manage their lifecycle. If a resource falls out of scope, follow a controlled handoff or state removal workflow per ownership design.

## 5. Data sources add read work

Data sources let Terraform query information from providers, such as looking up VPCs, subnets, AMIs, images, IAM policies, or account details. Data sources are usually read during plan when their arguments are known. If arguments depend on values only available after apply or on pending dependencies, Terraform may defer reading until apply.

Example:

```hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}
```

Data sources call providers to locate results. Broader filters can cause the API to return more objects; the provider may need to paginate or perform extra filtering steps. A data source searching by a generic name can be slow and risk matching unintended results.

Narrow queries using owner, ID, tags, region, status, and meaningful attributes. When a stable ID is already known and fits the workflow, consider passing the approved ID rather than running a broad search on every plan.

## 6. Distinguishing reference count from query count

When a data source is declared once, multiple resources or modules can reference its result. Using the same data source attribute in multiple places does not mean each reference triggers a new API query.

Conversely, if multiple child modules each declare identical data sources, Terraform may evaluate multiple blocks and trigger extra provider reads. This commonly occurs when every module looks up the VPC, subnet, zone, or image even though the root module already holds that information.

A clean pattern is to read shared data in the root module and pass results via inputs:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

module "service_a" {
  source = "./modules/service"
  vpc_id = data.aws_vpc.shared.id
}

module "service_b" {
  source = "./modules/service"
  vpc_id = data.aws_vpc.shared.id
}
```

This example shows two modules receiving the same VPC ID from a single data source. Centralize queries at the root only when modules truly share the same object and permission scope. If each module needs different data, keep separate data sources with specific filters rather than building a hard-to-control generic lookup.

## 7. Data sources can make plan values unknown

If a data source can only be read after a resource changes, its return values may be unknown during plan. Terraform will display affected attributes as unknown until apply.

For example, a data source depending on a newly created resource or having `depends_on` pointing to a resource group may be deferred because it must wait for that resource to be created/updated first.

This can cause:

- Plans displaying many unknown values.
- Certain diffs only becoming clear after apply.
- Extra wait steps in the dependency graph.
- Harder impact review before deployment.

Do not add dependencies to a data source unless a real relationship exists. If a query only requires a known input, pass that input directly so Terraform can read it early during plan.

## 8. Understanding the dependency graph

Terraform constructs a directed graph to determine operation ordering. Nodes represent resources, data sources, module expansions, provider configurations, and related steps. Edges represent that one operation needs the result of or must wait for another.

When two branches have no dependency, Terraform can execute them in parallel up to concurrency limits. When a dependency exists, downstream nodes must wait for upstream nodes to finish.

Graph example:

```mermaid
flowchart TD
  V[VPC] --> S[Subnets]
  V --> G[Security groups]
  S --> A[Application instances]
  G --> A
  S --> L[Load balancer]
  G --> L
  A --> T[Target registration]
  L --> T
```

The VPC is upstream of subnets and security groups. Those two branches can run independently once the VPC is ready. Instances and the load balancer depend on their respective inputs. Target registration must wait for both instances and the load balancer.

The graph explains why an operation has not started even when the provider can run more tasks concurrently: it may be waiting on a dependency.

## 9. Graph depth and the critical path

Graph depth is the length of the longest dependency chain. A long chain forms a critical path that downstream operations must wait through.

Sequential chain example:

```mermaid
flowchart LR
  A[Network] --> B[Cluster]
  B --> C[Node group]
  C --> D[Controller]
  D --> E[Workload]
  E --> F[Verification]
```

Even if each individual operation is fast, total time accumulates because each step waits on the previous one. Increasing `-parallelism` cannot speed up a mandatory sequential chain like this.

In contrast, a graph with many independent branches can leverage concurrency:

```mermaid
flowchart TD
  A[Network ready] --> B[Database]
  A --> C[Cache]
  A --> D[Queue]
  A --> E[Monitoring]
  B --> F[Application]
  C --> F
  D --> F
```

Database, cache, queue, and monitoring can be deployed in parallel once the network is ready. The application must wait for the services it actually uses.

## 10. Using references to create precise dependencies

When a resource uses an output or attribute of another resource, Terraform infers the dependency automatically.

```hcl
resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.private_subnet_cidr
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.private.id
}
```

The instance references the subnet ID, so Terraform knows the instance must wait for the subnet. This is a narrow, accurate dependency: the instance does not have to wait on every other resource in the network module if it does not use them.

Prefer explicit attribute references over `depends_on` whenever possible. References both pass data and express the actual relationship in the graph.

## 11. Using depends_on when dependencies cannot be inferred from data

`depends_on` is appropriate when an ordering requirement exists but no output attribute is referenced directly. For example, a workload may need an IAM policy or permission configuration created first, even if HCL does not reference the policy attachment's attributes.

```hcl
resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.policy_arn
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
```

This example shows an additional ordering constraint: the instance is created only after the policy attachment completes. Verify that the resource genuinely needs to wait on the policy; dependencies should not be added just to make plans look tidy.

Overly broad `depends_on` declarations can force many nodes to wait unnecessarily. This reduces independent branches and lengthens the critical path.

## 12. Avoiding module-level depends_on when unnecessary

A module-level `depends_on` creates a dependency between entire modules and can delay many resources and data sources inside the dependent module. If an application module only needs subnet IDs and a security group ID, passing those specific outputs usually builds a much cleaner graph than making the whole application module wait on the entire network module.

Good design:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_ids        = module.network.private_subnet_ids
  security_group_id = module.network.application_security_group_id
}
```

In this example, input/output bindings create specific dependencies. Adding `depends_on = [module.network]` is unnecessary when those references already express the required ordering.

Use module-level `depends_on` only when a real dependency cannot be expressed via inputs/outputs. Afterward, inspect the graph to verify unrelated data sources or resources are not being delayed.

## 13. Detecting and resolving dependency cycles

A graph must be sortable into an execution order. If A needs B and B also needs A, Terraform cannot determine which node runs first.

Design example that creates a cycle:

```text
Module A requires an output from Module B
Module B requires an output from Module A
```

Common causes:

- Two modules reference each other's outputs.
- `depends_on` is added in both directions.
- One module creates a resource the other needs to initialize its provider, while that provider is needed by the first module.
- A data source is forced to wait on a resource that itself depends on that data source.

How to resolve:

1. Identify the two nodes and edges forming the cycle from Terraform's error message.
2. Locate the inputs/outputs causing mutual dependency between modules.
3. Extract shared components into a third base module or resource.
4. Make dependencies strictly unidirectional.
5. Pass data via explicit inputs.
6. Run plan in an appropriate environment to confirm the graph is valid.

Do not break cycles by arbitrarily deleting a dependency if the resource genuinely requires that ordering. Fix the design so dependencies accurately reflect operational order.

## 14. Modules do not automatically make Terraform faster

Modules provide reuse and encapsulate configuration interfaces. They do not automatically reduce resource instance counts, API calls, or dependency edges. A module creating 200 instances still creates the corresponding workload.

Well-designed modules make performance easier to manage when:

- Inputs/outputs are clearly scoped and pass only needed data.
- Identical data source lookups are not duplicated.
- Broad module-level `depends_on` is avoided unless required.
- Each module has a clear lifecycle and owner.
- Resource cardinality is predictable from inputs.
- Outputs do not export excessive unnecessary data.

Do not split a single module into many small modules thinking Terraform will run faster. If the new modules still depend on each other, the graph can grow larger and more complex without increasing concurrency.

## 15. Choosing state boundaries by lifecycle

A large state can increase read/write, refresh, and review times. Splitting state can shrink the scope of each plan, but introduces cross-stack dependency interfaces.

Sensible boundaries typically follow:

- Independent environments such as development, staging, and production.
- Foundational infrastructure with a different lifecycle than workloads.
- Teams or operational domains with distinct permissions and change schedules.
- Components with separate destroy/restore cycles.
- Security or backend isolation requirements.

Do not split state mechanically just to reduce resource counts. When splitting, you must manage:

- Output contracts between states.
- Pipeline ordering when stacks depend on each other.
- Remote state read permissions.
- Potential exposure of sensitive data in outputs.
- Versions/snapshots of consumed states.
- Migration and rollback procedures.

The `terraform_remote_state` data source reads outputs from another state; it does not create a shared dependency graph across two Terraform runs. Pipelines or orchestration must coordinate execution order across stacks.

## 16. Avoiding state boundaries that create circular dependencies

Example of poor design:

- Network state reads outputs from application state.
- Application state in turn reads subnet outputs from network state.

Circularly dependent states leave pipelines with no clear deployment order. Separate shared pieces into an independent network/platform state, and have the application state consume its outputs.

Unidirectional model:

```mermaid
flowchart TD
  N[Network state] --> C[Cluster state]
  N --> A[Application state]
  C --> A
```

In practice, cluster state may depend on network state, while application state depends on cluster and network outputs. Never make network state depend on data from applications.

## 17. Controlling concurrency with parallelism

Terraform runs independent operations concurrently up to the `-parallelism` limit. The Terraform CLI default is 10 concurrent operations. This can be tuned when providers or APIs have special limits.

Example lowering concurrency:

```bash
terraform plan -parallelism=5 -out=tfplan
terraform apply -parallelism=5 tfplan
```

Lowering parallelism can help when:

- Providers/APIs return throttling errors.
- APIs have low quotas.
- Many writes hit the same service.
- Providers hit timeouts or retries under high load.
- Target services require paced change rates.

Increasing parallelism can help when the graph has many independent branches and providers/APIs can handle the load. However, raising the setting will not accelerate a long dependency chain and can push simultaneous requests past quotas.

Choose values based on measurements. Start from the default, record durations, throttling errors, and retries, then adjust incrementally. Do not raise it uniformly across all environments.

## 18. Provider/API rate limits and retries

Providers call cloud APIs to read or modify resources. Services may enforce request limits per account, region, API, or resource type. When limits are exceeded, APIs may return throttling or rate-limit responses; providers often implement retry with backoff depending on their implementation.

Increasing concurrency in such situations can cause:

- More rejected requests.
- Retries extending total runtime.
- Unstable plan/apply durations.
- Some resources timing out while others continue running.

When throttling appears:

1. Identify the API and resource type causing errors.
2. Inspect request counts, retries, and wait times in provider logs.
3. Lower `-parallelism` to confirm correlation with load.
4. Cut redundant queries and tighten data source filters.
5. Batch deployments if the service has low quotas.
6. Work with cloud/quota owners if legitimate load exceeds allocated limits.

Do not mask errors by blindly increasing timeouts. Longer timeouts may just make pipelines wait longer if the root cause is rate limiting or unready dependencies.

## 19. Understanding refresh impact and plan options

Plans typically refresh resource state to detect out-of-band changes. This can take up most of the runtime when state holds many resources or APIs are slow.

`terraform plan -refresh-only` generates a plan solely to update state to match live infrastructure; it is useful for inspecting drift and syncing state formally, not as a routine speed optimization.

`terraform plan -refresh=false` skips refresh during plan. It can reduce API reads but relies on existing state, risking stale data and missed drift. Use it only for diagnostics or in workflows that already verify state freshness; do not treat such a plan as sufficient evidence to approve production changes.

`-target` restricts graph scope to specific resources/addresses. It is useful for recovery or special interventions, but should not be used routinely to speed up plans. Targeted applies can leave related resources unapplied.

## 20. Reading the graph to locate bottlenecks

Terraform can export the dependency graph in DOT format:

```bash
terraform graph -type=plan > plan.dot
dot -Tsvg plan.dot -o plan-graph.svg
```

The second command uses Graphviz to convert DOT to SVG. Large graphs can be hard to read; focus on:

- The longest dependency chain.
- Nodes with many downstream dependent branches.
- Data sources deferred until apply.
- Module-level dependencies forcing many nodes to wait together.
- Independent branches capable of running in parallel.
- Dependency cycles or unnecessary edges.

The graph shows dependency order, not actual API execution time. Combine the graph with logs and per-operation timings to identify which nodes are both on the critical path and slow.

## 21. Measuring performance before optimizing

Establish a baseline using matching commits, inputs, workspaces, state, and runners. Record:

| Metric | How to use it |
| --- | --- |
| Init duration | Separate provider/module downloads from plan time |
| Plan duration | Track refresh, data sources, and graph evaluation |
| Apply duration | Track API writes and dependency waits |
| Resource instance count | Understand state scale and refresh load |
| Data source count | Spot duplicate lookups or overly broad queries |
| API throttling/retries | Identify service limits |
| Critical path | Locate mandatory dependency chains |
| State size | Track backend load and state processing |
| Change count | Distinguish large plans due to drift from intended changes |

Measure multiple times if API times fluctuate. Compare medians or appropriate percentiles rather than concluding from a single run. Do not change multiple variables at once; change one variable, re-run, and record results.

## 22. Optimizing data sources and shared data

Actions to cut unnecessary queries:

- Use precise filters instead of broad name searches.
- Pin approved IDs when targets are stable and have an update process.
- Declare a single shared data source where appropriate and pass outputs to modules.
- Prevent child modules from repeating lookups for the same VPC, subnet, or image.
- Avoid unnecessary `depends_on` that defers data sources.
- Query only attributes the configuration actually needs.
- Scope queries by region/account to avoid scanning the wrong scope.

Do not manually cache rapidly changing data like dynamic IPs or service states without a clear invalidation mechanism. Stale values can produce incorrect plans or deploy to obsolete targets.

## 23. Optimizing resource and module structure

Principles that keep graphs and state manageable:

- Use `for_each` with stable keys for collections of uniquely identified objects.
- Limit unnecessary resource creation with clear inputs and conditions.
- Avoid monolithic modules mixing independent lifecycles when splitting clarifies permissions and deployment.
- Avoid splitting modules too finely if they add extra dependencies and unnecessary interfaces.
- Keep outputs narrow; do not return entire objects if callers only need an ID.
- Replace broad `depends_on` with exact data references where possible.
- Structure independent changes into parallel graph branches while preserving genuine dependencies.

Example narrow output:

```hcl
output "private_subnet_ids" {
  description = "Subnet IDs for internal workloads"
  value       = aws_subnet.private[*].id
}
```

The output exposes only what callers require. Clean interfaces help modules depend on exact data rather than an entire module or re-querying providers.

## 24. Case study: slow plan when deploying multiple services

A team has 12 application modules. Each module independently looks up the VPC and subnets by tag; some modules add `depends_on` pointing to the entire network module; all create many instances via `count`. Plans are slow and occasionally hit throttling.

Investigation reveals:

1. Every module declares a data source searching for the same VPC.
2. Some filters search broadly by name, causing the API to return many objects.
3. Module-level `depends_on` forces data sources to wait for unrelated network resources.
4. Resource `count` creates many instances requiring refresh.
5. High parallelism triggers API throttling and retries.

Improvements:

1. Read the VPC and subnets once in the root module with precise filters.
2. Pass the VPC ID and subnet IDs into modules via inputs.
3. Remove broad dependencies; use exact resource/output references.
4. Use `for_each` with stable keys to manage uniquely identified instances.
5. Re-measure and tune parallelism to match API quotas.
6. Split state only if service groups have independent lifecycles, permissions, and deployment schedules.

After each change, compare plan duration, lookup counts, throttling, and plan contents. Never treat a faster plan as a success if the diff changed unexpectedly.

## 25. Common anti-patterns

| Anti-pattern | Impact | Fix |
| --- | --- | --- |
| Every module looks up the same VPC | Increases lookups and API latency | Query at root and pass ID |
| Overly broad data source filters | Returns many objects, triggers pagination, or matches wrong target | Use clear owner, ID, tag, and region filters |
| Using module-level `depends_on` everywhere | Creates extra edges, serializes graph | Use exact references |
| Raising parallelism while API is throttling | Increases retries and total runtime | Lower concurrency, address quotas and lookups |
| Using `count` with unstable list ordering | Shifts instance addresses | Use `for_each` with stable keys |
| Splitting state arbitrarily | Multiplies remote-state contracts and pipeline dependencies | Split by lifecycle, permissions, and owner |
| Using `-refresh=false` by default | Plans may miss drift | Refresh in approval workflows |
| Using `-target` routinely in pipelines | May skip dependencies and related changes | Plan across full state scope |
| Making modules too tiny or too huge | Bloats graph/interfaces or mixes unrelated lifecycles | Choose boundaries by responsibility |

## 26. Controlled optimization workflow

Follow this sequence:

1. Select a representative run and record a baseline.
2. Identify the slow phase: init, refresh/data sources, graph/plan, apply, or backend.
3. Count resource instances and categorize by provider/resource type.
4. Identify duplicate data source lookups, broad filters, or deferred reads.
5. Export the graph and find the critical path, redundant dependency edges, and cycles.
6. Inspect throttling, retries, and concurrency limits.
7. Pick one small, scoped design change.
8. Generate a plan and compare both timing and change content.
9. Re-measure under identical conditions and record results.
10. Roll out the optimization into shared workflows only after correctness and operability are verified.

If state splitting is needed, design output contracts and pipeline ordering before moving resources. If converting `count` to `for_each`, plan address mappings carefully so Terraform does not treat the migration as destroying and recreating resources.

## 27. Performance review checklist

- [ ] Measured init, plan, and apply durations separately.
- [ ] Identified actual resource instance counts, not just HCL block counts.
- [ ] Categorized resources with slow refreshes or heavy API calls.
- [ ] Data sources use specific filters and correct region/account scopes.
- [ ] Shared data lookups are not duplicated across multiple modules.
- [ ] Data sources are not delayed by unnecessary dependencies.
- [ ] The graph contains no dependency cycles.
- [ ] `depends_on` is used only for genuine ordering requirements.
- [ ] Module boundaries reflect lifecycle and ownership.
- [ ] State boundaries have unidirectional output contracts and pipeline dependencies.
- [ ] Parallelism aligns with the graph and API quotas.
- [ ] Throttling/retries were checked before raising concurrency.
- [ ] `-refresh=false` and `-target` are not used as default optimizations.
- [ ] Post-optimization plan still reflects the exact intended changes.
- [ ] Baseline and post-optimization measurements exist for comparison.

## 28. Self-check questions

1. Why does HCL resource block count fail to fully reflect resource instance count?
2. How do resource refreshes and data source reads affect plan duration?
3. Why does declaring one shared data source and passing its outputs reduce lookups?
4. When is a data source deferred until apply?
5. How does the dependency graph affect concurrency?
6. How do graph depth and independent branch count affect runtime differently?
7. Why are attribute references usually better than broad `depends_on`?
8. When is `depends_on` necessary?
9. What causes dependency cycles and how are they broken?
10. In what situations can `-parallelism` make plan/apply slower?
11. Why does splitting state not automatically shorten total deployment time?
12. When can `-refresh=false` and `-target` introduce risk?
13. Which metrics should be recorded before and after an optimization?
14. How do you prove a faster plan is still accurate?

Being able to answer these questions equips learners to diagnose Terraform slowdowns across resource instances, data sources, the graph, and provider APIs; select measurable optimizations; and preserve plan/apply correctness.
