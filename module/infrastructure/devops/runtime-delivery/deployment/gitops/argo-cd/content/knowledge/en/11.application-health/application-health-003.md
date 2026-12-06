# Distinguishing Successful Sync from Ready-to-Serve Applications

A deployment achieves its goal only when the released version can serve requests properly. Argo CD sync and health provide important signals along that path, but they do not automatically prove that the full chain of DNS, TLS, routing, data, authorization, and user business logic is working.

This lesson belongs to the **Application Health** chapter of module **DEVOPS_ARGO_CD**, focusing on accurately reading deployment outcomes and defining readiness-to-serve criteria. You will distinguish operation, sync status, resource health, and real-path verification tests so you do not close a release solely on a successful deployment notice.

## 1. Four distinct questions after a deployment

| Layer | Question | Common evidence |
|---|---|---|
| Operation | How did the sync operation execute and finish? | Operation phase, message, per-resource/hook results |
| Sync status | Do desired and live manifests match within comparison scope? | `Synced`, `OutOfSync`, revision, and diff |
| Resource health | Does the resource meet health criteria understood by the system? | `Healthy`, `Progressing`, `Degraded`, resource conditions |
| Ready to serve | Can users/consumers complete the required flows? | Real requests, response body, version, errors, latency, and business criteria |

Each signal answers its own layer's question well. It does not replace all the remaining layers.

For instance, the API server accepting a Deployment indicates configuration was admitted. The Deployment may still wait for Pod creation, image pull, readiness passing, and controller rollout completion. Afterward, external requests can still fail due to a wrong Service selector or routing rule.

## 2. Reading a successful operation accurately

A sync operation includes steps defined by the configured deployment mechanism, potentially involving phases, waves, health, and hooks. You should not describe every sync as simply submitting YAML and finishing immediately.

Distinguish items often lumped together as "sync succeeded":

- A sync request was sent or accepted, especially with asynchronous invocation.
- A resource line item was applied successfully.
- The entire operation ended with phase `Succeeded`.
- Current sync status is `Synced`.

These four facts are related but not synonymous. One resource may already be applied while the operation still waits on subsequent resources or steps.

Even when the entire operation reaches `Succeeded`, that remains the result of checks scoped into the operation. An external dependency outside the cluster or a business flow not tested by health checks/hooks is not proven by that phase alone.

If an operation succeeded earlier and the workload later loses serving capacity, historical success does not become continuous monitoring. You must inspect current state and evidence timestamps.

## 3. Synced reflects configuration, not business functionality

`Synced` indicates live state matches desired state under the active comparison rules. Configuration can match completely while still declaring a broken image, wrong port, or a Service selecting the wrong Pods.

Illustrative situations:

| Live configuration vs Git | Possible operational state |
|---|---|
| Wrong image identical to Git | Pod cannot pull image |
| Wrong readiness path identical to Git | Container runs but Pod is not Ready |
| Wrong Service selector identical to Git | No matching backend for requests |
| Wrong database URL identical to Git | Application runs but transactions fail |
| Missing readiness probe on slow-starting app | Pod may be considered ready before app can actually serve |

Conversely, `OutOfSync` does not prove the service is down. Live state may be running a stable older release while desired state has already picked a new version.

Thus, sync status detects configuration state; concluding serving capability requires different data.

## 4. Health is an important signal with defined scope

Argo CD provides health assessments for many Kubernetes resource kinds. For workloads like Deployment, evaluation relies on status provided by the resource's controller and matching criteria. For Custom Resources, you need health checks that understand the controller's status contract. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Statuses should be read by cause:

| Health | Operational interpretation |
|---|---|
| `Healthy` | Meets the health criteria Argo CD uses for the resource |
| `Progressing` | Not yet converged or still waiting on conditions |
| `Degraded` | Has an error condition or fails matching criteria |
| `Missing` | Expected resource is not yet present per observation |
| `Unknown` | Insufficient basis or logic to evaluate reliably |
| `Suspended` | Resource is paused according to its kind's mechanism |

