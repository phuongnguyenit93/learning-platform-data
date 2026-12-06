# Understanding Canary as Routing a New Version to a Portion of Traffic or a User Group

**Canary deployment** is a release method in which a new version receives only a portion of traffic or a selected group of users, while the stable version continues to serve the rest. The operations team observes the behavior of the new version under real usage conditions, compares it with the stable version, and expands the scope only when signals meet requirements. If issues arise, the team can reduce Canary traffic to 0 to limit the blast radius.

This lesson belongs to the **Canary Deployment** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Its objective is to understand how traffic distribution and user selection work, distinguish Canary from other release strategies, know the prerequisites for a meaningful experiment, and practice rolling out a new version in stages on Kubernetes or a cloud platform.

## 1. What problem does Canary solve?

A typical release may expose a new version to all users as soon as deployment finishes. If the new version has a bug, all traffic can be affected before the operations team detects it and responds. Canary narrows the initial scope: a small percentage of requests or a user cohort is routed to the new version, while the majority continues using the stable version.

For example, `checkout-api:v1` is currently serving all requests. The team deploys `v2` and starts with 5% of traffic:

```text
                         Router / Gateway
                                |
                  +-------------+-------------+
                  |                           |
               95% traffic                 5% traffic
                  |                           |
                  v                           v
             Stable v1                    Canary v2
                  |                           |
                  +-------------+-------------+
                                |
                         Database / Queue
```

If `v2` metrics remain stable and business flows succeed, the team can increase the percentage in steps, such as 5% → 10% → 25% → 50% → 100%. If errors rise, the team halts expansion or sets the Canary percentage back to 0%. These percentages and observation windows are only examples; they must be based on traffic volume, service criticality, and error detection capability.

Canary helps reduce the number of users potentially affected in the early phase while providing data from production. It does not guarantee the new version is bug-free: the test user group may not represent all behaviors, rare bugs may not have surfaced yet, and some data side effects may persist after traffic has been routed back to the stable version.

## 2. Two ways to select Canary scope

There are two primary ways to determine who or which requests are routed to the new version. They can be combined, but it is essential to clearly understand the unit being split.

### Splitting by request or connection percentage

A router, load balancer, ingress controller, or service mesh distributes a percentage of requests to Canary. For example, a weight of 5 for Canary and 95 for stable expresses a target distribution ratio of 5:95 according to the router's implementation.

This approach is useful when you want to evaluate the new version under real traffic from many users. However, request percentage does not equate to unique user percentage. One user sending 100 requests can generate many samples; another user may send only one request. With HTTP/2, WebSocket, gRPC, or keep-alive connections, the router may pin multiple requests to the same connection/backend.

### Splitting by cohort or user group

The system selects a user group based on stable criteria, for example:

- An approved set of tenants or test accounts.
- Internal users or a beta tester group.
- A percentage group determined by a consistent hash of user ID.
- Requests carrying an authenticated header, cookie, or attribute to select the version.
- A specific region, device, or client type if that group aligns with the testing goal.

For example, 5% of user IDs selected via consistent hashing will continue going to Canary across multiple requests, allowing observation of an entire user journey. Cases where users are not logged in, switch devices, switch tenants, or send requests across multiple services must be handled. Do not rely on client-supplied headers if those headers can be spoofed; cohort selection must be based on attributes authenticated at the gateway or application.

### Comparing the two selection methods

| Selection method | Unit split | Strengths | Things to watch out for |
| --- | --- | --- | --- |
| Request percentage | Requests or connections per router | Easy to adjust weights; reaches diverse production traffic | Does not guarantee user percentage; related requests may hit two different versions |
| User cohort | Identified user, tenant, or group | Keeps a group's journey consistent; easy to limit beta access | Requires reliable identity; cohort may not represent general traffic |
| Combined | Selected cohort with an additional percentage cap | Tightly controls experiment scope | Requires clear precedence rules and avoiding unpredictable distribution |

When describing a Canary, explicitly state whether it is "5% of requests", "5% of connections", or "5% of selected users". Simply saying "5% traffic" can obscure this critical distinction.

## 3. How does Canary differ from Rolling Update, Blue-Green, and A/B testing?

These techniques can be combined, but their goals and control mechanisms differ.

| Technique | How the new version enters service | Primary goal | Initial test scope |
| --- | --- | --- | --- |
| **Rolling Update** | Replaces old Pods with new Pods in batches | Update workloads by gradually replacing Pods | Old and new Pods may coexist, but request percentages are not arbitrarily split by default |
| **Blue-Green** | Prepares two environments, then switches routing from Blue to Green | Validate the new environment, then shift most/all traffic | Usually shifts nearly all traffic at a single point in time |
| **Canary** | Shifts a portion of requests or a cohort to the new version, then increases gradually based on signals | Limit blast radius and evaluate the new version in production | A small percentage or selected user group |
| **A/B testing** | Splits users into experience variants | Compare product outcomes or user behavior | Groups partitioned according to experiment design |

