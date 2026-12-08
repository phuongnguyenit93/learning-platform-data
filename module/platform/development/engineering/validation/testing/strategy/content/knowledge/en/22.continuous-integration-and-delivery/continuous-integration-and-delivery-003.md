# Running Broad Checks on Packaged and Deployed Artifacts

Within **VALIDATION_TESTING_STRATEGY**, testing against source code and testing against packaged, deployed products provide different types of evidence. A test suite running directly in a development environment can confirm logic or selected interactions, yet it does not prove that the release package was built correctly, deployment configuration works, services coordinate properly, or the system operates stably once installed.

**Running broad checks on packaged and deployed artifacts** is the practice of verifying a releasable build in a form closely matching how the product will be distributed and operated. Its scope may cover artifact integrity checks, installation and configuration, smoke tests, integration tests, E2E, data and migration checks, performance, security, resilience, and observability. Each check group answers a different question and must be chosen according to risk and product characteristics.

This lesson guides how to organize post-packaging and post-deployment checks in CI/CD, manage artifacts across environments, define check matrices, establish quality gates, handle failures and flaky tests, and use evidence to make promotion, rollback, or release decisions. The goal is to confirm the exact right product is deployed, in the expected configuration, with all required behaviors and quality attributes.

## 1. Why Test Packaged and Deployed Artifacts?

### 1.1. Passing Source Tests Does Not Guarantee a Passing Release Package

Between source code and a running product, many steps can introduce defects:

- Builds can omit resources, configuration files, or dependencies.
- Packaging can pull in the wrong library version or drop files.
- Container images can use an unsuitable base image, permissions, or entrypoint.
- Environment configuration can have wrong endpoints, secret references, or feature flags.
- Migrations can be incompatible with existing schemas.
- Service startup can fail due to dependency ordering.
- Gateways, DNS, TLS, routing, or service discovery can be misconfigured.
- Services can have incompatible contract versions.
- Behaviors may only surface when multiple instances run concurrently or under load.

Unit and component tests typically run under controlled conditions. They remain essential, but cannot replace verifying the packaged artifact and deployed system.

### 1.2. Artifact Checks and Deployment Checks Are Related Scopes

- **Post-packaging artifact checks:** confirm the release package has the right contents, version, dependencies, structure, and metadata.
- **Post-deployment checks:** confirm the artifact is installed or deployed properly, services start, connect, and perform expected behavior in the environment.
- **Post-promotion checks:** confirm the exact same artifact advances to the next environment with appropriate configuration and without unintended substitution.

For example, a container image may build cleanly and pass basic security scans. Once deployed, the service may still fail to connect to the database due to a wrong secret or network policy. Conversely, a health endpoint might return success while a core business API still fails to process orders correctly. Checks are therefore required across multiple layers.

### 1.3. Objectives of Broad Verification

A strong strategy answers:

- Does the artifact have the right version and full provenance?
- Is the package complete, intact, and produced through a trusted process?
- Do installation, startup, and configuration succeed?
- Do services connect properly to dependencies?
- Do key business journeys work in the deployed environment?
- Are data and migrations handled safely?
- Do quality attributes like performance, security, and resilience meet targets?
- Can the system be observed, detect errors, and recover?
- Is there sufficient evidence to promote or release?

Not every build needs to run every long-running test. Scope should be tiered: fast checks for every artifact, integration and journey checks for appropriate environments, and deep risk-based checks before release milestones.

## 2. Distinguishing Check Stages in CI/CD

### 2.1. From Source Code to Artifact

A high-level pipeline:

~~~mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Build and unit/component tests]
    B --> C[Package artifact]
    C --> D[Artifact and dependency checks]
    D --> E[Deploy test environment]
    E --> F[Smoke and deployment checks]
    F --> G[Integration and API tests]
    G --> H[E2E and business checks]
    H --> I[Risk-based non-functional checks]
    I --> J{Quality gates passed?}
    J -- No --> K[Investigate, fix, or halt promotion]
    J -- Yes --> L[Promote same artifact]
    L --> M[Post-deployment verification]
    M --> N[Monitor and decide next steps]
~~~

Exact sequencing depends on technology and runtime. Cheap, fast checks should run early; checks requiring infrastructure or multiple services can run once the artifact is built and deployed to an appropriate environment.

