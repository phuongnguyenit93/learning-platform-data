# Dividing Responsibilities Between Application Teams and the Runtime Platform

An application may be developed by one team yet run on infrastructure built and operated by another team. The application team understands the business domain, source code, and service behavior; the platform team is responsible for providing the execution environment, deployment tooling, and shared capabilities. If responsibility boundaries are unclear, incidents easily bounce back and forth between teams: the application team blames cluster bugs, the platform team blames workload misconfigurations, and users remain unable to access the service.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, dividing responsibilities is part of managing the deployment lifecycle. Artifacts, configuration, target environments, health checks, traffic management, and post-release verification all require clear ownership. The goal is for each team to operate autonomously within its domain of expertise while collaborating through agreed contracts and workflows.

## 1. Two Teams Responsible for Two Distinct Layers

The **application team** builds and operates business services. This team owns source code, business logic, application-level dependencies, service-specific configuration, request serving, and the user impact of releases.

The **platform team** builds and operates the platform used by applications. The platform may encompass compute, container orchestration, networking, storage, identity, secrets integration, CI/CD, service discovery, observability, and shared guardrails. The platform team provides standardized ways for application teams to deploy and operate services.

This boundary does not necessarily align with the traditional divide between "development" and "operations". The application team remains accountable for service quality and reliability after release. The platform team remains accountable for operating the platform as a product, keeping shared capabilities stable and secure.

~~~mermaid
flowchart TB
    U[Users and calling systems]
    subgraph APP[Application team]
      A1[Source code and business logic]
      A2[Service artifacts and configuration]
      A3[Health checks and app telemetry]
      A4[SLOs and service incident response]
    end
    subgraph PLATFORM[Platform team]
      P1[Compute and orchestration]
      P2[Networking, storage, and identity]
      P3[CI/CD and developer tooling]
      P4[Shared observability and guardrails]
    end
    U --> APP
    APP --> PLATFORM
    PLATFORM --> APP
~~~

The diagram illustrates how the two layers depend on each other. Applications need the platform to run; the platform needs accurately declared workloads to schedule, allocate resources, route traffic, and observe health. Operational quality is the result of collaboration between both sides.

## 2. What Does the Application Team Own?

The application team owns the behavior visible to users and calling systems. The team must understand what the application does, what resources it requires, and what conditions prove the service is operating properly.

Typical responsibilities include:

- **Source code and business logic:** Designing, implementing, reviewing, testing, and maintaining application code.
- **Artifacts:** Building, testing, packaging, versioning, and providing artifact provenance.
- **Application dependencies:** Managing libraries, runtime dependencies, API clients, and protocol compatibility.
- **Service configuration:** Declaring endpoints, timeouts, retries, feature flags, and environment-specific business parameters.
- **Operational contract:** Exposing ports, protocols, readiness/liveness endpoints, CPU/memory requests, concurrency limits, and traffic characteristics.
- **Data and migrations:** Designing schemas, cross-release data compatibility, application-level backup/restore, and testing migrations.
- **Application observability:** Emitting structured logs, business metrics, traces, dashboards, and alerts to isolate faults in service logic.
- **Service reliability:** Defining appropriate SLIs/SLOs, tracking error budgets, responding to incidents, and fixing root causes.
- **Releases:** Deciding release contents, verifying post-deploy behavior, and executing application rollbacks when needed.
- **Service lifecycle:** Managing clients, dependencies, deprecation, transitions, and service decommissioning.

For example, the application team manages whether an order-creation API returns the right status codes, handles idempotency on client retries, and maintains compatibility with the current schema. The platform team may provide gateways, autoscaling, and log pipelines, yet cannot decide on behalf of the application team whether an order is valid under business rules.

## 3. What Does the Platform Team Own?

The platform team is responsible for providing a repeatable, guarded, and observable execution environment. The platform should be treated as an internal product whose primary users are development teams.

Typical responsibilities include:

- **Compute and orchestration:** Clusters, node pools, schedulers, container runtimes, platform autoscaling, and control plane upgrades.
- **Shared networking:** Routing, ingress controllers, load balancer integration, DNS, network policies, and cross-environment connectivity.
- **Platform storage and data:** Provisioners, volume lifecycles, storage classes, infrastructure backups, and resilience of platform services.
- **Platform identity and security:** Workload identity, RBAC, policy enforcement, secret manager integration, certificate automation, and patching.
- **Developer tooling:** Repository templates, standard pipelines, build/deploy systems, test environments, and self-service portals.
- **Shared observability:** Collecting logs, metrics, and traces, along with infrastructure dashboards and platform health alerts.
- **Guardrails:** Quotas, policies, admission controls, image policies, network isolation, and secure defaults.
- **Capacity and cost:** Capacity planning, resource allocation, cost attribution, limits, and usage alerts.
- **Platform reliability:** SLOs for clusters, registries, pipelines, gateways, secret services, and shared components.
- **Support and documentation:** Usage guides, troubleshooting docs, maintenance announcements, and exception-handling processes.

For instance, the platform team ensures clusters have sufficient node capacity, the scheduler functions, ingress controllers pick up configurations, and telemetry reaches central systems. When a cluster fails to schedule workloads, the platform team investigates the cluster layer; when an application returns business errors despite healthy pods, the application team investigates service logic and dependencies.

## 4. Activity-Based Responsibility Matrix

Practical boundaries should be documented as a responsibility agreement. The table below is a reference model; each organization should adapt it to its actual architecture, scale, and authorities.

| Activity | Application Team | Platform Team | Joint Coordination |
|---|---|---|---|
| Developing business logic | Primary owner | Tooling support | No |
| Building and testing app code | Primary owner | Provides runners/tooling | When pipeline fails due to platform |
| Registry and artifact storage | Ensures valid artifacts with provenance | Operates registry, permissions, and retention | Policy definition |
| Cluster/runtime | Declares workload requirements | Operates cluster and runtime | Compatibility verification |
| Manifest/deployment config | Owns application behavior settings | Provides schemas/templates and policies | High-risk change reviews |
| Network exposure | Defines traffic flows and access needs | Provides ingress, DNS, policies, and gateways | Route and security confirmation |
| Secrets | Identifies needed secrets and how app reads them | Provides secret manager and integration | Rotation and incident response |
| Health checks | Implements and maintains check endpoints/logic | Provides probe mechanisms and orchestration | Timeout/threshold alignment |
| Autoscaling | Declares metrics and load profile | Provides autoscalers and capacity | Load behavior verification |
| Telemetry | Emits business logs, metrics, and traces | Provides collectors and backends | Label and retention standards |
| SLOs | Owns service SLOs | Owns platform SLOs | Dependency and error budget alignment |
| Incidents | Investigates app faults and business impact | Investigates infra/platform faults | Incident commander coordination |
| Rollbacks | Decides and executes app rollbacks | Supports platform/traffic recovery | When faults span boundaries |
| Cluster upgrades | Tests application compatibility | Plans and executes upgrades | Change window coordination |
| Decommissioning | Confirms clients, data, and business shutdown | Reclaims platform resources | Inventory and verification |

A helpful rule of thumb: the team that owns a component owns its behavior and lifecycle; the team providing the platform owns the availability and reliability of shared services. Whenever an activity spans multiple parties, designate a single person or team to coordinate the final decision.

## 5. The Contract Between Application and Platform

Application teams should not have to understand every internal cluster detail to deploy a service. Nor can the platform team guess which resources, permissions, or behaviors an application needs. Both sides need a **workload contract**: the set of declarations the application provides and the guarantees the platform commits to support.

### Information Applications Must Declare

| Group | Example Information | Purpose |
|---|---|---|
| Identity | Service name, owner, environment, release | Tracking and authorization |
| Artifact | Image/package, digest, version | Pinpointing exact running code |
| Runtime | Port, protocol, command, runtime version | Launching the workload |
| Resources | CPU, memory, ephemeral storage | Scheduling and quotas |
| Health | Startup, readiness, liveness | Instance lifecycle orchestration |
| Scaling | Min/max replicas, concurrency, metrics | Handling load |
| Traffic | Internal/external, paths, hostnames, timeouts | Routing and protection |
| Identity | Service account, dependency permissions | Least-privilege access |
| Secrets | Secret references and mount/injection method | Secure connectivity |
| Observability | Log format, metrics, traces, labels | Troubleshooting and monitoring |
| Availability | Disruption tolerance, zones, SLO | Meeting availability targets |

### Platform Guarantees to Publish

The platform should clearly document:

- Supported runtimes and versions.
- How deployments, updates, and rollbacks operate.
- Resource limits, quotas, and how to request increases.
- Networking, identity, and secret policies.
- How health checks and autoscaling are configured.
- How logs, metrics, and traces are collected and retained.
- SLOs, maintenance windows, support channels, and incident reporting paths.
- Compatibility guarantees, deprecation notice periods, and upgrade procedures.