Rolling Update describes how Kubernetes replaces Pods; it does not inherently provide weighted routing. Blue-Green describes two environments and a cutover point; Canary can be used before a full cutover, though that requires an additional traffic-splitting mechanism. A/B testing measures the impact of experience variants and typically requires hypotheses and statistical analysis; Canary focuses first and foremost on release safety and operational quality.

Canary also differs from **traffic mirroring/shadowing**. Mirroring duplicates requests to a test version for observation without typically returning the test version's responses to users. Canary actually sends a portion of requests to the new version, and responses from the new version may be returned to clients. Therefore, Canary can produce side effects such as database writes, sending emails, or emitting events; these impacts must be controlled.

## 4. Required components for Canary deployment

A Canary workflow requires at least four capabilities:

1. **Two servable backends:** the stable and Canary versions are deployed, identified, and observed separately.
2. **Traffic selection mechanism:** a gateway, load balancer, ingress controller, service mesh, or application layer capable of selecting backends by weight or cohort.
3. **Version-aware telemetry:** requests, errors, latency, resources, and business outcomes must be tagged with stable/Canary or release ID.
4. **Stop and revert mechanism:** ability to set Canary share to 0, stop cohorts, drain connections, and handle data written by Canary.

In addition, reliable readiness/health checks, capacity for running both versions concurrently, compatible data schemas, access permissions, and an incident response runbook are required.

### Standard Kubernetes does not split traffic by percentage on its own

A Kubernetes `Deployment` with `RollingUpdate` manages the count of old/new Pods during replacement. A standard Kubernetes `Service` selects endpoints matching a label selector; it does not provide a weight field to send exactly 5% of requests to a group of Pods. Even if one Service selects both stable and Canary Pods, distribution is not guaranteed to match the desired ratio.

To perform weighted Canary, a routing component with support such as a Gateway API controller, a canary-capable ingress controller, a cloud load balancer, or a service mesh is usually needed. If selecting by user/tenant, a mechanism for stable and trustworthy cohort identification is also required.

## 5. Canary routing example with Gateway API

Assume there is an existing Gateway named `edge-gateway` and two separate Services: `checkout-stable` serving `v1`, and `checkout-canary` serving `v2`. An `HTTPRoute` can configure backend weights as follows:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

In this example, the target ratio is 95 parts stable and 5 parts Canary. A Gateway, listener, controller supporting `HTTPRoute`, two Services, and corresponding Pods are required. Gateway API defines the standard API, but capabilities and distribution details depend on the controller; check the implementation documentation and route status before using in production.

Weights are relative ratios, not a guarantee that exactly 5% of unique users will hit Canary. With low request volume, the observed ratio can fluctuate. With long-lived connections or connection-based distribution algorithms, the request ratio may differ from the weight ratio. Measure actual traffic per backend to confirm behavior.

After changing the route, inspect status and traffic:

```bash
kubectl get httproute checkout-route -n checkout -o yaml
kubectl describe httproute checkout-route -n checkout
kubectl get pods -n checkout -l app=checkout-api -L release
```

Label names, namespaces, and resources must match the environment. If the controller does not support Gateway API or weighted backends, use a mechanism appropriate for your deployment platform.

## 6. Canary ramp-up progression

A Canary rollout should be divided into stages. Each stage has a clear traffic share, observation window, minimum sample size, and decision criteria.

| Illustrative stage | Stable | Canary | Purpose |
| --- | ---: | ---: | --- |
| Initial check | 99% | 1% | Verify routing, startup, and critical errors |
| Small expansion | 95% | 5% | Collect signals across more diverse real traffic |
| Mid-stage evaluation | 90% | 10% | Check latency, errors, and business logic with more samples |
| Expansion | 75% | 25% | Verify higher load and different request classes |
| Near completion | 50% | 50% | Evaluate capacity and stability at large scale |
| Completion | 0% | 100% | Shift all traffic to the new release |

It is not mandatory to go through every single step. A high-traffic service may gather enough samples at 1% in a short time; a low-request service may need a longer window or a fixed cohort. Do not increase the percentage merely because a time interval has elapsed if the sample size is insufficient or critical flows have not been verified.

Decision workflow:

```text
Deploy Canary
     |
     v
Route a small percentage / cohort
     |
     v
Enough time and minimum samples?
     |                 \
    No                  Yes
     |                   |
     v                   v
Continue observing   Compare with baseline and stable
                         |
                         v
                All thresholds met?
                    /          \
                  No            Yes
                   |             |
                   v             v
             Stop / route 0   Increase share
             Investigate      and re-evaluate
```