### 2.2. Pre-Packaging Checks

Source-level checks remain the foundation:

- Compilation and static analysis.
- Unit, component, and contract tests.
- Dependency, license, and configuration checks.
- Change reviews and risk-based test coverage.

The goal is to catch bugs early before spending the cost to build and deploy artifacts. However, results here do not verify the final package contents or how the product behaves once deployed.

### 2.3. Immediate Post-Packaging Checks

After building, verify:

- Artifact name, version, and identifier.
- Manifest, metadata, and file structure.
- Packaged dependencies and actual resolved versions.
- Checksums or signatures if required by process.
- SBOM and build provenance details.
- Default configuration files and required assets.
- Absence of secrets, dev files, or unauthorized data.
- Ability to fetch, unpack, or launch the artifact in a test environment.

For containers, inspect image metadata, entrypoint, runtime user, packages, layers, and default configs. For desktop or mobile apps, verify packages, signatures, manifests, permissions, and bundled assets. For libraries, verify package structure, versioning, dependencies, and consumption from a repository.

### 2.4. Post-Deployment Checks

Once the artifact is deployed, verify:

- Deployment completed and runs the right version.
- Instances or pods are ready per criteria.
- Environment configuration and secret references are valid.
- Health and readiness checks reflect true status.
- Connections to databases, caches, queues, and dependent services.
- APIs or UIs are reachable via real routing paths.
- Logging, metrics, and tracing are operational.
- Smoke tests and primary journeys pass.
- No migrations or background jobs are stuck.

Health checks are only partial evidence. A service may return `200 OK` on a health endpoint while critical functionality fails. Distinguish liveness, readiness, and business verification.

## 3. Managing Artifacts Across the Pipeline

### 3.1. Build Once, Promote the Same Artifact

A core principle is building an artifact from a defined code revision and promoting that exact artifact across environments. Avoid rebuilding from the same commit per environment if the build process could yield differing contents.

Benefits:

- Reduces risk of staging and production running different artifacts.
- Simplifies tracing test results back to commits and builds.
- Enables checksum or digest verification end-to-end.
- Eases investigation when a release causes issues.
- Supports rolling back to a known artifact.

Environment configuration should be managed separately through secure mechanisms. Do not bake environment-specific secrets or data into a shared artifact when they can be injected via a secret manager or deployment config.

### 3.2. Identification and Traceability

Each artifact should have a unique identifier, such as:

- Commit SHA or revision.
- Build ID.
- Version or release candidate identifier.
- Container image digest.
- Package checksum.
- Build timestamp.
- Tooling and dependency versions.
- Build process metadata.

Mutable tags like `latest` are insufficient to pinpoint an artifact because they can point to different contents over time. For containers, immutable digests are far more accurate than mutable tags.

### 3.3. Integrity and Provenance Checks

Depending on the release process, verify:

- Does the checksum match the stored artifact?
- Is the signature valid and tied to a trusted identity?
- Was the artifact built by an approved pipeline?
- Does build provenance link back to the source revision?
- Were dependencies fetched from authorized sources?
- Is an SBOM generated and stored alongside the release?

Checksums detect content tampering; signatures and provenance establish origin and authenticity. They do not replace functional testing, but serve as crucial evidence that the exact product tested is the one released.

### 3.4. Checking Dependencies and Packaged Contents

An artifact may contain different dependencies than the team assumes. Check:

- Actual packaged library and runtime versions.
- Transitive dependencies.
- Outdated components or known vulnerabilities.
- Licenses and distribution terms.
- Unnecessary or unauthorized packages.
- Configuration files, sample certificates, or accidentally bundled secrets.
- Assets and migration scripts needed for deployment.

Results must bind to the artifact digest or package version. If an artifact is modified after scanning, re-run applicable checks against the new contents.

## 4. Verifying Installation, Startup, and Configuration

### 4.1. Installation or Deployment Checks

For packaged products, verify the installation or deployment process in the target environment:

- Package is pulled from the right repository.
- Version and checksum match.
- Installation or rollout completes.
- File permissions, user, and directory settings are appropriate.
- Configuration loads from the intended source.
- Secret references resolve successfully.
- Services start in the required dependency order.
- Upgrades from previous versions are supported.
- Uninstallation or rollback does not corrupt data unexpectedly.