This contract can be expressed via YAML schemas, APIs, templates, service catalogs, or documentation. Crucially, fields and commitments must be verifiable, have clear owners, and be versioned.

## 6. Platform as a Product: Providing Standard Deployment Paths

A strong platform is more than a collection of servers and tools. It must help application teams accomplish their work with fewer manual steps and less deep infrastructure expertise.

### Golden Paths and Self-Service

A **golden path** is a standardized, paved workflow for a class of workloads. For example, an application team creates a service from a template and declares its image, resources, health checks, and dependencies; the pipeline automatically builds, scans, deploys to staging, runs smoke tests, and opens a production promotion request.

Self-service enables application teams to provision namespaces, database schemas, queues, or endpoints under pre-approved policies. The platform exposes APIs and guardrails so actions remain repeatable and auditable.

A golden path should include:

- Versioned, maintainable templates.
- Secure defaults for networking, identity, resources, and telemetry.
- Standardized build/deploy pipelines.
- Debugging guides and complete working examples.
- Template upgrade processes and change notifications.
- An exception request process when requirements fall outside defaults.

A golden path should not lock every application into a rigid configuration. The platform must allow justified customization, such as higher memory limits, private connectivity, or specialized deployment zones.

### Measuring Internal User Experience

The platform team should track metrics such as time from service creation to first successful deployment, pipeline success rate, wait time for environment provisioning, manual step count, support ticket volume, and golden path adoption. These indicators show whether the platform helps development teams deliver faster and more reliably.

If a self-service workflow fails repeatedly, the platform team should improve the UI, validation, or error messages rather than expecting every team to learn internal system workarounds.

## 7. Dividing Responsibilities Across the Deployment Workflow

A deployment workflow can be structured around clear handoff points.

~~~mermaid
sequenceDiagram
    participant App as Application team
    participant CI as CI/CD
    participant Plat as Platform team
    participant Run as Runtime platform
    participant Obs as Observability

    App->>CI: Commit code and service config
    CI->>CI: Build, test, scan, create artifact
    CI->>Plat: Request deployment per workload contract
    Plat->>Plat: Validate policies, quotas, and permissions
    Plat->>Run: Provision/update workload
    Run-->>Plat: Scheduling and runtime status
    Plat-->>App: Deploy result and endpoint
    Run->>Obs: Runtime logs/metrics
    App->>Obs: Application logs/metrics/traces
    App->>App: Smoke tests and business checks
    App->>Plat: Request promote/traffic shift
    Plat->>Run: Update routing per policy
    Run->>Obs: Release-tagged telemetry
    App->>App: Verify SLOs and release decision
~~~

This flow does not require manual handoffs at every stage. On a well-automated platform, application team requests execute via APIs or pipelines; the platform team intervenes only when policies, capacity, or platform incidents require attention.

### Before Deployment

- The application team confirms artifacts, tests, migrations, configuration, resource requests, and health endpoints.
- The platform team maintains runtimes, registries, runners, policies, and shared dependencies.
- Both sides align on change windows if a release impacts clusters, networks, or platform services.

### During Deployment

- The pipeline validates artifacts and policies prior to deploy.
- The platform creates or updates workloads and tracks scheduling, readiness, and routing.
- The application team checks logs, metrics, traces, and business flows.
- If errors emerge, both teams isolate the failing layer using telemetry and defined ownership.

### After Deployment

- The application team verifies functionality, SLIs/SLOs, and business metrics.
- The platform team verifies runtime health, capacity, networking, and shared components.
- Release results, artifact digests, configurations, and routing changes are saved for traceability.

## 8. Security and Compliance Responsibilities

Security cannot be handed solely to one team. The application team understands the data and business flows; the platform team understands the execution environment, workload identities, and shared protections.

The **application team** owns input validation, business authorization, data protection in application logic, dependency management, fixing code vulnerabilities, and keeping secrets or sensitive data out of logs.

The **platform team** owns protecting clusters, nodes, image registries, network boundaries, control planes, workload identities, policy enforcement, secret integration, and platform patching.

**Both teams collaborate** on threat modeling, data classification, certificate management, cross-layer vulnerability remediation, security incident investigations, and providing audit evidence.

For example, the platform may provision a service account granted access only to a specific queue. The application team must use that identity properly, enforce business-level authorization, and avoid putting sensitive data into messages or logs. Proper infrastructure permissions do not replace authorization checks inside the application.

