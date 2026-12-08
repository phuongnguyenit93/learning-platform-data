# Choosing Dedicated, Shared, or Ephemeral Per-Run Environments

## 1. Why Do We Need to Choose a Test Environment Model?

The test environment directly affects the reliability, feedback speed, and cost of validation activities. The same test suite can produce different results if run against different configurations, service versions, data, networks, or resources. An insufficiently isolated environment can cause two runs to interfere with each other; an overly stable environment that differs significantly from production can hide integration bugs; an environment created fresh for every run can consume excessive resources or take too long to spin up.

Three models are commonly considered:

- **Dedicated environment:** resources or a portion of the system are reserved exclusively for a team, a product, a testing purpose, or a defined time window.
- **Shared environment:** multiple people, teams, or pipelines use a single shared set of services and testing resources.
- **Ephemeral/per-run environment:** an environment created for a specific test run, pull request, branch, or testing session and torn down once complete.

No single model fits every type of testing. Dedicated environments make it easier to control changes and resources but can be expensive. Shared environments are convenient for cross-service testing and efficient resource utilization but require conflict management. Ephemeral environments support isolation and reproducibility but require automation for provisioning, configuration, data, and cleanup.

Within **VALIDATION_TESTING_STRATEGY**, environment selection must stem from test objectives, risk level, required fidelity, feedback time, isolation capability, coordination needs, cost, and operational capacity. All three models can be combined in one strategy: fast tests on ephemeral environments, cross-team integration tests on shared environments, and performance or hardware tests on dedicated environments.

## 2. Understanding the Three Environment Models

### 2.1. Dedicated Environment

A dedicated environment is one whose resources, configuration, or usage rights are reserved for a specific entity. That entity could be a team, a service, a testing program, or a long-running activity.

Examples:

- A team owns a dedicated staging environment to verify changes prior to release.
- A server cluster is reserved exclusively for performance testing so load from other teams does not skew results.
- A hardware rig or physical mobile device is dedicated to a compatibility testing team.
- An integration environment dedicated to a project with many complex dependencies.

**Advantages**

- Easy to control deployment timing, configuration, versions, and data.
- Reduces conflicts caused by other teams altering the environment during testing.
- Can dedicate sufficient resources for performance measurements or long-running tests.
- Easy to reproduce defects when environment state is kept stable.
- Suitable for hardware devices, licensed software, networks, or specialized dependencies.

**Limitations**

- Infrastructure, licensing, maintenance, and monitoring costs can be high.
- Resources may sit idle when the team is not using them.
- Custom configuration can gradually drift from standard or production configurations.
- The owning team must maintain updates, backups, data, and incident handling.
- If the environment is overly customized, results are difficult to compare with other environments.

A dedicated environment does not necessarily mean a single server or zero shared components. Only a namespace, database, cluster node, device, or time window may be dedicated. Clearly describe which scope is actually isolated.

### 2.2. Shared Environment

A shared environment is used by multiple people or teams following coordination rules. Common examples are integration, QA, or staging environments of a multi-service product.

**Advantages**

- Multiple teams can verify integration against the same configuration.
- Reduces cost compared to maintaining a full copy for each team.
- Suitable for cross-service testing, inter-team business flows, and verifying shared configuration.
- Helps detect interaction issues between service versions deployed together.
- Allows centralized management of data, access permissions, monitoring, and support.

**Limitations**

- One team may alter data or configuration that another team is using.
- Unsynchronized deployments can create unsupported combinations of versions.
- Resources, accounts, network ports, or data may experience contention.
- Environment issues are hard to reproduce if state changes continuously.
- Maintenance windows or incidents in one component can block multiple teams.

A shared environment needs an owner, usage schedule or coordination rules, a version catalog, change procedures, data partitioning mechanisms, and notification channels. Without these conditions, the environment easily becomes a source of test noise.

### 2.3. Ephemeral Per-Run Environment

