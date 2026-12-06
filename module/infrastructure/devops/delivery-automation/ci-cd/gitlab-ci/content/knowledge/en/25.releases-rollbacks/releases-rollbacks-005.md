# Rolling, Blue-Green, or Canary Deployments with Target Tools

When releasing a new version, the team needs to control how that version enters the environment serving users. There are three common strategies: **rolling update** replaces instances in batches, **blue-green** prepares a new environment and switches traffic over, and **canary** routes a portion of traffic to the new version before expanding. Each strategy has different requirements for infrastructure, deployment duration, observability, and rollback mechanisms.

In GitLab CI/CD, the pipeline is typically responsible for selecting the built artifact, invoking the deployment tool, waiting for the rollout, checking health, and halting or rolling back when criteria are not met. Target tools such as Kubernetes/`kubectl`, Helm, Ingress controllers, service meshes, or Argo Rollouts directly control workloads and traffic. This boundary must be designed clearly so the pipeline can control the release without assuming that a successful deploy command means the application is healthy.

## 1. Choosing a Deployment Strategy Based on Risk and Infrastructure

| Strategy | How Versions Are Replaced | Advantages | Key Costs/Risks |
|---|---|---|---|
| Rolling update | Replaces old instances with new ones in batches. | No need to maintain two full environments; fits multi-replica deployments. | Two versions coexist temporarily; capacity and data compatibility must be planned ahead. |
| Blue-green | Stands up a parallel new environment, verifies it, then switches traffic from old to new. | Fast traffic switch and a clear return path while the old environment remains intact. | Requires resources for two environments; shared data and side effects must be compatible. |
| Canary | Shifts a small percentage of traffic to the new version, evaluates it, then increases gradually. | Limits initial blast radius and validates against real traffic. | Requires weighted routing, reliable metrics, and a promote/abort workflow. |

No single strategy is always best. Rolling fits workloads with multiple replicas where versions are compatible with each other. Blue-green is useful when traffic must switch quickly and running two environments is feasible. Canary works well when evaluating a new version under real traffic in incremental steps.

```mermaid
flowchart TD
    A["Build and test immutable artifact"] --> B{"Choose deploy strategy"}
    B --> C["Rolling: replace replicas in batches"]
    B --> D["Blue-green: stand up green in parallel"]
    B --> E["Canary: send partial traffic"]
    C --> F["Wait for readiness and rollout status"]
    D --> G["Verify green then switch traffic"]
    E --> H["Evaluate metrics then increase weight"]
    F --> I{"Health passed?"}
    G --> I
    H --> I
    I -->|"Yes"| J["Complete release and record version"]
    I -->|"No"| K["Halt rollout / revert traffic / rollback"]
```

## 2. Common Preparation Before Deployment

All three strategies require a precisely identifiable release input. The pipeline should build and test the artifact once, then use that same artifact across staging and production.

For containers, prefer image references by digest:

```text
registry.example.com/team/service@sha256:<image-digest>
```

Tags like `latest` or `v2.3.0` help humans recognize releases, but can be updated. The digest pins the exact image content that the job tested. For packages, use immutable versions and store corresponding checksums.

Before deploying, determine:

- Image/package version and digest/checksum.
- Target cluster, namespace, release name, or environment.
- Replica count, resource requests/limits, and spare capacity.
- Readiness, startup, and liveness probes tailored to the application.
- Health endpoints, smoke tests, and metric thresholds used for evaluation.
- Database migration policy and compatibility between old and new versions.
- Authorized deployers, protected environments, and required credentials.
- Wait timeouts and actions to take when a rollout fails.

Do not pass secrets inside images, artifacts, or logs. Deploy credentials should be protected CI/CD variables, external secrets, or workload identities scoped to the target namespace/environment.

## 3. Rolling Update: Replacing Instances in Batches

A rolling update updates a workload incrementally. During deployment, some replicas run the old version while the rest run the new version. Once new replicas pass readiness checks, the orchestrator continues replacing the remaining replicas.

### Kubernetes Deployment

A Kubernetes Deployment supports the `RollingUpdate` strategy. Two key parameters:

- `maxSurge`: maximum number of extra Pods that can be created above the desired replica count during an update. Can be specified as an integer or percentage.
- `maxUnavailable`: maximum number of Pods allowed to be unavailable during an update. Can be specified as an integer or percentage.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: production
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<image-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

`maxSurge: 2` allows creating up to two extra Pods during the update; `maxUnavailable: 1` allows at most one Pod to be unavailable per rollout rules. This is an example configuration and must be tuned for cluster capacity, startup time, and application load tolerance.

The readiness probe determines whether a Pod is considered ready to receive traffic. The liveness probe detects containers that need to be restarted. Do not configure overly sensitive liveness probes that check flaky external dependencies, as this can cause Kubernetes to restart containers repeatedly and worsen an outage.

### Deploying with kubectl

If the pipeline updates the image of an existing Deployment:

```bash
kubectl -n production set image deployment/api \
  api="${IMAGE_REF}"

kubectl -n production rollout status deployment/api \
  --timeout=5m
```

`IMAGE_REF` must be an image that has already been published and tested. `rollout status` waits for the Deployment to finish according to Kubernetes state; a timeout does not automatically prove a rollback is needed, as the pipeline must inspect status and decide the next step.

Manifests can also be managed in the repository and applied:

```bash
kubectl apply -f k8s/production/deployment.yaml
kubectl -n production rollout status deployment/api --timeout=5m
```

Manifests must be rendered or updated with the image digest before applying. Do not commit placeholder digests or allow the pipeline to accidentally use mutable tags in production manifests.

### Deploying with Helm

Helm can upgrade a release and wait for Kubernetes resources to become ready:

```bash
helm upgrade --install api ./charts/api \
  --namespace production \
  --create-namespace \
  --set-string image.repository="${IMAGE_REPOSITORY}" \
  --set-string image.digest="${IMAGE_DIGEST}" \
  --wait \
  --timeout 5m \
  --atomic
```

The example assumes the chart supports `image.digest` and templates the image reference in `repository@digest` form. If the chart only supports `image.tag`, update the chart according to project conventions. `--wait` tells Helm to wait until resources reach a ready state; `--atomic` tells Helm to automatically roll back the release if the upgrade fails under Helm-managed conditions and implies wait. It does not roll back database migrations, sent messages, or side effects outside Helm.

### When Is Rolling Appropriate?

- The application runs multiple replicas and can serve traffic while some replicas are being replaced.
- Old and new versions can coexist for a period of time.
- The load balancer sends traffic only to Pods that pass readiness checks.
- The cluster has capacity for `maxSurge` without exceeding resource limits.

Rolling updates can cause disruption if there is only one replica, startup is slow, readiness probes are misconfigured, or versions are incompatible when accessing shared data concurrently. Check capacity and compatibility before choosing this strategy.

## 4. Blue-Green: Preparing a New Environment and Switching Traffic

Blue-green maintains two environments/versions:

- **Blue** is the environment currently receiving traffic.
- **Green** is the new environment stood up in parallel and verified before receiving traffic.

The workflow typically consists of:

1. Identify that blue is serving and record its current image/version.
2. Deploy the new release to green without altering production traffic.
3. Wait for readiness and run smoke/integration tests directly against green.
4. Verify metrics, dependencies, and load-handling capacity.
5. Switch the route/load balancer/service selector from blue to green.
6. Monitor after switching; if errors occur, switch the route back to blue.
7. Delete blue only after a stabilization period when rollback is no longer needed.

### Kubernetes Topology Example

Two Deployments with distinct labels:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-blue
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: api
      track: blue
  template:
    metadata:
      labels:
        app: api
        track: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<blue-digest>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: api
      track: green
  template:
    metadata:
      labels:
        app: api
        track: green
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<green-digest>
---
apiVersion: v1
kind: Service
metadata:
  name: api
  namespace: production
spec:
  selector:
    app: api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

The `api` Service initially selects Pods with `track: blue`. Once green is ready, the pipeline or deployment tool updates the selector to `track: green`. This switch can be performed via Git-managed manifests or a controlled command/script.

