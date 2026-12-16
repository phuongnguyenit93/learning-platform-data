# Components of a Test Environment: Software, Configuration, and Resources

An upload submission test case may run correctly on a developer's machine yet fail in the integration environment. An email-sending service may work in staging yet fail when sandbox access permissions are missing. A performance test may yield good results with a single user, then slow down sharply when a shared environment has its CPU or database connections consumed by another team. These differences do not necessarily stem from the test case logic; they can come from the **test environment**.

A test environment is the collection of software, versions, configurations, infrastructure resources, connectivity, dependent services, identities, baseline data, and observability mechanisms required to execute and evaluate software under a defined set of conditions. An environment is not just a server or a URL. It is the entire context that can affect test behavior and results.

This lesson explains the three core component groups named in the topic: **software, configuration, and resources**; while clarifying related components such as dependencies, networking, data, identity, time, and observability. Learners will know how to describe an environment, record versions and configurations, prepare appropriate resources, assess readiness, detect environment drift, and distinguish environment errors from product defects.

This lesson belongs to the **Environment and Isolation** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing fundamentals from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate risk-based coverage. A sufficiently well-described environment makes results reproducible, comparable, and traceable.

## Learning Objectives

After this lesson, you can:

1. Explain what components make up a test environment and why each component can affect results.
2. Distinguish the software under test, platform software, dependencies, and supporting tools.
3. Identify configuration types: application, runtime, feature flags, network, security, data, and integration.
4. Describe the compute, storage, network resources, and quota limits required for each type of testing.
5. Record build versions, artifacts, schemas, dependencies, configurations, and infrastructure in an environment manifest.
6. Prepare appropriate environments for unit, integration, system, acceptance, performance, and security testing.
7. Distinguish environment errors, test setup errors, and product defects using evidence.
8. Identify environment drift, shared-resource contention, and factors that reduce reproducibility.
9. Use a readiness checklist and environment handover process to ensure a test run is valid.

## 1. What Is a Test Environment?

A **test environment** is the combination of software and hardware components, configurations, connectivity, and supporting services set up to run one or more testing activities. An environment can be a local machine, a container, a virtual machine, a cluster, a cloud account, a physical device, a vendor sandbox, or a multi-component integrated system.

An environment typically includes:

- The software under test and its specific artifact.
- The operating system, runtime, web server, database engine, and middleware.
- Dependencies, libraries, background services, and API versions.
- Application configuration, environment variables, feature flags, and policies.
- CPU, RAM, disk, storage, network, and quotas.
- Connections to databases, queues, object storage, email, payment sandboxes, or external services.
- Identities, roles, certificates, secrets, and access permissions.
- Test data, initial state, and cleanup mechanisms.
- System clock, timezone, locale, and schedules.
- Logs, metrics, traces, dashboards, and evidence collection mechanisms.

Not every test requires all components. A unit test may run in an isolated process with mocked dependencies; a performance test requires controlled resources and load; an acceptance test may require an environment close to how users actually access the system.

### 1.1. How Does the Environment Affect Results?

A test result is meaningful only in the context in which it was run. For example:

- A bug appears only on a newer database version.
- A request is rejected because of an expired certificate in the environment, even though the code handles it properly.
- A performance test is slow because the test runner machine lacks CPU.
- A timezone test fails because the test machine uses UTC while the fixture assumes local time.
- An email test fails because the sandbox has not configured a sender domain.
- A security test falsely PASSes because staging assigns an administrative role to every account.

Therefore, when reporting results, attach the verdict to the build, environment, configuration, data, and execution conditions. Do not write “feature always PASSes” when it has only been run on a single configuration.

### 1.2. Environment Is Not Synonymous with Test Data

The environment is the context for execution; test data is the data fed into or existing within that context.

For example:

- PostgreSQL 16, connection pool settings, and the storage sandbox are environment components.
- Student A, class L-101, assignment AS-10, and PDF file F-01 are test data.

The two concepts are closely related but must be managed separately. The same environment can run multiple datasets; the same dataset can be created across multiple environments. Data can pollute or interfere with other tests without proper namespacing and cleanup.

## 2. Software Components

Software in the environment is not just the primary application. Underlying platform layers and dependent services can also alter behavior.

### 2.1. Application and Artifact Under Test

Specify clearly:

- Service/application name and related modules.
- Version, build number, commit, or release tag.
- Deployed artifact: image, package, binary, bundle, or file.
- Artifact source and checksum/digest if available.
- Build profile, compile flags, and dependency lockfile.
- Applied migration/schema version.
- Features enabled in the build.

