# Linking Commits, Deployments, Configurations, and Infrastructure Changes

An HTTP 5xx error alert triggers right after a release. In the response channel, someone asks "which commit just went out?", someone else replies "CI/CD shows deploy green," while the on-call engineer sees one group of pods still running the old image. At the same time, a feature flag was toggled on, a load balancer policy was adjusted, and the database is seeing connection count changes. Simply logging "bug from new release" risks rolling back the wrong component and missing the change that actually affected user traffic.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, learners build service incident management capabilities from detection, impact classification, Incident Command organization, investigation, and mitigation through recovery verification. Emergency communications, blameless postmortems, runbook improvements, and response drills all depend on evidence of **what changed in the system, where that change actually took effect, when, and with what outcome**. This lesson in the **Communications and Evidence** chapter teaches how to link source code, release artifacts, runtime configurations, and infrastructure for verifiable investigations.

> **Principle:** "Merged," "built," "deploy job succeeded," "resource updated," and "100% of requests are executing the new change" are **distinct events**. Every claim needs a source, scope, timestamp, and actual runtime state. A change preceding an error is an investigation lead—**not automatic proof of causation**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish commits, pull requests, builds, artifacts, releases, deployments, actual rollouts, configurations, feature flags, and infrastructure changes.
2. Trace provenance from **commit/PR → build & artifact digest → deployment/run → runtime workload**, including multi-commit releases or commits promoted across environments.
3. Attach effective configurations, feature flags, IaC runs, manual operations, and cloud audit events to the **Incident ID**, timeline, and evidence log.
4. Verify that a change **took effect** in the right environment, region, instances, and user cohort—not just relying on pipeline status.
5. Align the change window with symptom onset, distinguishing temporal correlation from causal hypotheses.
6. Log rollback, flag-off, or config-revert decisions with safety conditions, owners, and before/after measurements.
7. Preserve change links and metadata for shift handoffs, proper communications, blameless postmortems, and runbook updates.

## 2. Correctly Identifying Each Type of Change

In a DevOps platform, the path from "engineer writes code" to "users see new behavior" has multiple stages. During incident investigation, name the exact stage accurately.

| Object | What it confirms | What it does **not** confirm by itself |
| --- | --- | --- |
| **Commit** | A change snapshot in SCM, with SHA, author, and commit time | Code was built, deployed, or serving users |
| **PR/MR & merge** | Change was proposed, reviewed/merged into a branch | Commit entered a production image or runtime |
| **Build/pipeline** | A job ran with a specific source revision and build config | Final artifact is what all runtime workloads are running |
| **Artifact/image** | Executable package with version and content ID such as container image digest | Artifact was deployed across all regions |
| **Release** | Set of artifacts/changelogs tagged or approved for release | Release is enabled for all users |
| **Deployment record** | Deploy system ran a release against which targets, with job status | All pods/instances are ready and receiving new traffic |
| **Rollout/runtime state** | Which workloads run which version/digest, and how traffic is routed | A given version caused the symptom |
| **Runtime configuration** | Effective config values on services/pods or versioned config snapshot | Config in Git was accurately applied |
| **Feature flag** | Rules, rollout percentage, and on/off state of a feature | All requests enter the same feature branch |
| **Infrastructure as Code (IaC)** | Desired infrastructure state in repo/plan/apply | Live infra has no drift or out-of-band edits |
| **Cloud/Kubernetes audit event** | Which principal requested a resource change, when, via which API | Change is reflected immediately across the entire data plane |
| **Dependency change** | Version, endpoint, permission, policy, or state changed in a dependency | Impact originated in the failing service's own code |

A commit may contain unbuilt code, while a running image may bundle multiple commits. A release may include libraries, base images, schema migrations, and build settings. Therefore, **never link a failing request directly to the latest commit by time alone** without verifying provenance.

### 2.1. Distinguishing "Happened" Milestones

Example:

| Hypothetical UTC time | Milestone | What to verify |
| --- | --- | --- |
| 09:40 | PR merged | SHA/branch, review, and actual commit set |
| 09:46 | CI build succeeded | Run ID, source SHA, artifact digest |
| 09:51 | CD started rollout | Deployment ID, targets, strategy, owner |
| 09:54 | Rollout job reported complete | Were ready replicas, image digests, and health gates verified? |
| 09:56 | Ingress began routing most traffic to new version | Traffic split/canary, region, actual targets |
| 10:01 | Feature flag enabled for 50% of users | Rule version, audience, evaluation time; not all requests see flag |
| 10:04 | Checkout 5xx metric increased | Query, window, scope, and telemetry timestamps |

A 09:40 commit does not mean impact began at 09:40. Even after "deploy completed" at 09:54, requests may still hit old instances due to draining, caches, sidecars, service discovery, routing, or session affinity. A 50% feature flag may also target by user ID, tenant, region, or request share. Always verify **actual exposure** to the change.

### 2.2. Not Every Change Lives in Git

Potential causes of a behavior change include:

- Toggling a feature flag or adjusting rollout percentage in a feature management platform.
- Editing ConfigMaps, environment variables, secret references, or dynamic configs.
- Changing autoscaling policies, node pools, instance sizes, storage, load balancers, DNS, firewalls, or network policies.
- Rotating certificates/credentials or updating trust stores.
- Running database schema migrations, index changes, parameter groups, or connection pool limits.
- Changing API contracts, quotas, endpoints, or availability in an external dependency.
- Manual edits via UI/CLI creating **configuration drift** outside IaC.
- Automated rollouts of platform components, sidecars, agents, or base images.

A "change search" looking only at application merge and deployment history misses all of these. Search scope must follow the **path of the failing request**, not just the repo owned by the on-call team.

## 3. Provenance Chain from Source Code to Runtime

The goal of change provenance is answering: "Which code/values actually handled requests at the time of failure?" The trace chain needs **reproducible identifiers** and explicit timestamps.

~~~mermaid
flowchart TD
    A["Commit SHA / Pull Request"] --> B["CI build run + source revision"]
    B --> C["Artifact/image digest + build metadata"]
    C --> D["Release manifest + approval"]
    D --> E["Deployment run / target env-region"]
    E --> F["Rollout: version, pods, traffic split"]
    F --> G["Requests & telemetry: version/instance/trace ID"]
    H["Config revision / feature flag rule"] --> F
    I["IaC revision / apply event / cloud audit"] --> F
    G --> J["Incident timeline + Evidence IDs"]
    E --> J
    H --> J
    I --> J
