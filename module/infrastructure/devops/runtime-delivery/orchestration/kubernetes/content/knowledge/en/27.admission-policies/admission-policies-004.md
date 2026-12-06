# FailurePolicy, Timeout, and the Risk of Disrupting Cluster Operations

The Kubernetes API server is the entry point for requests to create, modify, and delete resources. Beyond identity authentication and RBAC checks, the API server can invoke **admission controllers** to enforce security policies, standardize metadata, check images, enforce quotas, or block non-compliant manifests before persisting changes. A well-designed admission policy protects the cluster; a broken webhook configured with too broad a scope, however, can render **many valid operations impossible**.

Imagine a validating webhook that inspects Pods before creation. The webhook runs as a Service inside the cluster. If the Service loses its endpoints, its TLS certificate expires, the backend processes slowly, or the network from the API server to the Service is blocked, the API server will not receive a valid response in time. At that point, the **`failurePolicy`** field decides whether to **reject the request due to the webhook invocation error** or **allow the request to proceed through the remaining steps**; the **`timeoutSeconds`** field bounds how long to wait for a single webhook call. Together, they create a trade-off between **policy safety** and **operational availability**.

In the **Admission and Policies** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this topic connects with mastering Kubernetes from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads per **desired state** and **safe operations**. A `Fail`/`Ignore` decision is not merely YAML syntax: it can affect Deployment rollouts, controller reconciliation, Jobs, HPA, incident response operations, and overall system recovery.

**After this lesson, you will be able to:**

1. Distinguish **authentication, authorization, admission**, and errors occurring before/after admission.
2. Explain mutating/validating admission webhooks, backend invocation behavior, latency bounds, and consequences when the backend is unavailable.
3. Distinguish `failurePolicy: Fail` from `failurePolicy: Ignore`; understand clearly that `Ignore` **does not bypass** a healthy webhook actively returning `allowed: false`.
4. Interpret `timeoutSeconds` (defaults and valid bounds) and how it differs from `kubectl` timeouts and request deadlines.
5. Assess the impact when webhooks match Pods, Deployments, Nodes, Namespaces, Leases, custom resources, or the scale subresource.
6. Identify webhook failure causes: TLS/CA, Service/EndpointSlice, DNS, nodes, NetworkPolicy, overload, upgrades, and deadlocks.
7. Design HA, rollouts, rollbacks, selectors, policy staging, observability, and break-glass procedures without disabling out-of-scope protections.
8. Compare webhook `failurePolicy` with `ValidatingAdmissionPolicy` using CEL without external service calls.
9. Practice **read-only** inspection of webhook configurations and send a benign **server-side dry-run** request in a sandbox namespace; without intentionally breaking webhooks or the API server.
10. Have a diagnostic runbook, production checklist, and review questions for evaluating admission changes.

## 1. Where Does Admission Sit in the API Processing Path?

```mermaid
flowchart TD
    CLIENT["kubectl / GitOps / controller / app"] --> TLS["API server: HTTPS & authentication"]
    TLS --> RBAC{"Authorization for request?"}
    RBAC -- "No" --> FORB["403 Forbidden due to permissions"]
    RBAC -- "Yes" --> MUT["Mutating admission: built-in + webhook"]
    MUT --> VAL["Validation: validating admission, schema/policy"]
    VAL --> STORE["Execute and store resource when valid"]
    MUT -. "Webhook error, timeout" .-> POLICY["failurePolicy: Fail or Ignore?"]
    VAL -. "Webhook error, timeout" .-> POLICY
    POLICY -- "Fail" --> ERROR["Request fails"]
    POLICY -- "Ignore" --> NEXT["Ignore failed webhook call and continue other checks"]
```

The diagram is a **conceptual** model, not an exact specification of every internal API server step. Kubernetes has many admission plugins, validation mechanisms, and request-type-specific paths. The key takeaway: **admission happens after authorization**, inspects request content, and can reject an operation even when the identity already holds the corresponding RBAC permission.

### 1.1. Three Non-Interchangeable Control Layers

| Layer | Question | Failure Example |
| --- | --- | --- |
| Authentication | Who is the client? Are credentials valid? | Invalid/expired token, authentication failure |
| Authorization | Is the identity allowed to perform the verb on the resource? | Not allowed to `create pods` in the namespace |
| Admission | For an already-authorized operation, does the object/request meet policy? | Pod uses unapproved image, misses required label, requests privileged |

A `kubectl auth can-i create pods -n team-a` command returning `yes` **does not guarantee** `kubectl apply` on a Pod will be accepted. Admission can still reject the Pod's configuration; quota/schema can also cause requests to fail in other checks.

### 1.2. Webhooks Are Not Background Controllers

An **admission webhook** is a synchronous point in the API request processing path. The API server calls the webhook over HTTPS and waits for an **`AdmissionReview` response** when a request matches its rules/selectors.

A **controller**, on the other hand, typically observes persisted state and reconciles asynchronously. For instance, the Deployment controller may accept a Deployment object and then attempt to create Pods; if an admission webhook blocks Pod CREATE, the Deployment still exists without new Pods. The controller may retry and record Events.

**Operational consequence:** a slow or unresponsive webhook makes **API server requests slow/fail**; it does not merely delay a policy report.

### 1.3. Mutating and Validating Webhooks

| Type | What Can It Do? | Risk on Error |
| --- | --- | --- |
| `MutatingWebhookConfiguration` | Returns JSONPatch to modify the object during admission; may be reinvoked per policy | Object fails to receive defaults/injection; or request fails due to webhook call error |
| `ValidatingWebhookConfiguration` | Returns allow/deny based on the request; does not modify the object | Policy bypassed if fail-open, or API operations blocked if fail-closed |

Webhooks can enforce security policies, inject sidecars, set default fields, or verify invariants. If a **mutating webhook** is used to add an attribute that a workload **must have to be secure**, `failurePolicy: Ignore` can let the object proceed **without that attribute** when the webhook errors. To avoid relying on a single mutation, consider independent validation, declaring mandatory values in GitOps manifests, and high-availability admission hardening.

## 2. AdmissionReview: Three Outcomes to Distinguish

A webhook is called with `AdmissionReview` data containing operation, resource, namespace, object (when applicable), `userInfo`, `dryRun`, and request details. The backend responds with a matching `AdmissionReview`.

### 2.1. Webhook Works and Returns `allowed: true`

```yaml
# Illustrative response snippet, not a Kubernetes object to apply.
apiVersion: admission.k8s.io/v1
kind: AdmissionReview
response:
  uid: "request-uid-from-api-server"
  allowed: true
```

The API server can proceed with processing. **`allowed` from this webhook does not guarantee** other admission webhooks or validations will allow it.

### 2.2. Webhook Works and Actively Returns `allowed: false`

```yaml
apiVersion: admission.k8s.io/v1
kind: AdmissionReview
response:
  uid: "request-uid-from-api-server"
  allowed: false
  status:
    message: "Image is not in the approved list"
```

This is a **valid denial decision by the webhook**. Even if the webhook is configured with **`failurePolicy: Ignore`**, the API server **does not** ignore a valid `allowed: false` response to let the workload proceed.

**Core rule:** `failurePolicy` handles **webhook invocation/evaluation errors**, not the "priority level" of a successfully delivered denial decision.

### 2.3. Webhook Fails to Deliver a Valid Response

Examples:

```text
API server → calls webhook HTTPS Service
   ├─ Service has no endpoints / connection refused
   ├─ TLS verification error / wrong CA bundle
   ├─ Webhook returns 5xx or invalid response
   ├─ Backend takes too long, exceeds timeout
   └─ Network path, DNS, routing, node/network error
```

When a request matches the webhook and the API server **receives no valid response**, `failurePolicy` decides:

- `Fail`: the request is rejected/fails.
- `Ignore`: **ignores the failed webhook call** and continues the processing path; other policies are still evaluated.

Specific error messages may read `InternalError`, `Timeout`, failed calling webhook, or other errors depending on timing and version. Do not deduce solely from an HTTP code; read the message including webhook name and cause.

### 2.4. Unmistakable Comparison Table

| Webhook Status | `failurePolicy: Fail` | `failurePolicy: Ignore` |
| --- | --- | --- |
| Valid response `allowed: true` | Request continues | Request continues |
| Valid response `allowed: false` | **Denied** | **Denied** |
| Service unreachable | **Request fails/rejected** | Skips failed webhook; request may continue |
| TLS/CA error | **Request fails/rejected** | Skips failed webhook |
| Timeout before response | **Request fails/rejected** | Skips failed webhook |
| Backend returns invalid response | Normally an admission call/decode error, subject to failure policy | Normally skips failed webhook per policy |
| Webhook does not match resource/operation/selector | Webhook not called | Webhook not called |
| Webhook matches and internal policy wants to deny | **Denied if returning valid allowed:false** | **Still denied** |

A request continuing after fail-open can still be blocked by **Pod Security Admission, ResourceQuota, another webhook, CEL policy, validation, or other API steps**. Thus `Ignore` does not mean "skip all admission".

## 3. `failurePolicy: Fail` — Preserves Policy, Increases Availability Dependency