```bash
kubectl -n production patch service api \
  --type merge \
  -p '{"spec":{"selector":{"app":"api","track":"green"}}}'
```

The command above is an example for a Service with only these two selectors. If the Service has additional required selectors, preserve those keys in the patch. With Ingress, Gateway API, or a service mesh, traffic shifting can be performed by route/weight instead of Service selectors.

### Verifying Green Before Switching Traffic

Do not check only whether Pods are in the Running state. Confirm:

- Readiness probes succeed and EndpointSlice contains green endpoints.
- Smoke tests via an internal address or preview route hit only green.
- Database, cache, queue, and dependent service connections work.
- Metrics such as error rate, latency, and saturation stay within thresholds.
- Background workers do not unexpectedly double-process the same message.

After switching traffic, keep blue running long enough to switch routes back if needed. If blue and green share a database, ensure schema and data remain compatible with both versions during the transition window.

### Advantages and Limitations

Blue-green enables rapid traffic switching, and rollback is typically switching the route back to blue. On the other hand, the green environment requires extra resources, and running both versions concurrently can cause conflicts if both run scheduled jobs, consumers, or migrations. Clearly define which components are allowed to be active at any given time.

## 5. Canary: Increasing Traffic in Increments

Canary begins by sending a small portion of traffic to the new version while keeping the rest on the stable version. The team monitors canary behavior and increases the percentage if metrics meet requirements.

An illustrative progression:

```text
5% -> 10% -> 25% -> 50% -> 100%
```

Percentages and observation durations must be based on traffic volume, risk level, and statistical significance. A low-traffic service may not generate enough samples to draw conclusions at 5% in a few minutes. For high-risk operations, use longer observation windows or supplemental synthetic traffic.

### Canary Routing

Canary requires a mechanism to split traffic to the new version. Depending on infrastructure, this may be:

- An Ingress controller supporting weight annotations.
- Gateway API or a load balancer with weighted backends.
- A service mesh such as Istio/Linkerd with appropriate routing policies.
- Argo Rollouts integrated with traffic routing.
- Old/new replica ratios, if exact weighted routing is unavailable.

Increasing only the number of canary replicas does not necessarily produce the exact traffic split. For instance, 1 canary Pod and 9 stable Pods do not guarantee exactly 10% of requests if load balancers, connection reuse, or request distribution are uneven. When controlled percentages are needed, use weighted traffic routing.

### Argo Rollouts Canary

Argo Rollouts is a Kubernetes controller supporting progressive delivery. The pipeline applies a Rollout object; the controller manages replicas and executes canary steps. Condensed example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: api
  namespace: production
spec:
  replicas: 10
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/api@sha256:<image-digest>
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
  strategy:
    canary:
      steps:
        - setWeight: 10
        - pause:
            duration: 5m
        - setWeight: 25
        - pause:
            duration: 10m
        - setWeight: 50
        - pause: {}
        - setWeight: 100
```

The example uses replica-based canary if no traffic router is configured. To control request percentages accurately, configure `trafficRouting` for the corresponding provider and declare the Service/Ingress or routing resource per Argo Rollouts documentation. With traffic routing configured, `setWeight` instructs the controller to adjust the route; without it, the ratio is approximated by replica count.

The pipeline can observe the rollout:

```bash
kubectl argo rollouts get rollout api -n production --watch
```

If the rollout is configured to pause for manual approval, operators can promote or abort using the CLI plugin:

```bash
kubectl argo rollouts promote api -n production
kubectl argo rollouts abort api -n production
```

The `promote` command advances a paused rollout; `abort` tells the controller to halt the canary rollout and revert to the stable ReplicaSet as supported by the controller. Inspect rollout status and traffic routes after these actions.

### Evaluating Canary with Metrics

Do not promote simply because Pods are Ready. Monitor indicators that reflect user-facing quality:

- HTTP 5xx or business error rates.
- p95/p99 latency and timeouts.
- Request success rate by endpoint/tenant.
- CPU, memory, restart count, and saturation.
- Queue lag, consumer errors, and message processing duration.
- Business metrics such as failed payments or incomplete orders.

Establish a baseline from the stable version and acceptance thresholds before deploying. Compare canary against stable over the same time window and traffic segment where possible. If canary errors exceed thresholds, stop increasing traffic, route traffic back to stable, and investigate.

## 6. Orchestrating the Three Strategies from GitLab CI/CD

A GitLab pipeline can be structured into jobs:

1. `validate_release`: verify image digest, manifests, and environment inputs.
2. `deploy`: invoke Helm/`kubectl`/Argo Rollouts to update the workload.
3. `wait_rollout`: wait for the controller to complete or reach an expected pause state.
4. `smoke_test`: call health endpoints or run tests through the new version's route.
5. `promote`: switch traffic or increase canary weight; can be a manual job.
6. `rollback`: invoke a defined recovery command if rollout/metrics fail.

Example rolling update pipeline using Helm:

```yaml
stages:
  - deploy
  - verify

