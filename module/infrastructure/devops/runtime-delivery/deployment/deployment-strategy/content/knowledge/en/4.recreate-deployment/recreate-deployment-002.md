# Distinguishing Recreate from Uncontrolled Mass Changes

**Chapter: Recreate Deployment**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. In the runtime delivery workflow, Recreate is a rollout strategy orchestrated by the Kubernetes Deployment controller. This strategy stops the Pods of the current version before creating Pods of the new version. As a result, it creates an intentional and predictable outage window in the release plan.

The key distinction is that **Recreate has a clear sequence, desired state, and tracking mechanism**. An uncontrolled mass change typically affects multiple Pods or resources simultaneously without a plan for ordering, health conditions, blast radius, or recovery. Both can disrupt the service, but only Recreate is a rollout policy declared in the Deployment and executed by the controller.

## 1. What Does Recreate Actually Do?

A Deployment manages ReplicaSets; a ReplicaSet maintains the configured number of Pods. When the Deployment's Pod template changes, the Deployment controller creates a new revision and executes the rollout according to the declared strategy.

With `type: Recreate`, the general sequence is:

1. The Deployment requests scaling down the old ReplicaSet's Pod count to 0.
2. Old Pods terminate according to Kubernetes' shutdown mechanism, including the graceful termination period if configured.
3. Once the old Pods have terminated, the Deployment begins creating Pods from the new ReplicaSet.
4. New Pods start up, run startup/readiness checks, and are only added to Service endpoints when Ready.
5. The rollout completes when the Deployment reaches its desired state and the new Pods become available.

Timeline diagram:

~~~mermaid
flowchart TD
    A["Deployment running version A"] --> B["Pod template changed to version B"]
    B --> C["Controller scales ReplicaSet A to 0"]
    C --> D["Pod A terminates"]
    D --> E["Period with no serving Pods"]
    E --> F["Controller creates Pod B"]
    F --> G["Startup and readiness checks"]
    G --> H{"Is Pod B Ready and available?"}
    H -->|Not yet| G
    H -->|Yes| I["Service adds endpoint B to serve traffic"]
    I --> J["Rollout complete"]
~~~

During the interval from when old Pods stop serving until new Pods become Ready, the Service may have no available endpoints. New requests may fail or time out depending on the client, load balancer, and retry mechanisms. Therefore, Recreate typically incurs downtime and should be chosen when the service can tolerate this interruption.

Recreate does not mean Kubernetes deletes the Deployment and recreates it from scratch. The Deployment, selector configuration, and ReplicaSet history remain managed by the controller. What gets replaced are the Pods belonging to the old revision with Pods of the new revision in a stop-first, create-after sequence.

## 2. Why Is Recreate Different from Uncontrolled Mass Changes?

It is necessary to distinguish between the **visible outcome** and the **mechanism producing that outcome**. Both approaches can cause multiple Pods to stop operating during the same period. However, Recreate has a specific policy inside the Deployment object; uncontrolled changes are typically ad-hoc or batch operations lacking operational safeguards.

| Aspect | Controlled Recreate | Uncontrolled Mass Changes |
|---|---|---|
| Orchestrating actor | Deployment controller and ReplicaSet | Operator, script, or multiple independent actions |
| Scope | Pods belonging to the updated Deployment | May accidentally affect multiple workloads, namespaces, or nodes |
| Sequence | Stops old Pods first, then creates new Pods | May delete, restart, or alter configurations concurrently without a clear order |
| Versioning | New Pod template defines the image and config of the new revision | May mix different images, configs, or secrets if objects are updated inconsistently |
| Health checks | New Pods must pass readiness to be added to Service endpoints | May not wait for readiness or check post-action state |
| Tracking | Has Deployment revisions, ReplicaSets, rollout status, and events | Hard to know which actions ran, which objects changed, and what steps remain |
| Recovery | Can use an old revision to redeploy if history remains and data is compatible | Must manually identify and revert each change; initial state may be unknown |
| Repeatability | Same manifest and image can be reapplied following a procedure | Results depend on action order, scripts, and individual resource states |

For example, when updating an image in a Deployment with the Recreate strategy, the controller manages stopping the old revision and creating the new revision. Conversely, if an operator bulk-deletes Pods using a broad selector, edits images directly across multiple manifests, or swaps ConfigMaps or Secrets without a plan and restarts multiple workloads, the system can fall into an indeterminate state.

