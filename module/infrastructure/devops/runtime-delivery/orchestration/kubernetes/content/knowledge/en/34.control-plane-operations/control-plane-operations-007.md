# API Request Rate Limiting and Overview of API Priority and Fairness

> **Chapter:** Control plane operations
>
> **Context:** Kubernetes is an orchestration system built on desired state. The API server handles requests from `kubectl`, controllers, scheduler, kubelet, operators, and automation tools. During traffic spikes, request rate limiting and **API Priority and Fairness (APF)** allocate processing capacity and prevent one group of clients from starving critical cluster operations.

## 1. Why must requests to the Kubernetes API be rate-limited?

A healthy cluster sees continuous API traffic:

- Controllers watch Pods, Deployments, and Services and update statuses to drive the cluster toward desired state.
- Kubelets register nodes, read assigned Pods, report Pod status, and renew node heartbeats/Leases.
- Scheduler watches unassigned Pods and writes scheduling bindings.
- GitOps tools, CI/CD, autoscalers, operators, and monitoring poll or call the API periodically.
- Operators run `kubectl get`, `kubectl describe`, `kubectl apply`, `kubectl logs`, or workload updates.

If a buggy operator continuously runs `LIST` on all Pods, or hundreds of jobs call the API simultaneously at the top of every minute, the API server can overload: requests queue up, latency rises, errors return, or controllers react slowly. This affects rollouts, scheduling, autoscaling, and incident recovery.

Key point: **the API server does not serve only humans running `kubectl`**. It is the coordination hub of Kubernetes; degrading API throughput slows convergence toward desired state even while existing application Pods continue running.

### Learning objectives

You will learn how to:

1. Distinguish **client-side throttling**, API server concurrency limits, and **APF**.
2. Understand how APF classifies requests via `FlowSchema`, allocates capacity via `PriorityLevelConfiguration`, queues, and **concurrency seats**.
3. Interpret observability signals around HTTP 429, queues, wait durations, request latency, and overload originating from etcd.
4. Avoid APF edits that starve controllers/kubelets or compromise control plane availability.
5. Perform read-only inspections and simulate request classification with illustrative manifests in a controlled lab environment.

## 2. Lifecycle of an API request

A request to the Kubernetes API traverses multiple layers where limits can apply at different points.

~~~mermaid
flowchart LR
    C["Client: kubectl / operator / kubelet"] --> T["Client-side QPS/Burst<br/>limit, if configured"]
    T --> L["Load balancer / API endpoint"]
    L --> A["kube-apiserver instance"]
    A --> I["Authentication and request classification"]
    I --> F["API Priority and Fairness<br/>FlowSchema → PriorityLevel"]
    F -->|Admitted| P["API handlers / admission<br/>authorization / storage path"]
    F -->|Queued| Q["Queue inside APF"]
    F -->|Overloaded or policy| R["Rejected, e.g., HTTP 429"]
    Q --> P
    P --> E["etcd / controllers / API objects"]
~~~

This diagram focuses on the rate-limiting path and omits many internal processing stages; do not treat it as the exact ordering of every filter, middleware, or admission stage across API server versions.

**Three layers to distinguish:**

| Layer | Who controls it? | Role | Symptoms when hitting the limit |
|---|---|---|---|
| Client-side throttling | Client libraries, `client-go`, custom tools | Throttles rate/burst before requests even leave the client | Client waits before sending; logs may state "client-side throttling" |
| API server request concurrency | kube-apiserver and capacity flags | Protects total concurrent request execution/resources | API latency rises; requests may be rejected under overload |
| API Priority and Fairness | Flow-control config on the Kubernetes API | Prioritizes and shares capacity across request classes; queues or rejects | Requests wait in APF; possible HTTP 429 when capacity/queues fill |

APF does not replace CPU, RAM, storage IOPS, etcd health, networking, or client rate limits. It is **a coordination mechanism for requests competing for API server capacity**.

### 2.1. QPS, burst, concurrency, and latency differ

- **QPS** is requests per second. A client may configure a steady QPS limit plus an initial short **burst** allowance.
- **Concurrency** is the number of requests executing simultaneously; APF uses **seats** to estimate the share of serving capacity a request consumes.
- **Queue length** is the count of requests waiting for execution slots.
- **Latency** is the duration observed by the client from sending until receiving a response, potentially including APF wait, handler execution, admission, etcd, and network.

Illustrative example: a client sends 50 requests/second, each taking 200 ms normally. Average concurrency is roughly:

~~~text
concurrency ≈ arrival_rate × response_time
            ≈ 50 req/sec × 0.2 sec
            ≈ 10 inflight requests
~~~