Do not simply write “latest” or “staging.” Those descriptions do not identify the exact artifact. If two teams run two images with different digests under the same tag, they may not actually be testing the same version.

### 2.2. Operating System and Execution Platform

Platform components may include:

- Windows, Linux, or macOS and version.
- Kernel, container runtime, or hypervisor.
- Java/JVM, .NET runtime, Node.js, Python, or other runtimes.
- Web server, reverse proxy, API gateway.
- Database engine and version.
- Cache, message broker, search engine, and scheduler.
- Browser, mobile OS, device firmware, or device drivers.

Different versions can affect parsers, TLS, timezone databases, filesystems, encoding, scheduling, transactions, or performance. When a test involves version-sensitive behavior, record the exact version and configuration.

### 2.3. Dependencies and External Services

An application may depend on:

- Libraries and packages.
- Authentication services / identity providers.
- Payment gateway sandboxes.
- Email/SMS providers.
- Object storage.
- Queue/event brokers.
- Search or analytics services.
- Partner APIs.

For each dependency, identify:

1. Name and version or API contract.
2. Endpoint/environment used.
3. Authentication method and required permissions.
4. Timeouts, retries, and rate limits.
5. Availability state and how errors are simulated.
6. Data or side effects created by the dependency.

Do not confuse a mock with a real service. A mock may be suitable for unit/component tests; integration tests need to verify contracts or real interactions within an appropriate scope. Reports must state which dependencies were simulated and which were actually connected.

### 2.4. Supporting Testing Tools

Tools can affect results or how evidence is collected:

- Test runners and frameworks.
- Browser automation or mobile automation.
- API clients.
- Load generators.
- SAST/DAST/SCA scanners.
- Database clients and migration tools.
- Log/metric/trace collectors.
- Data generation and fixture management tools.

Record tool versions whenever they affect execution, assertions, protocols, or measurement results. For example, a browser automation driver incompatible with the browser version can cause setup errors mistaken for UI defects.

### 2.5. Builds and Artifacts Must Be Consistent

A reliable process should deploy an already built and uniquely identified artifact rather than rebuilding arbitrarily in each environment. When artifacts differ, results cannot be compared directly.

You should record:

- Build ID and source commit.
- Image/package digest.
- Dependency lock or SBOM when available.
- Migration version.
- Build configuration.
- Deployment timestamp and deployer (person or automation).

## 3. Configuration Components

Configuration determines the conditions under which the software operates. The same artifact can exhibit different behavior when configuration changes.

### 3.1. Application Configuration

Examples:

- Base URL, routes, and context path.
- Connection pool size.
- Cache TTL.
- Timeout and retry policies.
- Upload size limit.
- Pagination limit.
- Log level.
- Feature toggle mechanisms.
- Transaction and consistency configuration.

Values must be managed per environment and versioned. Avoid keeping critical configuration only in personal notes or untracked manual changes.

### 3.2. Environment Variables and Runtime Configuration

Environment variables can be used to pass configuration at startup. Illustrative example:

~~~text
APP_ENV=integration
LOG_LEVEL=INFO
DB_POOL_SIZE=20
UPLOAD_MAX_BYTES=20971520
PAYMENT_MODE=sandbox
~~~

These are hypothetical values for illustration, not defaults suitable for every application. You need to know:

- Which values are required?
- What are the default values?
- If missing or malformed, how does the application handle it?
- Is configuration validated at startup?
- Do changes require a restart or take effect dynamically?
- Who has permission to change them and how is it recorded?

Do not write real passwords, private keys, tokens, or credentials into Markdown, test reports, source control, or logs. Use a secret manager or an organization-approved secret provisioning mechanism.

### 3.3. Feature Flags and Per-Tenant Configuration

Feature flags can enable or disable features by environment, tenant, user group, or rollout percentage. Tests need to record:

- Flag name and state.
- Applicable scope.
- How a user/tenant is assigned to a cohort.
- Snapshot timestamp.
- Dependent or mutually exclusive flags.

A bug may appear only when flag A is on and flag B is off. Therefore, feature flags are an environment factor and may require risk-based combination testing.

### 3.4. Network and Communication Configuration

Factors include:

- DNS and hostnames.
- HTTP/HTTPS, TLS versions, and certificates.
- Proxies, firewalls, ingress/egress rules.
- Load balancers and health checks.
- Timeouts, retries, circuit breakers.
- Bandwidth, latency, packet loss, and connection limits.
- CORS, cookie domain, and trusted proxies.

