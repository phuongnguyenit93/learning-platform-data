# From source code to a version actually serving users

An application that has finished being coded and runs on a developer's machine is not yet a service ready to serve users. To turn source code into a stably operating version, a team needs to create an identifiable release package, put that package into the right environment, supply compatible configuration and data, shift traffic to the new version, and then verify actual behavior after release.

That is the application deployment lifecycle. In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, learners explore this entire process: from artifacts, configuration, and target environments to health checks, traffic orchestration, and post-release verification; while also learning how to choose rollout strategies, handle data changes, automate CI/CD, and revert safely when failures occur.

## 1. Distinguishing source code, artifact, deployment, and release

Four concepts often appear together yet describe different parts of the work:

| Concept | Meaning | Example |
|---|---|---|
| Source code | Files and resources maintained by the development team | Ordering API code, build configuration, tests |
| Artifact | Packaged output from a build that can be deployed | JAR file, frontend bundle, container image |
| Deployment | Putting an artifact along with required configuration into a target environment | Running image version 2.4.1 on the production cluster |
| Release | Allowing users or a group of users to access new functionality | Turning on the new payment feature for 10% of traffic |

A deployment does not necessarily change the experience for all users. For example, a team can deploy new code to production while keeping a feature flag off. Once technical checks pass, the team turns the feature on for a small group. Separating deployment from release helps control the timing and exposure scope of functionality.

## 2. Creating traceable and reusable artifacts

A pipeline typically begins by checking out source code from version control, installing version-locked dependencies, compiling or packaging, and running tests. The result is an artifact stored in a repository such as a package registry or container registry.

An artifact should have a clear identity. Depending on the technology, that identity may include:

- Application name and release version.
- Commit ID or build ID that produced the artifact.
- Build timestamp and build tool version.
- Test results, vulnerability scan results, and artifact provenance metadata.
- A hash or digest to pinpoint the exact packaged content.

For container images, a tag like **checkout:2.4.1** helps humans recognize the version, while a digest identifies the specific image content. Tags can be reassigned if the registry allows it; digests are content-addressed, making them better suited when verifying the exact image running.

An essential principle is **build once, deploy to multiple environments**. The exact same artifact tested in staging should be promoted to production. If each environment rebuilds from source code, outputs may differ due to changing dependencies, build tools, or repository state. During an incident, figuring out exactly which package was tested and which is running also becomes harder.

Artifacts must be stored in repositories with access controls and appropriate retention policies. The pipeline must verify that the artifact was uploaded successfully before proceeding to deployment; it should not continue merely because the build command exited with a success code.

## 3. Delivering configuration and secrets to the right environment

An artifact contains the program, but the program's behavior also depends on the runtime environment. A service may use different databases in development, testing, and production; backend service addresses, resource limits, and observability policies may also differ.

Typically, environment-specific configuration is supplied when the application runs, such as via environment variables, mounted configuration files, ConfigMaps, or a configuration management system. Passwords, tokens, and encryption keys must be fetched from a secret manager or equivalent secret management mechanism. Never embed secrets in source code, artifacts, images, logs, or command-line arguments that might be logged.

Illustrative configuration example:

~~~yaml
service:
  name: checkout
  port: 8080

database:
  host: DB_HOST_FROM_ENV
  name: checkout

logging:
  level: INFO
~~~

The value **DB_HOST_FROM_ENV** is a placeholder for an environment variable name or a value supplied by the deployment platform. Connection passwords should be referenced from the secrets store via the platform's mechanism rather than placed directly in regular configuration files.

Before starting a new version, the system should validate required configuration, formatting, access permissions, and connectivity to critical dependencies. Early validation catches missing environment variables or misconfigured secret permissions before the version receives live traffic.

Not every behavioral change requires a new deployment. Feature flags can enable or disable functionality while the same artifact continues running. However, flags also need owners, review deadlines, and safe default rules; unmanaged stale flags make system configuration increasingly hard to understand.

## 4. Deploying to the target environment

The target environment is where the artifact executes and connects to required services. Depending on architecture, that environment can be physical servers, virtual machines, a container platform, a Kubernetes cluster, or managed cloud services.

A deployment typically needs to perform the following steps:

1. Authenticate access to the environment and fetch the corresponding configuration.
2. Pull the exact artifact by the selected version or digest.
3. Prepare runtime resources, networking, volumes, and service identity.
4. Start new instances or replace old instances according to the rollout strategy.
5. Wait for the application to start and confirm its ready state.
6. Shift traffic only after verification conditions pass.

