# Canary Deployment, End-to-End Trace Verification, and Rollback Triggers

A Jaeger v2 upgrade is considered successful only when traces traverse the full path from applications to the OTLP receiver, through the processing pipeline, get written to storage, and can be queried again in Jaeger Query/UI. Pods in `Running` state or a custom resource accepted by the OpenTelemetry Operator do not prove the tracing pipeline actually works.

Therefore, before rolling changes out system-wide, run a limited-scope trial deployment, emit identifiable test traces, verify each hop, and establish stop or rollback triggers upfront. This article details canary/blue-green workflows for Jaeger v2 on Kubernetes, end-to-end trace verification, and verified rollback procedures.

## Objectives

After completing this lesson, you will be able to:

- Plan a Jaeger v2 canary deployment using the OpenTelemetry Operator.
- Choose canary isolation boundaries and control OTLP routing.
- Inspect Operator, Deployment, Pod, Service, and storage states.
- Generate test traces and verify they appear in Jaeger Query/UI.
- Evaluate errors, latency, resource utilization, and storage durability.
- Define go/no-go criteria and execute a verified rollback.

## 1. Canary Scope and Principles

Trial deployments aim to catch defects within a controlled blast radius before scaling out. Scope can be a namespace, a group of apps, a slice of traffic, or a staging environment mirroring production config.

Changes should be separated into groups:

- Jaeger v2 and OpenTelemetry Operator image versions.
- Receiver, processor, exporter, and extension configurations.
- Storage backend, schema, indices, retention, and authentication.
- TLS, certificates, Secrets, and access policies.
- Services, ingress, DNS, and OTLP routing.
- CPU/memory resources, replica counts, queues, and batching.

Avoid changing all groups simultaneously without clear operational justification. When multiple variables shift at once, isolating why traces drop or performance degrades becomes difficult.

Before deploying, capture the baseline of the existing system: received and written span rates, exporter errors, dropped span counts, storage write latency, query latency, CPU/memory, and storage usage. These metrics act as reference points during the canary window.

## 2. Choosing a Canary or Blue-Green Strategy

In Jaeger v2, the OpenTelemetry Operator manages workloads via `OpenTelemetryCollector` resources. You can create a new custom resource for the trial version while keeping the current workload as stable, controlling OTLP paths via Services or a routing layer.

| Strategy | Implementation | When Suitable | Points of Attention |
|---|---|---|---|
| Isolated canary | Create trial Collector/Jaeger with dedicated Service and storage | Validate config, image, TLS, and pipeline with synthetic traces | Test data does not appear automatically in the main UI |
| Shared-storage canary | Create new workload writing to a backend compatible with stable | Test new version under near-real traffic | Must verify schema, index, and concurrent access compatibility |
| Blue-green | Maintain two environments, switch OTLP endpoints from green to blue or back | Want fast rollback by flipping routing | Requires keeping both environments ready and managing written data |
| Service-group rollout | Migrate individual apps or namespaces to the new endpoint | Systems with many independent applications | Monitor groups individually and ensure context propagation stays intact |

### 2.1. Isolating the Canary

An isolated canary should have:

- A dedicated `OpenTelemetryCollector` name, e.g., `jaeger-v2-canary`.
- A dedicated OTLP Service so test apps intentionally send traces there.
- A dedicated Jaeger Query/UI or port-forward path.
- Test storage or separate indices if supported by the backend.
- Appropriate resource requests/limits to avoid impacting stable workloads.
- Distinct labels, service names, and test data clearly distinguishable from production traces.

If the canary uses a memory backend, use it only for brief smoke tests. Data in RAM is lost on Pod restarts and each replica keeps isolated memory. Never treat a memory backend as proof of production persistence.

### 2.2. Exercising Caution When Splitting Traffic

Do not shift production traffic to a canary merely by changing an app group's endpoint without first verifying the rollback path. Start with low-risk workloads, a small controlled fraction, or synthetic traces.

If the pipeline performs tail sampling, spans belonging to the same trace must route to the same decision point. Random load balancing per span across multiple Collectors starves tail samplers of context. Use trace-ID-aware routing or an appropriate gateway architecture.

