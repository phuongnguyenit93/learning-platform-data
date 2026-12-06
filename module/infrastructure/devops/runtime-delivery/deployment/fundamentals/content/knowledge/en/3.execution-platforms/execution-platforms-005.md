# Execution Platforms

## Deploying on Managed Application Platforms

A managed application platform provides an application runtime environment as a service. The development team submits source code or an artifact to the platform and declares the configuration and resources the application needs; the platform provider manages most of the underlying operational work such as servers, operating systems, supported runtimes, load balancing, and various scaling, monitoring, or update mechanisms. This model is commonly referred to as Platform as a Service (PaaS), although exact service boundaries differ across products.

Platforms such as Azure App Service, Google App Engine, AWS Elastic Beanstalk, and Heroku are familiar examples of this approach. They allow teams to focus on the application lifecycle instead of managing individual servers. However, "managed" does not mean all operational responsibilities are handed off to the provider. The application team must still select the right artifact, configure the environment securely, design the application to fit the runtime, manage data, and verify the version after deployment.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a managed application platform is one choice for the execution environment. This choice affects how artifacts are packaged, configuration is injected, traffic is controlled, scaling behaves, observability works, and applications recover when a release fails.

### 1. What Does a Managed Application Platform Provide?

A managed application platform typically provides one or more of the following functional layers:

- **Runtime environment:** Supported language runtimes or versions, common system libraries, web servers, or container execution environments.
- **Artifact intake:** Accepting source code, built packages, or container images from developer machines, CI/CD pipelines, or registries.
- **Application configuration:** Storing environment-specific settings such as environment variables, secret references, listening ports, runtime configurations, and connections to backing services.
- **Request routing:** Providing endpoints, TLS, routing, or load balancer integration to direct requests to active instances.
- **Instance management:** Starting, stopping, replacing instances, and optionally scaling instance counts based on configuration or load.
- **Version deployment:** Supporting slots, revisions, releases, or traffic-shifting mechanisms between old and new versions; the degree of support depends on the product.
- **Observability and operations:** Providing logs, deployment status, health checks, basic metrics, alerts, or integration with external monitoring systems.

Not every platform includes all of these capabilities or provides them the same way. Some platforms manage the build process from source code; others accept only externally built artifacts. Some automatically scale instance counts, while others require explicit limits and scaling rules. Before designing a workflow, clearly identify which features belong to the service, which require extra configuration, and which must be supplied by another service.

### 2. Division of Responsibilities Between Provider and Application Team

The platform manages part of the infrastructure and runtime environment, yet the development team still owns the application's behavior and the data it processes.

| Area | What the Platform Typically Manages | What the Application Team Remains Responsible For |
|---|---|---|
| Servers and OS | Physical or virtual servers, base OS, and partial patching | Choosing resource tiers, understanding service limits, and verifying application compatibility |
| Runtime | Providing supported runtimes and partial base updates | Selecting the appropriate version, declaring dependencies, and testing when runtimes change |
| Deployment | Accepting artifacts, provisioning instances, and providing release mechanisms | Selecting artifacts, configuring environments accurately, setting rollout gates, and verifying outcomes |
| Networking and TLS | May provide endpoints, routing, certificates, or network integrations | Setting access permissions, hostnames, connectivity policies, and verifying request flows |
| Scaling | May adjust instances according to policies or load | Declaring limits, testing scalability, and ensuring proper concurrency handling |
| Data | May integrate separate database or storage services | Designing schemas, migrations, backups, data permissions, and rollback compatibility |
| Security | Securing infrastructure layers within service scope | Securing code, dependencies, secrets, application identity, data, and access configurations |
| Observability | Providing platform status and some logs/metrics | Writing useful logs, emitting business metrics, tracking errors, and determining application health |

This is a typical responsibility model, not a uniform guarantee across all providers. Exact boundaries must be verified against service documentation, service tiers, and actual configurations. For example, a platform may patch the OS without automatically upgrading an application's framework version. A platform may report an instance as running without knowing whether a business transaction completed accurately.

### 3. Choosing How to Deliver Applications onto the Platform

Managed application platforms typically support several input types. Your choice affects build reproducibility, runtime control, and operational complexity.

