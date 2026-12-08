# Designing Environment Provisioning, Readiness Checks, and Teardown

In a validation testing strategy (**VALIDATION_TESTING_STRATEGY**), evidence quality depends heavily on the environment where tests run. A solid test suite can still produce misleading results if service versions are inconsistent, configuration differs from target, shared data is mutated, or dependencies are unready. Therefore, test environments must be managed as resources with an explicit lifecycle: **provisioning, configuration, readiness checks, usage, teardown, and cleanup verification**.

Designing the environment lifecycle helps teams reproduce test conditions, minimize conflicts between runs, detect configuration issues early, and avoid leaving test resources active longer than needed. This lesson covers defining environment needs, choosing provisioning models, automating via manageable configuration, verifying readiness prior to testing, isolating data and secrets, handling lifecycle errors, and tearing down resources safely.

## 1. Understanding the Test Environment Lifecycle

### 1.1. What Is a Test Environment?

A test environment is the set of resources and configuration required to execute a test suite under defined conditions. It may include:

- The application and services under test.
- Databases, caches, message brokers, and object storage.
- API gateways, DNS, networking, certificates, and access rules.
- External services or vendor sandboxes.
- Configuration, feature flags, environment variables, and secrets.
- Test data, accounts, and permissions.
- Observability tools such as logs, metrics, traces, and dashboards.
- Test runners or execution machines, browsers, and devices.

An environment is more than a URL. Two environments sharing an application URL pattern yet differing in database version, timeout settings, or feature flags can yield different test outcomes.

### 1.2. Lifecycle Stages

A basic lifecycle can be split into six stages:

1. **Provision:** create or reserve compute, networking, databases, services, and required resources.
2. **Configure:** apply versions, config variables, permissions, secrets, feature flags, and initial data.
3. **Readiness:** verify required components are operating and ready to serve the intended test types.
4. **Use:** run tests and collect results, logs, and version details.
5. **Teardown:** stop services, delete temporary resources, revoke credentials, and clean up data.
6. **Verify cleanup:** confirm resources have been deleted or restored to the specified state.

Do not equate successful provisioning with environment readiness. A container may be running while the application has not finished migrations; an endpoint may return HTTP 200 while a critical dependency remains unreachable.

### 1.3. Lifecycle States Must Be Clearly Represented

An environment should expose observable states, for example:

| State | Meaning | Next Action |
|---|---|---|
| REQUESTED | Provisioning request and scope details exist. | Validate request, check quotas. |
| PROVISIONING | Resources are being created. | Monitor progress and timeouts. |
| CONFIGURING | Applying versions, configuration, and initial data. | Verify configuration and permissions. |
| VERIFYING | Running readiness checks. | Proceed only when mandatory criteria pass. |
| READY | Environment meets conditions for the designated test group. | Grant access details to test runner. |
| IN_USE | A test run is actively using it. | Monitor health and lifespan. |
| TEARING_DOWN | Reclaiming resources. | Complete cleanup and revoke credentials. |
| CLEANED | Temporary resources cleaned and verified. | Save lifecycle report. |
| FAILED / QUARANTINED | Provisioning, readiness, or cleanup encountered an error needing action. | Investigate, quarantine, or reclaim per policy. |

States tell pipelines whether to run tests or halt. They also help distinguish product defects from environment failures. For example, if readiness fails because the database is unavailable, do not record the entire test suite as application functional failures.

## 2. Defining Needs Before Provisioning

### 2.1. Start from the Test Objective

Not every test suite needs a full production-like environment. Determine:

- Which components need to run for real?
- Which dependencies can be replaced by stubs, fakes, or sandboxes?
- How much production similarity is required?
- How many concurrent test runs are needed?
- How long does each environment need to live?
- Which data and accounts must be prepared?
- Which checks can run in parallel?
- Are there requirements for data residency, access control, or network isolation?

For instance, unit tests may only need a runtime and test doubles. Persistence integration tests need a compatible database. Checkout E2E tests may need UI, API, database, payment sandbox, and message broker. Provisioning the entire system for a unit test suite wastes resources and slows pipelines.