Deployments must be repeatable. If the same artifact and configuration set are redeployed under equivalent conditions, the process should yield a predictable desired state. Manual, undocumented steps or reliance on operator memory increase the risk of environments drifting apart.

## 5. Choosing an appropriate rollout strategy

Rollout is how the running version is replaced with the new version. The right strategy depends on disruption tolerance, instance count, resource capacity, user session handling, and the risk level of the change.

| Strategy | How it works | Advantages | Considerations |
|---|---|---|---|
| Recreate | Stop the old version, then start the new version | Simple, easy to understand | May cause downtime during replacement |
| Rolling update | Replace groups of instances incrementally while keeping part of the old version serving during update | Reduces need for parallel environments | Two versions may coexist; requires API and data compatibility |
| Blue-Green | Maintain two environments; deploy and test the new version in the idle environment, then switch traffic | Fast switchover, clear rollback path | Resource intensive; shared data and user sessions require careful handling |
| Canary | Shift a small percentage of traffic to the new version, evaluate, then gradually increase | Limits blast radius and gathers real signals | Requires percentage-based routing and reliable metrics |

### Rolling update

Suppose a service has four instances. Rather than stopping all four at once, the orchestrator can create one new instance, wait for it to become ready, and then terminate one old instance. The process repeats until the entire group runs the new version.

During the transition, old and new versions may handle requests concurrently. Therefore, changes to internal protocols, data structures, or message formats must remain compatible throughout the transition window. If the new version cannot read data written by the old version, the rollout can fail even if individual instances start cleanly.

### Blue-Green

Blue is the environment serving users; Green is the environment prepared for the new version. After Green passes checks, the router shifts traffic to Green. If errors are detected, traffic can be shifted back to Blue provided Blue remains operational and data has not been modified incompatibly.

Shifting traffic can be fast, but that does not mean everything reverts instantaneously. Actions already written to a database, emails sent, or calls to a payment system have external effects outside the application environment. Idempotent design, reconciliation, and dedicated data handling are required.

### Canary

Canary begins with a small percentage, such as 5% of traffic, going to the new version. The system compares error rates, latency, and business metrics between the canary group and the stable group. If metrics stay within acceptable thresholds, the share can rise to 25%, 50%, and then 100%. If thresholds are breached, the pipeline stops increasing traffic and shifts back to the stable version.

Canary is only effective when the traffic sample is representative enough and metrics reflect actual user experience. A small share consisting only of simple requests can miss bugs occurring in complex business flows.

## 6. Managing database and shared data changes

Application deployments often accompany schema changes or changes in how data is interpreted. This is one reason rollback is harder than simply swapping the image back.

Suppose a new version needs to add a **delivery_note** column to the orders table. If the new version immediately requires that column to exist and the old version cannot handle the new data, a rolling rollout can create a state where the two versions cannot operate together.

One way to reduce risk is the **expand – migrate – contract** pattern:

1. **Expand:** add new structures in a backward-compatible way, such as adding a nullable column or new table while the old version continues working.
2. **Migrate:** update existing data in batches, with rate limiting and progress monitoring.
3. **Switch application:** deploy code capable of reading old and new data, then gradually switch to writing or reading the new structure.
4. **Contract:** remove old columns, tables, or compatibility paths only after confirming no running version still depends on them.

Migrations must be managed as part of the release. Teams should evaluate execution duration, table locks, storage overhead, rerunnability, idempotency, and recovery if a migration stops partway. For large tables, batched backfills may be needed instead of updating everything in one long transaction.

Not every migration can be rolled back with a reverse command. Once data has been deleted or transformed destructively, safe options may be a forward fix, restoring from a verified backup, or running a reconciliation job. Backups hold operational value only when the team knows the recovery time and has tested restoration.

## 7. Automating the workflow with CI/CD

CI (Continuous Integration) automatically integrates and verifies source code changes. CD (Continuous Delivery or Continuous Deployment, depending on organizational setup) automates preparing and moving artifacts through environments. Pipelines ensure steps run consistently, produce logs, and remain traceable.

A typical deployment pipeline might look like:

~~~yaml
pipeline:
  validate:
    - checkout_source
    - install_locked_dependencies
    - lint_and_unit_tests

  build:
    - build_artifact
    - calculate_digest
    - publish_artifact

  verify:
    - dependency_and_image_scan
    - deploy_to_staging
    - integration_and_smoke_tests

  production:
    - verify_approval_or_release_policy
    - deploy_canary
    - evaluate_health_and_business_metrics
    - increase_traffic_or_rollback
~~~

This is a logical illustration, not runnable syntax across every CI/CD platform. Step names and declaration formats depend on the platform an organization uses.

A good pipeline clearly defines success criteria for each step. For example, the publish step succeeds only when the registry returns a retrievable artifact; the deploy step succeeds only when the workload is created properly; the smoke test succeeds only when critical flows return expected outcomes.

Information about the commit, artifact digest, configuration, environment, approver, and rollout outcome should be stored with the release record. During an investigation, the team can answer which version is running, which change produced it, and which verification gates it passed.

Automation does not eliminate the need for judgment. For high-impact changes, organizations may require approvals, deployment windows, or regional rollouts. Approvals should be tied to concrete information such as blast radius, test results, and the recovery plan.

## 8. Health checks before and during service

A running process is not necessarily ready to accept requests. Health checks provide signals for orchestrators and monitoring systems to decide whether an instance can serve traffic or needs remediation.

Three common probe types in container orchestration platforms:

| Check type | Question to answer | Typical action tied to result |
|---|---|---|
| Startup probe | Has the application finished starting up? | Gives slow-starting applications time before other probes apply |
| Readiness probe | Can the instance currently accept traffic? | Adds or removes the instance from the serving endpoint pool |
| Liveness probe | Is the process still in a state where it can continue operating? | Restarts the container after consecutive failures per policy |

Readiness and liveness serve different purposes. If readiness fails, the instance typically stops receiving traffic without necessarily restarting. If liveness fails, the platform may restart the container. Using liveness to check a temporarily disrupted downstream service can cause multiple instances to restart repeatedly, amplifying an outage.

Health check endpoints should reflect the state required for operational decisions. An overly shallow check may report healthy while the core business flow is broken; an overly deep check depending on every external service may mark instances unhealthy when a non-essential component fails. Teams must clearly determine which dependencies truly dictate serviceability.

## 9. Traffic orchestration and protecting users

Once the new version is ready, the router or load balancer determines which instances receive requests. During rollout, the system can add only ready endpoints to the pool, split traffic by percentage, route by user cohort, or gradually drain old instances.

When removing an instance from the pool, in-flight requests must be given time to complete (connection draining or graceful shutdown). Terminating the process immediately can cause errors mid-request even when the new version is healthy.

Several factors to consider during traffic orchestration:

- **User sessions:** if an application stores sessions in instance memory, shifting requests to another instance can lose state. Storing sessions in a shared store or designing stateless services makes rollouts more flexible.
- **Long-lived connections:** WebSockets, streaming, and persistent TCP connections require dedicated transition policies; changing traffic weights does not automatically migrate open connections.
- **Load limits:** a new version may consume more CPU, memory, or database connections. Shifting traffic too rapidly can overload both the application and its dependencies.
- **Zoning:** deploying by availability zone or cluster helps limit blast radius and isolate region-specific bugs.
- **Compatibility:** while two versions run concurrently, shared APIs, messages, and data must remain compatible across the transition period.

## 10. Post-release verification

A technically completed deployment only indicates that the platform executed the requested steps. Teams still need to verify whether the new version delivers the expected behavior.

A verification process typically combines:

1. **Smoke tests:** quick checks of essential paths such as login, data reads, and sample order creation.
2. **Synthetic checks:** simulated requests sent from outside to confirm the system is reachable over real paths.
3. **Metrics:** monitoring error rates, latency, throughput, CPU, memory, connection counts, and queue depths.
4. **Logs and traces:** spotting new errors, timeouts, abnormal retries, and where time is spent in a request.
5. **Business metrics:** monitoring payment success rates, created orders, or completed tasks.

Signals should be compared against pre-release baselines and broken down per version when possible. System-wide aggregate metrics can hide bugs occurring only on the new version or for a specific user segment.

Teams should define rollout stop thresholds beforehand. For example, if the canary error rate exceeds an agreed threshold over a sustained window, the pipeline halts traffic expansion and triggers recovery. Thresholds must account for baseline traffic and normal variance to avoid overreacting to a small sample.