~~~

### 3.1. Why Both Tag and Digest Are Needed

A container image tag like `checkout-api:2.7.1` is human-readable, yet in many registries tags can move or be rebuilt. An **image digest** like `sha256:...` uniquely identifies the exact artifact contents. Whenever possible, capture:

- Registry/repository, image tag, image digest.
- Source commit SHA and build run ID bound to the artifact.
- Build time and base image/dependency provenance if available.
- Environment, region, namespace, workload, and rollout/deploy ID.
- **Actual running container image digest**, which differs from desired image if a rollout hasn't converged.

A digest identifies the **artifact**, not runtime configs, secrets, feature flags, or infrastructure. Two instances with identical digests can behave differently due to config, data, dependencies, or traffic. Record provenance across the chain rather than a single SHA.

### 3.2. One Commit Can Span Many Artifacts; One Artifact Can Hold Many Commits

When CI builds from a branch's source revision, there may be cherry-picks, merge commits, submodules, lockfiles, generated code, or build arguments. Take the **source revision from actual build metadata**, never inferring from `"latest commit on main"` during the investigation.

If a release bundle deploys three services, each needs its own artifact digest. Across multiple regions/clusters, the same release may roll out at staggered times. When only one region fails, asking "did that region receive a different artifact or config?" can be more valuable than reading the entire changelog.

### 3.3. Minimum Traceability Chain for a Change

A change record can take this form:

| Layer | Illustrative data |
| --- | --- |
| Source | Repo `platform/checkout`, PR `#842`, merge SHA `9e3f1a...` |
| Build | CI run `build-3172`, source SHA `9e3f1a...` |
| Artifact | Image `checkout-api:2.7.1`, digest `sha256:abc...` |
| Release | Release manifest `rel-20261014-09` |
| Deploy | CD run `deploy-541` to `prod/sg`, started `09:51Z` |
| Runtime | Workload version `2.7.1`, digest matches artifact; observed serving traffic at `09:56Z` |
| Config/flag | Config revision `cfg-18`; flag `new-payment-routing` enabled 50% in `sg` |
| Incident link | `INC-20261014-042`, evidence `E12`, timeline `T08`, hypothesis `H03` |

All IDs above are **hypothetical**. In practice, never fill in digests, links, or `"first serving"` times without runtime/ingress/telemetry data.

## 4. Reusable Change Evidence Record Template

A record should separate **observed information**, **actual applied state**, and **incident hypotheses**. Never let a change record turn into an unverified causal conclusion.

| Field | Purpose |
| --- | --- |
| `incident_id` and `change_id` | Stable link between incident and change |
| `change_type` | CODE, BUILD, DEPLOY, FEATURE_FLAG, CONFIG, IAC, MANUAL, DEPENDENCY… |
| `what_changed` | Concise human-readable description of the change |
| `source_ref` | Repo/PR/commit, audit event, config revision, or IaC run |
| `build_and_artifact` | Build ID, source SHA, digest, version if applicable |
| `deployment_and_runtime` | CD run, environment/region, rollout status, exposure |
| `event_times_utc` | Merge/build/deploy/start serving/config effective, per available timestamps |
| `captured_at_utc` | When investigator collected the evidence |
| `scope` | Service, cluster, namespace, region, traffic cohort, tenant if any |
| `actor_or_automation` | Who or what executed the change—not assumed culprit |
| `verification_source` | Pipeline link, audit log, runtime query, config snapshot |
| `confidence_and_gaps` | How far evidence is confirmed, what data is missing |
| `related_evidence_ids` | Related metrics, logs, traces, timeline, actions, decisions, and hypotheses |

### 4.1. YAML Example for a Change Source

~~~yaml
incident_id: INC-20261014-042
change_id: CHG-03
change_type: DEPLOY
what_changed: "Checkout API image v2.7.1 rolled out to prod/sg"
source:
  repo: "platform/checkout"
  pr: "PR-842"
  source_commit_sha: "9e3f1a-example"
  build_run_id: "build-3172"
  release_id: "rel-20261014-09"
  deployment_run_id: "deploy-541"
artifact:
  image_tag: "checkout-api:2.7.1"
  image_digest: "sha256:example-digest-from-registry"
scope:
  environment: prod
  region: sg
  workload: checkout-api
event_times_utc:
  merge_at: "2026-10-14T09:40:00Z"
  build_completed_at: "2026-10-14T09:46:00Z"
  deploy_started_at: "2026-10-14T09:51:00Z"
  deploy_completed_at: "2026-10-14T09:54:00Z"
  serving_traffic_from: "2026-10-14T09:56:00Z"
captured_at_utc: "2026-10-14T10:12:00Z"
runtime_verification:
  status: "CONFIRMED_FOR_OBSERVED_INSTANCES"
  reference: "E12: workload imageID plus traffic split"
assumptions_and_gaps:
  - "Not all requests served on canary have been cross-checked yet"
  - "Feature flag and runtime config recorded in separate evidence"
related:
  timeline: [T04]
  hypotheses: [H01]
  decision_ids: [D01]
access: INTERNAL
~~~

This is an **illustrative template**, not a mandatory tool schema. The fake SHAs and digests are intentionally **invalid identifiers**; in production, copy exact values from verified sources. If a field is missing, write `UNKNOWN` or leave blank with an annotation; never fabricate IDs to complete a table.

### 4.2. Distinguishing Change Time from Change Discovery Time

A change may take effect at 09:56 yet the team only finds the audit event at 10:21. Record:

- `effective_at_utc`: time supported by evidence that the change became active at runtime.
- `captured_at_utc`: time the event was opened and saved.
- `recorded_at_utc`: time the Scribe added it to the document.
- `source_time_raw` and original timezone: retain when tools show local time.

Slow log backend ingestion does not alter **when the event occurred**. Conversely, if server clock sync is uncertain, annotate clock skew; never treat cross-host events a few seconds apart as confirmed causal order.

## 5. Linking Commits, PRs, and Builds

On the source-control side, a change may involve multiple PRs, reviews, squashes/cherry-picks, and merges. Investigators must answer three questions:

1. **What code changed?** Repo, PR link, source commit SHA, commit diff, file paths, and stated intent.
2. **Which artifact was built from which source?** CI run, source revision, manifest, dependency lock, digest.
3. **Was that artifact deployed and serving failing traffic?** CD run and workload/traffic state.

