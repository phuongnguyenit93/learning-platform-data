# Defining Verification Criteria Using Platform State and Service Behavior

A workload can be reported by Kubernetes as `Running` while users still cannot reach the service. A Pod can be `Ready` while its Service has no matching endpoints; a Deployment can report `Available` while the API returns invalid data; and a Job can report `Complete` without producing the intended business outcome. Therefore, workload verification must evaluate both **platform state** and **service behavior** together.

Platform state indicates how far controllers have reconciled desired declarations: whether Pods are scheduled, replicas are ready, volumes are mounted, endpoints are published, or Jobs completed. Service behavior indicates whether users or dependent workloads can execute operations per contract: whether requests return accurate results, data persists durably, access controls enforce permissions, and errors are handled properly during faults.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, workloads are orchestrated via desired state, scheduling, networking, storage, identity, rollouts, and self-healing. Well-crafted verification criteria connect changes across those layers to observable platform signals and verifiable service outcomes. This lesson explains how to turn requirements into testable acceptance criteria, pick appropriate test types, and automate verification in pipelines or on clusters.

## 1. Two Dimensions to Verify

**Platform state** comprises observable conditions from Kubernetes and underlying infrastructure: objects exist, controllers observed the new generation, Pods scheduled, containers passed readiness, Services expose endpoints, PVCs bound, or Jobs completed.

**Service behavior** comprises outcomes observed by clients or dependent workloads: DNS resolves accurately, requests route cleanly, responses satisfy contracts, data persists properly, access rules enforce boundaries, and errors follow policy.

~~~mermaid
flowchart TD
    R["Change request"] --> C["Acceptance criteria"]
    C --> P["Verify platform state"]
    C --> S["Verify service behavior"]
    P --> E["Evidence and outcome"]
    S --> E
    E --> D{"All criteria pass?"}
    D -->|"Yes"| A["Allow next release stage"]
    D -->|"No"| F["Halt, diagnose, and fix"]
~~~

Both dimensions complement each other:

| Platform State | Service Behavior | Interpretation |
|---|---|---|
| Pass | Pass | Evidence confirms both workload and service satisfy requirements |
| Pass | Fail | Infrastructure looks healthy while the app, config, or dependencies have defects |
| Fail | Temporarily passing | Service may still run on old replicas or remain in an unstable transitional state |
| Fail | Fail | Change is unready or failing across multiple layers |

For example, a Deployment may show three `Available` replicas while the API endpoint returns HTTP 500. Inspecting only Deployment status misses application failures. Conversely, a successful request hitting an old Pod while a new rollout cannot schedule does not prove the new release deployed.

## 2. Turning Requirements into Testable Criteria

Verification criteria must state preconditions, action, expected outcomes, measurement method, and deadline. A phrase like "the service must be stable" is too vague to automate.

Given/When/Then format:

- **Given:** initial state and environment preconditions.
- **When:** the action or event under test.
- **Then:** platform signals and service outcomes that must hold.

Examples:

| Component | Unmeasurable Criterion | Verifiable Criterion |
|---|---|---|
| Rollout | Release succeeded | Within 5 minutes, Deployment observes new generation with 3 updated and available replicas; `/version` returns the new release ID |
| Scheduling | Pod can run | Within 60 seconds, Pod leaves `Pending`, binds to a node in an authorized pool, and becomes `Ready` |
| Service discovery | Service works | From a client namespace, DNS resolves the Service name and requests to the endpoint match the response contract |
| Storage | Data persists | Write a record, replace the Pod, and read back the record with matching ID and committed payload |
| Autoscaling | System autoscales | When test load stays above threshold, HPA increases desired replicas within deadline; service stays within SLO |
| Self-healing | Pod self-heals | Delete one Pod in a test namespace; controller creates a replacement Pod and service error rate stays within bounds |

### Six Parts of Every Criterion

