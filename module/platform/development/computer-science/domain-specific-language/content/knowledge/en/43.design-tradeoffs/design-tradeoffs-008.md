# Tool Dependency

When designing a Domain-Specific Language (DSL), the development team must choose compilers, parser generators, IDEs, build systems, runtimes, databases, cloud platforms, and other supporting tools. These tools accelerate development, provide rich capabilities, and reduce what must be built from scratch. However, every choice also introduces some degree of dependency. **Tool dependency** describes the extent to which a DSL's design, source code, development workflow, and operations rely on a specific tool or ecosystem.

Tool dependency is not inherently bad. A DSL using a parser generator may be easier to maintain than a handwritten parser; deep IDE integration can provide strong autocomplete and diagnostics; a runtime leveraging a specific database can optimize queries effectively. Problems arise when a tool becomes an irreplaceable requirement without viable alternatives, when abstractions leak implementation details, or when switching costs exceed initial benefits.

Design must balance productivity, performance, integration capability, portability, control, and long-term cost. A team may deliberately accept dependence on a platform because it satisfies product requirements. What matters is knowing where dependencies live, what they affect, how replaceable they are, and how data or source artifacts can be migrated.

This lesson covers types of tool dependencies across the DSL lifecycle, benefits and risks, vendor lock-in, portability, abstraction boundaries, open standards, adapters, plugin architectures, toolchains and runtimes, IDE integration, build/deployment, databases and cloud services, dependency management, licensing and cost, mitigation strategies, architectural decisions, and an evaluation example.

## 1. What Is Tool Dependency?

Tool dependency is a relationship in which part of a system relies on the capabilities, APIs, formats, or workflows of an external tool.

For example, a DSL may:
- Use ANTLR to generate its parser.
- Use the IntelliJ Platform for its IDE plugin.
- Use Gradle to build the compiler.
- Run on the JVM.
- Generate SQL for PostgreSQL.
- Use a cloud workflow service to execute processes.
- Store schemas in a specific registry.
- Use a telemetry backend for runtime observability.

Each choice introduces a different form of dependency.

### 1.1. Direct dependency

Source code calls APIs or imports packages from the tool. Switching tools requires modifying dependent code.

### 1.2. Format dependency

The system produces or consumes files in a tool-specific format—for example, models editable only inside a proprietary project format.

### 1.3. Runtime dependency

Programs run only on a specific runtime or platform. A DSL compiled to engine-specific bytecode may be hard to move to another engine.

### 1.4. Workflow dependency

Building, testing, deploying, or releasing works only through a specific system, relying on its plugin model, task API, and secret management.

### 1.5. Operational dependency

Monitoring, backups, scaling, identity, and incident response rely on a single provider's services.

### 1.6. Skill and organizational dependency

A tool may require scarce expertise, specialized training, or a dedicated team. This is also a dependency cost even though it is invisible in source code.

## 2. Categories of Tools in a DSL Ecosystem

A DSL may depend on multiple layers of tooling.

### 2.1. Parser and compiler tooling

Examples:
- Lexer/parser generators.
- AST frameworks.
- Type-checker libraries.
- IR frameworks.
- Code-generation libraries.
- Compiler plugin APIs.

These choices shape grammar, diagnostics, source mapping, and compiler extensibility.

### 2.2. IDEs and editors

IDE tooling can provide:
- Syntax highlighting.
- Autocomplete.
- Go to definition.
- Symbol renaming.
- Refactorings.
- Diagnostics.
- Debugging.
- Formatting.
- Project navigation.

A DSL tightly coupled to one IDE may offer a polished experience while locking out users on other editors.

### 2.3. Build systems

Build systems manage:
- Dependency resolution.
- Compilation.
- Testing.
- Packaging.
- Code generation.
- Caching.
- Releases.
- Reproducibility.

Build logic can couple tightly to specific task APIs, plugins, and conventions.

### 2.4. Runtime platforms

Runtimes govern:
- Execution models.
- Memory management.
- Threading.
- Async execution.
- Security boundaries.
- Serialization.
- Debugging.
- Deployment units.

### 2.5. Databases and data platforms