A test environment may yield different results due to network paths or certificates. If the test objective is resilience, network conditions must be simulated in a controlled manner and recorded; if the objective is basic functionality, ensure the underlying network is stable.

### 3.5. Security and Identity Configuration

Includes:

- Authentication provider and token issuance method.
- Roles, permissions, groups, and tenant mappings.
- Certificates, trust stores, and key rotation.
- Cookie/session policies.
- Encryption at rest/in transit.
- CORS, CSP, and security headers.
- Service account permissions.
- Audit and retention policies.

Do not use a single shared admin account for all tests. Misconfigured permissions can cause authorization tests to falsely PASS or bypass critical control paths. Each test principal should have a clear role and scope.

### 3.6. Data, Locale, and Time Configuration

Factors that can affect behavior:

- Locale and language.
- Timezone and date/time formats.
- Decimal separator and currency.
- Database collation and encoding.
- Clock/time synchronization.
- Feature data, reference data, and seeds.
- Retention or cleanup policies.

For example, the date 03/04/2026 can be interpreted differently depending on locale. A deadline at 00:00 UTC is not the same as 00:00 Vietnam time. Clearly record timezone, locale, and precision when tests involve dates, times, or numeric data.

## 4. Infrastructure Resource Components

Resources are the compute, storage, network capacity, and system limits allocated to an environment. Resource shortages or contention can make tests slow, flaky, or inconclusive.

### 4.1. Compute Resources

Record:

- CPU/vCPU count and quota.
- RAM limit/request.
- Instance/replica count.
- Worker/thread pool.
- Autoscaling policy.
- CPU throttling and memory pressure.
- Runtime heap or garbage collection settings when relevant.

A performance test run on a machine smaller than production cannot be used directly to infer production capacity. Conversely, an oversized environment can hide resource usage issues.

### 4.2. Storage Resources

Includes:

- Disk capacity and IOPS.
- Database storage and connection limits.
- Object storage buckets/containers.
- File system permissions.
- Cache capacity.
- Queue retention and message storage.
- Backups/snapshots and recovery mechanisms.

For upload/download, know the size limits, timeouts, checksums, encryption, and quotas. A test may FAIL because a bucket ran out of quota, though whether that is an environment error or expected behavior under test depends on the test objective.

### 4.3. Network Resources

Factors include:

- Bandwidth.
- Latency.
- Jitter.
- Packet loss.
- Concurrent connections.
- DNS resolution.
- Ingress/egress throughput.
- Request limits or rate limits.

Performance tests require controlled load and networking. If the load generator and target system share a bottlenecked resource, results may reflect the generator rather than the product.

### 4.4. Quotas and Service Limits

Cloud accounts, sandboxes, or external services may limit:

- Requests per minute.
- Emails/SMS per day.
- Number of buckets, queues, or connections.
- Storage capacity.
- Number of users or tenants.
- Number of instances and run duration.

Record quotas, how they are monitored, and how they reset. Do not run heavy load against sandboxes or external services without approved scope and limits.

### 4.5. Devices and Hardware

For software running on devices, record:

- Model and firmware version.
- CPU, RAM, storage.
- OS and drivers.
- Resolution, input methods, and relevant sensors.
- Peripheral connections.
- Battery or power state if it affects behavior.

Emulated devices may not fully reflect real drivers, performance, or hardware. Reports must distinguish emulators/simulators from physical devices.

## 5. Dependent Services, Networking, and Environment Boundaries

### 5.1. Typical Environment Diagram

A web application may be deployed as follows:

~~~mermaid
flowchart LR
    U["Browser / Mobile client"] --> GW["DNS / CDN / Gateway"]
    GW --> APP["Application service"]
    APP --> DB["Database"]
    APP --> CACHE["Cache"]
    APP --> Q["Message queue"]
    APP --> OBJ["Object storage"]
    Q --> W["Background worker"]
    W --> NOTIFY["Email / Notification sandbox"]
    APP --> IDP["Identity provider"]
    APP --> EXT["External API sandbox"]
    APP --> OBS["Logs / Metrics / Traces"]
~~~

The diagram only illustrates a common architecture. Each environment must document which components are real, which are mocked, which are shared, and which lie outside the team's control.

### 5.2. Mock, Stub, Fake, and Sandbox

- **Stub:** responds according to a predefined script to support a test.
- **Mock:** simulates a dependency and can verify expected interactions.
- **Fake:** a simplified working implementation for testing, such as an in-memory repository.
- **Sandbox:** a test environment provided by a vendor or organization, typically separated from production.

These approaches help control dependencies, but they do not replace all integration tests. A mock can confirm the application called the right method without proving an external API accepts the request. A fake database may not simulate transactions/locking like a real database.

