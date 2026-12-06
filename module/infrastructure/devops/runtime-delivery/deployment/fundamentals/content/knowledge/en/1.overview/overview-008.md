# Repeatability, traceability, and recoverability of a deployment process

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, learners walk through the complete application deployment lifecycle: from artifacts, configuration, and target environments to health checks, traffic orchestration, and post-release verification. The module also covers selecting rollout strategies, handling data changes, automating CI/CD, and reverting safely when deployments fail. This lesson connects those activities into a workflow that is **repeatable**, **traceable**, and **recoverable**.

A single successful deployment does not prove a process is reliable. Teams must also be able to answer three questions:

- **Is it repeatable?** If the same release is redeployed with the same controlled inputs, does the system reach the expected state without relying on manual actions or hidden state?
- **Is it traceable?** When a version causes errors, can we identify the exact source code, build run, artifact, configuration, approver, environment, timestamp, and rollout steps that produced the running state?
- **Is it recoverable?** When an incident is detected, can the team return the service to a safe state within an acceptable timeframe while preserving data consistency?

These three capabilities depend on one another. Repeatability creates clear deployment inputs; traceability locates the exact change and blast radius; recoverability uses that information to pick and verify corrective action. Missing any one of the three makes a deployment process hard to control during an incident.

## 1. What properties does a reliable deployment process require?

Deployment is the process of bringing an application version and associated changes into a target environment. A sound process must control at least the following elements:

| Element | Question to answer | Evidence to retain |
|---|---|---|
| Source code | Which version is being released? | Commit ID, branch or tag, check statuses |
| Build | Which tools and dependencies built the artifact? | CI run ID, compiler version, dependency lock, build provenance |
| Artifact | Which exact package is being deployed? | Name, version, digest/checksum, signature if applicable |
| Configuration | Which configuration values apply to the environment? | Config revision, secret references, approved changes |
| Infrastructure | On which platform is the application running? | Manifest/IaC revision, cluster or region, target resources |
| Rollout | How is the release introduced to traffic? | Strategy, traffic percentages, individual steps and timestamps |
| Verification | Which conditions prove the release works properly? | Health checks, smoke tests, metrics, logs, and check results |
| Recovery | How can we return to a safe state? | Previous version, rollback/roll-forward plan, data state |

These properties must be established before releasing. Adding logging only after an incident occurs often means critical information—such as the previous image digest, prior configuration, or traffic share at failure time—is already lost.

### 1.1. Repeatability does not mean re-running a command

Re-running the same deploy command does not guarantee the same result. Outcomes can differ if:

- An artifact tag points to new content because the artifact was overwritten.
- Dependencies or base images are pulled using a mutable tag such as **latest**.
- Configuration was edited directly on a server or through an admin UI.
- Secrets, environment variables, or runtime parameters changed without versioning.
- Infrastructure was modified outside the Infrastructure as Code workflow.
- The deployment script depends on the current working directory, host state, or temporary data.
- Retrying a step creates duplicate resources or applies a change twice.

Therefore, repeatability requires controlling inputs, versioning them, and making operations safe to repeat. Runtime outcomes can still be influenced by data, time, load, and external services; the practical goal is reproducing the **declared release and deployment state**, while being able to explain differences arising from the operating environment.

### 1.2. Traceability must connect every link in the chain

A commit ID alone is insufficient. During an investigation, the team must follow the chain of links from source change to the process serving users:

~~~mermaid
flowchart LR
    A["Source commit"] --> B["CI build"]
    B --> C["Artifact + digest"]
    C --> D["Release manifest"]
    D --> E["Configuration + environment"]
    E --> F["Rollout"]
    F --> G["Runtime"]
    G --> H["Health checks and observability"]
    H --> I["Decision to proceed or recover"]
~~~

Each link needs a stable identifier tied to the previous link. For example, a rollout record should specify the artifact digest used, configuration revision, target environment, and the CI run that created that artifact. When identifiers do not line up, traceability degrades into guesswork.

## 2. Building repeatability

### 2.1. Build once, promote the same artifact