For protective mandatory webhooks, `Fail` is often appropriate because if the policy cannot be evaluated, **requests must not escape that control**.

### 3.1. When Should `Fail` Be Preferred?

- The webhook enforces a **mandatory** security requirement for which the cluster has no fallback layer.
- Data/compliance regulations require **not creating objects when conditions cannot be verified**.
- Admission checks ServiceAccount/image/hostPath or tenant policies with high impact if bypassed.
- The operations team can ensure **HA webhook backends, proper timeouts, metrics, on-call coverage, and rollback**.

However, **`Fail` does not make a policy safe by itself**. If a webhook matches all Pods on a cluster while its backend has only one replica, deleting that Pod lets the webhook block **creating its own replacement Pod**.

### 3.2. Fail-Closed Can Become a Cluster-Wide Outage Point

```mermaid
flowchart LR
    P["Validating webhook matches CREATE pods, failurePolicy=Fail"] --> SVC["Webhook Service"]
    SVC -->|"No Ready endpoints"| ERR["Call failed / timeout"]
    ERR --> DENY["API server rejects Pod CREATE"]
    DENY --> CTRL["Deployment / Job / DaemonSet cannot create Pods"]
    CTRL --> REC["Rollouts, recovery, and workload scaling impacted"]
```

Actual impact depends on **`rules`/`operations`/`selectors`**; not every request in the cluster is blocked by default. If a webhook matches only `CREATE pods` in application namespaces, reading Pods still works, while rollouts or new Jobs in matching namespaces can stall.

### 3.3. What If the Webhook Itself Cannot Be Recreated?

Dangerous dependency cycle:

```text
Webhook Service loses all Ready Pods
             ↓
HPA/Deployment tries to create a new webhook Pod
             ↓
Webhook matches the new Pod itself + failurePolicy Fail
             ↓
API server calls the broken Service
             ↓
Webhook Pod CREATE is rejected
             ↓
Webhook cannot self-recover
```

Prevent this by **narrowing match scope**, designing rules to avoid blocking recovery paths, increasing backend availability, and maintaining governed break-glass procedures. Never turn "excluding the webhook namespace" into an exception for an entire tenant if RBAC lets the tenant move workloads there.

### 3.4. Is `Fail` the Default?

In modern admission webhook configurations, `webhooks[].failurePolicy` takes `Fail` or `Ignore` and **defaults to `Fail`** when omitted per API semantics. Due to defaulting and versions, best practice is to **declare it explicitly in production manifests and read back the object stored by the API server**.

If a broad-scope webhook omits `failurePolicy` because a developer assumes "it defaults to ignoring errors", that design mistake can disrupt the API.

## 4. `failurePolicy: Ignore` — Prioritizes Availability, Accepts Risk of Skipped Checks

`Ignore` is useful when a webhook is **best-effort** or webhook downtime must **not block core cluster operations**.

### 4.1. Cases to Consider

- The webhook only records supplemental info or provides non-essential functionality.
- Validation has another reliable independent enforcement layer, such as built-in admission, CEL policy, or deployment-source checks.
- Pilot rollout phase **collecting warnings** before blocking requests.
- Availability of API operations outweighs the security benefit of a non-mandatory check.

This is a **risk decision**, not a default of "set every webhook to Ignore so there's never an outage".

### 4.2. Example Where Fail-Open Weakens Security

Suppose a mandatory webhook verifies signed images:

```text
CREATE Deployment / Pod
   ↓
Webhook verifies image signature (failurePolicy Ignore)
   ↓
Webhook loses connectivity for 2 minutes
   ↓
Matching requests can proceed without signature verification
```

If **no independent enforcement mechanism** exists, workloads can be created during the window when checks were skipped. Auditing will need to identify which objects were admitted while the webhook was unhealthy and whether they must be re-evaluated or quarantined.

### 4.3. `Ignore` Does Not Mean Ignoring the Namespace Selector

A webhook is only invoked when a request **matches**. Two independent decisions:

1. **Scope:** `rules`, `namespaceSelector`, `objectSelector`, `matchConditions`, `matchPolicy`.
2. **When a call fails:** `failurePolicy` `Fail` or `Ignore`.

Never change `failurePolicy` to resolve a valid policy denial error. If the webhook is healthy and returns `allowed:false`, fix the manifest or the policy—do not flip `Fail` to `Ignore` expecting the request to pass.

### 4.4. FailurePolicy Must Align with the Consequences of Skipped Checks

A good question to ask:

> If the webhook is down for a period of time, **what kinds of objects could be created/modified/deleted unchecked**? Can the consequences be remediated via audit/scanning?

If the answer is "users could create privileged Pods or attach unauthorized sensitive data", fail-open is inappropriate unless other controls ensure the security objective.

## 5. `timeoutSeconds` — Bounding the Wait Time for One Webhook

`timeoutSeconds` belongs to each webhook inside `MutatingWebhookConfiguration` or `ValidatingWebhookConfiguration`:

```yaml
# webhooks[] fragment — NOT a standalone manifest.
- name: validate-images.policy.example.com
  failurePolicy: Fail
  timeoutSeconds: 3
```

The standard admission webhook API allows `timeoutSeconds` between **1 and 30 seconds**; the typical default is **10 seconds**. It bounds how long to wait for **one webhook call**, not a Deployment reconciliation cycle or Pod lifetime.

### 5.1. Which Call Is Measured by the Timeout?

```text
kubectl apply → API server → webhook HTTPS call
                             │
                             ├── DNS/Service/routing
                             ├── TLS handshake
                             ├── AdmissionReview handler
                             └── Response
                           timeoutSeconds
```

If the webhook fails to respond within the effective deadline, the API server handles it per `failurePolicy`. Request-level deadlines from the API server or client can cause a request to terminate earlier; therefore, **do not treat `timeoutSeconds` as a guarantee that a request will definitely wait exactly N seconds**.

### 5.2. Webhook Timeout vs. Request Timeout

| Duration | Subject | Meaning |
| --- | --- | --- |
| `webhooks[].timeoutSeconds` | One admission webhook call | Wait limit for the webhook |
| `kubectl`/SDK HTTP client timeout | Full or partial client request | Client may stop waiting before the server finishes |
| HPA/controller sync period | Periodic controller reconciliation | Not an admission timeout |
| Readiness/startup probe timeout | Container health check | Not directly an admission timeout |
| Network ingress/load balancer timeout | API → backend network path | Can cause independent connection failures |

Changing `kubectl --request-timeout` **will not fix** a broken webhook or invalid TLS. Increasing `timeoutSeconds` also **does not fix** an expired certificate and only makes requests fail **more slowly**.

### 5.3. Multiple Webhooks Can Accumulate Latency

Mutating admission webhooks can be called sequentially or **reinvoked** depending on configuration; validating webhooks can be executed in parallel by the API server. Thus, total latency:

- Does not depend on only **one** webhook.
- Cannot be calculated simply by multiplying webhook count by timeout for all requests.
- Can be affected by networking, backend latency, load, ordering, reinvocation, and request deadlines.

As a simplified illustration, if **three sequential webhook steps** each take nearly 2 seconds, total wait time for just those steps approaches 6 seconds, **excluding** API validation/storage. If validating webhooks run in parallel, impact may track closer to the slowest path than a simple sum.

### 5.4. Both Too Short and Too Long Timeouts Are Harmful

| Setting | Benefit | Risk |
| --- | --- | --- |
| Very short (e.g., 1 second) | Fails fast when backend dies | False timeouts during cold starts, network jitter, high load |
| Moderate, data-driven | Cuts tail latency and error wait times | Requires capacity planning, retry/backpressure, and SLOs |
| Very long (near 30 seconds) | Tolerates slower backends | API requests hang longer; many in-flight requests can cause congestion during incidents |

There is no single "right value for every webhook". For webhooks performing only simple local checks, measure handler and network p99 before picking 2–5 seconds. For backends calling slow external APIs, **avoid placing long external HTTP calls in the synchronous admission path** if they can be replaced with caches, policy snapshots, background reconciliation, or an appropriate async mechanism.

### 5.5. Timeout Is Not a Retry Strategy

An admission webhook **is not a queue worker**; do not assume the API server will continuously retry until an external service recovers. Clients/controllers may retry **API requests**, re-triggering admission, which is caller-level retry behavior requiring idempotent design.

A webhook performing a side effect upon receiving a request and then timing out before returning a response can cause **repeated side effects** when the client retries. Therefore, admission handlers should be short, **produce no out-of-scope side effects**, and properly use `sideEffects`/dry-run semantics.

## 6. Disruption Risk Depends on Webhook Match Scope

Not every failing webhook causes a cluster-wide outage. Impact is the product of:

```text
Impact ≈ Matched request scope
       × Dependency of operations on the webhook
       × failurePolicy / timeout / failure frequency
       × Recovery capability of controllers and infrastructure
```

This is a **qualitative model**, not a mathematical downtime formula.

### 6.1. Impact Table by Operation/Resource

