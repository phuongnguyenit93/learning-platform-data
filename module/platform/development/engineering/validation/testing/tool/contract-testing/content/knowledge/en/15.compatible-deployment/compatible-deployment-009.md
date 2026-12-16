# Rollback and Recording the Actually Running Version

When an Inventory Service release causes errors after deployment, a team may need to revert to a previously stable image. During recovery, two tasks must happen in parallel: **restoring the application to a known version**, and **updating deployment records in Pact Broker to accurately reflect the running version**.

These two tasks are related but not identical. Rollback commands in Kubernetes, Helm, or GitOps alter workloads in the environment. Pact Broker deployment recording commands only update **evidence of which application version is deployed**. The Broker does not start old containers, switch traffic, revert databases, or verify pod readiness.

If a system rolls back Inventory Service from version `I-302` to `I-298` yet the Broker still lists `I-302` as deployed, subsequent `can-i-deploy` decisions may rely on a false environment state. Conversely, recording `I-298` before workloads are genuinely running stably makes the Broker reflect an unverified state.

This lesson explains how to coordinate rollbacks with Pact Broker in Java/Spring systems, how to determine **the actually running version**, and how to record deployment/undeployment at the right moment. Topics include rolling deployments, canaries, GitOps, database migrations, pre-rollback compatibility checks, and CLI examples. The commands below are operational examples; verify against your Pact Broker CLI version, deployment platform, and organizational release workflow before applying.

## 1. What Is Rollback in Compatible Deployment?

**Rollback** means reverting an application or portion of a workload to a prior version when a new version causes errors or fails operational criteria. For microservices, rollback usually means redeploying a previously built artifact, such as an image with a saved commit SHA or digest.

Example:

```text
InventoryService
  I-298  = previously stable version
  I-302  = newly deployed version, experiencing errors

Before incident:
  Production runs I-302

After successful rollback:
  Production runs I-298
```

Rollback may include:

- Halting rollout of the new version.
- Restoring the old image or artifact.
- Restoring runtime configuration compatible with that artifact.
- Routing traffic back to known-stable instances.
- Verifying health/readiness and business behavior.
- Addressing schema/database/event changes if the new version wrote data.
- Updating deployment records to reflect actual state.

Not every incident suits a rollback. If the new version ran a backward-incompatible migration or emitted events old consumers cannot read, restoring the old binary may worsen the incident. Rollback decisions must weigh **code, data, messages, and communicating services**.

## 2. Desired Version Differs from Actual Running Version

A deployment system may contain several version concepts:

| Concept | Example | Source of observation |
|---|---|---|
| **Desired version** | Image I-298 in GitOps manifest | Git, Helm values, deployment spec |
| **Scheduled version** | Image scheduler is creating pods with | Kubernetes workload/controller |
| **Actual running version** | Image digest and build identity of traffic-serving pods | Runtime/pod/container and application |
| **Healthy version** | Instances passing readiness/health and smoke tests | Orchestrator, monitoring, smoke tests |
| **Pact Broker deployment record** | InventoryService I-298 recorded as deployed in production | Pact Broker |
| **Release version** | Artifact I-298 published for external installation | Release system |

These values can diverge temporarily during rollout or rollback. For instance, Git is reverted to I-298 while Kubernetes still has I-302 pods serving requests. At that moment, desired version is I-298, while the actual running set still contains I-302 and may not yet contain I-298.

**Never treat desired state as sole proof of actual state.** Pact Broker must be updated according to the version actually deployed, following the organization's environment recording policy.

### 2.1. Why Does This Distinction Matter?

Suppose Billing Service is preparing to deploy version `B-117`. `can-i-deploy` checks compatibility based on provider/consumer versions the Broker knows are in production.

If the Broker lists InventoryService `I-302` while reality already rolled back to `I-298`, results may not represent the live environment. If the Broker lists I-298 while I-302 pods still receive traffic, decisions can also be wrong.

The goal is synchronizing three pieces of evidence:

1. **Artifact identity:** which binary/image was built and deployed.
2. **Runtime observation:** which version is actually running and receiving traffic.
3. **Pact Broker record:** which version is recorded as deployed/released for the environment.

## 3. What Does Pact Broker Record?

Pact Broker manages pacticipants, application versions, Pact contents, provider verification results, and environment-scoped deployment/release relationships. For deployments, the Broker records that an application version has been deployed to an environment.

A command like:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"
```

means **recording** that version `I-298` of pacticipant `InventoryService` has been deployed to `production`. This command does not deploy image I-298.

Similarly, the undeployment command:

```bash
pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

records that version I-302 is no longer deployed in the environment per Broker workflow. It does not stop pods, delete ReplicaSets, or shift traffic.