Query or data-mapping DSLs may emit SQL, query plans, or connector calls targeting a specific database. Features such as JSON operators, window functions, and full-text search differ across engines.

### 2.6. Cloud and orchestration

Workflow DSLs may rely on managed workflow engines, container platforms, serverless functions, or queue services. Each platform has distinct retry, timeout, state persistence, and identity semantics.

### 2.7. Observability

Logs, metrics, traces, profilers, and alerting may target different backends. If instrumentation calls only proprietary APIs, switching backends becomes harder.

### 2.8. Security and identity

Secret managers, identity providers, authorization engines, and policy services also introduce dependencies. Separate DSL contracts from specific provider integrations.

## 3. Why Use Specialized Tools?

Good tools let teams focus on the core value of the DSL.

### 3.1. Accelerated development

Parser generators, compiler frameworks, and IDE SDKs eliminate rebuilding common infrastructure so teams can focus on domain semantics.

### 3.2. Proven quality

Mature tools provide error recovery, incremental builds, memory management, or security patches that a small team would struggle to maintain independently.

### 3.3. Built-in integrations

Tools may already connect with databases, cloud platforms, CI/CD, or IDEs, lowering operational integration effort.

### 3.4. Performance

A specialized runtime or database may optimize specific workloads far better than a generic in-house solution.

### 3.5. Support and ecosystem

Documentation, communities, plugins, training, and commercial support speed up troubleshooting.

### 3.6. Standardization

Adopting widely known standards or tools helps teams share workflows, hire talent, and transfer knowledge.

### 3.7. Time to market

A dependency can get a product to market sooner. When business value is high and risks are managed, deliberate dependence is a sound choice.

## 4. Costs and Risks of Tool Dependency

Dependencies create both current and future costs.

### 4.1. Vendor lock-in

Vendor lock-in occurs when migrating away from a provider becomes prohibitively expensive because APIs, data, workflows, or processes are deeply coupled to that platform.

### 4.2. API coupling

If domain logic calls tool APIs directly, version upgrades ripple across the entire codebase.

### 4.3. Format coupling

If source or artifacts exist only in a proprietary format, exporting or migrating may lose metadata or semantics.

### 4.4. Runtime coupling

A DSL tied to a proprietary engine may face constraints on deployment targets, scaling, and pricing.

### 4.5. Upgrade burden

New tool versions may change APIs, behavior, dependency graphs, or minimum runtime requirements, forcing upgrade work and regression fixes.

### 4.6. Security exposure

Dependencies can harbor vulnerabilities or reach end-of-life. Monitor security advisories, patches, and transitive dependencies.

### 4.7. Licensing and pricing

Licenses can change or scale by users, executions, CPUs, data volume, or environments. Forecast costs at future scale.

### 4.8. Operational dependency

An external service outage can halt compilation, builds, or runtime execution even when DSL source has not changed.

### 4.9. Skill concentration

If only a few specialists understand a niche tool, operations are exposed when they leave or are unavailable.

### 4.10. Reduced design freedom

Tool frameworks may impose lifecycles, threading models, data models, or extension mechanisms, forcing the DSL design to adapt to tool constraints.

## 5. Distinguishing Acceptable vs. Risky Dependencies

You do not need to eliminate every dependency. Assess impact and replaceability instead.

| Characteristic | Controlled dependency | High-risk dependency |
| --- | --- | --- |
| Boundary | Isolated behind clean interfaces | Scattered across domain logic |
| Data format | Exportable with clear schemas | Readable only by proprietary tools |
| Replacement | Supported via adapters or migration paths | Requires full rewrite |
| Versioning | Governed by compatibility policies | Surprise upgrades break behavior |
| Operations | Has fallbacks or runbooks | One outage halts all activity |
| Cost | Predictable | Tied to opaque usage pricing |
| Ownership | Assigned owner | Unmonitored dependency |

### 5.1. Dependency criticality

Evaluate whether a tool is a single point of failure. If a parser generator is unavailable in a build environment, can the compiler build from pre-generated source artifacts?

### 5.2. Blast radius

Does a tool change or outage affect a single adapter, one build stage, or the entire system?

### 5.3. Exit cost

Estimate full migration costs: code, data, tests, training, operations, downtime, and feature regressions.

