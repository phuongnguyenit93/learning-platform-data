# Deployment Environments

An application can run on a developer workstation, a test environment, a staging system, and production. Each location has different resources, endpoints, credentials, network policies, operational limits, and data. A **deployment environment** is the set of conditions and resources in which an application or component is installed, configured, and operated.

In the context of **build and deployment DSLs**, environments are a key concept because the same application typically needs to be built, verified, and released across multiple stages. A DSL can describe target environments, required resources, environment-specific configurations, dependencies, policies, and deployment methods. Toolchains read those declarations to validate, generate deployment plans, emit manifests, or invoke deployment platforms.

For example, a DSL might declare environments:

~~~text
environment "development" {
    region = "ap-southeast-1"
    replicas = 1
    logLevel = "debug"
}

environment "production" {
    region = "ap-southeast-1"
    replicas = 4
    logLevel = "warn"
}
~~~

Both environments use the same application but have different configurations. Development can prioritize fast feedback and observability; production requires availability, security, change control, and resilience.

A deployment environment is not just a name like `dev` or `prod`. It encompasses the target platform, account/project, region, cluster, namespace, network, identity, secrets, quotas, policies, dependencies, and current state. The DSL must model these factors clearly enough that a deployment can be validated, reproduced, and controlled.

## 1. What Is a Deployment Environment?

A **deployment environment** is the context where an application version or group of resources is deployed and operated. An environment typically includes:

- Target platform such as virtual machines, container platforms, Kubernetes, cloud services, or on-premises servers.
- Platform account, subscription, project, or tenant.
- Region, zone, cluster, namespace, and network.
- Resources such as CPU, memory, storage, databases, queues, and load balancers.
- Application configuration such as endpoints, feature flags, log levels, and replica counts.
- Identities, roles, credentials, and secret providers.
- Security, compliance, network, and resource quota policies.
- Data, dependencies, and external services.
- Release, rollout, health check, monitoring, and rollback workflows.

An environment can be a long-lived system like production, a shared environment like staging, or an ephemeral environment created for a pull request.

### 1.1. An Environment Is More Than a Configuration File

Configuration files only describe part of an environment. For example, a file may declare that a service needs a database endpoint, but that database must actually exist, be reachable, have a compatible schema, and grant appropriate permissions.

Therefore, distinguish:

- **Environment definition:** describes the desired environment and its properties.
- **Environment configuration:** configuration values applied to the application in that environment.
- **Environment state:** actual resources and state currently existing.
- **Deployment target:** the specific destination that a deployment run will act upon.

A DSL can describe definitions and configurations. Tooling can query targets to observe state before generating a plan.

### 1.2. Environments and Targets

One environment can contain multiple targets. For example, production may include:

- An API cluster.
- A background workers cluster.
- A database cluster.
- Object storage.
- A CDN.

Conversely, a single target platform can serve multiple environments via distinct accounts, namespaces, or projects. Environment identities and how they map to targets must be clearly defined.

### 1.3. Environments Have a Lifecycle

Environments can be created, updated, locked, transitioned, backed up, restored, and deleted. For ephemeral environments, lifecycles are typically short and tied to a branch or pull request. For production, changes require approvals, audits, and recovery procedures.

## 2. Common Environment Types

Environment names are not mandatory standards. Organizations may use `dev`, `test`, `QA`, `staging`, `pre-production`, `production`, or custom names. What matters is that the purpose, data, permissions, and policies of each environment are clearly defined.

| Environment | Primary goal | Common characteristics |
|---|---|---|
| Local | Personal machine development | Fast, easy to reset, synthetic data |
| Development | Integrating work in progress | Frequent changes, verbose logs |
| Test/QA | Functional and integration testing | Test data, version control |
| Staging | Release rehearsal close to production | Configuration and topology similar to production |
| Pre-production | Final checks before release | Approval workflows and restricted data |
| Production | Serving real users | Strict security, availability, and change control |
| Preview/Ephemeral | Testing a specific change | Provisioned automatically, short-lived |

### 2.1. Local Environment

A local environment usually runs on a developer's machine or local containers. It enables fast iteration without deploying to shared infrastructure.

Example:

~~~text
environment "local" {
    database {
        engine = "postgres"
        host = "localhost"
        port = 5432
        databaseName = "orders_dev"
    }

    service {
        replicas = 1
        logLevel = "debug"
    }
}
~~~

Local environments should use mock or sanitized data. Local credentials should never be reused for staging or production.

### 2.2. Development Environment

A development environment supports integrating multiple branches of work. It may use shared services, per-team databases, or automatically provisioned resources.

Common characteristics:

- Permits frequent deployments.
- Detailed logs and tracing.
- May enable experimental feature flags.
- Data can be reset.
- Broader operational permissions than production, though still bounded.

### 2.3. Test and QA Environments

Test environments are used to run automated tests, integration tests, regression tests, or manual testing. Reproducible environment state is critical.

A test environment should:

- Use pinned dependency and schema versions.
- Have clear fixture data.
- Provide a way to reset or recreate state.
- Avoid sensitive production data unless appropriately sanitized.
- Provide dedicated endpoints and identities for test runners.

### 2.4. Staging Environment

Staging simulates production to catch issues prior to release. It should mirror production in platform, network, policies, deployment mechanisms, and observability.

Staging does not necessarily have the same resource scale as production. Where quota or topology differences could affect behavior, document them to understand the limits of test findings.

### 2.5. Production Environment

Production serves real users and real data. Every declaration and operation here must be governed by organizational policy.

Production typically requires:

- Dedicated identities and least-privilege permissions.
- Centrally managed secrets.
- Restricted network and data access.
- Deployments with plans, audits, and approvals.
- Health checks, metrics, logs, and alerts.
- Controlled rollouts.
- Backup, recovery, and rollback strategies.
- Quotas and capacity planning.

### 2.6. Preview and Ephemeral Environments

An ephemeral environment is created for a specific change, such as a branch or pull request. It can automatically provision a namespace, temporary database, preview endpoint, and fixture data.

When the pull request closes or expires, the environment is reclaimed. The DSL should describe owner, expiry, resource limits, and cleanup policy to avoid orphaned resources.

## 3. Distinguishing Build, Test, and Deployment Environments

These environments are related but serve different purposes.

| Concept | Purpose | Example |
|---|---|---|
| Build environment | Compiling and packaging artifacts | JDK, compiler, build container |
| Test environment | Executing tests and verifying behavior | Test database, mock services, test cluster |
| Deployment environment | Running released artifacts | Staging cluster, production account |
| Runtime environment | Providing execution conditions while process runs | OS, runtime, env vars, mounted secrets |

The build environment can differ from the deployment environment. For instance, an application built on Linux CI may run inside a minimal Linux container. Toolchains need pinned compilers, dependencies, and build images so artifacts are reproducible.

### 3.1. Build Once, Promote Many

A common release principle is building an artifact once, then promoting that exact artifact through test, staging, and production. This avoids each environment receiving a different binary built at different times or with different dependencies.

Example:

~~~mermaid
flowchart LR
    A[Source revision] --> B[Build once]
    B --> C[Immutable artifact]
    C --> D[Test]
    D --> E[Staging]
    E --> F[Production]
~~~

Environments can supply distinct configurations at runtime, while the artifact itself is identified by version, digest, or checksum.

### 3.2. When Per-Target Builds Are Needed

Some applications need different artifacts per CPU architecture, OS, runtime, or target platform. In that case, the target must be part of the build specification. Distinguish mandatory binary differences from environment configuration differences.

### 3.3. Runtime Configuration

Runtime configuration is loaded when the application starts or during execution. It can include endpoints, secret references, feature flags, and resource limits. Changing runtime configuration may require a reload or restart depending on the application.

## 4. Modeling Environments in a DSL

A build and deployment DSL can provide a dedicated construct for declaring environments.

Example:

~~~text
environment "staging" {
    platform = kubernetes
    account = account.nonProduction
    region = "ap-southeast-1"
    cluster = cluster.staging

    namespace = "orders-staging"

    application "orders-api" {
        replicas = 2
        image = artifact.ordersApi
    }
}
~~~

This declaration combines environment identity, platform, account, region, cluster, namespace, and application deployment.

### 4.1. Environment Identity

Environment names must be stable and unique within the defined scope. Do not use display names as identities if display names can change.

An identity can consist of:

- Logical name such as `staging`.
- Organization or project.
- Account/subscription.
- Region.
- Cluster or namespace.
- Platform-managed environment ID.

### 4.2. Environment Metadata

Metadata can describe:

- Owner or responsible team.
- Intended purpose.
- Cost center.
- Expiration date.
- Data classification.
- Criticality.
- Compliance scope.
- Links to dashboards or runbooks.

Metadata supports governance and operations, though it does not replace authorization.

### 4.3. Environment Types

A DSL can classify environments:

~~~text
environment "production" {
    type = Production
    criticality = High
}
~~~

Environment type can trigger default policies such as requiring approval, forbidding debug mode, or mandating backups. Policies must be enforced by the compiler, deployment controller, or platform rather than relying solely on the environment name.

### 4.4. Environment Capabilities

Not every environment supports every feature. One target may support autoscaling while another only supports fixed replicas. The DSL should describe capabilities or backend profiles so checkers confirm used features are available.

## 5. Target Platforms and Topology

A deployment environment is bound to one or more target platforms.

Common target types:

- Physical servers or virtual machines.
- Container runtimes.
- Kubernetes clusters.
- Cloud application platforms.
- Serverless runtimes.
- Databases or managed data services.
- Edge devices or on-premises appliances.

### 5.1. Platform Abstraction

A DSL can offer neutral concepts such as `Service`, `Database`, `Network`, and `Storage`. Backends translate these concepts into concrete platform resources.

Example:

~~~text
service "catalog" {
    replicas = 3
    port = 8080
}
~~~

A Kubernetes backend might emit a `Deployment` and `Service`. Another backend might emit a container service or VM configuration. Clearly define which semantics are preserved across backends.

### 5.2. Platform-Specific Configuration

When platform-specific features are needed, a DSL can provide extension blocks:

~~~text
service "catalog" {
    replicas = 3

    kubernetes {
        serviceType = "ClusterIP"
        topologySpread = true
    }
}
~~~

Extensions must be validated against the target. If another backend does not understand the block, the toolchain should report unsupported configuration or ignore it per an explicitly declared contract.

### 5.3. Topology

Topology describes how components are laid out and connected:

- Single or multiple regions.
- Availability zones.
- Clusters and namespaces.
- Public/private subnets.
- Database placement.
- Service-to-service networking.
- Replication and failover.

Topology affects latency, availability, security, and cost. A DSL can represent topology as a graph rather than a flat list of resources.

### 5.4. Regions and Availability Zones

A region is a provider's geographic area; an availability zone is an independent failure domain within a region per the provider's model. Critical applications can distribute replicas across multiple zones. Never assume zone names or cross-zone capabilities are identical across providers.

## 6. Per-Environment Configuration

The same application often needs different values per environment:

- Replica counts.
- CPU and memory.
- Database endpoints.
- Log levels.
- Feature flags.
- Timeouts and retries.
- Public/private access.
- Cache sizes.
- Autoscaling thresholds.

Base configuration and override example:

~~~text
application "orders-api" {
    image = artifact.ordersApi
    port = 8080
    replicas = 2
    logLevel = "info"
}

environment "development" {
    override application.orders-api.replicas = 1
    override application.orders-api.logLevel = "debug"
}

environment "production" {
    override application.orders-api.replicas = 5
    override application.orders-api.logLevel = "warn"
}
~~~

### 6.1. Base Configuration

Base configuration holds properties shared across environments. It reduces duplication and keeps configuration consistent.

### 6.2. Environment Overlays

Overlays contain only differing values. When applied, the engine merges overlays with the base according to defined rules.

### 6.3. Avoid Copying Entire Configurations

If each environment keeps an independent copy, schema or policy updates might only be applied in one place. Base-plus-overlay reduces configuration drift, though it requires clear merge semantics.

### 6.4. Disallow Arbitrary Overrides

Some fields must be locked by policy, such as encryption, auditing, network exposure, or backups. Environment overlays should not be permitted to disable mandatory policies.

## 7. Profiles, Overlays, and Precedence

When multiple configuration layers exist, the engine must define application order.

Example sources:

1. Schema defaults.
2. Module defaults.
3. Application base.
4. Environment overlay.
5. Deployment-specific values.
6. Runtime environment variables.
7. Explicit deployment parameters.

This order is illustrative. The actual contract must state clearly which source wins when the same field is declared in multiple places.

### 7.1. Field-Level Merging

Objects can be merged recursively:

~~~text
base:
    resources:
        cpu = "250m"
        memory = "256Mi"

production:
    resources:
        memory = "1Gi"
~~~

The result keeps `cpu` intact while changing `memory` to `1Gi`.

### 7.2. List Merging

Lists can replace, append, union, or merge by key. Avoid applying one universal rule to every property. For example, a network allowlist may require replacement to avoid unintentionally retaining old entries.

### 7.3. Null, Absent, and Delete

Overlays must distinguish:

- Field omitted: retain base value.
- Declared `null`: set to `null` if the schema allows.
- Delete/unset: remove an inherited value if the DSL supports it.

### 7.4. Provenance

Tooling can track the source of each effective value:

| Field | Effective value | Source |
|---|---|---|
| `replicas` | `5` | `production overlay` |
| `image` | `orders-api:4.2` | `release artifact` |
| `logLevel` | `warn` | `production policy` |
| `memory` | `1Gi` | `production overlay` |

Provenance helps explain why an environment received a value different from the base file.

## 8. Secrets, Credentials, and Identity

Each environment may need different credentials to access databases, cloud APIs, registries, or external services.

Never write real passwords, tokens, private keys, or credentials into committed DSL sources.

Example:

~~~text
environment "production" {
    database {
        endpoint = "orders-db.internal"
        username = "orders-service"
        password = secretRef("prod/orders/database-password")
    }
}
~~~

### 8.1. Secret References

A secret reference stores the identifier of a secret in a secret manager. The actual value is resolved in an environment with appropriate permissions.

### 8.2. Identity Instead of Static Credentials

Where supported by the platform, workload identity or managed identity grants services permissions from a workload-assigned identity without embedding long-lived access keys.

### 8.3. Separating Build Identity and Runtime Identity

A build pipeline may need permissions to read sources, package registries, and artifact repositories. A runtime workload needs permissions to access databases or services. The two identities should have separate scopes.

### 8.4. Per-Environment Secrets

Development, staging, and production should use separate secrets. Never copy production credentials into test environments. If production-like data is needed, use masked or synthetic data.

### 8.5. Rotation

Secrets can be rotated. Determine whether the application reads secrets at startup or via a refresh mechanism. A deployment DSL can specify restart/reload policies when a secret version changes.

### 8.6. Redaction

Render, plan, and log commands must never print secret values. Display only references or safely resolved statuses.

## 9. Networking and Connectivity

A deployment only works if components can connect according to policy.

A DSL can describe:

- Public and private subnets.
- Ingress and egress rules.
- DNS zones.
- Service discovery.
- Load balancers.
- Firewalls or security groups.
- Private endpoints.
- TLS termination.
- Network policies between workloads.

Example:

~~~text
network "application" {
    visibility = Private
    allowEgress = [
        service.database,
        service.paymentProvider
    ]
}

service "orders-api" {
    network = network.application
    ingress {
        source = loadBalancer.internal
        port = 8080
    }
}
~~~

### 9.1. Network Segmentation

Segmenting networks by application tier reduces the ability of a compromised workload to reach every resource. Open only necessary flows.

### 9.2. Ingress and Egress

Ingress describes inbound traffic to a workload; egress describes outbound traffic. Clearly specify sources/destinations, protocols, ports, and direction.

### 9.3. DNS and Service Discovery

Endpoints can vary by environment. Rather than hardcoding IP addresses, the DSL can reference service names or platform-managed DNS records.

### 9.4. TLS

Production typically requires TLS for external traffic and often internal traffic as well. The DSL can reference certificates or secrets, while certificate issuance and rotation belong to a provider or certificate manager.

### 9.5. Connectivity Checks

Static validation can verify rules and references. A deployment preflight can check actual DNS, routes, ports, or endpoints. Do not treat valid network configuration as proof that a target service is reachable.

## 10. Resources, Quotas, and Capacity

Environments have resource limits. A declaration can be syntactically valid yet fail to deploy due to insufficient CPU, memory, IPs, storage, or quota.