1. **Scope:** Affected workload, namespace, dependencies, and version.
2. **Precondition:** Required cluster state, data, quotas, node capacity, and config.
3. **Action:** Deploy, send requests, drive load, delete a Pod, or disrupt a dependency.
4. **Platform assertion:** Conditions, replicas, endpoints, PVCs, Jobs, or HPA states to achieve.
5. **Behavior assertion:** Responses, persisted data, side effects, latency, or error handling to achieve.
6. **Deadline and evidence:** Wait timeout plus logs, metrics, traces, and reproduction context.

Never write "wait a bit." Specify finite timeouts and explicit completion predicates. On timeout, tests must fail and capture diagnostic evidence.

## 3. Identifying Platform State to Check

Kubernetes exposes varied object statuses and conditions. Pick signals matching the workload kind rather than applying one generic check to every resource.

### Deployment and ReplicaSet

For Deployments, key fields to check include:

- §metadata.generation§: current declared revision of the object.
- §status.observedGeneration§: generation observed by the controller.
- §status.updatedReplicas§: replicas running the new Pod template.
- §status.readyReplicas§: Ready replicas.
- §status.availableReplicas§: Available replicas meeting availability criteria.
- §status.conditions§: `Progressing`, `Available`, or `ReplicaFailure` conditions where present.

Release criteria can require the controller to have observed the new generation, sufficient updated replicas, and required Available replicas. §kubectl rollout status§ tracks rollout progress:

~~~bash
kubectl rollout status deployment/orders-api -n shop --timeout=180s
kubectl get deployment orders-api -n shop -o yaml
kubectl get rs -n shop -l app=orders-api
~~~

§rollout status§ confirms rollout progress per Deployment status; it does not check business behavior, data, or external dependencies. Always follow rollouts with service checks.

### Pod and Container

Inspect:

- Pod has an appropriate §spec.nodeName§ and does not stay `Pending` past deadline.
- Pod conditions §PodScheduled§, §Initialized§, §ContainersReady§, and §Ready§.
- Container state is `Running` without abnormal restarts or `CrashLoopBackOff`.
- §restartCount§ does not climb continuously over the observation window.
- Resource requests/limits match expected configuration.
- Probes accurately reflect application serving health.

Example:

~~~bash
kubectl get pods -n shop -l app=orders-api -o wide
kubectl describe pod <pod-name> -n shop
kubectl wait --for=condition=Ready pod -l app=orders-api -n shop --timeout=120s
~~~

Do not demand §restartCount§ equal 0 in every environment. An occasional restart during rollout or node maintenance may be valid; criteria should catch abnormal restarts, crash loops, or restarts within sensitive windows.

### Service and EndpointSlice

A Service object existing does not mean it has healthy backends. Verify:

- Service selector matches expected Pod labels.
- EndpointSlice lists appropriate endpoints.
- Endpoints are ready to take traffic per §ready§/§serving§ conditions.
- Ports and protocols align with container/application ports.
- Requests through ClusterIP or Service DNS reach the target workload.

Observation commands:

~~~bash
kubectl get service orders-api -n shop -o yaml
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api -o yaml
~~~

EndpointSlice may still list unready endpoints with corresponding conditions. Inspect conditions and confirm the data plane routes only to eligible serving endpoints. If the Service enables §publishNotReadyAddresses§, endpoint publication differs intentionally from default behavior and must be reflected in criteria.

Do not merely count endpoints. Test requests from the client perspective because DNS, routing, NetworkPolicy, service mesh, or gateways can break traffic even when EndpointSlices look valid.

### StatefulSet and PersistentVolumeClaim

For stateful workloads, criteria may require:

- §readyReplicas§ reaches desired count.
- §currentRevision§ and §updateRevision§ reflect the target version post-rollout.
- Each replica's PVC is `Bound`.
- Volumes mount cleanly and filesystems/applications can access them.
- Committed data survives Pod replacement or rescheduling per design.

