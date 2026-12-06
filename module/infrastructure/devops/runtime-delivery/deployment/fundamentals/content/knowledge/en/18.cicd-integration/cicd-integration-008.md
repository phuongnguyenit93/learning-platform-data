# Monitoring Target Platform Progress After Command Submission

A deployment command can exit with status 0 while the application is still not running on the target platform. For instance, applying a manifest to Kubernetes succeeds because the API server accepted the request, yet new Pods remain unscheduled, images have not finished pulling, or readiness probes are still failing. With cloud deployment APIs, a request may return an operation ID while the platform is still provisioning resources. If a pipeline treats command submission success as completion, it may shift traffic or report release success prematurely.

CI/CD must monitor progress after submitting a command until the target platform reaches the desired state and post-deployment checks confirm the application works properly. This requires distinguishing **command accepted**, **platform converging toward desired configuration**, **rollout completed**, and **service verified**.

## 1. Distinguishing successful submission from deployment completion

A deployment step typically passes through several outcome milestones:

| Milestone | Meaning | Common evidence |
|---|---|---|
| Command completed | The tool invocation process exited | Exit code and output |
| Request accepted | The control plane accepted the request | HTTP 2xx/202, resource ID, or operation ID |
| Desired state recorded | The platform persisted desired state | Readable manifest/resource |
| Reconciliation started | Controller or deployment engine is executing changes | Events, operation states, or conditions |
| Rollout completed | Target instances updated according to policy | Revision, replica status, deployment conditions |
| Runtime verified | Application operates as required | Health checks, smoke tests, and business verification |

These milestones can be separated by seconds or minutes. Some synchronous APIs return only once the operation finishes; many others confirm only request acceptance. Pipelines must understand the exact contract of the tools and platforms in use.

For example, a successful Kubernetes resource apply proves the API server processed and saved desired state. It does not prove the controller created Pods, containers started, or the Service shifted traffic to the new version. Similarly, a VM creation call may return a resource ID before the VM completes provisioning and health checks.

## 2. Desired state and observed state

Orchestration platforms typically maintain two views:

- **Desired state:** the state requested by users or pipelines, such as image digest, replica count, configuration, networking, and policy.
- **Observed state:** the state the platform currently observes, such as created Pods, running containers, Ready replicas, or operations awaiting resources.

Controllers continuously compare both states and take action to converge observed state toward desired state. This process is known as reconciliation.

For example, a pipeline requests a Deployment with 6 replicas using a new image. The API server stores the desired config. The Deployment controller creates a new ReplicaSet; the scheduler selects nodes; kubelet pulls the image and starts containers; readiness probes check the app; the Service updates endpoints accordingly. Each step can be delayed or fail independently.

~~~mermaid
flowchart TD
    A["CI/CD submits desired state"] --> B["Control plane accepts"]
    B --> C["Controller detects drift"]
    C --> D["Create or update workload"]
    D --> E["Scheduler and runtime execute"]
    E --> F["Health/readiness checks"]
    F --> G{"Observed state meets criteria?"}
    G -- "Not yet" --> C
    G -- "Met" --> H["Rollout completed"]
    H --> I["Smoke tests and business verification"]
    I --> J{"Outcome meets criteria?"}
    J -- "No" --> K["Stop promotion and recover"]
    J -- "Yes" --> L["Allow next release stage"]
~~~

Not every gap between desired and observed state is an error. During a rollout, new replicas ramp up while old replicas scale down. Pipelines must understand valid intermediate states and terminal criteria instead of checking only a single field like Running Pod count.

## 3. Identifying the exact resource and deployment to track

Before waiting on status, the pipeline must pinpoint the exact object modified. Watching only a service or deployment name can be insufficient when multiple releases affect the same resource.

Metadata attached to each deployment should include:

- Service, namespace, project, or subscription.
- Target environment and cluster/region.
- Resource name and resource type.
- Release ID or pipeline run ID.
- Artifact version and digest.
- Config revision or manifest revision.
- Resource generation, rollout revision, or operation ID if provided by the platform.
- Submission timestamp and executing identity.

A release record can persist these identifiers to resume status queries if a runner restarts. Never rely on mutable tags or non-unique display names.

If two pipelines deploy the same service concurrently, an older pipeline could accidentally watch progress created by the newer pipeline. Define concurrency policies: serialize releases, reject stale releases, or allow superseding while marking which deployment remains active.