### 2.2. Select Environment Representativeness

An environment must represent the risks under test. It need not match production in every detail, yet important differences must be known and documented.

Dimensions to consider:

- Runtime, framework, database, and broker versions.
- Operating system, CPU architecture, and container settings.
- Network topology, DNS, TLS, and routing.
- Service account permissions and access policies.
- Capacity, resource limits, and autoscaling setup.
- Feature flags, timeouts, retries, and rate limits.
- Data, locale, timezone, and region settings.
- Backup, logging, metrics, and tracing mechanisms.

When testing a migration, database version and initial schema can dictate the outcome. When testing performance, CPU, memory, network, and data must be sufficiently representative. When testing permissions, identities and policies must match the boundaries being verified.

### 2.3. Choose Environment Model by Need

| Model | Characteristics | Suitable When | Limitations |
|---|---|---|---|
| Local | Runs on developer machines, often using local containers or services. | Rapid development, unit tests, and some integration tests. | Machine differences; hard to represent full distributed systems. |
| Shared test | Multiple people or pipelines share one environment. | Manual testing, shared integration, or high-cost environments. | Prone to data, config, and scheduling conflicts. |
| Dedicated persistent | Long-lived dedicated environment updated on schedule. | Long-term integration testing, exploratory testing, or staging. | High cost and risk of configuration drift. |
| Ephemeral | Provisioned exclusively for a branch, pull request, or test run, then reclaimed. | CI, isolated change verification, and parallel testing. | Requires strong automation; external dependencies may be hard to spin up fresh. |
| Provider sandbox | Uses vendor's test environment. | External integration checks without real transactions. | May limit data, load, stability, or features. |

Models can be combined. For example, services and databases are provisioned ephemerally while a vendor sandbox is shared using per-run accounts or namespaces.

## 3. Designing Reproducible Provisioning

### 3.1. Use Configuration as Code

Infrastructure as Code (IaC) describes resources and environment configuration via versioned files. This enables recreating environments from identical inputs, reviewing changes, and spotting differences between provisioning runs.

An environment definition should specify:

- Resource types and sizing.
- Image or artifact versions.
- Networking, subnets, DNS, and policies.
- Database, broker, and storage configuration.
- Service account permissions.
- Application parameters and feature flags.
- Ownership tags or labels.
- TTL and teardown policies.

Never put secrets directly into IaC files or repositories. Configuration should only reference a secret store or appropriate credential-issuing mechanism.

### 3.2. Tag Environments and Resources

Each ephemeral environment needs a unique identifier, such as by repository, branch, or pipeline run. Apply this identifier as labels on resources for traceability and teardown.

Example:

~~~text
project: checkout
environment: pr-4821
owner: ci-pipeline
commit: 8f31c2a
expiresAt: 2026-11-16T18:00:00+07:00
~~~

Labels answer who owns a resource, why it was created, and when it should be cleaned up. Never rely solely on random names without ownership metadata.

### 3.3. Pin Versions and Artifacts

Environments must deploy the exact artifacts under test. Record:

- Source commit or revision.
- Build ID.
- Image digest or artifact checksum.
- Schema and migration versions.
- Dependent service versions.
- Result-affecting configuration and feature flags.

Mutable tags like `latest` can cause two provisions of identical config to run different versions. Prefer immutable identifiers like digests or locked versions.

If a service updates while tests are running, outcomes may no longer represent a consistent version set. Pipelines must pin or record exact component versions.

### 3.4. Provision in Dependency Order

A typical deployment order:

1. Networking, DNS, policies, and secret access.
2. Databases, brokers, caches, and storage.
3. Migrations or schema initialization.
4. Background services and APIs.
5. Frontend or clients under test.
6. Test data, accounts, and feature flags.
7. Readiness checks.

Exact ordering depends on architecture. If an application boots before the database, readiness must wait for connectivity and completed migrations rather than merely checking that the process exists.