An ephemeral environment is provisioned automatically for a specific unit of work such as a pull request, commit, test run, or testing session. Upon completion or expiration, the environment is torn down.

An ephemeral environment may be:

- A service stack running in containers or virtual machines.
- A dedicated namespace in Kubernetes or a similar platform.
- A dedicated database/schema in a shared database cluster.
- A preview deployment for a pull request.
- A dedicated tenant or dataset on an integration platform.

**Advantages**

- Each run has its own state and data, reducing cross-impact.
- Can be recreated from versioned source code and configuration.
- Supports running multiple branches or test runs in parallel.
- Easy to tie the environment to a commit, test report, and artifacts.
- Reduces long-lived environments with unclear ownership.

**Limitations**

- Startup and teardown times can increase pipeline duration.
- Requires automating provisioning, configuration, data seeding, readiness, and cleanup.
- Some dependencies cannot be spun up fresh per run, such as partner systems, hardware, or high-cost services.
- Without proper resource limits, many concurrent environments can overload the cluster.
- Data or artifacts may be lost when the environment is torn down if not saved properly.

An ephemeral environment does not have to be a full replica of production. A minimal slice consisting of the necessary services can be created while simulating some external dependencies. What is simulated and the limits of the evidence must be clearly documented.

## 3. Distinguishing Environment from Namespace, Tenant, and Data

In practice, these terms are sometimes used interchangeably, though they are not identical:

| Concept | Meaning | Example |
|---|---|---|
| Environment | A set of configuration, services, resources, and dependencies used for a deployment/testing purpose | Integration, QA, staging |
| Namespace | A logical scope to group and isolate resources within a platform | Kubernetes namespace per pull request |
| Tenant | A data and permission scope for a customer/unit in a multi-tenant application | Payments team's test tenant |
| Dedicated database/schema | A separated storage scope for test data | Schema `test_run_482` |
| Container/VM | A packaging unit or compute machine providing an execution environment | PostgreSQL container or test VM |
| Preview deployment | A temporary deployment tied to a branch or pull request | Preview URL for a UI change |

A dedicated namespace in a shared cluster can provide good workload and data isolation, yet still share the kernel, network, control plane, or underlying database. A dedicated tenant may isolate logical data but does not guarantee dedicated CPU or memory resources. Therefore, actual isolation must be evaluated across each dimension.

## 4. Dimensions to Evaluate When Choosing an Environment

### 4.1. Isolation Level

Determine what needs to be isolated:

- **Compute resources:** CPU, memory, GPU, storage capacity, and concurrency limits.
- **Data:** databases, schemas, buckets, queues, caches, and files.
- **Configuration:** feature flags, environment variables, secrets, endpoints, and service parameters.
- **Versions:** application, service dependencies, schemas, and images.
- **Network and security:** routes, firewalls, certificates, identities, and access permissions.
- **State:** sessions, messages, caches, schedulers, and background data.
- **Time:** schedules, clocks, timezones, and expiration timestamps.

The isolation level should match the risk. Unit tests may only need a separate process; API tests may need a separate database; performance tests may need dedicated compute and network; integration tests may need several real services in a coordinated environment.

### 4.2. Fidelity to the Target Environment

Fidelity reflects how closely the test environment represents the conditions under which the system will operate. Consider:

- Runtime, operating system, and library versions.
- Database, broker, cache, and schema versions.
- Network, TLS, gateway, and DNS configuration.
- Resources, topology, replica counts, and connection limits.
- Data, distribution, size, and cache state.
- Authentication, authorization, and secret mechanisms.
- Real external services, sandboxes, or simulators.

A more production-like environment is not automatically better for every test. Fast, isolated tests often need a simple environment; performance, security, or deployment validation needs a more representative environment. What matters is knowing the limits of each result.

### 4.3. Feedback Speed

Measure total time from requesting the environment to getting results:

- Resource provisioning time.
- Image pull and service startup time.
- Migration and data seeding time.
- Health check wait time.
- Test execution time.
- Artifact collection and cleanup time.

A highly isolated ephemeral environment that takes 20 minutes to spin up may not suit every pull request. Ephemeral environments can be used for fast tests with pre-packaged dependencies, while long-running tests execute on a schedule or in a dedicated environment.

### 4.4. Reproducibility

Can the environment be recreated with the exact same versions, configuration, and data? Infrastructure as code, images, manifests, schemas, configuration, and seed scripts must be versioned. Record the commit, build ID, dependency versions, seed, and key parameters for each run.

Shared environments can be hard to reproduce if configuration is edited manually. Dedicated environments can also drift in configuration over time. Ephemeral environments have an advantage when built from versioned configuration, provided all critical dependencies are managed.

### 4.5. Cost and Utilization

Do not count only server costs. Account for:

- Compute and storage resource costs.
- Software or device licenses.
- Operational, upgrade, and support costs.
- Team wait time.
- Cost of resolving conflicts and flaky tests.
- Cost of creating, holding, and cleaning up ephemeral environments.
- Data, backup, artifact, and monitoring costs.

Dedicated environments may sit idle yet remain necessary for controlled measurements. Shared environments save resources but can create hidden costs due to waiting and conflicts. Ephemeral environments can automatically reclaim resources, though concurrency counts and lifespans must be controlled.

### 4.6. Operability and Ownership

Every environment needs an owner or team responsible for status, versions, access permissions, alerts, backups, maintenance, and incident response. For ephemeral environments, define who is responsible for the provisioning controller, templates, and cleanup.

Without an owner, an environment can be neglected, run outdated versions, or accumulate stale data. Having a working URL does not equate to a well-managed environment.

## 5. Choosing a Model by Test Type

Do not force a test type into a single model. The table below offers initial guidance:

| Test Activity | Typically Suitable Model | Rationale and Notes |
|---|---|---|
| Unit test | Local process or isolated runner | Fast, minimal dependencies; usually needs no full service environment |
| Component/repository test | Container or ephemeral environment | Can create versioned database/broker and isolated data |
| API test | Ephemeral environment or dedicated namespace; shared for some integration flows | Needs isolated data and stable endpoints |
| Contract test | Ephemeral environment or provider verification on runner; shared sandbox when needed | Contracts must be verified against compatible provider versions |
| Cross-service integration test | Governed shared environment or ephemeral stack if feasible | Requires multiple services coordinating and clear version combinations |
| End-to-end test | Controlled staging/shared or preview environment | Needs realistic journeys; should limit the number of long scenarios |
| Performance testing | Dedicated or resource-isolated environment | Prevents load from other teams skewing measurements |
| Security testing | Dedicated or approved environment with safe data | Requires control over scope, permissions, and impact |
| Device compatibility testing | Dedicated device lab or managed shared schedule | Physical hardware and OS cannot easily be created ephemerally |
| Resilience/chaos testing | Dedicated environment or clearly bounded environment | Must control blast radius and recoverability |

A common strategy is:

~~~text
Pull request
    |
    v
Runner/unit tests and ephemeral environment for API/component
    |
    v
Shared integration environment or ephemeral cross-service stack
    |
    v
Dedicated environment for performance/security/specialized testing
    |
    v
Controlled staging and pre-release verification
    |
    v
Post-deployment smoke tests and monitoring
~~~

In practice, some steps may run in parallel or on a schedule. Each step must specify what type of risk is verified and what remains untested.

## 6. Process for Selecting an Environment Model

### Step 1: Define Objectives and Risks

Describe the behavior to test, consequences of failure, and required evidence. For example, concurrency testing needs controllable resources and state; UI testing may require a browser and API test environment; performance testing needs representative resource configuration.

### Step 2: List Dependencies

Identify required applications, databases, brokers, caches, external services, devices, gateways, authentication systems, and data. Classify which dependencies can be containerized, simulated, shared, or accessed via sandboxes/real devices.

