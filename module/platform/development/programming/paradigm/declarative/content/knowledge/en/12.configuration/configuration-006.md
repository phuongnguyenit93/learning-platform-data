# Value Interpolation, Cross-References, and Dependency Cycles

A configuration is often assembled from many values: environment name, deployment region, image, service addresses, resource limits, credentials, and shared parameters. Repeating the same value in multiple places makes configuration drift easily when changes occur. Interpolation and cross-referencing allow one field to derive its value from variables, other configuration sources, or attributes of other resources.

When one value depends on another, the configuration system must determine the order in which dependencies are resolved. These relationships form a graph. If the graph has no cycles, the engine can sort nodes topologically to compute values. If a value depends on itself, directly or indirectly, the engine may not know where to start and must report a cycle error.

In declarative programming, authors describe relationships among values; the engine is responsible for resolving references, checking types, detecting dependencies, and generating the final configuration. Understanding this process makes configuration reusable, predictable, and safer.

## 1. What Are Interpolation and Cross-Referencing?

**Value interpolation** replaces an expression or placeholder inside a configuration with a value computed from variables, the environment, or another expression.

Illustrative example:

~~~text
service_name = "orders-{{environment}}"
~~~

If `environment` has the value `production`, the engine can produce the string `orders-production`. The `{{environment}}` syntax here is purely illustrative; YAML itself does not define an interpolation mechanism. Each configuration tool has its own syntax and rules.

**Cross-referencing** is when one field refers to a value defined elsewhere rather than duplicating that value.

~~~text
database_host = reference(database.endpoint)
application_url = "https://" + reference(service.public_host)
~~~

The `application_url` field depends on `service.public_host`; if the service address changes, the URL can be recomputed from the reference. Some systems retain references as expressions until deployment time; others substitute concrete values when rendering configuration.

The two concepts often appear together, though they are not identical:

- Interpolation usually refers to constructing a value from multiple parts or expressions.
- Cross-referencing refers to dependency relationships between values defined in different locations.
- One interpolation can contain multiple references; conversely, a reference can return an entire value without string concatenation.

## 2. Why Shouldn't the Same Value Be Copied in Multiple Places?

Suppose both the application and worker need the database hostname:

~~~yaml
application:
  database:
    host: db-prod.internal

worker:
  database:
    host: db-prod.internal
~~~

Both values currently match. Yet when migrating the database to `db-primary.internal`, an editor might update only one place. The application connects properly while the worker keeps using the old address.

Instead, you can declare one shared value and reference it:

~~~yaml
shared:
  database_host: db-primary.internal

application:
  database:
    host: "{{shared.database_host}}"

worker:
  database:
    host: "{{shared.database_host}}"
~~~

This is hypothetical syntax to illustrate the idea, not standard YAML interpolation syntax. Tools such as Helm, Jsonnet, CUE, Terraform, or custom template engines each define and resolve references differently.

Using references helps:

- Reduce duplication and prevent copies from diverging.
- Express relationships between configurations and resources.
- Enable updating a value in one place.
- Build a dependency graph so the engine knows computation or deployment order.
- Support reusing configuration across environments and components.

However, too many indirect references make it hard for readers to trace where a final value comes from. Keep variable naming clear, limit reference depth, and provide tooling to display resolved values.

## 3. Common Value Sources

A configuration field can obtain values from many sources:

| Source | Example | What must be defined |
|---|---|---|
| Literal | `port = 8080` | Fixed value in the file. |
| Input variable | `region`, `environment`, `replica_count` | Who supplies it and what is its data type? |
| Default value | Default timeout of 30 seconds | When is the default applied? |
| Environment variable | `APP_REGION` | Which process supplies it and which environment is read? |
| Other config files | `common.yaml`, `production.yaml` | Merge rules and file load order. |
| Secret store | Passwords, tokens, private keys | Access permissions, resolution, and value masking. |
| Resource attribute | `database.endpoint`, `subnet.id` | Must the resource exist first or is a reference expression enough? |
| Computed value | `concat`, `join`, `lower`, `lookup` | Which functions are allowed and what are input/output types? |