### 5.3. Defining Boundaries and Ownership

For each component, record:

- Owner or operations team.
- Endpoint/namespace.
- Environment and version.
- Access permissions.
- SLO/availability or maintenance windows if any.
- Data provisioning and cleanup methods.
- Contact channel when the component is unavailable.

If a service is outside the team's control, the test plan must define fallbacks: mock, sandbox, contract test, or BLOCKED when the dependency is unavailable.

## 6. Environment Types and Intended Uses

Naming varies across organizations, but common types include:

| Environment | Typical Purpose | Notes |
| --- | --- | --- |
| Local/developer | Development and fast tests | May use simulated dependencies, differs from production config |
| Unit/component test | Verify isolated logic or components | Should be fast, with controlled fixtures and dependencies |
| Integration | Verify interactions among services, databases, and dependencies | Manage versions/contracts and data |
| System/QA | Verify the integrated system end-to-end across journeys | Needs config and data close to use cases |
| Staging/pre-production | Release rehearsal and near-production config verification | Do not assume identical to production in every aspect |
| UAT/acceptance | Users/business representatives validate needs | Appropriate, controlled data and permissions |
| Performance | Measure load, latency, throughput, and resources | Requires suitable capacity and load generators |
| Security test | Security testing within authorized scope | Needs test accounts, synthetic data, scope, and stop rules |
| Production | Operational observation and approved smoke checks | Not for arbitrary experimental testing |

One environment can serve multiple purposes, but performance, exploratory, and UAT tests must be prevented from interfering with each other. Different objectives usually require different configurations, data, and isolation levels.

### 6.1. Near-Production Environments

Staging is typically designed close to production in architecture, versions, configurations, and integrations to catch discrepancies before release. However, it may still differ in:

- Data volume.
- Replica count and resource quotas.
- Payment/email sandbox services.
- Secrets and certificates.
- Traffic and autoscaling.
- Integrations with live systems.

Do not claim staging is “production-like” without a concrete comparison. Document differences that may affect tests and release decisions.

### 6.2. Specialized Environments

Some tests require dedicated environments:

- Performance lab to reduce noise and control load.
- Security sandbox to test authorized behavior without impacting real data.
- Browser/device lab to check compatibility.
- Fault-injection environment to simulate timeouts, node loss, or dependency errors.
- Data migration rehearsal to trial migrations on authorized snapshots.

Do not share one environment across all objectives if doing so invalidates measurements or introduces unintended risks.

## 7. Environment Manifest

An environment should have a description thorough enough for others to understand and reproduce at the required level. It may be called an environment manifest, environment profile, or deployment specification.

### 7.1. Recommended Fields

| Group | Information |
| --- | --- |
| Identity | Environment ID, purpose, owner, last updated timestamp |
| Application | Build, commit, artifact digest, migration |
| Platform | OS, runtime, container/orchestrator, browser/device |
| Dependencies | Database, cache, queue, identity provider, external APIs |
| Configuration | Config version, feature flags, timeout, locale, timezone |
| Resources | CPU, memory, storage, network, quota, replicas |
| Security | Auth method, role fixtures, certificate reference, secret reference |
| Data | Dataset/seed version, namespace, reset/cleanup method |
| Observability | Log/metric/trace endpoints, dashboards, retention |
| Limitations | Known differences, excluded components, maintenance windows |

### 7.2. Example Manifest Without Secrets

~~~yaml
environment:
  id: integration-qa-01
  purpose: integration-testing
  owner: learning-platform-qa
  updated_at: "2026-12-14T09:00:00Z"

application:
  service: submission-api
  build: "qa-2026.12.14.3"
  commit: "example-commit-id"
  artifact_digest: "sha256:example-digest"
  schema_version: "submission-v18"

platform:
  os: "Linux"
  runtime: "Node.js 22.x"
  browser_matrix:
    - "Browser-A version-pinned"
    - "Browser-B version-pinned"

dependencies:
  database: "PostgreSQL 16.x"
  cache: "Redis 7.x"
  object_storage: "storage-sandbox"
  identity_provider: "idp-test-tenant"
  email: "notification-sandbox"

configuration:
  locale: "vi-VN"
  timezone: "Asia/Ho_Chi_Minh"
  upload_max_bytes: 20971520
  payment_mode: "sandbox"
  feature_flags:
    new_submission_flow: true

resources:
  app_replicas: 2
  cpu_request: "1 vCPU"
  memory_request: "2 GiB"
  database_connection_limit: 100
  storage_quota: "10 GiB"