| Webhook Match | When Fail-Closed and Backend Errors, Can Affect | Notes |
| --- | --- | --- |
| `CREATE pods` | Deployment/ReplicaSet/Job/DaemonSet creating new Pods; workload recovery | Controller objects may exist without creating Pods |
| `UPDATE pods` | Permitted updates to Pod spec/metadata | Do not assume all status updates also match; check subresources |
| `CREATE deployments` | Releasing new workloads | Direct Pods may not be blocked if rule only matches deployments |
| `UPDATE deployments` | Changing image/Pod template/metadata, rollouts | HPA scaling impact depends on whether `deployments/scale` matches |
| `CREATE/UPDATE jobs` | Creating/updating Jobs within permitted fields | Job controller and CronJobs can be impacted indirectly |
| `CREATE/UPDATE namespaces` | New namespaces or label/policy updates | Can affect onboarding and emergency setup |
| `DELETE namespaces` | Namespace cleanup workflows | Can block deletion when rules match DELETE |
| `CREATE/UPDATE leases.coordination.k8s.io` | Certain leader election/coordination | Does not block Leases if webhook doesn't match that resource/operation |
| `CREATE/UPDATE nodes` or node-related resources | Node management functions per request | Large blast radius; inspect authorizers and admission filters |
| `CREATE/UPDATE customresources` | Operator reconciliation and CRD-dependent apps | Can create a dependency loop with the operator itself |
| Broad `*/*` wildcards | Many varied resources and requests | Extremely hard to predict when webhook fails |

A rule `resources: ["pods"]` typically **does not automatically match `pods/status`** unless the subresource is listed. Likewise, HPA can send requests to `deployments/scale`, so read the **exact rules and operations** before claiming a webhook broke HPA.

### 6.2. Indirect Impact Exceeds Blocked Request Count

Example where a webhook only matches `CREATE pods`:

```text
Deployment currently has 6 Pods
       ↓
Node A fails, 2 Pods need recreation
       ↓
ReplicaSet controller sends Pod CREATE
       ↓
Fail-closed webhook times out
       ↓
Two replacement Pods are not created
       ↓
Ready replicas drop, Service has fewer endpoints
       ↓
Latency/5xx may rise even though remaining Pods stay up
```

Webhooks sit in the **control-plane write path**, so errors can prolong recovery from prior node failures or rollouts. An admission failure does not immediately kill already-running Pods, yet it can prevent Kubernetes from reaching **desired state**.

### 6.3. Webhooks Can Even Block the Rollback Path

When a Deployment rolls out a bad release, you plan to run `kubectl rollout undo`. If a webhook matches the required UPDATE/PATCH requests and is fail-closed, the rollback may **also be blocked**. If the webhook only matches Pod CREATE, the controller might accept the ReplicaSet revert yet still fail to create new Pods.

Thus, rollback plans must account for **whether the admission backend is healthy**, not just assume image-revert commands always work.

## 7. Designing Scope: Rules, Selectors, and matchConditions

A webhook only takes effect if a request **falls within its match scope** per configuration and API server logic.

### 7.1. Fields Worth Reviewing

| Field | Purpose | Misconfiguration Risk |
| --- | --- | --- |
| `rules[].operations` | `CREATE`, `UPDATE`, `DELETE`, `CONNECT`, or `*` | Catches operations not needing policy |
| `rules[].apiGroups` | API groups to check | Wildcards can sweep in CRDs/operators |
| `rules[].apiVersions` | Corresponding API versions | Version and `matchPolicy` affect compatibility |
| `rules[].resources` | Resource/subresource | `*` can include unexpected resources; subresources need separate review |
| `rules[].scope` | `Namespaced`, `Cluster`, or `*` | Accidentally applies to cluster-level resources |
| `namespaceSelector` | Filters by namespace labels where supported | User-editable namespace labels can open a bypass |
| `objectSelector` | Filters by old/new object labels per webhook semantics | Workload owners can alter labels to evade checks |
| `matchConditions` | CEL conditions on request/object/oldObject, if supported | Bad conditions can skip key requests or throw evaluation errors |
| `matchPolicy` | `Exact` or `Equivalent` | Equivalent API versions may match unexpectedly |
| `failurePolicy` | Fail or Ignore on call error | Security vs. availability trade-off |
| `timeoutSeconds` | Webhook wait limit | Slow requests or premature timeouts |
| `reinvocationPolicy` (mutating) | May reinvoke webhook if needed | Handler must be idempotent with no side effects |
| `sideEffects` | Declares side effects and dry-run capability | Dry-run may be rejected if inappropriately declared |

For cluster-scoped resources **other than Namespace**, `namespaceSelector` should not be treated as a reliable filter like it is for namespaced resources. Read exact Kubernetes semantics and set `scope`/rules accurately.

### 7.2. `namespaceSelector` Reduces Blast Radius but Is Not an Absolute Security Boundary

Example policy inspecting only labeled namespaces:

```yaml
# Illustrative webhooks[] fragment, do not apply.
namespaceSelector:
  matchLabels:
    admission.example.com/enforce: "true"
```

Benefit: allows rolling out across sandbox namespaces before expanding. However, if developers have `patch namespaces` and delete this label, they can bypass the check. For mandatory policies, **RBAC protecting namespace metadata** must accompany admission.

### 7.3. `objectSelector` Is Insufficient for Mandatory Security Policies

`objectSelector` relies on the object's labels. Labels are typically controlled by the object creator; if a policy only calls the webhook when an object carries `policy=enabled`, someone authorized to create Pods can simply **omit that label**.

Use `objectSelector` for **opt-in behavior**, testing, or clearly scoped workloads with independent validation. Do not rely solely on self-selected labels to enforce a policy banning privileged Pods.

### 7.4. MatchConditions Refine Filtering but Still Require Verification

CEL conditions can distinguish operations, namespaces, objects, and supported request attributes. They prevent unnecessary webhook calls on infrastructure resources, yet:

- A faulty expression can cause requests to be handled per `failurePolicy` on evaluation error under applicable conditions.
- A condition returning `false` causes the webhook **not to be called**.
- Must test CREATE/UPDATE/DELETE and necessary API versions/subresources.
- Do not make assumptions about attributes that can be null/absent.

**Accurate scope filtering systematically reduces outage risk**, though do not use `matchConditions` to hide webhook backend bugs.

### 7.5. Avoid Blocking the Self-Repair Loop

Resources sensitive to the recovery loop can include:

- Deployments/Pods/Services/EndpointSlices serving the webhook itself.
- Secret/ConfigMap/certificate objects the webhook needs to run.
- WebhookConfiguration or policy resources needing edits during an incident.
- Namespaces and resources supporting node/controller recovery.

No single list of "ignore all system namespaces" fits every organization. Design **narrow exemptions protected by RBAC and admission**, prefer backends independent of the resources they inspect, and keep an approved break-glass runbook.

## 8. The Webhook Call Path: Service, TLS, and Infrastructure Dependencies

### 8.1. A Service Does Not Equal Healthy Endpoints

Webhooks are normally registered via `clientConfig.service`:

```text
API server
  → Service DNS / internal service routing
  → Service port
  → EndpointSlice with backend addresses
  → Webhook Pod/container
  → TLS certificate + AdmissionReview handler
  → Response
```

Depending on the cluster, control-plane connectivity may traverse a dedicated network path, proxy, or provider mechanism. **Another Pod curling the Service successfully does not prove the API server can reach the webhook.**

### 8.2. Check Key Failure Points

| Component | Error Example | Symptom |
| --- | --- | --- |
| `Service` | Wrong namespace/name/port | API server reaches wrong/missing backend |
| `EndpointSlice` | No Ready endpoints | Webhook call refused/unavailable or timed out |
| Webhook Deployment/Pod | CrashLoop, NotReady, image pull failure | Loss of admission processing capacity |
| Node scheduling | No nodes/taints/resource quota | Webhook Pod Pending |
| TLS | Expired cert, wrong SAN, wrong CA bundle | X509 verification error |
| DNS/routing/API server egress | Cannot resolve/reach endpoint | Lookup/connect timeout |
| NetworkPolicy/firewall | Control plane → webhook path blocked | Timeout or connect error |
| CPU/memory/backend | Slow handler, OOM/restarts | P99 spikes, timeouts, 5xx |
| Out-of-cluster dependency | Webhook calls slow registry/OPA/cloud API | Admission latency tracks external service |

### 8.3. TLS Must Be Designed Around Service Identity

When using `clientConfig.service`, the backend certificate must match the hostname the API server expects from the Service info, and `caBundle`/trust must be configured accordingly.

Common mistakes:

- Webhook Deployment renames the Service without updating certificate SANs.
- CA bundle in WebhookConfiguration does not match the CA signing the backend cert.
- Cert expires and the rotation controller fails.
- TLS Secret rotates, yet the webhook server does not reload.
- One replica serves the new cert while another serves the old cert.

**Never set `insecureSkipTLSVerify` as a quick webhook fix**, and do not confuse cert verification errors with RBAC errors. When rotating certs/CAs, use a **trust transition plan** so the API server does not lose webhook connectivity.

### 8.4. A Single Replica Creates a Single Point of Failure

Critical fail-closed webhooks should consider:

- Multiple replicas with readiness probes checking actual admission processing capability.
- Pod anti-affinity/topology spread to avoid sharing one node/zone where feasible.
- Appropriate `PodDisruptionBudget` for voluntary disruptions, noting **PDBs do not protect against all failures**.
- Sufficient resource requests/limits to avoid prolonged CPU throttling or OOM.
- Proper `RollingUpdate` `maxUnavailable`, possibly `maxSurge`, and spare capacity.
- Carefully designed HPA/node autoscaling; **never make all webhook capacity depend on a scale-out the webhook itself blocks**.
- TLS/CA rotation, monitoring, and a clear owner/on-call rotation.

Multiple replicas still cannot withstand **common-mode failures** like a bad CA bundle, broken API server network route, or a bug in the same image. High availability must cover both **failure domains** and deployment lifecycles.

## 9. Side Effects, Dry-Run, and Idempotency

Webhooks receive inspection-only requests (server-side dry-run) alongside real requests. If a webhook sends emails, updates external systems, or creates extra resources upon receiving an `AdmissionReview`, dry-run API calls can accidentally trigger side effects.

### 9.1. The `sideEffects` Field

Common declarations:

| Value | Meaning | Impact on Dry-Run |
| --- | --- | --- |
| `None` | Webhook declares no side effects | Can be invoked during dry-run per API semantics |
| `NoneOnDryRun` | Webhook may have side effects on normal requests, **none** when `dryRun=true` | Webhook must handle the `dryRun` flag properly |
| Value/design unsupported for dry-run | Safety cannot be assured | API server may reject dry-run requests matching the webhook |

In modern `admissionregistration` v1 versions, valid values must follow the API schema; **do not rely on legacy `Unknown`/`Some` guidance for new configurations**. `sideEffects` is a **commitment from the webhook author**, not an automatic analysis by the API server blocking side effects.

### 9.2. Server-Side Dry-Run Still Passes Through Admission

```bash
# Use only with a sample ConfigMap in an approved sandbox namespace.
kubectl -n admission-failure-lab create configmap admission-probe \
  --from-literal=check=healthy \
  --dry-run=server -o yaml
```

The command can encounter the same webhook errors as a real request **if ConfigMap CREATE matches the webhook**. It does not store the target ConfigMap, yet still requires the API server, authorization, and matching admission.

**Dry-run is not a tool to simulate webhook outages.** If no webhook currently matches ConfigMaps, a succeeding command **does not prove** other webhooks are healthy.

### 9.3. Mutations Must Be Idempotent

A mutating webhook may be reinvoked when `reinvocationPolicy` and changes from other admission steps require reinvocation. A good handler must:

- Not add duplicate sidecars/volumes/labels across repeated calls.
- Only patch fields it truly owns.
- Return responses matching UID/request version.
- Bound processing time without infinite external waits.
- Not rely on an unguaranteed prior webhook ordering.
- Not create irreversible side effects when a request might be rejected later.

A webhook creating an external resource during Pod CREATE when the request is later blocked by another validating webhook can leave **orphan resources**. Therefore, in principle, admission handlers should focus on **object validation/mutation** rather than long business workflows.

## 10. Sample Webhook Configuration: Read Before Deploying

The following example illustrates **a structurally complete `ValidatingWebhookConfiguration`**; it **cannot be safely deployed verbatim** because it lacks a real webhook Service, TLS certificate, CA trust, handler, and owner. **DO NOT APPLY this sample manifest on any cluster.**

```yaml
# ILLUSTRATION ONLY — DO NOT kubectl apply.
# Requires a real Service and webhook server with tested TLS/AdmissionReview.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: demo-configmap-guard.example.com
webhooks:
  - name: validate-configmaps.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    failurePolicy: Fail
    timeoutSeconds: 3
    matchPolicy: Equivalent
    clientConfig:
      service:
        namespace: policy-system
        name: policy-webhook
        path: /validate
        port: 443
      # caBundle must be managed and provisioned from a real trust chain.
    namespaceSelector:
      matchLabels:
        admission.example.com/lab: "enabled"
    rules:
      - operations: ["CREATE", "UPDATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["configmaps"]
        scope: Namespaced
```

Key takeaways:

- `kind: ValidatingWebhookConfiguration` is a **cluster-scoped resource**. A mistake on this resource can affect multiple matching namespaces.
- `webhooks[].name` must be a DNS-style name compliant with webhook standards and is used for identification in logs/Events.
- `clientConfig.service` points to an HTTPS backend; the Service **does not exist** in this lesson, so never use the sample to induce failure modes on a cluster.
- `caBundle`, if configured, must hold the server's valid trust CA; never paste arbitrary certificates or skip TLS verification.
- `admissionReviewVersions: ["v1"]` indicates the `AdmissionReview` version supported by the server.
- `sideEffects: None` commits that the handler creates no side effects; **this must match the implementation**.
- `failurePolicy: Fail` means **matching ConfigMap CREATE/UPDATE requests fail if the webhook cannot return a valid response**.
- `timeoutSeconds: 3` bounds waiting per corresponding webhook call.
- `namespaceSelector` intentionally matches only **opt-in** namespaces; this label must be protected if used as a security policy scope.
- `rules` is limited to `configmaps`, not matching Pods, Deployments, or other CRDs.

### 10.1. What Changes If `Fail` Is Replaced with `Ignore`?

```yaml
# Configuration fragment for comparison only.
failurePolicy: Ignore
timeoutSeconds: 3
```

If the backend is unreachable, matching ConfigMap CREATE/UPDATE requests may be allowed by the API server to **continue through remaining checks**. If the backend is reachable and responds with a denial, the request is **still rejected**.

### 10.2. Logic Expression for Policy Choice

```text
IF security policy is mandatory
  AND no fallback enforcement layer exists
  AND webhook meets HA/monitoring/rollback standards
THEN consider failurePolicy = Fail

IF webhook only adds best-effort metadata
  OR failure mode is approved to allow bypass
THEN consider failurePolicy = Ignore

Always narrow rules, selectors, and timeouts using operational metrics.
```

This is a **decision framework**, not an automated rule. Policy severity, post-violation remediation capability, and blast radius govern the final choice.

### 10.3. Mutating Webhooks Carry Additional Risks

A `MutatingWebhookConfiguration` shares similar structural fields for `failurePolicy` and `timeoutSeconds`, plus optional `reinvocationPolicy`. Suppose a webhook normally injects a sidecar or certificate volume:

- `Fail` when the webhook breaks prevents Pods from being created, preserving the injection expectation.
- `Ignore` when the webhook breaks can create Pods **lacking the required sidecar/cert**, leading to runtime errors or lost security controls.
- If sidecar injection is mandatory, an independent validating policy can verify the final state, while avoiding **circular dependency** on the broken injector itself.
- Reinvocation can increase total duration and call count; handlers must be idempotent.

**Do not judge a mutating webhook solely by "Pods can still be created".** Inspect the post-admission Pod spec, readiness, and actual security posture.

## 11. ValidatingAdmissionPolicy/CEL vs. Webhook Network Errors

Kubernetes provides **ValidatingAdmissionPolicy (VAP)** using CEL to evaluate validations directly inside the API server, with **ValidatingAdmissionPolicyBinding** selecting scope and actions. This feature reached stable in modern Kubernetes releases (stable as of **v1.30**); always verify specific API resources and cluster configuration.

### 11.1. Architectural Comparison

| Factor | Admission Webhook | ValidatingAdmissionPolicy (CEL) |
| --- | --- | --- |
| Where it runs | HTTPS service outside the API server | Expression evaluated by CEL engine inside API server |
| Needs separate Service/backend | **Yes** | **No** |
| Network/TLS to admission service | **Yes** | **No** |
| Has `timeoutSeconds` for network calls | **Yes**, 1–30 seconds | **No webhook-style `timeoutSeconds`** |
| Has `failurePolicy` | Handles webhook call errors, timeouts, invalid responses | Handles policy evaluation errors per VAP semantics |
| Can mutate objects | Mutating webhooks can | VAP is **validation**, does not mutate |
| Conditions/expressions | Arbitrary backend logic | CEL per supported API schema and fields |
| Availability risk | Backend/service/TLS/network/dependencies | Expression errors, scope, API load/policy complexity |
| Active without binding | Configured webhook matches directly | VAP is not enforced without an applicable binding |

CEL policies **eliminate a webhook network dependency** for checks expressible in CEL. They **do not eliminate all admission outage risks**, since buggy validation logic or overly broad scope can still reject many valid operations.

### 11.2. `failurePolicy` in VAP Is Not a Network Timeout

In `ValidatingAdmissionPolicy.spec.failurePolicy`:

- `Fail`: **CEL/policy evaluation errors** can be treated as failures per configuration; when a binding uses `Deny`, errors can reject requests.
- `Ignore`: policy evaluation errors can be ignored.

This field **does not govern network timeouts to a webhook Service**, because VAP needs no webhook server. A CEL expression returning a **valid false** is a **validation violation**, distinct from an **evaluation error**. Rejection/warn/audit behavior is further governed by `ValidatingAdmissionPolicyBinding.spec.validationActions`.