### Step 3: Determine Required Isolation Level

Assess the likelihood of test runs affecting each other. If a test modifies shared data, parallel execution can cause erroneous results. If load testing shares CPU and network with another team, measurements may be unreliable.

### Step 4: Determine Required Fidelity

List differences that could alter outcomes: database version, topology, data, cache, permissions, network, configuration, or dependencies. Choose an environment with sufficient fidelity for the risk being verified and explicitly note differences.

### Step 5: Compare Speed, Cost, and Operability

Estimate startup time, wait time, resources, support effort, utilization, and cleanup cost. Evaluate automation, observability, and recovery capabilities.

### Step 6: Choose a Model or Combination

Choose dedicated, shared, or ephemeral per-run. Combinations are possible—for example, creating an ephemeral namespace in a shared cluster while connecting to a fixed partner sandbox. Document clearly what is isolated and what remains shared.

### Step 7: Define Lifecycle and Usage Rules

Specify how to request/create environments, readiness criteria, versions, data, permissions, lifespans, cleanup, and incident handling. For shared environments, define schedules, change rules, and notifications. For ephemeral environments, define TTL and reclamation mechanisms.

### Step 8: Measure and Review

Track wait times, environment readiness rates, flaky tests, conflicts, utilization, costs, and bugs caused by environment mismatches. Review when architecture, team count, test load, or security requirements change.

## 7. Governing Dedicated Environments

### 7.1. Define Purpose and Boundaries

Each dedicated environment must specify what it is used for, who may use it, which dependencies are connected, and which test types are permitted to run. For example, a performance environment used for load measurement may prohibit arbitrary deployments during measurement windows.

### 7.2. Manage Configuration and Versions

Use versioned configuration and controlled deployment processes. Record images, runtimes, databases, schemas, gateway configurations, and feature flags. Avoid unlogged manual edits because they destroy reproducibility.

### 7.3. Maintenance Schedule and Status

Schedule updates, backups, capacity checks, certificate checks, and dependency checks. Provide a status dashboard or channel so users know whether the environment is ready, under maintenance, or degraded.

### 7.4. Prevent Drift in Dedicated Environments

Long-lived dedicated environments carry a risk of drift: versions and configuration gradually diverge from standards. Periodically recreate or reconcile configuration against the baseline. If intentional differences exist, document the reason and limits on test results.

## 8. Governing Shared Environments

### 8.1. Owner and Catalog

Every shared environment needs an owner, purpose description, internal URL/endpoints, components, current versions, maintenance schedule, and support channel. A catalog helps teams know which environment is suitable and who has permission to change it.

### 8.2. Coordinate Usage Schedules and Deployments

High-impact activities like end-to-end regression, migrations, or load testing may require scheduling. Not every operation requires a booking; isolated namespaces and data can let multiple teams run in parallel.

Define version freeze windows, deployment notification rules, and how to handle urgent changes from a team. Record each service's version per run to understand the exact combination tested.

### 8.3. Isolate Data and State

Use separate tenants, schemas, namespaces, or data prefixes per team/test run. Where full isolation is impossible, enforce write permissions, run schedules, and reset procedures. Tests should clean up data they create and avoid deleting data belonging to other teams.

Caches, queues, and file storage must also be accounted for. Isolating only the database while sharing a queue or cache can still cause interference. Use key prefixes, dedicated queues, or separate consumer groups where the platform supports them.

### 8.4. Monitor Changes and Health

Monitor service status, CPU, memory, storage, queue lag, database connections, certificates, DNS, and deployment failures. When the environment is unhealthy, announce its status so teams do not misclassify environment failures as product defects.

### 8.5. Resolving Conflicts

When two teams interfere with each other, identify the shared component, timing of changes, and affected data. Restore the environment, run smoke tests, and notify the teams. Then decide whether to increase isolation, add namespaces, or adjust usage schedules.