A foundational CI/CD principle is **build once and promote the same artifact across environments**. The pipeline builds an artifact from a specific commit; that exact artifact is then tested, deployed to staging, and promoted to production. Each environment gets its own configuration, without recompiling source code to create a different package.

For example, if staging runs image **registry.example/app:2.4.1** but production rebuilds from the same tag later, the two environments can receive different contents. Tags are human-friendly labels and can move. Digests like **sha256:...** identify exact content, making them well suited to confirming the exact artifact.

~~~yaml
release:
  service: checkout-api
  version: "2.4.1"
  source:
    repository: example/checkout-api
    commit: "7f3a91c..."
  artifact:
    image: registry.example/checkout-api
    digest: "sha256:8a4d...c21f"
  build:
    pipeline: "checkout-api-ci"
    run_id: "build-1842"
  configuration:
    environment: production
    revision: "checkout-production-57"
  deployment:
    strategy: canary
    initial_traffic_percent: 5
~~~

This illustrates a release manifest. Specific fields vary by platform, yet a manifest should sufficiently identify source, artifact, configuration, environment, and rollout strategy. Never embed raw secret values in a manifest; store only references to secrets with proper access controls.

### 2.2. Pin and record the build environment

For builds to be repeatable, inputs that affect output must be controlled:

- Lock dependency versions with a lockfile and enforce lockfile checks in CI.
- Pin versions of runtimes, compilers, package managers, and build tools.
- Reference base images by digest instead of relying solely on mutable tags.
- Record build arguments, non-sensitive environment variables, and artifact origins.
- Avoid fetching unpinned dependencies during build time.
- Normalize non-essential factors such as timestamps or packaging order where tools support it.
- Compute checksums or digests after build and re-verify before deployment.

Not every project produces byte-for-byte identical binaries across every build. Even so, pipelines can produce provenance records of source, tools, dependencies, and inputs used. For higher-assurance systems, artifact signing, build provenance, and a Software Bill of Materials (SBOM) can be added to support origin and dependency verification.

### 2.3. Manage configuration as part of the release

Identical artifacts with different configurations can behave differently. Hence, separate configuration per environment and manage configuration changes through a traceable workflow.

A configuration set may include:

- Application parameters such as timeouts, connection limits, or feature flags.
- Dependent service addresses and endpoints.
- Runtime resources such as CPU, memory, and replica counts.
- Network policies, access permissions, and TLS configuration.
- References to secrets in a secret management system.

Store the configuration revision or config commit alongside the release record. For secrets, record only the secret name, version, or reference identifier; never log secret values into logs, manifests, or release tracking systems. Read access to secrets must be scoped by service and environment.

When reproducing an older release, the team must know which configuration applied at that time. If configuration existed only as values edited directly in production, exact reproduction may be impossible.

### 2.4. Manage infrastructure and deployment actions declaratively

Infrastructure as Code (IaC) describes infrastructure in versioned files. Resource changes can be reviewed, tested, and applied via pipelines much like application source code. This minimizes configuration drift between environments and creates a change history.

Deployment operations should be **idempotent**: re-running the same operation with the same inputs produces no unintended side effects. For example, declaring a desired state of three replicas and letting a controller converge to three replicas is usually safer than running a command to "add three more replicas" every time a pipeline retries.

To achieve this:

1. Declare the desired state rather than a sequence of steps dependent on prior state.
2. Inspect current state before applying changes.
3. Use locks or serialization when multiple pipelines may deploy the same service.
4. Distinguish retryable errors from errors requiring stopping to investigate.
5. Record step outcomes so retries do not repeat already-completed side effects.
6. Detect configuration drift between actual state and declared state.

Idempotency does not replace pre- and post-operation checks. A command can repeat safely yet still deploy to the wrong environment if an environment variable or target was misconfigured.

## 3. Designing end-to-end traceability

### 3.1. Create a unified release record

A release record consolidates identifying details for a release. It can be stored as YAML/JSON, CI/CD metadata, or a record in a release management system. Crucially, all involved systems should share a common release ID or correlation ID.

A useful release record typically contains:

| Information group | Fields to include |
|---|---|
| Identification | Release ID, service, version, environment |
| Source | Repository, commit, pull request, or change request |
| Build | Pipeline, run ID, timestamp, check results |
| Artifact | Registry, artifact name, tag, digest, signature if applicable |
| Configuration | Config revision, secret reference/version, feature flag revision |
| Approvals | Approver or approval system, timestamp, scope |
| Deployment | Target, strategy, rollout steps, traffic share |
| Verification | Test results, health status, metric and log references |
| Outcome | Succeeded, failed, aborted, rolled back, or rolled forward |

Data should be captured from each system's source of truth. Avoid manually re-entering commits or digests when the pipeline can pull them directly from build metadata. Manual copying easily introduces discrepancies between reports and actual state.

### 3.2. Emit chronological events

Beyond a summary release record, the pipeline should emit events for key milestones: start, pre-deploy checks, resource updates, rollout start, traffic shifts, health checks, completion, or recovery. Each event should include:

- Timestamp with timezone or UTC standard.
- Release ID and deployment ID.
- Service, environment, and target.
- Acting user or service account.
- Action and before/after state where relevant.
- Outcome, errors, and links to detailed logs.

Example rollout event:

~~~json
{
  "event": "deployment.traffic_shifted",
  "timestamp": "2026-12-02T08:15:30Z",
  "release_id": "checkout-api-2.4.1-prod",
  "deployment_id": "deploy-9327",
  "service": "checkout-api",
  "environment": "production",
  "artifact_digest": "sha256:8a4d...c21f",
  "config_revision": "checkout-production-57",
  "traffic_percent": 5,
  "actor": "release-pipeline",
  "result": "success"
}
~~~

Event logs should be structured so systems can filter and correlate them. Log entries must not contain passwords, tokens, private keys, or unnecessary personal data. For sensitive actions, protect write permissions and restrict edits/deletions; if logs can be altered without leaving a trace, the trustworthiness of traceability evidence drops.

### 3.3. Connect logs, metrics, traces, and release changes

When users report errors, operations must determine whether the errors began after a release. Teams can correlate:

- **Logs** to inspect specific events and error details.
- **Metrics** to spot trends such as error rate, latency, CPU, memory, and request rate.
- **Distributed traces** to follow a single request across multiple services.
- **Deployment events** to see rollout timing, traffic shifts, and running versions.

Consistent use of release ID, deployment ID, service name, and trace ID enables jumping directly from an error chart to the relevant deployment. Clocks must be synchronized across systems; if timestamps drift significantly, event ordering can be misinterpreted.

### 3.4. Distinguish traceability from monitoring

Monitoring answers "how is the service currently performing?". Deployment traceability answers "which change and steps produced this state?". Both capabilities complement each other:

- Metrics may show a rising error rate, while the release record identifies which version was just rolled out.
- Logs may show database connection errors, while the config revision reveals a timeout or endpoint change.
- Traces may point to a slow downstream service, while deployment events show that service recently changed versions.

Accordingly, every deployment must emit events clear enough for observability systems to annotate the timestamp and new version.

## 4. Designing recoverability

Recoverability is the ability to return a system to a safe state after a failed change. A safe state is not necessarily the oldest version; it is a state that satisfies correctness, availability, and data requirements.

### 4.1. Distinguish rollback from roll-forward

**Rollback** returns the application or configuration to a previous version known to work properly. This is appropriate when the new version causes bugs and the previous version remains compatible with current data state.

**Roll-forward** fixes the bug with a newer release. This is appropriate when rollback is unsafe, data changes are irreversible, or a small fix can restore service faster.

| Criterion | Rollback | Roll-forward |
|---|---|---|
| Action | Restore prior artifact/configuration | Deploy a new fix |
| Speed | Can be fast if prepared beforehand | Depends on build, checks, and rollout |
| Precondition | Old version is compatible with current data and infrastructure | A fix can be built and verified in acceptable time |
| Risks | Schema incompatibility, lost configuration changes, recurring bug | New fix introduces another bug or widens impact |
| Required evidence | Prior digest and config revision, traffic-shifting path | New release record, tests, and post-release verification |