### 11.3. VAP Example for Learning Structure — DO NOT APPLY to Shared Clusters

```yaml
# Explanatory example, cluster-scoped: DO NOT APPLY unless in a managed
# lab cluster with platform approval.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-configmap-team-label.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["configmaps"]
        scope: Namespaced
  validations:
    - expression: >
        object.metadata.labels != null &&
        'team' in object.metadata.labels
      message: "ConfigMap must have a team label"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-configmap-team-label-lab
spec:
  policyName: require-configmap-team-label.example.com
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        admission.example.com/lab: "enabled"
```

Explanation:

1. Policy defines rules and CEL expression **without calling a separate HTTPS backend**.
2. Binding selects labeled namespaces and actions `Deny` + `Audit`.
3. Expression returns false when ConfigMap lacks the `team` label using declared null handling.
4. `failurePolicy: Fail` relates to evaluation errors, not turning a false expression into a timeout error.
5. Policy/binding are cluster-scoped, so **never create them in production just for a lab**.

If using only `Warn` or `Audit`, enforcement differs from `Deny`; for the policy to actually reject requests, the binding needs the `Deny` action. When designing, adhere to the `validationActions` combinations allowed by the cluster's API version.

### 11.4. Where to Prefer CEL?

VAP fits:

- Checking presence/values of labels, annotations, or fields.
- Forbidding non-standard fields when all required info sits inside the object/request.
- Enforcing invariants expressible in supported CEL.

External webhooks may be required when:

- Integrating with a specialized policy service whose data is unavailable in the admission request.
- Performing mutation/injection that VAP cannot do.
- Logic exceeds current CEL/schema capabilities.

However, every external dependency added to the admission path must be evaluated for **latency, timeouts, `failurePolicy`, and DR**. Avoiding synchronous external calls is usually easier to operate.

## 12. Choosing `Fail`/`Ignore` Based on Risk Level and Fallback

### 12.1. Decision Matrix

| Policy Type | Typically Reasonable Option to Consider | Necessary Conditions |
| --- | --- | --- |
| Blocking privileged Pods/hostPath in untrusted tenants | **Fail** if webhook is mandatory layer; prefer adding independent PSA | Backend HA, narrow scope, break-glass |
| Blocking untrusted images | **Fail** if violations carry severe impact | Cache/trust chain, monitoring, and registry outage handling |
| Checking optional internal governance labels | Can use **Ignore** | Re-check pipeline and metadata backfill exist |
| Enriching annotations for reporting | Can use **Ignore** | Annotation is not the sole security requirement |
| Injecting mandatory sidecar proxy | **Fail** or independent verification | Prevent Pods running without proxy on error |
| Piloting new policy in sandbox namespace | Can use **Ignore** with audit/warn per suitable method | Clear label/namespace limits, no accidental expansion |
| Webhook operator needed for core recovery | Requires very careful design | Must not match its own recovery path or have rescue plan |

`Fail` is not always better than `Ignore`. For instance, if a reporting-label webhook is flaky, `Fail` on all Pod CREATEs can cause a major outage without meaningfully improving security. Conversely, using `Ignore` on a policy blocking dangerous privileges without a fallback layer is a major risk.

### 12.2. Measure Blast Radius Before Editing a Single Field

Ask and document:

1. Which **API groups, resources, subresources, operations** match?
2. Does it match `Namespace`, `Node`, `Lease`, operator custom resources, or objects serving the webhook?
3. How many namespaces/tenants are affected? Who can modify namespace/object labels?
4. If the webhook is down for 5 minutes, which requests fail/get skipped?
5. Will any new Pods/controllers/Jobs fail to be created during that window?
6. During node failure or upgrade, can the webhook recreate its own Pods?
7. Is there an independent control layer, or is the webhook a **single security control**?
8. Can requests **accepted during a fail-open window** be observed for re-checking?
9. Is there a runbook for expired certs or missing Service endpoints?
10. If a rollback is required, do operators have the right permissions and access paths?

### 12.3. Security Risk and Availability Risk Need Two Owners

Security teams typically favor **fail-closed**; operations teams favor not blocking cluster recovery. Both goals are valid.

A production decision must involve:

- **Security owner:** defines the impact if the policy is skipped.
- **Platform/SRE owner:** commits to webhook availability, SLOs, and on-call support.
- **Application owners:** know which workloads can be blocked by admission during release/scale.
- **Risk acceptance/exceptions:** clear approvers, expiration, and monitoring.

Do not use an indefinite hotfix to `failurePolicy: Ignore` to resolve outages, and do not flip `Ignore → Fail` across all resources without testing failover/timeouts.

## 13. HA, Rollout, Rollback, and Protecting the Rescue Path

### 13.1. Bootstrap: Deploy Healthy Backend Before Registering Webhook

A safe deployment sequence typically follows:

```mermaid
flowchart TD
    DESIGN["Review rules, security goal, failure policy, and timeout"] --> BACK["Deploy webhook backend + Service + TLS"]
    BACK --> READY{"Backend has Ready endpoints, valid cert?"}
    READY -- "No" --> FIX["Fix backend/trust/network; do not register webhook yet"]
    READY -- "Yes" --> TEST["Test AdmissionReview contract in sandbox"]
    TEST --> LIMITED["Register webhook with narrow scope, observe"]
    LIMITED --> CANARY["Canary namespace / test upgrades and failures"]
    CANARY --> EXPAND["Expand in waves per SLO and approval"]
    EXPAND --> MON["Metrics, alerts, rotation, audit, and rollback"]
```

**Do not register a fail-closed webhook pointing to a non-existent Service**, even if you plan to create the Service immediately afterward. With automation/generators, enforce dependency ordering and rollback capability during partial rollouts.

### 13.2. Upgrading Webhooks Without Breaking API Writes

An upgrade plan should include:

- Enough replicas to survive voluntary disruptions and one node failure per HA targets.
- Readiness reporting that **the backend can process `AdmissionReview` properly**, not just an open TCP port.
- Transitional cert/CA rotation, avoiding all replicas switching certs before the API server trusts the new CA.
- Handler supporting the active `AdmissionReview` version and request types.
- Stable API versions for Config and webhook; no reliance on removed legacy APIs.
- Controlled updates to webhook rules/selectors, avoiding sweeping scope changes in the same rollout as image/cert updates.
- Measuring p95/p99 latency, errors/timeouts, deny ratio, and impact on controller reconciliation.
- Prepared binary/policy/selector rollback tested in staging.

**PDBs do not insure against all failures**: OOMs, node errors, cluster networking loss, cert mismatches, or webhook bugs can render all replicas unusable despite a PDB.

### 13.3. Separate the Recovery Path from Policy If Needed

A broken webhook must not block itself from:

- Creating replacement Pods for the webhook Service.
- Updating TLS certs/Secrets/controllers issuing certs.
- Operations required for incident response per approved runbooks.

However, **overly broad exclusions** create permanent security holes. Designs must restrict:

1. **Platform-owned identities/namespaces/workloads**.
2. Permissions to create/edit workloads in exempted namespaces.
3. Change-control and audit channels.
4. Safeguards ensuring tenants cannot move themselves into exempted scope.

Policies based on namespace labels must control who can modify those labels.

### 13.4. Break-Glass Is Not "Quickly Delete the Webhook"

When fail-closed blocks a critical recovery operation, modifying the webhook configuration may be necessary **through the platform's incident process**. Thinking sequence:

1. Confirm which webhook matched the request and what error occurred.
2. Assess security impact of temporarily narrowing scope or switching to `Ignore`.
3. Prefer **fixing Service/backend/TLS/network** to preserve enforcement when feasible.
4. If an exception is needed, only authorized operators make a **minimal, temporary, ticketed, audited** change.
5. Set a clear review/rollback deadline, confirm admission resumes working, and scan objects created during the exception window.

**Do not include commands to bulk-delete `MutatingWebhookConfiguration`/`ValidatingWebhookConfiguration`** in application runbooks. Disabling admission cluster-wide can open the door to privileged workloads or non-compliant configs.

### 13.5. Recovering from Fail-Open Requires Post-Incident Audit

If an `Ignore` webhook failed to inspect requests for 10 minutes:

- Record the time window, webhook name, and matching namespaces/resources.
- Query audit events/object revisions from the affected window.
- Run compliance scans on new/modified resources, not just Ready ones.
- Notify the security owner to assess violations, remediation, and sensitive data.
- Restore approved policy settings once the backend is healthy.

**Availability preserved via fail-open does not mean zero risk exposure.**

## 14. Safe Lab: Reading Webhook Configurations and Server-Side Dry-Run

**Goal:** in a sandbox namespace, observe webhook `failurePolicy`/`timeoutSeconds` settings and execute a **ConfigMap CREATE dry-run** request to see whether admission participates. The lab **creates no new webhooks**, does not delete/modify `WebhookConfiguration`, does not break DNS/TLS/Service, and causes no outages.

### 14.1. Mandatory Prerequisites

