# Tagging deployments by service, version, and environment

When error rates rise after a change, the first questions are usually: which service just changed, in which environment, and which version is actually handling requests? A pipeline name or a “deployed” note is not enough to connect that change to the application's metrics, logs, and traces.

In Datadog, the trio `service`, `env`, and `version` is the foundation for identifying the context of running software. APM uses `version` to analyze behavior across releases; pipeline records add details about the deployment attempt and when it occurred. Both data layers must be consistent for comparison to be meaningful.

This lesson uses the illustrative service `checkout-api`, environment `prod`, and two versions `2026.11.29-1`, `2026.11.29-2`. Metrics, images, URLs, and deployment data are all examples; they do not represent resources existing in a Datadog account.

## 1. Using the three identity dimensions for their right purposes

| Dimension | Question answered | Illustrative value |
|---|---|---|
| `service` | Which software component is emitting data? | `checkout-api` |
| `env` | Which environment is that component running in? | `prod` |
| `version` | Which software build is handling the work? | `2026.11.29-2` |

Datadog calls consistent use of these three tags Unified Service Tagging. It supports navigating and comparing telemetry by application, environment, and version. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

One consistent set of values must flow across the deployment path:

```text
service = checkout-api
env     = prod
version = 2026.11.29-2
```

Do not embed environment and version into the service name just to distinguish deployments—for instance, creating `prod-checkout-api-2026-11-29-2` for every release. Services sharing the same responsibility should keep a stable identity, with environment and version separated into their own dimensions. APM troubleshooting docs also recommend avoiding embedding environment in the service name to prevent unintended service proliferation. [APM Troubleshooting](https://docs.datadoghq.com/tracing/troubleshooting/)

### Environment is `env`, not a custom substitute label

`environment:production` may be an organization's custom tag, yet it does not replace the role of the reserved `env` tag. If the agreed standard is `env:prod`, all sources must use that value consistently. `prod` and `production` are two values that must be standardized before comparing deployments.

Cluster or region tags like `cluster:commerce-a`, `region:ap-southeast-1` are supplementary context. They do not belong inside `version` if the same artifact deploys to multiple regions. When evaluating regional differences, keep region as a separate dimension and confirm it exists in the queried data types.

### Catalog names must link back to the running service

Catalog provides service owners, documentation, and relationships. The definition for `checkout-api` must match the service identity in telemetry to connect context accurately; changing the display name does not change the tags emitted by the application. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/)

Adding Catalog metadata or linking to a CI page does not attach `version` to requests. Configure `version` at the telemetry-emitting source and verify new data after deployment.

## 2. Distinguishing artifact version from deployment attempt

One artifact can be deployed to staging and then promoted unchanged to production. It can also be redeployed multiple times or restored after a rollback. Therefore, distinguish:

| Information | Meaning | Example |
|---|---|---|
| Version | Software build identifier used to group runtime behavior | `2026.11.29-2` |
| Commit SHA | Source revision used to build the artifact | Full SHA of source revision |
| Artifact digest | Immutable artifact content in registry | Digest of the image actually deployed |
| Deployment ID | Identifier of a single deployment execution | ID managed by deployment system |
| Pipeline/run ID | Automation execution, potentially spanning multiple steps | Build/deploy pipeline run |
| Deployment time | Milestone or window of target environment change | Started, finished per measurement policy |

This is a conceptual separation for data design, not a list of fields automatically present on every Datadog event type. When sending to a specific API, use the exact schema supported by that API.

### Choose versions traceable back to artifacts

A useful convention should ensure:

- Two different code builds never receive the same version within the scope needing distinction.
- On-call responders can trace from version to the related artifact, commit, and pipeline.
- The actual version string emitted at runtime matches the string published in deployment records.
- Values obey constraints of their containers, such as Kubernetes labels or collection path tags.

You can use a release identifier or a stable build identifier. Do not use `latest`, `current`, mutable branch names, or coarse dates if they can point to multiple different artifacts. Reusing `2026.11.29-2` for two images with different contents mixes both builds' behavior in version charts.

Conversely, do not generate versions per request ID, pod UID, or log-emission timestamp. Those values describe individual executions or infrastructure instances rather than grouping data for a software build.

When building from the same commit yet changing dependencies, compiler, or packaged configuration in the artifact, check whether the artifact remains equivalent under the organization's version policy. Commit SHA is important evidence, yet not always a complete identifier of running contents.

## 3. Injecting identity into application processes

With a compatible Datadog SDK, runtime configuration can include:

```text
DD_SERVICE=checkout-api
DD_ENV=prod
DD_VERSION=2026.11.29-2
```

