# Distinguishing Software Deployment, Feature Release, and Traffic Shifting

> **Chapter:** Strategy Overview  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Learning Context:** Comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or cloud.

## 1. Learning Objectives

After this lesson, learners can:

1. Accurately explain **deployment**, **feature release**, and **traffic shifting/routing**, showing how they answer different questions.
2. Distinguish **the deployed version**, **the version actively receiving requests**, and **the enabled feature**.
3. Describe how to combine Kubernetes Deployment/Service/Gateway with feature flags across Rolling Update, Blue-Green, and Canary.
4. Select the right halt or rollback mechanism for source code bugs, routing errors, feature behavior defects, or incompatible data.
5. Design a release workflow with clear health conditions, observability metrics, and restore points.

## 2. Three Distinct Questions in Delivering a Change to Users

Suppose `checkout-api:v1` is serving orders. Version `v2` contains new promotion calculation code. Operations wants to test it on a group of users before expanding.

Three decisions can be decoupled:

- **Deployment:** “Is the `v2` code/image present and running in production?”
- **Traffic shifting:** “Are requests sent to `v1` or `v2`, and under what weights or backend selection rules?”
- **Feature release:** “Which users actually see or use the new promotion calculation?”

For example, `v2` is running on 3 Pods in production while the Gateway still sends **100% of requests to `v1`** and feature flag `new_promotion` is **OFF**. Result: **`v2` code is deployed**, **`v2` is not yet receiving traffic**, and **the feature is not released**. That is a valid state and often useful for smoke testing before expansion.

The reverse can also happen: 100% of traffic has shifted to `v2`, yet `new_promotion` remains OFF. Users run on the new binary while continuing to get old behavior. Only when the flag is enabled for matching conditions does the new behavior appear.

> **Remember:** *Code present in production* differs from *requests routed to that code*, and both differ from *users having a feature enabled inside that code*.

### Quick Comparison Table

| Dimension | Software Deployment | Traffic Shifting | Feature Release |
|---|---|---|---|
| **What changes** | Application version, Pod, container, revision, runtime config | Destination or ratio of requests across backends/versions | Behavior unlocked for users, accounts, groups, or conditions |
| **Core question** | “Can the new build run?” | “Which version gets the requests?” | “Who gets to use the new behavior?” |
| **Common tools** | CI/CD, Kubernetes Deployment, Helm, cloud revisions | Service selector, Gateway/Ingress, load balancer, service mesh | Feature flag SDK/service, app config, cohort rules |
| **Unit of change** | Image tag/digest, replicas, manifest, deployment revision | Route, backend, weight, header/cookie | Flag, targeting rule, percentage of accounts or users |
| **Primary verification** | Pod Ready, startup, rollout status, application health | Request distribution, per-backend errors, active connections | Adoption, conversion, errors by flag/variant, business impact |
| **Error response** | Pause/undo rollout or redeploy prior image | Shift route back to safe backend | Turn off flag or narrow cohort |
| **Limitation** | Image rollback does not fix bad data already written | Route change does not undo side effects already incurred | Disabling a flag does not fix broken schemas or bugs outside the flag |

The three columns are **logical control layers**, not necessarily three separate systems or three separate moments in time. For instance, a default Kubernetes Rolling Update both creates `v2` Pods and sends traffic to new Pods as they become Ready; thus deployment and traffic shifting **can occur together**. Separating the concepts helps pinpoint root causes and pick the right response.

## 3. Software Deployment: Putting a Build into the Runtime Environment

**Deployment** is the process of delivering an application version along with its runtime configuration to an environment so the system can execute it. In Kubernetes, a `Deployment` resource declares replica count, image, update strategy, and Pod template; the controller works to reconcile actual state toward desired state.

A typical deployment workflow includes:

1. Build and test the artifact; package the image and tag with an immutable identifier (prefer image digest).
2. Verify configuration, secrets, permissions, and environment resources.
3. Update the manifest or deployment revision.
4. Start new instances; wait for `startupProbe` and `readinessProbe` to pass.
5. Observe rollout results and application signals, especially once new instances begin receiving requests.