## 9. Automating Ephemeral Per-Run Environments

### 9.1. Standard Lifecycle

An ephemeral environment should have an automated, observable lifecycle:

~~~text
Environment request (PR/commit/test run)
                 |
                 v
       Provision resources/namespace
                 |
                 v
       Deploy specific version
                 |
                 v
       Seed data and configuration
                 |
                 v
       Health checks and readiness
                 |
                 v
       Run tests and collect artifacts
                 |
                 v
       Preserve environment for investigation (if needed)
                 |
                 v
       Cleanup and confirm reclamation
~~~

If tests fail, the environment may be retained for a limited period for investigation. A TTL and automatic reclamation mechanism are required so failed environments do not persist indefinitely.

### 9.2. Tie Environment to Run Identifiers

Name or label environments by PR, commit, or run ID. Metadata should include:

- Requesting owner or team.
- Commit/build and image versions.
- Creation time and TTL.
- Namespace, tenant, or database/schema.
- Provisioning/readiness/test/cleanup status.
- Links to pipeline and artifacts.

Do not include sensitive information in names or labels. IDs should be unique enough to prevent two test runs from unintentionally sharing resources.

### 9.3. Resource Management and Concurrency Limits

Set quotas for CPU, memory, storage, pod counts, database connections, and concurrent environments. You may cap preview environments per team or prioritize critical pull requests. When quota is exhausted, pipelines should report a clear waiting state rather than hanging indefinitely.

Track average lifespan, leaked environment rate, and cost per team. Reclaim expired-TTL environments while preserving necessary artifacts and metadata prior to deletion.

### 9.4. Readiness and Dependencies

Do not start tests just because resources were created. Check that services are ready, migrations are finished, seed data is loaded, endpoints are reachable, and dependencies respond. Use health checks and bounded timeouts.

If an ephemeral environment depends on a shared service, record that service's version and state. An environment that only isolates the application while still relying on a shared database or API may not be fully reproducible.

### 9.5. Save Evidence Before Cleanup

Before tearing down an environment, save reports, sanitized logs, screenshots, traces, configuration, and version identifiers. For deep investigation, an environment may be retained with an approved short TTL. Do not rely on the environment remaining alive to preserve evidence.

### 9.6. Safe Cleanup

Cleanup must strictly scope to the run ID's resources. Deleting namespaces or shared databases using wildcards can cause out-of-scope data loss. Cleanup scripts should verify owner/labels, log deleted resources, and be idempotent.

## 10. Combining All Three Models in One Strategy

An organization can use all three models depending on objectives:

| Environment Layer | Model | Example Usage |
|---|---|---|
| Runner/unit | Ephemeral per job | Unit tests and static analysis in pipelines |
| Component/API | Ephemeral per run | Dedicated database container and namespace per pull request |
| Integration | Governed shared or ephemeral stack | Multi-service coordination tests |
| Performance/security | Dedicated or dedicated time windows | Load measurement, controlled penetration testing |
| Staging/release | Controlled shared or dedicated | Pre-release regression and configuration verification |
| Device lab | Dedicated or scheduled shared | Physical devices, browsers, and operating systems |

For example, an order service pipeline might spin up an ephemeral environment with the application and database for API tests. Next, contract tests run with provider verification. Cross-service E2E tests run on a shared integration environment with published versions. Load tests run on a dedicated cluster to avoid impacting other teams. Staging is used for final release verification with near-realistic synthetic data.

This combination requires a clear dependency map and rules. If a test in an ephemeral environment calls a shared service, results still depend on that service's state. Do not describe an environment as fully isolated when only part of it is created per run.

## 11. Security, Access Control, and Data

Every environment model needs security controls:

- Use least-privilege identities and permissions by role.
- Provision credentials via a secret manager or approved mechanism; never hard-code them in repositories, manifests, or logs.
- Separate secrets across development, testing, and production environments.
- Use synthetic data or data processed according to policy.
- Restrict connections from test environments to production systems.
- Restrict permissions for generating load, sending emails, processing payments, or causing external side effects.
- Manage certificates, TLS, firewalls, DNS, and network policies.
- Log access and configuration changes as required.
- Enforce retention limits on data, artifacts, and resources.

Short-lived ephemeral environments can still be exposed to unauthorized access if endpoints are public or secrets leak. Shared environments require tenant and permission separation; dedicated environments require access audits and patch updates.

## 12. Evaluating Result Reliability by Environment Model

### 12.1. Record Run Conditions

Each significant test result should link to:

- Environment ID and environment model.
- Application, service, and dependency versions.
- Configuration, feature flags, and resources.
- Seed, namespace/tenant, and data state.
- Execution time and dependency status.
- Test ID, run ID, and artifacts.

This allows the team to distinguish product outcomes from environment or data effects.

### 12.2. Identifying Environment Failures

Signs may include multiple unrelated tests failing together, failing health checks, exhausted resources, unavailable dependent services, or unexpected configuration. However, do not automatically classify every batch failure as an environment error. Collect evidence and determine the root cause.

If the environment is unhealthy, mark results as blocked or inconclusive per convention. Never count unexecuted tests as passed. Once the environment is fixed, rerun affected tests and link them to the prior run.

### 12.3. Controlling Drift

Compare actual configuration against declared configuration. Track changes to versions, secret references, network policies, schemas, feature flags, and dependencies. For long-lived shared or dedicated environments, schedule periodic recreation or drift checks.

Ephemeral environments reduce drift duration but do not eliminate risk if image or dependency tags are unpinned, or if external services change independently.

## 13. Measuring Environment Effectiveness

Track both team experience and technical quality:

| Metric | Meaning | How to Use |
|---|---|---|
| Provisioning time | Time from request to environment ready | Optimize pipelines and wait times |
| Readiness success rate | Percentage of environments passing health checks within limits | Assess provisioning and configuration reliability |
| Environment availability | Uptime when environment is needed | Evaluate shared/dedicated environments |
| Queue/wait time | Time waiting for resources or usage slots | Detect capacity shortages or poor coordination |
| Conflict rate | Number of tests impacted by shared data/configuration | Assess isolation needs |
| Cleanup success rate | Percentage of environments reclaimed on time | Detect resource leaks |
| Environment drift | Divergence between actual configuration and baseline | Improve reproducibility |
| Flaky rate | Rate of unstable results caused by tests/environments | Classify causes and increase reliability |
| Cost per run | Resource and operational cost per test run | Compare models by value |
| Fidelity gap | Significant differences from target environment | Understand evidence limitations |

Do not optimize a single metric in isolation. Cutting provisioning time by skipping health checks can increase false failures; maximizing utilization by sharing every resource can create conflicts; keeping environments longer aids investigation but increases cost. Evaluate holistically.

## 14. Environment Selection Decision Matrix

The table below guides initial selection:

| Criterion | Dedicated Environment | Shared Environment | Ephemeral Per-Run Environment |
|---|---|---|---|
| Change isolation | High if resources and config are truly dedicated | Low to medium, depending on partitioning | High for newly provisioned resources |
| Reproducibility | Good if config is managed; risk of drift | Depends on governance discipline and change history | Good if provisioning and dependencies are versioned |
| Time to readiness | Usually fast once operational | Readily available but may wait for schedule/resources | Additional provisioning and seeding time |
| Resource cost | Can be high due to reserved resources | Can be economical via sharing | Flexible but requires quotas and cleanup |
| Cross-team testing | Suitable if designed for integration | Usually suitable | Difficult if many services or non-ephemeral dependencies are needed |
| Performance testing | Suitable when controlled load is needed | Easily distorted by other teams | Suitable if sufficient resources and representative config exist |
| Parallel execution | Needs multiple dedicated environments or resource pools | Can conflict without namespaces | Suitable if quotas and data are isolated |
| Operational effort | Owner maintains long-term | Requires coordination, schedules, catalog, and conflict resolution | Requires lifecycle, quota, and cleanup automation |
| Special devices/dependencies | Usually suitable | Can be shared on a schedule | Often difficult to provision ephemerally per run |