### 3.5. Handling Idempotent Provisioning and Partial Failures

Pipelines can be rerun after timeouts or canceled mid-flight. Provisioning workflows should be idempotent or able to detect already-created resources.

Principles:

- Provision resources keyed by run ID instead of creating duplicates on retry.
- Persist status per provisioning step.
- Enforce bounded timeouts and retries.
- When a step fails, identify which resources were created.
- Clean up partial resources within the same ownership scope.
- Never mark READY while any mandatory step remains incomplete.

For example, if the database succeeded yet application deployment failed, the pipeline must clean up the temporary database and network or transition the environment to FAILED for a cleanup worker to handle. Never leave orphaned resources when provisioning aborts mid-way.

## 4. Environment Configuration and Secret Management

### 4.1. Separate Configuration from Source Code

The same artifact can deploy across multiple environments with different settings. Separate parameters like endpoints, timeouts, retries, feature flags, and resource limits from source code, managing changes under review.

Configuration should define:

- Value or source of value.
- Applicable environment.
- Owner.
- Safe defaults.
- Valid bounds.
- Post-application verification method.

Avoid implicit configuration relying on the runner's host machine or undocumented environment variables.

### 4.2. Safe Secret Management

Credentials for databases, APIs, or sandboxes must be provisioned via a secret manager or proper identity mechanism. You should:

- Grant least privilege to test runners.
- Use short-lived credentials whenever possible.
- Separate secrets across local, CI, staging, and production.
- Never log secrets into logs, artifacts, screenshots, or test reports.
- Revoke credentials when the environment tears down.
- Never reuse real users' passwords or keys.

When an ephemeral environment is created, supply secrets only to the services or runners needing them. Never inject every secret into every container merely because they share an environment.

### 4.3. Isolating Data and Identities

Test data should come from reproducible fixtures or synthetic data. Each run needs a separate namespace, tenant, or accounts if tests may run in parallel.

If production-like data is required, use a copy whose sensitive data has been processed and approved. Never assume staging is safe for raw production data copies.

Define:

- Who owns the data.
- Which tests may read or modify it.
- When data is created and how it is cleaned up.
- Whether evidence must be retained post-test.
- Whether data is permitted to leave the environment.

### 4.4. Checking Configuration Drift

Configuration drift happens when an environment diverges from managed configuration—e.g., an operator manually tweaks a variable or updates a service without updating IaC.

To detect drift:

- Compare actual state against expected configuration.
- Log manual changes and the person executing them.
- Periodically reapply baseline configuration when permitted.
- Check versions and feature flags before running tests.
- Quarantine the environment if differences could skew results.

Never blindly overwrite important operational edits without understanding their impact. Identify owners and drift remediation workflows.

## 5. Readiness Checks Before Running Tests

### 5.1. Distinguishing Liveness and Readiness

These two concepts answer different questions:

- **Liveness:** is the process still alive and able to continue running?
- **Readiness:** is the component ready to receive the intended traffic or perform expected work?

A service may pass liveness yet fail readiness because it hasn't connected to the database, loaded configuration, or completed initialization. Pipelines should run tests depending on that service only once corresponding readiness criteria pass.

### 5.2. Readiness Must Reflect Test Objectives

Do not use one generic health endpoint for every test type. Each suite needs matching readiness criteria.

Examples:

| Test Type | Readiness Conditions to Consider |
|---|---|
| Unit test | Runtime, local dependencies, and fixtures are ready. |
| Database integration test | Database accepts connections, schema matches version, and account has required permissions. |
| Contract/API test | Service is at expected version, endpoints are reachable, and auth configuration is valid. |
| Message workflow | Broker is ready, topics/queues exist, consumers are registered and able to process. |
| UI/E2E test | Frontend and backend are ready, test accounts valid, initial data created. |
| Performance test | Environment has adequate capacity, background load controlled, and data at representative scale. |

A service returning 200 does not prove asynchronous flows are ready. For message workflows, check consumer registration or run a safe probe.

### 5.3. Checking Dependencies to Required Depth