Decisions must rest on real impact and compatibility rather than a habit of always rolling back whenever an error appears.

### 4.2. Separate application recovery from data recovery

Reverting an application image to an older version does not automatically restore data. If the new version altered schemas, wrote data in a new format, or ran destructive migrations, the old application may fail to read current data.

Data protection principles:

- **Restorable backups:** periodically test restoration; an untested backup is not strong enough evidence.
- **Backward-compatible migrations:** design so old and new application versions can operate together during the transition window.
- **Expand-contract:** expand the schema first, deploy an application supporting both old and new structures, migrate data, and only remove old structures in a later release.
- **Controlled migrations:** record migration state, verify preconditions before running, and avoid re-running non-idempotent operations.
- **Data reconciliation:** after recovery, verify row counts, constraints, integrity, and critical business workflows.

For example, when renaming column **customer_name** to **display_name**, do not drop the old column in the same release where the new application begins writing to the new column. Add the new column, have the application read/write both compatibly, backfill data, verify, and only drop the old column once no running version depends on it.

### 4.3. Prepare recovery preconditions ahead of time

Recovery plans should be prepared and tested before production encounters an incident:

1. Retain the current artifact digest and the previous stable artifact digest.
2. Retain the config revision and corresponding secret references.
3. Define the sequence for traffic shifting, scaling, and checks after switching versions.
4. Check compatibility between application versions and data schemas.
5. Designate which people or roles have authority to trigger recovery.
6. Set rollout stop thresholds and rollback/roll-forward trigger conditions.
7. Define data recovery procedures, backup methods, and acceptable data loss levels.
8. Run drills in an appropriate environment and record execution times.

Two metrics commonly used to define recovery targets are:

- **RTO (Recovery Time Objective):** maximum target time to restore the service after an incident.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a data time window.

RTO and RPO must match business requirements. A service might restore the application in minutes yet miss its target if newly written data lost exceeds RPO.

### 4.4. Detect failures and automatically halt rollouts

A good recovery workflow catches problems early. Teams can use:

- Readiness checks to determine if an instance is eligible to receive traffic.
- Liveness checks to detect hung processes needing restart.
- Startup checks to avoid running liveness checks too early while the application starts.
- Smoke tests to verify critical functional flows after deployment.
- Synthetic monitoring to simulate user behavior.
- Metrics covering error rate, latency, saturation, and request success rate.

Do not rely merely on whether a process is running or an endpoint returns HTTP 200. An application can look "healthy" at the process level while still failing business logic, failing to reach dependencies, or writing bad data.

Auto-halt thresholds need an observation window and reliable criteria. For instance, an error rate spike across a couple of isolated requests may be noise; a sustained error rate rise alongside p95 latency breaching thresholds over a defined window is a much stronger signal. Specific thresholds should derive from the service's baseline and SLOs.

## 5. Combining rollout strategies with recoverability

Rollout strategy dictates how the new version meets users. It also determines how easily a rollout can stop or recover.

| Strategy | How it works | Recovery support | What to control |
|---|---|---|---|
| Rolling | Replaces instances in batches | Can pause mid-way and retain old instances if platform supports it | Old/new versions must be compatible while coexisting |
| Blue-green | Prepares new environment, then switches traffic | Can shift traffic back to old environment quickly | Shared data, sessions, and schema changes |
| Canary | Shifts a small traffic fraction first | Limits blast radius and allows observation before expanding | Traffic sampling, metric thresholds, and observation window |
| Recreate | Stops old version, then starts new version | Simple, straightforward workflow | Can cause downtime; needs a clear recovery plan |

A safe rollout typically breaks down into these steps:

~~~mermaid
flowchart TD
    A["Verify inputs and deploy permissions"] --> B["Verify artifact, config, target"]
    B --> C["Deploy small scope"]
    C --> D["Health checks and smoke tests"]
    D --> E{"Metrics within thresholds?"}
    E -->|Yes| F["Increase traffic incrementally"]
    F --> G{"Final verification passes?"}
    G -->|Yes| H["Complete release"]
    G -->|No| I["Halt rollout and evaluate recovery"]
    E -->|No| I
    I --> J["Rollback or roll-forward"]
    J --> K["Verify service and data"]
    K --> L["Record outcome, close incident"]