data:
  dataset: "submission-fixtures-v4"
  namespace: "run-specific"
  cleanup: "automated-after-run"

observability:
  logs: enabled
  metrics: enabled
  traces: enabled

limitations:
  - "External email delivery is simulated"
  - "Resource size is smaller than production"
~~~

This is an illustrative example. Version names, resources, and endpoints must be replaced with actual project values. A manifest must never contain passwords, tokens, private keys, or secret values. Only reference secret manager/key identifiers using the organization's approved secure mechanism.

### 7.3. Versioning the Manifest

The manifest should be stored and reviewed as part of project configuration where the process allows. When changing it:

- Increment the version or record the commit.
- State the change and its reason.
- Identify which tests are affected.
- Record the approver for sensitive changes.
- Maintain the ability to roll back to the previous configuration.

Do not overwrite the manifest after a test runs without preserving the version used; otherwise, investigators cannot know the actual environment state at the time of testing.

## 8. Environment Readiness Before Running Tests

### 8.1. Readiness Checks

Before a test run, verify:

1. The right build artifact has been deployed.
2. Required services are healthy.
3. Dependencies and endpoints match the environment.
4. Configuration/feature flags match the test plan.
5. Resources are sufficient and quotas have not been exceeded.
6. Database schema/migrations are at the right version.
7. Test accounts, roles, and secret references work.
8. Dataset/fixtures are in the right state and namespace.
9. Clock, timezone, locale, and certificates are appropriate.
10. Logs, metrics, traces, and evidence collection are ready.
11. No maintenance or other tests are causing unexpected interference.
12. A cleanup and recovery plan is in place.

### 8.2. Environment Smoke Checks

An environment smoke check is a short set of checks confirming baseline components are ready, for example:

- Service health endpoint returns the expected status.
- Database connection and a read-only query succeed.
- Queue can publish/consume a test message in the namespace.
- Object storage sandbox can write/read a fixture.
- Identity provider issues tokens for test accounts.
- Browser automation can open the application.
- Observability receives a sample trace.

A smoke check does not prove all features work. It only prevents running deep tests when baseline conditions are not ready.

### 8.3. Readiness Statuses

You can use the following statuses:

| Status | Meaning |
| --- | --- |
| READY | Mandatory conditions are met |
| READY WITH LIMITATIONS | Known differences exist; tests remain valid within stated scope |
| BLOCKED | Missing mandatory conditions or unavailable dependency |
| DEGRADED | Component works with degradation that needs impact assessment |
| MAINTENANCE | Under maintenance; do not run affected tests |

Do not mark READY if the status of a critical dependency is unknown. If the environment is degraded, the decision to proceed must be based on test objectives; performance tests may become invalid under resource contention, whereas some negative tests might still be executed.

## 9. Distinguishing Environment Errors from Product Defects

When a test FAILs, do not immediately conclude the code has a defect. Classify based on evidence.

### 9.1. Common Causes

| Symptom | Possible Environment Cause | Possible Product Defect |
| --- | --- | --- |
| API timeout | Slow network, gateway limit, dependency down | Deadlock, slow query, faulty retry |
| Login failure | IdP sandbox, certificate, or test account error | Broken token validation or session logic |
| Upload error | Bucket quota, storage permissions, network | File handling, retry, or permission bug |
| Database test fail | Unapplied migration, bad fixture | Faulty query or transaction |
| UI fails to open | Browser driver mismatch, DNS failure | Frontend crash or wrong route |
| Low performance | Load generator CPU starvation, shared resource | Poor code/resource usage |
| Event not arriving | Queue sandbox stopped, consumer not deployed | Publish/consume logic or schema bug |

A symptom can involve both sides. For example, high network latency may be an intentionally simulated test condition, yet the application lacking proper timeouts/retries can also be a defect. Cross-reference the test objective and manifest.

### 9.2. Investigation Process

1. Verify the test case and expected results are on the right version.
2. Check the actual deployed build/artifact.
3. Check dependency readiness and health.
4. Compare actual configuration against the manifest.
5. Check resource usage, quotas, and network.
6. Correlate request IDs, traces, logs, and timestamps.
7. Reproduce in a known stable environment if available.
8. Determine verdict: product FAIL, environment BLOCKED, test setup error, or INCONCLUSIVE.

Do not delete evidence or rerun repeatedly until PASS without saving the initial FAIL. The initial FAIL may contain vital signals about a defect or the environment.

### 9.3. Example: Upload Timeout

Suppose a test requires uploading a 10 MiB file over a stable network, expected to complete within 10 seconds.