Deleting Pods belonging to a Deployment normally causes the ReplicaSet to create replacement Pods using the current Pod template. That **does not automatically create a new release** and is not equivalent to Recreate. If all Pods are deleted at once, the workload still has to wait for replacement Pods to start; if a wrong selector is used, Pods of other applications may be affected as well.

Uncontrolled mass changes are not a Kubernetes strategy. They are an operational practice lacking scope limits, ordering, verification, and recovery mechanisms.

## 3. How Is Recreate Declared in a Deployment?

The example below describes a Deployment with three replicas. When the Pod template changes from image version 1.8.0 to 1.9.0, the Deployment uses Recreate to replace the entire old Pod group before creating the new group.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: staging
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
        version: "1.9.0"
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: api
          image: registry.example.com/inventory-api:1.9.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 30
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
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Key points to understand in the manifest:

- `strategy.type: Recreate` selects the sequence of stopping the old Pod group before creating the new Pod group.
- `replicas: 3` is the desired number of Pods after the rollout completes. During the transition, serving Pods can drop to 0.
- `revisionHistoryLimit` retains a number of old revisions to support viewing history and rollback. Old revisions may be cleaned up when exceeding the limit.
- `progressDeadlineSeconds` allows the Deployment to record that a rollout has stalled within the specified timeframe; it does not automatically fix application errors or guarantee rollback.
- `terminationGracePeriodSeconds` gives the process time for graceful termination. The application should stop accepting new requests, finish or close in-flight requests, and close connections appropriately.
- `startupProbe` is for slow-starting applications; `readinessProbe` decides whether the Pod is ready to receive traffic; `livenessProbe` detects a hung or unhealthy process.

With Recreate, RollingUpdate's `maxSurge` and `maxUnavailable` parameters do not govern the rollout. They cannot be used to retain a portion of old Pods while creating new Pods. If the requirement is to always have old Pods serving while new Pods start up, Rolling Update or another routing strategy must be considered.

In practice, immutable image tags or verified image digests should be used. Tags can be overwritten, causing the same manifest to reference different image contents at different times. A release must be traceable to the exact image, commit, configuration, and deployment timestamp.

## 4. What Does Readiness Control, and What Doesn't It Control?

Health checks help determine whether new Pods can join serving traffic. They do not eliminate the service gap inherent in the Recreate sequence.

| Mechanism | Role in Recreate | Limitation |
|---|---|---|
| Startup probe | Waits for the application to finish starting before other probes begin | Does not keep old Pods alive while new Pods start |
| Readiness probe | Adds a new Pod to Service endpoints only when it can accept requests | If new Pods fail to become Ready, the service may remain without endpoints |
| Liveness probe | Restarts the container when the process no longer operates per probe conditions | Continuous restarts can prolong downtime |
| Graceful termination | Gives the application time to stop accepting requests and close connections | Does not guarantee zero downtime between two revisions |
| Rollout status | Indicates whether the Deployment is progressing and reaches its desired state | Does not replace business-logic testing or metric observation |

The readiness endpoint should reflect actual request-serving capability. If the application needs to load configuration, initialize caches, or establish database connections before accepting requests, readiness should only succeed after those mandatory steps complete.

Liveness should not mechanically perform deep checks on every external dependency. When the database is temporarily slow, if every Pod fails liveness and restarts, the incident can escalate further. Distinguish process failures from dependency failures to avoid creating restart loops.

After Pods are Ready, perform an additional business-request check or appropriate smoke test. A `/readyz` endpoint returning HTTP 200 does not prove that order creation, data queries, or message processing flows work properly.

## 5. Controlling Scope and Observing Rollouts

Before executing a Recreate deployment, operators must know exactly which Deployment will change and which services will experience downtime.

Recommended control workflow:

1. Identify the namespace, Deployment name, selector, and current replica count.
2. Record the running image, current revision, related configuration, and Service status.
3. Verify the new image has been pushed to the registry, can be pulled, and has passed testing.
4. Confirm the maintenance window, on-call personnel, stakeholder notifications, and recovery plan.
5. Verify whether database migrations, APIs, message formats, and dependencies are compatible with the new version.
6. Apply changes within the defined Deployment scope.
7. Monitor old Pod termination, new Pod creation, and readiness.
8. Run smoke tests, observe metrics/logs, and verify business metrics.
9. Conclude the release only when the service is stable and verification evidence exists.

