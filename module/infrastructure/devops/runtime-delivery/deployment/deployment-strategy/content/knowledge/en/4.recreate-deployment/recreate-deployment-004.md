# Planning Maintenance Windows and Communicating User Impact

The **Recreate** strategy replaces the entire old Pod group before starting the new Pod group. For a service with only one Deployment and one set of serving endpoints, there will be a period when no Pods are ready to receive requests. Therefore, the operations team must proactively schedule a maintenance window, prepare transition steps, and clearly communicate the impact to users.

This lesson belongs to the **Recreate Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. It guides how to estimate downtime, choose maintenance timing, prepare applications and data, coordinate stakeholders, communicate before/during/after the change, and decide on rollback when the release fails to meet requirements.

## 1. Why Does Recreate Need a Maintenance Window?

For a Deployment using the `Recreate` strategy, Kubernetes stops Pods belonging to the old ReplicaSet before creating Pods for the new version. This avoids having two versions of the same Deployment running simultaneously during replacement. That is useful when the application does not support running two versions in parallel, but it creates a service gap.

```text
Before release           During replacement              After release

Service                  Service                       Service
   |                        |                              |
   v                        v                              v
Pod v1  Pod v1           No ready endpoints            Pod v2  Pod v2
Ready   Ready            (downtime may occur)          Ready   Ready
```

For example, an API has three `v1` Pods. When updating the Deployment to `v2`, the controller terminates the old Pod group before creating the new Pod group. While the new Pods have not yet started and passed readiness probes, the Service has no ready backends from that Deployment. Requests sent to the service may time out or receive errors depending on the gateway, load balancer, and connection-handling policy.

Recreate does not necessarily take down the entire product if the system still has an independent cluster, a replica in another region, or an alternate serving path. However, the deployment team must prove that the fallback path works and has sufficient capacity. Do not assume that multiple replicas within the same Deployment will automatically maintain availability during Recreate.

## 2. Distinguishing Maintenance Window from Actual Downtime

A **maintenance window** is the announced period reserved to perform the change. **Actual downtime** is the period during which a function or service fails to meet agreed serving criteria. These two durations are not the same.

For example, a team might set a 45-minute maintenance window, while API downtime lasts only 7 minutes. The rest is used for pre-checks, waiting for tasks to finish, post-deployment verification, and deciding to reopen traffic. Conversely, downtime can exceed the planned window if images fail to pull, migrations take too long, or health checks fail.

When planning, define the following milestones separately:

| Milestone | Meaning | Evidence to Record |
| --- | --- | --- |
| Maintenance start | Time maintenance status or feature restriction is announced | Timestamp from status page, gateway, or ops tool |
| Stop accepting new actions | System starts rejecting or pausing new requests/tasks | Verification results at ingress/API and queues |
| Start stopping old version | Old Pods receive termination requests | Kubernetes events, lifecycle logs, timestamps |
| New version ready | New Pods pass startup/readiness and have endpoints | Pod conditions, EndpointSlice, probes, and app logs |
| Reopen traffic | Gateway or orchestration allows user access | Route/configuration and test requests |
| Maintenance end | Business flows have been verified | Smoke tests, metrics, and owner sign-off |

Do not measure duration solely from running `kubectl apply` to when the Deployment reports completion. Users may already be impacted before that point, or still unable to access the service after Kubernetes reports a successful rollout.

## 3. Estimating Maintenance Window Duration

Estimates must cover the entire workflow, including dependent steps and verification time. A simple planning model is:

\[
T_{window} = T_{prepare} + T_{drain} + T_{replace} + T_{validate} + T_{buffer}
\]

Where:

- `T_prepare`: checking prerequisites, announcing maintenance, stopping new tasks, and completing preparation steps.
- `T_drain`: waiting for in-flight requests, long-lived connections, and background tasks to finish or transition to a safe state.
- `T_replace`: stopping old Pods, pulling images, starting new Pods, loading config, and initializing the application.
- `T_validate`: verifying health, endpoints, business flows, data, and dependencies.
- `T_buffer`: contingency margin for network variance, image pulls, startup time, and minor issue handling.