| Deployment Type | Input | When Appropriate | Points to Control |
|---|---|---|---|
| Deploy from source code | Repository or source bundle | Applications matching runtimes and build conventions supported by the platform | Builds may depend on the platform environment; pin dependencies and retain build outputs |
| Deploy built package | Package, binary, or archive | When you want CI pipelines to build an artifact and promote that exact artifact across environments | Clearly define compatible runtime, directory structure, entry point, and artifact version |
| Deploy container image | Image packaging runtime and application | When a more consistent environment or container-level dependency control is required | Manage base images, vulnerabilities, registries, digests, and container resources |

**Deploying from source code** can be straightforward for small applications because the platform handles part of the build. However, you must know how the platform selects build tools, runtime versions, and build environment variables. If platform builds differ from CI builds, outcomes can diverge.

**Deploying built packages** allows the pipeline to build an artifact once and promote that exact artifact through staging and production. This helps ensure the tested version is the released version. Packages need unambiguous identifiers, access-controlled storage, and zero environment-specific secrets baked in.

**Deploying container images** packages the application along with user-space dependencies. The platform still manages the underlying infrastructure, but the application team takes on additional responsibility for building secure images, updating base images, scanning for vulnerabilities, and using immutable identifiers. Whenever possible, deploy by image digest rather than relying on a mutable tag.

Regardless of the chosen approach, separate artifact creation from applying the artifact to an environment. Pipelines can build and test in one stage, then deploy the exact accepted artifact across different environments, supplying environment-specific configuration at runtime.

### 4. Preparing Applications to Run Reliably on the Platform

The platform may create or replace instances at any time according to operational policies. Therefore, applications must follow practices that keep startup, scaling, and instance replacement safe.

**Listen on the platform-provided port.** Some platforms pass the port via an environment variable or service configuration. The application must read that value and listen on the appropriate interface. Avoid hardcoding a fixed port if the platform assigns dynamic ports.

**Keep long-lived state outside the instance.** Instances can be stopped or replaced. Files written to a local filesystem may be ephemeral or unshared across instances. Uploads, sessions, business data, and persistent state should be stored in databases, object storage, caches, or other suitable backing services.

**Support multiple concurrent instances.** When the platform scales instance counts, multiple replicas of the application process requests simultaneously. Do not rely on local memory within a single instance as a shared source of truth. Verify concurrency safety, session mechanisms, duplicate task handling, and database connection limits.

**Start up and shut down gracefully.** Applications should finish initialization before accepting traffic. When receiving a stop signal, the application should stop accepting new requests, complete or safely cancel in-flight work within the allotted grace period, close connections, and record necessary state. Do not assume instances always receive a long shutdown window.

**Provide meaningful health signals.** Health endpoints must reflect the application's ability to serve requests. Where separate readiness and liveness checks exist, readiness should indicate whether the instance is ready for traffic; liveness helps detect stuck or unresponsive processes. Avoid overly broad checks that cause transient backing-service glitches to trigger continuous restarts across all instances.

**Emit logs in a platform-collectible manner.** Many platforms collect logs from standard output/error or an integrated agent. Logs should include timestamps, severity levels, correlation IDs, and sufficient context for investigation. Never log passwords, tokens, access keys, or sensitive data.

**Respect runtime limits.** Check limits on request duration, request size, connection counts, memory, CPU, ephemeral disk space, startup duration, and background task execution time. These limits vary by platform and service tier.

### 5. Environment Configuration and Secret Management

Artifacts should contain application logic and dependencies; environment configuration should be attached at deployment or instance startup. The same artifact can run in development, staging, and production when each environment provides the appropriate configuration and access permissions.

Configuration values typically include:

- Environment name and operating mode.
- Endpoints of backing services.
- Timeout limits, concurrency settings, and connection pool sizes.
- Feature flags or logging levels.
- Secret references and identities authorized to access those secrets.

Secrets such as database passwords, API tokens, and private keys must be stored in a secret manager or equivalent secure mechanism. Platforms may integrate with a provider's secret vault or support workload identities so applications fetch secrets at runtime. Prefer granting permissions via application identity and restricting access to least privilege. Never commit secrets to repositories, package them into artifacts, pass them via easily logged command-line arguments, or print them in startup logs.