If canary and stable share storage, verify both versions are compatible with the data layout. Where compatibility is unproven, provision separate storage for the canary.

## 3. Pre-Deployment Preparation

Create a pre-flight checklist before applying manifests:

- Jaeger v2 and OpenTelemetry Operator versions are pinned.
- Images have been test-pulled and are reachable from the cluster.
- `OpenTelemetryCollector` manifests are stored in Git or configuration management.
- Secrets, CAs, certificates, and storage permissions are ready.
- Canary namespace and Service do not collide with stable workloads.
- Test traces and explicit verification criteria are defined.
- An owner is assigned to monitor during deployment.
- Prior manifests/image tags and rollback procedures have been tested in staging.
- Storage snapshots/backups are taken if changes touch data or schemas.

Record current versions:

    kubectl get opentelemetrycollectors.opentelemetry.io -A
    kubectl get deployments,pods,services -n observability
    kubectl get events -n observability --sort-by=.lastTimestamp

If using GitOps, note the active commit and target commit. During rollback, you need to know precisely which revision represents the verified stable state.

## 4. Creating a Jaeger v2 Canary via the OpenTelemetry Operator

The example below creates a Jaeger v2 all-in-one canary with a memory backend to test pipeline and Query. Replace the image tag with a specific tested Jaeger v2 version. This is a smoke-test configuration, not a production storage setup.

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2-canary
      namespace: observability
      labels:
        app.kubernetes.io/name: jaeger
        app.kubernetes.io/instance: canary
    spec:
      mode: deployment
      replicas: 1
      image: jaegertracing/jaeger:<jaeger-v2-version>
      ports:
        - name: query
          port: 16686
      config:
        extensions:
          jaeger_storage:
            backends:
              canary-memory:
                memory:
                  max_traces: 10000
          jaeger_query:
            storage:
              traces: canary-memory
            http:
              endpoint: 0.0.0.0:16686
        receivers:
          otlp:
            protocols:
              grpc:
                endpoint: 0.0.0.0:4317
              http:
                endpoint: 0.0.0.0:4318
        processors:
          memory_limiter:
            check_interval: 1s
            limit_percentage: 75
            spike_limit_percentage: 15
          batch:
            timeout: 5s
        exporters:
          jaeger_storage_exporter:
            trace_storage: canary-memory
        service:
          extensions: [jaeger_storage, jaeger_query]
          pipelines:
            traces:
              receivers: [otlp]
              processors: [memory_limiter, batch]
              exporters: [jaeger_storage_exporter]

Save the manifest as `jaeger-v2-canary.yaml` and apply:

    kubectl apply -f jaeger-v2-canary.yaml

Deployment and Service names generated by the Operator may vary by version and naming conventions. Do not assume exact names without checking the cluster.

Inspect created resources:

    kubectl get opentelemetrycollector jaeger-v2-canary -n observability
    kubectl get deployments,pods,services -n observability
    kubectl describe opentelemetrycollector jaeger-v2-canary -n observability

Proceed only once Pods are ready, containers are not restarting repeatedly, Services have endpoints, and logs show no component initialization errors. If the Operator accepts the custom resource yet the Jaeger process exits due to bad config, check container logs and Pod events.

## 5. Verifying Every Stage of the Trace Flow

An end-to-end check must verify each hop:

    Test Application
        |
        | OTLP/gRPC or OTLP/HTTP
        v
    Canary Service
        |
        v
    Jaeger v2 receiver
        |
        v
    Processors and trace pipeline
        |
        v
    jaeger_storage_exporter
        |
        v
    Storage backend
        |
        v
    jaeger_query
        |
        v
    Jaeger UI / Query API

Each hop requires specific evidence:

| Hop | Required Evidence |
|---|---|
| App → Service | DNS resolves properly, connects to right port, no TLS/auth errors |
| Service → Pod | EndpointSlice lists Ready endpoints, NetworkPolicy permits traffic |
| Receiver | Logs/telemetry show OTLP requests received with no decode or handshake errors |
| Processor | Pipeline active with no config errors or unexpected drops |
| Exporter → storage | No sustained send errors, long retries, or auth errors; storage persists traces |
| Query → storage | Query reads the exact backend written by the exporter |
| UI/API | Test service appears and queries return expected traces |