## 4. Tracking revision and generation instead of generic status

Many platforms expose a revision, generation, or version indicating desired configuration changed. When a pipeline submits an update, capture the corresponding identifier if provided by the API.

In Kubernetes Deployments, metadata generation increments whenever the spec changes. The controller updates `observedGeneration` once it has processed the new generation. Rollouts can also create new ReplicaSet revisions. These fields separate the status of the newly submitted configuration from leftover status of a prior deployment.

For example, when inspecting a Deployment, check:

- Metadata `generation` and status `observedGeneration`.
- Desired replicas.
- Updated replicas.
- Available replicas.
- Unavailable replicas.
- Conditions such as `Available` and `Progressing`.
- ReplicaSet revision and running image.

If `observedGeneration` is still lower than the latest `generation`, the controller has not yet observed or processed the current spec. The pipeline must not declare rollout complete merely because an old `Available` condition remains `True`.

Not all platforms use identical fields. With cloud deployment services, you may need to track an operation ID, resource version, deployment ID, or provisioning status. Use the identifiers and state model officially exposed by the platform API.

## 5. Common intermediate states

A task on a target platform can traverse multiple states. State names vary by platform, though they can be grouped by meaning:

| State group | Meaning | CI/CD action |
|---|---|---|
| Accepted/Queued | Request received and awaiting processing | Save ID, begin tracking |
| Pending/Scheduled | Waiting for resources or placement | Continue waiting within deadline |
| Provisioning/Updating | Platform creating or updating resources | Monitor progress and events |
| Starting | Process/container starting up | Wait for startup/readiness |
| Degraded/Unhealthy | Part or all of components unhealthy | Collect reasons, hold or stop rollout |
| Ready/Available | Component satisfies readiness criteria | Verify sufficient replicas and revision |
| Succeeded/Completed | Operation ended successfully per platform definition | Run outcome verification |
| Failed | Operation failed | Block next steps and handle failure |
| Cancelled | Operation cancelled per platform confirmation | Do not treat as success |
| Unknown | Unable to verify state | Reconcile before retrying or promoting |

Running or Ready status may apply to a single instance rather than the full rollout. Define criteria at resource level, deployment level, and application level.

A deployment can be `Progressing` while some new replicas are already `Ready`. That does not mean rollout is finished. Conversely, an operation can report `Completed` while smoke tests still uncover business errors. Pipelines must combine platform status with application checks.

## 6. Polling status after command submission

Polling is a straightforward way for pipelines to check status periodically. General flow:

~~~text
submit deployment request
capture resource ID / operation ID / revision
persist release tracking metadata

until overall deadline:
    query target platform
    verify this is the expected revision
    inspect operation and rollout conditions

    if terminal success:
        verify runtime outcome
        stop

    if terminal failure:
        collect diagnostics
        fail the gate

    if still progressing:
        wait using bounded interval and backoff

    if state is unknown:
        reconcile before retrying or resubmitting
~~~

Design polling so it does not overload the control plane. With many concurrent releases, overly short polling intervals generate heavy request volume.

Key guidelines:

- Use bounded intervals with optional backoff.
- Add jitter so concurrent pipelines do not query simultaneously.
- Respect `Retry-After` or rate limits when provided by the API.
- Enforce an overall deadline for the full process without resetting the deadline after each poll.
- Query only resources or operations tied to the active release.
- Persist final status and required evidence.
- On transient API read errors, distinguish query errors from deployment failure state.

Never turn a status-read error into a conclusion that the deployment failed or succeeded. If the API is temporarily unreachable, keep status as unknown and retry reads within the allowed budget.

## 7. Watch, events, and callbacks

Some platforms support watches or event streams so clients receive updates without continuous polling. Others emit callbacks or webhooks on operation state transitions.

Monitoring mechanisms have distinct trade-offs:

| Mechanism | Strengths | Limitations |
|---|---|---|
| Polling | Simple to implement; directly queries current state | Periodic requests; detection latency |
| Watch/stream | Near real-time updates | Connections can drop; requires resume or re-list |
| Event/webhook | Decouples pipeline from execution engine | Can duplicate, lag, arrive out-of-order, or drop callbacks |
| Platform CLI wait | Convenient; abstracts query details | Requires understanding CLI timeouts, revisions, and semantics |