### 5.1. Read-Only Git History Query Examples

Sample commands are **read-only**, assuming access to the corresponding repository:

~~~bash
# Inspect commit metadata, changed files, and timestamps.
git show --no-patch --format=fuller <COMMIT_SHA>
git show --stat --format=short <COMMIT_SHA>

# Compare two revisions confirmed from build metadata.
git diff --stat <OLD_REVISION>..<NEW_REVISION>
git log --oneline <OLD_REVISION>..<NEW_REVISION>
~~~

These commands describe the **code diff**, yet cannot tell by themselves which revision production artifacts were built from. If `<COMMIT_SHA>` came from chat and hasn't been matched to a build, mark that source `"verifying"`.

Never run `git log -1 main` during an investigation and assume `"running latest commit"`. Pull the commit from build/artifact metadata, since production may be on an older revision, cherry-pick, or separate release branch.

### 5.2. Commonly Overlooked Details

- **Build flags** can alter behavior with the exact same source SHA.
- Base images, package locks, and dependency resolution can differ if builds are not fully reproducible.
- Database migrations, schema changes, or sidecars deploy through separate pipelines.
- PR merge does not prove all code paths are active: feature flags may disable the new branch.
- A change may be canarying at 5% traffic; check `version` or `flag variant` segments instead of overall aggregates.
- Human-written release notes can omit hotfixes; pipeline artifact manifests and provenance are usually more reliable.

When a PR looks suspicious, write a testable hypothesis: "If the timeout-handling change in commit X causes 5xx, errors should concentrate on instances running image digest Y when calling dependency Z." Then collect per-version metrics/logs/traces to test it, rather than blaming the PR from reading the diff alone.

## 6. Verifying Deployment and Rollout in the Real Environment

A pipeline reporting `SUCCESS` may mean manifests were applied, workflow steps finished, or rollout health gates passed, depending on the tool. Read the exact status semantics and verify **runtime**.

### 6.1. What to Cross-Check

| Source | What to inspect | Example limitation |
| --- | --- | --- |
| CD release/job | Run ID, source/artifact, environment, target, strategy, started/completed | Job success does not guarantee all requests shifted |
| Kubernetes Deployment/ReplicaSet | Desired/updated/available replicas, rollout history, image template | Template can differ from old pods' `imageID` |
| Pod/container state | Image ID/digest, restart count, ready status, node and config refs | Ready does not guarantee business flow succeeds |
| Ingress/service mesh/load balancer | Traffic split, backend endpoints, region/route, weights | New route may not receive exact share if cache/session affinity applies |
| Application metrics/logs/traces | Version/instance labels on real requests | Accurate only for instrumented paths and collected telemetry |
| Synthetic/business checks | End-to-end user journey through target route | One test probe does not represent all cohorts |

### 6.2. Read-Only Kubernetes Command Examples

The snippet below illustrates **state inspection**, not a universal cluster runbook. Replace placeholders with confirmed incident values:

~~~bash
kubectl -n <NAMESPACE> get deployment <WORKLOAD> -o wide
kubectl -n <NAMESPACE> describe deployment <WORKLOAD>
kubectl -n <NAMESPACE> rollout history deployment/<WORKLOAD>

kubectl -n <NAMESPACE> get pods -l app=<APP_LABEL> -o wide
kubectl -n <NAMESPACE> get pods -l app=<APP_LABEL> -o json
~~~

When verifying the running version, inspect `imageID` or container statuses on actual pods, not just the `image` template field. Deployment revision numbers or ReplicaSet history track rollouts yet do not map 1:1 to Git commits; link via artifact digest/build metadata.

Kubernetes events have finite retention, so link or snapshot event/rollout states when appropriate. Do not paste full `-o json` output into the incident document if it holds sensitive configuration data; store safe excerpts in restricted storage.

### 6.3. Canary, Blue-Green, and Rolling Updates

- **Rolling update:** old and new pods coexist; record updated/ready counts and actual traffic.
- **Canary:** only a subset of requests/users hits the new version; track metrics by version/cohort and actual request count.
- **Blue-green:** traffic switches between two environments; record cutover time, routing state, and data/schema correctness.
- **Progressive delivery:** multi-step ramp-ups; each step has its own timestamp, guardrails, and decision/action owner.

If 5xx spikes in a small cohort while the aggregate looks normal, viewing only aggregate charts misses the signal. Conversely, low canary traffic makes error rates noisy; always record denominators and uncertainty.

### 6.4. Rollback Is More Than "Redeploying the Old Tag"

When weighing a rollback, the Technical Lead must evaluate:

- Does the old artifact have a **confirmed digest** and valid recovery path?
- Are database schemas, migrations, and data formats backward-compatible?
- Must configs/flags/secret refs revert alongside, or can they stay?
- Is there state/backlog/transactions requiring reconciliation?
- What are the stop point, rollback-reversal conditions, approver, and mitigation scope?
- By which SLIs/synthetics and for how long will effectiveness be measured?

If code rolls back without reverting config or schema, errors may stay high. **Rollback job complete** is a deployment event; **service recovered per criteria** is a separate assessment backed by real evidence.

## 7. Linking Runtime Configuration and Feature Flags

Many changes ship without deploying a new binary. Teams adjust timeouts, pool sizes, cache TTLs, routing rules, or feature flags and see symptoms immediately after the config takes effect.

### 7.1. Recording Desired Config vs. Effective Config Separately

| Layer | Example | How to verify |
| --- | --- | --- |
| Git config | Repo sets `PAYMENT_TIMEOUT_MS=800` at revision R1 | Diff/config file and commit |
| Configuration service | Revision `cfg-18` published at 10:01 UTC | Audit event, config revision |
| Runtime process/pod | Did live instances load `cfg-18` or stay on `cfg-17`? | Config version metric/log or safe runtime state |
| Routing/feature rule | `new-payment-routing` enabled for `region=sg`, 50% cohort | Flag audit, rule version, evaluated variation by context |
| Observed behavior | Are timeouts higher in `flag_on` traces than other cohorts? | Metrics/traces segmented by version and cohort |

**Config publish time is not necessarily effective time on every instance.** Services may refresh periodically, cache locally, lag on watch events, or read config only at startup. Capture runtime evidence if concluding a cohort actually used the new value.

### 7.2. Never Store Secrets When Comparing Configs

Record **field names, revisions, and semantic meaning of changes**, not raw secrets. Example:

> "Config revision `cfg-18` lowered payment timeout from 1200 ms to 800 ms in sg; value verified via config-version metric; credential contents omitted."

For secret rotations, record secret identifier, version, rotation time, and consuming services if permitted—**never** put secret values in the document. Dumping environment variables or ConfigMaps can expose sensitive data; restrict outputs and capture only safe fields.

### 7.3. Feature Flags Must Include Cohort and Rule Version

A flag showing "ON" may actually be:

- Scoped only to `region=sg`, internal users, or beta tenants.
- Hashed by user ID, account ID, session, or request.
- Gated by prerequisites, percentage rollouts, and fallback variants.
- Evaluated differently at client, gateway, or backend tiers.
- Adjusted across multiple timestamps while client caches delay propagation.

Evidence records should retain **flag key, rule/flag revision, environment, cohort, target percentage, actor, audit timestamp, and observed effective exposure**. When assessing impact, compare error rates by **actual evaluated variant** if instrumentation supports it; never assume `flag_off` and `flag_on` share identical traffic distributions to jump straight to causation.

## 8. Infrastructure: IaC, Audit Logs, and Drift

Infrastructure changes can occur outside application CI/CD pipelines. A network policy, node image, storage class, or autoscaling rule can impact multiple services with zero commits in the app repo.

### 8.1. IaC Traceability Chain

With tools like Terraform, an illustrative traceability path is:

~~~mermaid
flowchart TD
    A["IaC commit / pull request"] --> B["Plan run and expected diff"]
    B --> C["Apply run / actor / approval"]
    C --> D["Cloud API audit event"]
    D --> E["Actual resource: ID, version, properties"]
    E --> F["Runtime impact and telemetry"]
    F --> G["Incident timeline / change record"]
    H["Manual change or drift"] --> D
~~~

Distinguish **plan generated** from **apply executed**, and **apply succeeded** from **actual resources converged to desired state**. An audit event confirms an API call was issued, while downstream systems may still be propagating the change. Out-of-band edits create drift without any matching commit.

### 8.2. Evidence Fields for Infrastructure Changes

| Field | Question |
| --- | --- |
| Resource ID/ARN/UID | Which resource changed? |
| Environment/region/account | Which scope does it belong to and does it touch failing requests? |
| IaC commit/plan/apply ID | Desired state from which version, who approved, when applied? |
| Cloud/K8s audit event | Which actor/automation called the API, what action and result? |
| Before/after properties | Which properties changed; are any secrets requiring redaction? |
| Effective at / observed at | When was the change seen taking effect, when was it recorded? |
| Drift status | Does live state match IaC or was it edited out-of-band? |
| Downstream impact | Which components use the resource and which telemetry shows impact? |

### 8.3. Network Policy Incident Example

Suppose `payments-api` times out calling its datastore. A Kubernetes NetworkPolicy updated at 10:00 UTC while the app deployment did not change. An appropriate change record reads:

> "CHG-NET-04: API audit confirms `payments-egress` policy updated in namespace payments at 10:00 UTC via apply run `infra-331`. Config diff shows egress destination list changed; not yet confirmed whether datastore traffic path is blocked. SRE checking network telemetry, effective policy, and synthetic connectivity checks. Evidence: E21–E23."

This is a **hypothesis to test**. If traces show timeouts yet no network flow/drop logs exist, you cannot conclude the policy is root cause. Compare unaffected namespaces/clusters, inspect effective dataplane rules, and then evaluate causal evidence.

### 8.4. Frequently Overlooked Infrastructure Changes

- Cluster autoscaler or HPA changing replica counts and pod placement.
- Rolling node pool updates or OS/kernel changes.
- DNS record/TTL edits, certificate rotations, or certificate expirations.
- Storage/network throughput limits and database parameter adjustments.
- Load balancer / backend health checks / routing, WAF / firewall rules.
- Quotas, IAM roles/policies, or secret permissions.
- Sidecars, agents, or service mesh components updated outside app releases.
- External provider outages or maintenance with separate schedules and evidence.

Record changes along the **symptom's impact path**, rather than dumping every change across the whole company and adding noise to the investigation.

## 9. Investigation Workflow Linking Changes to Symptoms

The cause does not always lie in the most recent deployment. A sound investigation starts from the measured symptom and **narrows the time window, scope, and candidate changes**, rather than scanning all change history and picking whatever looks suspicious.

### Step 1: Lock Down Symptom Description and Observation Window

Example:

> "From ~10:04 UTC on 2026-10-14, `checkout-api` metrics in `prod/sg` show elevated 5xx, primarily on `POST /checkout`. First bucket with anomalous data is 10:04–10:05 UTC (1-minute bucket); exact timestamp of first error is **undetermined**."

Save metric/log/trace queries and detection times. Without a pre-incident baseline, claiming an "increase" lacks grounding. Record **request count** to avoid reading a 0 error rate when traffic vanished.

### Step 2: Identify What Changed Within the Impacted Area

Collect across tracks:

| Track | Systems to check | Items to capture |
| --- | --- | --- |
| Code/build | Git hosting, CI, artifact registry | Source SHA, PR, build ID, artifact digest, SBOM/provenance if available |
| Release/deployment | CD/GitOps, cluster, platform runtime | Release/run ID, version, rollout phase, healthy replicas, traffic split |
| Config/flag | Configuration service, secrets audit, feature platform | Revision, key/rule version, publish/effective time, cohort |
| Infrastructure | IaC runs, cluster events, cloud API audit | Plan/apply, resource ID, policy diff, actor, drift, and effective state |
| Dependencies | Service catalog, provider status, connectivity tests | Endpoint/version/contract, health/latency, scope-relevant changes |
| Other emergency actions | Change tickets, incident logs, audits | Who changed what, when, why, and scope |

Looking only at changes minutes before an alert is a **starting point**, not a hard cutoff. Changes can take delayed effect via cache TTLs, batch jobs, traffic ramps, warm-ups, migrations, certificate rotations, or lazy config reads on first request.

### Step 3: Normalize Timestamps and Plot Milestones on One Timeline

A table should show:

| UTC time | Type | Description | Source | What is verified? |
| --- | --- | --- | --- | --- |
| 09:54 | DEPLOY | CD job reported complete | E10 | Job status |
| 09:56 | RUNTIME | Traffic routing began shifting to new digest | E11 | Measured exposure by region/cohort |
| 10:01 | FEATURE_FLAG | Rule revision enabled | E12 | Audit event; need to check evaluation |
| 10:04–10:05 | OBSERVATION | 5xx rose in bucket | E13 | Metric scope, not root cause |
| 10:07 | ALERT | Alert triggered | E14 | Monitoring detection |
| 10:09 | INCIDENT | IC declared and classified | D01 | Coordination milestone |