This is an approximation from Little's Law in steady state, not APF's formula. If latency rises because etcd slows down, requests hold capacity longer and queues can build up even when QPS stays flat.

## 3. Before APF: limiting inflight requests

The Kubernetes API server has historical configuration flags, commonly seen as:

~~~text
--max-requests-inflight
--max-mutating-requests-inflight
~~~

They separate capacity for read-only (non-mutating) requests from mutating requests in the API server's handling model. With APF enabled, total execution capacity feeding APF seat allocation relates to these limit configurations; **do not sum them mechanically or treat them as two isolated limits identical to pre-APF behavior**.

Practical notes:

- `GET`, `LIST`, and read operations can consume substantial resources, especially with large responses.
- `CREATE`, `UPDATE`, `PATCH`, and `DELETE` typically involve admission and storage writes, increasing latency when etcd slows down.
- `WATCH` or long-running connections account for capacity differently from ordinary short reads; never assume a `WATCH` connection holds an APF seat for its entire open lifetime.
- Special endpoints and flows may follow distinct rules depending on version and configuration.

When evaluating bottlenecks, inspect **APF metrics and API request metrics on the running kube-apiserver**, alongside CPU, memory, and etcd latency. Never simply bump those two flags to silence every HTTP 429.

## 4. What is API Priority and Fairness (APF)?

**API Priority and Fairness** is a built-in flow-control mechanism in kube-apiserver that classifies incoming requests and decides execution capacity, queuing, or rejection for each class.

Two primary API resource kinds:

1. **`FlowSchema`**: describes **which requests** belong to a group, based on user/group/ServiceAccount, resource or non-resource request attributes, verb, namespace, and related rules.
2. **`PriorityLevelConfiguration`**: describes **how processing capacity is allocated** to that request group—whether to queue or reject, and its relative weight compared to other priority levels.

These objects belong to API group `flowcontrol.apiserver.k8s.io`; on clusters supporting the stable API, `flowcontrol.apiserver.k8s.io/v1` is available. Built-in configs and supported fields can vary across Kubernetes versions; verify the live API server before authoring manifests.

~~~bash
kubectl api-resources --api-group=flowcontrol.apiserver.k8s.io
kubectl get flowschemas.flowcontrol.apiserver.k8s.io
kubectl get prioritylevelconfigurations.flowcontrol.apiserver.k8s.io
~~~

When APF is enabled, Kubernetes normally provides system-managed FlowSchemas and PriorityLevelConfigurations. Never alter or delete built-in objects merely because their names or parameters differ from documentation examples.

### 4.1. APF operates per API server instance

In HA clusters with multiple kube-apiservers, APF is enforced independently by each API server instance based on its own capacity and state. Load-balancing distribution and per-instance load can produce different latencies or queue metrics across instances.

Therefore:

- Evaluate metrics **per instance** before summing or averaging across the cluster.
- One overloaded instance can impact a subset of clients even while cluster-wide aggregate metrics look acceptable.
- Do not interpret a "100 seats" configuration as 100 shared requests across the entire control plane in every case.
- Downstream shared components such as etcd can still be a common bottleneck across all instances.

## 5. FlowSchema: which requests go to which flow?

A `FlowSchema` defines request matching rules and links them to a PriorityLevelConfiguration.

Key fields:

| Field | Role |
|---|---|
| `metadata.name` | Unique name of the FlowSchema |
| `spec.matchingPrecedence` | Matching evaluation order; **lower numbers are evaluated first** |
| `spec.priorityLevelConfiguration.name` | Priority level applied when this schema matches |
| `spec.rules[].subjects` | Users, groups, or ServiceAccounts matched |
| `spec.rules[].resourceRules` | API resource attributes: verbs, API groups, resources, namespaces, and `clusterScope` |
| `spec.rules[].nonResourceRules` | Non-resource URL paths, if matched |
| `spec.distinguisherMethod.type` | Separates distinct flows within the schema, commonly `ByUser` or `ByNamespace` |

APF selects the matching FlowSchema by precedence order. When multiple schemas share the same `matchingPrecedence` and both match, deterministic tie-breaking by name applies; **never rely on equal precedence to implicitly express intent**. Define intentional ordering and avoid overly broad schemas that accidentally capture critical requests.

Example classification dimensions:

- ServiceAccount of operator `orders-controller` calling `LIST pods` in namespace `orders`.
- Operators in group `team-ops` calling `GET deployment` in production namespaces.
- An internal controller calling `UPDATE leases` or an administrative webhook calling another path.
- Clients querying non-resource endpoints such as `/version` or non-object API paths.

**FlowSchema does not grant permissions.** A request assigned to a high-priority level by APF must still pass security checks including authorization/RBAC and admission. Conversely, broad RBAC permissions do not automatically grant extra APF seats.