§ReadWriteOnce§ describes an access mode per storage driver semantics; it does not automatically guarantee application data consistency or arbitrary multi-Pod access on the same node. Verify actual storage behavior and CSI driver traits.

### Job and CronJob

For Jobs, check `Complete` or `Failed` conditions, successful completions, and deadlines. For CronJobs, inspect schedule, §lastScheduleTime§, spawned Jobs, and Job outcomes; never assume a CronJob runs properly just because the object exists.

~~~bash
kubectl get jobs -n shop
kubectl describe job <job-name> -n shop
kubectl get cronjob -n shop
kubectl get jobs -n shop --sort-by=.metadata.creationTimestamp
~~~

A Job can complete cleanly in Kubernetes yet produce missing or wrong business output. Read outputs or verify side effects independently.

### HPA, PDB, and Node Capacity

For autoscaling:

- HPA conditions do not stay stuck at §ScalingActive=False§ or §AbleToScale=False§ unexpectedly.
- Metrics are valid and fresh.
- §desiredReplicas§ tracks load within configured min/max limits.
- Actual replicas converge within an acceptable deadline.
- Applications maintain SLIs as replicas scale up and down.

§ScalingLimited=True§ can indicate HPA hit min/max replica bounds or scaling policy caps; this is not necessarily a bug if aligned with design. Criteria should compare desired replicas, configured limits, and live load.

For PodDisruptionBudgets, verify §disruptionsAllowed§ and eviction behavior in controlled tests. PDBs do not stop every disruption, such as node crashes or process exits; they primarily constrain voluntary disruptions via the Eviction API.

Do not check only whether HPA raised replicas. If the cluster lacks node capacity, new Pods stay `Pending`. Monitor the scheduler, autoscaler/provisioner, and node pools together.

## 4. Verifying Service Behavior from the Client Perspective

After checking platform state, issue requests over the real access path used by users or dependent workloads.

### API Contract

An API smoke test should verify:

- DNS or endpoint resolves.
- TLS handshakes and authentication succeed.
- HTTP status falls within expected values.
- Response schema, required fields, and data types match.
- Business invariants hold.
- Side effects execute once per operation semantics.
- Response latency stays within test thresholds.

HTTP 200 is insufficient if the body payload is wrong or data was never persisted. For write operations, read state back via read APIs or test database views after the request finishes.

### Health, Readiness, and Business Behavior

Keep three concepts distinct:

- **Startup probe:** Gives the application adequate initialization time before other probes activate.
- **Liveness probe:** Checks whether a process needs restarting.
- **Readiness probe:** Checks whether an instance should receive traffic.

Probes must reflect serving ability at the right granularity. If readiness depends on a flaky external dependency, every Pod can drop from Service endpoints together. If liveness probes an external dependency, dependency outages trigger restart storms.

Health endpoints also never replace business tests. `/health/ready` returning 200 does not prove order creation, authentication, payments, or data access actually work.

### Service Discovery and Routing

Test from a client namespace:

1. DNS resolves §orders-api.shop.svc.cluster.local§.
2. TCP connection to the Service port succeeds.
3. Requests through the Service return expected responses.
4. Traffic reaches only authorized backends.
5. When Pods are replaced, clients discover new endpoints per contract.

If Ingress or Gateway API is used, verify edge host/path/TLS/routing rules alongside internal traffic. Calling a Pod IP directly bypasses Service, DNS, ingress, and policy checks.

## 5. Checking Workload Dependency Layers

An orchestration test should cover every layer a workload genuinely depends on.

| Layer | Platform State to Observe | Service Behavior to Verify |
|---|---|---|
| Scheduling | Pod bound to node; `Scheduled` condition | Workload runs in right node pool/zone with capacity |
| Resources | Requests/limits, quotas, node allocatable | No OOMs or CPU throttling breaking SLOs |
| Networking | Service, EndpointSlice, NetworkPolicy | DNS, routing, ingress/egress, and dependency connectivity work |
| Storage | PVC `Bound`, volume attach/mount | Committed data persists and stays readable across Pod replacements |
| Identity | ServiceAccount, RoleBinding, token projection | Requests allowed/denied accurately per permissions |
| Configuration | ConfigMaps/Secrets mounted or injected | App uses intended config/version without leaking secrets |
| Lifecycle | Probes, termination grace, rollout conditions | In-flight requests drain or retry per contract |
| Scaling | HPA, node autoscaler, replicas | Capacity adjusts while service still satisfies SLIs |