Application health is derived from directly managed resources per source configuration and active rules. Do not assume it always deeply inspects every child resource or every application dependency. If an operator does not bubble child resource errors into the Custom Resource status, the CR's health check may miss those errors.

`Healthy` is a valuable result within health check scope, not an automated test of every user endpoint.

## 5. Pod Running does not guarantee Ready

Kubernetes distinguishes a running container from a Pod's ability to receive traffic.

- **Readiness probe** checks request-handling capability per app criteria; failure makes the Pod unready.
- **Liveness probe** detects conditions requiring container restart.
- **Startup probe** gives slow-starting apps time to initialize before other probes take over.

Do not treat liveness and readiness as two names for the same goal. For example, a transient dependency failure may mean the app should stop receiving traffic, whereas restarting continuously is not necessarily the right action. [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

An example HTTP readiness probe:

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
```

The example assumes the app serves `/readyz` on a port named `http`. Copying this probe into an app without that endpoint yields valid YAML configuration that violates the serving contract.

### Probes must measure the right capability

An endpoint returning `200` as soon as the process opens a port may ignore that the app is still loading data. Conversely, a probe requiring an optional dependency to always be perfect can pull every backend out of rotation when degraded operation would still be valid.

The application team must define what ready means for that service. Probes also need appropriate timeouts and overhead limits so they do not become a source of load.

## 6. After Deployment converges, still check the traffic path

A request typically traverses multiple layers:

```mermaid
flowchart LR
    U[Client] --> D[DNS and TLS]
    D --> I[Ingress or Gateway]
    I --> S[Service]
    S --> E[EndpointSlice and backend]
    E --> P[Ready Pod]
    P --> A[Application logic]
    A --> B[Database or dependent service]
```

An app can pass workload health while requests fail at another layer. Examples:

| Layer | Failures to distinguish |
|---|---|
| DNS/TLS | Unresolved name, wrong certificate or host |
| Ingress/Gateway | Wrong route, host, path, or backend reference |
| Service | Wrong selector, port, or targetPort |
| Backend | No ready endpoints or Pod ineligible for traffic |
| Application | HTTP responds, but payload, auth, or request handling fails |
| Dependency | Database, queue, or external service incompatible with new release |

A Kubernetes Service uses selector configuration and backends represented via EndpointSlices in the standard model. A Service merely existing does not prove it selects the right serving Pods. [Service](https://kubernetes.io/docs/concepts/services-networking/service/), [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

If a Service uses `publishNotReadyAddresses` or manages backends differently, read that exact configuration; do not apply a simple readiness assumption across all Services.

## 7. Status combinations you may encounter

| Operation or sync | Health | Illustrative scenario | Next action |
|---|---|---|---|
| Resource applied, operation running | `Progressing` | Workload waiting on rollout | Read conditions and progress instead of re-syncing repeatedly |
| `Synced` | `Progressing` | Manifest matches, Pod not Ready | Check probes, scheduling, image, and dependencies |
| `Synced` | `Degraded` | Git declares a broken app version | Investigate runtime, fix source, or recover |
| `OutOfSync` | `Healthy` | Old live version stable, desired has new release | Review changes and deploy per plan |
| Earlier operation `Succeeded` | Current health bad | Failure occurred post-deployment | Check timestamps and current monitoring data |
| `Synced` and `Healthy` | Requests failing | Routing/selector/logic outside check scope | Inspect serving path and run smoke tests |

These combinations are prompts for investigation, not guarantees that every version or custom health check emits identical labels. Read conditions, messages, and specific objects before concluding.

## 8. Building readiness criteria for a release

Consider splitting into parallel verifiable criteria:

1. **Right version:** The Application received the target revision/artifact set; test requests actually hit that version.
2. **Right configuration:** No unexpected diff remains within managed scope.
3. **Workload converged:** Replicas and controller status meet that workload kind's targets.
4. **Serving path works:** Requests through real entry points return expected codes and content.
5. **Key functionality passes:** Critical business flows or safe read operations are verified.
6. **Acceptable operational signals:** Errors, latency, restarts, and resource usage stay within bounds during the observation window.

Not every service exposes an HTTP endpoint. For a queue consumer, evidence might be receiving and processing an identified test message; for batch, completion status and valid output data. Criteria must fit the app's role.

Document test limitations clearly. A request to `/healthz` does not prove payment transactions succeed; a read-only smoke test does not replace evaluating write migrations.

## 9. Using the CLI to wait on explicit states

An illustrative verification sequence after deployment approval:

```bash
argocd app sync payments-staging
argocd app wait payments-staging --sync --health --operation --timeout 300
```

`app wait` lets you wait for chosen conditions within a time limit. On timeout, inspect the waiting resource and error condition instead of simply raising the timeout until the pipeline passes. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

A wait command achieving `Synced` and `Healthy` still has not checked real entry points. It should serve as a gate before smoke tests or appropriate application validation.

### Tying results to the exact revision

If multiple releases occur back-to-back, the Application's healthy state may belong to a different revision than the one your pipeline is waiting for. Record source revisions before/after, coordinate deployments, and verify the version on the app side where possible.

With multiple sources, record both chart version and values revision. "Waited until Application became healthy" without specific references is insufficient proof that the intended release was verified.

### Do not infer meaning from a single exit code

A sync command's outcome depends on execution mode, async options, and operation steps. Read the contract of the command/pipeline in use. A message saying an operation started or a resource was applied does not equal passing every defined serving gate.

## 10. Smoke tests and PostSync hooks

A simple test from a location with real access:

```bash
curl --fail --show-error --max-time 10 https://payments.example.com/readyz
curl --fail --show-error --max-time 10 https://payments.example.com/version
```

The URL is illustrative and endpoints must actually be provided by the application. Beyond HTTP status codes, verify expected body/version and proper behavior. An error page returned with `200` by a proxy can fool checks that only inspect status codes.

### Choosing where to run tests

| Test location | What it proves well | What it does not fully prove |
|---|---|---|
| Inside container | Process and internal endpoint | Service, ingress, and user path |
| From another Pod in cluster | Internal DNS and Service along test path | Public DNS, TLS, and external routes |
| From real consumer environment | That consumer's access path | All network zones or other tenants |
| Via appropriate public endpoint | DNS/TLS/routing and public response | Every internal app function |

A PostSync hook can run smoke tests after Argo CD sync and health criteria are met. If the hook fails, the operation is marked failed. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Abbreviated Job example using an organization testing tool:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: payments-smoke
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: smoke
          image: registry.example.com/testing/http-smoke:1.0.0
          args:
            - --url=https://payments.example.com/version
            - --expect-release=2026.11.0
```

The image, args, and endpoint represent an illustrative contract, not a command available in every image. In real deployments, use vetted artifacts and appropriate credential mechanisms if tests require authentication.

Hooks do not replace continuous monitoring. Design them for safe reruns, timeouts, and log retention. Also avoid dependency cycles: if a check or initialization step is required for the workload to become Healthy, placing it in PostSync can prevent it from ever running. Selective sync can also skip hooks, so processes must not assume all sync modes execute the same tests.

## 11. Lab: manifests match but readiness fails

This lab uses a simple HTTP server in its own namespace. Practice only on environments you manage, replace the repository URL, and choose permitted images.

### Manifests in Git

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: serving-lab
  namespace: gitops-serving-lab
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: serving-lab
  template:
    metadata:
      labels:
        app: serving-lab
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /definitely-missing-readiness-path
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: serving-lab
  namespace: gitops-serving-lab
spec:
  selector:
    app: serving-lab
  ports:
    - port: 80
      targetPort: http
```

The image uses an illustrative tag for the lab, not a recommendation to release to production with mutable tags. In environments requiring strict reproducibility, pin fixed artifacts per team policy.

With default nginx configuration, the intentionally non-existent path causes the HTTP probe to fail. If your environment's image uses a different config, pick a test path guaranteed not to return a successful readiness response.

Illustrative Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: serving-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/serving-readiness
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-serving-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Prepare the proper Git directory, permissions, and project. After starting sync, observe from the UI or another inspection window if the operation is waiting:

```bash
argocd app get serving-lab --refresh
kubectl get deployment serving-lab -n gitops-serving-lab
kubectl get pods -n gitops-serving-lab -l app=serving-lab
kubectl describe pods -n gitops-serving-lab -l app=serving-lab
```

Points to record:

- The Deployment manifest was saved per Git configuration.
- The Pod may be in phase Running yet not Ready.
- Probe events show readiness requests failing.
- Health may show Progressing and then transition per workload progress/failure conditions.
- Do not infer from applied resources that the entire operation surely Succeeded; the operation may still be waiting on health.

Fix the path in Git back to `/` for the default HTTP server, review the diff, then sync. Observe the rollout and health converge. [Deployment progress and rollout](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 12. Follow-up lab: workload healthy but Service fails to serve properly

Once the lab workload is Ready, change the **Service** selector in Git to a value absent from the Pods:

```diff
 spec:
   selector:
-    app: serving-lab
+    app: serving-lab-wrong-target
```

Do not modify the Deployment selector in this test. Sync the lab change, then inspect:

```bash
argocd app get serving-lab --refresh
kubectl get pods -n gitops-serving-lab --show-labels
kubectl get service serving-lab -n gitops-serving-lab -o yaml
kubectl get endpointslices -n gitops-serving-lab -l kubernetes.io/service-name=serving-lab -o yaml
```

The Deployment can remain healthy and the Service manifest still matches Git. For a standard ClusterIP Service, do not assume Service health automatically tests HTTP requests to backends. Inspecting the EndpointSlice shows whether matching backends are selected, then test the Service from an authorized lab client.

If you use `kubectl port-forward deployment/serving-lab ...`, you are connecting directly to a Pod via the workload, which does not prove the Service selector is correct. A test that bypasses the broken layer can create a false conclusion that the service is ready.

Restore the Service selector in Git, review, and sync. Then re-check backends and requests through the Service; if the app uses an ingress, check the real lab entry point next.

The two lab runs isolate two gaps: applied configuration does not guarantee Ready Pods; Ready workloads do not guarantee a working serving path.

## 13. Diagnosing by layer instead of re-syncing repeatedly

| Symptom | Evidence to collect first |
|---|---|
| Synced but Pod Pending | Scheduling events, quota, resources, and volumes |
| Container Running but Pod not Ready | Probes, startup logs, and dependency state |
| ImagePullBackOff | Image reference, registry access, and Pod events |
| Workload Healthy but Service fails | Selector, port/targetPort, and EndpointSlice |
| Internal Service passes but external URL fails | DNS, TLS, ingress/gateway, and path policies |
| Endpoint returns 200 but functionality fails | Response body, auth, version, and business flow |
| PostSync does not run | Health prerequisites, operation phase, and sync mode |
| Wait timeout | Waiting resources, conditions, and progress; do not assume a longer timeout is needed |
| Child resources failing while App Healthy | Parent resource's health contract and the status it exposes |

Re-syncing the same configuration will not fix a bad readiness path in Git, wrong routes, or code bugs. The right action is identifying the broken layer and updating the authoritative source or resolving dependencies per runbook.

## 14. Conditions to close a release

A concise release record should clearly state:

- Deployed revision and artifact set.
- Current operation and sync status.
- Health of key resources and check timestamp.
- Access path, body/version, and tested functionality.
- Observation window along with relevant error/latency signals.
- Unverified limitations and required actions if criteria fail.

Not every application needs the exact same number of tests, but every criterion must tie to a meaningful serving capability. Argo CD helps ensure the cluster moves toward declared configuration and provides health per a known contract; the application team must add evidence that the configuration serves the right version and meets consumer needs.