Read-only commands for inspecting before and during a rollout:

~~~bash
kubectl get deployment inventory-api -n staging
kubectl describe deployment inventory-api -n staging
kubectl get replicasets -n staging -l app=inventory-api
kubectl get pods -n staging -l app=inventory-api -o wide
kubectl rollout history deployment/inventory-api -n staging
kubectl rollout status deployment/inventory-api -n staging --timeout=10m
kubectl get events -n staging --sort-by=.lastTimestamp
~~~

Apply the reviewed manifest:

~~~bash
kubectl apply -f inventory-api-deployment.yaml
~~~

While the rollout runs, observe Pods and the Deployment across terminals or dashboards:

~~~bash
kubectl get pods -n staging -l app=inventory-api -w
kubectl get deployment inventory-api -n staging -w
~~~

Signals to observe:

- Number of old Pods terminated and number of new Pods starting.
- Whether new Pods are in Pending, ContainerCreating, Running, Ready, or CrashLoopBackOff state.
- Image pull errors, mount errors, quota exhaustion, or insufficient node resources.
- Startup/readiness/liveness probe failures.
- Deployment conditions and events reporting a stalled rollout.
- Error rate, latency, request timeouts, connection counts, and business metrics after the service resumes.

If the rollout is slow, determine the root cause from Pod events, container logs, resource requests/limits, registry, and dependencies. Do not repeatedly delete Pods or modify multiple objects at once without knowing the cause; doing so can destroy diagnostic data and prolong recovery time.

## 6. Suitable and Unsuitable Scenarios for Recreate

**Consider Recreate when:**

- The workload tolerates a scheduled downtime window.
- Only one version of the process is allowed to run at a time—for instance, stateful applications or tasks that do not support parallel execution.
- Two versions accessing shared resources simultaneously could cause conflicts, and the development team has confirmed stop-first, start-after is the right requirement.
- The environment has constrained resources and cannot sustain two Pod groups during version transition.
- The maintenance procedure has notifications, testing, and a recovery plan.

**Do not choose Recreate when:**

- The service requires near-zero downtime.
- There is no maintenance window or failed requests during startup cannot be tolerated.
- The new application frequently takes a long time to start or requires significant warm-up time.
- There is no plan to handle a new image that fails to start.
- Database migrations are incompatible and could prevent the old version from running again.
- Telemetry is insufficient to determine when the service has recovered.

For example: an internal worker allowed to run only one instance to prevent two processes from handling the same batch may suit Recreate if locking and task recovery mechanisms are in place. A public payment API with strict SLOs generally does not suit Recreate's default downtime window; Rolling Update, Blue-Green, or Canary must be evaluated alongside data compatibility.

Recreate is also not a substitute for leader election, distributed locks, or idempotency. If the requirement is that only one process processes data at a time, the application still needs to protect that correctness across node failures, manual interventions, or multiple controllers.

## 7. Rollback When the New Version Does Not Work

Recreate does not automatically restore the old revision just because new Pods are not Ready. Once the old Pod group has terminated and the new group fails, the service may remain unavailable until the operator decides to roll back or deploy a fix.

If the Deployment still retains old ReplicaSets, you can inspect history and revert the Deployment to a previous revision:

~~~bash
kubectl rollout history deployment/inventory-api -n staging
kubectl rollout undo deployment/inventory-api -n staging
kubectl rollout status deployment/inventory-api -n staging --timeout=10m
~~~

After rolling back, verify:

- Has the old ReplicaSet scaled up and are the old Pods Ready?
- Does the Service have healthy endpoints?
- Do the running image and configuration match the expected revision?
- Have error rate, latency, and business success rate returned to acceptable levels?
- Are databases, caches, messages, and files modified by the new version still compatible with the old version?

Application rollback does not automatically roll back data. If the new version ran a destructive migration or made irreversible data changes, restoring the old image may prevent the old application from reading the data. Therefore, schema changes should follow an expand-first approach, switch read/write logic afterward, and delete old structures only when no dependent versions remain.