| Operation | Responsible system | What happens |
|---|---|---|
| Rollback image | Kubernetes/Helm/GitOps or deploy platform | Changes workloads |
| Readiness/smoke tests | Runtime/observability/test pipeline | Confirms application health |
| `record-deployment` | Pact Broker | Records deployed version |
| `record-undeployment` | Pact Broker | Records version no longer deployed |
| `can-i-deploy` | Pact Broker | Evaluates compatibility evidence for version/environment |

**The Broker is a ledger and compatibility evaluator, not a deployment controller.** Never use Broker commands as a rollback mechanism.

## 4. General Rollback Workflow

```mermaid
flowchart TD
    A[Detect incident in new version] --> B[Freeze or stop rollout]
    B --> C[Identify actually running image/version]
    C --> D[Select known previous version]
    D --> E{Is old version compatible with current data and services?}
    E -->|No or unclear| F[Evaluate migrations, events, and recovery options]
    F --> E
    E -->|Yes| G[Execute workload rollback]
    G --> H[Verify pods, readiness, traffic, and smoke tests]
    H --> I{Is actual state stable?}
    I -->|No| J[Continue mitigation / fallback recovery plan]
    I -->|Yes| K[Update deployment records in Pact Broker]
    K --> L[Re-check compatibility matrix]
    L --> M[Monitor and document incident]
```

Order matters:

1. Identify the incident and halt rollout expansion.
2. Gather actual running versions, rather than reading manifests alone.
3. Identify a stored, deployable rollback version.
4. Check compatibility with data schemas, events, and current consumer/provider versions.
5. Execute rollback on the deployment platform.
6. Confirm all instances/traffic reached the desired state.
7. Update Pact Broker deployment records to match actual state.
8. Re-run required compatibility checks and keep monitoring.

During severe incidents, restoring traffic may take priority. Still, deployment records must be updated as soon as runtime evidence is clear so stale Broker state does not linger. Recording prematurely carries equal risk.

## 5. Identifying the Actually Running Version

A version string is useful only if it links back to the built artifact. In Java/Spring, embed build identity into the image and application.

A solid identity set can include:

- Full Git commit SHA.
- Build ID or release identifier.
- Immutable container image digest.
- Application name/pacticipant.
- Build timestamp and provenance.
- Runtime environment.

Example image metadata:

```text
Application: InventoryService
Git commit: 4f2c301a...
Build ID: inventory-2026.12.12.184
Image: registry.example.test/inventory@sha256:abc123...
Pact version: 4f2c301a...
```

Never rely solely on `latest` or `production` tags, as tags can be reassigned to different images. Image digests and commit SHAs identify exact artifacts to restore.

### 5.1. Exposing Build Identity in Spring Boot

Spring Boot can expose build info via the Actuator info endpoint or a protected internal endpoint. Example Gradle configuration generating build info (details depend on project plugins/versions):

```groovy
springBoot {
    buildInfo()
}
```

And the application can query `BuildProperties`:

```java
import org.springframework.boot.info.BuildProperties;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class BuildIdentityController {

    private final BuildProperties build;

    BuildIdentityController(BuildProperties build) {
        this.build = build;
    }

    @GetMapping("/internal/build-identity")
    BuildIdentity identity() {
        return new BuildIdentity(
            build.getName(),
            build.getVersion(),
            build.getTime()
        );
    }
}

record BuildIdentity(
    String application,
    String version,
    java.time.Instant buildTime
) {}
```

This example assumes build metadata is generated and the endpoint is exposed strictly per internal policy. `BuildProperties.getVersion()` is trustworthy only if the pipeline stamped an immutable version, such as commit SHA/build ID, rather than a generic value like `SNAPSHOT`.

Identity endpoints must never leak secrets, sensitive environment variables, connection strings, or unnecessary internals. You can expose it via Actuator with restricted access instead of adding a new endpoint.

### 5.2. Observe All Pods, Not Just One Instance

During a rolling deployment, pods may run multiple versions simultaneously. A single load-balancer request returns one pod's version; that does not prove all replicas switched.

Aggregate:

- Desired image of the workload.
- Actual image ID/digest on each pod.
- Build identity reported by each instance.
- Readiness status and available replica count.
- Traffic distribution or service mesh routing.
- Background jobs/workers/consumers still running old versions.

If InventoryService runs an HTTP API and a Kafka consumer in the same deployment, verify both web pods and worker pods. Update the Broker only once you know **which versions actually remain active in the environment**.

## 6. Recording the Actual Version After Rollback

Suppose production initially ran I-302. The team rolls back to I-298 and confirms all replicas run I-298's image digest.

Then, for example:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"
```

If I-302 was previously recorded as deployed and is now no longer running:

```bash
pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