Actual: request times out after 30 seconds.

Before filing a defect:

- Check whether the network profile truly matches “stable.”
- Check whether the storage sandbox is available and has enough quota.
- Check CPU, memory, and network throughput of both the app and the test generator.
- Check gateway timeouts and upload limits.
- Inspect traces to see whether time was spent in client, gateway, app, or storage.

If the environment does not meet the defined profile, the test may be BLOCKED. If the environment matches the profile and the app processes slowly past the threshold, there is a basis to log a performance defect.

## 10. Environment Drift and Reproducibility

### 10.1. What Is Environment Drift?

**Environment drift** is divergence between the actual configuration or state of an environment and its defined baseline/manifest. Drift can arise from:

- Out-of-process package or image updates.
- Manual environment variable changes.
- Feature flags toggled on/off.
- Rotated certificates or secrets.
- Divergent database migrations.
- Changed resource quotas or autoscaling.
- Modified DNS, firewall, or routes.
- Unreset test data or caches.

Drift causes the same test case to yield different results without any source code changes.

### 10.2. Detecting Drift

You can use:

- Configuration as Code and version control.
- Infrastructure as Code plan/state.
- Image digests and dependency locks.
- Deployment manifests.
- Config diffs and policy checks.
- Health/metrics and resource snapshots.
- Environment change audit logs.
- Automated readiness checks.

Not every difference is an error; distinguish approved changes from out-of-baseline changes.

### 10.3. Reproducibility

To reproduce a test run, store at minimum:

- Test case/procedure version.
- Build/commit/artifact digest.
- Environment manifest version.
- Non-secret config/feature flag snapshot.
- Dependency versions and states.
- Test data seed/fixture.
- Role, session type, and initial state.
- Timestamp, timezone, and network profile.
- Test tool versions.
- Evidence and run ID.

If a factor cannot be frozen—such as an external service or real-time data—document how it was observed and the limits of reproducibility.

## 11. Environment Resources by Test Type

Each test type requires a different resource setup.

| Test Type | Key Components | Notes |
| --- | --- | --- |
| Unit | Runtime, test runner, simulated dependencies | Keep fast and isolated |
| Component | Service, fake or real database/cache per objective | Document simulation boundaries |
| Integration | Dependencies needed for contract verification | Manage versions, credentials, and data namespaces |
| System/E2E | App stack, browser/device, identity, storage, queue | Needs consistent data and cleanup |
| Acceptance/UAT | Environment close to use cases, user roles, representative data | Control permissions and personal data |
| Performance | App cluster, DB, network, load generator, and observability | Control resources and noise |
| Security | Scope, accounts/roles, sandbox, logs, and stop authority | Test only within authorized scope |
| Compatibility | Browser/OS/device matrix | Record versions and device types |
| Recovery/resilience | Failure injection, backups/snapshots, dependency isolation | Have recovery and stop plans |

### 11.1. Performance Environment

Performance tests need:

- Defined target load, concurrency, and workload.
- Sufficient load generator capacity.
- Recorded CPU/RAM/replica/database configuration.
- Verified network path and latency.
- Representative data free of sensitive data.
- Monitoring of CPU, memory, DB connections, queue lag, and error rate.
- Avoidance of interference from other tests.

Do not directly compare results between two environments with different resources or topologies without normalization and explanation.

### 11.2. Security Environment

Security tests need:

- Test accounts scoped by role.
- Synthetic or approved data.
- In-scope endpoints/hosts/tenants.
- Sandbox credentials and securely managed secrets.
- Logs/audits to verify behavior.
- Load limits and stop rules.
- Cleanup and token/session revocation plans.

Do not use production data or attempt to access real user resources to fill testing gaps.

## 12. Shared Environments and Interference Risks

### 12.1. Shared Environments

An environment may be shared across multiple teams. This saves cost but introduces:

- Data overwritten or mistakenly cleaned up.
- Parallel tests contending for resources.
- Feature flags changing mid-run.
- Another team's deployment changing the build.
- Queues or email sandboxes holding messages from multiple tests.
- Shared caches/sessions causing unstable results.

### 12.2. Ways to Reduce Interference

- Use run-specific namespaces or tenants.
- Name fixtures with the test run ID.
- Avoid sharing accounts or mutable resources.
- Manage locks/leases for tests needing exclusive resources.
- Schedule heavy load tests.
- Record build and config snapshots.
- Clean up by owner and namespace; do not delete data not belonging to the test.
- Use ephemeral environments for tests requiring high isolation when feasible.

