# Distinguishing Weighted Routing from Fixed User Cohort Routing

> **Chapter: Traffic Routing.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; and practice traffic shifting, health checks, release observability, data compatibility, and rollbacks on Kubernetes or cloud platforms. This lesson distinguishes two ways of sending traffic to a new version: **weighted routing distributes by request/connection ratio**, whereas **fixed cohort routing assigns a stable group of users to the same version throughout a release**.

## 1. Two Different Questions When Splitting Traffic

When someone says "give Canary 10% of traffic", you must clarify 10% of what quantity:

- 10% of requests?
- 10% of connections?
- 10% of login sessions?
- 10% of users?
- 10% of tenants/enterprise accounts?

These interpretations are not equivalent. One user sending 100 requests generates more traffic than a hundred users who each send one request. If the system routes each request independently, a single user might hit Stable on one request and Canary on the next. If the system assigns a cohort by user ID, that user stays in the same group for as long as the assignment remains active.

Two approaches are commonly used:

**Weighted routing:** the router splits requests or connections across multiple destinations according to configured ratios, such as 90% Stable and 10% Canary. Each destination choice may be independent depending on the router type and affinity policy.

**Fixed cohort routing:** the system assigns a stable identifier—such as user ID, tenant ID, or cookie—to a group. All matching requests for that identifier are routed to the same version; for example, 10% of users belong to the Canary cohort and 90% to the Stable cohort.

Weighted routing answers "how much traffic goes to each version?" Fixed cohort routing answers "who experiences which version?" When choosing a solution, decide whether your goal is limiting load, bounding blast radius, preserving a consistent user experience, or running a product experiment.

## 2. How Weighted Routing Works

A router uses weights to select a backend for whichever routing unit it supports. For Layer 7 HTTP, that unit is typically a request; for TCP/Layer 4 load balancers, distribution may happen per connection. Always check the documentation and configuration of the specific router.

Example:

```text
Incoming traffic to router
      |
      +-- 90% weighted requests --> Stable v2.4
      |
      +-- 10% weighted requests --> Canary v2.5
```

If destination selection is independent per request, a single user can hit both versions:

```text
User A: request 1 -> Stable
        request 2 -> Stable
        request 3 -> Canary
        request 4 -> Stable

User B: request 1 -> Canary
        request 2 -> Stable
        request 3 -> Stable
```

This is useful when testing how a new version behaves under a given traffic share. However, it can cause an inconsistent experience if the version changes UI, session formats, API responses, or user state.

### 2.1. Configured Weight Is an Expected Ratio

With 90/10 weighted random routing, the actual percentage of requests hitting Canary over a short window will not necessarily be an exact 10%. The fewer the requests, the larger the relative variance. When traffic is sufficiently large and destination selection is not skewed by affinity, observed ratios tend to converge toward the configured weight.

For example, given 100 requests where each independently has a 10% chance of hitting Canary:

- Expected Canary requests: 10.
- Approximate standard deviation: \(\sqrt{100 \times 0.1 \times 0.9} = 3\) requests.
- Observing 7 or 13 Canary requests in a small sample does not by itself prove the router is misconfigured.

Do not treat weight as an exact per-minute request guarantee. Measure actual traffic, check sample size, and inspect affinity conditions.

### 2.2. A Single User Can Encounter Both Versions

If one user sends multiple requests and each request is split independently at 90/10, the probability that the user encounters Canary at least once over \(n\) requests is:

\[
P(\text{encounters Canary}) = 1 - (1 - 0.1)^n
\]

For instance, after 20 requests, the probability of hitting Canary at least once is roughly 87.8%, even though the weight is only 10%. Thus, "10% of traffic" does not mean "10% of users are exposed".

Weighted routing works well for stateless APIs where requests are independent and both versions are compatible. If a session or user requires consistent behavior, consider cohort assignment or affinity at the proper layer.

## 3. How Fixed Cohort Routing Works

Fixed cohort routing assigns an identifier to a stable group. For example, the system takes an authenticated user ID, computes a bucket via a hash with a stable salt, and decides whether the user belongs to Stable or Canary.

Illustrative example:

```text
bucket = HMAC-SHA256(cohort_secret, stable_user_id) mod 10000

if bucket < 1000:
    cohort = CANARY       # 10% buckets
else:
    cohort = STABLE       # 90% buckets
```

Result:

- The same user ID and cohort configuration produce the same bucket.
- Subsequent requests from that user continue entering the same cohort.
- You can expand Canary from 5% to 10% by raising the bucket threshold while keeping the salt unchanged so existing Canary users stay in the Canary group.
- You do not need to store a raw user ID list if the system can compute assignments deterministically; the secret/salt and assignment logic must still be protected and versioned.

This is an illustrative algorithm, not complete production code. You must handle missing identities, secret rotation, tenants, cookies, policy versions, and security requirements.

### 3.1. Fixed Cohort Example

```text
User ID      Bucket      Cohort       All requests in release
user-101     0042        Canary       -> v2.5
user-205     2371        Stable       -> v2.4
user-330     0875        Canary       -> v2.5
user-404     9320        Stable       -> v2.4
```

In this model, a single user does not switch versions between requests just because the router rolls the dice again. This is especially useful when:

- UI or workflows must stay consistent across an entire session.
- Sessions or tokens are generated in a version-specific format.
- You want to compare conversion rates or behavior between control and treatment groups.
- Blast radius must be bounded by tenant or account.

### 3.2. Fixed Cohort Does Not Mean Sticky Session to a Single Pod

Distinguish three concepts:

| Concept | Binds the user to | Purpose |
| --- | --- | --- |
| Fixed cohort | A release/version or experiment group | Keep experience on the same version and compare groups |
| Session affinity / sticky session | A backend instance or Pod for a duration | Keep local session/cache on the same backend |
| Weighted routing | A proportion of traffic per target | Control load and gradually ramp exposure to a new version |

A user can be permanently assigned to Canary while each request is still load-balanced across different Pods inside the Canary group. Conversely, sticky sessions to a Pod do not guarantee that Pod belongs to Canary; they only keep the client on the chosen backend.

A Kubernetes Service with `sessionAffinity: ClientIP` can keep traffic from one client IP on an endpoint within its configured timeout, but this is not a per-user fixed cohort:

- Multiple users behind the same NAT or proxy can share one IP.
- A mobile user's IP can change.
- One user may use multiple devices or networks.
- It binds to a backend endpoint, not a controlled release cohort.

Therefore, do not use `ClientIP` as a default substitute for cohort assignment.

## 4. Comparing Weighted Routing and Fixed Cohorts

| Criterion | Weighted Routing | Fixed Cohort Routing |
| --- | --- | --- |
| Allocation unit | Request, connection, or unit supported by the router | User, tenant, account, device, or session ID |
| Experience stability | Can change versions between requests | Keeps the same cohort by identifier while the policy is active |
| Load control | Direct via weights, though actual ratios fluctuate | Bounded by user group; request volume may skew based on user activity |
| Best suited for | Stateless APIs, capacity checks, traffic-based progressive delivery | Stateful workflows, consistent UI, user-level experiments |
| Measurement | Metrics by version and request | Metrics by cohort, user/tenant, and version |
| Primary risks | One user hits both versions; short-sample variance | Skewed group load, unstable assignments, or missing identifiers |
| Scaling up | Increase weight in steps | Widen bucket threshold or adjust assignment share under control |
| Rollback | Set Canary weight to 0 | Kill switch/override routing all Canary cohorts back to Stable |

Neither method is universally superior. You can combine both: first assign a small fixed cohort to the experiment, then apply weighted routing within that group to test load. When combining them, clearly define the denominator of each percentage to avoid accidentally multiplying two ratios or exposing more traffic than intended.

## 5. Choosing the Right Cohort Unit

The identifier used for cohort assignment must match how the system stores state and how users experience the product.

| Unit | When Appropriate | Things to Watch |
| --- | --- | --- |
| User ID | Authenticated apps with per-user state | A user on multiple devices needs the same assignment |
| Tenant/account ID | B2B SaaS where users in the same org share data | One large tenant can account for a huge traffic share |
| Session ID | Anonymous users where consistency only matters within a session | Expired sessions or device switches trigger reassignment |
| Device ID/cookie | Public unauthenticated apps | Clearing cookies or switching browsers/devices can change cohort |
| Organization/project ID | Multi-team systems sharing resources | Avoid splitting a single business unit across two versions |

For example, suppose a tenant has multiple employees editing the same record. If split by user, some employees might land on Blue while others land on Green while operating on shared data. If the API contract or workflow differs between versions, this causes coordination bugs. Assigning by tenant may be better so the whole organization uses the same version.