Include full dates and timezones, preferring `YYYY-MM-DDTHH:mm:ssZ`. If a source lacks timezone info or shows clock skew, mark `UNVERIFIED_TIME` and preserve the raw string. Do not force second-level ordering when a source only has 1-minute buckets.

### Step 4: Compare **Change Exposure Scope**

A productive technique is comparing cohorts differing in exposure:

- With vs. without the new image digest.
- With vs. without the new feature flag variant.
- Rolled-out regions vs. unrolled-out regions.
- Services calling the same dependency but outside the recent release.
- Successful vs. failed requests on the same route, load, region, and time window.

Watch out for **confounders**: canary groups may consist of internal users, low traffic, distinct payloads, or different retry behavior. If errors cluster in `flag_on`, write "correlated with flag-enabled cohort" and inspect traces/logs for mechanism; do not immediately declare the flag root cause.

### Step 5: Write Hypotheses with Discriminating Predictions

| Hypothesis | Predicted observation if true | Low-risk check |
| --- | --- | --- |
| H1: New image breaks gateway | Errors rise on instances running new digest even when flag is off | Query errors by image/version and variant |
| H2: Flag rule opens new path to slow dependency | Errors cluster on requests evaluating flag on, with traces hitting new dependency | Compare traces/logs by variant; check rule revision audit |
| H3: Changed network policy blocks dependency | Both old and new versions in namespace fail; anomalous flow/drop metrics | Cross-check audit/IaC, network observability, and independent callers |
| H4: Load surge exhausts pool | Queue, connection utilization, and p95 climb with RPS across cohorts | Compare timestamps, RPS, saturation metrics, and capacity |

A hypothesis is useful only if data can **lower** its credibility. Record refuting evidence alongside supporting evidence.

### Step 6: Make Controlled Mitigation Decisions

The IC may choose rollback, disabling a flag, reducing rollout percentage, or reverting IaC state **before concluding root cause**, based on impact, reversibility, data risk, and authority. Log Decision ID, owner, preconditions, stop triggers, and verification owner.

When a decision bundles multiple actions (e.g., rollback and failover together), log each timestamp separately to know what changed; when effects cannot be disentangled, **explicitly record that as a limitation**.

### Step 7: Re-Measure Post-Action and Update Confidence

Compare identical metrics, labels, and request counts before and after. For failover, check both source and destination regions/paths; for flags, verify **actual evaluation** changed; for configs, verify instances reloaded; for IaC, check effective resource state. An action completing while errors stay elevated is valuable data to retain, not an embarrassment to hide.

## 10. End-to-End Example: Deployment, Feature Flag, and Checkout 5xx

The following scenario is **entirely hypothetical** for practice. The Checkout API in Singapore sees elevated HTTP 5xx. Incident ID is `INC-20261014-042`; `SEV-2` is used purely to simulate impact classification, not as a universal standard.

### 10.1. Initial Change Sources

| ID | Event time UTC | Finding | Supported conclusion at discovery time |
| --- | --- | --- | --- |
| CHG-01 | 09:40 | PR `#842` merged to release branch, commit SHA in Git | Code merged; does not prove production usage |
| CHG-02 | 09:46 | CI run `build-3172` produced new image digest | Artifact built; does not prove runtime exposure |
| CHG-03 | 09:51–09:54 | CD run `deploy-541` to `prod/sg` reported rollout complete | Job reported done; check pod/digest and traffic |
| CHG-04 | 09:56 | Workload/ingress shows ~80% requests hitting new version | Runtime exposure within measured scope |
| CHG-05 | 10:01 | Rule `new-payment-routing` enabled for ~50% target cohort in sg | Audit confirms rule publish; verify actual variant |
| CHG-06 | 10:02 | IaC audit logs an apply adjusting logging/metrics policy | Infra change occurred; checkout link unverified |

The Scribe adds CHG-01…CHG-06 to the incident document's "Recent Changes" section, each row with an Evidence ID and source link. **Never drop CHG-06** just because it is infrastructure, nor crown CHG-03 as root cause simply because deploy was close to error onset.

### 10.2. Signals and Hypotheses

| UTC time | Event | Evidence / assessment |
| --- | --- | --- |
| 10:04–10:05 | Monitoring shows checkout 5xx rising | E20: query with 1-minute bucket and absolute window |
| 10:07 | 5xx alert triggers | E21: alert rule and trigger time |
| 10:09 | IC declares provisional SEV-2, assigns Scribe and Technical Lead | D01 |
| 10:12 | SRE confirms new image digest serving in sg | E22: pod/runtime + traffic exposure |
| 10:14 | Flag audit confirms new rule published at 10:01 | E23 |
| 10:17 | Segmented dashboard shows `flag_on` 5xx ~34%, `flag_off` ~1% in window, with comparable traffic sizes | E24: query, numerator/denominator, window, and selection-bias caveats |

With both groups holding comparable traffic, the aggregate error rate sits around 17–18%, matching a rising aggregate signal. **These percentages are hypothetical figures**, not real data and do not guarantee both cohorts are strictly comparable.

The team forms three hypotheses:

- **H1:** new artifact fails checkout regardless of flag; predicts `flag_off` on new digest also fails heavily.
- **H2:** payment path enabled only by new flag times out; predicts errors concentrate on requests evaluating `flag_on` with traces entering the new branch.
- **H3:** new infra policy drops connectivity or telemetry; predicts callers in the same scope suffer even with flag off.

By 10:19, Technical Lead finds sample `flag_on` traces timing out on the new call; `flag_off` shows many successful requests in the same window. Data **supports H2**, weakens H1 in its `"all requests on new image fail"` form, yet still cannot conclude the external dependency is the ultimate root cause.

### 10.3. Mitigation Decision D02

IC and Payments Lead evaluate options:

| Option | Pros | Risks / checks needed |
| --- | --- | --- |
| Full image rollback | Reverts binary prior to change | May affect other features, schema/config compatibility |
| Disable `new-payment-routing` in `prod/sg` | Targets suspected branch directly with narrow scope | Must verify in-flight transaction handling and propagation time |
| Shift all traffic to another dependency | Isolates failing branch | Must prove idempotency, compatibility, and backup capacity |
| Wait for more telemetry | Keeps system unchanged | Prolongs customer impact |