Precedence across sources is not identical across tools. One system may prioritize CLI flags over environment variables, followed by environment files and defaults; another has different rules. Always consult the tool's contract instead of assuming environment variables always beat config files.

## 4. Interpolation Differs in Syntax Across Tools

YAML is a data representation format. It does not dictate that placeholder-shaped strings be replaced by environment variables or field references. Interpolation belongs to the tool reading YAML or a template layer running before or after parsing.

### Environment variables in Docker Compose

Docker Compose supports environment variable interpolation in Compose files. Example:

~~~yaml
services:
  api:
    image: "example/api:$IMAGE_TAG"
    environment:
      APP_ENV: "$APP_ENV"
~~~

Compose substitutes environment variables in the file content while processing configuration. It also supports default forms and required-variable forms; operators follow specific rules for unset versus empty variables. Consult the exact syntax for your Compose version.

Compose interpolation happens when Compose reads and processes the file; it is not a general YAML feature and does not mean containers automatically read all host variables. The `environment` section defines variables passed into the container.

### Resource references in Terraform

Terraform uses reference expressions to read attributes from input variables, local values, data sources, and resources:

~~~hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

resource "example_network" "main" {
  region = var.region
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  zone       = "ap-southeast-1a"
}
~~~

The expression `example_network.main.id` references the `id` attribute of the network resource. Terraform recognizes the dependency: the subnet needs the network to be created or known before completing its operation. This relationship enters the dependency graph for planning and execution orchestration.

In Terraform, direct attribute references usually suffice to establish an implicit dependency. `depends_on` is used when a real dependency exists that cannot be expressed via a data reference, such as ensuring another action or resource finishes first.

### Templates in Helm

Helm uses templates based on Go templates to render Kubernetes manifests:

~~~yaml
metadata:
  name: {{ .Release.Name }}-api
spec:
  replicas: {{ .Values.api.replicas }}
~~~

`.Release.Name` and `.Values.api.replicas` are drawn from Helm's context when rendering the chart. This is template rendering. It is not equivalent to Terraform's dependency graph mechanism: templates substitute values in text, whereas deployment relationships among Kubernetes resources must be expressed and handled via Kubernetes or deployment tooling mechanics.

These three examples show the same idea of fetching values from elsewhere, yet with different syntax, resolution timing, and semantics. When documenting or debugging, always identify which tool is processing the configuration.

## 5. The Value Resolution Process

A configuration engine typically executes several broad stages:

1. **Load:** read files, input variables, arguments, and configuration sources.
2. **Parse:** turn text into internal structures.
3. **Merge:** merge configuration layers according to the tool's precedence rules.
4. **Resolve references:** look up values of variables and cross-references.
5. **Evaluate expressions:** run allowed interpolations, string concatenations, lookups, or computations.
6. **Type/schema validation:** verify types, required fields, value ranges, and structure.
7. **Plan/render/apply:** produce final output, a change plan, or configuration sent to the target system.

This is a generalized model; a tool might merge before parsing, resolve lazily on demand, or repeat certain phases. What matters is identifying which stage reads which source and when values become fixed.

~~~text
Config files      Input variables     Secret store
      |                |                |
      +----------------+----------------+
                       |
                       v
                Load and parse
                       |
                       v
                Merge / defaults
                       |
                       v
               Resolve references
                       |
                       v
                Evaluate values
                       |
                       v
                Validate schema
                       |
                       v
                Render / plan
                       |
                       v
                Apply / runtime
~~~

### Eager and lazy resolution

**Eager resolution** computes values early, typically during configuration load or rendering. The benefit is that missing variables or cycles can be detected before deployment. Rendered output is also easy to save for review.

**Lazy resolution** computes values only when a component actually needs them. This avoids evaluating unused branches and supports referencing resources whose values are only known at a later stage. The trade-off is that errors may appear later, such as when running a task or accessing a field.