At each stage, the decision must be recorded: who approved it, what data was reviewed, what thresholds were applied, and when the expansion or stop occurred.

## 7. Choosing metrics and decision thresholds

Canary is only meaningful when the team knows what counts as good or bad. Before releasing, establish a baseline from the stable version and select metrics reflecting both user experience and system health.

| Metric group | Examples | What to detect |
| --- | --- | --- |
| Error rate | HTTP 5xx, timeouts, exceptions, business errors | New version increases errors compared to stable or SLO thresholds |
| Latency | p50, p95, p99, end-to-end duration | Requests succeed but are noticeably slower |
| Traffic | Requests/s, requests per route, samples per release | Whether Canary receives enough traffic to evaluate |
| Resources | CPU, RAM, restarts, throttling, connection pool | New version consumes abnormal resources |
| Data | Write success rate, duplicate/missing records, constraint errors | Impact on business correctness |
| Background tasks | Queue lag, retries, dead-letter, failed jobs | Workers or event flows are affected |
| Product outcomes | Successful order creation, completed payments, flow completion rate | Actual quality of the user journey |

Metrics must be segmented by `release`, `version`, `backend`, or `cohort`. If you only look at the system-wide error rate, errors in 5% Canary can be masked by 95% stable. For each metric, define the measurement window, minimum sample size, allowable variance, and consecutive breach duration before stopping.

Example thresholds in a lab exercise might be:

- Canary 5xx rate does not exceed the stable baseline by more than an agreed margin.
- Canary p95 does not increase beyond the threshold compared to stable.
- No payment errors, lost orders, or duplicate writes in the tested flows.
- Queue lag and failed job counts do not increase abnormally.
- No repeated OOMs/restarts or capacity exhaustion as traffic share increases.

Thresholds must be defined according to the service's SLOs and criticality. Do not use example numbers as universal standards. For severe errors such as incorrect monetary amounts, data leaks, or lost transactions, a single confirmed occurrence may be enough to stop immediately without waiting for a statistical window.

### Why does sample size matter?

If Canary receives only 20 requests and has no errors, that does not prove a low error probability. A bug that only triggers in a checkout flow or for a specific tenant may not have been exercised yet. The team should examine:

- The actual number of requests reaching Canary and distribution by endpoint.
- The number of unique users/tenants if targeting a cohort.
- Rare but critical flows such as payments, refunds, uploads, or webhook processing.
- Representativeness across time of day, region, device, and data patterns.
- Baseline error rate and natural variance of stable.

If traffic is low, you can extend the observation window, choose a cohort with relevant behavior, or add synthetic tests. Synthetic tests help verify critical paths but do not completely replace real traffic.

## 8. Keeping sessions and user journeys consistent

When splitting by request, consecutive requests from the same user may land on two different versions. This can cause errors if sessions live in Pod memory, carts are stored locally, or a workflow step creates state that the next step must read from the same version.

To reduce risk:

- Use a shared session store or tokens verifiable by both versions.
- Use consistent hashing or cookie affinity if a user must stay on one backend; verify that affinity works together with weights as intended.
- Select cohorts by stable user/tenant when observing an entire journey.
- Attach correlation IDs and release IDs to logs/traces to follow requests across services.
- Check whether callbacks, webhooks, queue consumers, and background jobs honor version selection.

Sticky sessions can cause the actual request ratio to diverge from the configured weight and make it harder to move users off Canary. If Canary fails, there must be a way to break affinity, refresh sessions, or reroute without losing state. Do not enable sticky sessions merely to approximate a user percentage without understanding the rollback impact.

## 9. Data compatibility and side effects in Canary

Canary usually runs alongside stable and may write to the same database or queue. Therefore, all changes must remain compatible during the coexistence window of both versions.

- Use expand–migrate–contract for schema changes; keep old structures until the rollback window ends.
- The new version must read old data and avoid writing values that stable cannot understand while rollback remains possible.
- New messages must be compatible with old consumers; consider upgrading consumers before producers.
- Operations like order creation, payment, notification sending, and event emission need idempotency or deduplication mechanisms.
- Prevent Canary from sending emails, charging money, calling webhooks, or triggering external actions solely due to synthetic test requests.

If you want to test code without creating production side effects, you can use traffic mirroring with sanitized data copies or a read-only mode. Clearly distinguish shadow traffic from a real Canary: shadow responses do not reach users, whereas Canary serves a portion of real requests.

Setting Canary traffic to 0 only stops new requests from being routed to that version under the active mechanism. It does not delete already-written data, recall emitted messages, cancel running tasks, or automatically close long-lived connections. The runbook must state how to handle lingering effects.

## 10. Stopping Canary and rolling back

When signals fail, the response must be fast and clear. Typically, the first step is to stop increasing the ratio and set Canary weight to 0 or remove the cohort from the new version. Then inspect open connections and background tasks.