Controller-reported deployment success is not sufficient proof of correct business behavior: a Pod may report `Ready` yet miscalculate charges, fail after several requests, or be incompatible with queue messages.

### Example: Pushing a New Image to Kubernetes

Assume the Deployment already exists, container name is `api`, and image `v1` is running; the registry and image below are illustrative:

```bash
# Update application image.
kubectl set image deployment/checkout-api \
  api=registry.example.com/checkout-api:v2

# Observe progress and Pods.
kubectl rollout status deployment/checkout-api --timeout=5m
kubectl get pods -l app=checkout-api -o wide

# When reverting to the previous Deployment revision is needed.
kubectl rollout undo deployment/checkout-api
```

`kubectl set image` updates the Deployment template and triggers a rollout according to the configured `strategy`. With a standard Rolling Update, new Pods are added to the Service's EndpointSlice once they pass readiness; meaning traffic can shift gradually during deployment. If you need strict control over when `v2` receives traffic, place `v2` in a separate group/backend or use an appropriate routing mechanism.

**Do not confuse with image build or publish:** pushing an image to a registry only creates a deployable artifact; it is not yet running in the cluster.

## 4. Traffic Shifting: Controlling Which Backend Receives Requests

**Traffic shifting** changes routing rules for requests across existing backends. Backends may run two app versions, two environments, or two regions. Control points can live at a Kubernetes Service, Gateway, Ingress controller, service mesh, or cloud load balancer.

Common patterns include:

- **Full cutover:** 100% of traffic from Blue to Green. Common in Blue-Green.
- **Weighted shifting:** 95% of requests to Stable, 5% to Canary; increase gradually as metrics look healthy.
- **Conditional selection:** route by header, cookie, account, region, or request origin when tooling supports it.
- **Session-sticky routing:** pin a session or user group to the same backend when the app has session state requiring consistency.

### Distinguishing “5% of Requests” from “5% of Users”

A 5% weight at the Gateway usually means **roughly 5% of requests** go to Canary given sufficient sample volume; it **does not automatically guarantee** only 5% of users are impacted. A single user may send multiple requests that hit both backends. If only a specific user cohort should experiment, you need a stable cohort key (e.g., deterministically hashed user ID) or cookie/session routing and must ensure consistency.

On the other hand, sending 5% of traffic to the new version can still break the service broadly if that version writes an incompatible schema or message to a **shared** resource.

### Example: Using Gateway API for a 95%/5% Split on Kubernetes

Assume a Gateway API–compatible Gateway controller is configured, a `Gateway` named `shop-gateway` exists, and two Services `checkout-stable` and `checkout-canary` listen on port 80 with Ready backends.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: shop-gateway
  hostnames:
    - checkout.example.test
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

In this rule, the two weights sum to 100; Canary receives an **intended share** of 5% of matching requests. Weights are **relative** values and need not sum to 100, though summing to 100 improves readability. You must check that your actual Gateway controller supports the API version/features and route acceptance conditions. You can observe with:

```bash
kubectl apply -f checkout-route.yaml
kubectl get httproute checkout-route -o yaml
kubectl get endpointslices -l kubernetes.io/service-name=checkout-canary
```

To halt Canary, update Stable/Canary weights to `100/0` or remove the Canary backend from the route following your environment's GitOps process. Weight changes affect new requests once the configuration takes effect; in-flight requests, long-lived connections, caches, or sticky sessions may not shift immediately.

**Key point:** the Gateway can route requests to `v2` even while new features inside `v2` remain disabled. Routing selects **the version handling the request**, not **the business behavior** inside that version.

## 5. Feature Release: Deciding Who Sees the New Behavior

**Feature release** enables a behavior/feature for targeted users. A common mechanism is a **feature flag**: new code ships inside the app, but the new branch only runs when the flag is enabled for the matching context.