### 5.4. Replacement frequency

A stable, rarely replaced dependency can justify tighter coupling than a service whose APIs or pricing shift frequently.

### 5.5. Strategic importance

If a tool creates core competitive advantage, deeper investment can pay off. If it is commodity infrastructure, abstraction and portability usually offer greater value.

## 6. Abstraction Boundaries

Abstraction boundaries define which parts of the system are allowed to know tool-specific details.

### 6.1. Domain core

The domain core holds DSL semantics:
- Types.
- Rules.
- Workflow meaning.
- Validation.
- Domain operations.
- Error model.

This layer should have minimal coupling to specific frameworks.

### 6.2. Adapter layer

Adapters translate internal contracts to tool APIs:

~~~text
DSL Domain Model
       |
       v
Internal Interface
       |
       +--> PostgreSQL Adapter
       +--> Cloud Workflow Adapter
       +--> Local Runtime Adapter
       |
       v
External Tool
~~~

### 6.3. Ports and adapters

Ports and adapters (hexagonal architecture) place interfaces on the domain side and concrete adapters outside. The domain invokes ports; adapters talk to external tools.

### 6.4. Anti-corruption layer

When integrating a system with a different model, an anti-corruption layer translates data and semantics into the internal model, preventing vendor terms and quirks from leaking into the domain.

### 6.5. Meaningful interfaces

Do not create trivial wrappers around a single method without an independent contract. Good interfaces express what the DSL actually needs rather than mirroring vendor APIs.

### 6.6. Boundaries do not eliminate dependencies

Adapters still depend on the tool. The goal is confining where dependencies live and insulating the rest of the system from churn.

## 7. Open Standards and Portability

Open standards reduce reliance on a single implementation, though real compatibility still requires verification.

### 7.1. Open formats

Use publicly specified formats for schemas, artifacts, or interchange—such as JSON, XML, Protocol Buffers, OpenAPI, or standard SQL—to facilitate tool interoperability.

### 7.2. Open protocols

Standardized HTTP, gRPC, messaging, or tracing protocols allow multiple implementations to participate.

### 7.3. Source portability

DSL source stays editor-independent if grammar and project files are not locked to one IDE. Provide a CLI and language server so multiple editors share one compiler.

### 7.4. Runtime portability

A stable IR can compile to multiple targets. However, semantics like transactions, time, async execution, and security may still diverge across targets.

### 7.5. Data portability

Data exports must preserve schemas, types, nullability, timezones, precision, and relationships. Plain CSV exports often lose critical semantics.

### 7.6. Standards do not guarantee full compatibility

Two SQL-compliant databases still differ in types, collations, locking, and query planners. Test on every target.

### 7.7. Conformance suites

A conformance test suite verifies that adapters or runtime implementations adhere to the shared contract—essential for real-world portability.

## 8. Dependencies on Parser and Compiler Frameworks

Compiler tooling is typically the earliest dependency introduced when building a DSL.

### 8.1. Parser generators

Parser generators produce lexers and parsers from a grammar, offering reviewable grammars, consistent parsers, and framework-assisted error recovery.

### 8.2. Grammar coupling

If a grammar uses generator-specific extensions, migrating to another parser may require rewriting the grammar. Keep grammars cleanly specified and decouple semantic actions from parser internals.

### 8.3. AST coupling

If the whole compiler uses framework-generated node classes, changing frameworks impacts the type checker, optimizer, and editor integration. Translate parse trees into a stable internal AST.

### 8.4. Compiler frameworks

Frameworks may supply symbol tables, type systems, IRs, and optimization passes. Assess how strongly the framework dictates DSL semantics.

### 8.5. Code-generation backends

If the DSL emits code for a single target, coupling to that backend can be reasonable. If multiple targets are needed, introduce an IR or target-neutral model.

### 8.6. Source mapping

Debugging and diagnostics depend on source locations. If a framework fails to track source mappings cleanly, generated outputs become hard to trace back to DSL code.

### 8.7. Tool versions

Pin compiler framework versions and test upgrades thoroughly. Never bump versions blindly without checking API and output compatibility.

## 9. Dependencies on IDEs and Editors

IDE integration shapes how users learn and work with the DSL.