### Scheduling and Capacity

Scheduling criteria can verify:

- Pods schedule within deadline.
- Nodes match required labels, taints/tolerations, and zones.
- Anti-affinity or topology spread constraints hold as required.
- No prolonged §FailedScheduling§ events.
- Resource requests fit within node allocatable capacity and quotas.

Do not check only that a Pod has a §nodeName§. A Pod may bind to the wrong failure domain or an unsuitable node pool.

### Networking and Policy

Test both permitted flows and flows that must be blocked:

- Orders API can reach the database.
- Orders API cannot reach out-of-scope admin services.
- Client namespace can call the API via its Service.
- Traffic from unauthorized sources is dropped.

Deny-path testing is vital: a NetworkPolicy existing does not guarantee the CNI enforces it properly. Use test Pods in target namespaces and flow logs to confirm enforcement.

### Identity and Authorization

Verify:

- Workloads run under the right ServiceAccount.
- Requests with valid identities succeed.
- Unauthorized identities receive denials (401/403 per contract).
- Pods not calling the Kubernetes API do not mount API tokens.
- Workloads cannot read out-of-scope Secrets or mutate unauthorized resources.

An RBAC test via §kubectl auth can-i§ verifies Kubernetes API authorization; it does not replace application-level or cloud IAM authorization testing.

## 6. Writing Criteria for Specific Deployment Scenarios

The scenarios below illustrate pairing platform assertions with service assertions.

### Rolling Update

**Given:** Deployment is running v1 with three Ready replicas.

**When:** Updating the Pod template to v2.

**Then, platform:**

- Deployment controller observes the new generation.
- Three new replicas become updated and Available within deadline.
- Rollout does not exceed configured §maxUnavailable§.
- EndpointSlice publishes only eligible serving endpoints.
- Old ReplicaSet scales down to 0 after rollout completes, unless intentionally retained.

**Then, service:**

- §/version§ returns release ID v2 once rollout finishes.
- Sample business requests return valid contract responses throughout the rollout.
- Error rate and latency stay within defined limits.
- Zero new requests reach instances removed from readiness.

### Self-Healing After Pod Failure

**Given:** Deployment has Ready replicas and active test traffic.

**When:** Deleting one Pod in the test namespace.

**Then, platform:**

- ReplicaSet creates a replacement Pod.
- New Pod schedules and becomes Ready within deadline.
- Available replicas return to desired count.

**Then, service:**

- Requests keep succeeding through remaining replicas.
- Unintended client retries create zero duplicate side effects.
- Latency and error rate remain within recovery-window limits.

### Persistent Storage

**Given:** Workload writes a test record to a PVC.

**When:** Pod is replaced and workload remounts the volume per design.

**Then, platform:**

- PVC remains `Bound`.
- New Pod mounts the volume cleanly.
- Workload does not stall `Pending` on attach/mount errors.

**Then, service:**

- Committed record reads back with identical ID and content.
- Zero lost or duplicated records.
- Recovery leaves existing data intact.

### Autoscaling

**Given:** HPA with configured min/max replicas and a working metrics pipeline.

**When:** Generating sustained load above scale-up thresholds for the required window.

**Then, platform:**

- HPA reads valid metrics and computes desired replicas above current count.
- Deployment spins up additional Pods.
- Scheduler places new Pods or node autoscaler adds capacity within deadline.

**Then, service:**

- Throughput rises with demand.
- Latency and error rate stay within SLOs.
- As load drops, replicas converge smoothly without disrupting active requests.

