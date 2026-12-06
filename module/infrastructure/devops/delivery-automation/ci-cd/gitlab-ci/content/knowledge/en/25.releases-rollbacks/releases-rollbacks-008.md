# Verifying System State After a Rollback

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. When a release causes errors, a rollback restores the application to a previously stable version. However, a successful redeploy of the old version does not prove the system has recovered. The application may not yet be ready for traffic, some replicas may still be running the faulty version, background workers may be down, or the database may have changed incompatibly.

This lesson guides you through verifying a system after a rollback by checking the actual running version, testing health and readiness, running smoke tests, monitoring metrics/logs/traces, and validating supporting components. It also covers recording results in GitLab CI/CD and handling situations where rollback finishes but the system remains unhealthy.

After this lesson, learners will be able to:

- Distinguish between a successful rollback job and a recovered system.
- Confirm which artifact, commit, or image digest is actually running.
- Check readiness, health endpoints, and the state of all replicas.
- Run smoke tests on critical business flows after a rollback.
- Compare error rate, latency, throughput, and saturation against baselines.
- Inspect databases, migrations, queues, and background workers.
- Define an observation window and rollback completion criteria.
- Build a CI/CD job that both rolls back and verifies under the same environment lock.
- Store evidence, communicate status, and decide on next steps.

## 1. A Successful Rollback Does Not Mean the System Has Recovered

A rollback typically restores the application to a version that previously ran. However, a production system consists of many cooperating components: application instances, databases, caches, queues, workers, gateways, DNS, and external services. Swapping back a binary or container image addresses only part of the system state.

For example, a rollback job may successfully deploy JAR version `2.4.1`, yet:

- One replica still runs a container of the faulty version `2.5.0`.
- Readiness probes fail, leaving the service without enough healthy endpoints.
- The database already ran a migration that broke compatibility with `2.4.1`.
- Background workers still run the new image or are processing messages produced by the new version.
- Caches hold data or structures incompatible with the old version.
- Error rates drop but remain above baseline, or queue lag continues to grow.

Therefore, separate two outcomes:

| Outcome | Question to Answer |
| --- | --- |
| Deployment rollback | Did GitLab and the deployment platform place the old release into the environment? |
| Recovery verification | Are the application and its dependencies operating stably and meeting operational criteria? |

A green pipeline only confirms that the commands in the job exited cleanly according to success conditions. It does not prove every business flow or every replica has recovered.

## 2. Post-Rollback Verification Workflow

A verification workflow can be organized into the following steps:

1. **Confirm rollback target:** record the release/commit/image digest to revert to and the reason for selecting it.
2. **Check deployment record:** verify GitLab recorded a new rollback deployment for the right environment.
3. **Compare runtime version:** query the version endpoint or inspect the image digest on each replica.
4. **Check health and readiness:** verify processes, dependencies, and traffic-serving endpoints are ready.
5. **Run smoke tests:** verify minimal critical business flows from a user perspective.
6. **Check dependencies:** validate databases, caches, queues, workers, and external services.
7. **Observe metrics and logs:** compare against pre-incident baselines over a defined window.
8. **Conclude and store evidence:** record pass/fail, running version, test results, and the verifier.

```mermaid
flowchart TD
    A[Selected rollback release] --> B[Redeploy stable version]
    B --> C{Deployment record valid?}
    C -->|No| X[Investigate deploy or halt workflow]
    C -->|Yes| D[Compare version and digest]
    D --> E[Health and readiness]
    E --> F[Business smoke tests]
    F --> G[Database, queues, workers]
    G --> H[Observe metrics/logs/traces]
    H --> I{Recovery criteria met?}
    I -->|Yes| J[Record recovery]
    I -->|No| K[Keep incident open, investigate, choose next step]
```

Do not skip verification simply because the deploy command returned exit code `0`. If a critical step cannot be checked, record it explicitly as unverified instead of marking the system recovered.

## 3. Confirming the Exact Running Release

Before testing functionality, confirm the system is actually running the expected version. Do not rely solely on mutable tags like `latest` or the release name shown in the pipeline.

For Java applications, expose a version endpoint or metadata containing:

- Application version.
- Commit SHA used for the build.
- Build ID or pipeline ID.
- Artifact checksum or container image digest.
- Build timestamp and release metadata.

Example response from a `/version` endpoint:

```json
{
  "version": "2.4.1",
  "commit": "8f13a7d9c4...",
  "buildId": "pipeline-4821",
  "imageDigest": "sha256:4a8d..."
}
```