Pseudocode example:

```javascript
function calculatePromotion(order, user, flags) {
  const enabled = flags.isEnabled("new_promotion", {
    userId: user.id,
    tenantId: user.tenantId
  });

  if (enabled) {
    return calculatePromotionV2(order);
  }

  return calculatePromotionV1(order);
}
```

`isEnabled` is an illustrative API not tied to a specific SDK. Flags can be turned on for internal staff, specific tenants, a region, or a stable percentage of users. Design defaults and behavior when the flag provider fails: for example, sensitive features should default to OFF when config is missing, though fail-open vs. fail-closed choices depend on product and security requirements.

### Enabling a Flag for 10% Is Not Equivalent to a 10% Canary Route

- **10% feature release:** a subset of users/accounts is allowed into the new code path. They may be served by the exact same app version as everyone else.
- **10% Canary traffic:** a fraction of requests goes to the new backend version. Inside that backend, the flag may still be OFF.
- **Combining both:** if only Canary has the new code and the flag is only ON for a cohort, the share of people **actually experiencing** the feature depends on routing, targeting, session type, request distribution, and overlap between the two sets; it cannot be derived simply by multiplying the two percentages.

Feature flags let teams **deploy first, release later** and quickly disable problematic behavior. However, not all bugs sit behind a flag: app startup, DB connections, configuration, security, memory leaks, or DB migrations can impact all of `v2` even with the flag OFF.

### Flag Types and Lifecycle

| Flag Type | Purpose | Governance |
|---|---|---|
| **Release flag** | Gradually roll out a new feature | Assign owner, review date, and cleanup plan once stable |
| **Experiment flag** | Compare two A/B variants | Stable cohort assignment, measure outcomes, avoid sample contamination |
| **Operational kill switch** | Quickly disable a risky component | Rehearse toggle permissions, verify propagation latency |
| **Permission/entitlement** | Decide who is entitled to use a feature | Enforce server-side authorization; never treat client flags as security controls |

Release flags left indefinitely create technical debt from multiple branches to maintain and test. When release is complete, remove old branches, temporary flags, and related tests via controlled change management.

## 6. One Timeline, Three Independent States

Consider the same `new_promotion` feature. The table below outlines a sensible progression; percentages are illustrative:

| Time | Deployment State | Routing State | Feature Flag State | What Do Users Experience? |
|---|---|---|---|---|
| T0 | `v1` running stably | 100% → `v1` | OFF | Old behavior |
| T1 | `v2` deployed to Canary backend, passed health checks | 100% → `v1` | OFF | Old behavior; no production requests reach Canary yet |
| T2 | `v1` and `v2` both running | 95% → `v1`, 5% → `v2` | OFF | Canary requests hit the new binary but the feature stays off |
| T3 | No image change | Keep 95%/5% | ON for test cohort | Only requests hitting the backend with new code **and** matching flag rules run new behavior |
| T4 | `v2` passed verification rounds | Ramp gradually to 100% → `v2` | ON for expanding percentage/cohort | Feature expands under control |
| T5 | `v2` stabilized | 100% → `v2` | ON for all eligible targets | Release complete; schedule flag cleanup |

### Flow Diagram

```mermaid
flowchart TD
  A[CI/CD builds and deploys v2] --> B[v2 Pods ready]
  B --> C[Gateway / load balancer picks backend]
  C --> D[Backend v1]
  C --> E[Backend v2]
  D --> F[Old behavior]
  E --> G{Feature flag enabled for user?}
  G -->|No| H[Old behavior in v2]
  G -->|Yes| I[New behavior in v2]
```

The diagram highlights two distinct decision points: the Gateway chooses **where** the request is processed; the feature flag chooses **which behavior branch** runs once the request enters the app. If `v1` does not contain flag-aware code, flipping the flag cannot make `v1` run the new feature.

### Three Emergency Stop Scenarios