deploy_production:
  stage: deploy
  image: alpine/helm:3.16.3
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - >-
      helm upgrade --install api ./charts/api
      --namespace production
      --set-string image.repository="$IMAGE_REPOSITORY"
      --set-string image.digest="$IMAGE_DIGEST"
      --wait --timeout 5m --atomic

verify_production:
  stage: verify
  image: curlimages/curl:8.10.1
  needs:
    - deploy_production
  environment:
    name: production
  script:
    - curl --fail --retry 10 --retry-delay 3 https://api.example.com/ready
```

The example assumes the runner is securely supplied with kubeconfig/Helm credentials and the chart accepts `image.repository` and `image.digest`. Verify chart syntax, namespace permissions, and credential storage before use. The manual deploy is a blocking step because of `allow_failure: false`; `resource_group` serializes production jobs sharing the same resource group name.

With blue-green or canary, the deploy job can apply the new workload first, followed by separate verify and switch/promote jobs. Separating steps creates pause points to inspect metrics and approve before increasing traffic.

## 7. GitLab CI Example for Canary with Manual Promotion

The following example uses Argo Rollouts. The first job applies the manifest containing canary steps; the observation job waits for state; the promote job runs only when confirmed by an authorized operator.

```yaml
stages:
  - deploy
  - observe
  - promote

deploy_canary:
  stage: deploy
  image: registry.example.com/ci/kubectl-argo-rollouts:1.30-1.8.2
  environment:
    name: production
  resource_group: production
  script:
    - kubectl apply -f k8s/production/api-rollout.yaml
    - kubectl argo rollouts get rollout api -n production
  
observe_canary:
  stage: observe
  image: registry.example.com/ci/kubectl-argo-rollouts:1.30-1.8.2
  needs:
    - deploy_canary
  script:
    - ./ci/wait-for-canary-pause.sh api production 5m
    - kubectl argo rollouts get rollout api -n production
    - ./ci/check-canary-metrics.sh production api

promote_canary:
  stage: promote
  image: registry.example.com/ci/kubectl-argo-rollouts:1.30-1.8.2
  needs:
    - observe_canary
  environment:
    name: production
  resource_group: production
  when: manual
  allow_failure: false
  script:
    - kubectl argo rollouts promote api -n production
    - kubectl argo rollouts get rollout api -n production --watch