~~~

Canary and blue-green reduce traffic-switching risk, but do not automatically guarantee safe rollback. If a migration deleted data or the old version is incompatible with the new schema, shifting traffic back to the old application can worsen the outage. Thus, rollout must be coordinated with data change plans and version compatibility.

Feature flags also support recovery. When a new feature causes bugs while the rest of the application is stable, disabling the flag turns off that feature without rolling back the entire artifact. Flags need owners, recorded state, traceability rules, and cleanup deadlines to prevent hard-to-understand configuration sprawl.

## 6. Procedure for handling a failed deployment

When failure signals appear post-release, teams should follow a consistent procedure:

### Step 1: Confirm the incident and scope the impact

Inspect metrics, logs, traces, health checks, and user reports. Identify affected service, environment, region, request cohort, and start time. Compare against rollout timing to assess correlation, without concluding causality merely because two events happened close together.

### Step 2: Stop expanding blast radius

Pause the rollout or freeze the canary traffic share. If needed, drain traffic off failing instances or turn off the relevant feature flag. Avoid continuing promotion while anomalous signals remain unexplained.

### Step 3: Trace the release

Use the deployment ID or release ID to determine:

- Running artifact digest and previous digest.
- Commit and CI run that created the artifact.
- Config revision, feature flags, and secret references.
- Migrations or infrastructure changes executed.
- Timestamps, traffic percentages, and outcomes of each rollout step.

### Step 4: Assess compatibility and choose an option

Determine whether the old version can run against the current schema, data, message queues, and configuration. Choose rollback, roll-forward, disabling a feature flag, or another mitigation. If data is at risk of corruption or loss, prioritize preserving data and trigger the corresponding data handling procedure.

### Step 5: Execute controlled recovery

Only authorized personnel or pipelines should execute recovery. Record actions, selected artifact/config, timestamps, and outcomes. If an operation fails partway, preserve evidence and verify actual state before retrying.

### Step 6: Verify after recovery

Check readiness, smoke tests, error rates, latency, saturation, business flows, and data consistency. Confirm traffic reaches the desired version, faulty instances are handled, and no partial rollout remains active.

### Step 7: Document and improve

Record the timeline, decisions, impact, verified root causes, and unverified hypotheses. Create follow-up action items with owners and deadlines: add checks, fix pipelines, improve observability, refine migrations, or run recovery drills.

## 7. Practical example: canary causing increased payment failures

Suppose the **checkout-api** service releases version **2.4.1**. The pipeline built the image, saved its digest, ran tests, and created a release record. Production starts a canary with 5% traffic. After a few minutes, payment flow error rates rise and p95 latency crosses thresholds.

Using the release ID, operations determines:

- The canary is running the artifact digest of version **2.4.1**.
- Production configuration used revision **checkout-production-57**.
- A recent change adjusted the timeout when calling the payment service.
- Version **2.4.0** can still run against the current data schema.
- No destructive migrations occurred in this release.

Operations stops the rollout at 5%, shifts traffic back to version **2.4.0**, restores the prior config revision, and runs payment smoke tests. Afterward, metrics return to baseline and transaction data is reconciled. The incident is logged with the deployment ID and timestamps.

In the same scenario, if the new version had executed an incompatible migration, merely shifting traffic back to **2.4.0** could cause the old application to fail reading data. The team would then have to evaluate a roll-forward or data recovery according to the prepared plan. This example highlights that rollback capability depends on designing data changes before releasing.

## 8. Common design flaws