However, tenant-based assignment can create skewed groups: one large tenant may generate 30% of requests even though it is only 1% of tenants. Evaluate both unit count and traffic volume along with blast radius.

## 6. Designing Stable Cohort Assignment

### 6.1. Use Stable Identifiers and Controlled Hashing

An assignment algorithm should have:

- A stable identifier; avoid volatile values like IP without clear justification.
- A salt/secret kept stable throughout the rollout.
- No raw user IDs exposed in public headers or cookies unnecessarily.
- A bucket space large enough for fine-grained percentage adjustments.
- A policy version so you know which rule assigned the user.
- A kill switch with higher priority than normal assignment.

Example logic:

```python
def assign_cohort(user_id, secret, canary_threshold):
    digest = hmac_sha256(secret, user_id)
    bucket = int.from_bytes(digest[:8], "big") % 10000
    return "canary" if bucket < canary_threshold else "stable"

# 5%: threshold = 500
# 10%: threshold = 1000 (keep secret unchanged)
# 25%: threshold = 2500 (keep secret unchanged)
```

This example uses HMAC so users cannot easily game their assignment by trying IDs. In production, use standard cryptographic libraries, manage secrets securely, and keep encoding and policy versions consistent across all gateways and services.

If you change the secret or change how user IDs are normalized between steps, many users may switch cohorts even if the configured ratio only increases slightly. When an algorithm change is necessary, create an explicit migration/experiment version and measure cohort churn.

### 6.2. Preserving Cohorts When Increasing the Ratio

To expand from 5% to 10% without kicking existing Canary users back to Stable:

1. Keep the hash key and bucket function unchanged.
2. Keep the bucket ordering unchanged.
3. Raise the threshold from 500 to 1,000 over buckets 0–9,999.
4. Add only users whose buckets fall in 500–999 to Canary.
5. Monitor newly added users and actual traffic.

Do not hash `user_id + current_weight`, because changing the weight changes every bucket and shuffles the existing cohort.

### 6.3. Handling Unauthenticated Users

For anonymous users, you can issue a random cohort token, sign it, or store the assignment server-side. Requirements:

- Never trust an `x-release-cohort` header sent by the client.
- Have the gateway strip externally supplied headers and generate internal headers after validating assignment.
- Cookies should hold only non-sensitive tokens/assignments, signed and with an explicit expiration.
- When a user logs in, define a policy for reconciling anonymous and authenticated identity assignments.
- If an identifier cannot be resolved, apply a defined fallback or route to Stable.

Never put emails, phone numbers, access tokens, or personal information into cookies or headers solely for cohorting. Recording assignments must comply with product privacy, consent, and retention policies.

## 7. Weighted Routing Example on Istio

Basic Kubernetes Services do not provide weighted traffic splitting between two versions. You can use a service mesh or supported ingress/gateway. The example below uses an Istio DestinationRule to define two subsets and a VirtualService to split requests 90/10.

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: checkout
  namespace: production
spec:
  host: checkout
  subsets:
    - name: stable
      labels:
        track: stable
    - name: canary
      labels:
        track: canary
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout
  namespace: production
spec:
  hosts:
    - checkout
  http:
    - route:
        - destination:
            host: checkout
            subset: stable
          weight: 90
        - destination:
            host: checkout
            subset: canary
          weight: 10
```

Both Deployments must carry labels `track: stable` and `track: canary`; subsets must match actual labels. Weights here split HTTP traffic via Istio's routing mechanism. Do not interpret this as "10% fixed users"; a single user can be routed to either subset across different requests unless a separate cohort policy is in place.

Adjust weights in steps—95/5, 90/10, 75/25, 50/50, 0/100—and observe metrics after each step. Before applying, verify the Istio API version, namespace, gateway/host, destination, and route precedence.

## 8. Fixed Cohort Routing Example via Gateway

To pin users consistently to a release, a trusted gateway can:

1. Authenticate the user or extract the tenant ID.
2. Compute a bucket via HMAC according to the release policy.
3. Attach an internal header `x-release-cohort: canary` or `stable`.
4. Forward the request to the internal router.
5. Have the router route based on the gateway-generated header.

Illustrative VirtualService:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout-cohort
  namespace: production
spec:
  hosts:
    - checkout
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: canary
      route:
        - destination:
            host: checkout
            subset: canary
    - route:
        - destination:
            host: checkout
            subset: stable
```