Do not rely solely on "listening" logs or `Running` Pod status. Those prove the process started, not that traces are written and read successfully.

## 6. Generating Identifiable Test Traces

Use an instrumented application or synthetic trace generator. Test traces should carry easily identifiable service and operation names, such as:

- `service.name = jaeger-canary-smoke`
- `operation = checkout-smoke`
- a trace with a root span and at least one child span
- a non-sensitive test attribute distinguishing the run
- recorded Trace ID for post-send queries

You can use OpenTelemetry's `telemetrygen` to emit traces over OTLP/gRPC. Run from a host able to reach the canary endpoint; adjust hostname and port to match the real Service:

    telemetrygen traces \
      --otlp-endpoint jaeger-v2-canary-collector.observability.svc.cluster.local:4317 \
      --otlp-insecure \
      --service jaeger-canary-smoke \
      --rate 1 \
      --duration 30s

The Service name above is illustrative. Retrieve the actual name using `kubectl get services -n observability`. If the receiver enforces TLS or mTLS, configure `telemetrygen` with the corresponding CA and client certificate; never use `--otlp-insecure` in TLS environments.

You can check the Query port via port-forward. Substitute the actual Service name:

    kubectl port-forward -n observability service/jaeger-v2-canary-collector 16686:16686

Open `http://localhost:16686` and look up service `jaeger-canary-smoke`. If using the Query API, verify the service list:

    curl -fsS http://localhost:16686/api/services

API endpoints and authentication must match your running Query configuration. If Query enforces TLS or authentication, use HTTPS and issued credentials.

## 7. End-to-End Trace Verification

A trace passes verification only when retrieved data corresponds to the test run and has the expected structure.

Check in order:

1. Service `jaeger-canary-smoke` appears in the service list.
2. Operation `checkout-smoke` appears under that service.
3. The recorded Trace ID is queryable.
4. The trace includes both root and child spans as designed.
5. Parent/child relationships and timestamps are consistent.
6. Required attributes such as `service.name`, operation, status, and app version are present.
7. If emitting a synthetic error trace, spans reflect the error status accurately.
8. Traces remain queryable after waiting past configured flush/batch intervals.

To verify cross-service context propagation, use two test apps: service A creates a root span, invokes service B via HTTP or RPC, and passes W3C Trace Context. Querying the trace should show spans from A and B sharing one Trace ID, with B's span descending from A's client span. If each service creates separate traces, check propagation headers, SDK propagators, and middleware before blaming Jaeger for dropping traces.

Verify storage durability by querying sent traces after pipeline flushes. With persistent storage, run a controlled canary restart in staging and re-query the traces. With a memory backend, losing traces on restart is expected behavior, not evidence of an exporter bug.

## 8. Load, Latency, and Stability Testing

After smoke tests pass, ramp load in controlled steps. Avoid using one huge burst as your only test, because results obscure whether limits stem from resources, queues, batching, or the backend.

A load-test plan may cover:

| Phase | Purpose | Criteria |
|---|---|---|
| Smoke | Verify functionality | A few synthetic traces, fully queryable |
| Low load | Confirm connection and pipeline stability | Rate near low background traffic |
| Medium load | Evaluate CPU, memory, queues, and storage | Step up incrementally and hold long enough to see trends |
| Peak expected load | Validate capacity against design | Stays within approved limits |
| Soak test | Detect leaks, backlogs, and gradual degradation | Sustain steady load for a defined window |

Monitor at minimum:

- Spans accepted vs. spans written successfully.
- OTLP errors, exporter errors, retries, and dropped spans.
- Queue utilization and pipeline wait times.
- Pod CPU, memory, restart counts, and `OOMKilled` events.
- Storage write latency and Query latency.
- Storage and index growth rates.
- Ratio of queryable traces to total test traces sent.