Exact ordering and whether both calls are needed depend on your deployment model and how your Broker tracks concurrent versions. For rolling/canary deployments, multiple coexisting versions may need to be recorded during transition. **Never undeploy old or new versions based merely on rollout intent; base it on actual state.**

### 6.1. Rollback Does Not Create a New Application Version

If rolling back by running the exact artifact I-298 again, the application version remains I-298. Redeploying may constitute a new deployment event in environment history, yet you should not invent a new application version like `I-298-rollback-2` if the binary has not changed.

If code/config packaging changes produce a new artifact, assign a new version and evaluate it as a new build. External runtime configuration must also be traced if it alters behavior; never attach an old binary's label to a fundamentally altered code/config combination without provenance.

### 6.2. Do Not Record Release Names If the Broker Uses Commit Versions

If consumer/provider verification published version `4f2c301` while the deployment record uses `v2.8.1`, the Broker may treat it as a different application version. Maintain a uniform versioning policy across:

- Publishing Pacts.
- Publishing provider verification results.
- Building images.
- Rollback/deploy.
- `can-i-deploy`.
- `record-deployment`/`record-undeployment`.

If you want to use release versions, ensure **all pipelines** use that identical identifier or maintain an explicitly managed mapping. Never let individual pipelines pick different version strings.

## 7. Checking Compatibility Before Rollback

A prior version having worked well once does not mean it is compatible with the entire current system. While the new version ran, other services may have upgraded, the database may have changed, or new message schemas may have been emitted.

Example:

```text
InventoryService I-298:
  compatible with OrderService O-100

InventoryService I-302:
  added response field expiresAt
  published event version 2

OrderService O-110:
  now depends on expiresAt

ShippingService S-210:
  now supports only event version 2
```

Rolling InventoryService back to I-298 may leave O-110 missing `expiresAt` and ShippingService unable to receive event version 2. Checking only health endpoints might report the service healthy while business integration breaks.

Before rolling back, examine:

- Deployed/released consumer versions.
- Provider verification results of the old version.
- Pact content required by current consumers.
- Event/message schema versions currently published and consumed.
- Database schema and data written by the new version.
- Other services deployed while the new version was active.
- Compatibility of APIs, events, and side effects.

### 7.1. Using `can-i-deploy` to Evaluate a Rollback Version

If version I-298 was published and has verification history, you can ask the Broker whether that version has sufficient compatibility evidence with the current environment:

```bash
pact-broker can-i-deploy \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --to-environment "production"
```

This is a CLI example. URL/token come from a CI secret store; flags and authentication must match your CLI version.

This command does not run integration tests or evaluate database migrations. It checks compatibility evidence known to the Broker for version I-298 and application versions associated with production. If the Broker lacks deployment records or verification results, the outcome may be missing evidence rather than certain implementation incompatibility.

**Never skip `can-i-deploy` simply because I-298 ran in production previously.** Surrounding environments may have changed since then.

### 7.2. If `can-i-deploy` Reports FAIL or UNKNOWN

- **FAIL:** contract mismatch evidence exists between the rollback version and a related version. Investigate before bringing the old version back.
- **UNKNOWN/insufficient evidence:** the Broker lacks sufficient info or verification. Supply missing evidence or perform manual assessment per incident policy.
- **PASS:** contract relationships evaluated by the Broker have sufficient compatibility evidence; still verify data migrations, runtime, and infrastructure.

Never turn UNKNOWN into PASS by recording a deployment prematurely before rollout. A deployment record is not a verification result.

## 8. Rollback and Database Migrations

A major risk is **old code failing to read a new schema**.

For instance, I-302 renamed column `reservation_status` to `status_code` and dropped the old column in a migration. Rolling the binary back to I-298 still querying `reservation_status` lets the app start, yet requests fail.

A common strategy is **expand-contract**:

1. **Expand:** add the new schema while retaining the old schema.
2. Deploy code capable of reading/writing across the compatibility phase.
3. Migrate/backfill data.
4. Shift traffic and confirm old versions no longer need the old schema.
5. **Contract:** drop the old schema only once no application requires it.

While rollback remains possible, migrations should be designed so previous code can still run. If a migration destroyed data or dropped fields, a dedicated data recovery plan is required; binary rollback alone is insufficient.

### 8.1. Migrations Are Not Always Safely Reversible

Some migrations cannot be reversed safely, such as:

- Merging two fields while discarding original data.
- Changing currency units or rounding without keeping raw values.
- Dropping populated tables/columns.
- Changing encryption/hashing so reverse reading fails.
- Transitioning business state under new rules.
- Emitting unrecallable messages/events.

In these cases, **roll forward** (fix via a new version) may be required instead of rolling back. Decisions must rest on data compatibility, not merely whether the old image still exists in the registry.