The values above are illustrative. Real endpoints must not expose sensitive information such as secrets, tokens, internal paths, or security configurations.

With Kubernetes, in addition to hitting the version endpoint through a load balancer, inspect the image digest and rollout status of each workload/pod. A service may route across many replicas; one successful request does not guarantee every replica is running the same version.

For directly deployed JARs/WARs, compare the checksum of the deployed file against the checksum in the release manifest or artifact metadata. For traceability, record the commit SHA and digest in deployment records or release logs.

## 4. Checking the Deployment Record in GitLab

GitLab keeps deployment history per environment. When rolling back a deployment to a specific commit via the Environments UI, GitLab creates a new deployment with its own job ID pointing to the reverted commit. This new deployment is an event in history and does not erase the history of the faulty deployment.

Inspection steps:

1. Open **Operate/Deployments > Environments** (menu label may vary by UI version).
2. Select the environment being recovered, such as `production`.
3. Open the latest deployment and confirm its status is succeeded.
4. Compare the recorded commit SHA or release against the rollback target.
5. Check the deployment job and completion timestamp.
6. Open the associated pipeline to inspect verification jobs and evidence artifacts.

GitLab rollbacks only run deployment jobs. If the original workflow had earlier jobs that generated artifacts, Terraform plans, or data required before deploying, those generation steps may need to be re-run, or the artifacts must be retained long enough and clearly retrievable. Do not assume the UI rollback automatically runs the entire original pipeline.

A deployment record is GitLab's record that a deployment occurred. It is not proof that the application is healthy; runtime and actual behavior still need verification.

## 5. Checking Health and Readiness

Probes typically serve distinct purposes:

| Check | Question | Example |
| --- | --- | --- |
| Liveness/health | Is the process still alive or hung? | Internal endpoint confirming the event loop or process responds. |
| Readiness | Is the instance eligible to receive traffic? | Checks required dependencies, database connections, or initialization state. |
| Startup | Has the application finished its startup phase? | Allows slow-starting apps to boot without being killed by liveness probes. |

Endpoint names and semantics depend on the platform. For example, a Spring Boot application can use `/actuator/health/liveness` and `/actuator/health/readiness` when Actuator is configured accordingly. Do not use an endpoint that only checks whether the process is alive to conclude that all dependencies are ready.

After rollback, verify:

- All replicas have reached the ready state.
- No pods/containers are restarting repeatedly or in a crash loop.
- Load balancers/service discovery route traffic only to healthy instances.
- The number of ready replicas meets the minimum threshold.
- No instances are running an unintended mix of old and new versions.
- Required dependencies are reachable and respond within timeouts.

If deployed across multiple regions or availability zones, check each region individually. A global endpoint may respond successfully even while one region remains unhealthy.

## 6. Running Smoke Tests After Rollback

Smoke tests verify core flows from a user or client perspective. The suite should be small, reliable, and fast to support quick recovery decisions.

Example checks:

- Main pages or APIs return expected HTTP status codes.
- A test user can log in.
- Reading a key record or resource succeeds.
- Creating a test transaction or safe write operation works in a test context.
- A critical end-to-end business flow completes.
- Dependent endpoints such as search, upload, or sandbox payment respond normally.

Example shell script:

```bash
#!/usr/bin/env bash
set -euo pipefail

base_url="${PRODUCTION_URL:?PRODUCTION_URL is required}"
expected_version="${EXPECTED_RELEASE:?EXPECTED_RELEASE is required}"

curl --fail --silent --show-error "$base_url/health/ready"
actual_version="$(curl --fail --silent --show-error "$base_url/version" | jq -r '.version')"

if [ "$actual_version" != "$expected_version" ]; then
  echo "Unexpected version: expected=$expected_version actual=$actual_version" >&2
  exit 1
fi

./ci/smoke-test-critical-flows.sh "$base_url"
```

The script assumes `jq` is installed, the version endpoint returns JSON, and the smoke test suite is implemented separately. Substitute URLs, expected versions, and test flows for your application. Avoid creating real transactions or sending notifications to real users during smoke tests; use safe test data and test accounts.

Passing smoke tests are a good signal, but do not replace observing metrics over time. Some bugs only surface under real traffic load, large datasets, or scheduled background cycles.

## 7. Checking Metrics After Rollback

Metrics show whether the system has recovered to an acceptable operating level. Compare against pre-incident baselines and service SLO/alert thresholds.

