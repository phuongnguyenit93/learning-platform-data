# Components: artifact, configuration, environment, and process

## 1. What does application deployment consist of?

Application deployment is the process of bringing a prepared software version to a target environment, starting it up, and verifying that the version works properly. A successful deployment requires multiple components working together: the **artifact** provides the code and resources to run; **configuration** determines which parameters the application operates with; the **environment** supplies the platform and resources to run on; and the **process** executes the application and serves requests.

Imagine an API service built into an image tagged orders-api:2.4.1. This image is brought to the staging environment, receives staging database connection settings, and starts as one or more processes. The system checks health, tests key business flows, and only then permits user traffic to enter. The exact same image can be deployed to production with production-appropriate configuration, permissions, and resources.

| Component | Question answered | Example |
|---|---|---|
| Artifact | Which exact version will be deployed? | Image orders-api:2.4.1, JAR file, or built frontend bundle |
| Configuration | With which parameters will that version operate? | Listening port, dependent service URLs, timeout limits |
| Environment | Where will the application run and on which resources? | Staging on a Kubernetes cluster, production on cloud infrastructure |
| Process | What is executing and how is it managed? | Java process, container, or Pod running the service |

These four components are tightly connected yet cannot substitute for one another. An artifact of the right version still cannot run if configuration is missing; valid configuration can still fail if the environment lacks permissions or resources; a process can start yet the application may still not be ready to serve. Therefore, each component and how they combine must be verified.

## 2. Artifact: the unit of delivery

A deployment artifact is the packaged output from the build process, containing sufficient material to bring the application to a runtime environment. Depending on architecture and technology, an artifact can be:

- An executable file or library such as a .jar, .war, or binary.
- A frontend bundle containing optimized HTML, CSS, JavaScript, and static assets.
- A container image containing the application, runtime, and required dependencies.
- An installer package, chart, or bundle accompanied by a manifest describing installation.

An artifact typically contains compiled code or source code needed at runtime, dependency libraries, static assets, version metadata, and sometimes directory structures or manifests. An artifact should not contain environment-specific data such as production passwords, access keys, or hardcoded internal URLs. Those values belong to configuration supplied at deployment time.

A reliable artifact needs the following characteristics:

1. **Clear identity:** application name, version, commit, or build ID to trace its origin.
2. **Verifiable integrity:** checksum or digest to confirm the received package matches what was built and stored.
3. **Reusability:** the exact same tested artifact can move through staging and then production while configuration varies by environment.
4. **Traceable provenance:** visibility into the source code, dependencies, build tools, and pipeline that created the artifact.
5. **Managed storage:** a registry or artifact repository maintaining versions, access controls, and retention policies.

For example, orders-api:2.4.1 is a human-readable label, whereas an image digest pinpoints the exact image content. If a label can be reassigned to a different image, relying solely on the label makes it hard to guarantee that staging and production run the same content. In high-reliability workflows, pipelines should record and deploy by digest or an equivalent immutable identifier.

**Build once, deploy to multiple environments** reduces discrepancies across releases. If each environment rebuilds from source code, outputs can diverge due to compiler versions, dependencies, build variables, or timing of fetched data. Reusing the exact tested artifact ensures differences between staging and production remain primarily in configuration and target infrastructure.

## 3. Configuration: controlling behavior by environment

Configuration is the set of values affecting how an application behaves without changing source code or rebuilding the artifact. Configuration typically includes:

- **Runtime parameters:** listening port, log level, timeouts, thread counts, or connection limits.
- **Dependency addresses:** URLs for databases, caches, message brokers, or external services.
- **Feature flags:** enabling or disabling a feature by release stage.
- **Operational policies:** resource limits, replica counts, retry thresholds, or circuit breakers.
- **Sensitive information:** passwords, tokens, private keys, and certificates that must be managed as secrets.

Configuration can be provided via environment variables, config files, command-line arguments, configuration management systems, or secret managers. The application must establish clear rules for configuration sources and precedence when multiple sources provide the same setting. If precedence is inconsistent, the same deployment can behave differently across restarts.

Environment-specific values should not be hardcoded into source code or artifacts. For instance, staging and production database addresses should come from their respective configurations. When configuration changes, teams must know whether the change takes effect immediately or only after a restart or a new deployment revision.

### Distinguishing regular configuration from secrets

Regular configuration can include environment name, port, or timeout. Secrets are data that grant access or expose the system if leaked, such as database passwords and API tokens. Secrets should be stored in a secret management system, granted following least-privilege principles, and never written to logs, images, repositories, or public artifacts.

The application should validate configuration right at startup. If required variables are missing, URLs are invalid, or secrets are unreachable, the application must fail clearly and not pretend to be ready. Early validation catches configuration errors before live traffic reaches the new version.

Illustrative configuration example for a service:

~~~yaml
application:
  name: orders-api
  port: 8080
  logLevel: INFO
  requestTimeout: 3s
  database:
    url: ${DATABASE_URL}
    password: ${DATABASE_PASSWORD}
~~~