### 8.2. Be Careful with Events and Outboxes

If I-302 already published `ReservationCreated` version 2 events, rolling the producer back to I-298 does not recall events already in Kafka. Consumers may still read them post-rollback or on replay from older offsets.

Determine:

- Are v2 events still within retention?
- Can old consumers read v2 events?
- Does the new version's outbox still have pending records?
- Can the old publisher safely emit old-schema events after rollback?
- Is dual-read/dual-write needed during transition?
- Do idempotency keys and event IDs retain meaning across rollback?

Pact message verification checks payload compatibility, yet does not guarantee already-emitted events can be recalled or replayed safely.

## 9. Rolling Deployments and Multiple Concurrent Versions

Not every rollback switches instantaneously from I-302 to I-298. In a rolling update:

```text
Time T0:
  5 pods I-302

Time T1:
  3 pods I-302
  2 pods I-298

Time T2:
  5 pods I-298
```

At T1, both versions may serve traffic. Recording only I-298 at rollback start omits I-302 still running. Keeping only I-302 until T2 also hides the transitional state.

Depending on your environment model and Broker capabilities, record multiple concurrently deployed versions during rollout. Once a version stops running, record its undeployment. What matters is that environment metadata reflects **versions actually present**, at the granularity required by your workflow.

### 9.1. Canary and Blue/Green

With canary:

```text
90% traffic -> I-298
10% traffic -> I-302
```

Both versions run and can affect consumers. A canary rollback must confirm I-302 stopped taking traffic and its instances were removed before recording completed undeployment.

With blue/green, two deployments may coexist while only one color takes traffic. Teams must decide whether recording follows “deployed” or “actively serving traffic” and apply that consistently. If the Broker environment reflects only serving versions, ensure standby versions are not misread as active; if recording all deployed artifacts, evaluate the impact on the compatibility matrix.

Never use one convention in the deploy pipeline and another in the rollback pipeline.

## 10. Verifying the Actual Version on Kubernetes

Illustrative observation commands (not executed in this lesson):

```bash
kubectl get deployment inventory-service -n production \
  -o wide

kubectl get pods -n production \
  -l app=inventory-service \
  -o wide
```

To inspect the declared image in the deployment:

```bash
kubectl get deployment inventory-service -n production \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
```

To inspect runtime image IDs on each pod:

```bash
kubectl get pods -n production \
  -l app=inventory-service \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

These commands inspect desired image and runtime image ID; container selection, namespace, labels, and output format must match the real workload. With multi-container pods, inspect the application container specifically, not just sidecars.

### 10.1. Do Not Confuse Image Tag with Image Digest

An output like:

```text
registry.example.test/inventory:release-2.8
```

only indicates the referenced tag. Tags can be overwritten. A digest:

```text
registry.example.test/inventory@sha256:...
```

identifies exact image content. On rollback, use the digest saved in the release manifest/provenance to avoid pulling the wrong image due to tag drift.

### 10.2. Wait for Rollout and Check Readiness

Example:

```bash
kubectl rollout status deployment/inventory-service \
  -n production
```

This command succeeding only confirms the rollout controller met its condition; additional application checks, smoke tests, and traffic verification are needed. A readiness probe can pass while a business endpoint fails or consumers miss events.

Post-rollback, observe:

- Desired/available/ready replicas.
- Pod restarts and crash loops.
- Build identity from each instance.
- HTTP 5xx/latency/error rate.
- Kafka consumer lag, publish/consume failures.
- Database errors and transaction failures.
- Business metrics such as successful reservation counts.

Only once actual state is sufficiently stable should Broker records update per convention.

## 11. Rollback in GitOps

If using Argo CD, Flux, or another GitOps system, **Git is the source of desired state**. Direct Kubernetes edits may be reconciled right back to the new image by the controller.

Proper workflow is typically:

1. Identify the commit/manifest representing the rollback version.
2. Update the GitOps source under emergency procedure.
3. Merge/approve per emergency policy if required.
4. Wait for controller reconciliation.
5. Verify actual workloads and image digests.
6. Verify traffic/health.
7. Update Pact Broker records.
8. Document the incident and plan the fix on the main branch.

If performing a manual rollback outside GitOps, promptly resynchronize the source of truth. Otherwise, the controller may redeploy the faulty version minutes later.

A temporary rollback via `kubectl rollout undo` is not evidence that GitOps desired state changed. Broker records do not fix GitOps repositories either.

### 11.1. Who Owns Recording Broker Deployments?

Place the record step in the **deployment pipeline** or release controller after observing actual state. Never let Pact provider test jobs record deployments just because tests passed; provider verification and deployment are distinct events.

For emergency rollbacks, incident automation/pipelines should record the version after confirming rollback success. If operators execute manually outside pipelines, the incident runbook must include updating the Broker with an accountable owner and evidence.

## 12. Rollback and Pact Broker: Sequence of Record Updates

An example initial state:

```text
Pact Broker environment: production