- Approved kubeconfig context, preferably a **sandbox cluster**.
- Permission to read cluster-level webhook configurations **if granted**. If `Forbidden`, ask the platform team for non-sensitive metadata; **do not escalate your own privileges**.
- Dedicated sandbox namespace for testing ConfigMaps; permission to create a namespace if needed, or use an assigned namespace.
- Permission to `create configmaps` in the sandbox namespace for server dry-run.
- No active policy banning all ConfigMaps in the namespace or requiring unknown custom labels. If denied, read the reason; do not lower policies yourself.

### 14.2. Step 1 — Confirm Context and Permissions

```bash
kubectl config current-context
kubectl cluster-info

# Check permissions only; do not create/edit webhooks.
kubectl auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i create namespaces
```

If the two `list ...webhookconfigurations` checks return `no`, there is no need to stop the whole lesson. You can read the explanatory manifests and proceed with ConfigMap testing in your permitted namespace; do not pretend you audited the cluster configuration.

### 14.3. Step 2 — List Webhook Configurations (Read-Only)

**Only when granted read permission:**

```bash
kubectl get validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl get mutatingwebhookconfigurations.admissionregistration.k8s.io
```

View names and key fields without flooding the terminal with `caBundle`/metadata:

```bash
kubectl get validatingwebhookconfigurations.admissionregistration.k8s.io \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .webhooks[*]}{"  "}{.name}{" fail="}{.failurePolicy}{" timeout="}{.timeoutSeconds}{" svc="}{.clientConfig.service.namespace}{"/"}{.clientConfig.service.name}{"\n"}{end}{end}'
```

Similarly for mutating:

```bash
kubectl get mutatingwebhookconfigurations.admissionregistration.k8s.io \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{range .webhooks[*]}{"  "}{.name}{" fail="}{.failurePolicy}{" timeout="}{.timeoutSeconds}{" svc="}{.clientConfig.service.namespace}{"/"}{.clientConfig.service.name}{"\n"}{end}{end}'
```

If empty values appear in the output, check **defaulting**, schema, and the actual object returned by the API server. Some webhooks use `clientConfig.url` instead of a Service; `svc=/` alone does not prove misconfiguration.

### 14.4. Step 3 — Inspect Rules and Scope of a Specific Webhook

When authorized to inspect metadata for an identified configuration:

```bash
# Replace WEBHOOK_CONFIG_NAME with an actual name; do not run the literal placeholder.
kubectl get validatingwebhookconfiguration WEBHOOK_CONFIG_NAME \
  -o jsonpath='{range .webhooks[*]}{.name}{"\n"}{.failurePolicy}{"\n"}{.timeoutSeconds}{"\n"}{.rules}{"\n"}{.namespaceSelector}{"\n"}{.objectSelector}{"\n"}{end}'
```

Evaluate:

1. Which webhooks have `failurePolicy: Fail`?
2. Is `timeoutSeconds` explicitly set?
3. Does it match `CREATE pods`, `UPDATE deployments`, or other resources?
4. Does it match the namespace hosting the webhook backend itself?
5. Are there `*` wildcards on resources/API groups/operations?
6. Are there notable `namespaceSelector`/`objectSelector`/`matchConditions`?
7. Does any webhook use a remote URL on a network path managed outside the cluster?

**Do not modify webhook configs in the lab** even if you spot potential risks. Document and suggest a platform review.

### 14.5. Step 4 — Create or Select a Sandbox Namespace

If you have permission to create a namespace and `admission-failure-lab` has no owner:

```bash
kubectl create namespace admission-failure-lab

kubectl auth can-i create configmaps -n admission-failure-lab
kubectl auth can-i get configmaps -n admission-failure-lab
```

If unable to create a namespace, pick your dedicated assigned namespace and substitute its name in all subsequent commands. **Do not attach opt-in labels for new security webhooks yourself**, and do not alter labels on system/production namespaces.

### 14.6. Step 5 — Compare Client Dry-Run and Server Dry-Run

**Client-side dry-run** normally constructs the object locally and **does not send a CREATE request for server admission evaluation**:

```bash
kubectl -n admission-failure-lab create configmap admission-probe \
  --from-literal=purpose=healthcheck \
  --dry-run=client -o yaml
```

**Server-side dry-run** sends the request to the API server, exercising applicable authorization/admission without **persisting the target ConfigMap**:

```bash
kubectl -n admission-failure-lab create configmap admission-probe \
  --from-literal=purpose=healthcheck \
  --dry-run=server -o yaml
```

If the server accepts it, expected output shows a ConfigMap with:

```yaml
# Expected structural excerpt, NOT live cluster output.
kind: ConfigMap
metadata:
  name: admission-probe
data:
  purpose: healthcheck
```

**A passing server dry-run only proves the sample request's evaluation path succeeded**, not that all webhooks are healthy; webhooks not matching ConfigMaps are not called.

If server dry-run fails with webhook timeout/service unavailable, read the **webhook name** and matching rules. If rejected for missing labels/resources, it may be a **valid deny**. If `Forbidden` due to RBAC, that is an authorization error. **Never change `failurePolicy` just to force the lab to pass.**

### 14.7. Step 6 — Confirm the ConfigMap Was Not Created

```bash
kubectl -n admission-failure-lab get configmap admission-probe \
  --ignore-not-found
```

If the command prints nothing, this is the expected outcome because both creations used dry-run. If a ConfigMap with the same name already existed beforehand, do not delete it arbitrarily; choose an unused lab name in your dedicated namespace.

### 14.8. Step 7 — Verify the Webhook Backend If Permitted to Observe

**Only for a webhook Service/namespace identified from the configuration and with an account permitted to read it:**

```bash
# Replace WEBHOOK_NS and WEBHOOK_SERVICE with verified names from clientConfig.service.
kubectl -n WEBHOOK_NS get service WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get pods -o wide
```

Check Ready endpoints, replica count, and controller Events, but **do not treat networking from an ordinary Pod as equivalent to networking from the API server**. Only designated operators should inspect TLS certificates, webhook logs, metrics, node routing, or caBundle/cert rotation.

### 14.9. Step 8 — Clean Up Self-Created Namespace

Because the lab only used dry-run, **there is no new ConfigMap to delete**. Delete the namespace only if **you created it yourself and confirmed it contains no other users' resources**:

```bash
kubectl delete namespace admission-failure-lab
```

**Do not delete/edit `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration`, or cluster-scoped admission policies to "clean up the lab"**. Do not create a mock webhook pointing to a non-existent Service to simulate failure; that operation can block real API writes.

### 14.10. Paper Analysis Exercise Instead of Causing an Outage

Suppose a webhook matches `CREATE configmaps` in the lab namespace, with `timeoutSeconds=3`:

| Paper Simulation Scenario | `Fail` | `Ignore` |
| --- | --- | --- |
| Webhook returns `allowed:true` in 50ms | Request continues | Request continues |
| Webhook returns `allowed:false` in 50ms | Rejected | Rejected |
| Webhook loses endpoints before request | Request fails | Request may continue |
| Webhook times out after 3s | Request fails | Request may continue |
| Namespace does not match selector | Webhook not called | Webhook not called |

**The simulation is conceptual**—do not execute fault injection, shut down Services, or break TLS for real. Any fault-injection tests on fail-closed admission belong only in an approved chaos engineering plan on a dedicated cluster with strict isolation and rollback.

## 15. Troubleshooting: Webhook Timeouts and Rejected Requests

| Symptom | Possibility | Check and Remediation |
| --- | --- | --- |
| `failed calling webhook` | Backend/TLS/network/Service error | Read webhook name, `failurePolicy`, endpoints, and logs per permissions |
| `context deadline exceeded` or timeout | Slow backend, network timeout, request deadline | Inspect API/webhook latency, timeout, queues, and dependencies |
| `no endpoints available` | Service has no Ready backend | Service selector, EndpointSlice, Pod readiness/scheduling |
| `x509: certificate signed by unknown authority` | Wrong CA bundle, wrong trust chain | Certificate/CA rotation with owner; do not skip TLS verification |
| `certificate has expired` | Expired cert | Restore planned rotation, add expiry alerting |
| `certificate is valid for ... not ...` | SAN/hostname does not match Service | Fix cert and `clientConfig` per process |
| Backend returns 5xx | Handler crash, overload, dependency error | Webhook logs, memory/CPU, downstream, SLOs |
| Webhook returns valid `allowed:false` | Policy actively rejected it | Fix violating object/policy per change process |
| `failurePolicy: Ignore` yet request still 403 | Valid webhook deny, authz/other admission | Distinguish call error from deny; read error reason |
| `can-i create pods=yes` yet Pod denied | Authorization differs from admission | Read admission message, Pod spec, and webhook |
| Deployment created, no Pods | Webhook matches Pod CREATE or PSA | Read ReplicaSet Events, Pod CREATE errors |
| Rollout/rollback stalled | Webhook matches update/create in rollout path | Identify exact operations/subresource/rules |
| HPA raises desired, replicas stay flat | Webhook matches Pod CREATE, other scheduler/quota | HPA status, ReplicaSet Events, Pod errors |
| HPA patch/scale fails | Webhook may match `deployments/scale` or RBAC | Check exact API request/subresource |
| Only namespace A blocked | Matching `namespaceSelector`/labels/policy | Check labels and label-editing permissions |
| All Pod CREATE requests slow | Broad webhook match, slow backend | Admission p99 metrics, scope, timeout |
| Dry-run rejected due to `sideEffects` | Webhook dry-run declaration/design incompatible | Fix webhook contract; do not send side-effecting requests |
| VAP policy returns evaluation error | CEL null/type/params/match errors | Inspect VAP/binding/`failurePolicy`/`validationActions` |
| Only some webhook replicas fail TLS | Skewed cert rollout | TLS secret reload/cert consistency and readiness |
| Mutating injection missing sidecar | Webhook `Ignore` on backend loss, selector miss | Check post-admission Pod spec, failure window |
| Namespace cannot be deleted | Webhook matches DELETE, finalizers, other controller | Distinguish admission error from namespace finalization |
| Webhook matches its own Pods | Self-blocking dependency cycle | Identify scope, owner, governed break-glass plan |