Example:

~~~text
service "orders-api" {
    replicas = 4
    resources {
        cpuRequest = "500m"
        cpuLimit = "1"
        memoryRequest = "512Mi"
        memoryLimit = "1Gi"
    }
}
~~~

### 10.1. Requests and Limits

Some platforms distinguish requested resources from maximum limits. Requests affect scheduling; limits cap consumption. Exact semantics depend on the platform.

### 10.2. Quotas

Quotas can restrict total CPU, memory, storage, IP count, or resource counts. Tooling can query current quotas to evaluate a plan.

### 10.3. Capacity Planning

Capacity planning considers expected load, peak traffic, replica counts, overhead, and growth headroom. Do not simply multiply replicas by memory request while ignoring sidecars, daemons, caches, and system overhead.

### 10.4. Autoscaling

A DSL can declare min/max replicas and metrics:

~~~text
autoscaling {
    minReplicas = 2
    maxReplicas = 12
    targetCpuUtilization = 65
}
~~~

The checker must verify `min` does not exceed `max`, the metric is supported by the platform, and quotas can accommodate the maximum bound.

## 11. Dependencies Between Environment Components

Applications commonly depend on databases, queues, caches, object storage, secret managers, or external services.

Example:

~~~text
database "orders" {
    engine = "postgres"
}

service "orders-api" {
    dependsOn = [
        database.orders,
        secretStore.production
    ]
}
~~~

### 11.1. Dependency Graphs

Toolchains can build graphs from references and dependency declarations. Graphs determine provisioning order, readiness, and cleanup.

### 11.2. Dependency Readiness

A created resource is not necessarily ready. A database may need schema initialization, a queue may need policies, or a service may need to pass health checks.

A DSL can define readiness conditions:

~~~text
waitFor database.orders {
    condition = "accepting-connections"
    timeout = 120s
}
~~~

### 11.3. Dependency Cycles

If service A waits for B and B waits for A, rollouts can deadlock. Checkers should detect cycles when relationships are modeled statically.

### 11.4. External Dependencies

An external API may lie outside the DSL's management authority. Declarations should describe endpoints, timeouts, TLS, and health expectations, without assuming the toolchain can provision or modify the external system.

## 12. Artifacts and Versions in Environments

Deployment environments should receive well-identified artifacts, not depend on mutable tags.

Artifacts can be:

- Container images.
- JARs, WARs, or binaries.
- Static site bundles.
- Serverless packages.
- Database migration bundles.
- Configuration packages.

Example:

~~~text
artifact "orders-api" {
    repository = "registry.example.com/commerce/orders-api"
    digest = "sha256:..."
}

environment "staging" {
    deploy artifact.orders-api
}
~~~

### 12.1. Immutable Artifacts

Immutable artifacts are identified by version or digest. If a tag can point to new contents, deploying the same tag does not guarantee deploying the same binary.

### 12.2. Build Metadata

Artifacts can carry:

- Source commit.
- Build number.
- Compiler and toolchain versions.
- Dependency lockfile hash.
- Build timestamp.
- SBOM.
- Signature or provenance attestation.

Metadata traces which source and pipeline produced the artifact.

### 12.3. Promoting the Same Artifact

An artifact tested in staging should be promoted to production by the exact same digest. Environment configuration changes per target, while the binary is not rebuilt.

### 12.4. Compatibility

An artifact may require minimum runtime versions, database schema versions, or platform capabilities. Checkers should verify these requirements before deployment.

## 13. Build and Deployment Pipelines Across Environments

A pipeline typically flows through build, test, staging, and production.

~~~mermaid
flowchart TD
    A[Source revision] --> B[Build artifact]
    B --> C[Unit and integration tests]
    C --> D[Publish immutable artifact]
    D --> E[Deploy to test environment]
    E --> F[Automated verification]
    F --> G[Deploy to staging]
    G --> H[Acceptance and operational checks]
    H --> I{Release approved?}
    I -->|No| J[Stop and investigate]
    I -->|Yes| K[Promote same artifact to production]
    K --> L[Health monitoring]
~~~

### 13.1. Build Stage

The build stage compiles and packages sources, producing artifacts and metadata. It should run in a version-pinned environment so results are reproducible.

### 13.2. Test Stage

The test stage verifies unit, integration, contract, and security behavior. Test environments need appropriate dependencies and resettable data.

### 13.3. Staging Stage

Staging verifies the artifact and configuration behave on a production-like topology. Smoke tests, migration rehearsals, load tests, or acceptance tests can run here.

### 13.4. Production Stage

Production deployment may require approvals, change windows, rollout strategies, and monitoring. Policies must define conditions allowing progression or halting.

### 13.5. Pipelines as Stateful Workflows

Each stage can succeed, fail, be cancelled, or await approval. A pipeline DSL should model states and transition conditions rather than being a stateless command list.

## 14. Environment Promotion

Promotion is the process of advancing the same artifact or release candidate from a lower-risk environment to a higher-risk environment.

Example:

~~~text
release "orders-4.2" {
    artifact = artifact.ordersApi

    promote {
        from = environment.test
        to = environment.staging
        require = verification.integration
    }

    promote {
        from = environment.staging
        to = environment.production
        require = [
            verification.acceptance,
            approval.releaseManager
        ]
    }
}
~~~

### 14.1. Promotion Gates

Gates are conditions that must pass before advancing environments:

- Tests pass.
- Security scans meet policy.
- Artifact signature is valid.
- Migration rehearsal succeeds.
- Staging smoke tests pass.
- Approval is granted.
- Change window is open.