Conceptual configuration example:

~~~yaml
application:
  name: orders-api
  runtime: supported-runtime-version
  environment: production
  listen_port: platform-provided
  health_path: /health/ready
  database:
    connection_secret_ref: secret://production/orders/database
  scaling:
    min_instances: 2
    max_instances: 8
~~~

This illustrates configuration groupings rather than a specific provider's schema. Field names, secret reference syntax, and scaling declarations must follow the actual target platform.

Treat configuration changes as changes that can alter application behavior. Misconfiguration can prevent a new version from starting, point it to the wrong database, or expose unintended access. Validate configuration prior to rollout, clearly separate non-sensitive configuration from secrets, and version configuration revisions for troubleshooting.

### 6. Typical Deployment Workflow

A controlled deployment workflow on a managed application platform typically includes these steps:

1. **Create the artifact:** The pipeline takes accepted source code, installs dependencies, builds, and runs tests. The artifact is tagged with a version or digest, stored in a registry/repository, and accompanied by test results.
2. **Select the target environment:** Specify the application, region, runtime, resources, domain, network, and required backing services.
3. **Provide configuration:** Apply environment variables, secret references, identities, access permissions, and runtime limits. Do not bake secrets into the artifact.
4. **Deploy to a verification stage:** Push the artifact to staging or a non-production deployment slot/revision receiving no live traffic. Where supported, warm up new instances before shifting traffic.
5. **Verify startup and health:** Confirm startup progress, readiness, backing service connectivity, logs, and critical smoke tests.
6. **Shift traffic in a controlled manner:** Use slot swaps, revision promotion, traffic splitting, or equivalent routing mechanisms. If the platform lacks built-in support, an external load balancer or gateway may be required.
7. **Monitor after switching:** Observe error rates, latency, throughput, resource usage, and business metrics. Compare against pre-deployment baselines.
8. **Confirm or recover:** Once criteria pass, confirm the new release. If criteria fail, halt traffic increases, shift traffic back to a stable version, or deploy a planned fix.

General flow:

~~~mermaid
flowchart TD
    A["Accepted source code"] --> B["CI: build, test, and package artifact"]
    B --> C["Store identified artifact"]
    C --> D["Configure target environment"]
    D --> E["Deploy to staging or new slot"]
    E --> F["Startup, readiness, and smoke tests"]
    F --> G{"Checks passed?"}
    G -->|No| H["Fix issue or discard new version"]
    G -->|Yes| I["Shift traffic incrementally"]
    I --> J["Monitor health and business metrics"]
    J --> K{"Meets stability thresholds?"}
    K -->|Yes| L["Confirm version"]
    K -->|No| M["Halt rollout and recover"]
    M --> J
~~~

Specific terminology and actions depend on the platform. The core principle is that a new version must initialize and pass checks before receiving full traffic; traffic shifting must have stop conditions; and post-switch observation must last long enough to catch issues that appear only under real load.

### 7. Choosing an Appropriate Rollout Strategy

Managed platforms may support several release strategies. Not every product provides every strategy, and control granularity varies.

| Strategy | How It Works | Benefits | Risks or Prerequisites |
|---|---|---|---|
| In-place replacement | Updates the application directly in the current environment | Simple, fewer components | Can cause downtime; rollback depends on retaining the prior version |
| Rolling update | Replaces instances in batches | Reduces the need for parallel environments | Old and new versions run concurrently; requires API and schema compatibility |
| Blue-green or slot swap | Prepares a new environment/slot, verifies it, then switches traffic | Fast cutover and clearer fallback target | Requires capacity for two versions; must understand how config and sessions are shared |
| Canary or traffic splitting | Routes a small percentage of traffic to the new version, then increases gradually | Limits initial blast radius | Needs sensitive metrics, representative traffic, and proportional routing support |
| Revision promotion | Creates a new revision and promotes a verified revision | Clear version tracking and platform-assisted switching | Revision behavior, traffic handling, and version retention depend on the product |

