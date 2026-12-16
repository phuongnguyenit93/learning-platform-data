# Recording Timing During Rolling Deployments

In a standard deployment, a team might replace the entire old version with a new one and record the result. During a **rolling deployment**, however, two versions of the same service often coexist for a period: some old instances still receive requests, while new instances are ready and begin serving traffic.

This raises a crucial question when using Pact Broker: **at what moment should the new version be recorded as deployed, and when should the old version be recorded as removed from the environment?**

Recording the new version too early may cause the Broker to believe a build is active before any instance is actually serving. Removing the old version too early may cause the Broker to lose visibility that an old consumer or provider still handles traffic. Conversely, waiting too long to record the new version can leave other pipelines evaluating compatibility against stale environment state.

This lesson explains how to use Pact Broker deployment records in rolling deployments, combining `can-i-deploy`, `record-deployment`, and `record-undeployment` with Java/Spring CI/CD. The focus is **recording according to actual deployment state**, preserving visibility while multiple versions run concurrently, and handling rollbacks safely.

## 1. Rolling Deployments Create Multi-Version Coexistence

Suppose `order-service` is running version `o-101`. The team rolls out `o-102` by replacing groups of instances gradually:

- Initially all instances run `o-101`.
- A small batch of `o-102` instances starts and passes health checks.
- The load balancer begins shifting a fraction of traffic to `o-102`.
- Existing `o-101` instances keep serving the remaining traffic.
- Once enough new instances are healthy, traffic shifts completely.
- Old instances are drained and terminated.

During the middle phase, production **does not run a single version**.

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant OLD as order-service o-101
    participant NEW as order-service o-102
    participant DB as Database

    LB->>OLD: Initial traffic
    Note over OLD: All old instances active
    LB->>NEW: Begin shifting partial traffic
    LB->>OLD: Remaining traffic
    NEW->>DB: Read/write with compatible schema
    OLD->>DB: Continue read/write
    Note over OLD,NEW: Two versions serve concurrently
    LB->>NEW: Shift full traffic
    Note over OLD: Drain and stop old instances
```

If Pact Broker is notified only after all old instances vanish, there is a period where the Broker does not know `o-102` is already serving production. If `o-102` is recorded the moment its image is built or an unready pod starts, the Broker may believe an inactive version is live.

Therefore, we must define **the boundary at which a version is considered deployed into an environment**.

## 2. What Does a Deployment Record in Pact Broker Represent?

Pact Broker manages pacticipants (applications participating in contracts), versions, Pact contents, provider verification results, and environment metadata. A **deployment record** associates a specific version of a pacticipant with an environment.

Example:

```text
Environment: production

order-service:
  o-101 -> deployed
  o-102 -> deployed

catalog-service:
  c-202 -> deployed