### 14.2. Do Not Rebuild During Promotion

If rebuilt per environment, artifacts can differ despite identical source revisions. Promoting the same artifact ensures the tested binary is the released binary.

### 14.3. Environment-Specific Config

Configuration can be resolved per environment during promotion. Record the version or hash of configuration used for each release for traceability.

### 14.4. Promotion Records

A promotion record can contain artifact digest, source/target environments, approver, timestamp, config revision, and verification results.

## 15. Validation and Preflight Before Deployment

Before modifying an environment, the toolchain should validate as many verifiable conditions as possible.

Validation layers:

1. Parse the DSL and check syntax.
2. Resolve references and type-check.
3. Validate schemas and environment overlays.
4. Verify target capabilities.
5. Verify artifact existence and digest.
6. Check policies, identities, and permissions.
7. Check quotas and resource constraints.
8. Check dependencies and readiness expectations.
9. Generate a plan and display impact.

Example:

~~~text
deploy plan --environment staging
~~~

Plan output might show:

~~~text
Environment: staging
Artifact: orders-api@sha256:...

Changes:
  Create: deployment/orders-api
  Update: service/orders-api
  Keep: database/orders

Preflight:
  Artifact available: yes
  Required secrets referenced: yes
  Cluster quota: sufficient
  Network policy: valid

No changes have been applied.
~~~

### 15.1. Static Validation

Static validation requires only DSL source, schemas, and metadata. It detects syntax errors, missing references, mistyped fields, or policy violations.

### 15.2. Environment-Aware Validation

Validation may need to connect to the target to read capabilities, quotas, permissions, or resource states. Results depend on an environment snapshot and can change before apply.

### 15.3. Validation Is Not a Guarantee

A passing preflight does not guarantee deployment will succeed. Resources can change, networks can fail, or external services can become unavailable after checks. Handle errors during apply and verify after deployment.

### 15.4. Read-Only Preflight

When only validating, tools should use read permissions and avoid creating or modifying resources. Operations with side effects must be clearly separated in the CLI and DSL.

## 16. Deployment Plan and Apply

`plan` describes intended changes; `apply` executes changes against the target.

~~~mermaid
flowchart TD
    A[Desired environment model] --> B[Read current state]
    B --> C[Compute diff]
    C --> D[Validate policy and dependencies]
    D --> E[Deployment plan]
    E --> F{Approved?}
    F -->|No| G[Stop]
    F -->|Yes| H[Apply changes]
    H --> I[Verify readiness]
    I --> J[Record deployment state]
~~~

### 16.1. Plan

A plan should describe which resources will be created, updated, replaced, or deleted. For significant changes, display impacts such as downtime, data migrations, or access permissions.

### 16.2. Plan Review

Reviewers need to see:

- Environment and target identity.
- Artifact digest.
- Configuration revision.
- Resource changes.
- Policy results.
- Approval requirements.
- Whether changes are destructive.

### 16.3. Plans Can Become Stale

If environment state changes after a plan is generated, the plan may no longer be valid. Tooling should bind plans to a state version or fingerprint and require recalculation if significant drift is detected.

### 16.4. Apply

Apply should support progress tracking, cancellation, retries, and partial failure handling. If some resources were updated before an error occurred, track which state changed and how to resume or recover.

### 16.5. Idempotency

Repeated apply operations should converge toward the desired state per tool semantics. Idempotency supports retrying after network errors or process restarts, though it does not mean every action is harmless to repeat. Migrations or one-shot actions require separate tracking mechanisms.

## 17. Deployment Strategies

Rollout strategies determine how a new version reaches users.

### 17.1. Recreate

Stop the old version, then create the new version. This is simple but can cause downtime.

### 17.2. Rolling Update

Replace groups of instances incrementally. During rollout, old and new versions run simultaneously. Verify API and database schema compatibility between the two versions.

### 17.3. Blue-Green Deployment

Two parallel environments or resource groups are maintained. The new version is deployed to the inactive group, verified, and then traffic is switched.

~~~mermaid
flowchart LR
    U[User traffic] --> R[Router]
    R --> B[Blue: current]
    R -. switch .-> G[Green: new]
    G --> V[Verification]
    V --> S[Switch traffic]
~~~

### 17.4. Canary Deployment

Only a fraction of traffic is routed to the new version. If metrics and error rates meet criteria, the traffic share increases gradually.

### 17.5. Feature Flags

Feature flags decouple deploying code from enabling features. Flags can be configured by environment, tenant, or user group. Owners, expiry, and rules to remove stale flags are needed.

### 17.6. Strategy Matched to Application Capabilities

Not every application safely supports rolling or blue-green deployments. Stateful workloads, singleton jobs, or schema migrations may require dedicated strategies.

## 18. Health Checks and Readiness

After deployment, verify whether the service is ready to serve requests.

Common check types:

- Liveness: is the process still running?
- Readiness: can the service accept traffic?
- Startup: has the application finished initializing?
- Dependency health: are required databases, queues, or services working?
- Synthetic checks: does a critical business flow succeed?

Example:

~~~text
service "orders-api" {
    healthCheck {
        path = "/health/ready"
        interval = 10s
        timeout = 3s
        failureThreshold = 3
    }
}
~~~

### 18.1. Liveness and Readiness Differ

Liveness detects hung or unrecoverable processes. Readiness determines whether to route traffic to an instance. If liveness directly depends on a temporarily unavailable database, the platform might continuously restart every instance.

### 18.2. Startup Probes

Slow-starting applications may need startup probes to avoid being marked unhealthy before initialization completes.