A practical decision approach:

1. If results require measuring controlled resources, load, or hardware, prioritize a dedicated environment.
2. If the goal is verifying real integration across multiple teams and stakeholders need shared visibility, consider a governed shared environment.
3. If fast feedback, parallel execution, and per-commit reproducibility are needed, prioritize an ephemeral environment.
4. If dependencies cannot be created fresh, combine an ephemeral environment with a shared sandbox or service, while explicitly documenting the dependency.
5. If required isolation or fidelity cannot be achieved, adjust the test scope or supplement evidence in another environment.

## 15. Practical Examples

### Example A: Ephemeral Environment for Pull Requests

A team developing a profile service wants to test its API when pull requests are opened. The pipeline creates a dedicated namespace, deploys the commit's image, creates a database schema, seeds synthetic data, and runs API tests. Upon completion, it saves the report and tears down the namespace.

A failed test may retain the namespace briefly for investigation. A TTL still applies; upon expiration, the system saves artifacts before deleting resources. The team tracks provisioning time, readiness rate, and cleanup failure counts.

### Example B: Shared Environment for Multi-Service Integration

A product consists of order, payment, inventory, and notification services owned by different teams. The teams maintain an integration environment with published service versions, a deployment schedule, and per-tenant data. Before running cross-service regression, the pipeline verifies health checks and component versions.

A team can deploy changes in an isolated namespace if architecture permits. If deploying to the shared stack is required, notification and schedule coordination are mandatory. When tests fail, teams inspect versions and recent changes of each service to pinpoint impact scope.

### Example C: Dedicated Environment for Performance Testing

A reporting API must meet p95 targets as data scales to hundreds of millions of records. The team uses a dedicated cluster with controlled resource configuration, synthetic data following a defined distribution, and scheduled runs free from other teams' load.

The team records database version, indexes, cache, topology, CPU, memory, and load model. Results on this cluster evaluate performance under the tested configuration; differences from production must still be explicitly documented.

### Example D: Combining Ephemeral Environment with Partner Sandbox

A ticketing service needs to call a partner API to confirm seats. Each pull request provisions its own application and database, but calls a shared partner sandbox. Since the sandbox has account and data limits, the team allocates a test account on a schedule and cleans up data post-run.

Timeouts, duplicate responses, and rare errors are tested using a simulator in the ephemeral environment. A small suite against the sandbox verifies the contract and real authentication. Reports must distinguish simulated results from sandbox results.

### Example E: Scheduled Shared Device Lab

A mobile application needs testing across several physical devices and OS versions. Temporary physical device environments cannot be created per commit. The team manages a shared device lab with a booking calendar, battery/connectivity status, OS versions, and device reset procedures.

Automated emulator tests run in pipelines for fast feedback; physical device tests run on schedule or pre-release. Each report logs device model, OS version, app build, and device configuration for reproducibility.

## 16. Environment Description and Provisioning Template

An environment request can be described using a structure like the following:

~~~yaml
environment_request:
  id: ENV-PR-482
  model: ephemeral
  owner: order-team
  purpose: "API and component tests for pull request"

source:
  commit: "a81f2d"
  application_image: "order-service:build-1842"
  database_image: "postgres:16.4"

isolation:
  namespace: "pr-482"
  database_schema: "test_pr_482"
  data_seed: 41027
  shared_dependencies:
    - "partner-sandbox"

readiness:
  health_checks:
    - "order-service"
    - "database"
  timeout_seconds: 180

lifecycle:
  ttl_hours: 8
  preserve_on_failure_minutes: 45
  cleanup: true