Hypothetical example for an internal service:

| Stage | Estimate |
| --- | ---: |
| Preparation and blocking new operations | 4 minutes |
| Draining in-flight requests and jobs | 5 minutes |
| Replacing Pods, starting application | 8 minutes |
| Technical and business verification | 7 minutes |
| Buffer | 11 minutes |
| **Total expected window** | **35 minutes** |

These numbers merely illustrate the calculation method. Use data from previous deployments, test in a similar environment, and measure actual startup times. If no historical data exists, explicitly note uncertainty and increase the buffer.

### Factors That Extend Duration

- Large images, slow registries, nodes lacking image cache, or pulling images remotely.
- Pods waiting for volume attach/mount, DNS, secret managers, or dependent services.
- Applications running migrations, warming caches, loading models, or performing long initialization tasks.
- `startupProbe` or `readinessProbe` needing multiple checks before Pods are marked Ready.
- Long requests, WebSockets, gRPC streams, or workers needing to finish tasks before exiting.
- Databases holding locks, migrations waiting on transactions, or lengthy backups/restores.
- Insufficient quota, CPU, RAM, IPs, or nodes to start the new Pod group.

For reliable estimates, record the timing of each milestone across several rehearsals. Use conservative values suited to the service's criticality, rather than committing to the fastest deployment run.

## 4. Choosing Maintenance Timing and Scope

A good time is when usage is low and those who depend on the service can tolerate disruption. "Nighttime" is not always low-risk: reporting, batch, reconciliation, synchronization, or backup jobs may run during those hours.

Before choosing a schedule, check:

1. **Traffic patterns:** peak hours, days of the week, seasonality, campaigns, and known load spikes.
2. **Scheduled jobs:** backups, batches, reconciliations, data syncs, cron jobs, and queue processing schedules.
3. **Internal dependencies:** which services call the API, and which teams need data or dashboards during the maintenance period.
4. **External dependencies:** partners, webhooks, payment providers, authentication systems, or customer integrations.
5. **Support availability:** whether on-call engineers, service owners, DBAs, security, and people authorized to decide on rollback are available for the entire window.
6. **Other change schedules:** avoid bundling multiple independent changes into the same window, which makes root-cause identification harder if errors occur.

Notification scope must be specific. If only order creation is affected, explicitly state whether catalog browsing or login remains operational once verified. If impact scope cannot be isolated, announce that the entire service may be unavailable.

### Identifying Affected Users and Systems

List dependent parties along the request path:

```text
Users / Client Applications
          |
          v
DNS / CDN / Load Balancer / API Gateway
          |
          v
      Service / Ingress
          |
          v
    Recreate Deployment
          |
          +------> Database
          +------> Cache
          +------> Queue / Worker
          +------> Partner Services
```

For each party, document the behavior when endpoints are unavailable: displaying a notice, retrying, queuing, rejecting requests, or requiring operator intervention. This avoids failing to notify a machine-to-machine integration even when the UI displays a maintenance page.

## 5. Preparing the Application and Kubernetes Before the Maintenance Hour

Before stopping the old version, confirm the new version can start under production conditions. Key checks include:

- The image exists in the registry with the exact digest, can be pulled with ServiceAccount/node permissions, and matches node architecture.
- ConfigMaps, Secrets, environment variables, certificates, and permissions are prepared.
- Resource requests/limits, storage, quotas, and node capacity suffice for new Pods.
- Readiness probes report success only when the application can genuinely accept and process required requests.
- Startup probes suit initialization time; liveness probes do not restart the application solely because an external dependency is temporarily slow.
- Migrations have been reviewed, have data-protection plans, and do not rely on two versions running concurrently if the application does not support it.
- Previous-version images, manifests, and configurations exist for redeployment if needed.

Abbreviated example configuration for a Recreate Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: checkout
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