### Dependency Failure

**Given:** Service configured with retry/backoff or circuit breakers.

**When:** Test dependency returns controlled timeouts or 503 responses.

**Then, platform:**

- Pods do not mass-restart merely because a dependency fails temporarily.
- Readiness/liveness obey configured policies.
- Retries do not open unbounded connection counts.

**Then, service:**

- Returns errors or fallbacks matching contract.
- Records zero duplicate uncertain side effects.
- Once the dependency recovers, new requests succeed again.

## 7. Choosing the Right Test Type

Not every criterion requires end-to-end testing. Choose the test layer that proves the target property with reasonable speed and stability.

| Test Type | Scope | Examples |
|---|---|---|
| Static validation | Manifests, schemas, policies | YAML, resources, probes, RBAC, NetworkPolicy checks |
| Unit test | Application logic | Validation, retry policies, state transitions |
| Component test | Single service with mocked/test dependencies | API + test database instance |
| Contract test | Producer/consumer or client/server | JSON schemas, status codes, event compatibility |
| Integration test | Multiple real components in a test environment | API, database, queues, Service discovery |
| Smoke test | Minimal post-deploy flow | Health, version, one business request |
| End-to-end test | Cross-system user journey | Create order, simulated payment, read state |
| Resilience test | Behavior under faults | Pod kills, dependency timeouts, node drains |
| Performance test | Load and limits | Throughput, p95/p99 latency, saturation |
| Conformance/platform test | Cluster behavior against contracts | Storage, CNI, admission, scheduler behavior |

Static validation catches issues early and cheaply, yet cannot prove clusters enforce policies at runtime. End-to-end tests cover broad flows yet tend to flake and obscure root causes. Combine layers for balanced evidence.

## 8. Example In-Cluster Smoke Test

After deploying §orders-api§, run a short Job verifying access through the Kubernetes Service rather than direct Pod IPs.

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-api-smoke
  namespace: shop
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: smoke
          image: curlimages/curl:8.12.1
          command:
            - /bin/sh
            - -ec
            - |
              health="$(curl -fsS --max-time 5 http://orders-api.shop.svc.cluster.local:8080/health/ready)"
              printf '%s' "$health" | grep -q '"status":"ok"'
              version="$(curl -fsS --max-time 5 http://orders-api.shop.svc.cluster.local:8080/version)"
              printf '%s' "$version" | grep -q '"version":"2.4.1"'
~~~

In production, pin test images by digest and use approved images. This snippet assumes the service returns JSON containing `status` and `version` fields; adapt to your actual API contract. If smoke tests require auth, provision dedicated test credentials and never print credentials to logs.

Wait for the Job:

~~~bash
kubectl apply -f orders-api-smoke.yaml
kubectl wait --for=condition=complete job/orders-api-smoke -n shop --timeout=100s
kubectl logs job/orders-api-smoke -n shop
~~~

Job `Complete` only tells you the test process exited 0. The script itself must assert expected responses; merely curling an endpoint without checking responses lets tests pass on wrong payloads.

## 9. Example Rollout and Endpoint Check Sequence

A pipeline can run checks sequentially:

~~~bash
# 1. Confirm rollout
kubectl rollout status deployment/orders-api -n shop --timeout=180s

# 2. Inspect replicas and conditions
kubectl get deployment orders-api -n shop -o wide
kubectl get pods -n shop -l app=orders-api -o wide

# 3. Inspect Service and EndpointSlice
kubectl get service orders-api -n shop
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders-api

# 4. Run smoke test via Service DNS
kubectl apply -f orders-api-smoke.yaml
kubectl wait --for=condition=complete job/orders-api-smoke -n shop --timeout=100s

# 5. Gather logs on failure
kubectl logs job/orders-api-smoke -n shop
kubectl describe job orders-api-smoke -n shop
~~~

Pipelines should stop on failed prior steps and retain evidence. Never promote an image simply because `apply` exited cleanly; `apply` only proves the API server accepted the manifest, not that rollout or behavior passed.