A deployment can be marked complete by an orchestrator even while the application is not ready to serve traffic. Check actual service status and critical behaviors.

### 4.2. Liveness, Readiness, and Startup Checks

Three common concepts:

- **Liveness:** whether the process is still alive; if it fails repeatedly, the platform may restart the container or instance.
- **Readiness:** whether the service is ready to receive traffic; if not, traffic should avoid that instance.
- **Startup probe/check:** grants the application initial startup time before subsequent checks take effect.

Do not put every external dependency into a liveness check. If a payment service is temporarily unavailable, repeatedly restarting a service that can still handle other capabilities can worsen the outage. Readiness should reflect the ability to serve the requests the service is expected to handle.

### 4.3. Environment-Specific Configuration Checks

Compare configuration parameters that affect behavior:

- Service endpoints and URLs.
- Database connections and pools.
- Timeouts, retries, and circuit breakers.
- Cache TTLs and memory limits.
- Queues, topics, and consumer groups.
- Feature flags.
- Locale, timezone, and formatting.
- Logging, tracing, and sampling rates.
- TLS, certificates, and authentication policies.
- Resource requests/limits and autoscaling.

Never print secret values into logs or reports. You can verify secret source, secret version, or resolution status without exposing contents.

### 4.4. Migration and Data Compatibility Checks

When deploying a new version, verify:

- Migrations run cleanly and are observable.
- New schemas remain compatible with the application during transition.
- Existing data retains its meaning.
- Migrations handle expected data volumes.
- Application rollback does not leave the schema incompatible.
- Data backfill jobs neither double-process nor skip records.
- Backups, checkpoints, or recovery options are in place.

During rolling or blue-green deployments, two application versions may coexist simultaneously. Designing schemas with backward and forward compatibility (expand-and-contract) lowers risk while old and new versions access data concurrently.

## 5. Running Post-Deployment Smoke Tests

### 5.1. Goals of Smoke Testing

A smoke test is a short, fast-running check suite verifying that a deployed system can perform foundational functions. It answers the question: "Is this deployment healthy enough for deeper testing or live traffic?"

Smoke tests typically cover:

- Key pages or APIs are reachable.
- Authentication or session creation works.
- A critical read operation.
- A safe business write operation using test data.
- Connectivity to essential dependencies.
- Verification of the running version.
- Confirmation that logs or traces are emitted.

Smoke tests need not cover every branch. A small, representative set targeting critical blockers is more valuable than a slow, unfocused suite.

### 5.2. Distinguishing Health Checks and Smoke Tests

| Check | What It Confirms | Limitations |
|---|---|---|
| Liveness | Process is still running | Does not prove ability to serve business logic |
| Readiness | Instance is ready to receive traffic per configured criteria | Does not prove all journeys work |
| Smoke test | Selected core functions work after deployment | Does not cover full business logic or load |
| E2E suite | Cross-component journeys under selected scenarios | Can be slow and still bounded by test data/env |

These checks complement each other and should not be used interchangeably.

### 5.3. Designing Safe Smoke Tests

Prefer operations that are:

- Read-only whenever possible.
- Executed with test accounts or test tenants.
- Using identifiable and cleanable data.
- Never sending notifications to real users.
- Never generating real financial transactions without explicit approval.
- Bounded by clear timeouts and termination conditions.
- Tagged with correlation IDs for investigation.

If write operations must be verified, design dedicated smoke test data and verify side effects. Never use a test transaction that could pollute real reports or production data.

### 5.4. Example Smoke Test for an Order Service

1. Call the version info endpoint and verify the expected build ID.
2. Check service readiness.
3. Read a test product catalog.
4. Create an order with a test account if the environment permits.
5. Verify the order persists in the expected state.
6. Verify logs or traces contain the correlation ID.
7. Clean up test data or mark it for scheduled cleanup.

If order creation is disallowed in that environment, substitute an approved read-only action or synthetic scenario.

## 6. Running Integration, API, and Contract Tests

### 6.1. Verifying Component Boundaries

After deployment, test real connections:

- Service-to-service authentication.
- API gateway and routing.
- Databases, caches, and message brokers.
- Internal and external services.
- Webhooks and callbacks.
- Schemas and contract versions.
- Timeouts, retries, and error handling.

Unit test results do not verify DNS, TLS, certificates, network policies, or secrets in the deployed environment. Checks must occur at the true boundaries.

### 6.2. Running Contract Checks on Deployed Artifacts

Contract tests or provider verification can run against the actual running instance. This catches mismatches between contracts tested earlier in the pipeline and the artifact's actual serialization or runtime configuration.

Record:

- Provider and consumer versions.
- Contract version.
- Endpoints or services checked.
- Verified schemas and error states.
- Which components were mocked/stubbed.
- Results and artifact digest.

### 6.3. Testing Asynchronous Flows and Events

For event-driven systems, verify:

- Events are emitted with the right schema and identifiers.
- Brokers accept and retain events per configuration.
- Consumers process events and persist accurate state.
- Duplicate events do not trigger duplicate side effects.
- Late or out-of-order events are handled per contract.
- Retries and dead-letter queues function properly.
- End-to-end traceability from request to event to processing outcome.

An API can return success as soon as an event is enqueued, before business processing completes. Tests must distinguish accepted, queued, processed, and completed states according to the contract.

## 7. Running System and E2E Tests on Deployments

### 7.1. Selecting Representative Journeys

Prioritize journeys such as:

- Login and session management.
- Searching or reading critical data.
- Creating, updating, and completing transactions.
- Payment, cancellation, or refunds in a safe environment.
- Approval workflows or authorization checks.
- Flows involving asynchronous processing.
- Journeys spanning multiple services or external systems.

Each journey needs preconditions, test data, execution steps, final state assertions, and evidence sources. Do not only assert UI success messages; verify business state at the authoritative source.

### 7.2. Distinguishing Mocked E2E from Real-Integration E2E

A journey can run through the real application while substituting external providers with mocks. That remains useful for verifying internal logic, provided reports explicitly state the simulation boundaries.

For critical integrations, supplement with contract tests, sandbox tests, or approved checks against real endpoints. Never extrapolate mocked results as proof of real integration.

### 7.3. Change-Scoped Regression Testing

It is not always necessary to run every E2E test after every commit. Select based on:

- Changed components and services.
- Dependent journeys.
- Defect history.
- Impact on data and permissions.
- Release risk level.
- Cost and runtime.

Changing a shared library may require expanding checks across multiple journeys. A low-risk content update may only need a smaller subset.

## 8. Non-Functional Checks on Deployed Artifacts

### 8.1. Performance and Scalability

Test against operational targets:

- Response times at appropriate percentiles.
- Throughput.
- Error and timeout rates.
- CPU, RAM, I/O, connections, and queue depth.
- Autoscaling behavior.
- Warm-up times and caching.
- Performance with representative data volumes.
- Steady load, peak load, and stress tests as needed.

Results are only meaningful when infrastructure, data, load profiles, and configuration are recorded. Never mock dependencies with significant latency costs if the goal is measuring real integration performance.

### 8.2. Security and Secure Configuration

Within approved scope, verify:

- Do artifacts and images contain vulnerable dependencies?
- Are default configurations secure?
- Are endpoints, TLS, and certificates valid?
- Do service accounts follow least privilege?
- Are secrets exposed in images, logs, or artifacts?
- Do authentication and authorization work properly?
- Are security headers and network policies appropriate?
- Are audit events logged as required?

Never run penetration tests or destructive operations against unauthorized environments. Security checks must adhere to organizational scope and procedures.

### 8.3. Resilience and Fault Tolerance

Test scenarios such as:

- Stopping an instance.
- Temporary database or broker unavailability.
- Dependent service timeouts.
- Network drops and reconnections.
- Queue backlog growth.
- Node or zone failure if supported by the architecture.
- Retries, circuit breakers, and fallbacks.
- Recovery after restarts or redeployments.

Observe recovery time, final data integrity, and side effects. A system that recovers yet creates duplicate transactions or loses events is still broken.

### 8.4. Accessibility and Platform Compatibility

For web/mobile UIs, test against the deployed artifact:

- Keyboard navigation journeys.
- Focus management and accessible names.
- Screen readers across the supported matrix.
- Zoom, reflow, and contrast.
- Browser and device compatibility.
- Multimedia content and error messages.

A deployed build can behave differently from dev due to minification, asset pipelines, CSP, routing, or CDN configuration. Therefore, test the actual deployment at the real URLs users visit.

## 9. Establishing Quality Gates and Promotion Decisions

### 9.1. What Is a Quality Gate?

A quality gate is a condition deciding whether a pipeline can proceed, promote, or release. Gates must be grounded in risk and agreed criteria rather than a single aggregate score.

Example gates:

- Verified artifact digest and valid provenance.
- No critical vulnerabilities exceeding policy thresholds.
- Deployment and readiness succeed.
- Mandatory smoke tests pass.
- Critical contract tests pass.
- Core business journeys pass.
- Migrations complete with consistent data.
- Performance remains within defined thresholds.
- No unresolved blocking defects or unapproved exceptions remain.

### 9.2. Classifying Outcomes

| Status | Meaning | Action |
|---|---|---|
| Pass | Meets criteria within the executed scope | Can proceed if other gates pass |
| Fail | Evidence of criteria violation | Halt the relevant gate, investigate, and fix |
| Blocked | Cannot run due to environment, permissions, or dependencies | Restore conditions or escalate per process |
| Skipped | Not executed by design or condition | Document reason and evidence gap |
| Flaky / inconclusive | Unstable results or insufficient basis | Investigate; do not automatically treat as pass |
| Accepted risk | Known risk accepted by authorized owner | Document rationale, mitigations, and review terms |

Never flip blocked or skipped statuses to pass simply to turn a pipeline green. A gate may be waived in specific cases, but only with authorized approval and a formal record.

### 9.3. Stage-Specific Gates

Multiple gates can be structured:

- **Artifact gate:** integrity, provenance, dependencies, and package contents.
- **Deployment gate:** rollout, readiness, configuration, and connectivity.
- **Functional gate:** smoke, API, contract, and key E2E checks.
- **Non-functional gate:** risk-based performance, security, resilience, and accessibility.
- **Release gate:** aggregated evidence, open defects, and accepted risks.

Early gates stop faulty artifacts from advancing further; deep gates confirm behavior in realistic environments.

### 9.4. Promotion Decisions

Before promoting, confirm:

- The exact right artifact digest is selected.
- Test results belong to that exact artifact or identified version.
- Target configuration has been reviewed.
- Migrations and data compatibility have been assessed.
- Mandatory gates passed or hold approved exceptions.
- Remaining risks have owners and monitoring plans.
- Rollback or recovery plans are clear.

Never promote merely because a pipeline finished if critical checks were skipped or blocked.

## 10. Deployment Strategies and Post-Release Verification

### 10.1. Rolling Deployment

When updating instances incrementally, old and new versions may coexist. Check:

- Are both versions compatible with schemas and messages?
- Does the load balancer route traffic only to ready instances?
- Are sessions and caches shared correctly?
- Do migrations support the transition phase?
- Are partial rollout errors detected and halted?

### 10.2. Blue-Green Deployment

Blue-green uses two deployment environments, shifting traffic from the old environment to the new one after verification.

Check:

- Does the green environment hold the right artifact and configuration?
- Do smoke and E2E tests target the actual green endpoint?
- Are data and migrations compatible with both environments?
- Can traffic shifting be executed and reversed safely?
- Post-switch, are routing and served version verified?

### 10.3. Canary Release

Canary exposes a new build to a slice of traffic or user cohort before scaling up. Monitor:

- Error and timeout rates.
- Latency and throughput.
- Key business metrics.
- Transaction success rate.
- Crashes, restarts, and resource usage.
- Differences between canary and baseline cohorts, if available.

Define stop thresholds and automated or manual actions before deploying. Monitoring only technical metrics while ignoring business metrics can let a pricing bug slip through undetected.

### 10.4. Post-Deployment Verification

After rollout:

- Confirm the exact version or digest serving traffic.
- Run safe smoke tests.
- Inspect logs, metrics, traces, and alerts.
- Observe errors and latency over a defined observation window.
- Check migration status and background jobs.
- Verify critical journeys.
- Compare against baselines or operational thresholds.