## 9. Observability, SLOs, and Cross-Layer Incident Response

A service can fail while the cluster remains healthy; conversely, an application with zero code bugs may become unreachable due to node, DNS, storage, or gateway failures. Therefore, telemetry must distinguish signals at the application layer from those at the platform layer.

| Signal | Monitored by Application Team | Monitored by Platform Team |
|---|---|---|
| Error rate | Business errors, HTTP/gRPC status codes, dependency failures | Ingress, network, runtime, and control plane errors |
| Latency | Business processing time, dependency calls | Scheduling delay, gateway, storage/network latency |
| Availability | Successful business request rate | Runtime and backing platform service availability |
| Saturation | Worker pools, connection pools, in-app queues | Node CPU/memory, disk, network, and capacity |
| Logs/traces | Stack traces, request context, business identifiers | Cluster, runtime, controller, and platform service events |

### Distinguishing Application SLOs and Platform SLOs

Application SLOs measure user experience—such as order-creation success rate or API p95 latency. Platform SLOs measure platform capability delivery—such as deployment success rate or ingress availability.

These two SLO categories are related but not interchangeable. The platform meeting its SLO does not guarantee the application meets its SLO; applications can fail due to logic, data, or external dependencies. An application meeting its SLO over a period also does not prove the platform has satisfied all capacity or recovery requirements.

### Incident Response Workflow

During an incident:

1. Determine impact scope and affected services, tenants, or regions.
2. Inspect end-to-end signals from client to application and dependencies.
3. Correlate error timestamps with recent releases, configuration updates, and infrastructure changes.
4. Identify the owning layer for suspected components; assign an incident commander if multiple teams are affected.
5. Restore service via rollback, traffic shift, scaling, or failover as appropriate.
6. Verify recovery metrics from the user's perspective.
7. Conduct a post-incident review, document root causes, and assign action items to proper owners.

Application teams should not close an incident merely because pods show Ready; platform teams should not close an incident merely because the cluster looks green. Final recovery criteria must tie back to service experience and business impact.

## 10. Managing Changes, Exceptions, and Platform Upgrades

Shared platforms must routinely upgrade runtimes, clusters, ingress controllers, policies, or agents. Because these changes can affect many services simultaneously, the platform team must publish schedules and compatibility details.

A solid change process includes:

- Identifying affected components, versions, and workloads.
- Publishing timelines, rationale, behavioral changes, and migration guides.
- Testing compatibility in staging environments or against representative workloads.
- Giving application teams adequate lead time to address required changes.
- Rolling out in waves, monitoring error signals, and keeping halt/recovery plans ready.
- Retiring deprecated versions according to published schedules.

If an application requires a configuration outside the golden path, an exception request should state the reason, scope, owner, risk, and review expiration date. The platform team evaluates impacts on security, capacity, and supportability. Exceptions should have expiration dates or exit criteria so they do not become permanent, unowned custom setups.

## 11. Example: Deploying a Checkout Service on Kubernetes

Suppose the Commerce team builds a checkout service running on Kubernetes operated by the Platform team.

**The Platform team prepares the platform:** Maintains clusters and node pools, configures CNI, ingress controllers, CSI, workload identity, registry access, policies, quotas, logging, and metrics. Platform publishes Deployment/Service templates, resource request rules, probe conventions, and hostname request workflows.

**The Commerce team prepares the application:** Builds the checkout image with a digest, runs tests, declares ports, readiness endpoints, resource requests/limits, minimum replica counts, configuration variables, and secret references. The team also prepares compatible migrations and dashboards tracking payment success rates.

**During deployment:** The pipeline validates the image and manifests. The platform verifies policies, quotas, and permissions, then the scheduler places pods onto suitable nodes. Ingress routes requests to the Service only once pods pass readiness. Commerce runs smoke tests against the live hostname and checks the checkout flow using test transactions.

**When errors occur:** If pods fail to schedule due to capacity shortages, Platform investigates node pools and quotas. If pods are Ready but endpoints return errors due to fee calculation logic, Commerce investigates code, data, and business dependencies. If ingress returns HTTP 502 due to backend configuration or networking, both teams jointly check routes, service endpoints, and telemetry.

**During cluster upgrades:** Platform announces the new Kubernetes version and checks deprecated APIs and node images. Commerce verifies manifests, client libraries, and workload behavior in test environments, then confirms readiness during the upgrade window. Platform upgrades node pools incrementally while monitoring cluster health.