### 5.1. Flows differ from FlowSchemas

A single FlowSchema can contain many **flows**. APF uses `distinguisherMethod` to segregate requests inside the schema by attributes like user or namespace. This prevents one noisy caller from filling all queue slots for other callers sharing the same priority level.

For example, `ByUser` isolates traffic by caller identity; `ByNamespace` isolates by the request's namespace when applicable. Choose the distinguisher suited to the request type: for cluster-scoped or non-resource requests, a "request namespace" may not exist.

Do not interpret `ByUser` as a hard per-user QPS cap. APF allocates fair execution opportunities across flows and priority levels rather than guaranteeing a fixed requests/second rate per caller.

## 6. PriorityLevelConfiguration: capacity allocation and limit responses

A `PriorityLevelConfiguration` has two main types:

- **`Exempt`**: exempts critical request groups from standard APF concurrency limits—typically essential internal cluster flows configured by the cluster. Misuse can let one client overload the API server.
- **`Limited`**: participates in concurrency allocation, queuing, and rejection; this is the type used when managing API load sources.

For `Limited`, key fields include:

| Field | Meaning |
|---|---|
| `spec.limited.nominalConcurrencyShares` | Weight used to compute relative nominal concurrency among limited priority levels |
| `spec.limited.limitResponse.type` | `Queue` or `Reject` when requests cannot execute immediately under the level's limits |
| `spec.limited.limitResponse.queuing.queues` | Number of configured queues when using `Queue` |
| `spec.limited.limitResponse.queuing.handSize` | Candidate queues assigned to each flow under shuffle sharding |
| `spec.limited.limitResponse.queuing.queueLengthLimit` | Maximum length configured per queue |
| `spec.limited.lendablePercent` | Percentage of nominal seats lendable to other levels when idle |
| `spec.limited.borrowingLimitPercent` | How much capacity can be borrowed above nominal limit when supported by config/version |

**Nominal concurrency shares are not QPS.** For instance, two priority levels with shares 30 and 70 receive roughly 30% and 70% of the total seats allocated across limited levels. Exact runtime seats also depend on other levels, rounding, lending/borrowing, per-request seat cost, and dynamic APF state.

### 6.1. Seat allocation example

Assume a system has 100 nominal seats split across two levels, ignoring other adjustments:

~~~text
PriorityLevel A: nominalConcurrencyShares=30
PriorityLevel B: nominalConcurrencyShares=70

Share A ≈ 30 / (30 + 70) = 30 seats
Share B ≈ 70 / (30 + 70) = 70 seats
~~~

A single request can consume **more than one seat** depending on cost estimation—for instance certain large `LIST` calls or special requests. If level A holds 30 seats but each of its requests costs 2 seats, do not assume 30 such requests can execute concurrently.

When one level underutilizes its capacity while another needs more, lending/borrowing can shift seats dynamically. This arithmetic illustrates proportional shares, **not exact figures guaranteed to appear in metrics**.

### 6.2. Queue vs. Reject

With `limitResponse.type: Queue`, requests wait in queues when seats are unavailable. This absorbs short bursts, yet **does not create extra CPU or etcd throughput**.

When queues fill, wait times exceed limits, or capacity cannot accept more work, the API server rejects requests—typically with HTTP 429. With `Reject`, requests are not queued at that level and fail immediately when execution capacity is exhausted.

Trade-offs:

- **Queue too long:** clients wait too long and time out; controllers converge slowly.
- **Queue too short:** normal bursts trigger 429s easily.
- **Reject:** suits workloads designed to retry cleanly, though clients lacking 429 handling may fail.
- **Changing shares:** shifts capacity relatively across groups; raising one group narrows others.

Never tweak Queue/Reject merely to turn HTTP 429s into very slow queued requests. Measure API SLOs, why traffic rose, and client resilience first.

## 7. Shuffle sharding: why have multiple queues?

APF can use **shuffle sharding** to map flows onto subsets of candidate queues. The goal is to make it difficult for one high-volume flow to monopolize every queue used by other flows.

Suppose a PriorityLevelConfiguration defines:

~~~yaml
limitResponse:
  type: Queue
  queuing:
    queues: 64
    handSize: 8
    queueLengthLimit: 50
~~~

There are 64 queues, and each flow receives a "hand" of 8 candidate queues under APF's algorithm. When queuing is needed, the request enters an appropriate queue in that hand. This provides relative isolation between bursty flows.

Common pitfalls to avoid:

- `handSize` is not the concurrent request limit per flow.
- `queueLengthLimit` is not a QPS limit.
- `queues × queueLengthLimit` represents only a theoretical queue slot ceiling, not capacity every single flow can consume.
- Adding more queues does not fix saturated CPU or etcd.
- A FlowSchema grouping too many workloads into one flow weakens fairness isolation; choose `distinguisherMethod` based on traffic shape.

## 8. YAML example: isolating requests from a lab ServiceAccount

The example below illustrates two linked APF resources. APF objects are **cluster-scoped**, so never apply them casually to an operational cluster. Names and ServiceAccounts are chosen for an isolated lab solely to demonstrate structure; **none of the exercises below require altering default cluster policies**.

### 8.1. Limited PriorityLevelConfiguration

~~~yaml
apiVersion: flowcontrol.apiserver.k8s.io/v1
kind: PriorityLevelConfiguration
metadata:
  name: lab-api-observer-limited
spec:
  type: Limited
  limited:
    nominalConcurrencyShares: 10
    limitResponse:
      type: Queue
      queuing:
        queues: 32
        handSize: 6
        queueLengthLimit: 30
~~~

In a cluster with many priority levels, `10` is only a **relative weight**. Before introducing one in production, evaluate impact across all priority levels, verify API version, and check expected concurrency needs.

### 8.2. FlowSchema pointing to the priority level

~~~yaml
apiVersion: flowcontrol.apiserver.k8s.io/v1
kind: FlowSchema
metadata:
  name: lab-api-observer-flow
spec:
  matchingPrecedence: 900
  priorityLevelConfiguration:
    name: lab-api-observer-limited
  distinguisherMethod:
    type: ByUser
  rules:
    - subjects:
        - kind: ServiceAccount
          serviceAccount:
            name: api-observer
            namespace: lab-apf
      resourceRules:
        - verbs: ["get", "list"]
          apiGroups: [""]
          resources: ["pods"]
          namespaces: ["lab-apf"]
          clusterScope: false
~~~

What this example means:

- Matches only the `lab-apf/api-observer` ServiceAccount subject; regular `kubectl` users do not match.
- Rules are scoped to `GET/LIST` Pods in namespace `lab-apf`; `WATCH` is not included.
- Other requests from that ServiceAccount fall through to other FlowSchemas depending on cluster config.
- `matchingPrecedence: 900` is illustrative and **must not be assumed to be a safe default order** in every cluster.
- FlowSchema only maps to a priority level; it grants no permission to read Pods. The ServiceAccount still needs a matching Role/RoleBinding if actually used.

If testing in a sandbox cluster, inspect all existing FlowSchemas first and prepare to delete both created objects to clean up. Prefer the read-only lab in Section 12; avoid testing custom APF on shared control planes.

### 8.3. Why avoid overly broad schemas?

For instance, a rule matching group `system:authenticated`, all namespaces, and all verbs can sweep up controllers or critical automation accounts. If `matchingPrecedence` is too high (low number), that rule can push critical requests into a constrained level, slowing the control plane and incident recovery.

Never assign `Exempt` casually to a high-volume tool to "stop 429s": exemption strips away protection designed for essential traffic. APF changes must be reviewed by control plane administrators with rollback plans and before/after metrics.

## 9. When clients receive HTTP 429: understand and respond properly

HTTP `429 Too Many Requests` indicates a request was rejected due to active rate/flow limits. In APF, it appears when a level rejects requests or queues cannot accept more work. However, an upstream gateway, proxy, webhook, or load balancer may also return 429 under its own policy.

Tooling symptom:

~~~text
Error from server (TooManyRequests): the server has received too many requests
HTTP 429 Too Many Requests
~~~

Proper client behavior upon receiving 429:

1. Check HTTP status and honor any valid `Retry-After` guidance.
2. Retry using **exponential backoff + jitter**, capping total duration and retry count.
3. Stop or slow tight polling loops; prefer LIST/WATCH/informers where appropriate.
4. Verify whether the operation is safe to retry, especially mutating writes with side effects.
5. Emit metrics/error logs showing whether 429s cluster by client, endpoint, verb, or timestamp.

Conceptual retry pattern:

~~~text
attempt = 0
while attempt < MAX_ATTEMPTS:
    response = call_api()
    if response.success:
        return response
    if response.status != 429 and not response.is_transient:
        fail(response)
    delay = valid_retry_after(response) or bounded_exp_backoff_with_jitter(attempt)
    sleep(delay)
    attempt += 1
fail("retry budget exhausted")
~~~

This is illustrative pseudocode, not production code. For non-idempotent `CREATE` calls, blind retries can produce duplicate objects if the client loses the response after the server persisted the write. Use deterministic names where appropriate, desired-state sync patterns, and handle `409 Conflict` per operation type.

### 9.1. Distinguishing 429 from other signals

