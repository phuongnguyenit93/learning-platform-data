# Integrating Deployments and Distinguishing Workflow State from Application Health

A developer submits a service deployment request through an Internal Developer Platform (IDP). The workflow generates manifests, updates the GitOps source, waits for the controller to sync, and runs a smoke test. The API returns status `Succeeded`. A few minutes later, the application starts returning 500 errors because a dependency is down. The portal still shows a green checkmark for the workflow, misleading users into thinking the application is healthy.

Another confusing scenario: the workflow runner times out and marks the job `Failed`, yet Kubernetes already rolled out enough replicas and the application is serving normally. The status of an execution run and the health of a workload are two different kinds of information.

In this lab, you will integrate a deployment workflow with Kubernetes, observe rollouts, readiness/liveness probes, and HTTP checks. You will intentionally introduce a readiness failure to see that a completed workflow can coexist with degraded application health, then recover and verify convergence.

This lab belongs to the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. The IDP is designed as **an internal product** enabling developers to self-serve service creation, resource provisioning, and deployment via golden paths. The exercise connects the service catalog, self-service API, workflow execution, deployment controller, health signals, and developer-facing status.

## 1. Hands-on objectives

After the lab, you will be able to:

1. Describe the flow from a deploy request to a ready workload.
2. Create a Kubernetes Deployment and Service with startup, readiness, and liveness probes.
3. Integrate apply, rollout wait, and smoke test steps into a workflow.
4. Distinguish workflow run state, deployment rollout state, and application health.
5. Observe the impact of readiness failures on Service endpoints.
6. Restore configuration, verify health, and clean up resources.
7. Propose how to display accurate status in the IDP portal/API.

## 2. Deliverables to produce

When finished, you will have:

- A dedicated sandbox namespace for the lab.
- A Deployment with two replicas.
- A Service pointing to ready Pods.
- Probes suited to the container lifecycle.
- A workflow sequence with validate, apply, rollout wait, and smoke test.
- An intentional health check failure.
- Evidence showing workflow status does not replace health status.
- An aggregated status record with timestamps and distinct data sources.

## 3. Architecture and state flow

~~~mermaid
flowchart TD
    DEV["Developer"]
    PORTAL["IDP portal / self-service API"]
    RUN["Workflow run"]
    APPLY["Apply desired deployment"]
    CTRL["Kubernetes deployment controller"]
    POD["Pods and probes"]
    SVC["Service endpoints"]
    SMOKE["Smoke / synthetic check"]
    STATUS["Status aggregation"]
    DEV --> PORTAL --> RUN --> APPLY --> CTRL --> POD
    POD --> SVC --> SMOKE
    RUN --> STATUS
    CTRL --> STATUS
    POD --> STATUS
    SMOKE --> STATUS
~~~

The lab uses three distinct statuses:

| Status | Question answered | Example |
| --- | --- | --- |
| Workflow run | How far did the execution run get? | Succeeded, Failed, Cancelled |
| Deployment rollout | Have desired replicas been rolled out? | Progressing, Available, Degraded |
| Application health | Can the application serve right now? | Healthy, Degraded, Unavailable |

A workflow run is a historical record of an execution and has an end time. Rollout reflects the controller driving the workload toward desired state. Application health is a dynamic signal that can change after the workflow has already completed.

## 4. Environment requirements

You need:

- A sandbox Kubernetes cluster where you can create namespaces and Deployments.
- `kubectl` configured for the right cluster/context.
- Permissions to create, read, update, and delete Deployments, Services, Pods, Events, and EndpointSlices in the lab namespace.
- A terminal able to reach the Kubernetes API.
- Permission to pull images from the container registry in use.
- A workflow runner/CI job capable of running `kubectl`; if unavailable, execute the steps manually first and then turn them into a pipeline.

Shell snippets in the lab use Bash. On Windows, run them in WSL or Git Bash; individual `kubectl` commands can run in PowerShell if you adjust shell syntax appropriately.