InventoryService:
  I-302 deployed

OrderService:
  O-110 deployed

ShippingService:
  S-210 deployed
```

After incident and successful rollback:

```text
Runtime observation:
  InventoryService pods: all I-298
  I-302: no active instances

Desired state:
  InventoryService I-298

Broker target state:
  InventoryService I-298 deployed
  InventoryService I-302 undeployed
```

Illustrative commands:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"

pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

If your organization's CLI/API workflow requires a different order, follow documentation for your version and avoid long intervals recording an inaccurate state. Some rollout workflows record the new version first and then undeploy the old version; rollbacks update accordingly once actual state transitions.

### 12.1. What if the Faulty Version Was Never Recorded as Deployed?

A pipeline may record deployment only after rollout completes. If I-302 failed before that point, the Broker may never have recorded I-302 as deployed. In that case, there is no need to record undeployment for a nonexistent deployment record; simply verify Broker state and record I-298 when it is genuinely running.

Do not fabricate history just to balance record/undeploy command counts. Inspect stored Broker state or deployment history to know what action is needed.

### 12.2. What if Old and New Versions Are Both Still Running?

During a partial rollback or canary, do not undeploy I-302 until it genuinely has zero instances/traffic per environment definition. Record deployed versions using multi-version-capable workflows, updating as each instance group transitions.

## 13. Release and Deployment Are Not Identical

Pact Broker distinguishes versions **deployed** into an environment from versions **released** to users/customers under an appropriate distribution model.

- **Deployment:** the team controls the runtime environment and can observe running versions.
- **Release:** an artifact published for others to use; the organization may not know every customer runtime instance.

If InventoryService is a SaaS application operated by the team, recording deployments per environment like staging/production fits well. If an SDK/service artifact is distributed for customers to self-deploy, recording releases may be more appropriate.

A deployment rollback does not necessarily mean an old release artifact was “recalled”. Organizations must pick the Broker operation matching their distribution model rather than substituting deployment records for release records.

## 14. Provider Verification Is Not a Deployment Record

A provider version can verify all Pacts yet never be deployed. Conversely, a version might deploy under an emergency procedure without complete verification evidence.

| Event | Evidence created |
|---|---|
| Consumer Pact test PASS | Consumer generates a Pact from real interactions |
| Provider verification PASS | Provider version satisfies verified Pact content |
| `can-i-deploy` PASS | Broker holds sufficient compatibility evidence for relevant environment/versions |
| Deployment succeeded | Workload deployed per runtime criteria |
| `record-deployment` | Broker notified that version is deployed |
| Rollback succeeded | Workload reverted to old version per runtime criteria |
| `record-undeployment` | Broker notified that version is no longer deployed |

Never publish a PASS verification result for an old version just because it previously ran in production. Never record deployment for a new version just because verification PASSed. Each step must match real events.

## 15. When Rollback Alters the Compatibility Matrix

Suppose pre-incident state was:

```text
OrderService O-110 requires Pact P7
InventoryService I-302 verifies P7 PASS
ShippingService S-210 requires event contract E4
InventoryService I-302 emits E4
```

However, I-298 only supports Pact P6 and event E3. Rolling back to I-298 may put the system into an incompatible state with O-110/S-210.

Options then include:

- Roll back consumer O-110 or ShippingService S-210 to versions compatible with I-298, if safe.
- Keep the new provider version and roll forward with a hotfix.
- Deploy an intermediate provider version satisfying both old and new consumers.
- Temporarily divert traffic or disable the new feature via a compatibly designed feature flag.
- Choose another recovery plan if data/events changed irreversibly.

Pact Broker surfaces **contract compatibility**, yet incident response decisions still require operational and business context. A safe rollback must be compatible with **versions actually running right now**, not just versions running at the time of the prior release.

## 16. Consumer Rollbacks Also Require Updating Records

If OrderService O-110 is rolled back to O-104, verify:

- Has O-110 genuinely stopped running?
- Are any pods/jobs/consumer groups still using O-110?
- Is O-104 compatible with the current InventoryService?
- Were messages published by O-110 that O-104 cannot understand?
- Does Pact Broker record O-110 and O-104 in production?

Once O-104 is genuinely deployed and O-110 is no longer deployed, record the corresponding versions:

```bash
pact-broker record-deployment \
  --pacticipant "OrderService" \
  --version "O-104" \
  --environment "production"

pact-broker record-undeployment \
  --pacticipant "OrderService" \
  --version "O-110" \
  --environment "production"