Post-deployment results must link to the release ID and deployment timestamp.

### 10.5. Rollback and Recovery

If gates or monitoring detect an issue, determine:

- Can the application be rolled back?
- Are schemas and data compatible with the previous version?
- Have side effects occurred requiring reconciliation?
- Must consumers, schedulers, or traffic be paused?
- Who holds authority to trigger a rollback?
- Which checks must run after rollback?

Rolling back code does not automatically undo data mutations or external transactions. For breaking migrations or committed transactions, a forward fix, compensation, or dedicated recovery procedure may be required.

## 11. Managing Failures, Flaky Tests, and Execution Time

### 11.1. Classifying Failure Causes

When a post-deployment check fails, identify the cause category:

- Wrong or incomplete artifact contents.
- Application defect.
- Wrong configuration or secret.
- Infrastructure or network unavailability.
- Invalid data or precondition state.
- External dependency failure.
- Broken test script or assertion.
- Environment- or load-induced timeout.
- Unstable flaky test.

Do not rush to alter assertions or retry the pipeline before understanding the root cause. Re-runs can trigger extra side effects or mask genuine defects.

### 11.2. Handling Flaky Tests

For unstable tests:

1. Record the run, environment, artifact, and data.
2. Compare prior pass/fail history.
3. Identify timing, ordering, shared state, or concurrency dependencies.
4. Inspect logs and traces.
5. Reproduce in a controlled environment.
6. Fix the root cause or isolate the test from relevant gates while resolving.
7. Track failure frequency and recurrence conditions.

Retries can help classify transient errors, but avoid infinite retries or treating a pass after retry as sufficient proof. Reports must preserve initial failure history.

### 11.3. Managing Pipeline Duration

Broad checks can lengthen pipelines. Optimize by:

- Running fast checks on every change.
- Running deeper suites by component, risk, or release candidate.
- Parallelizing independent suites.
- Using ephemeral environments where appropriate.
- Safely reusing artifacts and dependency caches.
- Using change-scoped test selection.
- Caching results to skip redundant runs when conditions are unchanged.

Never strip out high-risk checks just to hit a pipeline time target. Tier checks and define which gates are mandatory at each milestone.

## 12. Evidence, Reporting, and Traceability

### 12.1. Information to Store per Run

- Release candidate, build ID, and artifact digest.
- Commit and build source.
- Environment, region, and timestamp.
- Service versions and relevant configuration.
- Test suites, test versions, and datasets.
- Outcomes per gate.
- Logs, reports, traces, videos, or required artifacts.
- Failures, blocked/skipped statuses, and exceptions.
- Approvers and promotion decisions.

Evidence must be protected per policy. Never store secrets, tokens, or personal data in uncontrolled reports.

### 12.2. Linking Artifacts to Results

A useful traceability chain:

~~~text
Source revision
    -> Build ID
        -> Artifact digest
            -> Deployment ID / environment
                -> Test run IDs
                    -> Results and evidence
                        -> Promotion / release decision
~~~

If test results cannot be tied to a specific artifact, the team struggles to prove the released build was the one tested.

### 12.3. Reporting Results with Clear Limitations

A report should state:

- Which artifact was tested.
- Environment and configuration.
- Which check groups ran.
- Which groups did not run or were blocked.
- Key results and defects.
- Differences from production.
- Remaining risks.
- Next decision and accountable owner.

Example:

> The release candidate with the recorded digest was deployed to staging. Artifact integrity, migration checks, readiness, smoke, contract, and core E2E journeys all passed. The load test suite ran at staging's target load, though the infrastructure has fewer nodes than production; thus results do not prove maximum capacity of the production cluster. Payment integration used a sandbox, so production settlement remains unverified. These limitations are documented in the release record alongside approved post-deployment operational checks.

## 13. Comprehensive Example: Order Service Release Pipeline

Suppose the product consists of Web, Order API, Inventory, Payment, a database, and a message broker.

### 13.1. Check Steps