This illustrates a configuration structure rather than a required format for a specific platform. Values for DATABASE_URL and DATABASE_PASSWORD are supplied at runtime; the password must come from an appropriate secret management source. Do not commit real secret values into example files or repositories.

## 4. Environment: where the application executes

A deployment environment is the collection of platform, resources, dependent services, networking, identities, and policies that an application uses when running. An environment can reside on physical servers, virtual machines, a container platform, a Kubernetes cluster, or managed cloud services.

Common environments across the development lifecycle include:

| Environment | Primary purpose | Typical characteristics |
|---|---|---|
| Development | Rapid development and testing | Test data, frequent changes, small resources |
| Test/QA | Functional and integration testing | Controlled dependent services and test data |
| Staging | Release rehearsal before production | Structure close to production, used to test deployment workflows and operational behavior |
| Production | Serving real users | High requirements for security, availability, monitoring, backups, and change control |

An environment is more than a name like staging or production. It also encompasses:

- **Execution platform:** operating system, CPU architecture, runtime, container engine, or orchestration platform.
- **Resources:** CPU, memory, storage capacity, limits, and quotas.
- **Networking:** DNS, IP addresses, ports, firewalls, ingress, load balancers, and connectivity to dependent services.
- **Identity and permissions:** service accounts, roles, policies, and permissions to read secrets or access resources.
- **Data:** databases, schemas, sample data, or production data; each carries distinct protection requirements.
- **Operations:** logs, metrics, tracing, alerts, backups, and recovery policies.

Staging should resemble production in characteristics that affect application behavior, such as runtime versions, network routing, authentication mechanisms, and resource allocation patterns. If staging uses vastly different configuration or platforms, testing may miss bugs that appear only in production. Still, not every value must match: data, resource scale, and access credentials usually must remain isolated to ensure safety and control costs.

**Environment drift** happens when environments change in inconsistent, unmanaged ways. For example, staging upgrades its runtime version while production does not; a configuration variable exists on a production server without being in managed configuration; or a network port is opened manually outside infrastructure code. Drift makes test results unpredictable and makes deployments depend on undocumented changes.

Infrastructure as Code (IaC), centrally managed configuration, and change review workflows describe environments using inspectable, versioned definitions. This lets operations know which configuration built an environment, detect drift, and recreate infrastructure when needed.

## 5. Process: the running, managed application

In an operational context, a process is an execution instance of a program managed by an operating system or runtime platform. When deploying an application, the artifact is launched as a process or equivalent runtime unit, such as a container or Pod. A service can have one process or multiple replicas to handle load and increase availability.

Processes typically have managed attributes:

- **Launch command and arguments:** specify which program runs and how it receives configuration.
- **Execution identity:** user, group, or service account used by the process.
- **Resources:** limits on CPU, memory, open file descriptors, and other resources.
- **Connections:** listening ports, sockets, network connections, and dependent services.
- **Lifecycle:** startup, readiness, serving, graceful termination, and abnormal exit.
- **Operational signals:** exit codes, logs, metrics, health status, and distributed traces.

Starting successfully does not mean the application is ready. A process might still be loading configuration, connecting to a database, running migrations, or warming caches. Hence, deployment platforms typically separate process state from serving readiness.

Three types of health checks commonly used in container environments or orchestration systems:

| Check | Purpose | When failing |
|---|---|---|
| Startup check | Confirms the application has finished its startup phase | Platform may keep waiting or restart according to policy |
| Liveness check | Confirms the process is still alive and not deadlocked | Platform may restart the process |
| Readiness check | Confirms the application can currently receive traffic | Platform temporarily stops routing traffic to the unready replica |

Checks must reflect their intended purpose. If liveness depends directly on an external service susceptible to temporary outages, a dependency hiccup could cause all processes to restart continuously. Readiness can check dependencies essential for serving requests, while avoiding heavy checks that place extra load on those dependencies.

When stopping an old version, the system should give the process time to finish in-flight requests, stop accepting new requests, and release resources. Graceful shutdown reduces mid-request errors, particularly for APIs, queue workers, and background jobs.

### Deployment process (workflow) vs. application process

Two meanings of "process" should be distinguished in practice:

- **Deployment workflow:** the sequence of tasks bringing a new version into an environment: selecting the artifact, loading configuration, updating infrastructure, launching, checking, and shifting traffic.
- **Application runtime process:** the program executing after launch, handling requests or processing jobs.

The deployment workflow controls creating, updating, or stopping application processes. Checking only that a pipeline finished without checking the runtime processes and their ability to serve does not provide sufficient evidence that a release succeeded.

## 6. How the four components combine in a deployment

A typical deployment workflow can be represented as follows:

~~~mermaid
flowchart TD
    A[Build source code] --> B[Package versioned artifact]
    B --> C[Store artifact in registry]
    C --> D[Select target environment]
    D --> E[Load configuration and secrets]
    E --> F[Start new processes]
    F --> G[Check startup, liveness, readiness]
    G --> H{New version ready?}
    H -->|Yes| I[Shift or increase traffic]
    H -->|No| J[Keep traffic on stable version and handle failure]
    I --> K[Monitor and verify post-release]