Do not assume lazy is always better or eager is always safer. Consider reproducibility requirements, when errors must surface, and how the engine handles dynamic values.

## 6. Dependency Graphs: Representing Dependencies

When value B needs A to compute, B depends on A. This relationship can be represented as a directed graph:

~~~text
region
   |
   v
network
   |
   v
subnet
   |
   v
application
~~~

In this graph:

- `region` is an input to `network`.
- `network` creates or supplies the ID needed by `subnet`.
- `subnet` supplies networking details to `application`.

If edges point from dependency to dependent, the edge `network -> subnet` means `subnet` needs `network`. A valid topological order is `region`, `network`, `subnet`, `application`.

### Topological order

For a directed acyclic graph (DAG), topological sorting finds an ordering such that every node appears after all nodes it depends on. The engine can use this order to evaluate values or plan resource creation.

A graph can have multiple valid topological orders. If two resources do not depend on each other, the engine can process them in parallel when other constraints permit.

Example:

~~~text
          network
          /     \
         v       v
      subnet   firewall
          \     /
           v   v
        application
~~~

Both `subnet` and `firewall` depend on `network`, while `application` requires both. Once `network` is ready, `subnet` and `firewall` can be processed independently; `application` starts only after both dependencies complete.

## 7. What Is a Dependency Cycle?

A cycle occurs when a value depends directly or indirectly on itself.

### Direct cycle

~~~text
port = port + 1
~~~

The value `port` needs its own current value to compute the new value. Without an explicit state transition mechanism or initial value, the engine cannot resolve the expression as static configuration.

### Indirect cycle

~~~text
database_url depends on database_host
database_host depends on service_endpoint
service_endpoint depends on database_url
~~~

The graph contains the cycle `database_url -> database_host -> service_endpoint -> database_url` when edges run from referenced value to dependent value. No node can be evaluated first under ordinary resolution.

### Example in configuration

~~~yaml
services:
  api:
    host: "{{database.host}}"

database:
  host: "{{api.host}}"
~~~

Both fields reference each other. If the engine only supports static dependency-graph resolution, it will detect the cycle and fail with an error rather than guessing a value.

## 8. Why Can't Cycles Usually Be Resolved?

With ordinary configuration interpolation, each node is computed from already-known input values. If A needs B and B needs A, no topological order satisfies both relationships.

~~~text
   +---------+
   |    A    |<------+
   +---------+       |
        |            |
        v            |
   +---------+       |
   |    B    |-------+
   +---------+
~~~

Some mathematical systems can solve cyclic dependencies by finding a fixed point or solving a system of equations. However, that is a different mechanism from standard configuration interpolation. Never assume a template or IaC engine will automatically solve cycles.

If a system supports fixed-point evaluation, it needs deterministic semantics:

- Value domain and domain ordering (if using a lattice).
- Whether the transition function is monotonic.
- Stopping or convergence criteria.
- Handling of multiple solutions or no solution.
- Iteration and resource bounds.

Without these guarantees, resolution loops may fail to terminate or yield unstable results.

## 9. Detecting and Diagnosing Cycles

Engines typically construct a dependency graph and run graph traversal or topological sorting. If all nodes cannot be topologically ordered, the graph contains a cycle.

Common algorithms:

- DFS with unvisited, visiting, and completed states. Encountering a node currently in the visiting state detects a cycle.
- Kahn's algorithm: repeatedly dequeue nodes with in-degree 0; if nodes remain when none have in-degree 0, the remainder contains a cycle or depends on one.
- Strongly connected components (SCC): locate strongly connected components; any multi-node SCC or self-loop indicates a cycle.

### Error messages should show the path

A generic message like "circular dependency" is not enough to fix the issue. A good engine displays the path:

~~~text
Circular dependency detected:
module.api.url
  -> module.database.endpoint
  -> module.network.private_dns
  -> module.api.url
~~~

Developers can trace each reference to determine which relationship is unnecessary or should become an external input.

### Distinguishing true cycles from unknown dependencies