Events signal changes, not necessarily the final authoritative state. Upon receiving an event, pipelines should verify the current resource via API or an authoritative read. Events may arrive duplicated, out of order, or describing a superseded revision.

With watches/streams, implement reconnection handling. After a disconnect, fetch current state and resume watching from a valid revision. Never assume the stream delivered every event while offline.

Webhooks must authenticate the sender and guard against replay per platform mechanisms. Receivers must handle events idempotently via event ID or operation ID. Never allow an old callback to transition a release state from Succeeded back to Running.

## 8. Using platform wait commands properly

CLIs often provide wait or rollout status commands to simplify tracking. For example, with Kubernetes:

~~~bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/orders-api --timeout=5m
~~~

A successful `apply` confirms the API server accepted the change. `rollout status` then waits for the Deployment to satisfy rollout completion criteria within the timeout.

When tracking a specific revision, capture the revision recorded on the Deployment and specify it when checking status. This prevents an older pipeline from accidentally waiting on a newer revision created by another pipeline. Check `kubectl` version and exact command semantics in your environment.

You can inspect Deployment status further:

~~~bash
kubectl get deployment orders-api -o wide
kubectl describe deployment orders-api
kubectl get pods -l app=orders-api
~~~

These commands reveal desired/available replicas, conditions, events, and related Pods. Inside pipelines, prefer structured output such as JSON or explicit status fields instead of parsing terminal table formatting.

Wait commands verify only the condition they were built to monitor. They do not run smoke tests, verify business logic, check data, or confirm users actually succeed through ingress.

## 9. Conditions defining rollout completion

A rollout needs pre-defined completion criteria. For multi-replica workloads, confirm:

- Platform has observed the requested generation or revision.
- Updated replica count matches desired replicas.
- Available/ready replica count meets policy requirements.
- No failing replicas or unexpected rollout stalls remain.
- Running image digest or package version matches the candidate.
- Old instances have drained according to rollout policy.
- Service endpoints or backend pools point to valid instances.
- Deployment conditions show no progress failures.
- Required health checks pass.

Not every application requires every old instance to terminate before considering rollout complete; that depends on policy and platform. However, pipelines must know whether old instances are still serving, especially when version overlap affects APIs, schemas, or data.

With Kubernetes Deployments, inspect `updatedReplicas` and `availableReplicas` alongside `observedGeneration` and `conditions`. An `Available` status alone may still be true because old replicas continue serving while the new rollout stalls. Verify all relevant fields together.

## 10. Tracking failures and stalled rollouts

When a rollout stops progressing, the pipeline should gather root causes instead of silently waiting out the timeout. Common causes include:

- Image pull failures from bad tags, unreachable registries, or bad credentials.
- Unschedulable Pods due to insufficient CPU, memory, quotas, or node capacity.
- Container crashes caused by configuration errors, startup bugs, or missing dependencies.
- Readiness probe failures preventing instances from receiving traffic.
- Unattached PVCs or volumes.
- Admission or security policies rejecting resources.
- Missing or wrong-version Secrets or ConfigMaps.
- Incomplete migrations or incompatible schemas.
- Deployment superseded by another pipeline.
- Control plane or node disconnects.

Collect:

- Resource conditions and reasons.
- Orchestrator events.
- Pod/container statuses, exit codes, and restart counts.
- Image pull and scheduling messages.
- Application startup logs.
- Readiness/liveness probe results.
- Node conditions, quotas, and resource pressure.
- Release ID, revision, and artifact digest.

Do not immediately raise timeouts when rollouts run slow. First determine whether the rollout is waiting on resources, startup, readiness, or a stalled controller. Raising deadlines makes sense only when actual duration fits design limits and does not mask failures.

## 11. Progress deadlines and overall timeouts

Distinguish platform deadlines from pipeline deadlines:

- **Platform progress deadline:** how long the platform allows a rollout to make no progress before marking it failed or updating its condition.
- **Operation timeout:** time limit for a single operation to run.
- **Pipeline deadline:** total time limit for submission, tracking, verification, and recording results.
- **Health-check timeout:** time limit waiting on a probe or smoke test.
- **Business verification window:** observation window to validate business metrics.