When choosing a strategy, consider acceptable downtime, ability to run two versions concurrently, resource costs, session behavior, data compatibility, and observability depth. One release may use rolling updates for minor changes, while high-traffic or high-impact services require blue-green or canary releases. Complex strategies only help when measurable criteria and designated responders are in place.

### 8. Health Checks and Post-Deployment Verification

A platform may report a deployment as complete or instances as `running`. Those signals confirm only part of the process. Applications should be verified across multiple layers:

- **Process status:** Runtime has started, the application is not crash-looping, and the platform marks instances active.
- **Readiness:** The application can accept requests; configurations and essential dependencies are ready.
- **Smoke tests:** Critical paths such as login, data reads, or order creation function at a basic level.
- **Technical metrics:** Error rate, p95/p99 latency, throughput, CPU, memory, restart count, and backing-service connection counts.
- **Business metrics:** Transaction success rate, completed jobs, orders created, or product-specific KPIs.

Define baselines and acceptance thresholds upfront. For instance, only advance a rollout from 10% to 50% traffic if readiness remains stable, error rates do not exceed thresholds, and latency does not degrade noticeably during the agreed observation window. Specific thresholds must reflect the system's SLOs, load profile, and operational data.

If health checks inspect only the process without verifying serving capability, an application might be marked healthy despite lacking database connectivity. Conversely, if health checks depend too heavily on external services, a brief glitch in a dependency can cause the platform to pull all instances out of rotation. Health checks should distinguish process liveness from serving readiness.

### 9. Data Changes and Rollback Capability

A platform can switch an application back to a previous version, yet it does not automatically undo every data modification made by the new version. This demands special care when running multiple instances or when two versions serve requests simultaneously during a rollout.

For example, if a new version adds a required database column and writes records in a new format, immediately routing traffic back to the older version may cause the old code to fail when reading new records. Re-deploying the old artifact alone cannot resolve this incompatibility.

A safe workflow typically applies compatible, phased migrations:

1. **Expand schema:** Add new columns or tables in a way that keeps the older version working.
2. **Deploy compatible application:** The new version can read both old and new data while writing in the agreed format.
3. **Migrate data:** Backfill or synchronize data if needed, monitoring errors and consistency.
4. **Verify new version:** Validate read/write flows, metrics, and data integrity.
5. **Contract schema:** Remove old structures only after no running version depends on them and recovery plans have been evaluated.

Before deploying, clarify what can be rolled back, what requires rolling forward, how data is protected, and who holds decision authority. Backups are an essential safety net, though they do not replace compatible migrations because restoring an entire database risks losing data created after the backup timestamp.

### 10. Security, Networking, and Ongoing Operations

Managed platforms reduce infrastructure toil, yet they still require proper configuration:

- **Application identity:** Use managed identities or equivalent identity mechanisms where available; grant least-privilege access to databases, object storage, secret stores, and external APIs.
- **Networking:** Define public and private endpoints, outbound access, firewalls, private connectivity, and source access restrictions. Never assume all backing services reside inside a secure network automatically.
- **TLS and domains:** Verify certificates, hostnames, redirects, and protocol policies; track expiration dates if renewal is not handled automatically by the platform.
- **Dependencies and images:** Update libraries, runtimes, and base images; scan for vulnerabilities, retain build provenance, and restrict artifact publishing permissions.
- **Quotas and cost:** Monitor CPU, memory, instance, bandwidth, connection limits, and usage-based billing. Autoscaling can drive costs up rapidly during traffic spikes or anomalous load.
- **Platform changes:** Track notices regarding runtime end-of-support, quota changes, maintenance windows, and mandatory upgrades. The platform manages the underlying layer, yet changes there can still impact applications.
- **Resilience:** Define how to recover configuration, artifacts, data, and traffic when a region or platform service suffers an outage. Distinguish version rollback from full-system disaster recovery.

### 11. Example: Deploying an Orders API to a Managed Platform

Suppose a development team needs to deploy version 2.7.1 of an orders API to production. The application is packaged as a container image and runs on a managed application platform.