```

Do not update only provider records. Pact Broker tracks both consumer and provider pacticipants; which consumer versions are deployed also affects selectors and compatibility decisions.

## 17. Canary Rollbacks and Multiple Versions Actually Running

With canary, some traffic may still reach the faulty version during rollback:

```text
Before rollback:
  80% I-298
  20% I-302

During rollback:
  95% I-298
   5% I-302

After rollback:
  100% I-298
```

As long as I-302 still receives traffic, it can cause errors. Never record undeployment prematurely merely because traffic share shrank. Confirm instances are removed from services/routes and no background workers remain processing.

With blue/green:

- Blue I-298 may be serving traffic.
- Green I-302 may be deployed without serving traffic.
- If traffic switching fails and reverts to blue, record versions per the team's chosen deployment environment definition.
- If the Broker environment tracks **every deployed version**, green may stay marked deployed until workload teardown; if tracking actively serving versions, policy must specify handling explicitly.

Never let pipelines interpret “deployed” differently. One job recording every provisioned pod while another records only traffic-serving versions makes the Broker matrix hard to interpret.

## 18. Post-Rollback Checks: Runtime and Business

After workloads report ready, run appropriate checks:

**Health/readiness:** application started, dependencies connected, and instances admitted to traffic.

**Build identity:** runtime endpoints/metadata show the exact commit/image digest I-298 across all in-scope instances.

**Smoke tests:** key operations like creating, reading, and canceling reservations behave properly.

**Contract-sensitive flows:** exercise consumer/provider paths tied to I-298's verified Pacts.

**Message processing:** check producer publishing and consumer handling of old/new messages, consumer lag, and dead-letter queues.

**Data integrity:** check database migrations, row counts, business state, and zero recent data loss.

**Observability:** error rates, latency, retries, restarts, and business metrics returned within thresholds.

Not every incident requires rerunning the entire test suite before recovery. Still, minimum criteria must be defined in the runbook to know when rollback qualifies as complete and when Broker records update.

## 19. Example Runbook for InventoryService

Scenario: after deploying I-302, `5xx` rate spikes; prior build I-298 is identified as the stable artifact.

### Phase A — Identify

1. Declare incident and halt I-302 rollout.
2. Record timestamp, deployment ID, image digest, commit SHA.
3. Inspect all replicas, workers, and traffic to determine actual versions.
4. Determine whether running consumer/provider versions depend on new fields or events from I-302.
5. Check whether migrations ran and new events were published.

### Phase B — Assess Rollback

1. Verify image I-298 still exists in the registry with exact digest.
2. Verify I-298 can read the current schema/database.
3. Check whether I-298 is compatible with deployed OrderService/ShippingService versions.
4. Run `can-i-deploy` for I-298 to production if Broker data is sufficient.
5. If compatibility/data is unclear, decide to roll forward or coordinate per incident policy.

### Phase C — Execute

1. Update GitOps/Helm/deployment source to artifact I-298.
2. Wait for controller rollout.
3. Verify all replicas actually run digest I-298.
4. Verify traffic left I-302.
5. Run smoke tests and check errors/latency.
6. Confirm message consumers and background jobs no longer unintentionally run the new version.

### Phase D — Synchronize Broker

1. Confirm actual version I-298 is the version considered deployed.
2. Record I-298 deployed to production.
3. Record undeployment of I-302 once I-302 is no longer deployed per policy.
4. Verify Broker displays appropriate version/environment state.
5. Re-run relevant compatibility checks for upcoming deployments.

### Phase E — Close Incident

- Save before/after versions, image digests, and timestamps.
- Document rollback reason, any Pact mismatches, and migration/event impact.
- File bug-fix issues and plan branch verification.
- Retain necessary artifacts and logs with secrets scrubbed.
- Monitor the post-rollback environment for the prescribed window.

## 20. Illustrative Commands: Check, Rollback, and Record

The following commands illustrate concepts only; placeholders must be replaced with verified values from your real environment.

**1. Inspect current version in Pact Broker:**

```bash
pact-broker describe-version \
  --pacticipant "InventoryService" \
  --version "I-302"
```

**2. Check compatibility of rollback version:**

```bash
pact-broker can-i-deploy \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --to-environment "production"
```

**3. Roll back workload** using platform mechanisms, e.g., Kubernetes if not using GitOps or coordinated with GitOps source:

```bash
kubectl rollout undo deployment/inventory-service \
  -n production

kubectl rollout status deployment/inventory-service \
  -n production
```

`rollout undo` relies on ReplicaSet history and does not replace checking image digests/commits. In GitOps, update the source of truth so the controller does not redeploy the faulty version.

**4. Once actual runtime confirms I-298:**

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "I-298" \
  --environment "production"
```