Variables must reach the actual application process emitting traces, not merely the CI job or Agent container. How the SDK loads, starts tracing, and reads variables depends on language and deployment platform. Inspect three layers separately:

1. Which values the pipeline produced.
2. Which values the new process actually received at startup.
3. Which service, env, and version appear in Datadog data.

Successfully reading a manifest only proves configuration intent. Verifying deployment tagging requires inspecting telemetry from the process after the change.

### Do not assign application version globally to a shared host

A single host can run multiple services, each at a different version. Attaching an application version as a global host tag can assign wrong context to other processes' data. Likewise, during a rolling update with both old and new versions active, one global value cannot accurately describe every process.

Scope identity to the appropriate workload or process. For shared infrastructure metrics, keep only dimensions that are genuinely attributable; do not promise every host CPU or disk metric splits accurately by application version through a single tag.

### If using OpenTelemetry

With OTel, corresponding resource configuration is:

```text
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=prod,service.version=2026.11.29-2
```

Datadog maps corresponding resource attributes to `service`, `env`, and `version`. Variables `DD_SERVICE`, `DD_ENV`, and `DD_VERSION` are not automatically consumed by standard OTel configurations without supporting mechanisms. Use appropriate resource attributes and Agent/exporter versions. [Correlate OpenTelemetry Data](https://docs.datadoghq.com/opentelemetry/correlate/)

Do not let a processor apply a hardcoded global version across data arriving from multiple workloads. If a Collector receives both old and new builds yet forces everything to `2026.11.29-2`, deployment comparisons lose critical boundaries right at collection time.

## 4. Kubernetes example: matching values for workload, Pod, and SDK

In Kubernetes, keep Datadog labels consistent on the workload and Pod template, then pass them into the SDK inside the application container. The example below illustrates a Deployment structure; the image uses an example domain and omits probes, resource limits, or full production runtime settings.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  labels:
    app: checkout-api
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/env: prod
    tags.datadoghq.com/version: "2026.11.29-2"
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/env: prod
        tags.datadoghq.com/version: "2026.11.29-2"
    spec:
      containers:
        - name: checkout-api
          image: registry.example.com/commerce/checkout-api:2026.11.29-2
          env:
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
```

Here, the Downward API pulls Pod info to supply variables to the container. It ensures all three runtime variables originate from the Pod's labels instead of entering three independent values that could drift. [Expose Pod Information to Containers Through Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/)

The `app` label serves as a stable selector in the example. Version does not sit in the selector that would change per release; it sits in the template and metadata suited to describing a release. Do not alter an existing workload's selector as a routine way to tag a new version.

Kubernetes triggers a rollout when the Pod template changes, such as updating the template's image or labels. Editing only top-level Deployment metadata does not apply the same change to processes inside running Pods. [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

During rollout, old Pods must keep carrying the old version and new Pods the new version. Do not bulk-patch labels on old Pods to the new version just to make charts look uniform: code inside old processes has not changed while telemetry gets mislabeled.

If using an Admission Controller to inject standard variables, inspect new Pods post-mutation to confirm right values and absence of conflicting configs. Avoid maintaining multiple version-injection mechanisms simultaneously without clear precedence.

With multiple application containers in one Pod, one set of Pod-level labels may be insufficient if containers have different services or versions. Design tagging per container and actual telemetry source rather than assigning everything the main container's version.

## 5. Synchronizing build, runtime, and deployment records

A reliable pattern is having the pipeline produce one set of release metadata and pass the exact same values to every target:

```mermaid
flowchart LR
    A[Build produces artifact and release info] --> B[Registry and artifact provenance source]
    A --> C[Deployment template]
    C --> D[Process emits service env version]
    A --> E[Deployment execution record]
    D --> F[Metrics logs traces in Datadog]
    E --> G[Time and pipeline context]
    F --> H[Comparison and investigation]
    G --> H
```

An internal release info bundle might include:

```yaml
service: checkout-api
version: "2026.11.29-2"
artifact: registry.example.com/commerce/checkout-api:2026.11.29-2
source_revision: source_revision_used_for_build
```

Environment is selected at the deployment step. Promoting the same artifact from staging to prod keeps `version` unchanged if software contents have not changed; `env` changes to match where it runs. A new Deployment ID and deployment timestamps are recorded for the production execution.

The block above is an illustrative internal data record, not a Datadog event schema. Automation must map each field to the contracts of the chosen deployment tool and API.

### Capture the artifact's revision, not mistakenly the deploy job's revision

A deploy job might check out a config repository at a newer revision than the one used to build the image. Grabbing that job's current Git SHA for an older artifact breaks the trace-to-source link.

Preserve the artifact's revision and repository at build time or read them from immutable metadata attached to the artifact. When multiple repositories exist in a pipeline, identify which repository builds the service software. Manifest repositories and application code repositories may be separate.

Datadog supports attaching `git.commit.sha` and `git.repository_url` to APM spans via build Git metadata, including `DD_GIT_COMMIT_SHA` and `DD_GIT_REPOSITORY_URL` in supported environments. Those two values supplement source traceability; they do not replace the meaning of `service`, `env`, and `version`. [Embed Git Information in Build Artifacts](https://docs.datadoghq.com/source_code/service-mapping/other/)

### Mark distinct meaningful timestamps

A deployment can have several milestones:

| Milestone | Meaning |
|---|---|
| Pipeline started | Automation began executing the change per workflow |
| Workload updated | Controller received the new desired configuration |
| New instance ready | Instance met readiness criteria per configuration |
| First request of new version | Telemetry observed activity from the new build |
| Rollout finished | Deployment system confirmed configured completion conditions |
| Last request of old version | Observational data shows no remaining old-build activity in scope |

Do not collapse every milestone into a single “deployed at” timestamp. A low-traffic service may wait minutes before serving its first request; a long rollout may have the new version serving traffic before the pipeline finishes. Record whether a timestamp comes from the deployment system or runtime observation.

## 6. When sending a deployment event from the pipeline is needed

APM Deployment Tracking and CI/CD records can serve different questions. APM observes active versions and their behavior; a pipeline event records the deployment attempt along with published timestamps and metadata. Sending an event does not add `version` to traces; runtime config still has to be right.

If the organization uses DORA Metrics, Datadog supports deployment sources from APM Deployment Tracking or from the API/CLI after configuring the data source in DORA settings. Do not treat just any Events API payload with a deployment tag as automatically a DORA deployment. [Set up DORA Metrics](https://docs.datadoghq.com/delivery_performance/dora_metrics/setup/)

Example body for a DORA API deployment event:

```json
{
  "data": {
    "attributes": {
      "service": "checkout-api",
      "env": "prod",
      "version": "2026.11.29-2",
      "id": "checkout-prod-deploy-000042",
      "started_at": 1735689600,
      "finished_at": 1735689720
    }
  }
}
```

Timestamps in the example are fixed Unix seconds illustrating structure; when sending for real, use the actual times of the deployment being recorded. `id` identifies a single deployment execution, not a tag applied to every request like `version`.

The DORA deployment endpoint is `POST /api/v2/dora/deployment` on the API host of the right Datadog site. The schema includes service, start/end timestamps, and additional fields such as env, version, and Git metadata; the `version` field correlates with APM Deployment Tracking. [Send a deployment event](https://docs.datadoghq.com/api/latest/delivery-performance/send-a-deployment-event/)

In real integrations, use pipeline authentication and permissions per API docs, storing keys in CI secret management. Read responses and verify data arrived in the right product source. A well-structured body sent to the wrong site or rejected does not create a usable deployment milestone.

Pipelines also need policies for sending events on retries, incomplete rollouts, and redeployments of the same artifact. Do not treat an HTTP retry as a new deployment merely because the event-sending job re-ran. Likewise, do not assume the `id` field provides deduplication behavior beyond what the API or organization's process guarantees.

If you only need to record a custom change type for Change Tracking, use a supported change event mechanism and corresponding schema. Change Tracking collects many change types from various sources; backend code deployments can come from APM when services carry the `version` tag. [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/)

## 7. Reading deployment milestones in APM

On the service page, select the right `service`, `env`, and a timeframe containing the rollout. Use request and error charts split by version to see how much work the new build actually handles rather than only confirming a version appeared.

APM Deployment Tracking displays versions active in the selected range, along with first/last trace seen timestamps and performance statistics for each version. Current documentation notes version comparison appears when more than one version reports data within the selected range. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/)

A reading sequence can follow this order:

1. Open the service page for `checkout-api`, select `env:prod`.
2. Select a time range covering both the old and new versions.
3. Inspect traffic by version to see if the new build receives requests and whether share matches expectations.
4. Read error rate alongside request count and error count for each version.
5. Compare latency on the same meaningful resource or endpoint.
6. Open traces or logs of the exact version during the degradation window.

If the table shows only one version, do not emit a fake deployment event just to force the table to appear. Check the time range, version config in processes, traffic on the new build, and whether the old version still falls inside the observed window.

### First seen is not the pipeline clock

When APM sees the first trace depends on the service receiving and emitting traces. A deployment finishing at 10:00 yet seeing its first request at 10:07 does not mean the pipeline took seven minutes to deploy. Conversely, the new version's first request may arrive at 09:58 while the rollout completes at 10:00.

When writing an investigation timeline, note each milestone's source: “pipeline finished” versus “first trace of new version”. When redeploying the same version, per-version data still groups into the same behavior bucket; distinguishing execution attempts requires deployment records or other appropriate context.

### Version on telemetry must belong to the emitting component

A distributed trace can contain spans from many services. `checkout-api`'s version does not describe the code running in `payments-api`. When moving from an error span to a deployment, inspect the `service` and `version` of the exact span or component being evaluated.

Logs must also be collected and parsed properly for identifier fields to work. Datadog supports correlating logs/traces via `service`, `env`, `version`, and correlation IDs; configuring correlation does not guarantee every matching trace is retained because logs and traces have separate sampling policies. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

Therefore, logs having the right version yet failing to open a specific trace is not enough to conclude deployment tagging is broken. Inspect correlation paths and collection policies alongside tags.

## 8. Comparing canaries using both rates and denominators

Suppose the same production observation window shows:

| Version | Eligible requests | Failed requests | Error rate |
|---|---:|---:|---:|
| `2026.11.29-1` | 90,000 | 90 | 0.1% |
| `2026.11.29-2` | 10,000 | 200 | 2% |
| Whole service | 100,000 | 290 | 0.29% |

The new version receives only 10% of traffic yet has a 2% error rate. Looking only at the service-wide 0.29% dilutes the canary's error rate with old-version traffic. Looking only at the 200 error count omits how many requests the new build processed.

The calculation above describes an illustrative dataset; it does not yet prove the new version is the cause. Keep checking:

- Are both versions handling the same endpoint mix and user types?
- Was the canary routed specifically to a higher-risk region, customer segment, or flow?
- Did a dependency, feature flag, dataset, or configuration change at the same time?
- Is sample size sufficient to read differences, and do new errors repeat?
- Are timed-out or telemetry-missing requests dropping out of the measured set?

For latency, compare identical endpoints and data scopes before reading deltas. A new version receiving an additional slow report-export endpoint can show higher overall p95 even if the checkout endpoint did not change. Conversely, the whole service may look healthy while one critical endpoint on the new build degrades.

Do not average multiple groups' p95s and call that the overall p95 for all requests. Use statistics computed over the exact intended observation set; keep counts and scope in descriptions so readers understand the comparison.

### Rollout styles requiring two versions to stay distinct

| Deployment style | What to observe via service/env/version |
|---|---|
| Rolling update | Old and new builds operate concurrently during replacement; old traffic drops per actual progress |
| Canary | New build receives limited traffic share; compare quality with equal denominators and user cohorts |
| Blue/green | Does the version in each serving pool match routed traffic? |
| Rollback | Old build resumes receiving traffic; confirm image and version reverted together |
| Redeploy same artifact | May be a new deployment attempt yet not new code content |

During a rollback, assigning the new build's `DD_VERSION` to the old image records recovery data into the wrong bucket. Restore both artifact and runtime metadata as one consistent set. Do not delete the faulty build's milestones just because it was rolled back; that history is evidence for assessing impact and improving processes.

If using shadow traffic, keep its observational meaning separate from user-serving requests. Extra dimensions identifying shadow traffic must be collected and supported in real queries; a custom span attribute does not automatically become a dimension on all APM metrics.

## 9. Using Change Tracking to put changes on the same timeline

Change Tracking displays service and dependency changes on related pages such as service pages, monitor status, and dashboards. You can compare the change timeline against charts to pick an investigation direction. [Change Tracking](https://docs.datadoghq.com/change_tracking/)

When reviewing an error spike after deployment:

1. Confirm the change is tied to `checkout-api` and the right environment under investigation.
2. Open details to see the change source, version, or timestamp provided by that source.
3. Cross-check actual traffic of the new version in APM.
4. Also inspect dependency changes that may be involved, not only the caller's deployment.
5. Keep evidence from logs, traces, error data, and action timestamps in the response timeline.

A change marker near an error timestamp is temporal correlation. More evidence is needed to establish causality. If errors were already rising before the new version received traffic, the new deployment may not explain the whole incident. If both old and new versions fail right after a downstream change, investigate shared dependencies or configuration.

Datadog's Automatic Faulty Deployment Detection can surface suspected problematic deployments by comparing performance and errors across versions. It is an investigative aid; continue verifying data and impact scope before acting per runbook. [Automatic Faulty Deployment Detection](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/)

Similarly, an error type unseen in the previous version does not prove the new code created that error. It may be rare, previously unobserved, or triggered by traffic differences. Read traces and execution context before writing it down as a confirmed cause.

## 10. Verifying deployment tagging across three layers

A verification workflow should take one concrete release and trace the exact same identifier set from pipeline to live data.

### Artifact and pipeline layer

Record the service, version, source revision, and artifact actually selected. When promoting a built artifact to production, never silently rebuild it while keeping the same version if contents changed. Verify the event's environment is the deployment target, not the CI runner's environment.

Standardize deployment start/end milestones and completion criteria. If a job merely submits a command to a controller and exits, the job-end timestamp is not necessarily when rollout finished. Document that measurement method in the workflow rather than letting investigators guess.

### Workload and process layer

Compare image or artifact against the version passed into the process. During a mixed rollout, inspect one old-version instance and one new-version instance rather than reading only the desired template.

In Kubernetes, inspect workload labels, new Pod labels, and runtime variable config inside the application container. If the application also sets version in code or custom tracing config, check which source takes precedence. A right value in the deployment template can be overridden by another runtime setting.

### Data arrived in Datadog layer

Generate representative activity in a permitted environment or use existing traffic, then query telemetry for the exact service and env. Inspect version on new data, traffic by version, timestamps, and required Git fields.

Across signal types, use the respective facet or query builder to filter conditions:

```text
service equals checkout-api
env equals prod
version equals 2026.11.29-2
```

This block describes values to filter by, not a single verbatim query syntax valid across every product. Do not copy a query from one screen to another ignoring how parsers handle tags and attributes.

Next compare deployment records: do `service`, `env`, and `version` match the runtime set, are timestamps reasonable for their source, and do links back to pipeline or artifact work? A single marker appearing on a timeline does not prove metrics, logs, and traces all carry the right identity.

## 11. Troubleshooting missing or misassigned versions

| Symptom | What to inspect | Cause-appropriate fix |
|---|---|---|
| Deployment event exists yet traces lack version | Variables/resource attributes reaching process, SDK, and export path | Fix runtime config or telemetry pipeline; events do not fix spans |
| Pod has version label yet APM lacks version | Does SDK read variable or label mechanism? | Check Downward API or injection and actual new Pods |
| APM is right, logs carry different service or version | Log injection, collection config, and parsing | Align log config with right application identity |
| Old and new builds show same version | Version reused, hardcoded, or overridden | Fix release metadata source and remove mis-scoped overrides |
| Production missing expected deployment | `env` value, Datadog site, time range, and request data | Check each scope and actual telemetry milestones |
| New build has no requests yet pipeline finished | Traffic routing, readiness, and real load | Check deployment system; do not alter APM timestamps to match pipeline |
| Canary comparison swings wildly | Request count, endpoint mix, and observation duration | Read denominators and comparable cohorts before concluding |
| Rollback looks stuck on faulty version | Did old artifact receive the right old version? | Restore artifact and runtime metadata together, then verify new data |
| Deploy record uses Git SHA mismatching artifact | Current CI revision differs from build revision | Capture Git metadata bundled with the right artifact |

If a system uses automatic version inference, inspect the actual version string carried by data and supported conditions for that mechanism. Do not assume image tags, Git SHAs, and release identifiers are identical. When linking pipeline events with APM, actual values present in both sources are the reconciliation point.

Keep checking technical configuration separate from asserting release quality. Right version tags split data into cohorts; they do not prove a version is bug-free. Zero errors across a small sample of requests also does not prove the new build satisfies all protected behaviors.

## 12. Handing off information so on-call responders can trace changes

For every critical service, handoff recipients need to know its naming conventions and authoritative sources:

| Content | What to specify |
|---|---|
| Service and environment | Canonical names used across Catalog, telemetry, and deployment records |
| Version | Where the value is generated, uniqueness rules, and runtime injection path |
| Artifact and source | Path to trace from version back to artifact, digest, and revision |
| Timestamps | Sources of started/finished and first/last observed |
| Where to view | Service page, versions, Change Tracking, and related CI/CD records |
| Actions on degradation | Runbook, owner, and evidence to check before rollback |

Keep the meaning of `service` and `env` consistent across releases. When changing version policy or how deployment events are recorded, document the change timestamp and verify a real release across all three layers. That helps responders tell whether a difference on a chart reflects software behavior or an identity-tagging change.

Tagging deployments is useful when, from any error point, operators can identify which build receives traffic, check when changes occurred, and trace back to the right artifact. The trio of service, version, and environment fulfills its role only when consistent across live runtime data and deployment records.