A rollout may breach its progress deadline and be marked failed by the platform without automatically rolling back. Rollback behavior depends on the configured controller or delivery system. Pipelines must read conditions and enforce their own recovery policy.

Pipeline deadlines should accommodate expected steps while remaining bounded. When the deadline expires:

1. Stop polling under the current deadline.
2. Query final status if the control plane remains reachable.
3. Collect events, conditions, and logs.
4. Determine whether the rollout is still running, failed, or unknown.
5. Never resubmit an operation that could duplicate resources before reconciling.
6. Block promotion until a conclusion is reached.
7. Decide to keep waiting, cancel, roll back, or fix forward per policy.

## 12. Avoiding tracking the wrong rollout across concurrent pipelines

A service may receive multiple deployments close together. Pipeline A submits release 41; shortly after, pipeline B submits release 42. If A tracks only the Deployment name, it may observe release 42's status and falsely report success for release 41.

Control concurrency with one or more mechanisms:

- Lock the environment or service to serialize deployments.
- Use release sequence numbers or monotonic revisions.
- Bind artifact digest and config revision to the deployment run.
- Track platform-returned operation IDs.
- Enforce supersede rules: when a newer release replaces an older one, the old pipeline stops or transitions to Superseded.
- Compare current desired revision against the revision the pipeline is tracking.

If newer pipelines are allowed to replace older ones, the older pipeline must never treat the newer candidate's status as its own success. Release records must identify which deployment is the active target.

When deploying multiple services concurrently, scope concurrency to resource boundaries. Two independent services can deploy in parallel; two pipelines updating one Deployment or running migrations against one database must be coordinated.

## 13. Handling eventual consistency

Some control planes update status under eventual consistency. Immediately after successful submission, reads might not yet reflect the resource or might still return an older revision. This is not necessarily an error.

Pipelines should:

- Use the returned operation ID or resource ID instead of name lookups where possible.
- Retry read queries within a bounded window when encountering transient not-found states.
- Distinguish temporary Not Found from genuinely deleted or mis-scoped resources.
- Compare generation/revision to verify you are observing the right change.
- Avoid resubmitting create requests merely because reads have not yet surfaced the result.
- Transition to unknown and reconcile if unable to determine status within limits.

Eventual consistency is not an excuse to wait indefinitely. Maintain deadlines and evidence to classify state as converging, delayed, failed, or unknown.

## 14. From rollout completed to runtime verification

A platform may report rollout completion while the application still fails along real user paths. Some defects appear only when requests traverse DNS, TLS, ingress, authentication, service discovery, or external dependencies.

After rollout completes, pipelines should execute appropriate checks:

1. Confirm instance health and readiness endpoints.
2. Send smoke requests through the real access path, not merely localhost inside the container.
3. Verify responses and written or read data.
4. Confirm required dependencies and queue consumers.
5. Check error metrics, latency, and saturation after traffic starts.
6. Verify the serving version/digest matches the release record.
7. For business changes, run synthetic journeys or sample reconciliation.

An HTTP 200 health endpoint does not prove payments, order creation, or message processing work. Business checks should use isolated test data and test accounts to prevent unwanted side effects.

If rollout completes yet smoke tests fail, the pipeline must block promotion and trigger remediation. Never mark a release successful solely because the orchestrator finished swapping replicas.

## 15. Persisting evidence and supporting resume after CI runner loss

Pipeline runners can restart after submitting a command but before receiving completion results. To resume without duplicating operations, persist metadata immediately upon submission.

An illustrative tracking record:

~~~yaml
release_id: orders-api-4.8.0-staging
pipeline_run_id: run-842
target:
  cluster: staging-cluster
  namespace: orders
  resource: deployment/orders-api
request:
  operation_id: op-8421
  desired_revision: "42"
artifact:
  image_digest: "sha256:..."
tracking:
  state: progressing
  submitted_at: "2026-12-02T09:00:00Z"
  deadline_at: "2026-12-02T09:15:00Z"
~~~

This illustrates structure, not a mandatory schema. Never store secrets, tokens, or connection strings in tracking records. Actual values must come from submission responses and the registry/control plane.

When a new runner takes over:

1. Read the release tracking record.
2. Validate target and release ID.
3. Query the current operation/resource.
4. Compare revision, generation, or digest against the expected candidate.
5. Resume tracking if the exact operation is still running.
6. If already finished, run or re-verify outcome checks per policy.
7. If not found or state is unknown, reconcile before resubmitting.