1. **Bug is isolated to the new promotion logic:** turn off `new_promotion`; verify the cohort returns to old logic and bad transactions are identified/remediated.
2. **`v2` fails even with flag OFF, while `v1` still works:** shift routing from Canary/Green back to Stable/Blue; stop sending new requests to `v2`.
3. **`v2` breaks shared infrastructure or data, affecting `v1` as well:** fix the underlying infrastructure, data, transaction, or dependency root cause; merely toggling a flag or changing routes may **not suffice**.

## 7. Connecting to the Four Deployment Strategies

**Recreate, Rolling Update, Blue-Green, and Canary** are four ways to organize replacing serving versions/infrastructure; they relate to but are not synonymous with feature releases.

| Strategy | How Deployment Happens | How Traffic Changes | Role of Feature Flags |
|---|---|---|---|
| **Recreate** | Stop old instances, start new version | May have a gap with no Ready backend | Can keep features OFF when the app returns, though it does not solve Recreate downtime |
| **Rolling Update** | Replace Pods in batches, tuning `maxSurge`/`maxUnavailable` | Service sends requests to new Pods once Ready; share shifts by Pod count and load | Keep new behavior OFF while two binaries co-serve; enable after rollout stabilizes |
| **Blue-Green** | Stand up Green alongside Blue | Cutover route once Green is ready; reversible | Test Green with flag OFF/ON in test scope, then release separately |
| **Canary** | Keep Stable and Canary simultaneously | Intentionally shift a share of traffic to Canary, ramping by metrics | Can toggle features per cohort independently; understand overlap between the two sets |

**Trade-offs:**

- Recreate is resource-simple yet may require downtime.
- Rolling saves resources compared to maintaining two full environments, but requires versions to be compatible while coexisting.
- Blue-Green needs two capacity fleets during transition; route switching is fast, yet a 100% cutover can impact all traffic if faulty.
- Canary limits exposure of bugs that only appear under live traffic, at the cost of requiring strong routing and telemetry.

These strategies are not mutually exclusive across layers. For instance, inside a Canary fleet you can still use Rolling Update to replace Pods; the Gateway then decides whether 5% or 25% of requests reach that fleet. Flags further decide who gets the new feature.

## 8. Health Checks, Observability, and Decision Criteria

A safe deployment has three layers of evidence:

### 8.1. Startup and Serving Capability

- **Startup probe:** has the app finished starting up?
- **Readiness probe:** can the Pod serve new requests? Failing readiness removes the Pod from the Service's ready endpoints.
- **Liveness probe:** is the process wedged badly enough to need a restart? Do not use liveness to restart every Pod whenever the DB flickers.

Also verify **graceful shutdown**: the Pod stops accepting new requests, finishes/handles in-flight requests cleanly, and allows sufficient connection draining time. Probes only reflect what the application reports and how they are configured; they do not automatically validate business correctness.

### 8.2. Where Traffic Actually Goes

When shifting routes, measure:

- Request counts by `app_version` or `backend`, rather than just reading weights in the manifest.
- Separate error rates and timeouts for Stable/Canary; p95/p99 latency and connection/draining state.
- Percentage of requests still hitting the old version during gradual shifting, including long-lived connections or sessions.

A 95/5 weight is an intended configuration; actual distribution can skew due to low request volume, sticky sessions, or router characteristics.

### 8.3. Who Actually Has the Feature Enabled

When enabling a flag, measure:

- Number of users/accounts assigned to the new variant and how many actually invoke the new code path.
- Business success rates, such as valid orders placed, payment error rate, or miscalculated promotions.
- Metrics broken down by both `app_version` and `flag_variant` so rollout defects are not confused with feature defects.

Avoid putting sensitive identifying data into high-cardinality metric labels; run cohort analysis through an access-controlled event pipeline when needed.

### Ramp or Halt Criteria (Practice Example)