## 10. Checking Deadlines and Convergence

Kubernetes is a continuously reconciling control system. Desired and actual state naturally diverge while controllers converge. Criteria must therefore define deadlines and convergence conditions.

Examples:

| Condition | Sample Deadline | How to Verify |
|---|---:|---|
| Pod scheduled | 60 seconds | `PodScheduled` and `nodeName` |
| Pod Ready | 120 seconds | `Ready` condition |
| Deployment rollout | 180 seconds | `rollout status` and updated/available replicas |
| PVC Bound | 120 seconds | PVC phase and events |
| Job complete | 300 seconds | Job `Complete` condition |
| HPA scale-up | 180 seconds | desired/actual replicas and metrics |
| API smoke test | 30 seconds | response contract and status |

Deadlines above are examples. Tune timeouts to startup times, image sizes, storage provisioning, cluster scale, and actual SLOs. Too-short timeouts create false failures; overly long timeouts delay incident detection.

### Poll Conditions, Not Fixed Sleeps

Avoid scripts like §sleep 60§ assuming workloads are ready afterward. Use §kubectl wait§, §rollout status§, or poll an explicit predicate. When polling in scripts, enforce an overall deadline, sensible intervals, and print the latest state upon timeout.

### Avoid Instantaneous Point-in-Time Assertions

Do not inspect status immediately after §kubectl apply§ and declare failure before Pods exist. Nor wait indefinitely. Bounded conditional waits distinguish converging transitions from unrecoverable errors.

## 11. Testing Errors and Recovery

Orchestrated systems must be verified under failure, not only along happy paths.

### Faults to Simulate in Test Environments

- Container exiting with a non-zero exit code.
- Brief readiness probe failures.
- Pod deletion while serving live requests.
- Planned node cordon/drain.
- Dependencies returning timeouts, 429s, or 503s.
- Controlled DNS or network-path disruptions.
- Slow or failing PVC attach/mount in a storage test environment.
- Missing or mismatched Secret/ConfigMap versions.
- Missing or delayed HPA metrics.
- Jobs exceeding deadlines or hitting poison messages.

### Criteria for Resilience Tests

Every test should specify:

- Which fault injection is authorized and within what scope.
- Which resources or traffic slices may be affected.
- Which SLIs must hold throughout the fault.
- Whether the system self-recovers within deadline.
- Whether duplicate side effects or data loss occur.
- What evidence proves the fault was applied and subsequently removed.

Never run fault injection in production without approved runbooks, bounded blast radius, abort conditions, and recovery plans.

### Pod Disruption and PDBs

Voluntary disruption tests can call the Eviction API in test namespaces to verify PDBs. Keep distinctions clear:

- PDBs protect Ready Pod floors across certain voluntary disruptions.
- PDBs do not protect against node crashes, kernel panics, or arbitrary node losses.
- Deployment rollouts and PDBs have distinct semantics; never assume PDBs block every controller Pod replacement.

## 12. Verifying Data and Side Effects

When testing write operations, verify persisted outcomes after commit as well as across retries or Pod replacements.

Example test order creation:

1. Submit a request with a test-case-specific idempotency key.
2. Verify the response returns an order ID.
3. Read the order back via API or test database view.
4. Verify status and total amount match the fixture.
5. Replay the exact request with the same idempotency key.
6. Verify only one logical order exists and the replay response matches contract.
7. Clean up test data via API/fixture cleanup once finished.

Never rely solely on a `"success"` log line as proof of a side effect. Logs can fire before commit or emit twice. Verify against the authoritative datastore.

### Persistence Across Pod Replacement

For stateful workloads:

- Write committed test data.
- Record identifiers and checksums.
- Replace or reschedule the Pod per test case.
- Wait for PVC mount and application readiness.
- Read data back through the service/API.
- Compare checksums or invariants.