### 9.1. IDE-specific plugins

Dedicated plugins can deliver deep refactorings and debugging, yet couple tightly to that IDE's platform and API versions.

### 9.2. Language Server Protocol

The Language Server Protocol (LSP) decouples language intelligence from editors, letting one server serve multiple compatible editors.

### 9.3. Debug Adapter Protocol

The Debug Adapter Protocol (DAP) standardizes debugging across runtimes and editors. A DSL debug adapter supports breakpoints, call stacks, and variable inspection.

### 9.4. CLI fallbacks

A CLI lets users parse, validate, format, and compile without any specific IDE, while fitting CI and automation workflows.

### 9.5. Formatters and linters

If formatting runs only inside one IDE, CI and other editors drift out of sync. Provide a shared formatter CLI or service.

### 9.6. Project formats

Proprietary project files cause lock-in. Prefer text-based manifests with clear schemas readable by external tools.

### 9.7. Version compatibility

Plugins must stay compatible with compiler and IDE versions. Use protocol versioning and capability negotiation rather than internal APIs.

## 10. Dependencies on Build Systems and CI/CD

Build systems govern how DSL sources become artifacts.

### 10.1. Build logic

If compiler build logic couples deeply to Gradle plugin APIs, switching to Maven or Bazel becomes costly. Keep the compiler runnable as a standalone executable or library invocable from any build tool.

### 10.2. Reproducible builds

Pin dependencies, compiler versions, environments, and configurations. Record artifact checksums and provenance.

### 10.3. Build caches

Tool-specific caches speed up builds yet should never be the sole store for critical artifacts. Caches require stable keys and deterministic invalidation.

### 10.4. CI pipelines

Pipelines should run portable commands or contracts rather than burying domain logic inside a non-exportable workflow UI.

### 10.5. Deployment integration

Deploy adapters can ship artifacts across environments. Keep artifacts independent of deployment targets wherever possible.

### 10.6. Secrets and identity

Build tools can provide secret injection and OIDC. Never embed credentials inside build scripts or artifacts.

### 10.7. Migrating build systems

Switching build systems requires inventorying tasks, plugins, caching, test reports, code generation, and release logic—not just translating config files.

## 11. Dependencies on Runtime Platforms

Choosing a runtime is one of the highest-impact long-term decisions.

### 11.1. Host language runtimes

A DSL may run on the JVM, .NET, JavaScript runtimes, or native processes. The choice governs GC, concurrency, startup time, deployment, and ecosystem.

### 11.2. Standalone interpreters

A custom interpreter reduces host-language dependence while raising development and optimization costs.

### 11.3. Bytecode or IR

A stable IR supports multiple backends. Define IR semantics, versioning, and compatibility explicitly.

### 11.4. WebAssembly

WebAssembly provides portability and sandboxing, though host imports, WASI support, and runtime features still introduce dependencies.

### 11.5. Managed workflow runtimes

Managed engines handle persistence, retries, and scaling, while coupling state models and execution semantics to the vendor.

### 11.6. Runtime portability tests

Run the same conformance suite across targets, verifying numeric behavior, timezones, exceptions, ordering, async behavior, and resource limits.

### 11.7. Performance trade-offs

Portable targets may run slower than specialized ones. Choose based on workloads and SLOs rather than pursuing portability blindly.

## 12. Dependencies on Databases and Query Engines

Query DSLs can easily become bound to specific database dialects and quirks.

### 12.1. SQL dialects

PostgreSQL, MySQL, SQL Server, and other engines differ in types, JSON handling, dates, indexes, functions, and transactions.

### 12.2. Database-specific features

Vendor features like full-text search or spatial operations add significant value. Mark them explicitly as target extensions instead of pretending they are portable.

### 12.3. Logical query models

An intermediate logical plan lets optimizers and backends generate target-specific queries—valuable when supporting multiple databases.

### 12.4. Capability negotiation

Backends can advertise support for window functions, recursive queries, or JSON paths. The compiler lowers accordingly or reports unsupported features.

### 12.5. Migrations and portability

Generated DDL depends on the target engine. Schema migrations require target-specific adapters and database testing.

### 12.6. Transaction semantics