**5. When I-302 is genuinely no longer deployed:**

```bash
pact-broker record-undeployment \
  --pacticipant "InventoryService" \
  --version "I-302" \
  --environment "production"
```

**6. Re-verify environment info** via Broker UI/API or commands describing environment/versions supported by your installed CLI version. Never infer the record is right merely because the command exited 0; verify persisted data against runtime.

## 21. Automating Recording Without Writing False State

Pact Broker commands can be integrated into deployment pipelines. However, execution conditions must rely on **rollout evidence**, not merely the status of having submitted a deploy command.

A generalized logic:

```text
deploy(version):
  verify can-i-deploy(version, target environment)
  deploy workload
  wait for rollout
  inspect actual running instances
  run health and smoke checks

  if actual state is stable and matches version:
      record-deployment(version)
      record-undeployment(old versions no longer running)
  else:
      do not claim deployment success
      trigger recovery/incident path
```

For rollback:

```text
rollback(targetVersion):
  verify target artifact and compatibility
  restore targetVersion in deployment source
  wait for runtime transition
  inspect all active instances and traffic

  if actual state is targetVersion:
      record-deployment(targetVersion)
      record-undeployment(failed versions no longer running)
  else:
      report partial/mixed state
      keep records aligned with observed deployment policy
```

`record-deployment` and `record-undeployment` handlers must implement idempotent retries per CLI/API capabilities. If a job times out after the Broker command succeeded yet before receiving a response, read back Broker state before retrying or declaring failure. Avoid updating records with a version taken from a stale pipeline variable after manual rollback.

### 21.1. Separating Deploy Permissions and Record Permissions

The deployment controller holds permission to modify workloads. The Broker token holds permission to write deployment metadata. Two identities or a properly scoped job can be used; avoid giving full Broker admin tokens to every application container.

Credentials should:

- Come from a secret manager/CI secret store.
- Be scoped to exact pacticipants/environments if Broker supports corresponding RBAC.
- Never be printed to logs.
- Support rotation/revocation.
- Never live inside Pact artifacts or image layers.

## 22. Rollback When Multiple Applications Deploy in the Same Release

One release might upgrade both OrderService and InventoryService. If an incident occurs, rolling back InventoryService alone may not suffice.

Example:

```text
Before release:
  OrderService O-104
  InventoryService I-298

After release:
  OrderService O-110
  InventoryService I-302

Rollback only InventoryService:
  OrderService O-110
  InventoryService I-298
```

If O-110 requires Pact P7 which I-298 does not satisfy, the post-rollback state remains incompatible. A **paired or ordered rollback plan** is needed:

- Roll back both services to O-104/I-298 if safe.
- Or keep I-302 and roll forward with a hotfix.
- Or deploy an intermediate provider satisfying both old and new consumers.
- Or disable the consumer feature if a compatibly designed feature flag exists.

Pact Broker helps evaluate each version against related versions, yet does not choose a multi-service rollback strategy automatically. Incident commanders/service owners must coordinate.

## 23. Common Mistakes When Recording Versions After Rollback

| Mistake | Consequence | How to avoid |
|---|---|---|
| Recording old version right at rollback start | Broker reports version not yet running | Wait for actual runtime confirmation |
| Editing Git manifest only without checking pods | Desired state right, runtime still faulty version | Read image digest and build identity per instance |
| Forgetting to undeploy faulty version | Broker thinks faulty version still runs | Record undeployment once version is no longer deployed |
| Undeploying too early in canary | Drops a version still taking traffic | Verify routes/instances first |
| Using floating tags like `latest` | Actual binary unknown | Use immutable commit SHA/digest |
| Recording release string differing from Pact publish version | Broker cannot link evidence | Standardize one application version convention |
| Binary rollback after destructive migration | Old app fails to read database | Check expand-contract/backup/restore |
| Ignoring upgraded consumers | Old provider breaks current contract | `can-i-deploy` and compatibility matrix |
| Checking health endpoint only | Business APIs/messages still broken | Smoke, contract-sensitive, and data checks |
| Treating `record-deployment` as rollback | No workload changes | Execute deployment via platform controller |
| Recording deployment when CI job merely submits request | Broker misses actual outcome | Wait for rollout and observe runtime |
| Failing to handle parallel running versions | Environment record incomplete or wrong | Record all versions per deployment policy |
| Failing to update Broker after manual rollback | `can-i-deploy` relies on stale state | Incident runbook mandates recording step |
| Recording a fake PASS for old version | Corrupted compatibility evidence | Publish verification results only from real verifier |

## 24. Post-Update Verification in Pact Broker

After rollback, confirm three layers of data:

**Runtime:**