### 18.3. Health Checks Must Not Expose Sensitive Information

Public health endpoints must not return credentials, connection strings, or internal details. Deeper endpoints can be provided for internal monitoring under appropriate access controls.

## 19. Database Migrations in Deployment Environments

Application deployments often require database schema changes. Migrations are part of a release and can affect compatibility between old and new versions.

Example:

~~~text
deployment "orders-api" {
    beforeDeploy {
        migration = artifact.ordersSchemaMigration
        strategy = ExpandContract
    }
}
~~~

### 19.1. Expand and Contract

A risk-reducing approach:

1. Expand: add new columns or tables while the old version continues working.
2. Deploy code capable of reading/writing the new structure.
3. Migrate data.
4. Confirm all consumers have transitioned.
5. Contract: remove old structures in a later release.

### 19.2. Run-Once Migrations

Migrations must be tracked by version or identifier so they do not re-run unintentionally. If deployment retries, the engine must know which migrations already completed.

### 19.3. Backup and Recovery

Schema changes may not roll back easily. Backups or recovery plans are needed prior to risky migrations.

### 19.4. Staging Rehearsal

Running migrations on staging with a dataset of realistic scale and shape helps estimate duration, locks, and impact. Staging data must be managed per policy.

## 20. Per-Environment Observability

Deployment environments need observability to see how applications behave.

Three main telemetry pillars:

- Logs: events and diagnostic details.
- Metrics: quantitative measures such as request rate, latency, error rate, and saturation.
- Traces: request paths across multiple services.

### 20.1. Environment Labels

Logs, metrics, and traces should carry environment, service, version, and region labels to separate staging and production data.

### 20.2. Alert Policies

Alert thresholds can vary by environment. Development may have fewer alerts; production needs alerts for SLOs, error budgets, availability, and resource saturation.

### 20.3. Do Not Log Secrets

Environment-specific logging must not expose tokens, passwords, PII, or sensitive request bodies. Redaction should be applied before data reaches log sinks.

### 20.4. Deployment Markers

Recording deployment timestamps, artifact digests, and configuration revisions helps correlate changes with shifts in metrics or errors.

## 21. Drift and Reconciliation

Drift is divergence between desired configuration described in the DSL and the actual state of the environment.

Examples:

- DSL declares `replicas = 4`, but an operator manually changed it to `2`.
- DSL requires a private network, but firewall rules were broadened.
- Desired artifact digest differs from the running digest.
- A secret reference updated versions, but the workload has not reloaded.

### 21.1. Drift Detection

Tools can read current state, normalize it to the model, and compare with desired state. Results should distinguish DSL-managed changes from out-of-scope resources.

### 21.2. Reconciliation

Reconciliation brings actual state back toward desired state. It can run automatically or on demand.

### 21.3. Drift Should Not Always Be Auto-Remediated

An out-of-band change might be an emergency hotfix or an approved change. Policies must specify whether to alert, require review, or auto-reconcile.

### 21.4. Ownership

Each resource should have a clear owner or controller. If two tools manage the same field, they can continuously overwrite each other.

## 22. Rollback and Recovery

Rollback returns an application or configuration to a previous state. Not all changes can be rolled back simply.

### 22.1. Artifact Rollback

If a new artifact fails, the previous digest can be redeployed. Retain artifacts and metadata long enough to support rollbacks.

### 22.2. Configuration Rollback

Previous configuration revisions can be reapplied if schemas and runtimes remain compatible.

### 22.3. Database Migrations

Migrations may not reverse safely. Expand-contract preserves compatibility during transitions. For altered data, rollback may require restoring backups or applying a forward fix.

### 22.4. Rollback Triggers

Triggers can include:

- Error rate exceeding thresholds.
- Readiness failures.
- Latency spikes.
- Failing synthetic transactions.
- SLO burn rate exceeding policy.

### 22.5. Recovery Plans

Critical environments require backups, restore procedures, recovery time objectives (RTO), and recovery point objectives (RPO). The DSL can declare policies or reference runbooks, though actual restore testing is essential.

## 23. Security and Governance by Environment

Each environment carries a different risk level. Policies must be bound to environment classification and enforced at authoritative boundaries.

Example:

~~~text
policy "production-baseline" {
    requireTLS = true
    requireAudit = true
    requireBackup = true
    allowPublicDebug = false
    requireApproval = true
}

environment "production" {
    policy = policy.production-baseline
}
~~~

### 23.1. Separation of Duties

Source authors, reviewers, and production approvers may be distinct roles. Toolchains should record identities and approval decisions.

### 23.2. Least Privilege

Deployment identities should only hold permissions on required targets and resources. Developers do not necessarily need direct permission to modify production.

### 23.3. Data Classification

Environments can be classified by the type of data processed. Production may hold sensitive data; test should use synthetic or masked data.

### 23.4. Audit Trails

Record who deployed which artifact, to which environment, using which config revision, which plan, and which approval.

### 23.5. Policy as Code

Policies can be expressed in a DSL or rule engine for automated checks. For instance, forbidding public databases, requiring encryption, or mandating resource owners.

## 24. Ephemeral Environments and Cleanup

Ephemeral environments help test a single change in isolation.

Example:

~~~text
environment "preview-pr-482" {
    lifecycle = Ephemeral
    owner = "pull-request-482"
    expiresAfter = 48h

    application = application.ordersApi
    database = database.previewTemplate
}
~~~

### 24.1. Isolation

Each preview environment should have its own namespace, database/schema, or resource identity to avoid overwriting another preview's data.

### 24.2. Cost Limits