| Metric Group | What to Observe | Signs Requiring Investigation |
| --- | --- | --- |
| Availability | Request success rate, uptime, health checks. | 5xx or timeouts remain elevated. |
| Latency | p50, p95, p99, and dependency response times. | Latency stays high even though error rate dropped. |
| Traffic | Request rate, sessions, throughput. | Traffic drops abnormally or a region receives no requests. |
| Saturation | CPU, memory, thread pools, connection pools. | Resources hit limits, throttling, or OOMs. |
| Database | Connections, query latency, locks, replication lag. | Pool exhaustion, slow queries, or rising replica lag. |
| Queue/worker | Queue depth, consumer lag, retries, dead-letter queues. | Message backlog grows or workers stop consuming. |

Do not check only a single data point right after deploying. Choose an observation window suited to the service's operating cycle, such as 5–15 minutes for initial smoke metrics and longer if batches, scheduled jobs, or hourly traffic swings apply. The exact duration must be based on SLOs, traffic patterns, and risk level.

A rollback may lower error rates immediately while latency or queue lag takes longer to normalize. Explicitly record which metrics have met thresholds and which are still under observation.

## 8. Reading Logs, Traces, and Alerts

Metrics show what is happening; logs and traces help identify why. After a rollback, look for evidence that the old version is actually serving traffic and that errors linked to the new version have subsided.

Check:

- Do application logs show startup, dependency, or configuration errors?
- Are new exceptions appearing after the rollback?
- Do traces show increased wait times in databases, caches, or external services?
- Have alerts tied to the original incident resolved or are they still firing?
- Are there new alerts triggered by the rollback, such as schema mismatches or consumer incompatibilities?
- Do logs across replicas report the same version/build identifier?

Use correlation IDs or trace IDs to follow a request from the gateway through services to the database/queue. Avoid searching only for a single generic error string, which can miss failing subsets of requests.

Do not silence alerts just to turn dashboards green. Resolve alerts only after triggering conditions clear or an owner records the appropriate state.

## 9. Verifying Databases and Migrations

Rolling back an application does not automatically reverse database schemas or written data. This is one of the highest risks when reverting to an older version.

Before concluding recovery, check:

- Is the old version compatible with the current schema?
- Did the recently run migration alter or drop columns, indexes, or constraints needed by the old version?
- Can transformed data still be read by the old version?
- Are there half-finished transactions or writes requiring reconciliation?
- Have replication lag, locks, and connection pools returned to normal levels?
- Are data backfill tasks still running and causing unusual load?

Prefer backwards-compatible migration strategies: add new structures first, deploy code that works with both old and new schemas, migrate data, and remove old structures only in a later release after no version depends on them.

If a destructive migration has already been applied, redeploying the old binary may not be enough. A forward-fix, recovery migration, or database restore from backup/PITR following a dedicated process may be required. These operations carry data-loss risk and must be coordinated by data owners; never automatically run a destructive restore merely because an application rollback failed.

## 10. Checking Caches, Queues, and Background Workers

An application may serve primary requests while asynchronous components continue failing. After rollback, verify:

- Workers run a version compatible with the application servers.
- Consumers have reconnected to the broker and are processing new messages.
- Queue depth and consumer lag are not continuing to climb.
- Dead-letter queues are not growing abnormally.
- Retries are not creating duplicate operations or duplicate transactions.
- Caches are invalidated or preserved consistently with the old version's schema.
- Scheduled jobs do not run twice concurrently or execute new-version logic.
- Sessions/tokens issued by the new version are still handled safely by the old version, if required by the system.

If message schemas changed, check whether consumers can read messages produced by the new version before rolling consumers back. You may need to keep consumers compatible with both formats or drain backlog messages before completing the rollback.

## 11. Verifying Across Multiple Replicas and Deployment Regions

Testing through a load balancer observes only part of the system. If the application runs multiple replicas, verify that all replicas have received the old release.

Kubernetes example:

```bash
kubectl rollout status deployment/app -n production --timeout=180s
kubectl get pods -n production -l app=app -o wide
kubectl get deployment app -n production -o jsonpath='{.spec.template.spec.containers[*].image}'
```

These commands verify the rollout and declared image. To verify the actual running digest, inspect the container's `imageID` in pod status and compare it with the expected digest. Identical tag names do not guarantee identical image content if the registry allows tag overwrites.