| Signal | Common explanation | How to investigate |
|---|---|---|
| Client logs "Waited … due to client-side throttling" | Client pauses itself via its own rate limiter | Check client QPS/burst, loop frequency, API call list |
| HTTP `429` | Server/gateway rejects due to limits; APF is one possibility | Response origin, APF rejection metrics, queues, priority level |
| HTTP `503` | Service temporarily unavailable, overloaded, or dependency failed; not necessarily APF | API server, LB, etcd, admission webhooks, logs |
| HTTP `504` or client timeout | Timeout at gateway/client or handler | Per-phase latency, queue wait, etcd/storage, network |
| HTTP `409 Conflict` | Object version or concurrent update conflict | Optimistic concurrency, `resourceVersion`, update logic |
| HTTP `403 Forbidden` | Authorization/RBAC or access policy denial | Subject, Role/ClusterRole, policy; cannot fix by raising concurrency |
| `watch closed` / reconnect | Watches close on timeouts, network drops, or compaction | Client reconnects, `resourceVersion`, watch/list behavior |

When seeing 429s, do not immediately raise `--max-requests-inflight` or alter priority levels. First confirm incoming request rate, load sources, which layer returns the error, and APF wait times.

## 10. Observing APF and API server health

### 10.1. Inspecting APF resources

Read-only commands:

~~~bash
kubectl get flowschemas
kubectl get prioritylevelconfigurations
kubectl describe flowschema <FLOWSCHEMA_NAME>
kubectl describe prioritylevelconfiguration <PRIORITY_LEVEL_NAME>
kubectl get flowschema <FLOWSCHEMA_NAME> -o yaml
kubectl get prioritylevelconfiguration <PRIORITY_LEVEL_NAME> -o yaml
~~~

Inspect `spec` and `status.conditions` where present, especially whether the FlowSchema references an existing priority level and is properly applied.

Do not assume a FlowSchema named `global-default` or a PriorityLevelConfiguration named `exempt` needs editing; built-in system objects are often required for APF to operate.

### 10.2. Useful metrics

If API server metrics access is permitted, look for version-appropriate metrics such as these common families:

| Metric or family | What it reflects | Operational question |
|---|---|---|
| `apiserver_request_total` | Request counts by labels like verb/resource/code, per endpoint | Are 429/5xx rising or are specific resources bursting? |
| `apiserver_request_duration_seconds` | Overall API request processing latency | Are p95/p99 climbing? Which verbs are slow? |
| `apiserver_flowcontrol_rejected_requests_total` | Requests rejected by APF | Which priority level/flow schema sees rejections? |
| `apiserver_flowcontrol_current_inqueue_requests` | Requests currently sitting in APF queues | Is there a sustained queue backlog? |
| `apiserver_flowcontrol_current_executing_requests` | Requests executing concurrently under APF | Is one group consuming heavy concurrency? |
| `apiserver_flowcontrol_request_wait_duration_seconds` | Time requests wait inside APF | Is the bottleneck queuing or downstream processing? |
| `apiserver_flowcontrol_nominal_limit_seats` or equivalent seat metric | Nominal/dynamic seat capacity exposed per version | Do shares and seat allocations match expectations? |
| etcd request latency, disk fsync, leader/quorum health | Control plane storage bottleneck | Is the API slow because etcd is slow? |

Exact names, labels, and availability vary by Kubernetes version. Verify live cluster metrics rather than building dashboards on assumed series.

If the account can read `/metrics`:

~~~bash
kubectl get --raw /metrics
~~~

This can return a very large payload and is RBAC-protected. In real environments, use configured Prometheus/Grafana or observability systems; filter only required series rather than pasting full `/metrics` dumps into tickets.

### 10.3. Reading metrics causally

Hypothetical investigation example:

- `apiserver_request_total{code="429"}` spikes.
- APF queues and wait times rise on the priority level serving shared tools.
- `LIST pods` requests from one operator fire at a high rate.
- Simultaneously API server CPU rises, while etcd latency stays normal.

Reasonable action: reduce the operator's `LIST` frequency, use informers/watches, configure sensible client QPS/burst, and check whether APF classifies that load source properly.

If queues remain low while `apiserver_request_duration_seconds` and etcd request latency rise together, investigate storage/etcd and API server resources before blaming APF.

**Do not compare raw counter totals directly between two snapshots**; use rates over time windows (`rate`/`increase`) and inspect exact labels. Never place user IDs, tokens, or high-cardinality values into dashboard labels.

## 11. Runbook: API server slow or returning excessive 429s

### Phase 1 — Confirm scope and impact

Record:

- When it began, which API endpoint, and which namespaces/resources are impacted.
- Whether controllers still reconcile; whether new Pods schedule and roll out normally.
- Whether errors occur across all API server instances or only one endpoint/zone.
- Whether 429s originate from the API server or an upstream gateway/load balancer.
- Whether GitOps rollouts, new operators, CronJobs, CI pipelines, or scaling spikes coincided.

Read-only checks when `kubectl` still responds:

~~~bash
kubectl get --raw /readyz
kubectl get --raw /livez
kubectl get nodes
kubectl get flowschemas
kubectl get prioritylevelconfigurations
~~~

`/readyz` and `/livez` provide API health signals per permissions and endpoint routing. Passing checks do not prove all workloads/controllers are healthy or that APF queues are empty.

### Phase 2 — Isolate where requests are throttled

1. Check client logs for "client-side throttling"; if present, do not assume APF is the culprit.
2. On HTTP 429: inspect responses, API server/APF rejection metrics, and timing.
3. If requests are slow without rejections: check queue wait duration and in-queue request counts.
4. If execution is slow: inspect request duration, admission webhook latency, etcd latency, CPU/memory, and networking.
5. If APF rejections concentrate in one level, trace which FlowSchemas feed it and which clients match.
6. If one instance is overloaded, verify load balancing and remaining instances' capacity.

**Never grant APF `Exempt` arbitrarily to a heavy client.** Exempting it may speed up that client's requests while slowing down controllers and kubelets.

### Phase 3 — Shed load at the source

Prefer low-impact mitigations:

- Pause or stagger non-critical polling jobs causing bursts.
- Cap concurrency of CI/CD pipelines calling the API.
- For operators, fix tight reconcile loops, set sensible client QPS/burst, and use informers/caches instead of continuous `LIST`s.
- Implement retry/backoff with jitter to avoid synchronized retry storms.
- Narrow `LIST` scope with namespaces, `fieldSelector`, or `labelSelector` where valid; use pagination and avoid fetching unneeded objects.
- Verify load-shedding effects via APF queues, rejection counts, and SLIs.

For workloads requiring `resourceVersion` consistency, adopting informers/watches must follow LIST/WATCH semantics and handle reconnects/compaction properly; avoid ad-hoc custom caches.

### Phase 4 — Adjust APF only with evidence

When FlowSchema/PriorityLevelConfiguration changes are truly warranted:

1. Map which requests currently fall into which groups using policy rules and metrics.
2. Evaluate impact on controllers, kubelets, scheduler, and critical system groups.
3. Choose minimal adjustments: tighter match rules, balanced shares, or queuing parameters for a specific group.
4. Test in an equivalent environment and keep rollback manifests/commits ready.
5. Roll out incrementally per control plane change procedures; observe before/after per instance.
6. Revert if wait times, 429s, or system SLIs worsen.

Default APF includes system-managed/recommended objects; modifying them can be overwritten by system controllers or introduce upgrade risks. Custom extensions should generally use separate, reviewed resources with narrow subjects.

### Phase 5 — Verify recovery

Conclude only with sufficient evidence:

- 429/5xx rates and queue wait times return to healthy levels.
- API p95/p99 latencies return within target thresholds.
- Controller reconciliation, workload rollouts, scheduler, and node health operate normally.
- Etcd and admission webhooks show no persistent errors or lag.
- Application SLIs and critical transactions face no control plane backlog.

An empty queue after shutting down all clients does not prove the cluster is healthy; confirm the system sustains real traffic and controllers have caught up with desired state.

## 12. Read-only lab: inspecting cluster APF

This lab **does not generate synthetic API bursts, modify system resources, or alter APF in production**. The objective is reading configs, tracing classification paths, and interpreting signals. On a dedicated sandbox cluster, you may optionally deploy the manifests from Section 8 per admin runbooks, though it is not required to complete the lab.

### Step 1 — Check supported API group

~~~bash
kubectl version --client
kubectl api-resources --api-group=flowcontrol.apiserver.k8s.io
kubectl get flowschemas
kubectl get prioritylevelconfigurations
~~~

Record actual FlowSchema names, priority levels, and API versions. If RBAC denies `get/list`, note the permission gap rather than bypassing controls. If the API group does not exist, verify cluster version and API server config with administrators; never apply `v1` manifests to a cluster not serving that API.

### Step 2 — Inspect one FlowSchema

~~~bash
kubectl describe flowschema <FLOWSCHEMA_NAME>
kubectl get flowschema <FLOWSCHEMA_NAME> -o yaml
~~~

Answer:

- What is `matchingPrecedence`? Which schemas have lower precedence values and match earlier?
- Are subjects users, groups, or ServiceAccounts?
- Which verbs, API groups, resources, namespaces, or nonResource URLs do the rules match?
- Which `priorityLevelConfiguration.name` does it point to?
- Does `distinguisherMethod` use `ByUser`, `ByNamespace`, or stay unset?