Previews can spin up many resources simultaneously. Cap replicas, storage, lifetimes, and concurrent active environments.

### 24.3. Automatic Cleanup

When a branch or pull request closes, controllers can delete resources. Cleanup should rely on owner tags or environment IDs rather than approximate name matching.

### 24.4. Cleanup Protection

Production and shared environments need protection against accidental deletion by TTL rules. Cleanup commands must verify target identity and policy.

### 24.5. Preview Data

Previews should use fixtures or masked data. Never copy sensitive production data into temporary environments without an approved process.

## 25. Multi-Environment and Multi-Region

An application can deploy across multiple regions or accounts.

Example:

~~~text
environment "production-asia" {
    region = "ap-southeast-1"
    account = account.productionAsia
    cluster = cluster.asia
}

environment "production-europe" {
    region = "eu-west-1"
    account = account.productionEurope
    cluster = cluster.europe
}
~~~

### 25.1. Shared Configuration

Some configuration is shared, such as artifacts, application ports, and policies. Other parts depend on region, such as endpoints, data residency, and capacity.

### 25.2. Data Residency

Some systems must keep data within a specific region or jurisdiction. The DSL can express placement policies while checkers confirm resources are not deployed in disallowed regions.

### 25.3. Failover

Multi-region setups can be active-active or active-passive. Specify replication, routing, failover triggers, and database state. Do not assume having two environment definitions alone constitutes disaster recovery.

### 25.4. Configuration Consistency

Tooling can compare environments to detect drifting policies or versions. Intentional differences should be declared as overlays rather than manual edits.

## 26. Testing and Verifying Environments

An environment definition needs both structural and behavioral verification.

### 26.1. Static Validation

- Environment names and identities are valid.
- Target references exist in the catalog.
- Regions and platforms are supported.
- Configurations match the schema.
- Required secret references are declared.
- Resource constraints are valid.
- No dependency cycles exist.

### 26.2. Integration Validation

- Credentials authenticate successfully.
- Network routes work.
- Database endpoints are reachable.
- Artifacts can be pulled or downloaded.
- Permissions suffice for deployment operations.

### 26.3. Post-Deployment Verification

- Workloads are ready.
- Health checks pass.
- Synthetic requests succeed.
- Metrics and logs appear.
- Dependencies are connected.
- Running version matches the desired artifact digest.

### 26.4. Environment Contract Tests

Contract tests confirm an environment provides the endpoints, protocols, schemas, and capabilities an application expects. This is valuable when different teams own different services.

## 27. DSL and Organizing Environment Files

There are several ways to organize source files:

### 27.1. One File per Environment

~~~text
environments/
    development.dsl
    staging.dsl
    production.dsl
~~~

This is easy to read but can duplicate configuration.

### 27.2. Base and Overlays

~~~text
environments/
    base.dsl
    development.overlay.dsl
    staging.overlay.dsl
    production.overlay.dsl
~~~

This reduces duplication and highlights differences.

### 27.3. Modules by Domain

~~~text
deploy/
    network.dsl
    database.dsl
    services/
        orders.dsl
        payments.dsl
    environments/
        staging.dsl
        production.dsl
~~~

Splitting by domain clarifies ownership in large projects.

### 27.4. Manifests and Lockfiles

Manifests can declare modules, providers, and versions. Lockfiles record resolved dependencies. This makes builds/deployments more consistent.

### 27.5. No Secrets in Source Files

Environment files should reference secret providers or managed variable sources. Never commit real secrets to repositories.

## 28. CLI and Environment Operations

A toolchain can provide commands such as:

~~~text
dsl env list
dsl env validate staging
dsl deploy plan --environment staging
dsl deploy apply --environment staging
dsl deploy status --environment production
dsl env diff staging production
dsl env destroy preview-pr-482
~~~

Command names are examples. Each command should clearly state:

- Environment identity.
- Target accessed.
- Required permissions.
- Whether it has side effects.
- Output and exit codes.

### 28.1. Explicit Targets

For impactful operations, require an explicit environment or target. Implicitly defaulting to production can cause dangerous mistakes.

### 28.2. Dry Run

Dry runs can generate plans without applying changes. Clarify simulation fidelity: some tools still query APIs or create temporary resources during dry runs.

### 28.3. Confirmation

Destructive operations or production changes may require confirmation, an approval token, or a policy gate. Confirmations should show the full target identity to avoid acting on the wrong environment.

### 28.4. Status

Status should display artifact version, config revision, rollout state, health, and the most recent deployment timestamp.

## 29. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating an environment as just a `dev`/`prod` name | Lacks target, identity, and policy | Model account, region, cluster, and owner |
| Rebuilding artifacts per environment | Different binaries across stages | Build once, promote the same digest |
| Copying entire configurations per environment | Prone to drift and hard to update | Use base plus overlays |
| Writing secrets into DSL sources | Credential leaks via Git or logs | Use secret references and workload identities |
| Sharing credentials across all environments | Expanded blast radius on secret leak | Separate identities and secrets per environment |
| Implicit target selection | Deploying to the wrong environment | Require explicit target and show identity |
| Syntax-only validation | Missing quotas, permissions, or connectivity | Add environment-aware preflight |
| Treating preflight as a guarantee | State can change before apply | Re-check and handle errors during apply |
| Missing rollout strategy | Can cause downtime | Choose a strategy suited to the workload |
| Skipping readiness checks | Traffic sent to unready instances | Add health/readiness checks |
| Incompatible migrations | Old or new versions fail | Use expand-contract and rehearsals |
| Not saving artifact digests | Hard to know which binary is running | Pin digests and record release metadata |
| Missing drift detection | Manual changes go unnoticed | Compare desired and actual state |
| Uncleaned ephemeral resources | Wasted cost and expanded attack surface | Enforce owner, TTL, and cleanup policies |
| Staging differs too much from production | Tests do not reflect real releases | Keep topology/policies aligned |
| Unowned shared resources | Controllers overwrite each other | Define clear resource ownership |