For multi-region deployments, inspect each region/cluster and traffic routing state. Do not return full traffic to a region until it passes readiness checks and required dependency validations.

## 12. Defining Recovery Criteria and Observation Windows

Before rolling back, the team should define which criteria allow closing the incident. Deciding only after deploying risks concluding too early or waiting indefinitely without clear targets.

A reference set of criteria:

| Criterion | Example Pass Condition |
| --- | --- |
| Version | All traffic-serving replicas run the selected release. |
| Readiness | Ready instance ratio meets operational threshold. |
| Smoke tests | All critical business flows pass. |
| Error rate | 5xx and timeouts return below alert thresholds. |
| Latency | p95/p99 return within SLO or defined baseline. |
| Dependencies | Databases, caches, queues, and workers operate normally. |
| Alerts | Critical incident alerts are resolved or have clear remediation plans. |
| Observation | Criteria remain stable over the specified duration. |

Exact numeric thresholds must come from service SLOs and characteristics rather than a single generic value for all systems. If current traffic is low, a smoke test may not represent normal load; check synthetic checks or data from active load windows as well.

## 13. Organizing Rollback and Verification in GitLab CI/CD

To automate verification, you can place both the rollback and critical checks in the same job. This holds the `resource_group` lock across the entire rollback and verification window, preventing another deployment from slipping between the two steps.

Example:

```yaml
stages:
  - recovery

rollback_and_verify_production:
  stage: recovery
  image: registry.example/ci/recovery-tools:1.0
  resource_group: production
  environment:
    name: production
  when: manual
  allow_failure: false
  interruptible: false
  timeout: 20m
  script:
    - ./ci/rollback.sh "$ROLLBACK_RELEASE_ID"
    - ./ci/wait-for-ready.sh "$PRODUCTION_URL/health/ready"
    - ./ci/assert-version.sh "$PRODUCTION_URL/version" "$EXPECTED_RELEASE"
    - ./ci/smoke-test-critical-flows.sh "$PRODUCTION_URL"
    - ./ci/check-recovery-metrics.sh --window 10m
```

The example uses an illustrative internal tooling image; the real image must include the deployment CLI used by `rollback.sh`, plus `bash`, `curl`, and `jq` if required by the scripts. Recovery scripts must be implemented, and `ROLLBACK_RELEASE_ID`, `EXPECTED_RELEASE`, and `PRODUCTION_URL` must come from trusted sources. The production job is a blocking manual gate; configure a protected environment to restrict who can run it. `resource_group: production` holds the lock throughout the script, and `interruptible: false` prevents GitLab from cancelling the job mid-flight via auto-cancel.

Scripts must return a non-zero exit code when critical criteria fail. Do not let `check-recovery-metrics.sh` always exit `0` just to keep the pipeline green; distinguish mandatory pass conditions from warnings to monitor.

If rollback and verification are split into two separate jobs, each can declare the same `resource_group`, but the lock is released between jobs. Another deployment could run in that gap. For workflows requiring continuity, use one orchestration job that holds the lock end-to-end or a deployment-layer locking mechanism.

## 14. Notes on Using the Rollback Button in GitLab Environments

GitLab provides a **Rollback environment** action from deployment history. When rolling back to a specific deployment, GitLab creates a new deployment pointing to the selected commit and runs the corresponding deployment job. Keep in mind:

- Rollback relies on the deployment process defined in the deployment job's `script`.
- GitLab runs deployment jobs; earlier jobs that created artifacts or plans may not re-run automatically.
- If deployment depends on expired artifacts or missing build outputs, regenerate them or fetch products from a registry before rolling back.
- If **Prevent outdated deployment jobs** is enabled, the rollback button to older deployments may be hidden or disabled. GitLab enables **Allow job retries for rollback deployments** by default to allow retrying old deployment jobs for rollbacks. If a project disables that option, reverting to a previous version requires creating a new pipeline on the old commit. Sensitive projects may disable rollback retries to tighten permissions, so check project policies before acting.
- Deployment history records the rollback event as a new deployment, preserving traceability of who ran it and which commit was deployed.

The UI rollback action does not automatically run all application smoke tests or database verifications. Attach verification to the deployment job, a separate recovery pipeline, or a post-rollback runbook.

## 15. When Rollback Finishes but Verification Fails

If the rollback job succeeds yet one or more recovery criteria fail, keep the incident open and handle it in order:

1. Determine whether the failure lies in deployment, runtime, database, queues, or traffic routing.
2. Check the version/digest on every replica to rule out partial deployment states.
3. Hold or reduce traffic if the system is unsafe to serve users.
4. Check schema/data compatibility and irreversible side effects.
5. Collect logs, traces, metrics, and deployment IDs to identify root cause.
6. Choose the next action: complete the rollback, forward-fix, fail over, or restore data via an approved procedure.
7. Re-run the full verification suite after making changes—do not repeat only the steps that previously passed.

Do not roll back repeatedly across multiple versions without diagnosing the cause. Every production change can introduce additional side effects and complicate data reconciliation.

## 16. Recording Evidence and Communicating Recovery

Verification results should be stored where the team can trace them alongside the incident and deployment. You can store a summary artifact or attach it to the incident record.

Information to include:

- Environment and new deployment ID after rollback.
- Release/version, commit SHA, and actual image digest.
- Rollback start and end timestamps.
- Health/readiness results and count of healthy replicas.
- Smoke tests executed and results for each flow.
- Metrics compared, baseline, and observation window.
- Database migration, queue, and background worker status.
- Remaining open alerts, residual risks, and monitoring owner.
- Operator and person confirming recovery.

Example Markdown summary:

```markdown
## Rollback verification
- Environment: production
- Restored release: 2.4.1
- Commit: 8f13a7d9c4...
- Image digest: sha256:4a8d...
- Deployment ID: 91342
- Readiness: PASS (12/12 replicas)
- Smoke tests: PASS (5/5 critical flows)
- Error rate: within SLO during 10-minute observation
- Database/queue: checked; no growing lag
- Remaining risks: none identified / list outstanding items
- Verified by: on-call engineer
```

Mark `recovered` or `resolved` only when mandatory criteria pass and the responsible owner confirms. If any metric lacks sufficient data, record `monitoring` or the corresponding state in your incident workflow.

## 17. Common Errors and Handling

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Rollback job is green but app still fails | Only checked the deploy command, not runtime state. | Verify version, readiness, smoke tests, and metrics. |
| Version endpoint returns old version yet some requests fail | Replicas out of sync or error is in a dependency. | Inspect each replica, routing, database, and workers. |
| Health endpoint is green but users see errors | Endpoint checks only the process, not business flows. | Add readiness checks and client-perspective smoke tests. |
| Smoke tests pass but errors appear minutes later | Issues tied to load, queues, or background tasks. | Observe metrics over a sufficient window and check workers. |
| Old app incompatible with database | Migration altered schema or data incompatibly. | Forward-fix, run a recovery migration, or restore per data procedures. |
| Some pods still run the new image | Rollout incomplete or old replicas were not replaced. | Check image digest and rollout status across all pods. |
| GitLab has no artifact to roll back to | Artifact expired or build job did not re-run. | Use a registry for immutable releases or regenerate required artifacts. |
| Verification job does not run on UI rollback | GitLab runs only deployment jobs during rollback actions. | Embed verification into the deployment script or run a separate recovery pipeline. |
| Another deployment slips between rollback and verify | The two steps are separate jobs and the lock releases between them. | Keep rollback and verify in one job or use an external end-to-end lock. |
| Alerts keep firing after rollback | Recovery condition not yet met or alert evaluation lag. | Check source data, thresholds, and evaluation windows before resolving. |

## 18. Post-Rollback Verification Principles

- Treat a rollback as a new deployment that must be verified.
- Verify the release, commit SHA, and digest actually running.
- Check all replicas, regions, and related workloads.
- Distinguish liveness, readiness, and business-flow testing.
- Run safe smoke tests across critical paths.
- Monitor error rate, latency, traffic, saturation, databases, and queues.
- Check migrations, data, caches, and background workers because they do not automatically revert with the binary.
- Compare against SLOs/baselines over a defined observation window.
- Keep the incident open if any mandatory criterion has not passed.
- Store the deployment ID, release identity, test results, and metrics as evidence.
- Hold the environment lock across the entire rollback and verification operation when competing deployments must be prevented.
- Never treat a green pipeline or a single health endpoint as complete proof of recovery.

A rollback is operationally complete only when the system runs the expected version, critical business flows work, dependencies are stable, and metrics return to acceptable levels over the defined observation window. A clear verification process helps teams know when an incident can be closed and when further investigation or alternative recovery measures are needed.

## References

- [GitLab Docs: Deployments and rollback](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Deployment safety and outdated deployment jobs](https://docs.gitlab.com/ci/environments/deployment_safety/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