A response sequence may include:

1. Confirm the breached signal and blast radius; for critical errors, stop immediately per predefined criteria.
2. Set Canary weight to 0 or disable the rule/cohort selecting the new version.
3. Verify new requests are no longer routed to Canary from relevant entry points and zones.
4. Drain connections, long-lived requests, and running jobs according to configured timeouts.
5. Preserve logs, metrics, traces, release IDs, and sample requests for investigation.
6. Inspect data, queues, transactions, and side effects created by Canary.
7. Remove Canary Pods or environment only after lingering connections and tasks have been handled.

For example, with Gateway API, set Canary weight to 0 and stable to 100:

```yaml
backendRefs:
  - name: checkout-stable
    port: 80
    weight: 100
  - name: checkout-canary
    port: 80
    weight: 0
```

This is an illustrative snippet; the exact `HTTPRoute` must be updated and verified to be applied by the controller. Do not conclude rollback is complete just because the API server accepted the manifest. Verify traffic per backend and real requests.

If data written by Canary is incompatible with stable, do not blindly shift traffic back to stable. You may need to disable a feature flag, release a compatible fix (roll forward), run a data-fixing migration, or perform controlled recovery. Route rollback and data rollback are two distinct tasks.

## 11. Practice: Canary release for checkout API

**Scenario:** `checkout-api:v1` is serving production. The team prepares `v2` with a change to shipping fee calculation. The system has Kubernetes, a Gateway API controller supporting weighted backends, a metrics dashboard, and a shared database. The goal is to route `v2` to a small fraction of requests, verify fee calculation results, and then expand.

### Part A — Preparation

1. Create separate Deployments/Services for stable and Canary with easily distinguishable labels/release IDs.
2. Confirm Canary is Ready, has sufficient capacity, and can connect to required dependencies.
3. Verify schema and data changes are compatible with `v1`; ensure no new values are written that `v1` cannot read.
4. Identify critical flows: fee lookup, order creation, promo code application, and order confirmation.
5. Record stable's baseline: request rate, 5xx, p95, business errors, and resources.
6. Set initial ratio, observation window, minimum samples, and stop thresholds.

### Part B — Open Canary at a small percentage

1. Update the route to shift a small percentage, e.g., 5%, to the Canary Service.
2. Verify the route has been applied by the controller and requests actually reach `v2`.
3. Check metrics segmented by release; run representative business flows.
4. Compare shipping fees between stable and Canary on the same test dataset; check rounding discrepancies and edge cases.
5. Wait for sufficient samples and record the decision outcome.

### Part C — Increase percentage in stages

1. If all thresholds pass, increase the percentage according to the approved plan.
2. After each change, verify traffic distribution, error rate, p95, resources, and order creation outcomes.
3. If samples are insufficient, hold the current percentage and continue observing.
4. If a breach occurs, stop expansion and execute the procedure to route Canary to 0.

### Part D — Rollback and reconciliation

In the lab environment, inject a controlled bug into `v2`, such as miscalculating shipping fees beyond the set threshold. Set Canary percentage to 0, verify new requests return to stable, inspect active connections/jobs, and reconcile orders created by Canary. Record time to detect, time to stop traffic, and time for the system to return to a stable state.

### Result sheet

| Item | Required record |
| --- | --- |
| Distribution unit | Request, connection, or user/tenant cohort |
| Stage percentages | Stable/Canary ratios and change timestamps |
| Sample size | Requests, users/tenants, and endpoint distribution |
| Operational metrics | 5xx, timeouts, p95/p99, CPU/RAM, restarts |
| Business metrics | Accurate fee calculation, successful order creation, duplicate/missing data |
| Decision | Hold, increase, stop, or rollback; approver and rationale |
| Recovery time | From detection until traffic stabilizes on stable |
| Side effects | Messages, jobs, or transactions created by Canary and reconciliation method |

## 12. Lab completion criteria

Learners complete the lesson when they can:

1. Explain Canary and its goal of limiting the blast radius of a new release.
2. Distinguish request/connection percentage from user or cohort percentage.
3. Compare Canary with Rolling Update, Blue-Green, A/B testing, and traffic mirroring.
4. Identify required components to split traffic, observe by version, and halt a release.
5. Design a ramp-up progression with clear duration, sample size, and decision thresholds.
6. Inspect errors, latency, resources, data, and business outcomes per version.
7. Explain the impact of sessions, long-lived connections, queues, and side effects when dropping traffic to 0.
8. Practice stopping Canary, verifying stable receives traffic, and reconciling generated data.

Canary is an evidence-based release process: start with a small scope, observe the right version and right journey, and only then expand. Traffic share is merely a control knob; safe decisions must rely on reliable sample sizes, operational signals, and business outcomes.