This is only the routing portion; it assumes the gateway has authenticated and overwritten the header. If a client can directly send `x-release-cohort: canary`, users can opt themselves into the experimental version or skew measurements. Inbound headers must be stripped at the trust boundary, re-set from a trusted assignment, and direct access paths to the service must be locked down.

For real rollouts, prioritize an emergency override: on abort, the router must send every request to Stable even if an old cookie or header still says Canary. Never let an old assignment override the kill switch.

## 9. Measuring and Comparing Results Properly

### 9.1. Weighted Routing: Measure by Request and Version

Track:

- Actual request counts for Stable and Canary.
- Error rate, latency, and saturation per version.
- Endpoint, region, client type, and transaction type.
- Retries, resets, timeouts, and rerouted requests.

Ensure all traffic is properly classified. If requests lack version labels or telemetry is dropped, do not count the rollout as passing.

### 9.2. Fixed Cohorts: Measure by User/Tenant

Track:

- Number of users/tenants assigned to each cohort.
- Actual assignment ratio compared against policy.
- Requests, revenue, or transactions per user/tenant.
- Error and conversion rates by cohort.
- Cohort churn: users unexpectedly switching groups.
- Cohort distribution by region, platform, plan, or customer tier.

When evaluating experiments, the unit of analysis must match the unit of randomization. If assigned by tenant, do not treat each request or each employee in the same tenant as an independent observation. If assigned by user, account for multiple requests from the same user and correlation effects.

### 9.3. Traffic Share Differs from User Share

Example:

| Group | Users | Average Requests/User | Total Requests |
| --- | ---: | ---: | ---: |
| Canary | 100 | 100 | 10,000 |
| Stable | 900 | 10 | 9,000 |
| **Total** | **1,000** | — | **19,000** |

Canary has only 10% of users yet generates roughly 52.6% of requests. If the goal is to test 10% of users, this matches the assignment policy; if the goal is to cap load at 10%, it fails. Conversely, an inactive group might generate very few requests despite representing 10% of users.

Therefore, enforce two separate guardrails:

- **Exposure:** how many users/tenants have been assigned to Canary?
- **Load:** how many requests, CPU, database queries, or side effects are coming from Canary?

## 10. Combining Weighted Routing with Fixed Cohorts

The two methods can be combined if goals are clearly defined.

Example:

1. Assign a fixed cohort of 10% of tenants to the experimental group.
2. Within that cohort, send only 50% of requests to Green to test a risky feature.
3. The remaining 90% of tenants always stay on Stable.

User exposure is 10%; system-wide request share depends on the activity level of the chosen tenants and the 50% internal weight. You cannot multiply 10% × 50% and assume Canary traffic is 5% if traffic varies unevenly across tenants.

When combining them, draw the evaluation order explicitly:

```text
Request
  |
  v
Emergency kill switch?
  | no
  v
Resolve trusted user/tenant cohort
  |
  +-- Stable cohort --------------------> Stable
  |
  +-- Canary cohort
          |
          v
      Apply internal weight
          |
          +-- Stable share ------------> Stable
          |
          +-- Canary share ------------> Canary
```

The kill switch must hold the highest priority. On abort, all requests must go to Stable even if an assignment still caches the Canary cohort.

## 11. Rollback When Using Fixed Cohorts

With weighted routing, rollback usually sets the Canary weight to 0. With fixed cohorts, you also have to handle persisted assignments:

1. Activate the kill switch at the gateway/router.
2. Override all Canary cohorts to Stable, including old cookies or mappings.
3. Verify the new route is active across all gateways and regions.
4. Drain existing connections to Canary.
5. Shut down workers/schedulers and side effects of the new version.
6. Verify Stable can read data written by Canary.
7. Retain assignment records and release metadata for investigation; do not delete the audit trail.

You do not necessarily have to purge cookies or mappings immediately. Preserving the assignment trail helps identify which users were exposed to Canary; the kill switch is what enforces routing. When reopening a rollout, create a new release policy or re-enable via an approved process.