Readiness can span multiple layers:

1. Process is running.
2. Internal endpoints are reachable.
3. Configuration is loaded and valid.
4. Mandatory dependencies are connectable.
5. Schemas or migrations are at expected versions.
6. Accounts and permissions work.
7. Initialization jobs are finished.
8. A safe business probe can execute.

Avoid making health checks overly heavy or causing side effects. Probes should read or act on cleanable test resources; never create real transactions or send external notifications.

### 5.4. Bounded Readiness Waiting

Avoid sleeping for a fixed duration and assuming the environment is ready. Instead:

- Poll readiness criteria at reasonable intervals.
- Enforce an overall timeout.
- Use backoff where appropriate.
- Log check attempts and failure reasons.
- Fail fast if an unrecoverable configuration error is detected.
- Retry only known transient errors.

General algorithm example:

~~~text
deadline = now + readiness_timeout

while now < deadline:
    result = check_required_dependencies()

    if result.ready:
        mark_environment_ready()
        continue_tests()

    if result.permanent_failure:
        mark_environment_failed()
        stop_pipeline()

    wait_with_bounded_backoff()

mark_environment_failed_due_to_timeout()
stop_pipeline()
~~~

Timeouts must reflect startup traits and system requirements. Never raise timeouts indefinitely to hide broken services or unreachable dependencies.

### 5.5. Recording Readiness Evidence

Whether readiness passes or fails, save evidence sufficient for investigation:

- Start and end timestamps.
- Service and artifact versions.
- Checked dependencies.
- Results of each probe.
- Verified relevant configuration.
- Timeouts, retries, and final error.
- Correlation ID or trace ID if available.

Readiness evidence separates tests skipped due to an unready environment from tests that ran and detected product defects.

## 6. Preparing Data and Verifying Isolation

### 6.1. Data Must Have Deterministic Initial State

Before running tests, baseline data must be prepared repeatably. Use:

- Versioned migrations and seed data.
- Schema-validated, bounded fixture APIs.
- Processed test data snapshots.
- Per-test-run object factories.
- Shared immutable datasets if strictly read-only.

Avoid relying on manually created data from previous runs. Tests need explicit knowledge of initial state rather than assuming suitable data lingers in the environment.

### 6.2. Isolation Between Test Runs

When tests run in parallel, data and resources can collide. Common measures:

- Namespaces per pipeline or test run.
- Dedicated accounts per worker.
- Dedicated databases/schemas or transaction rollbacks where suitable.
- Run-tagged queues and topics.
- Dedicated object storage prefixes.
- Distributed locks or concurrency caps for resources unsafe to share.

If two tests update the same account or order, outcomes can become order-dependent. Isolate them or design tests sharing no mutable state.

### 6.3. Verifying Consistency and Cleanability

After setup, verify data is in the expected state before starting tests. For asynchronous workflows, await state conditions rather than assuming seeds or messages processed immediately.

Record created data IDs for accurate cleanup. If a test aborts mid-way, cleanup must still execute via finalizers or TTL mechanisms.

### 6.4. Avoid Unnecessary Real Data

Real data may contain personal info, trade secrets, or financial records. Prefer synthetic or anonymized data. If realistic data copies are needed for performance or compatibility testing, enforce proper permissions, handling workflows, and access restrictions.

Never put sensitive data into pipeline screenshots, logs, or artifacts. Inspect backups, export files, and temp data as well, since they may persist after tests finish.

## 7. Managing Resources During Test Execution

### 7.1. Monitoring Status and Health

During test execution, monitor:

- Whether services remain ready.
- Whether CPU, memory, disk, and network hit limits.
- Database connection pools and active connections.
- Queue depth, consumer lag, and retries.
- Error rates, latencies, and timeouts.
- Storage and log disk usage.
- External dependency health.

If the environment loses readiness mid-test, log the timestamp and impact scope. Never lump environment failures into product defects without classification.

### 7.2. Resource Quotas and Contention Prevention

Shared or ephemeral environments can overload when multiple pipelines run concurrently. Define quotas for:

- CPU, memory, and replica counts.
- Database instances, connections, and storage.
- Queues, topics, and consumer counts.
- Test runners and browser sessions.
- API rate limits and sandbox accounts.
- Concurrent active environments.

If quota is exceeded, pipelines should wait or reject provisioning with clear messages, rather than spinning up an under-resourced environment that yields unreliable test results.

### 7.3. Handling Unstable Environments

When readiness or health degrades:

1. Log status and timestamp.
2. Identify affected tests.
3. Inspect dependencies, resources, and config changes.
4. Classify failure as environment, infrastructure, or product if evidence suffices.
5. Quarantine the environment if continuing risks producing false results.
6. Restore or re-provision per procedure.
7. Rerun affected tests once readiness is re-confirmed.

Do not auto-retry every failed test. If a failure is a consistent assertion error, retrying can mask a regression. Retries suit only identified transient errors and must be logged.

## 8. Safe and Complete Environment Teardown

### 8.1. Teardown Triggers

Environments should be torn down when:

- The test run completes.
- The pull request or branch closes.
- The TTL expires.
- The owner requests termination.
- Provisioning fails and cannot proceed.
- The environment is quarantined due to error or risk.
- Quota needs reclamation.

Policies must cover both success and failure paths. Canceled pipelines, disconnected runners, or timed-out processes must not leave resources alive indefinitely.

### 8.2. Teardown Order

A reference sequence:

1. Stop accepting new tests and mark the environment as tearing down.
2. Wait for or terminate test runners per policy.
3. Collect reports, logs, and artifacts to retain.
4. Revoke temporary tokens, credentials, and permissions.
5. Stop temporary jobs, workers, or services.
6. Delete temporary fixtures, databases, queues, storage, and networks in dependency order.
7. Delete compute and underlying resources.
8. Verify zero resources remain belonging to the environment.
9. Log cleanup report and final state.

Actual ordering must ensure required evidence is saved prior to deletion. For example, if logs are needed for debugging, export sanitized logs before deleting the environment.

### 8.3. Label- and Ownership-Based Teardown

Delete only resources carrying labels and proof belonging to the environment being reclaimed. Never use broad name-matching or project-wide deletion commands if multiple teams share the project.

A cleanup procedure should verify:

- Environment ID matches the request.
- Owner and `testRunId` match.
- Resources fall within the created allowlist.
- No shared resources are referenced.
- Caller has permissions scoped to delete properly.

If ownership cannot be determined, quarantine and escalate per process instead of guessing and deleting.

### 8.4. Revoking Credentials and Secrets

When an environment ends:

- Revoke short-lived tokens if still valid.
- Delete or disable temporary service accounts.
- Revoke run-specific certificates or credentials.
- Delete temporary secrets within permitted scope.
- Verify runners retain no credentials in workspaces or artifacts.
- Verify logs and reports contain no secrets.

Do not rely solely on token TTLs if environments might outlive expectations or tokens carry elevated privileges.

### 8.5. Verifying Cleanup

Successful cleanup requires evidence. Verify:

- Compute and containers are stopped/deleted.
- Temporary databases or schemas are deleted or reset per policy.
- Queues, topics, bucket prefixes, and fixtures are cleaned.
- Temporary networks, IPs, load balancers, or volumes are reclaimed.
- Temporary tokens and permissions are invalidated.
- Zero resources carry the environment ID label.
- Costs and quotas are released in management systems.

A teardown command returning exit code 0 does not guarantee all resources vanished. For critical or high-cost resources, query actual state post-cleanup.

### 8.6. Handling Cleanup Failures

If cleanup fails:

- Mark the environment CLEANUP_FAILED or QUARANTINED.
- Record remaining resources and exact errors.
- Schedule bounded retries or escalate to an accountable owner.
- Preserve owner labels, environment ID, and expiration timestamps.
- Revoke credentials first if safely possible.
- Alert when resources exceed lifespans or quotas.
- Never mark CLEANED until verified.