~~~

Steps can be automated in CI/CD, yet each step still needs clear inputs and success criteria:

1. **Build and package:** the pipeline produces an artifact from a defined revision, runs required checks, and attaches a version identifier.
2. **Store and select artifact:** the artifact is pushed to the registry; the deployment step pulls the exact approved version or digest.
3. **Prepare environment:** confirm infrastructure, permissions, networking, capacity, and dependent services are ready.
4. **Provide configuration:** load environment-appropriate values, retrieve secrets from authorized stores, and validate required settings.
5. **Launch:** create new processes or replicas according to the defined command, resource limits, and lifecycle policies.
6. **Verify:** wait for startup completion, confirm process liveness, and check readiness before shifting traffic.
7. **Release and observe:** shift traffic per rollout strategy, monitor errors, latency, and business metrics; verify post-release behavior.

In some systems, the sequence includes data preparation or schema migration steps before the new version runs. Data changes must be designed compatibly with versions running during the transition window, since old and new processes may coexist during rollout.

## 7. Example: deploying the orders-api service

Suppose the team releases orders-api:2.4.1:

- **Artifact:** a container image built from a tested commit and stored in a registry. Its digest is recorded in release metadata to identify the exact image.
- **Configuration:** staging uses the staging database URL, DEBUG log level, and test-appropriate timeouts. Production uses the production database URL, INFO log level, and secrets pulled from a secret manager.
- **Environment:** both environments have compatible runtimes, DNS, and database access permissions. Production has resource limits, network policies, monitoring, and multiple replicas suited to real traffic.
- **Process:** the platform launches replicas from the same digest. Each replica reads configuration, connects to the database, opens the HTTP port, and reports readiness when able to serve.

When deploying to staging, the pipeline verifies the image digest, checks configuration, launches replicas, and runs integration tests. Once criteria pass, the same artifact moves to production with the production configuration set. The system can gradually increase new replicas and shift fractions of traffic to them. If readiness fails or error metrics cross thresholds, the pipeline halts the rollout for operations to investigate; if needed, traffic is routed back to the previous stable version.

This example shows each component has a distinct role. The artifact defines software content; configuration tunes behavior; the environment provides the runtime home; the process turns the artifact into an executing service. Controlling artifact identity, configuration, and process status lets the release team explain what is running in every environment.

## 8. Common failures when components mismatch

| Symptom | Possible cause | What to check |
|---|---|---|
| Image runs in staging but fails in production | Different runtime, architecture, permissions, resources, or dependencies | Compare digest, platform, permissions, and environment conditions |
| Application starts but cannot connect to database | Wrong URL, DNS, firewall, credential, or permissions | Check loaded configuration, secrets, name resolution, and network connectivity |
| Pipeline reports success but users see errors | Checked only deploy command, did not verify readiness or business flows | Check health checks, logs, metrics, and post-release tests |
| Deployment cannot be reproduced | Artifact overwritten, missing version, or unlocked dependencies | Use immutable identifiers, digests, and build metadata |
| Process keeps restarting | Configuration error, insufficient resources, startup failure, or misconfigured health check | Check exit codes, startup logs, resource limits, and probe design |
| Application rollback causes data errors | Schema changed in a way the old version cannot read | Design backward-compatible migrations and a data recovery plan |

When troubleshooting, trace the same chain of evidence: which artifact was selected, what actual configuration was loaded, what the environment provided, what state the process started in, and where traffic was routed. This approach isolates the root cause rather than merely re-running the pipeline.

## 9. Pre- and post-deployment checklist

**Before deployment:**

- [ ] Artifact has a defined version or digest and traces back to its build source.
- [ ] Artifact has passed required checks and is stored in a trusted registry.
- [ ] Required configuration is present, matches the environment, and is validated.
- [ ] Secrets are supplied via a secure mechanism, with proper permissions, and are not inside the artifact.
- [ ] Environment has sufficient resources, networking, permissions, and dependent services.
- [ ] Launch command, resource limits, health checks, and shutdown grace period are defined.
- [ ] Rollout plan, migration handling, and rollback criteria are clear.

**After deployment:**

- [ ] New processes start stably and achieve readiness.
- [ ] Critical functional flows are verified with appropriate test data.
- [ ] Traffic is shifted per strategy and no unhealthy replicas receive traffic.
- [ ] Logs, metrics, tracing, and alerts indicate normal system operation.
- [ ] Release outcome, artifact, configuration, and environment are recorded for traceability.

## 10. Connecting to upcoming deployment topics

Understanding these four components illuminates decisions across other parts of the deployment lifecycle. Artifacts and registries relate to version management; configuration and secrets relate to security and environment differences; processes and health checks relate to monitoring, orchestration, and resilience. When shifting traffic, process states must align with rolling, blue-green, or canary strategies. When changing schemas or data, compatibility between old and new versions must be considered. When a release fails, reverting to a previous artifact is safe only if configuration, environment, and data state are also compatible.

Thus, reliable deployment is the result of coordinating artifacts, configuration, environments, and processes consistently throughout the entire cycle from build to post-release verification.