Status in the tracking record is only the pipeline's tracking log; platform state is the source of truth for live resources. When the two diverge, query and reconcile rather than picking whichever value looks more convenient.

## 16. Example: tracking a Kubernetes rollout in CI/CD

Suppose a pipeline deploys Orders API to the staging namespace. The artifact is built and its digest verified. The pipeline submits the new manifest:

~~~bash
kubectl apply -f deployment.yaml
~~~

If the command exits 0, the pipeline records that the API server accepted the request. Next, it monitors the Deployment:

~~~bash
kubectl rollout status deployment/orders-api --timeout=5m
~~~

While waiting, the pipeline can query structured status to check `generation`, `updatedReplicas`, `availableReplicas`, and `conditions`. It also collects events if rollout stalls.

Once rollout status succeeds, the pipeline continues:

- Verify image digests in running Pods.
- Check Ready replica count against policy.
- Send smoke requests through staging ingress.
- Execute a test order journey and reconcile data.
- Inspect error rate and latency over an observation window.
- Store the release record with revision, digest, and outcomes.

If rollout status times out, the pipeline does not immediately re-run `apply` or assume rollback. It inspects the Deployment, Pods, events, and revisions to see whether it is waiting on images, lacking resources, crashing, or failing readiness. If another pipeline replaced the revision, the older run is marked Superseded per policy.

## 17. Common mistakes when monitoring target platforms

| Symptom | Possible cause | Remediation |
|---|---|---|
| Deploy command returns 0 while app is unready | Only submission succeeded; rollout not awaited | Monitor operations and readiness |
| Pipeline reports success on a newer revision | Multiple pipelines mutated the same resource | Bind revision/operation IDs and control concurrency |
| Resource missing immediately after submit | Control plane eventual consistency | Bounded read retries; avoid blind resubmission |
| Deployment Available while rollout unfinished | Old replicas still serving | Check updated/available replicas and revision |
| Rollout timed out yet resource keeps changing | Caller timeout does not cancel controller | Query state and reconcile |
| Watch stream dropped events | Disconnect or limited event retention | List current state then resume watch |
| Webhook reports Succeeded while resource mismatches | Delayed, duplicate, or unrelated operation event | Read authoritative state and verify revision |
| Rollout completed yet smoke tests fail | Platform health misses business journeys | Block promotion and investigate app |
| Pipeline waits forever | Missing overall deadline or terminal state handling | Enforce deadlines and handle unknown/failure explicitly |

When investigating, align timestamps across submission, operation acceptance, controller events, resource revisions, Pod startup, readiness, and smoke tests. This timeline pinpoints whether faults occurred in submission, control plane, scheduler, runtime, or application.

## 18. Checklist for post-submission tracking

Before marking a release complete, verify:

- [ ] Exit code and output of submission commands are recorded.
- [ ] Request accepted is distinguished from rollout completed.
- [ ] Resource ID, operation ID, release ID, and target environment are persisted.
- [ ] Artifact digest and config revision match the expected candidate.
- [ ] The exact revision/generation of the deployment is tracked.
- [ ] Desired state and observed state are reconciled.
- [ ] Polling/watches/events include timeouts, retries, and reconciliation.
- [ ] Events or callbacks are authenticated and handle duplicates, delays, and out-of-order delivery.
- [ ] Rollout completion criteria are defined per platform and workload.
- [ ] Progress deadlines and overall pipeline deadlines are distinguished.
- [ ] Mechanisms handle concurrent pipelines and superseded releases.
- [ ] On timeout or runner loss, pipelines can resume from operation IDs.
- [ ] Failure diagnostics capture conditions, events, logs, and resource status.
- [ ] Smoke tests pass over real access paths.
- [ ] Health, metrics, and business verification justify promotion.
- [ ] Release records store evidence and final outcomes.

Successful command submission confirms only that the request was accepted under the tool's contract. Pipelines must keep tracking the resource or operation at the exact revision until the platform converges, rollout criteria pass, and the application clears live verification. When status is bound to release ID, artifact digest, and revision, CI/CD handles asynchronous state, timeouts, delayed events, and concurrent pipelines without false success reports.