Isolation levels, locking, and constraint timing differ across databases. Never assume every backend shares identical transaction semantics.

### 12.7. Avoiding the lowest-common-denominator trap

Supporting only the tiny intersection of all databases strips away useful power. Provide a portable core paired with clearly diagnosed target-specific extensions.

## 13. Dependencies on Cloud and Managed Services

Cloud services lower operational overhead while increasing lock-in.

### 13.1. Managed services

Managed databases, queues, workflows, and identity services handle provisioning, backups, and scaling, yet introduce vendor-specific APIs and operational models.

### 13.2. Proprietary workflow semantics

Managed workflow engines impose distinct state size limits, retry policies, timeouts, and event models. DSL runtime adapters must bridge semantics without distorting behavior.

### 13.3. Cloud-specific identity

IAM policies and service identities bind tightly to cloud providers. Let the DSL use an internal capability/permission model mapped to IAM by adapters.

### 13.4. Storage formats

Object storage APIs look similar yet differ in metadata, consistency, and lifecycles. Abstract object operations if portability matters.

### 13.5. Infrastructure as code

Infrastructure definitions may depend on Terraform providers, CloudFormation, or similar tools. Manage provider versions and drift.

### 13.6. Multi-cloud is not free

Designing for multi-cloud increases complexity, test matrices, and operational overhead. Pursue it only for clear business drivers such as resilience, regulation, or vendor leverage.

### 13.7. Exit strategies

For critical services, document how to export data, recreate infrastructure, migrate identities, and shift traffic. Exit plans do not run often, yet must remain feasible.

## 14. Plugin Architectures and Adapters

Plugins and adapters allow swapping or extending tools without coupling the domain core directly.

### 14.1. Plugin contracts

A plugin contract should define:
- Interfaces.
- Versions.
- Capabilities.
- Lifecycles.
- Input/output schemas.
- Error behavior.
- Security boundaries.
- Compatibility policies.

### 14.2. Adapters

Adapters bridge internal interfaces to concrete tool APIs:

~~~text
interface QueryBackend {
  execute(plan: LogicalPlan): QueryResult
}

class PostgresBackend implements QueryBackend {
  execute(plan) {
    // Translate plan to PostgreSQL query
  }
}
~~~

This snippet illustrates structure only. Domain code should target `QueryBackend` instead of calling PostgreSQL APIs directly.

### 14.3. Dependency injection

Dependency injection selects implementations by environment or config. Avoid exposing a global service locator to arbitrary modules.

### 14.4. Plugin discovery

Plugins may be statically registered, declared in manifests, or discovered via registries. Dynamic discovery requires verifying signatures, versions, and trust.

### 14.5. Isolation

Untrusted plugins should execute in separate processes or runtimes with bounded capabilities and quotas.

### 14.6. Fallbacks

If a primary adapter fails, fall back only when semantics match. Never silently switch to an implementation with differing behavior.

### 14.7. Conformance tests

Every adapter must pass shared contract tests verifying consistent results and error semantics.

## 15. Dependency Management and Supply Chain

Tool dependencies go beyond direct API calls; transitive dependencies impact security and maintainability as well.

### 15.1. Pinning versions

Use exact versions or controlled ranges. Never pull `latest` automatically in production builds.

### 15.2. Lockfiles

Lockfiles record the resolved dependency graph, ensuring reproducible builds across developer machines and CI.

### 15.3. SBOMs

A Software Bill of Materials inventories components and versions inside artifacts, supporting vulnerability and license audits.

### 15.4. Vulnerability scanning

Scan dependencies and monitor advisories with clear policies for severity, remediation SLAs, and exceptions.

### 15.5. License compliance

Audit direct and transitive licenses. A restrictive dependency license can constrain how the compiler or runtime is distributed.

### 15.6. Artifact provenance

Record source revisions, build tools, compiler versions, dependency digests, and build environments to trace affected artifacts when a dependency issue arises.

### 15.7. Private registries

Private registries increase control while becoming an operational dependency themselves—requiring backups, access control, and recovery procedures.

### 15.8. Dependency removal

Removing unused dependencies shrinks the attack surface, build times, and upgrade burden. Verify no runtime path still depends on them first.