This is an illustrative example; replace image digest, namespace, ports, and probes per the real application. `terminationGracePeriodSeconds` gives the process time for controlled exit. It does not eliminate Recreate downtime and can lengthen the window if the application waits for requests or tasks to finish.

### Draining Requests and Background Tasks

When maintenance starts, a procedure must stop accepting new work before stopping Pods:

- Pause schedules that create new jobs or switch workers to stop pulling additional messages if business logic permits.
- Wait for in-flight requests to complete within the defined timeout.
- For WebSockets/gRPC streams, notify connection closure or give clients time to reconnect.
- Ensure tasks can be safely retried; critical write operations need idempotency keys or deduplication mechanisms.
- Record remaining messages in queues, running jobs, and retried jobs to check after reopening the service.

`preStop` hooks and graceful shutdown can assist draining, but exact behavior depends on the application, ingress/controller, and how the platform delivers termination signals. Test this flow before the production window. Do not rely on a fixed `sleep` duration as proof that all connections have completed.

## 6. Protecting Data and Dependencies During Service Downtime

Recreate reduces the time two versions operate concurrently in one Deployment, but does not automatically make data changes safe. Migrations may already complete before new Pods are Ready; if rolling back to the old application, the old version must still be able to read the current schema and data.

Before the maintenance window:

- Confirm the latest backup, timestamp, scope, and backup accessibility.
- If migrations alter the schema, classify changes as backward-compatible or breaking; define how to roll back or roll forward.
- Check open transactions, locks, data-writing jobs, and queues that may continue generating messages.
- Define how incoming requests are handled during maintenance: explicitly rejected, safely buffered, or retried by clients.
- Plan reconciliation for operations occurring right at the stop/open boundary.

Do not default to database restore as the first rollback option. Restoring can lose valid transactions created after the backup point. If new code is buggy but the schema remains compatible, application rollback is usually less disruptive. If data has been irreversibly transformed, consider roll forward or controlled data recovery.

## 7. Communicating the Maintenance Plan

Good communication informs users which service is affected, when, what they need to do, and where to receive updates. Content should be concise yet specific enough for recipients to act.

### Minimum Notification Content

| Component | Must State | Example |
| --- | --- | --- |
| Service/scope | Affected product, feature, or API name | Payment gateway and transaction creation API |
| Time | Date, expected start/end time, and time zone | 22:00–22:35, Vietnam Time (UTC+7) |
| Impact | Unavailable, read-only, degraded, or partial feature disablement | Unable to create new transactions; transaction history remains viewable if verified |
| User action | Tasks to complete beforehand and actions to avoid during maintenance | Save work in progress; do not repeatedly submit payment requests |
| Status updates | Status page, support channel, or point of contact | Follow the service status page |
| Extension plan | How updates will be sent if exceeding expected duration | Update status and new estimated time |

Always specify the time zone, especially when users or operations teams span multiple countries. Use unambiguous dates and avoid vague phrases like "tonight" if the notice might be read in another time zone.

### Phased Notification Schedule

1. **Before maintenance:** Send notice early enough according to impact severity and service agreements. Send a reminder close to start time if users need to prepare.
2. **At start:** Update status to under maintenance, record actual start time, and confirm impact scope.
3. **During maintenance:** Update when significant changes occur, progress is delayed, or rollback is decided. Do not send repetitive updates without new information.
4. **Upon completion:** Confirm the service has reopened, list verified features, and explain how to report issues if users still encounter problems.
5. **After prolonged incidents:** When needed, send a post-incident report detailing impact duration, effect, and remediation actions per organizational communication policy.

Channels may include email, in-app banners, status pages, support channels, and direct notices to integration teams. Choose channels based on the audience; a status page post may not suffice if customers expect emails or partners require direct notification.

### Pre-Maintenance Notice Template