### 12.3. When Is an Ephemeral Environment Needed?

An ephemeral environment is provisioned for a branch, pull request, or test run and destroyed upon completion. It fits when:

- Data and deployment isolation are needed.
- Testing multiple versions in parallel.
- Avoiding drift from shared environments.
- Resources can be provisioned via automation.

However, ephemeral environments still require control over versions, secrets, quotas, cleanup, and differences from production. Spinning up a fresh environment does not automatically make it representative of production.

## 13. End-to-End Example: Environment for a Learning Platform

### 13.1. Test Objective

The team needs to test the flow where a student submits a PDF and an instructor reviews it:

- An ACTIVE student logs in via the identity provider.
- The API receives the file and metadata.
- The content is stored in object storage.
- Metadata is saved in the database.
- An event is sent through a queue to update status.
- The assigned instructor can view the submission.
- The learner receives a receipt and notification.

### 13.2. Environment Components

| Group | Example Components | Must Record |
| --- | --- | --- |
| Application | Web client, submission API, worker | Build, commit, image digest |
| Platform | Linux, runtime, container platform | Versions and resource limits |
| Database | PostgreSQL | Version, schema, connection limit |
| Queue | Message broker | Version, topic/queue, retention |
| Storage | Object storage sandbox | Bucket, quota, access policy |
| Identity | Test IdP tenant | Client/config reference, role mapping |
| Notification | Email sandbox | Sender, quota, message capture |
| Network | DNS, gateway, TLS | Route, certificate reference, timeout |
| Config | Upload limit, feature flags, timezone | Manifest/config version |
| Data | Student A, instructor G1, assignment AS-10 | Fixture version and namespace |
| Observability | Logs, metrics, traces | Correlation ID and dashboard |

### 13.3. Readiness Checklist for the Submission Flow

Before running:

1. Web client and API are on the right build.
2. Database schema has been migrated.
3. Queue and worker are healthy.
4. Object storage sandbox has sufficient quota and the right policy.
5. IdP can issue sessions for A and G1.
6. A is a student in class L1; G1 is assigned to L1.
7. Assignment AS-10 is OPEN.
8. Upload limit and network profile match the test plan.
9. Email sandbox is receiving messages.
10. Logs/traces link requests to storage objects and queue events.

### 13.4. Analyzing a Failed Test

The test observes the API returning 202, yet the submission status does not transition to SUBMITTED.

Investigate along these points:

- Did the queue receive the event?
- Is the worker running the right version?
- Does the consumer have permissions to read the queue and write to the database?
- Did object storage store the file with the right checksum?
- Does the database have compatible migrations?
- Is the right feature flag enabled?
- Do traces show the worker timing out or throwing an exception?

If the queue sandbox is down, the environment fails readiness and the test may be BLOCKED. If the queue is healthy and the worker is on the right version, yet the code fails to process a valid message, it may be a product defect. If the worker processes it but the database schema is on the wrong version due to bad setup, classify it as an environment/setup error.

### 13.5. Handing Over the Environment to Another Team

A handover package should include:

- Manifest and owner.
- Build/artifact digest.
- Config version and feature flags.
- Endpoints and dependency statuses.
- Account/role fixture references.
- Dataset/namespace.
- Smoke check instructions.
- Known limitations.
- Usage schedule / maintenance window.
- Cleanup procedures and contacts.

Do not send passwords or tokens in standard handover documents; provision access through an approved mechanism.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Recording only the environment name “staging” | Unknown actual build/config | Record manifest and specific versions |
| Using artifact tags instead of digests | Different images may run under the same tag | Record build ID and immutable digest |
| Omitting dependency versions | Hard to reproduce integration bugs | Pin or record versions/contracts |
| Sharing accounts and data | Tests overwrite or interfere with each other | Separate namespaces, fixtures, and cleanup |
| Using admin for all tests | Misses authorization defects | Role fixtures matched to objectives |
| Storing secrets in test files | Risk of credential exposure | Secret manager and safe references |
| Not checking quotas | Tests fail due to resource exhaustion | Readiness and quota monitoring |
| Treating mocks as real integration | Misses contract/network errors | Add appropriate integration tests |
| Omitting timezone/locale | Wrong expected date/time/format | Declare explicitly in the manifest |
| Running performance tests in noisy environments | Unreliable measurements | Isolate load and record resources |
| Not saving config snapshots | Unknown environment state at test time | Version and save snapshots |
| Cleaning up an entire shared environment | Deletes another team's data | Clean up by owner/namespace |

## 15. Practice Exercise: Preparing an Environment for Integration Testing