## 16. Cost Evaluation and Total Cost of Ownership

A free-to-license tool does not equal low total cost.

### 16.1. Licensing costs

Account for per-user, per-worker, per-execution, data-volume, per-environment, or feature-tier pricing at projected scale.

### 16.2. Engineering costs

Include integration, upgrades, custom plugins, workarounds, migrations, and training.

### 16.3. Operational costs

Include hosting, monitoring, backups, support, on-call rotation, and incident recovery.

### 16.4. Exit costs

Estimate costs to export data, swap adapters, convert source formats, rewrite tests, and retrain staff.

### 16.5. Opportunity cost

Time spent troubleshooting dependency issues is time taken away from core DSL semantics and features.

### 16.6. Total Cost of Ownership

TCO evaluates the full lifecycle rather than initial acquisition price alone.

### 16.7. Cost of not using a tool

Building a compiler framework or workflow engine from scratch carries massive costs too. Avoiding dependencies at all costs can trap a team maintaining a fragile bespoke platform.

## 17. Dependency Evaluation Matrix

Tools can be scored across standard criteria:

| Criterion | Evaluation question |
| --- | --- |
| Functional fit | Does it meet core requirements? |
| Integration | How cleanly does it integrate with the current architecture? |
| Portability | Can it be replaced with another implementation? |
| Stability | Are APIs and release policies stable? |
| Security | Are patching and advisory processes clear? |
| Performance | Does it satisfy workloads and SLOs? |
| Cost | What are current and projected costs? |
| Skills | Can the team operate and support it? |
| Data ownership | Can data be exported completely? |
| Exit strategy | Is there a realistic migration path? |

### 17.1. Weighted scoring

Weight criteria according to product goals. For instance, an offline compiler prioritizes portability and deterministic builds over managed support.

Never let a high weighted score mask an unacceptable risk such as inability to export data or lack of security patches.

### 17.2. Risk registers

For critical dependencies, record:
- Risk.
- Likelihood.
- Impact.
- Owner.
- Mitigation.
- Trigger.
- Exit option.

### 17.3. Decision records

Document why the tool was chosen, alternatives considered, trade-offs accepted, and review triggers so future engineers understand more than just a line in a build file.

## 18. Reducing Dependency Without Over-Abstracting

Do not wrap every library in abstractions. Place boundaries where they create real value.

### 18.1. Isolate high-impact dependencies

Prioritize isolating databases, cloud workflows, identity systems, compiler frameworks, and proprietary runtimes that carry high churn or impact.

### 18.2. Keep the domain model internal

Never let vendor DTOs serve as core domain models. Map to internal types at adapter boundaries.

### 18.3. Use open interchange formats

Support exporting schemas, sources, data, and artifact metadata in formats readable by external tools.

### 18.4. Keep CLI entry points

Provide CLI commands for compiling, validating, formatting, testing, and packaging to reduce lock-in to a specific IDE or CI UI.

### 18.5. Separate the compiler from build plugins

Keep the compiler runnable standalone; build-system plugins should be thin adapters invoking the compiler and reporting results.

### 18.6. Keep generated artifacts

When parsers or generators come from toolchain steps, releasing generated source artifacts can free downstream consumers from needing the generator tool, subject to licensing and policy.

### 18.7. Pin and test upgrades

Upgrade deliberately: inspect changelogs, run conformance suites, and measure performance. Avoid upgrading multiple major dependencies simultaneously.

### 18.8. Avoid abstracting commodity details

Do not build custom wrappers around every utility library. Abstractions should protect meaningful semantics or high-value boundaries.

## 19. When Is Deep Dependency Justified?

Deep dependency can be the right choice in several situations.

### 19.1. Tools delivering product differentiation

If an IDE platform enables refactoring and debugging capabilities the team could never replicate cheaply, deep integration can be worthwhile.

### 19.2. Specialized workloads

A database or runtime with domain-tailored features can dramatically boost performance and simplify implementation.

### 19.3. Organization-standardized platforms

If the organization already standardizes on a cloud, identity provider, and build platform, reusing that ecosystem reduces operational overhead.

### 19.4. Constrained time and resources

A small team may prioritize shipping. Temporary lock-in is acceptable if exit costs are documented and data remains exportable.