Never delete PVCs in Pod-replacement tests aimed at proving data persistence. PVC deletion is a separate test requiring dedicated fixtures and storage setup.

## 13. Checking Resources and Service Performance

A `Running` Pod does not prove the workload has enough CPU, memory, or I/O to serve load.

### Platform Signals

- CPU/memory usage vs. requests/limits.
- CPU throttling.
- `OOMKilled` events and container restarts.
- Node pressure: `MemoryPressure`, `DiskPressure`, `PIDPressure`.
- `Pending` Pods and `FailedScheduling`.
- PVC latency, attach/mount errors, or storage saturation.
- HPA metrics and node autoscaler events.

### Service Signals

- Request rate and throughput.
- Error rate by status class and error type.
- p50, p95, p99 latency.
- Queue depth and oldest message age.
- Saturation across connection pools, thread pools, or worker concurrency.
- Business success rate, such as order-creation success ratio.

Tie thresholds to SLIs/SLOs or workload profiles—for example, under 100 RPS for 10 minutes, p95 latency stays below 300 ms and error rate below 0.5%. These numbers are illustrative; derive actual bounds from service requirements.

### Avoid Single-Metric Checks

Low CPU does not prove app health; processes may be blocked on databases or deadlocked. High CPU is not always a failure if throughput and latency meet targets. Combine resource signals with service behavior and dependency metrics.

## 14. Designing Automated Tests and Test Environments

Reliable test suites must run repeatably against deterministic data and environments.

### Provisioning Suitable Environments

- Use isolated namespaces or ephemeral clusters for integration/resilience tests.
- Pin images by digest and record release metadata.
- Use dedicated test fixtures, never real customer data.
- Provide real or clearly contracted mock dependencies.
- Verify required CNI, CSI, DNS, metrics server, and admission policies exist.
- Enforce quotas/limits so tests cannot starve neighboring workloads.
- Clean up test Jobs, Pods, Services, and data upon completion.

### Structuring Pipelines into Gates

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Static manifest and policy checks"]
    B --> C["Unit and contract tests"]
    C --> D["Build and publish immutable image"]
    D --> E["Deploy to test cluster"]
    E --> F["Platform state assertions"]
    F --> G["Service smoke and integration tests"]
    G --> H["Selected resilience / performance tests"]
    H --> I{"All required gates pass?"}
    I -->|"Yes"| J["Promote same image digest"]
    I -->|"No"| K["Stop promotion and retain evidence"]
~~~

Not every commit needs deep performance or fault-injection suites. Smoke/contract checks can run on every change while resilience/performance suites run on schedule or pre-release, provided mandatory gates for each change class are explicit.

### Repeatability and Isolation

- Tests must be order-independent.
- Test data uses isolated namespaces and IDs.
- Retrying a test creates zero duplicate side effects.
- Cleanup runs even when tests fail.
- Test timeouts dump diagnostic context.
- Never reuse shared accounts or production secrets.
- Never hard-code random Pod names or ephemeral IPs.

## 15. Gathering Evidence When Tests Fail

When an assertion fails, capture enough context to isolate application, scheduler, network, storage, or dependency faults.

### Platform Evidence

- Applied manifests and generations.
- Deployment/StatefulSet/DaemonSet/Job conditions.
- Pod status, events, node bindings, and restart counts.
- Services, EndpointSlices, and NetworkPolicies.
- PVCs/PVs, StorageClasses, and volume events.
- HPA/PDB status and metrics.
- Node conditions and resource capacity.

### Service Evidence

- Scrubbed requests and responses.
- Trace IDs and correlation IDs.
- Error codes, latencies, and dependency statuses.
- Business record IDs or read-back outputs.
- Queue depth, retry counts, and DLQ metadata if applicable.

Never put Secrets, authorization headers, raw unredacted payloads, or full environment dumps into test artifacts. Diagnostic bundles must follow the module's telemetry data-protection guidelines.

### Triaging Failures by Layer