evidence:
  attach_run_id: true
  save_test_report: true
  save_sanitized_logs: true
~~~

This is an illustrative example, not a ready-to-use deployment manifest. Image names, secrets, namespaces, permissions, and TTLs must follow platform policy. Never place credentials into configuration files or artifacts.

## 17. Common Mistakes

- **Using one environment for all test types:** isolation, fidelity, and resource needs differ.
- **Treating namespaces as complete isolation:** nodes, networks, databases, or control planes may still be shared.
- **Using shared environments without an owner:** unclear who is responsible when configuration or data is modified.
- **Not recording component versions:** difficult to know which combination of services was tested.
- **Creating ephemeral environments without cleanup:** leftover resources and data drive up costs.
- **Overly broad cleanup:** accidentally deleting another team's namespace, database, or artifacts.
- **Starting tests before readiness:** causes random failures because services are not yet ready.
- **Using shared dependencies undocumented:** results cannot be reproduced when dependencies change.
- **Measuring performance on contended resources:** noisy measurements lead to wrong conclusions.
- **Keeping failed environments indefinitely:** increases cost and creates unnecessary attack surface.
- **Equating staging with production:** differences in data, resources, networks, and permissions may still exist.
- **Not saving artifacts before teardown:** loses evidence when ephemeral environments are deleted.
- **Not tracking drift:** dedicated or shared environments gradually diverge from standard configuration.
- **Not distinguishing real vs. simulated results:** readers may misunderstand the degree of integration verified.

## 18. Environment Selection and Governance Checklist

### Before Selecting

- [ ] Test objectives, risks, and test types are defined.
- [ ] Required services, data, devices, and dependencies are listed.
- [ ] Isolation levels for resources, data, configuration, versions, and state are defined.
- [ ] Required fidelity and differences from target environment are documented.
- [ ] Provisioning time, wait time, and costs are estimated.
- [ ] Appropriate owner and operational capability exist.
- [ ] Decision made among dedicated, shared, ephemeral per-run, or a combination.

### When Operating Dedicated or Shared Environments

- [ ] Purpose, owner, versions, and status of the environment are published.
- [ ] Configuration and changes have a history.
- [ ] Data, namespaces, tenants, queues, and caches are properly partitioned.
- [ ] Usage schedules, deployment rules, and change notifications exist.
- [ ] Health checks, monitoring, and recovery procedures operate properly.
- [ ] Drift checks and maintenance schedules exist.
- [ ] Access permissions and secrets are securely managed.

### When Operating Ephemeral Environments

- [ ] Environments are tagged with PR/commit/run ID and owner.
- [ ] Provisioning, deployment, seeding, and readiness are automated.
- [ ] Quotas and concurrency limits exist.
- [ ] TTL and cleanup are configured and verified for proper scoping.
- [ ] Artifacts and metadata are saved prior to teardown.
- [ ] A mechanism exists to retain failed environments for a limited time for investigation.
- [ ] Shared dependencies and isolation limits are clearly documented.

### When Evaluating Results

- [ ] Each run records environment ID, versions, configuration, and data.
- [ ] Environment failures are distinguished from product defects based on evidence.
- [ ] Blocked or inconclusive results are never counted as passed.
- [ ] The environment's representativeness is stated in the report.
- [ ] Wait times, readiness, conflicts, drift, cleanup, and costs are tracked.
- [ ] The environment model is revisited when architecture or needs change.

## Conclusion

Choosing a dedicated, shared, or ephemeral per-run environment is a balancing decision among isolation, fidelity, speed, cost, and operability. Dedicated environments fit when controlled resources or specialized conditions are needed; shared environments support integration coordination when backed by clear owners and rules; ephemeral environments support fast feedback, parallel runs, and reproducibility when lifecycles are automated. Many strategies require combining all three. When the team explicitly documents isolation scope, versions, data, dependencies, lifecycle, and evidence limits, test results become far more trustworthy and explainable.