### 19.5. No portability requirement

If the product runs exclusively in one fixed environment with no foreseeable migration, multi-platform engineering may yield zero value.

### 19.6. Deliberate commitment

Accepting deep dependency should still include:
- An owner.
- A version policy.
- A cost forecast.
- A security review.
- A data export plan.
- Exit triggers.
- An operational runbook.

## 20. Example: Designing a Multi-Backend DSL

Suppose a DSL queries order data and must support PostgreSQL today while potentially adding a data warehouse later.

### 20.1. Domain query model

~~~text
query MonthlySales {
  from Order
  where status == PAID
  group by month(createdAt), storeId
  select {
    month,
    storeId,
    revenue: sum(total)
  }
}
~~~

### 20.2. Logical plan

The compiler lowers the query into a database-independent logical plan:

~~~text
Scan(Order)
  -> Filter(status = PAID)
  -> GroupBy(month(createdAt), storeId)
  -> Aggregate(sum(total))
  -> Project(month, storeId, revenue)
~~~

### 20.3. Backend interface

~~~text
interface QueryBackend {
  capabilities(): QueryCapabilities
  execute(plan: LogicalPlan): QueryResult
}
~~~

### 20.4. PostgreSQL adapter

Translates the logical plan to PostgreSQL SQL, binds parameters, and maps results to DSL output types.

### 20.5. Warehouse adapter

Another adapter translates the plan to a warehouse dialect or API, optionally leveraging partition pruning or columnar scans.

### 20.6. Capability negotiation

If a target lacks an operator, the compiler can:
- Rewrite it into semantically equivalent operators.
- Evaluate part of the plan in the runtime.
- Reject compilation with a clear diagnostic.
- Prompt the user to select a capable target.

### 20.7. Trade-offs

A logical plan increases portability while adding design complexity and feature constraints. If only one database will ever be used across the product's life, overly generic adapter layers may be premature.

### 20.8. Conformance tests

Run identical query fixtures across both backends and compare:
- Row sets.
- Null behavior.
- Ordering.
- Decimal precision.
- Timezones.
- Error semantics.

## 21. Example: Workflow DSL on a Managed Engine

A workflow DSL might express:

~~~text
workflow orderFulfillment(orderId) {
  step reserveInventory
  step collectPayment
  step arrangeShipment
}
~~~

### 21.1. Engine-specific adapter

A runtime adapter maps steps into tasks on a managed workflow engine, leveraging the engine's persistence, retries, and scheduler.

### 21.2. Portability boundary

The domain workflow model keeps state and transition semantics internal; the adapter maps them onto engine-specific definitions.

### 21.3. Semantic gaps

If the engine's retry semantics differ from the DSL, the adapter must emulate DSL semantics or reject unsupported features—never silently alter retry counts or timeouts.

### 21.4. State portability

Switching engines requires exporting workflow instances, current states, context variables, timers, and pending events. Some managed engines cannot export complete execution state.

### 21.5. Decision

If the workflow engine is core infrastructure with no plan to switch, deep dependence may be acceptable. If the DSL must run across varied environments, invest early in an internal state model and adapters.

## 22. Portability and DSL Semantics

Portability is more than merely compiling source on multiple platforms.

### 22.1. Numeric semantics

Decimal precision, integer overflow, and floating-point behavior can vary across targets. The DSL must specify its own semantics.

### 22.2. Dates and timezones

Timezone databases, daylight saving transitions, and parsing rules vary. Use explicit `Instant`, `LocalDate`, and explicit timezone types to avoid ambiguity.

### 22.3. Strings and collation

Unicode normalization, case folding, and collation rules differ across runtimes and databases. String comparisons need explicit semantics.

### 22.4. Null semantics

SQL `NULL` and host-language `null` behave differently. Query DSLs must specify three-valued logic or explicit mapping rules.

### 22.5. Ordering

Maps or collections may not preserve iteration order. Whenever output order must be deterministic, require explicit sort keys.

### 22.6. Concurrency

Thread scheduling and transaction isolation vary across runtimes. Never rely on unspecified race behavior.

### 22.7. Error semantics

One target may throw exceptions while another returns error codes. Adapters must normalize errors into a shared error model without losing essential context.