Do not rely on a single signal. Rising CPU can be normal under higher load; rising latency accompanied by rising error rates and retry counts is a much stronger warning sign. Combining metrics, logs, traces, and business metrics helps identify actual impact.

## 11. Rollback and handling failed deployments

Rollback means returning the system to a known-stable release state. Depending on the root cause, recovery may involve shifting traffic back to the old version, redeploying the previous artifact, restoring configuration, disabling a feature flag, or applying a forward fix.

Before deploying, identify:

- Which artifact and configuration represent the latest stable version.
- What conditions will halt the rollout or trigger a rollback.
- Who or what system is authorized to execute recovery actions.
- What data changes occurred and whether they are compatible with the old version.
- How to verify the system has returned to a stable serving state.

For bugs confined to application code where data remains compatible, shifting traffic back to the old version is often the fastest option. If a migration dropped a column that the old version requires, reverting the image can worsen the outage. Therefore, rollback capability must be designed alongside migrations and rollouts.

Some bugs are better suited to a forward fix. For instance, if the new version has a minor bug but the schema was already expanded compatibly, the team can fix the bug and release a subsequent version rather than reversing a migration. Decisions should weigh impact severity, recovery time, data integrity, and traffic control capability.

After recovery, the team must re-verify readiness, smoke tests, metrics, and business metrics. At the same time, record the artifact, configuration, timestamps, triggering signals, and actions taken to support root cause analysis and process improvement.

## 12. End-to-end example: releasing a new version of the ordering service

Suppose a team develops version 2.4.1 of the **checkout** service. This version adds a delivery note field and improves payment confirmation.

**Step 1 – Build:** CI checks out the reviewed commit, installs dependencies from the lockfile, runs unit tests, and builds the container image. The image is tagged with the version, its digest is computed, and it is pushed to the registry. The pipeline records the commit ID alongside test results.

**Step 2 – Environment preparation:** the pipeline fetches staging configuration, database credentials, and payment service configuration from their respective management stores. The application validates required configuration before starting.

**Step 3 – Schema expansion:** a migration adds the delivery note column compatibly with the old version. Backfilling existing records runs in batches with progress monitoring.

**Step 4 – Canary deployment:** a small portion of instances runs image 2.4.1. Readiness allows instances to receive traffic only after starting and passing required checks. The router sends 5% of eligible traffic to the canary group.

**Step 5 – Evaluation:** the pipeline runs smoke tests for order creation and payment flows. The team monitors HTTP errors, latency, payment gateway timeouts, and payment success rate. If metrics meet thresholds, traffic percentage increases gradually.

**Step 6 – Completion:** once all traffic shifts to the new version and the system stabilizes, the team continues monitoring. Only when no old versions remain using the old schema does the team consider the contract step to drop earlier compatibility structures.

If the canary detects a spike in payment failure rates, the pipeline stops increasing traffic and routes requests back to the stable version. Because the schema was expanded compatibly, the old version can keep operating. The team investigates the defect, fixes the code, and re-releases after verification.

This example illustrates that deployment is a chain of interrelated decisions. The right artifact with wrong configuration can prevent startup; a healthy app with an incompatible migration can break rollout; a successful rollout without monitoring business metrics can still expose bugs to users.

## 13. Checklist for a release

Before deploying, a team can review the following questions:

- [ ] The artifact has a defined version or digest, is retrievable, and traces back to a source commit.
- [ ] Tests, dependency checks, and mandatory quality gates have passed.
- [ ] Environment configuration and secrets are validated with appropriate access permissions.
- [ ] Migration plans are compatible with coexisting versions and include a data recovery option.
- [ ] The rollout strategy matches availability requirements, resource capacity, and risk level.
- [ ] Readiness, liveness, and startup checks reflect the true states to verify.
- [ ] The pipeline includes smoke tests, rollout stop thresholds, and a way to shift traffic back to a stable state.
- [ ] Metrics, logs, traces, and business metrics are observable throughout the process.
- [ ] An owner, runbook, and escalation contacts are assigned for incident handling.
- [ ] Post-release checks verify the actual running version and expected user behavior.

A reliable release concludes when the team confirms three things: the right artifact is running in the right environment, traffic has shifted as planned, and the system continues meeting both technical and business requirements. CI/CD makes the process repeatable; rollout strategies and health checks limit change risk; post-release observability and recovery plans enable the team to respond in a controlled manner when reality diverges from expectations.