| Stage | Checks | Evidence |
|---|---|---|
| Build | Compile, unit, static analysis | Build report and test report |
| Package | Image digest, SBOM, scan, package contents | Metadata, checksum, and findings |
| Deploy integration | Rollout, readiness, config, and connectivity | Deployment status, health, and logs |
| Smoke | Read catalog, create safe test order | Response, order ID, and state |
| Integration | Order–Inventory–Payment and events | Traces, event IDs, and records |
| E2E | Place order, sandbox payment, receive confirmation | Journey and final state |
| Non-functional | Load, timeout, and retry checks per risk | Metrics and fault test report |
| Promotion | Gates, digest, and remaining risks | Release decision record |
| Post-deploy | Version, synthetic checks, and monitoring | Release ID, metrics, and alerts |

### 13.2. Illustrative Gate Conditions

- Artifact digest is verified and matches the approved build source.
- No unresolved critical vulnerabilities per policy.
- Migrations complete and test data is consistent.
- Readiness and smoke tests pass.
- No contract or E2E failures blocking core journeys.
- Mandatory load tests stay within agreed thresholds.
- Blocked or skipped failures have documented reasons and owners.
- Appropriate rollback or recovery plan is in place.

Exact thresholds must stem from operational requirements and product risk rather than adopting this example as a default standard.

### 13.3. Post-Check Decisions

If all mandatory gates pass, the artifact may be considered for promotion per process. If smoke fails due to configuration, halt promotion and fix the config or artifact per process. If E2E uncovers duplicate order creation, investigate idempotency and data before proceeding. If staging load does not represent production, gather supplemental evidence or explicitly record the risk for authorized acceptance.

## 14. Common Pitfalls

1. **Testing only source code:** overlooks packaging, dependencies, and final configuration.
2. **Rebuilding per environment:** risks different environments running different artifacts.
3. **Using tags instead of immutable identifiers:** makes it hard to pinpoint which image or package was tested.
4. **Relying solely on health endpoints:** a service can be alive while business functionality is broken.
5. **Overly broad smoke tests:** turns smoke into a slow E2E suite unsuitable as a fast gate.
6. **Smoke tests with uncontrolled side effects:** generates real transactions or notifications.
7. **Ignoring migrations and compatibility:** application deploys cleanly while data or older versions break.
8. **Treating sandbox as production provider:** over-extrapolates test results beyond actual scope.
9. **Not checking real configuration:** misses wrong secrets, timeouts, routing, or feature flags.
10. **Running only functional tests:** neglects performance, security, resilience, and observability.
11. **Retrying to mask flaky tests:** turns the pipeline green without fixing root causes.
12. **Omission of skipped tests:** reports create a false impression of full scope verification.
13. **Not linking results to artifacts:** cannot prove the released build was the one verified.
14. **Rolling back without reviewing data:** older code may be incompatible with schema changes or committed side effects.

## 15. Checklist for Running Broad Checks on Packaged and Deployed Artifacts

- [ ] Verification goals and risks for the artifact or release are defined.
- [ ] Artifact carries a version, build ID, and immutable digest.
- [ ] Build origin, checksum/signature, provenance, and SBOM are checked per policy.
- [ ] Dependencies, package contents, and secrets are reviewed.
- [ ] The exact same artifact is promoted across environments.
- [ ] Configuration, secret references, endpoints, and feature flags are verified.
- [ ] Installation, startup, liveness, and readiness meet criteria.
- [ ] Migrations and data compatibility are tested.
- [ ] Smoke tests are short, safe, and use identifiable data.
- [ ] Contract and integration tests confirm critical boundaries.
- [ ] E2E verifies priority business journeys on the deployed build.
- [ ] Non-functional checks are selected by risk and operational goals.
- [ ] Mocked components, sandboxes, and environment limitations are explicitly documented.
- [ ] Quality gates distinguish pass, fail, blocked, skipped, flaky, and accepted risk.
- [ ] Failures are investigated across artifact, configuration, data, and environment.
- [ ] Evidence links to commit, artifact digest, deployment, and release.
- [ ] Promotion has an accountable owner and remaining risks are logged.
- [ ] Post-deployment verification and monitoring are executed.
- [ ] Rollback or recovery plans account for code, schemas, and side effects.

Running broad checks on packaged and deployed artifacts verifies the release in a form and under conditions close to how it will be used. When artifacts are traced end-to-end, checks are tiered by risk, and results are paired with evidence and explicit limitations, teams gain a solid foundation for promotion, release, and post-deployment incident response.