**D02, 10:20 UTC (hypothetical):** IC approves disabling the flag in `prod/sg` after Payments Lead confirms no duplicate transactions or corrupted states for in-flight requests. Action owner: Feature Platform Owner coordinating with Payments Lead. Verification owner: On-call SRE. Criteria: confirm actual flag evaluation reverts to old branch, 5xx/latency/checkout success return to runbook thresholds, synthetics pass, and no abnormal backlog. If data errors appear or impact worsens, alert IC to activate fallback.

**Decision time** differs from **effective change time**.

### 10.4. Post-Change Results

| UTC time | Milestone | Evidence type |
| --- | --- | --- |
| 10:20 | IC conditionally approves disabling flag | D02, decision log |
| 10:21 | Owner publishes new rule revision | CHG-07, audit event |
| 10:22 | Runtime telemetry shows actual variant reverted to old branch in checked scope | E25, variant query/logs |
| 10:28 | 5xx drops below 1% threshold in initial observation window | E26, identical measurement and denominator |
| 10:38 | 10 minutes of metric stability achieved per simulation criteria | E27, fixed time-range dashboard |
| 10:40 | IC transitions to `MONITORING`, requests backlog reconciliation | D03 |
| 10:52 | Synthetic checkout and backlog checks pass criteria; IC confirms `RESOLVED` | E28, D04 |

The sub-1% threshold and 10-minute window are **learning examples only**. Real systems must use approved SLOs, baselines, and runbooks.

Disabling the flag yielded a favorable outcome in the simulation data, yet does not prove `"only the flag had a bug."` The code branch behind the flag may have hit a slow dependency, faulty retry logic, or misconfigured timeout. The postmortem must examine contributing conditions, rollout practices, and early detection. Retain CHG-03, CHG-05, CHG-06, and any refuting evidence to reconstruct cause fairly.

### 10.5. A Change-to-Incident Summary Record

~~~markdown
## Change evidence — INC-20261014-042

- Symptom: Checkout 5xx elevated in prod/sg, from ~10:04–10:05 UTC.
- Alert milestone: 10:07 UTC, E21; exact impact start time unknown.
- Serving artifact: image digest from build-3172, E22, ~80% traffic at 09:56.
- Flag change: new-payment-routing, new rule revision at 10:01, E23.
- Other infra change: logging policy apply at 10:02, relevance unverified.
- Cohort observation: E24, flag_on shows higher 5xx than flag_off;
  cohorts and denominators must be verified.
- Decision: D02, IC approved disabling flag in prod/sg at 10:20 UTC.
- Effective: E25 confirms old variant at 10:22 UTC in monitored scope.
- Outcome: E26–E28; SLI/synthetics/backlog met example runbook criteria.
- Root cause: UNCONCLUDED; investigating timeout mechanism in new branch.
- Follow-up owner: Technical Lead + Payments SME; postmortem link when ready.
~~~

The summary needs real URLs or reference IDs for each CHG/E/D. Never put placeholders into real communications as if links exist. Facts **discovered only post-incident** must carry `captured_at` so past decisions are not judged with hindsight data.

## 11. Linking Changes to Decisions and Recovery Verification

Finding a change does not automatically prescribe the fix. The IC must distinguish **reversible**, **data-loss risky**, and **specialist approval required**.

### 11.1. Common Impact-Reduction Options

| Measure | Preconditions to verify | Action completion evidence | Service recovery evidence |
| --- | --- | --- | --- |
| Image rollback | Old version/digest available, schema and config compatible | CD job, runtime `imageID`, rollout state | SLIs, synthetics, business success, backlog |
| Disable feature flag | Rule/cohort, propagation, in-flight transactions, fallback effect | Flag audit + actual evaluation | Metrics by variant, user flows |
| Revert config | Prior revision valid, reload behavior, and dependencies | Config audit, effective instance revision | Errors/latency per instance, synthetics |
| Revert IaC | Reviewed plan, live state, resource dependencies | Apply audit, resource properties/effective dataplane | Connectivity and end-to-end app checks |
| Failover | Capacity, data consistency, idempotency, target region/path | Routing state and actual traffic | Source/target SLIs, business transactions |
| Rate limit / degraded mode | Priority traffic, customer scope, and reversal path | Rule version and applied scope | User impact, latency, errors, load |

Not every action is "rollbackable." Database migrations, transaction replays, data edits, or permission switches can have hard-to-reverse consequences. Such decisions must follow organizational authority limits, risk assessments, and approval gates.

### 11.2. Recovery Criteria Must Measure Outcomes, Not Just Changes

A recovery checklist:

1. **Is the target state actually applied?** Image digest, config revision, flag variant, network policy, or actual routing state.
2. **Did errors and latency drop in the same scope?** SLIs with matching filters, traffic counts, baselines, and stability window.
3. **Are users actually completing key flows?** Synthetic transactions, canary, and business success.
4. **Are there backlogs or data inconsistencies?** Queues, retries, dead-letter queues, transactions needing reconciliation.
5. **Were other cohorts/regions impacted by the action?** Check target scope and traffic branches untouched by the change.
6. **Who confirmed and when?** Verification Owner logs evidence; IC locks status per procedure.

A classic trap is `"old image running again, old-region dashboard shows 5xx = 0"` when all traffic was shifted elsewhere. In that case, the result reflects **a scope with almost zero requests**; do not declare users error-free.

### 11.3. Choosing a Check That Separates Causes

When two changes occur close together, reverting both at once makes isolating cause difficult. When safe and feasible, teams can:

- Collect version- and flag-segmented telemetry before intervening.
- Prefer small-scope changes with clear reversal conditions.
- Lock success metrics before acting.
- Check for concurrent confounders like traffic, dependencies, or autoscaling.
- Maintain a UTC log of every action and outcome.

**Never sacrifice safe recovery to run causal experiments on production.** When multiple changes must happen together to save the system, state the limit explicitly: "After changes A, B, and C, errors fell; individual effects cannot be separated." Detailed isolation can wait for safe post-incident testing.

## 12. Handoffs and Communications When Multiple Changes Are Involved

### 12.1. Handoff Package for the Next IC

A concise handoff package should answer:

- Current symptom, severity, impact scope, and latest evidence E.
- Which change IDs are **verified active** at runtime, and which are merely proposed/merged/published.
- Which elements are causal hypotheses, confidence levels, and falsifying checks.
- Active decision D, action owner, stop trigger, reversal plan, and check deadline.
- Where changes reduced impact, and which cohorts/regions remain unverified.
- Contact channels, next update schedule, and audit/log sources nearing retention expiry.

The Scribe should pin one canonical document URL linking to pipelines, Git PRs, flag revisions, IaC plans/applies, and metric snapshots. If a fallback record was used due to primary tool failure, mark which record is authoritative and merge once restored.

### 12.2. Tailoring Messaging to Stakeholders

| Audience | What to communicate | What to avoid |
| --- | --- | --- |
| Response team | Change IDs, rollout status, config/flag/IaC, evidence, and actions | Calling "deploy caused errors" from correlation alone |
| Leadership / business teams | Impact, mitigation progress, risks, decisions needing support, update schedule | Unsourced ETA commitments |
| Customers | Affected feature/region, mitigating vs. recovered status, update schedule | Exposing internal details, secrets, or unconfirmed blame |

Example internal update:

> "10:20 UTC — sg checkout 5xx remains high. We confirmed the new image is serving part of traffic and a routing flag was recently enabled. Segmented metrics show higher errors in `flag_on`, though root cause is unconcluded. IC conditionally approved disabling the flag; owner is deploying and SRE will verify actual variant, 5xx, synthetics, and backlog. Next update 10:30 UTC."

External notices generally only need confirmed impact and handling direction. The Communications Lead logs sent messages, timestamps, approvers, and corrections when needed; never send internal changelogs or sensitive infrastructure details to customers.

### 12.3. Preserving Evidence for Blameless Postmortems

Postmortems need to answer:

- At decision D02, how much did the team know for sure about images, flags, and infrastructure?
- Which telemetry gaps made separating versions and cohorts hard?
- Which pipeline or policy allowed configs/flags to publish too fast or without guardrails?
- Could canary checks have caught the error before broader rollout?
- Did runbooks explain flag/config rollback, runtime state verification, and backlog handling?
- Can commit/build/digest/flag/IaC metadata be automatically attached to logs/traces and alerts?

Expected outputs are concrete system improvements: safe version labels, SLO-based guardrails, approval workflows for data-impacting changes, cohort dashboards, retention-safe audit snapshots, and rollback/flag/infra drills. Never use an audit trail to default to blaming the person who changed a config; humans act within the limits of tools, systems, and information available then.

## 13. Common Pitfalls and How to Fix Them

| Symptom | Consequence | Fix |
| --- | --- | --- |
| Recording only the latest commit | Misses other builds/releases or cherry-picks | Link source SHA via build ID and artifact digest |
| Equating merge with deploy | Wrong user exposure timing | Keep merge, build, deploy, and runtime milestones separate |
| Relying solely on `"CD success"` | Some instances still run old build or receive no traffic | Verify `imageID`, ready state, ingress, and request version |
| Recording image tag without digest | Unknown exact artifact if tag moves | Save tag + digest and provenance |
| Attributing root cause to deploy just because it was near alert | Misses configs, flags, dependencies, or infra edits | Form competing hypotheses and discriminating checks |
| Checking Git only, skipping console/IaC audits | Misses manual edits, autoscaling, policies | Check change management, config/flags, cloud audits, and drift |
| Treating config publish = active on all instances | Wrong impact window | Measure actual config revision / runtime evaluation |
| Disabling flag without checking in-flight transactions | Risks lost/duplicate transactions or inconsistency | Verify idempotency, fallback, owner, and stop trigger |
| Rolling back code while forgetting schema/config | Outage drags on or worsens | Assess state and data compatibility |
| Checking only 5xx on a region that lost traffic | False recovery report | Check source/destination traffic, business success, and synthetics |
| Keeping only dynamic or private change links | Unopenable during postmortem | Save IDs, metadata, snapshots per permissions and retention |
| Overwriting old records as new facts arrive | Loses incident decision context | Add corrections/new decisions with timestamps and sources |
| Dumping ConfigMaps/secrets into broad docs | Sensitive info leak | Keep keys/revisions and access-controlled references |
| Omitting event times and timezones | Misorders changes against symptoms | Separate UTC, source time, `captured_at`/`recorded_at` |
| Deleting evidence contradicting hypothesis | Biased postmortem | Retain supporting/refuting facts and confidence levels |

## 14. Hands-On Exercise: From "Latest Deploy" to an Evidence Chain

### 14.1. Scenario

You are the Scribe for a login incident in a multi-region system. The following sources are **hypothetical data**:

~~~text
08:50 UTC | Git: PR #912 merged, changing request timeout in auth-api.
08:57 UTC | CI: build-980 completed, creating image auth-api:3.4.1.
09:01 UTC | CD: deploy-410 started rollout of auth-api:3.4.1 in region=sg.
09:04 UTC | CD: deploy-410 reported SUCCESS.
09:06 UTC | Flag service: enabled new-auth-flow for 30% sg cohort.
09:08 UTC | Monitoring: /login 5xx increased.
09:10 UTC | Alert engine: error-rate alert triggered.
09:12 UTC | IC: declared incident, assigned SRE and Auth SME.
09:14 UTC | Auth SME: flag_on cohort shows higher 5xx than flag_off on dashboard.
09:16 UTC | Infra audit: security group changed at 09:05,
          scope and relevance unverified.
09:18 UTC | On-call: "Must be the deploy, let's roll back."
~~~

### 14.2. Tasks

1. Create a list of at least **four change IDs**: source/build/deploy, feature flag, and security group; record who knows what from which source.
2. List the **missing links** needed to verify the CI artifact is actually running on pods/instances handling failed requests. Are image digest, source SHA, runtime version, and traffic share needed?
3. Write at least **three competing hypotheses**, each with a prediction if true and a low-risk check.
4. Separate **merge, build, deploy complete, actual serving, flag effective, alert trigger**. Mark any milestone lacking data as needing verification.
5. Draft a brief decision log entry for the IC considering **disabling the flag first**, stating safety conditions, approver, owner, and effectiveness checks. Do not mark the decision approved since the prompt does not state approval.
6. List evidence to save pre/post-intervention to verify login flow recovery. Can 5xx metrics be used alone?
7. Write two sentences for an internal update that **do not assign root cause** to deployment or security group.

### 14.3. Suggested Answer Key