This example illustrates how each team holds clear ownership while sharing a common understanding of the interfaces connecting applications and platform.

## 12. Organizational Models and Choosing the Right Fit

No single organizational model fits every company. Common patterns include:

| Model | Organization | Strengths | Challenges |
|---|---|---|---|
| Centralized ops team | One team operates infrastructure and handles requests from multiple app teams | Concentrated expertise, unified control | Easily forms ticket queues and slows self-service |
| Platform engineering | Platform team builds self-service products for developers | Boosts autonomy, standardization, and reuse | Requires investment in UX, APIs, docs, and support |
| You-build-it-you-run-it app teams | Each team owns most of the stack from code to runtime | Ownership close to product, fast feedback | Prone to duplicated tooling and inconsistent standards |
| Federated model | Platform sets shared standards; product teams extend within guardrails | Balances autonomy and control | Demands clear governance and ownership boundaries |

For organizations with multiple teams and services, platform engineering often delivers value by packaging shared capabilities into products with clear interfaces and SLAs. For small systems, one team may cover both application and platform duties; even then, ownership by component and incident type should be explicitly documented.

## 13. Anti-Patterns to Avoid

- **"Throwing apps over the wall" after deploy:** The application team disengages once the pipeline turns green, leaving operations without owners who understand the logic.
- **Platform becoming a ticket queue:** Every minor change requires a manual ticket, slowing delivery and encouraging teams to bypass processes.
- **Every app team managing all infrastructure independently:** Each team builds bespoke pipelines, policies, and monitoring, raising maintenance costs and risk.
- **Missing workload contracts:** The platform must guess ports, resources, health checks, and permissions needed by applications.
- **Measuring only cluster health:** Nodes and pods report green while user experience remains broken.
- **Uncontrolled shared admin permissions:** Multiple teams can alter shared resources without auditing or clear ownership.
- **Permanent unreviewed exceptions:** One-off setups persist indefinitely, blocking upgrades and lacking accountable owners.
- **Silent deprecations:** The platform removes old APIs or runtimes before workloads finish migrating.
- **Missing incident commander:** Multiple teams investigate concurrently with no one coordinating priorities and recovery decisions.

To avoid these pitfalls, publish a service catalog, ownership records, workload contracts, SLOs, change procedures, and support channels. Operational metrics should be sliced by service and by layer to pinpoint the right owner when failures arise.

## 14. Checklist for Establishing Responsibilities Before Production

### Application Team

- [ ] Technical owner and business owner assigned.
- [ ] Artifacts include version/digest, tests, and provenance.
- [ ] Configuration, secret references, resource requests, and dependencies declared.
- [ ] Readiness/liveness checks and smoke tests reflect actual serving capability.
- [ ] Logs, metrics, traces, and dashboards expose business signals.
- [ ] SLOs, alerts, runbooks, and rollback plans defined.
- [ ] Migrations and cross-version data compatibility verified.

### Platform Team

- [ ] Runtimes, clusters, and node capacity meet requirements.
- [ ] Networking, DNS, ingress, storage, and identities provisioned per policy.
- [ ] CI/CD, registries, secret integration, and telemetry operational.
- [ ] Quotas, guardrails, and self-service mechanisms published.
- [ ] Platform SLOs, maintenance schedules, and support channels available.
- [ ] Upgrade guides, deprecation notices, and incident docs up to date.

### Jointly Confirmed by Both Teams

- [ ] Workload contract and ownership boundaries agreed upon.
- [ ] Dependencies, data flows, and security boundaries reviewed.
- [ ] Clear method exists to distinguish application faults from platform faults.
- [ ] Incident, rollback, traffic shift, and escalation procedures documented.
- [ ] Release includes post-deployment verification and evidence retention.
- [ ] Exceptions have owners, rationale, and review expiration dates.

## Conclusion

The application team is responsible for source code, artifacts, service-specific configuration, data, business behavior, and service reliability. The platform team is responsible for shared runtimes, infrastructure, deployment tooling, guardrails, capacity, and reliability of the platform itself. Both sides collaborate through workload contracts, telemetry, SLOs, and shared change, release, and incident workflows.

When ownership is unambiguous and the platform offers guarded self-service paths, application teams can focus on improving products while the platform team maintains a stable execution environment. Every deployment then has an accountable owner, a clear target state, and concrete evidence to verify the outcome.