If the old revision is no longer in ReplicaSet history, the manifest and image saved in the release record must be redeployed. This is why artifacts, image digests, configurations, and revision information must be preserved before starting.

A rollback is only considered complete once the service has recovered and evidence exists from health checks, endpoints, metrics, and business testing. A successful undo command only indicates that the control operation was accepted.

## 8. Common Operational Mistakes

| Mistake | Consequence | Control Measure |
|---|---|---|
| Assuming Recreate is zero-downtime because Kubernetes manages it | Release plan fails to account for the period without endpoints | Define and announce a maintenance window |
| Deleting Pods with a broad selector to "refresh" the app | May delete the wrong workloads or make all replicas unavailable at once | Use manifests and the exact Deployment; verify selectors before acting |
| Not waiting for new Pods to become Ready | Concluding the release while the app cannot yet serve | Monitor rollout status and readiness |
| Liveness probe checking every dependency | Dependency issues can cause many Pods to restart continuously | Design probes according to each probe's exact responsibility |
| Using overwritable image tags | Unable to identify the exact running binary | Use immutable tags or digests |
| Deleting old ReplicaSets too early | Losing a convenient rollback path | Configure revision history and store release artifacts |
| Checking only that Pods are Running | Containers may be Running but not Ready or have business-logic errors | Verify endpoints, smoke tests, and metrics |
| Rolling back code without checking schema | Old version may fail when reading new data | Maintain schema compatibility during transitions |

## 9. Practice Lab: Controlled Recreate Deployment

Perform in a recoverable lab or staging namespace. Do not execute disruptive operations in production without an approved plan.

**Step 1 – Record baseline state**

- Select a test Deployment with two different image versions.
- Record namespace, selector, replicas, image, revision, and Service endpoints.
- Send periodic test requests to observe outage duration.
- Record baseline error rate and latency.

**Step 2 – Declare Recreate**

- Set `strategy.type: Recreate` in the Deployment manifest.
- Verify the selector matches the Pod template labels.
- Confirm the new image exists and can be pulled.
- Review readiness, startup, liveness probes, and graceful termination period.

**Step 3 – Deploy the new version**

- Update the Pod template to the new image version.
- Apply the manifest.
- Observe old Pods terminating before new Pods are created.
- Record when no endpoints remain, when new Pods become Ready, and when requests succeed again.

**Step 4 – Verify**

- Check that the Deployment and ReplicaSet reached the desired state.
- Confirm all new Pods are running the correct image.
- Call health endpoints and at least one representative business flow.
- Compare error rate, latency, and logs across the entire release window.

**Step 5 – Test rollback in the lab**

- Record the old revision and image before testing.
- Revert the Deployment to the old revision using rollout undo.
- Observe the Recreate sequence during recovery.
- Confirm old Pods are Ready, Service has endpoints, and business requests work.
- Record rollback duration and any data changes not automatically reverted.

### Record Sheet

| Item | Result to Record |
|---|---|
| Deployment / namespace | Resource name and impact scope |
| Old / new revision | Revision, image tag, or digest |
| Rollout sequence | Timestamp when old Pods terminated and new Pods started |
| Measured downtime | Duration without serving endpoints and number of affected requests |
| Health checks | Startup, readiness, liveness, and results |
| Observability | Error rate, latency, logs, events, and business metrics |
| Resources | CPU, memory, replicas, and startup time |
| Rollback | Restored revision, duration, and verification results |
| Data compatibility | Whether the old version works with post-release data |

## 10. Criteria for Determining a Controlled Recreate

A Recreate deployment is controlled when the operations team can demonstrate that:

- The exact Deployment, namespace, and Pod selector were modified.
- The new Pod template explicitly specifies the release's image and configuration.
- The sequence of stopping the old revision then creating the new revision was monitored.
- Downtime was anticipated and measured.
- New Pods had to pass readiness before receiving traffic through the Service.
- Logs, events, metrics, and business tests exist to confirm the result.
- Old images, manifests, and revisions exist for recovery.
- Databases and shared data remain compatible after rollback.

Recreate is a deliberate deployment choice when a service tolerates stopping during version replacement or when two versions cannot run simultaneously. Its value lies in a sequence managed by the Deployment controller, an inspectable desired state, and a traceable rollout history. Without clear scope, health checks, observability, and a recovery plan, a mass change can produce similar downtime without the necessary controls.