| Symptom | First Layer to Inspect |
|---|---|
| Pod `Pending` | Scheduler, requests, quotas, taints, affinity, node capacity |
| `ImagePullBackOff` | Registry, image reference, pull secrets, network |
| Pod `Ready` yet Service unreachable | Selector, EndpointSlice, ports, DNS, NetworkPolicy |
| API returning 5xx | App logs/traces, configuration, dependencies |
| PVC `Pending` or mount failure | StorageClass, CSI controller/node, topology, attach limits |
| HPA not scaling | Metrics API, target metrics, HPA conditions, resource requests |
| Dropped requests during rollout | Readiness, termination grace, endpoint removal, client retries |
| Job `Complete` yet missing output | Job logic, input partitions, checkpoints, transactions, output store |

## 16. Common Misconceptions

**"Pod Running means the service works."** `Running` only says containers started; readiness, endpoints, and business behavior may still fail.

**"Deployment Available is enough to ship."** Deployment status does not verify response contracts, data, or dependencies. Run smoke/integration tests through the Service.

**"Manifest apply succeeded means rollout succeeded."** API server object acceptance does not mean controllers converged or Pods passed readiness.

**"HTTP 200 proves functionality works."** Responses may have wrong schemas or unpersisted state. Check bodies, side effects, and invariants.

**"Readiness probes are end-to-end health checks."** Readiness normally checks single-instance serving ability, not all business flows or dependencies.

**"PDBs block all Pod disruptions."** PDBs primarily regulate voluntary evictions; node failures or crashes still kill Pods.

**"HPA adding replicas means more capacity."** New Pods can stall `Pending` if node pools, quotas, IPs, or storage attachments run short.

**"Job Complete means data is right."** Jobs report process exit status and controller completion; verify outputs and business invariants directly.

**"Only happy paths need testing."** Self-healing, retries, graceful shutdown, network deny paths, and storage persistence require controlled failure testing.

## 17. Verification Criteria Checklist

| Area | Questions to Answer |
|---|---|
| Scope | Which workloads, namespaces, versions, and dependencies are affected? |
| Preconditions | Does the cluster provide required CNI, CSI, DNS, metrics, quotas, and capacity? |
| Platform state | Which object generations, conditions, replicas, endpoints, PVCs, Jobs, or HPA states must hold? |
| Service behavior | Which requests, responses, data records, and side effects prove correctness? |
| Security | Are valid identities allowed and invalid identities denied properly? |
| Resilience | What happens when Pods, nodes, or dependencies fail? |
| Deadline | How long may each condition take to pass? |
| SLI/SLO | What are the latency, error rate, throughput, and business success thresholds? |
| Evidence | On failure, which manifests, events, logs, traces, and outputs must be archived? |
| Cleanup | How are test data and temporary resources cleaned up? |
| Promotion | Which gates must pass before promoting the exact same image digest? |

## 18. Self-Check

1. Distinguish platform state from service behavior using an example where a Deployment is `Available` yet the API returns errors.
2. Why verify §observedGeneration§ or rollout status instead of checking only that §kubectl apply§ succeeded?
3. A Service object exists cleanly yet has zero endpoints. Which components should you inspect?
4. Why does a readiness probe not replace a business smoke test?
5. When testing storage persistence, what must be verified after Pod replacement?
6. HPA increases desired replicas, yet Pods stay `Pending`. Which platform and service criteria must be checked?
7. Why do PDBs not guarantee uninterrupted service during a node crash?
8. Design a test proving a NetworkPolicy allows database connections while blocking admin connections.
9. When a Job finishes `Complete` yet output data is missing, which evidence should you inspect?
10. Which artifacts should a release gate archive when a test fails?

Strong verification criteria bridge desired platform state and actual client-observed service outcomes. By defining preconditions, actions, platform assertions, behavior assertions, deadlines, and evidence for each change, teams test rollouts, scheduling, networking, storage, identity, scaling, and self-healing against explicit, repeatable, automatable conditions.