Never compare two versions if input rates, observation windows, or measurement methods differ. Record image version, config, replica count, backend, span/s rate, and test duration so results remain reproducible.

## 9. Defining Go/No-Go Criteria Before Deployment

Criteria must be agreed upon prior to shifting traffic. Specific thresholds depend on system SLOs and baselines; no single number fits every Jaeger cluster.

| Criterion Group | Continue Condition (Go) | Stop Condition (No-Go) |
|---|---|---|
| Availability | Pods and Services stable, endpoints Ready | CrashLoop, missing endpoints, or stalled rollout |
| Trace ingest | Test traces accepted completely | OTLP errors, TLS/auth failures, or unexpected span drops |
| Persistence | Traces written and read back cleanly | Sustained exporter errors, storage write rejections, or unreadable Query |
| Accuracy | Trace IDs, parent/child, service, and operation valid | Missing spans, broken relationships, or unexpectedly split traces |
| Performance | CPU, memory, queues, and latency within budget | Resource or SLO budgets breached during validation window |
| Security | TLS, auth, and access rights intact | Exposed endpoints, bypassed auth, or invalid Secret/CA |
| Data compatibility | New version reads/writes backend cleanly | Schema/index incompatibility or risk to legacy data |
| Recoverability | Verified fallback revisions, endpoints, and backup data | Unable to restore config or data within allowed time |

For example, an organization might set alert thresholds when export error rates exceed baseline for several minutes or p95 Query latency breaches budget. Thresholds must come from real SLOs and be written into the deployment plan. Do not invent arbitrary thresholds mid-canary.

## 10. Mandatory Rollback Conditions

Halt expansion and initiate rollback if any of the following occur:

- Test traces fail to complete the pipeline, or production trace loss exceeds allowed thresholds.
- Exporters fail continuously, queues grow without draining, or dropped spans spike abnormally.
- Storage fails writes, or Query cannot read written data.
- Jaeger Query/UI or OTLP receiver fails availability SLOs.
- CPU, memory, restarts, or OOMs breach safe limits.
- Misconfigured TLS, authentication, or authorization exposes data.
- New version proves incompatible with the backend or induces unplanned schema changes.
- Trace integrity cannot be verified after the change.

Distinguish fixes safe to apply in-place from issues requiring rollback. For instance, a wrong Service selector can be patched swiftly if traffic has not shifted; however, if the new version writes data in an incompatible schema, halt rollout and evaluate storage impact before proceeding.

## 11. Controlled Rollback Procedure

Rollback requires the same verification rigor as rollout. Merely reverting the image tag without validating endpoints, storage, and traces does not prove recovery.

Reference procedure:

1. **Halt expansion:** stop migrating additional apps or increasing canary traffic weight.
2. **Reduce or cut traffic:** revert the test group's OTLP endpoint to the stable Service or disable the canary route.
3. **Preserve evidence:** save manifests, image tags, logs, events, metrics, and test Trace IDs for investigation.
4. **Restore config:** revert GitOps commits or apply known-good manifests; restore matching images, receivers, processors, and exporters.
5. **Handle storage:** if backend/schema changed, follow the tested compatibility and recovery plan. Never delete indices or run reverse migrations without evaluating data impact.
6. **Monitor rollout:** confirm legacy Pods reach Ready, Services list endpoints, and logs show zero startup errors.
7. **Re-verify:** emit new traces through the stable endpoint, query by Trace ID, and verify parent/child structure and attributes.
8. **Close incident:** document root cause, impact scope, timestamps, rollback actions, and exit criteria for future attempts.

If the canary uses isolated storage, keep trial data for analysis and purge per retention once investigation concludes. If the canary shares storage with stable, do not wipe indices or data solely because the application rolled back; written records may still be needed for debugging or recovery.

### 11.1. Restoring Manifests and Images

If managed in Git, revert the canary commit or roll back to the previous revision via GitOps. If applying manifests directly, apply the saved manifest:

    kubectl apply -f jaeger-v2-stable.yaml