```

This is a skeleton: the `kubectl-argo-rollouts` image is an illustrative internal image that must contain both `kubectl` and the Argo Rollouts plugin along with credentials scoped strictly to the target namespace. Pin CI images to tested versions and prefer immutable digests. `wait-for-canary-pause.sh` is a project script that polls Rollout status, confirms the rollout has reached the manual pause point after the 50% step (without stopping at the timed 5m/10m pauses), and exits non-zero if it does not reach that point within the timeout. Do not use `get --watch` in the observe job when the rollout has an indefinite manual pause, because the job will wait for the rollout to complete and the downstream promote job will never start. `check-canary-metrics.sh` must exit non-zero when thresholds are breached. You can replace the metrics script with an Argo AnalysisTemplate/AnalysisRun so the controller evaluates and aborts automatically.

If the observe job fails, the pipeline does not proceed to promote. Operators must inspect the rollout, revert traffic to stable/abort if needed, and record the root cause. Do not run promote just to turn the pipeline green.

## 8. Health Controls and Stop Conditions

Each strategy needs clear criteria to determine whether a rollout succeeded:

| Check | Rolling | Blue-Green | Canary |
|---|---|---|---|
| Readiness | Required before replacing subsequent replicas. | Required before green receives traffic. | Required for canary replicas. |
| Smoke test | After rollout or per batch if supported. | Run directly against green before switching. | Run against canary and through weighted routes. |
| Metrics | Monitor whole service during rollout. | Monitor after switching traffic to green. | Compare canary vs. stable at each weight step. |
| Stop condition | Deployment stalls, Pods fail Ready, or errors spike. | Green fails health checks or switching causes errors. | Metrics exceed thresholds or canary fails during observation window. |
| Recovery action | Roll back to previous revision/image. | Switch route back to blue. | Abort canary and route traffic back to stable. |

Set finite timeouts on every wait step. When a timeout occurs, the pipeline must clearly report which workload/release is in which state; never assume the controller rolled back automatically without verifying.

## 9. Database Migrations and Version Compatibility

Rolling, blue-green, and canary can all run multiple application versions simultaneously. Therefore, the database schema must be compatible with both old and new versions during the transition period.

The **expand-contract** pattern is usually safer than immediate destructive migrations:

1. **Expand**: add new columns/tables/indexes in a way that keeps the old version working.
2. Deploy new code capable of reading/writing the new structure while remaining compatible.
3. Backfill data in batches and verify completeness.
4. Fully cut the application over to the new structure.
5. **Contract**: drop old columns/fields only in a later release once no running version needs them.

Do not roll back a destructive migration simply by running `down` if new data has been written that cannot be safely converted back. In some cases, rolling back the application still requires keeping the backwards-compatible new schema.

With blue-green/canary, pay attention to background workers, scheduled jobs, and message consumers. If both stable and canary process the same queue, ensure idempotency, consumer groups, and message schema compatibility.

## 10. Rollback and Recovery by Strategy

Rollback must be a prepared and tested operation, not an arbitrary command improvised during a production outage.

| Strategy | Common Rollback Approach | What to Verify |
|---|---|---|
| Rolling | Revert Deployment/Helm release to previous image or revision. | Previous revision exists, image is still stored, and schema is compatible. |
| Blue-green | Switch traffic from green back to blue. | Blue is still running, healthy, and shared data was not altered incompatibly. |
| Canary | Abort rollout or set weight back to stable/0% canary. | Router actually shifted traffic; stable still has sufficient capacity. |

Example rolling back Helm to a previous revision:

```bash
helm history api -n production
helm rollback api <REVISION> -n production --wait --timeout 5m
```

Replace `<REVISION>` with a verified revision from `helm history`. Do not assume revision `-1` is always the desired version, since rollbacks themselves create new revisions.

Example rolling back a Kubernetes Deployment to a previous revision:

```bash
kubectl -n production rollout history deployment/api
kubectl -n production rollout undo deployment/api --to-revision=<REVISION>
kubectl -n production rollout status deployment/api --timeout=5m
```

When using pinned image digests, recovery can mean updating manifests/Helm values back to the previous release's digest and reapplying. This produces a clearer GitOps history than unrecorded manual changes.

After rolling back, continue monitoring error rates, latency, and business metrics. Record the release ID, old/new digests, timestamp, operator, and rollback reason.

## 11. Organizing Rollback Jobs in GitLab CI

You can create a manual rollback job that runs only from protected refs and environments:

```yaml
stages:
  - rollback

rollback_production:
  stage: rollback
  image: alpine/helm:3.16.3
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  script:
    - test -n "$ROLLBACK_REVISION"
    - >-
      helm rollback api "$ROLLBACK_REVISION"
      --namespace production
      --wait --timeout 5m