```

In a rolling deployment, having two versions of the same pacticipant recorded concurrently is necessary if both remain active in the environment. `o-101` does not disappear from production merely because `o-102`'s rollout started.

Common operations:

- `record-deployment`: records that a version has been deployed into an environment.
- `record-undeployment`: records that a version is no longer deployed in an environment.
- `can-i-deploy`: asks the Broker whether a candidate version has sufficient compatibility evidence with relevant versions currently recorded in the target environment.

These commands **do not control Kubernetes, load balancers, or rollout progress**. They update or query deployment data in the Broker. CI/CD or the deployment controller must observe actual state and invoke commands at the right time.

### Deployment Record Differs from Verification Result

| Evidence | Question answered |
|---|---|
| Pact | Which interactions does the consumer require? |
| Provider verification result | Which Pacts did a provider version satisfy? |
| Deployment record | Which versions are currently deployed in an environment? |
| `can-i-deploy` | Does the candidate version have sufficient compatibility evidence with the environment state currently known to the Broker? |

A passing provider verification does not prove a version ran in production. A deployment record does not prove a version passed all Pacts. Both types of evidence complement each other.

## 3. Timing Rule: Record When the Version Actually Begins Serving the Environment

Do not record a deployment merely because:

- Build finished.
- Docker image was pushed.
- Kubernetes manifest was applied.
- Pod was created yet is not Ready.
- Internal health checks have not passed.
- Rollout command returned an in-progress status.
- Pipeline just passed `can-i-deploy`.

A version should be recorded as deployed when **the deployment controller confirms it has become part of the environment per defined operational criteria**. For rolling deployments, the practical milestone is usually when new instances are healthy and permitted to receive production traffic.

Milestones can be distinguished:

| Milestone | Status | Should deployment be recorded? |
|---|---|---|
| Build artifact | No instances yet | No |
| Image pushed | Artifact in registry only | No |
| Pod created | Instance not yet ready | No |
| Pod Ready yet not added to service | May not receive traffic yet | Not yet, depending on rollout criteria |
| Instance added to production endpoint/traffic pool | Version joined serving pool | Can record per rolling policy |
| Rollout complete, new version serving per target config | Deployment succeeded | Yes |
| Old instances drained and all stopped | Old version no longer active | Record undeployment for old version |

What must be agreed upon is that **“deployed” shares the same meaning in both the deployment controller and Pact Broker**. If the organization considers a canary receiving 1% traffic as deployed, record the canary version at that point. If a new instance starts only for internal smoke testing before serving production, do not record it as a production version yet.

### Recording Milestones in a Rolling Rollout

A practical workflow:

1. Before rollout, run `can-i-deploy` for the new version.
2. Start new instances and wait for readiness/health checks.
3. When new instances enter the production traffic pool, record the new version as deployed.
4. Retain the old version's record while old instances still serve traffic.
5. Once old instances are drained, receive no traffic, and are stopped, record undeployment of the old version.

This lets the Broker represent both versions throughout the transition window.

If an organization records deployment only after rollout completes, it must ensure release gates relying on environment state do not run during the unrecorded gap, or use release locking/coordination to avoid evaluating against stale data.

## 4. Illustrating the Timeline of a Rolling Deployment

Suppose `order-service` transitions from `o-101` to `o-102`.

```mermaid
flowchart TD
    A["T0: production has only o-101"]
    B["T1: can-i-deploy o-102"]
    C["T2: o-102 instances Ready"]
    D["T3: o-102 starts receiving traffic"]
    E["T4: record-deployment o-102"]
    F["T5: o-101 and o-102 serve concurrently"]
    G["T6: drain o-101 instances"]
    H["T7: record-undeployment o-101"]
    I["T8: production has only o-102"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Corresponding deployment record table:

| Time | Versions serving | Broker should know |
|---|---|---|
| T0 | `o-101` | `o-101` deployed |
| T1 | `o-101` | `o-101` deployed; evaluate candidate `o-102` |
| T2 | `o-101`; `o-102` not yet receiving traffic | Do not record `o-102` yet per traffic-live rule |
| T3/T4 | `o-101` and `o-102` | Both deployed |
| T5 | Both | Both deployed |
| T6 | `o-102`; `o-101` draining | Keep old record until genuinely stopped |
| T7/T8 | Only `o-102` | `o-102` deployed; `o-101` undeployed |

Times T3/T4 must be synchronized with the deployment controller. Never record `o-102` without evidence that instances are eligible to receive traffic.

## 5. Run `can-i-deploy` Before Starting Rollout

Before replacing production instances, the pipeline must check the candidate version against consumer/provider versions recorded in the target environment.

Example:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version o-102 \
  --to-environment production
```

This illustrative command assumes Pact Broker CLI and the Broker support environment workflows; URL, credentials, and version name are configured in CI. `o-102` must map to the exact artifact to be deployed.

With this command, the Broker uses appropriate Pacts and verification results to evaluate `order-service@o-102` against relevant versions recorded in `production`. If evidence is missing or a policy mismatch exists, the pipeline must stop before exposing the version to traffic.

### Never Deploy a Different Build Version Than Tested

A dangerous error is:

1. `can-i-deploy` checks `o-102`.
2. Pipeline rebuilds image and deploys a different artifact.
3. Deployment record still records `o-102`.

The Broker then believes the tested artifact is running while production runs different code. Build once, test that artifact, and promote the exact digest/version across environments.

### Check Both Provider and Consumer Sides

If `order-service` is an HTTP consumer of `catalog-service`, deploying a new order version requires compatibility evidence with running catalog versions. If deploying a new catalog version, the provider must satisfy active consumer versions.

`can-i-deploy` must be invoked for **the exact candidate pacticipant**, candidate version, and target environment. Never substitute a consumer gate result for a provider or vice versa.

## 6. Recording the New Version While the Old Version Still Runs

Once new instances enter the traffic pool, run:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version o-102 \
  --environment production
```

This records a deployment event, not a deploy execution command. It must be called after the deployment controller confirms `o-102` was genuinely deployed per selected production criteria.

During rollout, **do not remove `o-101`'s record merely because `o-102` was recorded**. Both versions are serving, so the Broker needs visibility of both.

Model:

```text
production:
  order-service:
    o-101: deployed
    o-102: deployed
```

This matters especially when `o-101` and `o-102` have different Pacts. Other services may need compatibility with both during the transition window.

### What if the Broker or Workflow Cannot Represent Multiple Versions Simultaneously?

Verify the deployed-version management capabilities of the Broker/version in use. If your workflow can record only one version or automatically overwrites the old record, do not assume it accurately models rolling state.

Control options:

- Use a supported environment/deployment model to represent multiple coexisting versions if available.
- Coordinate other releases during rollout so they do not rely on incomplete Broker state.
- Add compatibility controls in the deployment orchestrator.
- Document the limitation explicitly and never claim `can-i-deploy` covers the mixed-version window if data cannot express that state.

Do not invent a fake environment per replica if that distorts release environment meaning. If partitioning by region/cell is needed, define environments consistently by policy and use identical names across all pipelines.

## 7. Record Undeployment Only When the Old Version Stops Serving

Once all `o-101` instances are drained, receive zero requests, and are stopped, the pipeline records:

```bash
pact-broker record-undeployment \
  --pacticipant order-service \
  --version o-101 \
  --environment production
```

Expected state afterward:

```text
production:
  order-service:
    o-102: deployed
    o-101: undeployed
```

**Never record undeployment at the start of a rollout.** If a group of `o-101` instances still handles traffic, the Broker must retain old-version info. Deleting the record prematurely can cause another service's release gate to miss an active consumer/provider version.

Conversely, if all old instances stopped yet you forget to record undeployment, the Broker may keep checking compatibility against a dead version. This makes the gate overly conservative, unnecessarily blocking deployments or misleading operators about production state.

### Do Not Confuse “Zero Traffic” with “Undeployed”

An instance might temporarily receive no requests due to load balancer weights while still ready to take traffic again. Rely on **deployment lifecycle and actual orchestrator state**, not merely an idle period in access logs.

Undeploy criteria should include:

- All old replicas/instances stopped or removed from service capability.
- No old workers/jobs continuing to consume messages if the service has background consumers.
- No other zone/cluster still running the old version if managed within the same environment.
- Rollback cannot re-expose that version to traffic without creating a new deployment record.

If an old worker still consumes Kafka while HTTP pods were replaced, the old version may still be active in the environment. Include background workloads in the deployment definition.

## 8. What Do Concurrent Versions Mean for Compatibility?

Suppose `order-service@o-101` and `order-service@o-102` both serve production. `catalog-service@c-301` prepares to deploy a response change.

```mermaid
flowchart LR
    O1["order-service o-101"]
    O2["order-service o-102"]
    C["catalog-service c-301"]
    O1 -->|"GET product"| C
    O2 -->|"GET product"| C
    Note["Provider candidate must satisfy active Pacts"]
    C --> Note
```

Example matrix:

| Consumer Pact | `catalog@c-300` | `catalog@c-301` |
|---|---|---|
| `order@o-101` (old) | PASS | PASS |
| `order@o-102` (new) | FAIL | PASS |

As long as `o-101` is serving, `c-301` must stay compatible with `o-101`'s Pact before deploying to that environment. `o-102` passing does not erase the old Pact.

This is why deployment records must capture **multiple active versions**, rather than only the version considered latest.

### Expand-and-Contract When Upgrading Contracts

A typical safe sequence:

1. Provider expands responses to support both old and new fields.
2. Provider verification PASSes against old and new Pacts.
3. Provider undergoes rolling deploy; during overlap, retain records for both versions.
4. New consumer undergoes rolling deploy while staying compatible with the current provider.
5. Only after no old consumers remain should removing the old field be considered.
6. Record undeployment of old versions accurately once they stop serving.

Never delete a field merely because the main branch moved to a new field. Versions on release branches, old workers, or other regions may still need that field.

## 9. Handling Rollback During a Rolling Deployment

A rollout can fail after a subset of new instances has started receiving traffic. For instance, `o-102` exhibits rising latency or business errors; the deployment controller decides to revert to `o-101`.

The sequence of states may look like:

1. Initially `o-101` deployed.
2. Subset of `o-102` enters traffic; `o-102` is recorded.
3. Rollback starts; `o-102` drains and stops serving.
4. `o-101` continues or returns to full traffic.
5. Record undeployment of `o-102` once zero instances remain running.
6. Ensure `o-101`'s record reflects current deployed status.

If `o-101` never had `record-undeployment` executed, there is no need to write a new deployment just to “re-mark” it while it remains recorded as deployed. If it genuinely went through an undeployed period and was later redeployed, record a fresh deployment when it re-enters the environment.

### Incomplete Rollback Must Not Be Recorded Too Early

Do not record `o-102` undeployment while a faulty instance remains running and taking traffic. If rollback fails and the new version still serves partial traffic, the Broker must reflect the mixed state or the release gate must lock until resolved.

### Distinguish Rollback from a New Release

Rolling back to an old artifact does not turn the old artifact into a new version. Use the old artifact's exact immutable version; never invent a fake version like `rollback-latest`. The Broker must recognize the verified build actually deployed.

## 10. Canary and Blue-Green Can Also Have Multiple Active Versions

### 10.1. Canary Deployment

Canary sends a fraction of traffic to the new version for evaluation before expanding. Once the canary enters production traffic and can serve real requests, it is a deployed version per environment criteria.

Example:

```text
production:
  catalog-service:
    c-300: 95% traffic
    c-301: 5% traffic
```

The Broker does not need to know the 95/5 split if deployment records do not model traffic weights; what matters is that **both versions are in use**. If the organization wants to track traffic ratios, use appropriate telemetry/deployment platforms. Never assume Pact Broker is a traffic manager.

If the canary fails and is removed from traffic, record undeployment for the canary version after it stops running. If the canary expands into a full rollout, no new version record is needed merely because traffic percentage increased; the version remains the same artifact.

### 10.2. Blue-Green Deployment

In blue-green, two pools can coexist:

- Blue runs the old version.
- Green runs the new version.
- Traffic shifts gradually or at a cutover point.

If both pools can serve production traffic during transition, both versions should be treated as deployed in `production` per the actual state model. If green is tested only in an isolated pre-production environment, it belongs to that environment until admitted into production.

**Blue/green colors are a deployment mechanism, not automatically Pact Broker environment names.** Create separate `blue` and `green` environments only if they truly function as distinct release environments with explicit purpose and lifecycle.

## 11. Multi-Region or Multi-Cluster Deployments

A service may rolling-deploy across multiple regions:

```text
production:
  region-a:
    order-service o-102
  region-b:
    order-service o-101
```

If Pact Broker has only one `production` environment, the team must decide whether to represent multiple concurrently deployed versions within that environment. If release gates must evaluate each region independently, separate environments such as `production-region-a` and `production-region-b` may be needed if that model fits the organization.

Crucially, do not mix two models:

- **One global production environment:** record all versions active across any region considered one release environment.
- **Separate environments per region/cell:** each region maintains separate deployment records and gates.

If the same version is recorded in multiple environments, pipelines must consistently use the exact environment name when invoking `can-i-deploy` and `record-deployment`.

Do not create separate environments solely because cluster names differ if release decisions still need to evaluate production as a whole. Models should serve real release questions, not merely mirror infrastructure topology.

## 12. Configuring Pipelines Around Rollout Milestones

A rolling deployment pipeline can be divided into phases:

```mermaid
flowchart TD
    A["Build immutable artifact"]
    B["Pact provider/consumer tests"]
    C["can-i-deploy candidate"]
    D["Start new instances"]
    E["Readiness + health checks"]
    F["Add new instances to production traffic"]
    G["record-deployment new version"]
    H["Monitor mixed-version period"]
    I{"Rollout successful?"}
    J["Drain old instances"]
    K["record-undeployment old version"]
    L["Deployment complete"]
    X["Rollback / stop new traffic"]
    Y["Drain new instances"]
    Z["record-undeployment new version"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|Yes| J --> K --> L
    I -->|No| X --> Y --> Z
```

### Phase 1: Build and Test

Create an immutable provider version, e.g., commit SHA + build ID or mapping to an image digest. Run Pact provider verification on the exact artifact/implementation, test supported Pacts, and publish results.

### Phase 2: Release Gate

Run:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version o-102 \
  --to-environment production
```

If the gate lacks evidence, stop before exposing the new version to production. Never treat UNKNOWN as PASS.

### Phase 3: Deploy and Wait for Readiness

The orchestrator starts new instances. Only when readiness, health, and traffic policies pass do new instances qualify as live. A pod merely in `Running` phase is not enough if the application is unready.

### Phase 4: Record New Version

Once the new version enters production traffic, record:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version o-102 \
  --environment production
```

During overlap, keep the old version in the deployed list.

### Phase 5: Drain and Undeploy Old Version

Once old instances stop receiving traffic and related workers stop, record:

```bash
pact-broker record-undeployment \
  --pacticipant order-service \
  --version o-101 \
  --environment production
```

Illustrative commands assume CLI/Broker support environment workflows and proper credentials. Check the syntax of the CLI version in use.

### Synchronization Note

The Broker and deployment orchestrator are two separate systems. Instances might start serving traffic while the record command fails due to network/Broker unavailability. Pipelines must include retry/idempotency or subsequent reconciliation to sync state. Never allow releases depending on known-stale deployment data to proceed without explicit locking or handling.

## 13. Handling Errors When Recording Deployments

Common failures:

| Symptom | Possible cause | Resolution |
|---|---|---|
| `record-deployment` returns 401/403 | Credential lacks deployment write permission | Use proper deployment recorder identity |
| Broker times out after traffic switched | Network/Broker unavailable | Controlled retry and reconcile record before re-issuing |
| New version does not appear in environment | Wrong pacticipant/version/environment recorded | Compare metadata against build and deployment manifests |
| Old version removed from records too early | Called undeployment at rollout start | Record only once zero old instances/workers remain active |
| Old version still marked deployed after stopping | Forgot `record-undeployment` | Add reconciliation after verifying real state |
| New version recorded despite unready pod | Record triggered by apply command rather than live state | Shift trigger to readiness/traffic activation |
| Rolled back yet new record remains | Forgot undeployment for rolled-back version | Record after new version stops serving |
| `can-i-deploy` misses an old version | Deployment record failed to reflect overlap | Check lifecycle of every version in the environment |
| Concurrent rollouts write inconsistent state | Missing release pipeline lock/serialization | Coordinate per environment or app, reconcile after each rollout |
| Gate fails despite compatible provider | Stale record left over or wrong selector/version metadata | Check verification and deployed versions; do not bypass gate |

### Never Blindly Retry Write Operations

If a `record-deployment` request times out, the client cannot be sure whether the Broker processed it. Retrying unconditionally may create duplicate events or complicate audits depending on API/version. Before retrying, query current status via supported API/CLI or use idempotent operations per version. Every write should log version, environment, deployment ID, and outcome.

## 14. When the Broker Does Not Yet Reflect Actual State

A pipeline may be interrupted between shifting traffic and recording. For example:

- `o-102` already receives traffic.
- Job calling `record-deployment` times out.
- `o-101` is still running.
- Another pipeline queries `can-i-deploy` while the Broker only knows `o-101`.

If the other pipeline is unaware `o-102` joined traffic, its decision may rest on an incomplete consumer/provider set.

### Operational Safeguards

1. **Serialize deployments per environment or pacticipant:** prevent multiple releases from mutating deployment data concurrently.
2. **Use rollout state from the orchestrator:** this is the source of truth for which instances actually run.
3. **Reconcile Broker records:** periodically compare versions in the Broker against serving workloads.
4. **Block dependent releases during out-of-sync windows:** if Broker currency cannot be assured, pause release gates relying on that data.
5. **Log correlation IDs:** link deployment event, CI job, version, and Broker request.
6. **Ensure undeployment records only run after draining:** avoid erasing info about versions still capable of serving traffic.

Never automatically “fix” the Broker by wiping all records and rewriting them by guesswork. Determine real state, update each version accurately, and maintain an audit trail.

## 15. Rolling Deployments and Database Migrations

A major reason rolling deployments require multi-version compatibility is **shared database schemas** between old and new instances.

For example, `order-service@o-101` reads column `price`, while `o-102` switches to `price_minor`.

If a migration drops `price` as soon as `o-102` starts, active `o-101` instances can crash.

An expand-and-contract strategy:

1. **Expand:** add `price_minor`, keep `price`.
2. Deploy new code capable of reading compatible data; dual-write or backfill if needed.
3. Rolling deploy, allowing `o-101` and `o-102` to operate concurrently during overlap.
4. Monitor and verify no old instances/old consumers remain.
5. **Contract:** only after no old code depends on `price`, remove the old column/field.

Pact Broker protects service-to-service communication, yet **does not verify database migrations are safe for two concurrent versions**. Dedicated migration tests, integration tests, and expand-and-contract workflows are required.

### A Deployment Record Is Not a Migration Record

The Broker knows which application versions are deployed; it does not know which SQL migrations executed or what the current DB schema is. Never use deployment records as a substitute for migration tracking or code-to-DB compatibility checks.

## 16. Background Workers and Message Consumers in Rolling Deployments

For a service exposing both an HTTP API and a Kafka listener, “no longer receiving HTTP traffic” does not mean the old version stopped running. Old instances may still consume messages or run scheduled jobs.

Example:

- `inventory-service@i-101` and `i-102` run concurrently.
- Both belong to Kafka consumer groups or some consumer instances remain active.
- A new message may be processed by old or new versions depending on partition/rebalance.

When recording undeployment, define which workloads make up an application deployment. If HTTP pods have switched over yet old workers still consume messages, do not record the entire `inventory-service@i-101` as undeployed if that record represents the whole service.

Organizational options:

- Record service undeployment only once every workload of that version has stopped.
- If API and worker deploy as independent pacticipants, give them separate names/versions and manage environments separately.
- If sharing one pacticipant, wait for all components of that version to drain.
- Verify event/schema compatibility while two producer/consumer versions coexist.

Pact message contracts protect payload/metadata consumers depend on; they do not inherently verify rebalancing, retries, offset commits, or message ordering. Those behaviors require integration tests against the message broker.

## 17. Canary and Traffic Percentages: Should Every Percentage Be Recorded?

Pact Broker deployment records express **deployed versions**, not fine-grained traffic distribution systems. For instance, `catalog@c-301` receives 5% traffic and `c-300` receives 95%:

```text
production:
  catalog-service:
    c-300: 95% traffic
    c-301: 5% traffic
```

There is no need to create a deployment record every time the split changes 5% → 10% → 25%. Weight changes belong to traffic management/observability. The Broker simply needs to know which versions are deployed in the environment under chosen semantics.

If the canary fails and leaves traffic, record undeployment for the canary version once inactive. If the canary expands into a full rollout, no new version record is needed just because traffic percentage rose; the version remains the same artifact.

### Canary Not Yet Receiving Real Traffic

A new version running only smoke tests in an isolated test environment should not be recorded as deployed to production. Record it in the appropriate test/staging environment. If a canary runs in production without live traffic because it is shadow-only, the organization must define whether shadow deployments count as production deployments and apply that rule consistently. Never let each pipeline interpret it differently.

## 18. What `can-i-deploy` Can and Cannot Know During Overlap

When the Broker holds records for both old and new versions, `can-i-deploy` can evaluate a candidate against relevant versions recorded in the environment using Pacts and verification results.

However, it does not automatically know:

- That a pod crashed while its record was not yet updated.
- That a load balancer still routes traffic to an old instance.
- That a worker runs in another cluster.
- Whether a version receives 1% or 80% traffic.
- Whether a database migration has completed.
- That a version might roll back within seconds.
- That the Broker lost connectivity and missed a deployment event.

Thus, `can-i-deploy` results are **accurate to current Broker data**, not a live scan of runtime topology. The deployment controller must keep Broker data current.

### Evaluating a Candidate While Another Rollout Runs

If `catalog-service` is rolling from `c-300` to `c-301`, another release pipeline wanting to deploy `order-service@o-102` should not assume catalog is solely `c-301`. During overlap, both `c-300` and `c-301` may be serving.

Safe policy:

- Record both provider versions when both are genuinely deployed.
- Consumer candidate must be compatible with all active provider versions per policy.
- Remove the old version only after it stops serving.
- If the Broker is out of date, lock dependent releases until reconciled.

## 19. Checking State After Each Milestone Transition

After write commands, CI should confirm the Broker reflects expected state via read-only API/CLI queries supported by your version.

Example expected state matrix:

| Phase | `order@o-101` | `order@o-102` |
|---|---|---|
| Before rollout | Deployed | Not deployed |
| New instances Ready yet not live | Deployed | Not deployed |
| New version begins receiving traffic | Deployed | Deployed |
| Draining old version | Deployed | Deployed |
| Drain complete, old stopped | Not deployed | Deployed |
| Rollback, new stopped | Deployed | Not deployed |

This is a **desired state model**, not fixed CLI output across all versions. Query environment/deployed versions per your Pact Broker and reconcile against the orchestrator.

### Checks Must Not Mutate Data

Status readback steps must be read-only queries. Never invoke record commands to “test current state”, because recording is a write operation. If permissions must be tested, use a test environment and test identity.

## 20. Security and Access Control for Deployment Records

Recording deployments impacts future compatibility decisions, so do not grant write permissions to every consumer/provider test job.

A responsibility model:

| Job/identity | Required permissions |
|---|---|
| Consumer CI | Publish Pact |
| Provider CI | Read Pacts, publish verification results |
| Release gate | Read compatibility / `can-i-deploy` |
| Deployment recorder | Record deployment/undeployment for assigned apps and environments |
| Platform admin | Manage Broker, credentials, environments, webhooks |

Role names represent a design model; native Broker permissions depend on deployment/edition. If the Broker lacks fine-grained scoping per pacticipant/environment, enforce controls via an API gateway or CI boundaries and verify effective permissions.

**Never use a provider verifier token to record production deployments** if the provider job is not responsible for deploying. If workflows share one broad token, a bug in a test job can corrupt environment state and compromise release gates.

## 21. Recording Timing When a Rollout Pauses

A rollout may pause due to health check errors or rising error rates. Example:

- `o-101` is serving.
- `o-102` receives 10% traffic.
- Rollout pauses.
- The team investigates to decide whether to resume or roll back later.

If `o-102` still receives traffic, keep both deployment records. **Pausing does not mean undeploying.**

If the orchestrator shifts 100% traffic back to `o-101` while keeping `o-102` pods idle for debugging, define whether `deployed` accounts for pods that could instantly return to traffic. A strict convention keeps records for versions still inside the production rollout lifecycle and only undeploys once removed, with all traffic/workers stopped and incapable of serving.

Do not record undeployment merely because a deployment job reports `paused`; records reflect deployed versions, not pipeline progress status.

## 22. Handling Retries and Idempotency of Record Operations

A Broker write request may time out after the server already processed it. CI cannot tell whether the request failed before or after the Broker persisted the record.

Pipeline design should:

1. Store the deployment event ID or correlation ID in the CI system.
2. After a timeout, query deployed-version state.
3. Compare with expected state from the orchestrator.
4. Retry write operations only if needed and per CLI/API version semantics.
5. Log clearly whether the operation was confirmed.
6. Reconcile periodically if Broker and orchestrator temporarily drift.

Never assume every write endpoint is idempotent simply because CLI commands share similar names. Verify API semantics for your deployed version and avoid creating redundant records or corrupting lifecycle state.

## 23. Checklist for Operating Rolling Deployments with Pact Broker

- [ ] Candidate version is built once and has an immutable identifier.
- [ ] Pact consumer/provider verification ran on the exact artifact/version to be deployed.
- [ ] `can-i-deploy` is invoked before admitting the new version into the environment.
- [ ] Environment names match consistently across `can-i-deploy`, `record-deployment`, and `record-undeployment`.
- [ ] Readiness/health criteria are pre-defined.
- [ ] New version is recorded only once genuinely deployed per environment criteria.
- [ ] When old and new versions serve concurrently, both are recorded as deployed.
- [ ] Old version undeployment is never recorded at rollout start.
- [ ] Old version is undeployed only after all instances/workers stop serving.
- [ ] On rollback, retain/restore the running version's record and undeploy the removed version after it stops.
- [ ] Canary/blue-green strategies are modeled around real environments, not arbitrary color names.
- [ ] Multi-region/multi-cluster setups have clear environment policies.
- [ ] Deployment recorder holds dedicated, least-privilege credentials.
- [ ] Broker errors never cause pipelines to assume records updated.
- [ ] Readback/reconciliation exists between Broker and orchestrator.
- [ ] Other releases do not execute using known-stale environment data.
- [ ] Database migrations and message workers are accounted for across overlap windows.
- [ ] Old versions lose support only once no consumer/provider versions depend on them per policy.

## 24. Scenario Exercises

### Scenario A — Recording deployment immediately upon pod creation

Kubernetes creates pod `o-102`, yet the pod is not Ready and has not joined the service. CI invokes `record-deployment`.

**Question:** Is this appropriate?

**Analysis:** Not yet, if production deployment criteria require the version to be ready and eligible for traffic. Pod creation does not mean it is serving the environment. Wait for readiness and traffic activation per policy.

### Scenario B — Removing old version right as rollout begins

A group of `o-102` instances receives traffic, while `o-101` still serves 70%. Pipeline calls `record-undeployment o-101`.

**Question:** What information will the Broker miss?

**Analysis:** It no longer knows consumer/provider `o-101` is still active. Subsequent release gates may skip the old version's Pact and allow changes breaking still-serving instances. Retain the old record until draining finishes.

### Scenario C — Broker unavailable after traffic shift

`o-102` already receives traffic, yet the `record-deployment` request times out.

**Question:** Should another service release proceed based on stale Broker state?

**Analysis:** Never assume the Broker knows `o-102`. Query to verify whether the record persisted, perform controlled retries, reconcile with the orchestrator, and hold dependent releases until confirmed.

### Scenario D — Rollback after canary failure

`o-102` took 5% traffic and was recorded. Canary failed, traffic reverted to `o-101`, yet an `o-102` worker still drains a queue.

**Question:** Can `o-102` be marked undeployed yet?

**Analysis:** No, if the old worker remains active and deployment records represent the whole service. Stop/drain the worker, confirm zero `o-102` workloads remain, and only then record undeployment.

### Scenario E — New provider PASSes new consumer, fails old consumer

`catalog@c-301` PASSes `order@o-102`'s Pact yet FAILs `order@o-101`'s Pact, which still serves 30% of production traffic.

**Question:** Can `c-301` be deployed?

**Analysis:** Insufficient compatibility during overlap. Preserve compatibility with `o-101`, upgrade old consumers first, or design a transition path ensuring zero old traffic remains before dropping that contract.

### Scenario F — Single environment across multiple regions

Region A completed rollout of `o-102`, while region B still runs `o-101`. The Broker only has `production`.

**Question:** Which version should be recorded?

**Analysis:** If `production` represents the whole system, both `o-101` and `o-102` remain deployed until region B finishes. If the organization requires independent release gates per region, model separate environments and apply consistently across all pipelines.

### Scenario G — Rollout paused

`o-102` takes 10% traffic; rollout pauses without rolling back.

**Question:** Should undeployment be recorded because the pipeline stalled?

**Analysis:** No. The version still serves traffic and remains deployed. Undeploy only once the version genuinely stops operating and exits the rollout lifecycle.

### Scenario H — `can-i-deploy` green pre-rollout, yet new consumer deploys mid-overlap

`catalog@c-301` passed the gate when production had only `order@o-101`. During rollout, `order@o-102` deploys and starts serving traffic.

**Question:** Does the prior gate guarantee all subsequent states?

**Analysis:** No. `can-i-deploy` is a point-in-time evaluation based on Broker evidence. When deployment records change, later decisions must re-run the gate against updated state. Serialize or coordinate rollouts sharing compatibility dependencies.

## Conclusion

In rolling deployments, **new and old versions can be part of the environment simultaneously**. Run `can-i-deploy` before rollout, call `record-deployment` when the new version truly joins the serving environment, retain the old version's record for as long as it receives traffic or processes work, and call `record-undeployment` only after that version has drained and stopped.

Pact Broker does not watch Kubernetes, load balancers, or Kafka workers to infer these milestones on its own. CI/CD must pull state from the deployment controller, update the Broker accurately, and reconcile on errors or rollbacks. Only when deployment records accurately reflect all active versions does `can-i-deploy` hold sufficient context to protect independent releases from contract-breaking changes.