Remember a single rule can match broad request groups. Read all `subjects` and `resourceRules` rather than concluding from the first line.

### Step 3 — Inspect the linked PriorityLevelConfiguration

~~~bash
kubectl describe prioritylevelconfiguration <PRIORITY_LEVEL_NAME>
kubectl get prioritylevelconfiguration <PRIORITY_LEVEL_NAME> -o yaml
~~~

If `type: Limited`, note:

- `nominalConcurrencyShares`;
- whether `limitResponse.type` is `Queue` or `Reject`;
- if `Queue`, `queues`, `handSize`, and `queueLengthLimit`;
- lending/borrowing fields if present and supported by version.

If `type: Exempt`, explain why custom workloads should not be placed in an exempt group without impact review.

### Step 4 — Interpret two hypothetical scenarios

**Scenario 1:** an operator uses a ServiceAccount matching FlowSchema A, which points to a `Limited` level with `Queue`. Queue waits and 429s climb while core controllers remain healthy.

Analysis: the operator group is likely exceeding its relative capacity allocation; check QPS/verbs, polling logic, concurrency needs, and backoff. Do not assume the entire API server needs higher global limits.

**Scenario 2:** cluster-wide P95 API latency rises, APF queues stay low, and etcd read/write latency spikes simultaneously.

Analysis: the bottleneck likely sits in the storage path rather than APF itself. Investigate etcd resources, disk, and health before tuning FlowSchemas.

### Step 5 — Check metrics if permitted

In available observability tools, inspect APF inqueue, executing, rejected, and wait-duration metrics by priority level. If metrics are unavailable in your environment, complete the exercise by reading configs and reasoning through behavior; do not generate artificial load just to "see a 429."

**Expected outcome:** you can explain which FlowSchema and PriorityLevel match a given request, where it may queue, why HTTP 429 occurs, and what must be verified before altering configurations.

## 13. Examples of good vs. overloading clients

### 13.1. Burst-prone polling pattern

Pseudocode:

~~~text
while true:
    pods = list_all_pods_in_all_namespaces()
    process(pods)
    sleep(1 second)
~~~

If many operators do this concurrently, the API server processes massive `LIST` payloads, causing heavy serialization, CPU/network load, and potential etcd/storage pressure. Using APF to force queuing does not cure inefficient polling.

Reasonable improvements:

- Use shared informers/caches and `WATCH` to receive changes for relevant resources.
- Scope queries by namespace or selectors when logic needs only a subset of objects.
- Tune reconcile intervals, batching, concurrency, and client-side QPS/burst.
- On `WATCH` reconnects, re-sync with `LIST/WATCH` following `resourceVersion` rules.
- Keep sensible backoff and timeouts when the API server slows down.

### 13.2. When raising client QPS makes things worse

Suppose a client logs:

~~~text
Waited for ... due to client-side throttling, not priority and fairness
~~~

This message indicates the client is throttling itself. If operators raise QPS/burst for all clients at once, the server receives higher load, filling APF queues and triggering HTTP 429s. Examine why the workload needs more requests, batch sizes, and algorithm efficiency before raising client limits.

### 13.3. WATCH is efficient but not free

`WATCH` avoids repeated `LIST` polling, yet still carries costs for maintaining connections, streaming updates, cache memory, and reconnect storms. A controller opening duplicate watches or resetting from scratch repeatedly still creates load. APF also does not treat every `WATCH` as completely "free."

## 14. Common misconceptions

| Incorrect claim | Why it is wrong | Accurate understanding |
|---|---|---|
| "HTTP 429 means the API server is definitely out of CPU." | 429 can stem from queue/priority limits or gateways; CPU might not be maxed | Check the 429 source and APF/rejection metrics |
| "Nominal shares equal maximum QPS." | Shares represent relative nominal concurrency weights; requests have varying seat costs | Examine seats, request mix, and latency |
| "Increasing `queueLengthLimit` is always better." | Longer waits raise timeouts and build large backlogs | Monitor queue wait, 429s, and SLOs |
| "Putting a client in `Exempt` solves the issue." | Removes protection and risks overloading critical components | Reduce load at source; exempt only for clear system needs |
| "If RBAC allows it, APF won't block it." | RBAC checks permissions; APF allocates capacity | Two layers solve two different problems |
| "Every `WATCH` request holds one seat forever." | APF handles long-running watches specially | Check version docs/metrics; do not assume 1:1 forever |
| "APF load-balances across all API server replicas." | Flow control is enforced per instance | Inspect per-instance metrics and load balancing |
| "Just bump `max-requests-inflight`." | Bottlenecks may lie in etcd, webhooks, CPU, disk, or client polling | Measure the entire request path |
| "Client-side throttling means the server returned 429." | Client waits before sending; no 429 response exists | Check client logs and HTTP status codes separately |
| "APF protects data and prevents unauthorized writes." | APF is neither authorization/RBAC nor admission policy | Design security policies independently |
| "Editing one FlowSchema won't affect anyone else." | Broad rules or high precedence can capture critical traffic | Review subjects/rules across the whole cluster |