```text
Subject: Scheduled Maintenance for [Service Name] — [Date]

We will perform maintenance on [Service Name] at:
- Time: [Start time] to [Expected end time], [Time zone]
- Scope: [Affected features/APIs]
- Expected impact: [Unavailable / read-only / partial disruption]

Please [actions to complete before maintenance]. During this period,
please [instructions to avoid duplicate actions or recommended workarounds].

We will post progress updates at [status channel]. If the maintenance
window changes, we will announce it on this channel.

Support contact: [Support channel or point of contact]
```

### Extended Maintenance Update Template

```text
Update on [Service Name] — [Update timestamp, time zone]

Maintenance is taking longer than expected due to [brief shareable description].
The service is currently [status/impact scope].

Next update at: [Timestamp].
Follow updates at: [Status channel]
```

### Completion Notice Template

```text
[Service Name] has resumed normal operation as of [Timestamp, time zone].

We have verified [key verified functions]. If you still encounter errors,
please retry following [instructions if applicable] or contact [support channel]
with the timestamp and request ID if available.

Thank you for your patience during the maintenance window.
```

Do not claim all features are working if the team only checked an endpoint or homepage. Completion notice content must be based on smoke test results and the verified scope.

## 8. Coordinating During the Maintenance Window

One coordinator should act as the single point of contact for status updates and decisions based on agreed criteria. Roles may include:

| Role | Responsibility |
| --- | --- |
| Incident/change lead | Confirms start, tracks timeline, decides to proceed or roll back per approved thresholds |
| Deployer | Executes Kubernetes changes, monitors Pods, events, and endpoints |
| Application owner | Checks logs, health checks, and business flows |
| DBA/data owner | Monitors migrations, backups, integrity, and data compatibility |
| Communications lead | Updates status page, notifies customers and dependent teams |
| Business validator | Runs real-world scenarios and confirms the service can reopen |

In small teams, one person may cover multiple roles, but it must be clear who holds authority to halt changes and who validates business outcomes. Do not let the deployer assume the service is ready based solely on Pod status.

### Pre-Start Checklist

- [ ] Correct image version, manifest, configuration, and namespace are approved.
- [ ] Required backups or restore points exist; status and access permissions have been checked.
- [ ] Dependencies and affected teams have been notified.
- [ ] On-call engineer, service owner, and rollback decision-maker are present.
- [ ] Required metrics, logs, traces, and dashboards are operational.
- [ ] Start criteria, stop criteria, time limits, and rollback plan exist.
- [ ] Methods to drain requests, background jobs, and handle retries are defined.

### Deployment Checklist

- [ ] Record start timestamp and update maintenance status.
- [ ] Stop accepting new operations as planned; monitor active requests and jobs.
- [ ] Execute Recreate change and monitor Pod/Deployment status.
- [ ] Check image, config, volume mounts, probes, events, and startup logs.
- [ ] Confirm EndpointSlice/Service has Ready backends.
- [ ] Run smoke tests from a user-like access path.
- [ ] Check data, queues, workers, and critical integrations.
- [ ] Reopen traffic only after the responsible lead confirms criteria pass.

### Post-Reopen Checklist

- [ ] Monitor error rate, timeouts, latency, restarts, and resources for the defined observation window.
- [ ] Verify live requests and representative business transactions.
- [ ] Reconcile jobs, messages, and deferred operations during the maintenance window.
- [ ] Send completion notice based on verified results.
- [ ] Archive timeline, actual downtime, variance from estimates, and lessons learned.

## 9. Setting Stop Criteria and Rollback Plan

Before maintenance, the team must agree on when to proceed, when to pause, and when to revert to the previous version. For example, stop criteria could be:

- New Pods fail to become Ready within the allotted time limit.
- The application cannot connect to essential databases, caches, or authentication services.
- Business smoke tests fail or data is inconsistent.
- Error rate, timeouts, or latency exceed approved thresholds.
- Insufficient time remains to complete verification within the window, and continuing increases risk.

Application rollback using the previous revision can be executed via:

```bash
kubectl rollout history deployment/checkout-api -n checkout
kubectl rollout undo deployment/checkout-api -n checkout
kubectl rollout status deployment/checkout-api -n checkout
```

With Recreate, rollback must also stop the current Pod group before creating the old revision's Pod group, so an additional downtime interval may occur. Factor this duration into RTO and contingency planning. The `rollout undo` command does not restore databases, queues, files, or modified transactions.

If rollback is unsafe because the schema has changed, the team must consider rolling forward, fixing configuration, or controlled data recovery. Decisions must be based on data compatibility and consequences for transactions generated during maintenance.

When the window is nearly exhausted and the service has not met criteria, the coordinator must communicate the status and next update time. Do not reopen traffic merely to meet the announced end time if safety checks have not passed.

## 10. Practice: Planning a Recreate Deployment

**Context:** The operations team is preparing to update `checkout-api` from `v1` to `v2`. The order-creation API needs to stop accepting requests during replacement. The team chose Recreate because two versions cannot safely run together with a dependent component. The practice environment includes a Kubernetes Deployment, Service, database, dashboard, and a simulated status page channel.

### Part A — Identify Impact

1. Draw the request path from clients to the Service and dependencies.
2. List affected features, features that can continue, and integration teams needing notification.
3. Check traffic schedules, batch jobs, backups, and business events on the planned day.
4. Define how new requests are rejected, in-flight requests drained, and client retries handled.

### Part B — Estimate the Window

1. Run a rehearsal in a production-like environment and record old Pod stop time.
2. Measure image pull, application startup, readiness, and smoke test times.
3. Estimate drain time, data verification, and buffer.
4. Calculate total window, choose the time zone, and document uncertainty.

### Part C — Draft Notifications

Draft a pre-maintenance notice with service, scope, time, time zone, impact, and required user actions. Prepare templates for extension updates and completion notices. Ask someone else to review whether recipients will accurately understand which features are disrupted.

### Part D — Rehearse Deployment and Decisions

1. Record baseline request rate, errors, latency, Pods, endpoints, and order-creation results.
2. Post maintenance status, stop accepting new requests, and drain in-flight operations.
3. Update the Deployment to Recreate; record timestamps when old Pods terminate, new Pods are Ready, and the Service has endpoints.
4. Run smoke tests and reconcile data, queues, and workers.
5. If criteria pass, open traffic and monitor post-release. If criteria fail, practice rolling back in the test environment and measure recovery time.
6. Send the completion notice or extension notice depending on the scenario.

### Result Record Sheet

| Item | Result to Record |
| --- | --- |
| Announced window | Start, expected end, time zone |
| Actual timeline | Maintenance start, stop accepting requests, old Pods terminated, new Pods Ready, traffic opened |
| Actual downtime | Duration and features actually unavailable |
| Technical checks | Pods, probes, endpoints, logs, and metrics |
| Business checks | Representative requests, transactions, data, and queues |
| Communication | Notices sent and update timestamps |
| Rollback | Yes/no; duration and verification results |
| Variance | Difference between plan and reality, root causes, and improvement actions |

## 11. Practice Completion Criteria

Learners complete the lesson when they can:

1. Explain why Recreate creates a service gap and why multiple replicas in the same Deployment do not eliminate that downtime.
2. Distinguish a maintenance window from actual downtime, and record verifiable measurement milestones.
3. Estimate duration based on draining, Pod replacement, readiness, verification, and buffer.
4. Identify affected users, API clients, background tasks, and dependent systems.
5. Prepare backups, data compatibility, old-version artifacts, and rollback conditions.
6. Draft pre/during/post-maintenance notices with specific times, time zones, scope, and actions.
7. Practice deployment or rollback in a test environment, record actual downtime, and verify business flows.

A well-planned maintenance window helps users prepare, helps the operations team control changes, and provides enough time for verification before reopening the service. With Recreate, honest communication and a recovery plan are part of deployment design, because the downtime interval is a consequence that must be managed from the start.