A nonexistent reference is not a cycle. For instance, if `service.endpoint` references `database.host` when `database.host` does not exist, that is a missing reference. If the engine lacks permission to read a secret store or API provider, that is an observation/lookup failure. Classify them separately:

| Error | Meaning | Resolution approach |
|---|---|---|
| Missing reference | Variable or attribute name does not exist. | Check name, scope, files, and input sources. |
| Unresolved/unknown value | Value is not yet available at the current stage. | Check resolution timing and supplying source. |
| Type mismatch | Value exists but not in the expected type. | Perform controlled type conversion or fix schema/input. |
| Cycle | A dependency path leads back to the starting node. | Break dependency, promote a value to an input, or redesign model. |
| Permission/lookup failure | Cannot read the reference source. | Check permissions, connectivity, and source health. |

## 10. How to Break Dependency Cycles

Never break a cycle by suppressing checks or hardcoding a random value. Identify why two components need each other and restructure the relationship into a solvable form.

### Extract one value as an independent input

If the database needs the API's hostname while the API needs the database's endpoint, perhaps one of those values should come from an independent DNS or service registry:

~~~text
dns_name (independent input)
   |             |
   v             v
database      application
   |             ^
   +---- endpoint+
~~~

Instead of letting the database and application derive each other's address, declare a stable service name managed by DNS/service discovery. Each component references that name or published endpoint in a clear one-way direction.

### Convert one dependency into an externally supplied input

If one module needs the ID of a resource created by another module, pass the ID via an input/output contract. Avoid having two modules cross-reference each other's entire configurations.

Example:

~~~text
Module network creates subnet_id
          |
          v
Module application receives subnet_id as input
~~~

A one-way relationship clarifies deployment order and reduces tight coupling.

### Separate bootstrap and runtime phases

Some systems have circular dependencies because resources need each other's endpoints at creation time, even though in reality they only need endpoints after both exist. Split into two phases:

1. Create foundational resources with stable addresses or names.
2. Once resources exist, update runtime configuration so components know each other's endpoints.

For example, provision the database and service discovery first, then deploy the application with the published database address. Ensure the second phase is safe to re-run and handles partial states.

### Use a shared coordination source

If two components need the same decision, place that decision into a shared module or policy. Both sides read the same value instead of deriving from one another. This fits when the relationship is really a shared setting rather than a resource dependency.

## 11. Data Types, Defaults, and Resolution Errors

String interpolation can erase data types. For instance, the number `3` concatenated into a string becomes text `"3"`. If `replicas` expects an integer, the engine must know the expression returns a number rather than a string.

~~~text
replicas = 3                 # integer
replicas = "{{count}}"       # may become a string depending on engine
replicas = reference(count)  # expression can preserve numeric type
~~~

This is conceptual notation. Actual syntax and type behavior depend on the tool. When possible, use typed references or expressions returning the target type rather than interpolating everything into strings.

### Defaults and unprovided references

Configuration may allow optional variables with defaults. Distinguish:

- Variable not provided.
- Variable provided with an empty value.
- Variable provided as `null`.
- Reference to a nonexistent name.
- Value only knowable after creating a resource.

These cases may behave differently. For example, defaults may trigger only when unset; an empty value may count as a valid value and suppress the default. Some engines have `optional` or `unknown` types to represent states not yet determined.

### Do not hide errors behind overly broad defaults

If an endpoint is required and the reference is missing, automatically falling back to `localhost` can let the application boot with invalid configuration without a clear error. Defaults should reflect values that are truly safe and valid for that environment.

For required fields, fail fast and display:

- Name of the unresolved field.
- Expected reference source.
- Scope or module containing the reference.
- Missing input value (without printing secrets).
- Resolution stage where the error occurred.

## 12. Scope, Variable Names, and Reusability

Cross-referencing requires unambiguous naming rules. A name like `endpoint` may appear across multiple modules, environments, or resource instances. The engine must know which `endpoint` is referenced.

Common scope models:

- Global/module scope: variables shared within the configuration scope.
- Environment scope: values differing across dev, staging, and production.
- Resource scope: attributes of a specific resource.
- Module input/output: data interface between modules.
- Runtime scope: values existing only while the application or controller runs.