| Flaw | Consequence | Improvement |
|---|---|---|
| Using mutable artifact tags | Cannot identify the exact running image | Deploy by digest; keep tags for human readability |
| Rebuilding per environment | Staging and production may run different contents | Build once, promote the same artifact |
| Editing configuration directly in production | Cannot reproduce the previous state | Version configuration, review changes, and verify readback |
| Logging only "deploy succeeded" | Unknown artifact, target, and rollout steps | Record release ID, digest, config revision, and events |
| Retrying non-idempotent scripts | Duplicate resources or repeated migrations | Design state-based operations with checkpoints |
| Rolling back application while ignoring schema | Old version fails to read new data | Design backward-compatible migrations and expand-contract |
| Checking only that processes are running | Business bugs can go undetected | Combine health checks, smoke tests, and SLIs |
| Never testing backup restoration | Discovering broken backups during an outage | Run restore drills and reconcile data |
| Logging secrets or sensitive data | Increased exposure risk | Redact logs, restrict access, and enforce retention policies |
| Not recording recovery actions | Hard to investigate and easy to repeat incidents | Emit events for rollbacks, roll-forwards, and traffic shifts |

## 9. Pre- and post-release checklist

### Before deployment

- [ ] Source commit and test check statuses are identified.
- [ ] Artifact is built, tested, and identified by digest.
- [ ] Dependencies, base images, and build tools are version-pinned appropriately.
- [ ] Environment configuration has a clear revision; secrets are only referenced securely.
- [ ] Target infrastructure and IaC changes have been reviewed.
- [ ] Release record links commit, CI run, artifact, and configuration.
- [ ] Compatibility between application version and data schema has been evaluated.
- [ ] Rollout stop thresholds, rollback/roll-forward plans, and authorized responders are defined.
- [ ] Post-deployment checks and recovery criteria are established.

### During deployment

- [ ] Pipeline uses the exact approved artifact digest and target.
- [ ] Rollout steps are logged with timestamps and statuses.
- [ ] Health checks, smoke tests, and metrics are monitored.
- [ ] Traffic increases only after the previous verification step passes.
- [ ] When error signals appear, rollout is halted or blast radius limited.
- [ ] Retries do not produce unintended duplicate effects.

### After deployment or recovery

- [ ] Actual running version and configuration match the release record.
- [ ] Critical business flows operate properly.
- [ ] Error rate, latency, and saturation return to acceptable thresholds.
- [ ] Data and migrations are reconciled.
- [ ] No partial rollouts or incomplete changes remain.
- [ ] Outcomes, events, and decisions are stored for traceability.
- [ ] Follow-up action items have assigned owners and due dates.

## 10. Measuring maturity

Deployment process maturity can be evaluated through practical questions and indicators:

| Capability | Good sign | Sign needing improvement |
|---|---|---|
| Repeatability | Can redeploy the exact recorded digest and config revision | Must search for build files, ask operators, or edit manually |
| Traceability | From any instance, can trace back to release record and commit | Unknown which artifact an instance is running |
| Recoverability | Can execute a rehearsed plan within RTO/RPO targets | Rollback exists only as an untested guide |
| Automation | Pipeline validates inputs, stops on thresholds, and logs events | Decisions depend on un-audited manual steps |
| Data consistency | Compatible migrations, restoration-tested backups | Application rollback renders data unreadable |

Useful operational metrics include:

- **Deployment frequency:** how often deployments occur.
- **Change failure rate:** percentage of deployments leading to service degradation or requiring emergency intervention.
- **Time to restore service:** elapsed time from incident detection until service returns to an acceptable state.
- **Deployment lead time:** elapsed time from when a change is accepted until it runs in the target environment.
- **Rollback/roll-forward success rate:** percentage of recovery actions completing as planned.

Never optimize a single metric in isolation. Increasing deployment frequency without traceability and recoverability increases risk. The goal is reducing time to safely deliver changes to users while reducing recovery time when changes fail.

## 11. Conclusion

A repeatable deployment process clearly defines source code, artifact, configuration, and environment; traceability links those inputs to every rollout step and runtime state; recoverability relies on verified plans spanning application, configuration, infrastructure, and data.

When designing CI/CD, treat release records, deployment events, health checks, and recovery plans as components of one unified lifecycle. Every release should leave enough evidence to answer "what was deployed?", "where is it running?", and "how do we return to a safe state?". This is the foundation for releasing frequently while keeping risk under control.