| Change ID | Type | Available evidence | Still to verify |
| --- | --- | --- | --- |
| CHG-01 | Source code | PR #912 merged 08:50 | Exact commit SHA and source revision used by build |
| CHG-02 | Build/artifact | build-980 finished 08:57, tag `auth-api:3.4.1` | Digest, source SHA, base/build metadata |
| CHG-03 | Deployment | deploy-410 started 09:01, SUCCESS 09:04 | Pod `imageID`/ready, actual serving by region, traffic % |
| CHG-04 | Feature flag | new-auth-flow enabled target 30% cohort at 09:06 | Rule revision, evaluated variant, actual effective time |
| CHG-05 | Infrastructure | Security group audit change at 09:05 | Resource/scope, before–after rules, dataplane, and actual traffic |

Hypotheses:

- **H1:** Image 3.4.1 fails all requests hitting the new build. Check 5xx by runtime digest and flag variant. If `flag_off` on the same digest has negligible errors in a representative sample, broad H1 weakens.
- **H2:** Branch `new-auth-flow` fails when enabled. Check metrics/traces by actual variant, route, and user conditions. If errors match across on/off variants after controlling for scope, H2 weakens.
- **H3:** New security group restricts path to a dependency. Check resource ID, rule diff, effective connectivity, and callers/versions on the same network. If failing traffic does not traverse the changed resource, H3 weakens.

**Gaps to log:** missing actual serving time, image digest, rule revision, and effective security group state. `09:04 CD SUCCESS` does not prove 100% of requests run 3.4.1; `09:06 flag publish` does not prove every target received the rule.

**Proposed Decision D02, not yet approved:** "IC is considering disabling `new-auth-flow` in sg provided Auth SME confirms old branch is session-compatible and causes no data errors. Feature Platform Owner executes upon approval; SRE verifies actual evaluation, 5xx by cohort, login success, latency, and retries/backlog. If checks fail or session issues emerge, halt and notify IC." Fill in `decided_at_utc`, approver name, and concrete terms only once an actual decision occurs.

Sample internal update:

> "09:18 UTC — Login HTTP 5xx in region sg is rising; team confirmed a recent deployment, feature flag update, and security group change near symptom onset. Initial segmented data shows higher errors in the flag-enabled cohort, though root cause is unconfirmed; team is verifying runtime scope, evaluating mitigation options, and will update per IC schedule."

### 14.4. Assessment Criteria

A solution meets expectations if it:

- Does not write `"image 3.4.1 is serving all users"` merely because CD reported success.
- Builds a commit/build/digest/runtime chain stating verified status and missing links.
- Includes config/flag/infra and non-Git changes within investigation scope.
- Does not conflate correlation, hypotheses, and causal conclusions.
- Proposes mitigation with owner, scope, safety conditions, and verification metrics.
- Sends emergency notices stating known facts without asserting cause.
- Leaves an evidence package allowing the next shift to reopen sources per granted permissions.

## 15. "Recent Changes" Table Template for Incident Documents

This is a **practical template** to place alongside the timeline and current status. Add system-appropriate columns while keeping one canonical Incident ID.

~~~markdown
## Recent changes — INC-<YYYYMMDD-NNN>

Time convention: UTC; separate source time, effective time, and captured time.

| Change ID | Type | Event/effective time UTC | Scope | Source/ref | Runtime verified? | Hypothesis |
| --- | --- | --- | --- | --- | --- | --- |
| CHG-01 | COMMIT | ... | repo/branch | PR/SHA | N/A | H01 |
| CHG-02 | BUILD | ... | service artifact | CI run + digest | N/A | H01 |
| CHG-03 | DEPLOY | ... | prod/sg, rollout % | CD run | PARTIAL/YES/UNKNOWN | H01 |
| CHG-04 | FLAG | ... | cohort, variant, region | Flag audit/rule rev | YES/UNKNOWN | H02 |
| CHG-05 | IAC | ... | resource ID/region | Apply + cloud audit | YES/UNKNOWN | H03 |

### Open questions
- CHG-03: actual imageID on pods serving failing traffic? Owner / deadline...
- CHG-04: evaluated variant on failing requests or merely published? ...
- CHG-05: did effective policy reach dependency path? ...

### Related decisions
- D01: ... (owner, when locked in, evidence, stop conditions)
- A01: ... (separate started/completed, observed outcome)
~~~

If the table grows long, keep the five likeliest related changes near the top and link to a full change search. **Never strip checked and ruled-out changes** from history: marking `"evaluated, inconsistent with error scope"` with basis prevents other responders from duplicating work.

## 16. End-of-Lesson Checklist

Before handing off or writing a postmortem, verify:

- **Source:** Actual repo/PR/commit SHA and build ID recorded, rather than reading latest main as production revision?
- **Artifact:** Tag and digest, plus source/build provenance sufficient to identify the running package?
- **Deployment:** CD run, release/version, environment, region, start/end, and accurately interpreted status?
- **Runtime:** Pod/instance `imageID`, rollout/ready state, traffic split, and actual cohort exposure?
- **Configuration:** Published revision **and** verified effective value, flag rules/variants/cohorts, with no secrets stored?
- **Infrastructure:** IaC plan/apply, resource ID, cloud audit, and drift or manual changes when relevant?
- **Timestamps:** Merge/build/deploy/serving/flag-effective/alert/incident/`captured_at` separated and UTC-normalized?
- **Evidence:** Change IDs linked to Evidence IDs, timeline, metric/log/trace queries, and decisions/actions?
- **Causation:** Competing hypotheses with verification/falsifying conditions; no causal inference from proximity alone?
- **Safety:** Rollback/config/flag/IaC changes carry proper authority, preconditions, owners, and stop triggers?
- **Recovery:** SLIs, traffic counts, synthetic/business success, backlog, and stability window checked—not just job success?
- **Communications:** Recipients get confirmed scope, update milestones, and zero sensitive details?
- **Postmortem:** Supporting and refuting facts, gaps, discovery times, and point-in-time decisions preserved?
- **Improvements:** Action items to attach version/config metadata to telemetry, improve canary/guardrails, runbooks, and drills?

**Remember:** commits, deployments, configurations, and infrastructure are distinct layers in a change chain. Reliable incident investigation requires knowing **what was written, what was built, what was applied, which requests actually encountered the change, and how symptoms responded**. That evidence chain enables Incident Command to choose controlled mitigations, verify recovery via user outcomes, communicate honestly, and learn from blameless postmortems.