Use contextual names such as `database.primary.endpoint` instead of generic `endpoint`. When modules are reused, pass values via input/output contracts rather than referencing global names of unclear origin.

### Limit overly deep indirection

Example:

~~~text
app.url
  -> local.public_host
      -> module.gateway.hostname
          -> environment.edge_domain
              -> global.domain
~~~

Long reference chains make tracing the origin of a final value harder. A change to `global.domain` can affect many components without the editor realizing it. Provide a command or report displaying resolved values and their full dependency origins, while keeping reference depth easy to follow.

## 13. Secrets and Sensitive Data in Interpolation

Interpolation can inject secrets into final configuration files, command lines, logs, or rendered outputs. This poses risk if the tool does not control where values are written.

Key principles:

- Reference secrets from a secret manager or protected source instead of storing plaintext in repositories.
- Do not print secrets when displaying dependency graphs, plans, diffs, or resolution errors.
- Avoid putting secrets into command-line arguments if the OS or tool may record process lists.
- Check whether rendered files and intermediate artifacts are persisted, backed up, or logged.
- Use least-privilege permissions for identities reading secrets.
- Rotate secrets and define how updated config is loaded at runtime.
- Do not interpolate secrets into unnecessary fields or easily exposed metadata.

Some tools mark values as sensitive to mask them in output. Display masking does not guarantee secrets stay out of state files or intermediate artifacts. Read the tool's storage and protection model carefully.

## 14. Testing Configuration with Interpolation and References

A configuration may parse cleanly yet fail during resolution or apply. Test stage by stage:

### Input and merge tests

- Are defaults used properly when variables are omitted?
- Do environment files, environment variables, and CLI flags follow the expected precedence?
- Do empty, `null`, and omitted fields differ as required?
- Does one environment accidentally inherit another environment's secret or endpoint?

### Reference tests

- Does every reference have an existing source?
- Do scopes point to the right module, resource, and environment?
- Do returned values have the right type and unit?
- Are references to not-yet-created resources handled in the proper phase?
- Are there any self-references or indirect cycles?

### Rendered output tests

- Are final values as expected?
- Are any unresolved placeholders left behind?
- Are strings properly escaped in target YAML, JSON, shell, or templates?
- Are any secrets leaked in outputs or artifacts?
- Which fields are affected by changing a single input?

### Dependency graph tests

- Can the graph be topologically sorted?
- Can independent resources execute safely in parallel?
- When a dependency fails, do dependent nodes halt properly?
- Do cycle messages point out the dependency path for fixing?
- Are outcomes deterministic when file order or declaration order changes?

## 15. Debugging Process for a Broken Reference

When configuration fails to resolve, follow this sequence:

1. Identify the exact failing field and reference expression.
2. Confirm the syntax matches the exact tool and version.
3. Check the value source: input, environment, file, resource output, or secret store.
4. Check scope and identifier name; distinguish nonexistent names from not-yet-ready values.
5. Check data types, defaults, `null`, and merge rules.
6. Inspect the dependency graph or reference path.
7. If a cycle exists, find the strongly connected component and promote one value to an independent input or split phases.
8. Re-render/re-plan in a safe environment and inspect the diff.
9. Verify secrets do not appear in logs or artifacts.
10. Run tests to ensure the fixed configuration resolves and converges stably.

Do not fix by immediately hardcoding the final value before understanding its origin. Doing so can hide dependency relationships and create duplicate copies of configuration.

## Takeaways

Interpolation substitutes expressions with values; cross-referencing creates relationships among fields or resources. These relationships form a dependency graph that the engine uses to resolve values and schedule execution order. For standard configuration, the graph must be acyclic so it can be topologically sorted; missing references, unknown values, type errors, and permission errors are distinct failure classes requiring separate diagnosis. Use each tool's proper syntax, preserve data types, manage scopes and secrets explicitly, and validate both the graph and rendered output before applying.