```

This rollback job snippet is standalone; when integrating into a full pipeline, add `rollback` to the `stages` list and place it after the appropriate deployment/verification stages.

The job should receive `ROLLBACK_REVISION` from a controlled source, such as verified release metadata or a protected variable with restricted edit access. Do not let untrusted callers arbitrarily specify a revision or namespace. For digest-based rollbacks, use a stored release manifest/artifact to restore the exact image reference.

## 12. Security and Deployment Access Control

Deploy jobs can modify production, so apply:

- Protected branches/tags to restrict releasable source code.
- Protected environments so only authorized groups can deploy/roll back.
- Protected/masked variables or workload identity to supply credentials.
- Trusted runners, network restrictions, and namespace-scoped Kubernetes RBAC permissions.
- `resource_group` to prevent two pipelines from updating the same environment concurrently.
- Blocking manual jobs or deployment approvals for actions requiring human confirmation.
- Audit logs and deployment history recording image digests, commits, and operators.
- Never grant production credentials to merge requests from forks or untrusted pipelines.

`resource_group` coordinates only jobs sharing the same resource group within a GitLab project; it does not hold a single lock across multiple jobs of an entire release, nor does it lock actions triggered by users or systems outside GitLab. Target systems still need concurrency/locking mechanisms if multiple independent deployment sources exist or if an entire canary/blue-green window awaiting approval must be protected.

## 13. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Rolling update hangs | New Pods fail Ready, misconfigured probes, insufficient resources, or image pull errors. | Check Pod events, logs, probes, quotas, and image digest. |
| Rolling update reduces capacity | `maxUnavailable` too large or insufficient surge/capacity. | Adjust batch size, replicas, and resource requests. |
| Green is healthy but fails after switching | Smoke tests bypassed the real route, config/secrets differ, or dependencies are incompatible. | Verify green endpoints before switching and monitor immediately after shifting traffic. |
| Blue-green rollback fails | Blue was already deleted or data/schema changed incompatibly. | Retain blue during the stabilization window and use expand-contract migrations. |
| Canary weight does not match request share | Split only by replicas without traffic routing, or connection reuse skews distribution. | Use weighted routing via ingress/gateway/service mesh/Argo provider. |
| Faulty canary still gets promoted | Missing metrics gate, wrong thresholds, or check job always exits 0. | Check metric queries, baselines, thresholds, and exit codes. |
| Helm upgrade times out | Pods not Ready, slow hooks/migrations, or unstable chart resources. | Check release status, Pod events, Helm history, and hook logs before rolling back. |
| App rolled back but errors persist | Migration or external side effects cannot be reversed. | Design backwards-compatible migrations and a separate data recovery plan. |
| Two pipelines overwrite each other | Missing concurrency control or deployments from outside GitLab. | Use the same `resource_group` and lock on the target system when needed. |

## 14. Checklist Before Choosing and Executing a Strategy

- Artifacts are pinned by immutable digest/version.
- The strategy fits replica count, capacity, routing capabilities, and acceptable downtime.
- Readiness/startup/liveness probes accurately reflect application state.
- Smoke tests and metrics gates have concrete pass/fail criteria.
- Rolling updates have appropriate `maxSurge`/`maxUnavailable` settings.
- Blue-green has green verification steps and reversible traffic switching.
- Canary has clear routing weights, observation windows, and abort thresholds.
- Database migrations are compatible with coexisting versions.
- Background workers and message consumers do not cause duplicate processing or lost messages.
- Rollbacks are tested and the exact revision/digest to restore is known.
- The pipeline includes timeouts, `resource_group`, protected environments, and least-privilege credentials.
- Release metadata stores the commit, image digest, environment, timestamp, and outcome.

## 15. Key Takeaways

Rolling updates replace instances in batches; blue-green stands up a new environment and switches traffic; canary routes a slice of traffic to the new version and scales up as metrics pass. GitLab CI/CD orchestrates invoking target tools, waiting for rollouts, checking health, enforcing approvals, and recording outcomes. Kubernetes/Helm manage workloads, while Ingress, gateways, service meshes, or Argo Rollouts can control traffic. Choose a strategy based on capacity, routing, observability, and data compatibility; always pin artifacts by digest/version, define stop conditions, and prepare a tested rollback before releasing to production.