## 15. Checklist before modifying APF configuration

1. **Measurable goal:** reduce 429s, protect core controllers, or lower p99 API latency? Define concrete SLOs/SLIs.
2. **Load source evidence:** request counts, status codes, verbs, resources, clients, and timestamps; confirm errors are not from a gateway.
3. **Current classification:** which FlowSchema matches, its precedence, and which priority level receives the traffic.
4. **Capacity and seats:** shares, actual load, queued, rejected, wait duration; inspect multiple API server instances.
5. **Dependencies:** are etcd, admission webhooks, CPU/RAM/network, or workload controllers lagging?
6. **Client limits:** have polling, informers, batching, and retry/backoff already been optimized?
7. **Config risks:** could the rule accidentally match `system:authenticated`, kubelets/controllers, or vital built-in groups?
8. **Rollback plan:** pre-change manifests/commits, stop conditions, and observation dashboards.
9. **Authorization:** only responsible administrators apply cluster-scoped APF resources.
10. **Post-change verification:** API latency, 429s, queues, scheduler/rollouts, etcd, and application SLIs do not degrade.

## 16. Knowledge self-check

**Scenario A — Client slow from the start:** A CI tool prints "client-side throttling," yet the API server shows no 429s and APF queues remain low.

**Explanation:** the client is throttling its own call rate. Inspect request frequency, client QPS/burst, and batching; APF does not necessarily need changes.

**Scenario B — 429s concentrated on one group:** An operator continuously runs `LIST` on Pods. Rejections on the automation PriorityLevel rise, while system groups process normally.

**Explanation:** APF may be isolating the noisy source as designed. Reduce operator polling, check FlowSchema matching and retry/backoff, and only then evaluate capacity shares.

**Scenario C — Long queues without 429s:** Requests wait a long time and many clients time out.

**Explanation:** queuing reduces immediate rejections at the cost of higher end-to-end latency. Lengthening queues further can worsen timeouts; investigate execution duration and true capacity.

**Scenario D — Overly broad FlowSchema:** A new FlowSchema matches `system:authenticated` across all resources with high precedence (low number) pointing to a tiny `Limited` level.

**Explanation:** the schema can pull critical requests into a starved tier. Narrow subjects/verbs/resources, review precedence, and keep a rollback plan ready.

**Scenario E — Slow etcd:** API latency climbs, APF wait times stay low, and etcd disk fsync spikes.

**Explanation:** investigate etcd/storage first; APF cannot fix slow disks or quorum.

**Scenario F — Two levels with shares 20 and 80:** An operator assumes A always gets 20 req/sec and B always gets 80 req/sec.

**Explanation:** shares represent nominal concurrency weights, not QPS rate limits. Request seat cost, latency, borrowing/lending, and other levels determine actual throughput.

**Scenario G — Client gets 409:** A controller updates the same object using a stale `resourceVersion`.

**Explanation:** this is an optimistic concurrency conflict, not an APF 429. The controller should re-GET state and merge/retry appropriately toward desired state.

## 17. Operational principles to remember

1. **APF arbitrates API processing capacity; it does not replace client-side load management.** Optimizing polling/informers and retries always matters.
2. **`FlowSchema` answers "which requests"; `PriorityLevelConfiguration` answers "how they are served and queued."**
3. **Concurrency seats differ from QPS.** Shares are capacity weights and queues are temporary buffers; neither increases etcd or CPU throughput.
4. **Trace HTTP 429 to its source.** Distinguish client-side throttling, APF rejection, gateway limits, timeouts, and 409/503.
5. **Protecting the control plane comes first.** Overly broad FlowSchemas or granting `Exempt` to noisy clients can harm controllers and kubelets.
6. **Measure per API server instance and across the entire request path.** Combine APF metrics with API latency, etcd, admission, and workload impact.
7. **Make safe, reversible changes.** Read existing configs first, test in an appropriate environment, review, and compare before/after SLIs.

When operating Kubernetes around desired state, the API server must reliably serve both human operators and automated controllers. Understanding **request limits, APF classification, concurrency seats, and queuing/rejection** helps you resolve overload systematically, protect critical work, and keep the cluster converging safely.