### 15.1. Runbook Step 1 — Identify the Failing Request

Record **without tokens/Secrets**:

```text
Timestamp:
Cluster/context:
Client identity:
Operation: CREATE / UPDATE / DELETE / CONNECT
API group/version/resource/subresource:
Namespace, object name:
Webhook name in error (if any):
FailurePolicy, timeoutSeconds:
Sanitized HTTP/status/message:
```

**Do not edit the webhook config immediately.** Determine first whether the request matched the webhook, whether the backend returned a deny, or whether a call error genuinely occurred.

### 15.2. Runbook Step 2 — Classify the Error

```text
401 / token/credential → Authentication
403 from RBAC          → Authorization
allowed:false          → Valid policy deny
failed calling webhook / timeout / x509 → Admission dependency
Pod Pending            → Scheduler/quota/PVC/taints after admission
Pod CrashLoop          → Runtime/app/sidecar after object creation
```

Do not change `failurePolicy` to fix `ImagePullBackOff` or RBAC `Forbidden` unrelated to admission.

### 15.3. Runbook Step 3 — Inspect Configured Policies

```bash
# Use only when granted permission to read webhook configurations.
kubectl get validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl get mutatingwebhookconfigurations.admissionregistration.k8s.io

# Check whether namespace matches selector.
kubectl get namespace admission-failure-lab --show-labels
```

If lacking read permissions, ask the platform team to inspect matching and policies. Do not use impersonation or another operator's token to bypass RBAC.

### 15.4. Runbook Step 4 — Backend and Networking

Once the target Service is identified:

```bash
# Substitute WEBHOOK_NS / WEBHOOK_SERVICE from a verified source.
kubectl -n WEBHOOK_NS get svc WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get endpointslices.discovery.k8s.io \
  -l kubernetes.io/service-name=WEBHOOK_SERVICE
kubectl -n WEBHOOK_NS get pods -o wide
kubectl -n WEBHOOK_NS get events \
  --sort-by=.metadata.creationTimestamp
```

Verify Service selector/port, EndpointSlice ready endpoints, Pod readiness, startup failures, node topology, API server network path, and TLS trust. Inspect logs/metrics strictly within your operational role, avoiding printing request bodies containing Secrets or credentials.

### 15.5. Runbook Step 5 — Respond Without Weakening Security Boundaries

1. If the webhook **validly denied**, fix the manifest or follow the exception process.
2. On backend outage, prioritize **restoring the backend/Service/TLS/capacity**.
3. If requests are slow, measure latency before increasing timeouts; check dependencies and caching.
4. If policy matches too broadly, design narrower scope and test per namespace.
5. If recovery is self-blocked, activate the **platform's break-glass runbook** rather than deleting all webhooks.
6. After recovery, audit requests that failed open, roll back temporary changes, and write an incident review.

## 16. Monitoring and SLOs for Admission Webhooks

### 16.1. Measure Latency on Both Sides

**From the API server:**

- Admission webhook processing duration by type/operation, p50/p95/p99.
- Call error rate, timeouts, and rejections (policy vs. call error).
- Rate of API requests blocked/allowed by webhook name.
- Impact on API write latency, controller workqueues, and rollout times.

**From the webhook backend:**

- QPS, concurrency, queue delay, and handler latency.
- Call counts returning allowed/denied/error.
- HTTP 5xx, TLS handshake errors, pod restarts/OOMs.
- Ready replicas, EndpointSlice endpoint count, CPU throttling.
- External dependency latency and circuit breaker/cache hit ratios.

In some Kubernetes/monitoring versions, API server webhook metrics have names like `apiserver_admission_webhook_admission_duration_seconds` and `apiserver_admission_webhook_rejection_count`. **Verify exact names, labels, and availability on your actual cluster** before building dashboards/alerts; do not assume a metric exists on every managed control plane.

### 16.2. Essential Alerts

| Signal | Meaning |
| --- | --- |
| Fail-closed webhook has no Ready backend | Immediate risk of blocking matching requests |
| Sudden spike in timeouts/call errors | Backend/network/TLS or resource pressure |
| P99 admission latency exceeds SLO | API writes and controller recovery may slow down |
| Unusual spike in policy rejections | Bad rollout or overly restrictive policy update |
| Fail-open events increasing | Policy skipped on call errors; post-check required |
| TLS certificate nearing expiry | Prevent outage from failed rotation |
| Broad webhook config change | Risk of unreviewed blast-radius increase |
| Webhook Ready Pods drop in a zone | Loss of redundancy, potential impending outage |
| Deployment Pending due to blocked Pod CREATE | Outage spreading from admission to app availability |

Do not alert on every `allowed:false` as an infrastructure error. A healthy policy webhook rejects invalid manifests; distinguish **expected denies** from **call failures**.

### 16.3. SLOs and Error Budgets

A critical webhook should have explicit targets for:

- **Availability** of admission requests, separating valid policy denials from backend failures.
- **Latency** p99 of the webhook and overall API write impact.
- **MTTR** when losing endpoints or encountering TLS errors.
- **Recovery coverage:** can the webhook and its dependencies be rolled out while the webhook is failing?
- **Policy coverage:** fraction of requests supposed to be checked that failed open.

If monitoring only tracks "Service has 2 Ready Pods", it can still miss a handler returning 500, TLS mismatch at the API server, or false-positive denials.

### 16.4. Evidence for Post-Incident Review

During an admission incident:

```text
T0: rollout/webhook change/node failure
T1: API call errors or latency start climbing
T2: webhook backend degraded/timeout
T3: Deployment/Job/CI/HPA shows impact
T4: backend/CA/routing restored or approved exception applied
T5: latency/rejections return to baseline
T6: security audit of fail-open window, baseline restored
```

Record timestamps, webhook names, operations, scope, and affected request counts; avoid pasting raw `AdmissionReviews` containing Secrets/PVC/Pod env vars or credentials into public tickets.

## 17. Pre-Production Webhook Checklist

1. **Define the goal:** is the webhook for security enforcement, mandatory defaulting, or best-effort metadata?
2. **Set `failurePolicy` explicitly:** `Fail` or `Ignore` based on consequences when the backend is unhealthy.
3. **Understand `Ignore` accurately:** it does not bypass a valid `allowed:false` response.
4. **Choose `timeoutSeconds` from data:** 1–30 seconds, balancing p99 with failure wait time.
5. **Narrow `rules`:** only strictly needed operations/API groups/resources/subresources.
6. **Narrow scope:** prefer explicit namespaces/workloads; never use unreviewed wildcards.
7. **Protect namespace labels:** users must not be able to remove selector labels to evade mandatory policies.
8. **Evaluate `objectSelector`:** do not use tenant-controlled labels as the sole protection.
9. **Test `matchConditions`:** verify null fields, `apiVersions`, errors, and skip behavior.
10. **Check self-recovery path:** does the webhook block its own Pods/Service/TLS Secret/controller?
11. **Provide multiple replicas and proper topology**, with capacity for rollouts and one failed domain.
12. **Readiness reflects real health**, not merely an open TCP port.
13. **Safe TLS/CA rotation**, clear cert ownership, and pre-expiry alerts.
14. **Verify network path from API server** to Service across firewalls/CNI.
15. **Avoid direct synchronous calls to slow dependencies** in the request path when caches/local policies suffice.
16. **Correct `admissionReviewVersions`**, `sideEffects`, response UID, timeout, and handler idempotency.
17. **Honest dry-run support:** produce no side effects on dry-run requests.
18. **Test allow/deny/call errors** in an isolated environment; never fault-inject production.
19. **Distinguish mutating and validating**, especially consequences if injection is skipped.
20. **Consider `ValidatingAdmissionPolicy`/CEL** for validations executable directly inside the API server.
21. **Phased rollout:** backend first, narrow scope, canary, metrics, then expand.
22. **Test controller flows:** Deployment rollout/undo, Jobs, namespaces, custom resources, and scale when matched.
23. **Configure monitors/alerts:** latency, timeouts, call failures, rejections, backend replicas/Ready endpoints.
24. **Protect webhook config write permissions:** only platform operators/CI update cluster-scoped resources.
25. **Design approved break-glass procedures**, rather than routinely deleting webhooks cluster-wide.
26. **Maintain a fail-open post-audit plan:** inspect objects admitted during webhook failures.
27. **Test policies during cluster upgrades**, as admission API/match semantics may evolve.
28. **Evaluate interactions across webhooks:** ordering, reinvocation, side effects, and cumulative latency.
29. **Track error budgets and incident response:** align security, SRE, and application owners.
30. **Document risk decisions:** why `Fail`/`Ignore`, timeout, scope, SLO, and review date were chosen.