- Do pods/instances have the exact image digest and build identity?
- Are any workers or consumer groups still running the faulty version?
- Does traffic still reach the rolled-back version?
- Do health and smoke tests pass?

**Pact Broker:**

- Is the pacticipant name exact?
- Does the recorded application version match runtime version?
- Is the environment the exact production/staging target?
- Was the stopped version undeployed per policy?
- Are multiple versions running while records show only one?
- Do verification results still attach to the exact provider version/content?

**Compatibility:**

- Does the rollback version satisfy consumer versions currently deployed?
- Does a consumer rollback satisfy current provider versions?
- Are new pending/WIP Pacts still failing?
- Is verification evidence missing for any version pairs?
- Does `can-i-deploy` for the next deployment use accurate environment state?

Never try to make the Broker matrix look “clean” by wiping history or publishing fake verification results. The goal is preserving an honest ledger so future decisions rest on solid ground.

## 25. Practice Exercise: Updating the Environment After Rollback

Suppose initial state is:

```text
Pact Broker / production:
  OrderService O-110
  InventoryService I-302
  ShippingService S-210

Runtime:
  OrderService O-110
  InventoryService I-302 (5 pods)
  ShippingService S-210
```

InventoryService I-302 exhibits rising 5xx errors. The team decides to roll back to I-298.

**Q1 — Immediately after issuing the rollback command, should the Broker record I-298 deployed?**

No. Submitting a command does not prove pods run I-298 or traffic switched. Wait to observe rollout and runtime.

**Q2 — While rollout has 3 pods I-302 and 2 pods I-298, what should be recorded?**

Per environment policy, reflect both versions if both are considered deployed. Do not undeploy I-302 while it remains active.

**Q3 — Once all 5 pods run I-298 and I-302 receives zero traffic, what should be done?**

Record I-298 deployed; record undeployment of I-302 per workflow. Verify Broker state after updating.

**Q4 — `can-i-deploy` I-298 reports FAIL against OrderService O-110. Can it be ignored because I-298 worked well previously?**

No. O-110 may have changed contracts while I-302 was deployed. You must roll back the consumer, roll forward the provider, or coordinate another version.

**Q5 — I-298 cannot read the new database schema. Can Pact Broker resolve this?**

No. Pact Broker evaluates contract evidence; database migrations and data recovery must be assessed separately. If schema is incompatible, binary rollback may be unsafe.

**Q6 — I-302 was never passed to `record-deployment` because rollout failed midway. Must `record-undeployment` I-302 run?**

Not automatically. Check Broker state; only undeploy a deployment record that actually exists and a version genuinely no longer deployed per policy.

**Q7 — After rollback, should a new application version named `I-298-rollback` be created?**

No if re-running the exact artifact I-298. Keep application versions immutable; deployment history captures the redeployment event.

## 26. Rollback and Actual-Version Recording Checklist

- [ ] Note the provider/consumer pacticipant and application version causing the incident.
- [ ] Determine actual runtime version via commit/build identity and image digest.
- [ ] Halt or bound rollout before deciding on rollback.
- [ ] Verify rollback artifact still exists with exact digest.
- [ ] Check `can-i-deploy` for the rollback version to target environment if applicable data exists.
- [ ] Assess deployed/released consumer/provider versions.
- [ ] Check database migrations and old-code compatibility.
- [ ] Check published events/messages, retention, outboxes, and replay.
- [ ] Update source of truth in GitOps/Helm/deployment controller.
- [ ] Confirm actual runtime post-rollback, not merely desired manifests.
- [ ] Inspect all pods, workers, canary/blue-green instances, and traffic.
- [ ] Run readiness, smoke, data integrity, and contract-sensitive checks.
- [ ] Record the actually deployed version with exact pacticipant/version/environment.
- [ ] Record undeployment for stopped versions at the proper time and per policy.
- [ ] If multiple versions remain active, reflect that state completely.
- [ ] Never use `latest`, branches, or environments as application versions.
- [ ] Never invent fake new versions when redeploying the exact same artifact.
- [ ] Never write manual PASS verifications to turn the matrix green.
- [ ] Inspect Pact Broker state after updating.
- [ ] Run compatibility gates for subsequent deployments.
- [ ] Log incident details, rollback timestamp, digest, version, and runtime evidence.
- [ ] Revoke/scope credentials used during the incident and scrub secrets from logs.

**Conclusion:** rollback completes only when **workloads actually run the restored version**, data and related services remain compatible, and deployment records accurately reflect environment state. Pact Broker does not perform rollbacks for the deployment platform; it retains version identities and compatibility evidence so future decisions never rely on stale state. Use immutable versions, inspect image/build identities across all instances, check compatibility prior to rollback, and record deployments/undeployments only after actual state is confirmed.