**Before deployment**, the pipeline builds the image, runs unit tests, checks dependencies, and scans the image. The image is stored in a registry with an immutable digest. Operations confirms the platform supports the required runtime, has sufficient quota, and has networking and identity configured.

**During deployment**, the pipeline references the exact digest, creates a new revision or slot, and attaches production configuration. The database secret is fetched via a secret reference or authorized identity. The new version starts up, passes readiness checks, and runs smoke tests with safe test data.

**When shifting traffic**, the team begins with a small traffic slice if supported by the platform. Monitoring tracks error rates, latency, and order creation success rates. If metrics remain steady, traffic increases in planned increments. If errors exceed thresholds, the rollout halts and traffic shifts back to the previous version; the team inspects logs, configuration, dependencies, and schema changes to diagnose the cause.

**After confirmation**, the team records the artifact digest, released revision, configuration version, deployment timestamp, verification results, and accountable owner. This evidence supports incident investigation and environment reproduction.

This example shows how the platform manages runtimes and instances while the team retains control over artifacts, configuration, release strategies, data, and verification criteria.

### 12. When to Choose a Managed Application Platform?

This model fits well when an application uses a supported runtime, aligns with the platform's deployment model, and the team wants to reduce server administration overhead. It is often effective for web apps, APIs, internal services, or workloads with relatively standard scaling and routing needs.

Consider alternatives or scrutinize limits closely when an application requires:

- Deep control over the OS, kernel, network stack, or specialized agents.
- Custom drivers, dedicated hardware, or highly bespoke machine configurations.
- Long-running background tasks exceeding platform execution timeouts.
- Complex networking models, service meshes, or routing policies unsupported by the service.
- Runtimes, system libraries, or protocols outside the supported catalog.
- Cost and performance predictability unmet by current service tiers.

Alternatives include IaaS when deeper server control is needed, managed container platforms when flexible container deployment and workload orchestration are needed, or serverless when request/event-driven execution and duration limits match the application. No option is universally best; weigh control, operational effort, service limits, reliability, and total cost.

### 13. Pre-Release Checklist

Before promoting a version onto a managed application platform, the deployment team should confirm:

- The artifact has an explicit version or digest and passed required builds, tests, and security checks.
- Runtimes and dependencies are compatible with the active platform version.
- Environment configuration is accurate; secrets are stored and accessed via secure mechanisms.
- Identity, networking, domains, TLS, and access permissions have been verified.
- The application supports multiple instances, starts and stops safely, and does not rely on ephemeral filesystems for persistent state.
- Readiness checks, smoke tests, metrics, and logs are sufficient to verify operations.
- Rollout strategy, traffic percentages, observation windows, and stop conditions are agreed upon.
- Data migrations are compatible with old and new versions; rollback or roll-forward plans are defined.
- Designated observers, rollout halt authority, and incident response channels are clear.

### 14. Common Misconceptions

**Assuming a managed platform operates the entire application automatically.** The platform maintains runtimes and instances, yet it does not understand business logic, data correctness, or user experience. The application team remains responsible for monitoring and owning those aspects.

**Assuming a running instance means the application is ready.** A process may be running while misconfigured, unable to reach the database, or returning errors on critical endpoints. Meaningful readiness and business checks are required.

**Assuming autoscaling automatically solves all load problems.** Adding instances will not fix a bottlenecked database, connection limits, lock contention, or slow external dependencies. Test the full request path and set appropriate scaling bounds.

**Assuming re-deploying an old version reverses data changes.** Artifacts can be restored quickly, but modified schemas and data may be incompatible. Release plans must cover migrations and data recovery.

**Assuming sharing the same platform makes environments identical.** Staging and production can differ in quotas, networking, identities, data, and configuration. Manage differences intentionally, validate settings, and avoid passing tests solely because staging is more permissive than production.

### Conclusion

Deploying onto a managed application platform lets teams leverage provider-managed runtimes and operational capabilities while focusing on artifacts, configuration, and application behavior. A reliable workflow still requires immutable artifacts, protected secrets, multi-instance readiness, well-chosen rollout strategies, multi-layered health verification (technical and business), and careful data change handling before relying on rollbacks. Understanding responsibility boundaries and platform limits helps choose the right execution model and release software safely.