```text
Proceed with Canary from 5% to 25% if:
- New backends are Ready with no abnormal restarts.
- Observation window has enough requests for comparison.
- Error rate and p95 latency stay within agreed thresholds.
- Order/payment metrics show no business errors.

Halt immediately and recover if:
- Incorrect pricing or corrupted data transactions appear.
- Canary error rate or timeout rate exceeds allowed thresholds.
- Routing skews abnormally or Stable degrades as well.
```

Thresholds and windows should be grounded in SLOs, real traffic, hourly load, and system criticality. Fixed numbers like 5% or “10 minutes” are examples, not universal standards.

## 9. Data Compatibility Enables All Three Controls

When `v1` and `v2` run concurrently or `v1` is kept for rollback, they typically share databases, queues, caches, and downstream services. This creates risk that **crosses route and flag boundaries**.

**Scenario:** `v2` renames DB column `promotion_amount` to `discount_total` and drops the old column upon deploy. `v1` still reads `promotion_amount` and fails even though 95% of traffic remains on `v1`. Routing back to `v1` or turning off the feature flag cannot help `v1` read a missing schema column.

A common compatibility approach is **Expand → Migrate → Contract**:

1. **Expand:** add new columns/fields in a backward-compatible way; retain old data for active consumers.
2. **Migrate:** let `v2` read both old/new formats and enforce compatible write rules; migrate existing rows and track progress.
3. **Verify:** test `v1` and `v2` read/write paths while coexisting, including flag toggles and route rollbacks; verify event/message contracts.
4. **Contract:** remove old columns/compatibility branches only after the rollback window expires and no dependent consumers remain.

Non-self-reversing side effects include external transactions, sent emails, emitted incompatible messages, and miscalculated records. These require dedicated data-fix or compensation workflows, reconciliation, and recovery. Code, routing, or flag rollbacks only change **future behavior**, not historical side effects.

## 10. Roll Back at the Right Layer to Reduce Impact Time

| Symptom | Typically Suitable Emergency Action | What to Verify Afterward |
|---|---|---|
| New feature miscalculates while core app is healthy | Disable release flag/kill switch | Logs show new branch stopped running; business outcomes return to normal |
| `v2` 5xx spikes even with flag OFF | Route traffic back to `v1` or set Canary weight to 0 | New requests land on stable backend; inspect in-flight requests |
| Entire new version fails to start/become Ready | Stop or run `kubectl rollout undo` if eligible | Old Pods Ready, Service has healthy endpoints; metrics recover |
| Errors occur after Blue-Green cutover | Switch route back to Blue if Blue is available and data-compatible | Request distribution and health metrics confirm Blue receives traffic |
| Migration broke shared schema, old version cannot read | Restore schema/data compatibility per runbook | Verify all clients, workers, APIs, and data correctness |

**A note on “fast”:** flags may be cached or propagate asynchronously; routers take time to apply new configs; Pods take time to restart. Always measure **actual effective time** and post-rollback impact, not just control command return time.

A minimal runbook should cover: decision maker, trigger conditions, how to turn the flag OFF, how to route back to Stable, how to roll back the image, data constraints, observation dashboards, incident notification rules, and recovery verification.

## 11. Guided Practice: Deploy First, Route Second, Release Last

**Context:** the team adds `new_promotion` to `checkout-api:v2`; `checkout-api:v1` is serving. The goal is to demonstrate the three separate actions and two corresponding stop paths.

**Prerequisites:** a cluster or cloud platform supporting two backends and weighted routing; a feature flag mechanism; usable `v1` and `v2` images; dashboards distinguishing `app_version` and `flag_variant`; test data. Assume `v1` lacks the new feature, while `v2` contains both old and new code behind the flag.