Do not run the lab on production or namespaces holding real workloads. If using a shared cluster, verify quotas and image pull policies before starting.

Check context and permissions:

~~~bash
kubectl config current-context
kubectl version --client
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n default
kubectl auth can-i create services -n default
~~~

If the cluster is managed by your organization, use the context granted for the sandbox. Do not alter kubeconfigs or others' credentials to bypass permissions.

## 5. Prepare the namespace

Create a dedicated namespace:

~~~bash
kubectl create namespace idp-lab
kubectl label namespace idp-lab purpose=hands-on-lab owner=platform-learning
kubectl get namespace idp-lab --show-labels
~~~

If the namespace already exists from a previous lab, verify it is your namespace and holds no non-lab resources before continuing. Never delete shared namespaces.

## 6. Create manifests for the sample application

The sample application uses NGINX to focus on the deployment lifecycle and HTTP health checks. The root endpoint returns HTTP 200 when the web server is running. In real systems, replace this endpoint with application-appropriate health endpoints and smoke tests.

Create `demo-app.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-web
  namespace: idp-lab
  labels:
    app.kubernetes.io/name: demo-web
    app.kubernetes.io/managed-by: idp-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: demo-web
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  minReadySeconds: 5
  progressDeadlineSeconds: 120
  template:
    metadata:
      labels:
        app.kubernetes.io/name: demo-web
    spec:
      containers:
        - name: web
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: demo-web
  namespace: idp-lab
spec:
  selector:
    app.kubernetes.io/name: demo-web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Image and resource limit values are for the lab only. In production, pin images by digest, use scanned images, and apply your organization's security context, network policies, identity, and policy controls.

## 7. Understand the role of each probe

| Probe | Question | On failure |
| --- | --- | --- |
| Startup | Has the application finished starting? | Kubernetes keeps checking startup; liveness/readiness are disabled until startup succeeds. |
| Readiness | Can the Pod receive traffic? | Pod is removed from Service endpoints for regular traffic. |
| Liveness | Is the process still functioning under defined conditions? | Container may be restarted after consecutive failures. |

Readiness should not be used as a substitute for liveness. A temporary dependency disconnect can make the app unready for traffic, but repeated restarts will not necessarily fix that dependency. Liveness should reflect the process's ability to keep operating; startup protects slow-starting apps from premature restarts.

In the lab, all three probes issue HTTP GET to `/`. That is a simple NGINX endpoint. Real applications should expose dedicated endpoints with clear semantics:

- `/health/live`: process can keep running.
- `/health/ready`: application can accept new requests with required dependencies.
- `/health/startup`: required initialization is complete.

Do not include every optional dependency in liveness. If a database hits an issue and liveness restarts all Pods simultaneously, the incident can escalate.

## 8. Apply the application for the first time

Apply the manifest:

~~~bash
kubectl apply -f demo-app.yaml
kubectl get deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web -o wide
kubectl get service demo-web -n idp-lab
~~~

Wait for rollout:

~~~bash
kubectl rollout status deployment/demo-web -n idp-lab --timeout=120s
~~~

Expected result is a Deployment with two desired replicas and two available replicas. If the command times out, do not immediately assume the app is definitely unhealthy. Inspect Pod conditions, Events, image pulls, scheduling, and probe failures to determine the cause.

## 9. Observe Kubernetes state

Run:

~~~bash
kubectl get deployment demo-web -n idp-lab -o wide
kubectl describe deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
kubectl get events -n idp-lab --sort-by=.lastTimestamp
~~~

Check:

- Do desired replicas equal available replicas?
- Do Pods have condition `Ready=True`?
- Are there any probe failures or abnormal restart counts?
- Does the Service have endpoints pointing to Ready Pods?
- Has the Deployment `observedGeneration` caught up to `metadata.generation`?

Deployment API acceptance does not mean rollout is complete. A completed rollout also does not prove every business operation works.

## 10. Test HTTP from inside the cluster

Send a smoke request from a temporary Pod:

~~~bash
kubectl run demo-smoke --namespace idp-lab --image=curlimages/curl:8.10.1 --restart=Never --rm -i --command -- curl -fsS --max-time 5 http://demo-web.idp-lab.svc.cluster.local/
~~~

If the image cannot be pulled or the cluster disallows temporary Pods, use an approved debug runner on the same network. Record status code, response time, and tested endpoint.

This is only a basic HTTP smoke test. For real apps, test meaningful behavior such as reading a health endpoint, querying a read-only API, or verifying required dependencies. Never run tests with side effects on production data.

## 11. Package the steps into a deployment workflow

In an IDP, a deployment workflow should separate these steps:

1. Validate inputs and deploy permissions.
2. Resolve service, environment, and manifest revision.
3. Check policies and quotas.
4. Apply desired state or update GitOps source.
5. Wait for deployment rollout.
6. Run smoke/synthetic checks.
7. Record release metadata and workflow result.
8. Continue monitoring application health after the workflow finishes.

Example shell script for an execution worker granted permission in the lab namespace:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="idp-lab"
DEPLOYMENT="demo-web"

echo "Step 1: apply desired state"
kubectl apply -n "$NAMESPACE" -f demo-app.yaml

echo "Step 2: wait for rollout"
kubectl rollout status "deployment/$DEPLOYMENT" \
  -n "$NAMESPACE" \
  --timeout=120s

echo "Step 3: verify ready replicas"
READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
  -o jsonpath='{.status.readyReplicas}')"
DESIRED="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
  -o jsonpath='{.spec.replicas}')"

test "$READY" = "$DESIRED"

echo "Step 4: run HTTP smoke test"
kubectl run "smoke-$RANDOM" \
  --namespace "$NAMESPACE" \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --rm -i \
  --command -- \
  curl -fsS --max-time 5 \
  "http://$DEPLOYMENT.$NAMESPACE.svc.cluster.local/"

echo "Deployment workflow completed"
~~~

This script illustrates the verification sequence. Production workflows must validate manifest revisions, pin images, check policies, set timeouts/deadlines, use short-lived identities, collect logs, and store release/run IDs. If deployments are managed via GitOps, the workflow should update the source revision and wait for controller sync instead of writing directly to resources outside the ownership model.

## 12. Workflow state model

A workflow run can have the following states:

| State | Meaning |
| --- | --- |
| Accepted | API received and validated basic request. |
| Queued | Waiting for execution capacity. |
| Running | Worker is executing the workflow. |
| WaitingForRollout | Waiting for controller to drive workload to desired state. |
| SmokeTesting | Running application checks. |
| Succeeded | Required steps of the run completed. |
| Failed | A required step failed or deadline expired. |
| Cancelled | Run cancelled by request or policy. |

The terminal state of a workflow run is the history of that execution. It does not flip from `Succeeded` to `Failed` merely because the application degrades afterward. The health monitor must update a separate application health record.

## 13. Deployment and application health state models

Deployment rollout can be described using:

- Desired generation and observed generation.
- Desired replicas.
- Updated replicas.
- Ready replicas.
- Available replicas.
- Progressing/Available conditions.
- Progress deadline and rollout events.

Application health can aggregate:

- Pod readiness and restart trends.
- Service endpoints.
- Synthetic HTTP checks.
- Dependency health.
- Error rate and latency.
- SLO/error budget signals.

Example status record:

~~~json
{
  "serviceId": "demo-web",
  "environment": "idp-lab",
  "workflowRun": {
    "runId": "run-1042",
    "state": "SUCCEEDED",
    "completedAt": "2026-12-01T10:05:00Z"
  },
  "deployment": {
    "generation": 3,
    "observedGeneration": 3,
    "desiredReplicas": 2,
    "readyReplicas": 2,
    "availableReplicas": 2,
    "rolloutState": "AVAILABLE"
  },
  "applicationHealth": {
    "state": "HEALTHY",
    "checkedAt": "2026-12-01T10:05:10Z",
    "signals": ["pod-readiness", "service-endpoints", "http-smoke"]
  }
}
~~~

This is an illustrative example. Each section needs timestamps, sources, and freshness. Never treat stale health data as current state.

## 14. Experiment: induce health degradation after workflow success

The goal is to create a safely observable situation: the workflow completed successfully, and then the readiness check starts failing.

Back up the current manifest:

~~~bash
cp demo-app.yaml demo-app.backup.yaml
~~~

Change the readiness path from `/` to `/not-ready`. Default NGINX does not have this path and returns HTTP 404. Keep startup and liveness paths at `/`:

~~~yaml
          readinessProbe:
            httpGet:
              path: /not-ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Update only the `readinessProbe` block in the Deployment. Apply the change:

~~~bash
kubectl apply -f demo-app.yaml
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web -w
~~~

After a few probe cycles, the new Pods should transition to `Ready=False`. The liveness probe continues succeeding because `/` still returns 200; the container does not need to restart. Service endpoints exclude unready Pods. Because the Deployment uses `maxUnavailable: 0` and `maxSurge: 1`, old Pods from the previous ReplicaSet can keep serving while the new rollout is blocked; the endpoint set may therefore still contain healthy old Pods.

Inspect:

~~~bash
kubectl get deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl describe pod -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
~~~

Depending on timing and controller state, the Deployment may show `Available=False` or the rollout may fail to meet its progress deadline. Observe actual conditions and Events rather than assuming every cluster displays the exact same sequence of states.

## 15. Analyze the experiment results

After breaking the readiness path:

- The previous workflow run stays `Succeeded` because the steps of that run finished.
- The Deployment's desired state has now changed and the rollout may fail to become `Available`.
- Pods may still be `Running` yet `Ready=False`.
- The Service stops routing normal traffic to unready Pods; old Pods from the prior ReplicaSet may remain endpoints.
- Liveness can still pass, so containers do not restart.
- With `maxUnavailable: 0` and `maxSurge: 1`, a smoke test through the Service may still pass thanks to the old Pods. The new rollout remains incomplete because the new Pods are not Ready.

Key point: workflow status is not a health monitor. If the portal stores only one status field, it can display an old success while the application is degraded.

## 16. Restore readiness and verify convergence

Restore the readiness path to `/` in `demo-app.yaml`:

~~~yaml
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Apply and wait:

~~~bash
kubectl apply -f demo-app.yaml
kubectl rollout status deployment/demo-web -n idp-lab --timeout=120s
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
~~~

Re-run the smoke test from step 10. Confirm two Ready replicas and active Service endpoints. If it fails to converge, inspect the restored manifest, events, probe configs, and controller ownership.

## 17. Test a case where rollout succeeds yet the application still errors

A readiness probe is only as good as how accurately the endpoint reflects traffic readiness. If an application returns 200 on `/health/ready` while business APIs error, Kubernetes can still mark the Pod Ready.

A complete workflow should have verification layers:

1. **Kubernetes rollout:** desired replicas updated and available.
2. **Readiness:** Pods eligible to receive traffic.
3. **Service routing:** Service has endpoints and traffic reaches the right workload.
4. **HTTP smoke:** application endpoint returns expected results.
5. **Synthetic/business check:** a representative read-only operation works.
6. **Post-deploy observation:** error rate/latency stay within thresholds over an observation window.

Not every lab or release must run every layer. Select checks according to criticality and risk, but clearly document coverage and limitations.

### Simulate an application-layer failure while Pods remain Ready

After restoring the readiness path in step 16, simulate a bad business response without failing the readiness endpoint. NGINX still returns HTTP 200 on `/`, yet its content no longer matches what the smoke test expects:

~~~bash
for pod in $(kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web -o name); do
  kubectl exec -n idp-lab "$pod" -- sh -c 'printf "unexpected response\n" > /usr/share/nginx/html/index.html'
done

kubectl get deployment demo-web -n idp-lab
kubectl get pods -n idp-lab -l app.kubernetes.io/name=demo-web
kubectl get endpointslices -n idp-lab -l kubernetes.io/service-name=demo-web
~~~

The Deployment can remain `Available`, Pods remain `Ready`, and the Service keeps endpoints because the HTTP probe on `/` sees status 200. However, a synthetic check verifying expected content will fail:

~~~bash
kubectl run demo-business-check \
  --namespace idp-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --rm -i \
  --command -- \
  sh -c 'curl -fsS --max-time 5 http://demo-web.idp-lab.svc.cluster.local/ | grep -q "Welcome to nginx"'
~~~

This command is expected to return a non-zero exit code because the content was altered. This simulates a failing business/content assertion even while the HTTP server and Kubernetes readiness remain green. An independent health monitor must record the synthetic check failure and mark application health `Degraded`; the earlier workflow run remains `Succeeded`.

Restore the content by cycling the Pods in the sandbox:

~~~bash
kubectl rollout restart deployment/demo-web -n idp-lab
kubectl rollout status deployment/demo-web -n idp-lab --timeout=120s
kubectl run demo-business-check-recovered \
  --namespace idp-lab \
  --image=curlimages/curl:8.10.1 \
  --restart=Never \
  --rm -i \
  --command -- \
  sh -c 'curl -fsS --max-time 5 http://demo-web.idp-lab.svc.cluster.local/ | grep -q "Welcome to nginx"'
~~~

The subsequent check should succeed. If the NGINX image or its default page changes, adjust the assertion for the pinned image used in the lab.

## 18. Distinguish workflow failures from application failures

| Scenario | Workflow run | Deployment | Application health |
| --- | --- | --- | --- |
| Apply denied by RBAC | Failed | Unchanged | May be Healthy or Unknown |
| Worker timeout after apply | Failed/Timed out | May be Available | May be Healthy |
| Rollout lacks enough replicas | Failed at rollout gate | Progressing/Degraded | Usually Degraded |
| Rollout succeeds, dependency breaks later | Succeeded | Available | Degraded/Unavailable |
| Smoke test fails | Failed if mandatory gate | May be Available | Degraded or Unknown depending on signals |
| Health monitor detects failure post-deploy | Run stays Succeeded | May be Available | Degraded/Unavailable |
| User cancels before apply | Cancelled | Unchanged | Unchanged |
| User cancels after apply | Cancelled or PartiallyCompleted | May have changed | Needs actual observation |

Deployment status and application health can disagree. That disagreement is vital information to show operators rather than forcing it into a single green/red badge.

## 19. Design status aggregation in the IDP

The portal can show three cards:

- **Latest workflow run:** outcome of the most recent deploy, revision, actor, and timestamp.
- **Deployment status:** observed generation, rollout condition, ready/desired replicas.
- **Live application health:** healthy/degraded/unavailable/unknown with check timestamp.

If a headline status is needed, define explicit rules:

- `Unavailable` if the health monitor confirms the app cannot serve.
- `Degraded` if a critical guardrail fails.
- `Deploying` if a rollout is in progress.
- `Healthy` if health signals are fresh and within thresholds.
- `Unknown` if data is missing or past the stale threshold.

Workflow run results remain separate for traceability. Never overwrite a historical run as `Degraded` just because health changed later.

## 20. Freshness and sources of health signals

Health records should include:

- Service/environment identity.
- Signal name and source.
- Observed value/status.
- `CheckedAt`/`observedAt`.
- Freshness/expiry threshold.
- Correlation to release/version.
- Reason and evidence reference.

If a monitor stops reporting data, status must transition to `Unknown` or `Stale` per policy. Never hold `Healthy` indefinitely just because the last check passed.

## 21. GitOps integration

If the cluster uses GitOps:

1. Workflow creates or updates manifests on a branch.
2. Pull request runs schema, policy, and security checks.
3. Reviewers approve and merge.
4. GitOps controller syncs the revision.
5. Workflow waits for the controller to report synced/healthy or observes resource generation.
6. Rollout gates and smoke checks run per policy.
7. Health monitoring continues after the workflow ends.

Never let both a CI pipeline and a GitOps controller apply the same resource directly from two different configuration sources. Choose one source of truth and define clear ownership.

## 22. Integration with the self-service API

The API should return a run ID immediately upon receiving a request:

~~~json
{
  "requestId": "req-781",
  "workflowRunId": "run-1042",
  "state": "QUEUED",
  "statusUrl": "/platform-runs/run-1042",
  "serviceHealthUrl": "/services/demo-web/environments/idp-lab/health"
}
~~~

Endpoints can be separated:

- `GET /platform-runs/{runId}`: workflow state and step timeline.
- `GET /deployments/{serviceId}/{environment}`: rollout/desired state.
- `GET /services/{serviceId}/environments/{environment}/health`: health signals.
- `GET /releases/{releaseId}`: revision, artifact, approvals, and deployment references.

Authorize by service/team/environment; never let status endpoints leak sensitive information from logs or secrets.

## 23. Record deployment and health events

An event should contain correlation fields:

- `serviceId` and `environmentId`.
- `workflowRunId` and `releaseId`.
- `gitRevision`/`imageDigest`.
- Deployment generation.
- Stage, attempt, and outcome.
- Health signal source and timestamp.

Example health event:

~~~json
{
  "eventType": "application.health.changed",
  "serviceId": "demo-web",
  "environmentId": "idp-lab",
  "releaseId": "release-1042",
  "workflowRunId": "run-1042",
  "health": "DEGRADED",
  "reason": "readiness-probe-failing",
  "readyReplicas": 0,
  "desiredReplicas": 2,
  "observedAt": "2026-12-01T10:12:00Z",
  "source": "kubernetes-observer"
}
~~~

This event does not change the workflow run result. It updates the health view and creates a timeline event linkable to the deployed release.

## 24. Rollback and remediation

If a health gate fails post-deployment:

1. Halt promotion to the next environment.
2. Gather workflow, rollout, probe, and synthetic evidence.
3. Determine whether the fault lies in app, configuration, dependency, or platform.
4. Choose rollback or forward-fix based on migrations/reversibility.
5. Execute via the source-of-truth/GitOps workflow.
6. Wait for rollout and re-run health checks.
7. Monitor error rate/latency during the observation window.
8. Record results and link incident/change records.

Rollback is not always safe, especially after database schema migrations or incompatible data format changes. Define the rollback strategy before releasing.

## 25. Timeouts and observation windows

Timeouts should be separated:

- API request timeout: time waiting for the API to accept the request.
- Queue deadline: point at which the job is no longer useful.
- Workflow timeout: total execution time limit.
- Rollout timeout: time waiting on the deployment controller.
- Smoke timeout: limit per synthetic request.
- Health observation window: post-rollout monitoring duration.

If a workflow times out before knowing resource state, do not assume the deploy never happened. Query observed state and reconcile before retrying to avoid duplicate changes.

## 26. Security and permissions in deployment workflows

Execution identities need:

- Permission to apply only to the right namespace/resource types.
- No `cluster-admin` unless strictly necessary.
- Permission to read status/events sufficient for health gates.
- Permission to update GitOps sources scoped to the repository if the workflow uses Git.
- Short-lived credentials and audits.
- Separation of deploy permission from approval permission.

Smoke tests should use read-only operations and test data. Never pass tokens/secrets in command-line arguments or log outputs.

## 27. Common lab errors and diagnosis

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Pod Pending | Lack of capacity, quota, or scheduling constraints | describe pod, events, node capacity |
| ImagePullBackOff | Registry/image tag/authentication | pod events, image reference |
| CrashLoopBackOff | Process error or overly strict liveness probe | logs, describe pod, probe config |
| Pod Running but NotReady | Readiness endpoint failing | describe pod, probe events |
| Rollout timeout | Replicas not available or progress deadline | deployment conditions, pods, events |
| Service has no endpoints | Wrong selector or Pods not Ready | service selector, labels, EndpointSlices |
| Smoke test timeout | DNS/network/endpoints/app issue | debug pod, service, endpoints, logs |
| Workflow Failed but app healthy | Runner timeout/RBAC/reporting failure after apply | run timeline, cluster observed state |
| Workflow Succeeded but app degraded | Health changed after run or gate too shallow | live health signals, synthetic checks |

## 28. Extension exercises

Pick at least two:

1. Replace NGINX with a sample service having separate `/health/live` and `/health/ready`.
2. Create a startup probe with a long startup time and observe liveness behavior.
3. Intentionally fail readiness while keeping liveness passing; prove the container is not restarted.
4. Induce a liveness failure in the sandbox and observe the restart count.
5. Change the image to a non-existent tag to observe `ImagePullBackOff` and workflow failure.
6. Simulate a workflow runner timeout after apply; verify the workload can still be `Available`.
7. Add a synthetic check verifying a JSON response or version endpoint.
8. Make health records go stale when the monitor stops updating and display `Unknown`.
9. Add a release gate to block promotion when health state is `Degraded`.
10. Build a dashboard separating workflow run, rollout, and application health.

## 29. Completion criteria

The lab is considered complete when:

- [ ] Sandbox namespace created and verified.
- [ ] Deployment has two replicas and Service has the matching selector.
- [ ] Startup, readiness, and liveness probes are configured.
- [ ] Initial rollout reaches `Available`.
- [ ] HTTP smoke test succeeds.
- [ ] Workflow includes apply, rollout wait, and smoke test steps.
- [ ] Bad readiness path makes Pods NotReady while liveness keeps passing.
- [ ] You can explain why the previous workflow run remains `Succeeded`.
- [ ] Readiness path restored and endpoints verified back.
- [ ] Status model separates workflow, deployment, and application health.
- [ ] Sandbox resources cleaned up after the lab.

## 30. Cleanup

After collecting evidence:

~~~bash
kubectl delete namespace idp-lab
~~~

Delete only the lab namespace you created. If the namespace holds other resources or is shared, delete only the lab-owned resources after verifying ownership.

## 31. Deliverables and results report

Save your evidence in your lab system/report:

- Manifests used.
- First rollout output.
- Pod/Deployment/EndpointSlice status while healthy.
- Workflow timeline or run ID.
- Evidence of readiness failure and passing liveness.
- Evidence of workflow success coexisting with degraded application health.
- Output after recovery.
- A paragraph explaining status aggregation and freshness.
- Discovered issues and resolutions.

Do not commit kubeconfigs, tokens, secrets, or production data into reports.

## 32. Key takeaways

- **Workflow run state, deployment rollout state, and application health are three different states.**
- **Workflow `Succeeded` only proves that run's steps completed per contract**, not that the app stays healthy forever after.
- **Deployment `Available` does not replace business-level synthetic checks.**
- **Readiness controls traffic eligibility; liveness decides when containers restart; startup protects slow-starting applications.**
- **Pod `Running` does not mean Pod `Ready`.** Normal Service endpoints include only traffic-eligible Pods.
- **Health is a dynamic signal with freshness and a source.** When monitors go stale, display `Unknown` instead of holding `Healthy` indefinitely.
- **Workflow failure does not prove deployment did not occur.** Query observed state before retrying or rolling back.
- **GitOps needs one source of truth and a clear ownership model.** Workflows update the desired revision and wait for controllers to reconcile.
- **IDPs should separately display latest workflow run, deployment status, and live application health**, along with timestamps, release revisions, and evidence.
- **Monitor health post-rollout and have a remediation plan.** Rollbacks must account for database migrations and side effects.

**Self-review question:** A deployment workflow reports `Succeeded`, the Kubernetes Deployment has all replicas `Available`, yet synthetic API checks begin returning errors; on another occasion, the workflow times out after apply while the application serves normally. Design the **workflow state model, rollout gates, startup/readiness/liveness probes, application health signals, freshness, status aggregation, timeout/retry behavior, and rollback/remediation**. How do you ensure developers see both the accurate status of the deploy run and the current health of the application?