Check workload state:

    kubectl get deployments,pods,services -n observability
    kubectl rollout status deployment/jaeger-v2-stable-collector -n observability
    kubectl get events -n observability --sort-by=.lastTimestamp

Deployment names must reflect your live cluster. Do not delete the stable custom resource during rollback. Remove canary resources only after draining traffic, preserving evidence, and confirming trial data is no longer needed.

### 11.2. Restoring OTLP Routing

Point application endpoints back to the stable Service or restore ingress/service mesh route weights. If configured via environment variables or exporter files, redeploy applications through the workload owner's workflow.

After switching endpoints, check DNS, TLS, OTLP connectivity, and new traces. Do not check only old traces, because previously persisted traces remain queryable even while the active ingest endpoint is broken.

## 12. Storage Rollback Risks

Storage is the riskiest layer during an upgrade. Newer releases may alter index creation, mappings, schemas, or access patterns. Binary rollback capability does not guarantee storage structure rollback.

Before modifying storage or schemas:

- Read compatibility and upgrade guides for the exact Jaeger and backend versions.
- Confirm whether older versions can read data written by newer versions.
- Take snapshots/backups via backend-supported mechanisms.
- Rehearse backup restoration in staging and time recovery.
- Separate storage upgrades from Collector upgrades whenever possible.
- Document explicitly which steps are reversible and which require restoring from backups.

Never run index drops, database resets, or reverse migrations as an impulsive rollback reflex. Those actions destroy production traces and hinder root-cause analysis.

## 13. Completing Rollout and Archiving Evidence

Once the canary clears all criteria, expand in waves. After each wave, continue tracking trace rates, exporter errors, storage health, Query latency, and resource utilization. Remove legacy workloads only after the observation window closes and rollback is confirmed unnecessary.

Archive this evidence in the change record:

- Jaeger v2, OpenTelemetry Operator versions, and image digests.
- Applied commits or manifest revisions.
- Start/end timestamps for each phase.
- OTLP endpoints and scope of migrated apps.
- Smoke test Trace IDs and query results.
- Before/after metrics for ingest, export errors, drops, CPU, memory, storage, and Query latency.
- Go/no-go decisions, approvers, and rollback triggers.
- Any issues encountered, mid-rollout adjustments, and remediations.

This record makes deployments repeatable and informs future upgrades. Never store tokens, passwords, private keys, or sensitive payloads in change records.

## 14. Canary and Rollback Checklist

- [ ] Baseline captured and canary scope defined.
- [ ] Jaeger v2 image and OpenTelemetry Operator version pinned.
- [ ] Separate stable and canary manifests, Services, and storage defined.
- [ ] Secrets, TLS, auth, NetworkPolicies, and OTLP endpoints verified.
- [ ] Canary Pods, Deployments, Services, and EndpointSlices are Ready.
- [ ] Synthetic traces emitted with identifiable service/operation names.
- [ ] Trace IDs queryable with proper root and child span hierarchy.
- [ ] Exporter writes to storage and Query reads back verified.
- [ ] Load, queues, export errors, drops, CPU, memory, and latency checked.
- [ ] Go/no-go criteria and decision-makers defined upfront.
- [ ] Prior manifests/revisions, backups, and tested rollback plan prepared.
- [ ] Fresh traces sent through the stable endpoint after staging rollback drill.
- [ ] Change record and evidence saved for deployment decision.

## References

- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — configuring receivers, processors, exporters, storage, and Query in Jaeger v2.
- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — Jaeger v2 deployment models.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — installing the Operator and managing OpenTelemetry Collectors on Kubernetes.
- [OpenTelemetry Collector - Configuration](https://opentelemetry.io/docs/collector/configuration/) — pipeline, receiver, processor, exporter, and extension structure.
- [OpenTelemetry - Propagators](https://opentelemetry.io/docs/concepts/context-propagation/) — propagating trace context across services.
- [OpenTelemetry Collector - Telemetry Generator](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen) — generating synthetic test traces over OTLP.
- [Kubernetes - Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollouts, rollout status, and Deployment undo.
- [Kubernetes - Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — readiness, liveness, and startup probes.