1. **Establish baseline:** run `v1`, route 100% to Stable, flag OFF. Record requests per version, error rate, p95 latency, and business success rate.
2. **Deploy `v2` separately:** create the new Canary Deployment/Service; verify `/ready` and smoke-test Canary directly without touching production routing. Prove `v2` is running while receiving no normal user requests.
3. **Shift 5% traffic:** update Gateway/Ingress/load balancer from `100/0` to `95/5`; keep flag OFF. Measure requests by backend and verify users still get old promotion behavior on both versions.
4. **Targeted feature release:** enable the flag for a specific test account or cohort; send that cohort's requests through the `v2` backend; confirm only the enabled cohort runs the new promotion logic. Note that with random 95/5 routing, a user may hit both `v1` and `v2`; for deterministic testing, pin the cohort route or target the Canary backend directly during validation.
5. **Inject controlled fault in new branch:** simulate miscalculation on test data; turn off the flag, measure effective propagation delay, and verify the old branch works even while Canary still receives traffic.
6. **Simulate general `v2` failure:** with flag OFF, inject a `v2`-only failure; set weights back to `100/0`, verify new requests go to Stable and metrics recover. Compare response speed between traffic rollback and flag rollback.
7. **Test data compatibility:** add a field via Expand–Migrate–Contract, run both versions side-by-side; do not remove the old field until rollback is no longer needed. Verify route rollback does not trigger schema errors in `v1`.
8. **Expand and conclude:** once both technical and business metric layers pass thresholds, expand traffic and cohort. Schedule removal of the temporary flag after the feature stabilizes.

### Result Recording Template

| Test | Expected Result | Evidence to Save |
|---|---|---|
| Deploy `v2` with 100% route to `v1` | `v2` running/Ready, users still hit `v1` | `kubectl get pods`, response version, request metrics |
| Route 5% Canary, flag OFF | Some requests hit `v2` without enabling the new branch | Requests by backend, `flag_variant` logs |
| Enable flag for test cohort | Only matching cohort hitting `v2` backend receives new behavior | Per-user/cohort test cases, business metrics |
| Turn off flag | New behavior stops within flag propagation latency | Flag change history, old/new branch logs |
| Shift route back to Stable | New requests to Canary drop to 0 once route takes effect | Gateway status, per-backend request metrics |
| Revert to `v1` after compatible migration | Old app continues reading and writing valid data | DB/API tests, schema error logs |

### Self-Check Questions

1. **A new image has been pushed to the registry. Is that a successful deployment?**  
   *Not yet; a new image is an artifact. Deployment requires the version to be placed into the environment and running in the desired state.*

2. **A `v2` Deployment has all Pods Ready. Do users see the new feature yet?**  
   *Not necessarily. Requests may not be routed to `v2` yet; even if they are, the feature flag could still be OFF.*

3. **Why do 5% Canary routing and 5% flag targeting not mean the same thing?**  
   *Routing splits requests/backends; targeting splits access to behavior by user cohort or conditions.*

4. **Why can disabling a flag not replace an image rollback?**  
   *Because a flag only guards code paths placed behind conditionals; it cannot protect against startup, configuration, dependency, resource, schema, or platform-level bugs.*

5. **Why can rolling back routing to Blue still fail?**  
   *Because Blue may be incompatible with data written by Green, or shared resources may have been altered.*

## 12. Principles to Take into Real Environments

- Clearly label **deployment version**, **routing target**, and **feature variant** in dashboards and change logs.
- Verify the system works properly with the flag OFF, including when **two versions run side-by-side**.
- Distinguish request-level traffic from user-level targeting; use deterministic cohort assignment when business logic requires it.
- Do not increase Canary or cohort percentages just because Pods are Ready; require reliable technical and business metrics against baseline.
- Prepare rollback points across all three layers: image/revision, route/weight, and flag/rule; test rollback against realistic data schemas.
- Clean up temporary release flags once a release is complete and safe; avoid long-term accumulation of dead branches.

**Conclusion:** deployment decides **which version is running**, traffic shifting decides **which version receives requests**, and feature release decides **who gets the new behavior**. By cleanly separating these three layers, DevOps teams can pair Rolling Update, Blue-Green, and Canary with feature flags to control downtime, resources, blast radius, impact observability, and appropriate rollbacks on Kubernetes or cloud.