## 23. Lifecycle Governance for Dependencies

Track dependencies from initial selection through retirement.

### 23.1. Evaluation

Test tools against representative workloads rather than relying on demos or marketing claims.

### 23.2. Adoption

Record owner, version, license, security contact, operational dependencies, and integration boundaries.

### 23.3. Upgrades

Maintain upgrade schedules, compatibility tests, and rollback procedures. Track end-of-life and support windows.

### 23.4. Incidents

During a tool outage or vulnerability disclosure, know which components are affected and how to mitigate impact.

### 23.5. Replacement

Maintain a plan to migrate APIs, data, and workflows. Keep export formats and contract tests intact to prevent surprises.

### 23.6. Retirement

When retiring a dependency, remove integrations, secrets, permissions, plugins, and transitive packages, verifying no artifact or job still relies on it.

## 24. Common Mistakes in Managing Tool Dependencies

**Choosing a tool merely for popularity.** The tool may misalign with DSL semantics or workloads. Evaluate with use cases and prototypes.

**Pulling vendor APIs into the domain core.** Vendor changes ripple across the codebase. Place adapters at meaningful boundaries.

**Abstracting too early and too broadly.** Overly general interfaces are awkward to use and force maintaining unused semantics. Abstract current needs with deliberate room to extend.

**Assuming open standards equal portability.** Implementations still diverge in semantics and features. Rely on conformance tests.

**Failing to store data in exportable formats.** Data and metadata get trapped if you leave the tool. Verify export capability during selection.

**Not pinning dependencies.** Builds drift silently over time. Use lockfiles and version policies.

**Upgrading multiple tools at once.** Makes pinpointing regressions difficult. Break upgrades into verifiable steps.

**Ignoring transitive dependencies.** Vulnerabilities or license conflicts often enter transitively. Generate SBOMs and scan regularly.

**Omitting exit costs.** Low upfront pricing can hide high future migration costs. Document exit strategies for critical dependencies.

**Pursuing multi-cloud without a need.** Adds complexity while forfeiting managed-service leverage. Establish business drivers first.

**Untested adapters.** Backends can silently return diverging results. Run a shared conformance suite.

**Missing ownership.** Dependencies stagnate and miss security patches. Assign an owner to every critical dependency.

## 25. Process for Evaluating and Deciding on Tool Dependencies

Follow a structured workflow:

1. **State the need:** define the problem the tool must solve.
2. **Define the scope:** parser, IDE, build, runtime, database, cloud, or operations.
3. **List options:** build in-house, open-source, managed service, or proprietary platform.
4. **Prototype:** test against realistic workloads and integrations.
5. **Assess semantics:** verify the tool does not impose conflicting behavior on the DSL.
6. **Assess portability:** check whether source, data, artifacts, and runtime can migrate.
7. **Assess cost:** licensing, engineering, operations, support, and exit costs.
8. **Assess security:** patching, supply chain, identity, data ownership, and isolation.
9. **Design boundaries:** domain interfaces, adapters, open formats, and conformance tests.
10. **Record the decision:** rationale, trade-offs, owner, version policy, and exit triggers.
11. **Monitor:** upgrades, vulnerabilities, pricing changes, and end-of-life notices.
12. **Revisit:** when workloads, teams, or business strategy shift.

## 26. Conclusion

Tool dependency is an architectural trade-off spanning the entire DSL lifecycle. Parser frameworks, IDEs, build systems, runtimes, databases, cloud platforms, identity services, and observability tools accelerate delivery and operations, yet introduce coupling, upgrade burdens, vendor lock-in, ongoing costs, and disruption risks.

Good design does not mean avoiding every dependency. Keep core domain semantics and critical contracts independent, place adapters at high-value boundaries, adopt open standards where practical, validate portability via conformance suites, and store sources, data, and artifacts in exportable formats. Whenever deep dependency is accepted deliberately, back it with an owner, version policy, security monitoring, cost forecast, and exit strategy.

Evaluate tools against real requirements, workloads, semantics, full lifecycle costs, and resilience. When you know exactly what the system depends on and plan for change, your team can harness external tooling ecosystems without surrendering control of the DSL or product.