A team needs to test the submission flow in an integration environment. Architecture includes:

- Web client and Submission API.
- PostgreSQL storing metadata.
- Object storage storing files.
- Message queue and worker updating statuses.
- Identity provider issuing sessions.
- Email sandbox sending receipts.

Test requirements:

1. An ACTIVE student submits a valid PDF.
2. The worker updates the status to SUBMITTED.
3. The assigned instructor can view the submission.
4. Others cannot view the submission.
5. Upload retry does not create duplicate submissions.

Initial information:

- API has build qa-14 deployed.
- Database was just restored from an old snapshot; migrations not yet confirmed.
- Worker version has not been checked.
- Object storage sandbox still has quota, but policies have not been verified.
- IdP has one shared admin account.
- Email sandbox is operational.
- Logs exist, but distributed tracing is not enabled.

### Questions

1. Which components are not READY?
2. What information must be added to the manifest?
3. Why is the shared admin account unsuitable?
4. What smoke checks are needed before running deep tests?
5. If the API returns 202 but the worker does not update the status, what should be investigated?
6. Can the environment be marked READY WITH LIMITATIONS?

### Guided Solution

**1. Not READY:** database migration unverified; worker version unknown; storage policy unverified; IdP only has a shared admin account; tracing disabled when async flow investigation is needed. API and email sandbox have initial info, yet still require health and endpoint verification.

**2. Additions to the manifest:** build/commit/digest of web, API, and worker; schema/migration version; database version/connection limit; queue version and topic; storage bucket/quota/policy reference; IdP tenant and role mapping; email sandbox quota; feature flags, upload limit, network timeout, locale/timezone; data fixtures, namespace, log/trace settings, and known limitations.

**3. Admin account unsuitable:** it does not represent a student or instructor; it can bypass permission errors, invalidating negative tests and creating credential-sharing risks. Role-specific fixtures with least privilege and separate sessions are needed.

**4. Smoke checks:** verify API/web/worker health, migration/schema, database reads, queue publish/consume, storage write/read fixture, IdP session issuance for test roles, email sandbox receiving messages, trace/log carrying correlation IDs, and cleanup.

**5. Investigating 202:** verify the queue received the event, worker has the right version and is healthy, consumer permissions, retry/DLQ, storage object exists, database schema and transaction errors, feature flags, traces/spans, and logs by correlation ID.

**6. Should not be READY yet.** Can be marked BLOCKED for integration tests requiring worker/database/storage/roles since mandatory conditions are unverified. Once those pass, if tracing is still missing while logs suffice for limited objectives, READY WITH LIMITATIONS may be considered with documented limits. For objectives investigating async behavior or retry bugs, missing tracing may mean the environment is not sufficiently ready.

## 16. Checklist for Describing and Preparing a Test Environment

### Software

- [ ] Application build, commit, and artifact digest identified?
- [ ] OS, runtime, browser/device, and platform versions recorded?
- [ ] Database, cache, queue, worker, and dependency versions/contracts clear?
- [ ] Test tools and drivers compatible?
- [ ] Migrations/schema properly applied?

### Configuration

- [ ] App config, runtime variables, and feature flags versioned?
- [ ] Endpoints, DNS, TLS, timeouts, retries, and network policies correct?
- [ ] Roles, permissions, tenants, and identity provider appropriate?
- [ ] Locale, timezone, clock, encoding, and data seeds clear?
- [ ] Secrets managed via a secure mechanism, not stored in source/reports?

### Resources

- [ ] CPU, RAM, storage, network, replicas, and quotas meet objectives?
- [ ] Load generator prevented from becoming a bottleneck?
- [ ] Resource contention and shared environments controlled?
- [ ] Physical vs. emulated devices distinguished?
- [ ] Recovery and cleanup plans in place?

### Readiness and Reproducibility

- [ ] Dependency health and smoke checks passing?
- [ ] Datasets, namespaces, and account/role fixtures ready?
- [ ] Logs, metrics, traces, and evidence collection operational?
- [ ] Environment manifest saved alongside the test run?
- [ ] Known differences compared to production recorded?
- [ ] Drift checked and changes audited?
- [ ] READY/BLOCKED/DEGRADED status determined?

**Key takeaway:** a test environment is the totality of software, configuration, resources, and dependent conditions forming the execution context. To keep results trustworthy and reproducible, identify artifacts, record versions/configs, control quotas and connectivity, prepare role/data fixtures, verify readiness, and save a manifest for every test run. When a test fails, use evidence to separate product defects from setup or environment issues; do not draw conclusions solely from a single error message or environment name.