## 12. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Calling 10% weighted traffic "10% of users" | Misinterprets exposure scope | State explicitly whether the denominator is requests, connections, or users |
| Using L4 weight thinking it is per-request | Long-lived connections carry many requests to the same backend | Verify the LB's routing unit |
| Assigning cohorts by IP | Multiple users share an IP or one user changes IP | Use user/tenant IDs or appropriate tokens |
| Changing hash salt at each step | Users flip cohorts constantly | Keep assignment keys and bucket functions stable |
| Trusting client-sent cohort headers | Users self-select versions and skew measurements | Strip inbound headers and allow only trusted gateways to set them |
| Confusing sticky sessions with cohorts | Users stay on the same Pod but not necessarily the same release | Distinguish backend affinity from release assignment |
| Measuring only request counts | Misses user exposure or skewed load | Measure both user/tenant share and request/resource share |
| Splitting cohorts by user in a shared-tenant system | One org sees two different contracts | Consider tenant-level assignment |
| Rolling back only by setting weight to 0 | Users with Canary assignments may still be routed wrongly elsewhere | Kill switch override at the trust boundary |
| Skipping data checks | Stable cannot read records created by Canary | Contract tests and rollback compatibility |

## 13. Practice Scenario: Choosing How to Split Traffic

### Context

A SaaS platform has 2,000 tenants. Each tenant has multiple users collaborating on shared data. The team wants to release a new version of the invoice creation workflow. The new version updates the UI and introduces an invoice status `REVIEW_REQUIRED`. Some tenants have much higher transaction volume than others.

Requirements:

- Do not let users within the same tenant see two different workflows.
- Start by testing 5% of tenants.
- Do not let Canary exceed 15% of total requests or overload the database.
- Gradually expand to 10% and 25% of tenants if guardrails pass.
- On abort, all tenants must return to Stable.

### Tasks

1. Choose weighted routing, fixed cohorts, or a combination of both.
2. Choose the cohort assignment identifier and explain why.
3. Propose how to keep cohorts stable when expanding 5% → 10% → 25%.
4. Design separate guardrails for tenant exposure and request/resource load.
5. Decide how to handle high-volume tenants that generate a disproportionate share of traffic.
6. Verify Blue/Stable can read the `REVIEW_REQUIRED` status before allowing rollback.
7. Write the kill switch behavior so all tenants route back to Stable.

### Suggested Solution

Assign cohorts by tenant ID so everyone in the same organization uses a single workflow. Use stable hash bucketing to raise thresholds from 500 to 1,000 and then 2,500 out of 10,000 buckets while keeping the salt constant. Because large tenants can generate heavy traffic, cap request share and database load separately; you can place high-traffic tenants in a dedicated ring or stratify cohort selection by size/region to avoid an imbalanced sample.

Because Green writes the `REVIEW_REQUIRED` status, update and test Stable to handle that status properly before permitting the rollout. If Stable cannot understand the new status, shifting traffic back to Stable cannot be considered a safe rollback. The kill switch must override all assignments and route 100% to Stable; afterward, inspect data and side effects before reopening write operations.

## 14. Selection and Acceptance Checklist

### Before Choosing a Split Strategy

- [ ] Defined the unit to limit: request, connection, user, tenant, or session.
- [ ] Identified whether the router splits at L4 or L7.
- [ ] Determined whether a user may encounter multiple versions in the same session.
- [ ] Selected a stable cohort identifier and an anonymous-user policy.
- [ ] Defined separate limits for user exposure and request/resource load.
- [ ] Verified data/API/session compatibility between versions.

### Before Expanding

- [ ] Actual weights/cohort assignments match policy.
- [ ] Stable and Canary have separate metrics and sufficient sample size.
- [ ] Cohorts did not churn unexpectedly between steps.
- [ ] No tenant/user was split across two versions against requirements.
- [ ] Capacity and dependencies can handle projected traffic.
- [ ] A kill switch exists to send all requests back to Stable.

### During Rollback

- [ ] Kill switch overrides assignments and weights.
- [ ] All gateways/regions have applied the route back to Stable.
- [ ] Old connections have drained within the deadline.
- [ ] Canary workers, schedulers, and consumers are isolated.
- [ ] Stable can read data written by Canary.
- [ ] Metrics and business transactions have recovered.
- [ ] Assignment audit trails and release metadata are preserved.

## Key Takeaways

Weighted routing distributes traffic proportionally by the unit a router supports; fixed cohort routing binds users/tenants/sessions to a stable version. **10% of requests does not mean 10% of users**, and 10% of users does not mean 10% of load.

Choose weighted routing when you need to control request ratios or load and requests are independent. Choose fixed cohorts when you need a consistent experience or per-user/per-organization evaluation. If you combine them, clearly define assignment precedence, ratios, and denominators. Regardless of approach, measure real traffic, protect shared data, and keep a kill switch that returns all traffic to Stable.