## 30. Workflow for Designing Deployment Environments with a DSL

When building an environment model, follow these steps:

1. **Identify environment classes:** local, development, test, staging, production, and preview.
2. **Define identity:** organization, account, project, region, cluster, and namespace.
3. **Describe target capabilities:** supported platforms, runtimes, networks, and resource types.
4. **Define application topology:** services, databases, queues, storage, and dependencies.
5. **Design base configuration:** shared properties and schema version.
6. **Design overlays:** per-environment values, merge semantics, and precedence.
7. **Manage identities and secrets:** workload identity, secret references, rotation, and redaction.
8. **Define network policies:** ingress, egress, DNS, TLS, and service discovery.
9. **Set resource constraints:** requests, limits, quotas, and autoscaling.
10. **Pin artifacts and dependencies:** digests, toolchains, modules, and lockfiles.
11. **Design the deployment pipeline:** build, test, promote, approval, and apply.
12. **Choose rollout strategies:** recreate, rolling, blue-green, or canary.
13. **Define readiness and observability:** health checks, metrics, logs, traces, and alerts.
14. **Design drift and recovery:** reconciliation, rollback, backups, and disaster recovery.
15. **Design lifecycle:** creation, updates, expiry, and cleanup.
16. **Build validation:** static, environment-aware, preflight, and post-deployment verification.
17. **Test and audit:** environment contract tests, policy tests, and deployment records.

Every environment should have a documented owner, purpose, allowed data, target identity, and change process.

## 31. Comprehensive Example: Deploying an Application Across Three Environments

Suppose a system consists of an orders API, a PostgreSQL database, and a background worker.

~~~text
artifact "orders-api" {
    repository = "registry.example.com/commerce/orders-api"
    digest = "sha256:abc123..."
}

artifact "orders-worker" {
    repository = "registry.example.com/commerce/orders-worker"
    digest = "sha256:def456..."
}

application "orders" {
    service "api" {
        image = artifact.orders-api
        port = 8080
        replicas = 2
    }

    service "worker" {
        image = artifact.orders-worker
        replicas = 1
    }
}

environment "development" {
    type = Development
    cluster = cluster.dev

    override application.orders.api.replicas = 1
    override application.orders.worker.replicas = 1
    override application.orders.api.logLevel = "debug"

    database = database.devOrders
}

environment "staging" {
    type = Staging
    cluster = cluster.staging

    override application.orders.api.replicas = 2
    override application.orders.worker.replicas = 2

    database = database.stagingOrders
    secrets = secretSet.stagingOrders
    policy = policy.staging
}

environment "production" {
    type = Production
    cluster = cluster.production

    override application.orders.api.replicas = 5
    override application.orders.worker.replicas = 3

    database = database.productionOrders
    secrets = secretSet.productionOrders
    policy = policy.production

    rollout {
        strategy = Canary
        initialTrafficPercent = 5
        successWindow = 10m
    }
}
~~~

This syntax is illustrative; an actual DSL requires corresponding schemas and grammars.

### 31.1. Development

Developers can deploy quickly, use dedicated databases, enable verbose logging, and run few replicas. Secrets only grant access to development data.

### 31.2. Staging

Staging uses the same artifact digests, a staging database, and staging secrets. It runs smoke tests, contract tests, and rollout verification prior to production.

### 31.3. Production

Production uses the exact verified artifact digests, with its own resource sizing, secrets, policies, and rollout strategy. Deployment can require approval and monitor metrics during the canary window.

### 31.4. Promotion

~~~mermaid
flowchart LR
    A[Build orders artifacts] --> B[Deploy development]
    B --> C[Integration tests]
    C --> D[Deploy staging]
    D --> E[Acceptance and security checks]
    E --> F[Approval]
    F --> G[Canary production]
    G --> H[Progressive rollout]
    H --> I[Monitor and record release]
~~~

Artifact digests remain unchanged across stages. Configuration revisions and promotion records are stored separately per environment.

## 32. Criteria for a Good Environment Model

A good environment model clarifies where the application is deployed, under which identity, with which artifacts, which configuration, and under which policies. It distinguishes desired state from actual state, generates plans before applying, and verifies outcomes after deployment.

Key questions:

- Do environments have clear identities and owners?
- Do build, test, staging, and production have distinct goals?
- Is the exact same artifact digest promoted across environments?
- Does configuration use base and overlays with defined precedence?
- Are secrets and identities separated per environment?
- Are target platforms and capabilities verified?
- Are networks, quotas, dependencies, and readiness modeled?
- Does preflight distinguish static checks from live-state checks?
- Are plans bound to target snapshots or fingerprints?
- Do rollout, migration, and rollback have appropriate strategies?
- Is drift detected and handled according to ownership policies?
- Do ephemeral environments have TTLs and cleanup?
- Are metrics, logs, traces, and deployment markers sufficient for operations?
- Can audit records trace artifacts, configs, approvers, and targets?

A deployment environment is a context combining platform, resources, configuration, identity, policies, and operational state. When a DSL describes those elements with typed declarations, explicit references, and deterministic promotion rules, toolchains can build, test, and deploy applications consistently across multiple environments. This makes releases reproducible, changes reviewable, and production state observable, controllable, and recoverable.
