# Deployment Units: Applications, Services, Tasks, and Shared Components

Before designing a CI/CD pipeline, you need to determine the units by which the system will be released. A product may consist of a web interface, an API, background processing workers, scheduled tasks, and shared components. If everything is bundled into a single package, every small change may force a deployment of the entire system. If split too finely, the operations team has to manage more artifacts, configurations, dependencies, and releases.

A **deployment unit** is the scope of software or a component that can be packaged, configured, deployed into an environment, and monitored as a single object in the release process. This unit can be an entire application, a service, a background task, or a shared component. Choosing the right boundaries helps balance release velocity, scalability, reliability, and operational cost.

## 1. Applications: Releasing a Product as a Single Unit

An application is typically a product-level unit recognized by users or other systems. An application may contain multiple internal modules that are built and deployed together. For example, an internal management application has its UI, API, and business logic packaged into a single artifact or a set of artifacts that are always released synchronously.

The monolithic deployment model is suitable when parts of the product change together, share a common lifecycle, have moderate operational scale, and need to keep deployment simple. A single pipeline can build one artifact, run tests, and deploy the entire application to the target environment.

A monolithic application does not mean the source code has to be messy or unmodularized. A system can still separate modules by business domain, define internal interfaces, and test them independently while maintaining a single release unit. This approach is commonly called a modular monolith.

Limitations arise when different parts have very different release cadences, scaling needs, or resource requirements. For example, a change in a reporting feature that requires re-releasing the entire application can increase wait times and expand the impact scope of a single rollout.

## 2. Services: Deploying an Independently Operable Capability

A service is a software component that provides a capability through a defined interface, typically an HTTP API, gRPC, a message broker, or another internal protocol. A system may consist of multiple services, each built, released, configured, scaled, and monitored independently.

For example, an e-commerce platform may be split into `catalog-service` for catalog management, `order-service` for order processing, and `payment-service` for payment integration. Each service can have its own image, version, pipeline, and deployment configuration. The team owning a service can release changes as long as the communication contract with related components remains compatible.

A service is only truly independent in deployment when it has clear operational boundaries. You need to define:

- **Interfaces and contracts:** the APIs or message schemas used by callers, along with compatibility rules for changes.
- **Data ownership:** which service is responsible for writing and maintaining business data; avoid letting multiple services directly modify the same database in an uncontrolled manner.
- **Configuration and secrets:** environment variables, dependency endpoints, access permissions, and secrets provisioned for the right service.
- **Operational lifecycle:** health checks, logging, metrics, tracing, resource limits, and rollback procedures.
- **Ownership:** the team or owner responsible for building, releasing, supporting, and handling incidents.

Splitting into services enables independent releases and scaling, but increases the number of components that need monitoring. Network communication also introduces latency, connection errors, timeouts, and the requirement to handle scenarios where a dependent service is temporarily unavailable. Therefore, do not split services merely to hit an architectural target number; boundaries should reflect actual change and operational needs.

## 3. Tasks: Deploying Background or Scheduled Programs

A task (or job) is an execution unit designed to complete work with a clear start and end, or triggered on a schedule or by an event. Unlike an API service that typically runs continuously to accept requests, a task may run for a short duration and then exit.

Common examples include:

- A nightly job importing data from an external system.
- A worker consuming messages from a queue to send emails or process orders.
- An on-demand task generating large reports.
- A job cleaning up expired data or syncing a search index.
- A migration task run in a controlled manner during a release.

A task can share source code or a base image with a service, while its startup command, permissions, resources, and retry policy may differ. For instance, the `billing-worker` image can run a command for continuous queue processing, whereas `billing-reconcile` uses the same business library but runs once on a schedule to reconcile transactions.

When designing a deployment unit for a task, clearly decide:

- **Trigger:** scheduled, event-driven, on-demand, or continuous queue consumption.
- **Safe repeatability:** if a job is retried or rerun after a timeout, will the result be duplicated? Critical operations should have idempotency mechanisms or detect already-processed work.
- **Time limits and retries:** execution timeout, retry count, backoff, and conditions for moving messages to a dead-letter queue.
- **Status and observability:** recording job ID, attempt count, start/end timestamps, processed record count, and outcome.
- **Resources and permissions:** allocating CPU, memory, network, and data access scoped strictly to the work required.

Packaging a task as a separate unit allows changing schedules, scaling workers, and setting resource limits independently. However, a task may still depend on the data schema or API of another service; contract changes must be coordinated in a safe order.

## 4. Shared Components: Libraries, Base Images, and Platform Services

A shared component is reused by multiple applications or services. This concept covers several types with different deployment lifecycles, so two main groups should be distinguished.

**Components embedded into applications:** libraries, SDKs, shared modules, or base images. They are typically built and published as packages or images, and then integrated into the consuming application's artifact. A logging library version `3.2.0` may be used by multiple services, but updating the library does not automatically change running processes. Each application usually has to update the dependency, rebuild, and deploy a new artifact to adopt that version.

**Components running as separate services:** for example, identity systems, message brokers, shared caches, service discovery, or configuration platforms. These components have their own runtime, endpoints, configuration, scalability, and maintenance schedules. Many applications connect to them over the network; therefore, a change or outage in a shared component can affect multiple systems simultaneously.

| Component Type | How It Is Used | Common Release Unit |
|---|---|---|
| Library/SDK | Linked or packaged into the application | Versioned package; consuming applications need to rebuild and redeploy |
| Base image | Serves as the foundation to build application images | Base image; consuming images need to rebuild to receive changes |
| Identity service | Called by multiple applications via API or authentication protocols | A service deployment with its own version and configuration |
| Message broker/cache | Multiple components connect to exchange messages or store temporary data | Service cluster or platform resource with its own upgrade process |