## 18. Scenarios and Self-Check Questions

### 18.1. Scenario A — Image Signature Webhook Dies Mid-Rollout

A validating webhook uses `failurePolicy: Fail` and matches `CREATE pods` in app namespaces. Its backend has no Ready endpoints.

**Questions:** Will `kubectl get pods` necessarily fail? Can a new Deployment create Pods? Should you switch to `Ignore` right away?

**Hint:** `GET` normally does not go through `CREATE` admission webhooks, so reads can keep working. However, Pod CREATEs are blocked and rollouts/replacements stall. Inspect backend, Service/EndpointSlices, TLS, and rules; restore the backend first. Switch to fail-open only if approved by the security owner with a post-audit/scan plan.

### 18.2. Scenario B — Webhook Denies Despite `Ignore`

A developer sets `failurePolicy: Ignore` and receives `Forbidden: image not allowed` immediately upon applying a Pod.

**Question:** Is `Ignore` broken?

**Hint:** No. When the backend returns a valid `allowed:false` response, the API server still rejects. `Ignore` only applies to errors calling/evaluating the webhook.

### 18.3. Scenario C — 30-Second Timeout Freezes Operations

A webhook checks metadata by calling a slow external API. Some backend requests take 20–25 seconds; the webhook sets `timeoutSeconds: 30` and `Fail`.

**Question:** Why is increasing the timeout not the solution?

**Hint:** It holds requests and resources open, driving prolonged latency; when the backend dies completely, requests wait much longer before failing. Reduce external network dependencies, add caching, HA, capacity, SLO-based deadlines, and consider CEL for simple validations.

### 18.4. Scenario D — Webhook Blocks Its Own Recovery

A webhook matches all Pod CREATEs with `Fail`. Its single Pod is deleted; the controller cannot create a replacement Pod.

**Question:** Where is the dependency cycle and what design change is needed?

**Hint:** The API server calls the very webhook whose backend is down while the controller attempts to create the new webhook Pod. Add safe scope/exemptions for recovery paths, RBAC protecting those exemptions, multiple replicas, topology spread, and a break-glass runbook.

### 18.5. Scenario E — VAP CEL Returns False, `failurePolicy: Ignore`

A `ValidatingAdmissionPolicy` has an expression checking a required label; the expression runs cleanly and returns false. Its Binding uses `validationActions: ["Deny"]`. The policy sets `failurePolicy: Ignore`.

**Question:** Will the request be created?

**Hint:** No. `Ignore` handles evaluation errors, not valid false validations when the action is `Deny`.

### 18.6. Scenario F — No Pods Created Though Deployment Was Stored

A webhook matches only `CREATE pods`; GitOps applies a Deployment successfully, yet ReplicaSet Events record webhook call failures.

**Question:** Why do no new Pods appear?

**Hint:** Admission blocked the controller's Pod CREATE requests without necessarily blocking Deployment CREATE. Check webhook Pod rules, backend, ReplicaSet Events, and rollout status.

### 18.7. Scenario G — Namespace Selector Uses a Self-Editable Label

A security webhook matches only namespaces labeled `security/enforce=true`. An app team has `patch namespaces` and deletes the label before creating Pods.

**Question:** Is the policy still a trustworthy security boundary?

**Hint:** Insufficient. Labels are controlled by principals permitted to edit the namespace, opening a bypass path. Use RBAC to protect namespace metadata, enforce admission without relying on tenant-editable opt-ins, and review policies.

### 18.8. Self-Check Questions

1. Does admission run before or after authorization in the API request path?
2. How do mutating webhooks differ from validating webhooks regarding object modification?
3. What are the two primary values of `failurePolicy`, and what is the typical default?
4. If a webhook returns a valid `allowed:false`, does `failurePolicy: Ignore` let the request proceed?
5. If a webhook has no Ready endpoints and `failurePolicy: Fail`, what happens to matching requests?
6. Under the same failure with `Ignore`, does the API server skip all admission?
7. What are the minimum and maximum `timeoutSeconds` values allowed by Kubernetes `admissionregistration` v1?
8. What is the typical default timeout in seconds when unspecified?
9. Is `timeoutSeconds` the deadline for a single webhook call or for the entire client request?
10. Does increasing the timeout fix a certificate SAN mismatch?
11. Why can multiple mutating webhooks add latency through sequential calls or reinvocation?
12. Why can a webhook matching only Pod CREATE still cause Deployment rollouts to fail?
13. Do `GET/LIST` resource calls necessarily pass through a `CREATE pods` webhook?
14. When HPA adjusts replica count, which subresources must be checked for webhook matching?
15. How can `namespaceSelector` be evaded if tenants can edit namespace labels?
16. Why should `objectSelector` not be the sole defense for mandatory security policies?
17. What dependency loop risk does a `Fail` webhook matching its own backend Pods create?
18. What does `sideEffects: NoneOnDryRun` require a handler to do?
19. How does server-side dry-run differ from client-side dry-run regarding admission?
20. Why does a successful ConfigMap server dry-run not prove every webhook on the cluster is healthy?
21. What are the roles of `clientConfig.service` and `caBundle` in the API server → webhook path?
22. What errors can occur if a Service exists yet has no Ready EndpointSlices?
23. Why doesn't scaling replicas fix a wrong CA bundle shared across all replicas?
24. Does VAP/CEL require a separate HTTPS webhook Service?
25. Which type of error does `failurePolicy` in VAP handle?
26. When a CEL expression validly returns false and its binding uses `Deny`, does `Ignore` skip that denial?
27. Why does a validating policy without a matching binding fail to enforce as expected?
28. Name three things to complete before registering a production fail-closed webhook.
29. Name two security consequences if a webhook fails open during an outage.
30. Name two availability consequences if a fail-closed webhook has an unhealthy backend.
31. Why monitor both admission latency and Ready Pod/rollout status?
32. Why should you not delete all `ValidatingWebhookConfigurations` on a webhook call error?
33. When dry-run fails due to a valid admission policy denial, should you change `failurePolicy`?
34. How do you distinguish 401/403 RBAC errors from webhook TLS timeout errors?
35. After a fail-open period, why is a post-incident audit of objects required?

**Answer Hints:** (1) After authorization. (2) Mutating can patch objects; validating only allows/denies. (3) Fail/Ignore, normally defaults to Fail. (4) No. (5) Matching requests fail. (6) No, only skips the failing webhook and continues other checks. (7) 1–30 seconds. (8) 10 seconds. (9) One webhook call; other deadlines may terminate earlier. (10) No. (11) Cumulative duration/reinvocation. (12) Controller Pod CREATE is blocked by admission. (13) No. (14) Exact resource/subresource, e.g., `deployments/scale` if matched. (15) Modify/delete opt-in labels. (16) Object labels may be controlled by the creating principal. (17) Controller cannot recreate webhook Pods while webhook is down. (18) Produce no side effects when `dryRun=true`. (19) Server dry-run reaches API server and admission; client dry-run does not traverse the server creation path. (20) Only tests matching requests, not all webhooks. (21) Identifies backend Service and TLS trust. (22) Unavailable/timeout/connect errors. (23) Cert/trust error is common across all backends. (24) No. (25) CEL policy evaluation errors, not webhook networking. (26) No. (27) Binding selects policy/actions/scope. (28) Healthy backend+TLS, HA/readiness, reviewed scope/timeout/rollback. (29) Requests skip policy checks; non-compliant objects enter cluster. (30) Writes blocked, rollouts/recovery stalled. (31) Measures both control-plane and workload impact. (32) Widens security gaps and affects all tenants; fix root cause instead. (33) No, fix manifest/violation or follow exception process. (34) Inspect exact API error/message, webhook name, credentials, Service/TLS, and RBAC. (35) Identify objects admitted while policy wasn't enforced and remediate violations.

**Takeaway:** **`failurePolicy` and `timeoutSeconds` are two controls that directly affect the availability and security of the Kubernetes API write path.** `Fail` rejects matching requests if the webhook errors/times out, preserving enforcement intent yet risking disruptions to rollouts, Jobs, and workload recovery; `Ignore` skips **webhook call errors** to favor availability while never skipping a valid `allowed:false` response, potentially opening a policy-bypass window. `timeoutSeconds` is scoped **per webhook call** (typically ~10s default, bounded 1–30s) and does not fix broken backends/TLS. Narrow rules/selectors, protect self-recovery paths, deploy HA webhooks with TLS rotation and monitoring, consider **ValidatingAdmissionPolicy/CEL** when appropriate, test with **benign server-side dry-runs** instead of fault-injecting shared clusters, and maintain approved break-glass, rollback, and fail-open audit runbooks.