A periodic reaper can scan for expired-TTL resources, strictly relying on ownership labels and defined policies. Never delete unowned resources solely because they are old.

## 9. Automating Lifecycle in CI/CD

### 9.1. Integrating Provisioning and Readiness into Pipelines

A pipeline may include these stages:

~~~text
Validate request and quota
        |
Provision infrastructure
        |
Deploy pinned artifacts
        |
Apply configuration and secrets
        |
Initialize schema and test data
        |
Run readiness checks
        |
Execute test suites
        |
Collect evidence
        |
Teardown environment
        |
Verify cleanup
~~~

If provisioning or readiness fails, the pipeline must skip dependent suites and jump to cleanup. Never restrict teardown to run only when the entire pipeline succeeds.

### 9.2. Use Finalizers or Always-Run Cleanup

Pipeline designs need a final step executing even on test failure, timeout, or cancellation where supported. An independent cleanup job keyed by environment ID avoids depending on the original runner staying alive.

If cleanup runs in the same job, ensure cancellation signals do not bypass credential revocation and resource teardown. A periodic TTL and cleanup controller provides a safety net if runners vanish.

### 9.3. Classifying Pipeline Outcomes

Distinguish:

- Provisioning failure.
- Configuration failure.
- Readiness timeout.
- Test assertion failure.
- Environment instability.
- Test runner failure.
- Teardown failure.
- Cleanup verification failure.

Classification prevents teams from blaming the application when the environment was actually unready. It also helps track test infrastructure quality as part of the validation strategy.

### 9.4. Linking Evidence to Environment and Version

Every test report should link to:

- Environment ID.
- Commit/build/image digest.
- Critical configuration and feature flags.
- Database/schema version.
- Data or fixture version.
- Readiness timestamp.
- Suite outcomes and related logs.
- Teardown results.

Without this metadata, reproducing bugs becomes difficult because the team does not know which configuration tests ran against.

## 10. Example: Ephemeral Environment for Pull Request Testing

Suppose a pull request modifies the checkout API and order confirmation page. The pipeline needs to run integration tests and several E2E tests.

### 10.1. Provisioning

When the pipeline starts, the system generates an environment ID from the pull request and run number. IaC provisions:

- Dedicated namespace or network.
- Temporary database with matching schema.
- Checkout service and frontend from the commit's artifacts.
- Message broker or dedicated queue namespace.
- Test accounts and fixtures.
- Connection to payment sandbox using short-lived credentials.

Resources carry owner, commit, run ID, and TTL labels. Dependent service versions are pinned for reproducible outcomes.

### 10.2. Readiness Checks

Before running tests, the pipeline verifies:

- Database accepts connections and migrations finished.
- Checkout API reports ready.
- Frontend loads and points to the right API.
- Broker has required queues and consumers are ready.
- Sandbox credentials are valid.
- Fixtures and test accounts are reachable.
- Traces or logs can be queried by environment ID.

If the broker is unready, related E2E tests do not run. The pipeline logs a readiness failure and proceeds to cleanup.

### 10.3. Usage and Evidence Collection

Integration tests verify checkout persists data and emits events. E2E tests execute the ordering journey via UI. Results are tagged with commit, environment ID, and trace ID. Logs are sanitized to exclude tokens or personal data.

If tests detect a defect, the team uses the environment ID and pinned artifacts to reproduce before TTL expires, or recreates the environment from identical configuration.

### 10.4. Teardown and Verification

Post-test, the pipeline saves reports and required logs, revokes sandbox credentials, stops services, and deletes the database, broker namespace, network, and fixtures. Next, the cleanup verifier queries by environment ID to confirm zero temporary resources remain.

If database deletion fails, the environment transitions to CLEANUP_FAILED and enters a remediation queue. Dashboards display owner, leftover resources, and expiry timestamps so nothing is forgotten.

## 11. Measuring Environment Management Quality

Track the following metrics:

| Metric | Meaning |
|---|---|
| Time from REQUESTED to READY | Measures provisioning and initialization speed. |
| Readiness success rate | Reflects configuration and dependency stability. |
| Rate of environment-impacted tests | Separates product defects from test infrastructure errors. |
| Cleanup success rate | Measures thoroughness of resource reclamation. |
| Orphaned or TTL-expired resources | Indicates gaps in lifecycle management. |
| Average cost per test run | Aids optimizing sizing and lifespans. |
| Configuration drift rate | Indicates consistency between expected and actual config. |
| Environment failure investigation time | Reflects diagnostics and evidence quality. |
| Data collision count across test runs | Measures isolation effectiveness. |

Do not optimize provisioning time alone if it compromises representativeness or readiness. A fast environment missing required dependencies produces untrustworthy test outcomes.

## 12. Common Mistakes

- **Treating a running process as a ready environment:** services may not yet connect to dependencies or finish migrations.
- **Using unmanaged configuration:** environments drift easily and resist reproduction.
- **Using mutable artifact tags:** runs may test different versions unknowingly.
- **Sharing mutable data across tests:** creates collisions and flaky failures.
- **Cleaning up only on pipeline success:** leaves resources stranded when tests fail or runners cancel.
- **Deleting broadly by name or project:** risks impacting shared resources.
- **Failing to revoke credentials:** environment vanishes while access remains active.
- **Skipping post-teardown verification:** cleanup scripts exit clean while resources linger.
- **Retrying all failed tests:** masks deterministic product defects.
- **Increasing timeouts indefinitely:** hides unready or unreachable dependencies.
- **Omitting versions and configuration:** prevents reproducing and comparing results.
- **Omitting TTLs and owners:** ephemeral environments become orphaned resources.

## 13. Environment Lifecycle Specification Template and Checklists

### 13.1. Provisioning Request Template

~~~text
Environment ID:
Test objective:
Owner / team:
Commit / build / image digest:

Environment type:
Lifespan / TTL:
Concurrent test runs:

Components to provision:
- Application services:
- Database / schema:
- Broker / queue:
- Cache / storage:
- Network / DNS:
- External sandbox:

Configuration:
- Feature flags:
- Timeouts / retries:
- Locale / timezone:
- Resource limits:

Identities and permissions:
- Test runner identity:
- Service accounts:
- Secret references:
- Tenant / namespace:

Initial data:
Readiness conditions:
Timeouts and retries:
Observability:
Cleanup policy:
CLEANED verification criteria:
Risks or limitations:
~~~

### 13.2. Pre-Test Checklist

- [ ] Environment ID and owner assigned.
- [ ] Artifacts and dependency versions pinned.
- [ ] Configuration and feature flags match test objective.
- [ ] Secrets scoped properly and absent from logs.
- [ ] Required databases, brokers, storage, and services ready.
- [ ] Migrations and initial data finished.
- [ ] Test accounts and permissions working.
- [ ] Data and resources isolated per run.
- [ ] Readiness evidence saved.
- [ ] Timeouts, quotas, and stop criteria defined.

### 13.3. Post-Test Checklist

- [ ] Required reports and logs saved securely.
- [ ] Results linked to environment ID and artifacts.
- [ ] Test runners stopped.
- [ ] Temporary tokens and credentials revoked.
- [ ] Temporary fixtures and data cleaned up.
- [ ] Temporary compute, database, broker, storage, and network reclaimed.
- [ ] Cleanup verifier confirmed zero resources remain for the run.
- [ ] Cleanup failures logged and assigned to an owner.
- [ ] Environment transitioned to CLEANED or appropriate error state.
- [ ] Costs and residual resources tracked.

## Conclusion

Reliable test environments require end-to-end lifecycle management from provisioning through cleanup verification. Provisioning must be reproducible and bound to exact artifacts; configuration, secrets, and data must be isolated; readiness must verify dependencies needed for each suite; teardown must execute even on pipeline failure and include checks confirming resources are gone. When states, owners, versions, evidence, and TTLs are managed clearly, teams run stable tests, reproduce bugs faster, and curb costs from forgotten environments.