Shared components help avoid duplicating functionality and establish consistent operations. In return, they can become a broad impact point or bottleneck if there is an incompatible version, misconfiguration, or infrastructure failure. Version management, published contracts, compatibility testing, and rollout/rollback planning should match the component's user scope.

## 5. Comparing Deployment Units

| Unit | Typical Lifecycle | When Suitable | What Needs to Be Managed |
|---|---|---|---|
| Application | Multiple modules released together | Parts change and operate synchronously | Large rollout scope, build and test time for the whole application |
| Service | Runs continuously, provides APIs or communicates via messages | Need to release, scale, or own business capability independently | Communication contracts, data, network dependencies, and monitoring |
| Task | Runs once, on a schedule, or processes a queue | Background work, batch jobs, asynchronous processing | Retries, idempotency, timeouts, and execution results |
| Shared component | Embedded into other artifacts or runs as a platform service | Multiple systems need to reuse a capability | Version compatibility, blast radius, and upgrade coordination |

No single unit type is always right for every system. One product may use a monolithic application for the UI and core business logic, a separate service for payments, several queue-processing workers, and a shared identity service. What matters is that each unit has a clear reason to exist and explainable release boundaries.

## 6. Choosing Deployment Boundaries

When deciding whether to split or combine components, consider the following questions:

1. **Are changes independent?** If one part frequently needs to be released without changing others, that is a sign it can be separated into its own deployment unit.
2. **Do scaling needs differ?** An image-processing worker may need heavy CPU/GPU while an API only needs moderate resources. Splitting them allows provisioning resources according to load.
3. **Do execution lifecycles differ?** A continuously running API and a nightly job typically need different schedules, permissions, and retry policies.
4. **Are data and contract boundaries clear?** If two components always have to change together because they share internal structures, splitting them can create high coordination overhead.
5. **Can they be operated and observed independently?** Each unit needs appropriate health checks or completion signals, logs, metrics, alerts, and an accountable owner.
6. **What is the release impact scope?** Shared components can affect many applications; compatibility evaluation and controlled rollouts are required.

A practical rule is to start from business boundaries and change lifecycles. Split only when the benefits in release velocity, scaling, fault isolation, or ownership outweigh the cost of managing communication and infrastructure. When parts always need to be released together, keeping them in the same unit can be simpler and safer.

## 7. Example: Defining Deployment Units for an E-Commerce Platform

Suppose an e-commerce platform has features for browsing products, placing orders, processing payments, sending notifications, and generating reports. A reasonable breakdown could be:

```mermaid
flowchart TD
    U[Web application] --> API[Order API service]
    API --> PAY[Payment service]
    API --> Q[Message queue]
    Q --> W[Notification worker]
    Q --> R[Reporting job]
    API --> ID[Shared identity service]
    PAY --> ID
    W --> LIB[Shared logging library]
```

- `web-application` contains the user interface and is released when UI changes occur.
- `order-api` provides the ordering API and can scale according to request traffic.
- `payment-service` is managed separately due to external integrations, access permissions, and distinct operational requirements.
- `notification-worker` consumes from the queue and can scale up worker count when message volume increases.
- `reporting-job` runs on a schedule or on demand, and may consume high resources for short periods.
- `identity-service` is a shared service called by multiple applications via a published protocol.
- `shared-logging-library` is a package embedded into artifacts at build time; updating the package requires consuming applications to rebuild to pick up the new version.

This is just one option. If the product is still small and features change together, the team can keep `order-api` and `payment` in a modular monolith first, then split them when proven operational needs arise. The deployment unit map should reflect how the system is actually built, configured, released, and supported.

## 8. Coordinating Deployments Across Units

When a change spans multiple units, the pipeline needs to represent dependency relationships. For example, a new version of the identity service might add a field to a token. If consuming services do not yet understand the new field, an uncoordinated simultaneous deployment can cause authentication errors.

Risk mitigation measures include:

- Designing API and schema changes to be backward-compatible during the transition period.
- Deploying the provider first if the new version still supports old consumers; then updating consumers in batches.
- Using expand-and-contract for data structure changes: add the new structure, migrate consumers, verify, and only then remove the old structure.
- Tagging each unit with artifact version, deployment revision, and configuration for traceability.
- Checking health and business signals after each batch; halting the rollout if verification conditions fail.
- Preparing separate rollback procedures for each unit while considering data and contract compatibility when reverting to a previous version.

Dependency-ordered deployment does not have to be a rigid sequence for every release. If contracts are compatible, units can roll out independently or in parallel. If a change breaks compatibility, it must be broken down into verifiable transition steps with recovery options.

## 9. Common Boundary Design Mistakes

- **Over-splitting into tiny services:** every change requires coordinating multiple pipelines and network calls; the team takes on extra monitoring, security, configuration, and distributed troubleshooting overhead.
- **Bundling tasks into services unnecessarily:** batch jobs can consume API CPU or memory, increasing request latency and making separate scaling policies difficult.
- **Treating shared libraries like runtime services:** a library embedded in an artifact cannot be upgraded in running processes simply by publishing the package; consuming applications must rebuild and redeploy.
- **Not managing contracts:** a provider service changes an API or message schema without checking consumers, making independent releases unsafe.
- **No clear ownership:** when a deployment unit fails, it is unclear which team is responsible for monitoring and recovery.
- **Splitting units while sharing uncontrolled state:** multiple components writing to the same internal data can create hidden dependencies, losing the benefits of independent releases.

When planning a deployment, explicitly document the list of units, corresponding artifacts, target environments, configurations, dependencies, owners, and post-release verification methods. This map serves as the basis for organizing CI/CD pipelines, choosing rollout strategies, and defining rollback scopes for each part of the system.
