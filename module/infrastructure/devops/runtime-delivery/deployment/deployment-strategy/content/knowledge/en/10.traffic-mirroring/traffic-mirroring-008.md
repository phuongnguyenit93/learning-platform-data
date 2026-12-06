# Distinguishing Live Mirroring from Recorded Traffic Replay

**Chapter: Traffic Mirroring**

This lesson belongs to module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. When testing a new version before shifting production traffic, operations teams can feed real requests to a test version in two ways: copying requests live as they pass through the system (live traffic mirroring/shadowing) or recording requests and replaying them later (recorded traffic replay).

Both techniques help test a new version with data close to real behavior, yet they differ in timing, repeatability, dependency state, representativeness, and side-effect controls. Live mirroring shows how the application reacts to ongoing traffic; replay runs a controllable and repeatable set of requests. Choose the right technique for the testing question and protect production from doubled load or duplicated actions.

## 1. How do the two techniques work?

### Live traffic mirroring

A proxy, gateway, or service mesh creates a copy of a request passing through the system and sends that copy to a test backend. The original request still goes to the backend serving users; the response from the test backend is typically discarded and not returned to the client.

Illustrative flow:

~~~mermaid
flowchart TD
    C["Client"] --> G["Gateway / Service Mesh"]
    G -->|Original request| S["Serving Stable"]
    G -.->|Near real-time copy| N["Shadow / Candidate"]
    S -->|Official response| G
    G -->|Official response| C
    N -.->|Results for analysis only| O["Logs / Metrics / Traces"]
~~~

Key point: if 20% of requests are mirrored, the system still routes original requests to Stable normally and generates extra copies for roughly 20% of eligible requests. This is not an 80% Stable / 20% Candidate traffic split like Canary. Candidate receives additional copies while Stable continues receiving original requests.

If 100% is mirrored, Candidate may receive nearly the entire route-matched traffic alongside Stable's live load. Overall backend load can therefore rise significantly.

### Recorded traffic replay

The system records requests or events in a replayable format. Later, a replay tool reads the stored dataset and sends requests to a target environment at a chosen rate, order, or schedule.

Illustrative flow:

~~~mermaid
flowchart TD
    C["Production client"] --> G["Gateway / Capture"]
    G --> S["Stable serves original request"]
    G --> R["Filtered and data-protected recording store"]
    R --> P["Replay controller / Load generator"]
    P --> N["Candidate / Test environment"]
    N --> O["Results, logs, metrics, and traces"]
~~~

Replay can run minutes or hours later, or in an isolated staging environment. Operators can replay the same request set repeatedly, vary speed, filter by route, or select a specific time window.

A replay record is typically application-layer data such as method, path, allowed headers, sanitized body, and timestamp. It is not necessarily a full capture of TCP/IP packets, TLS sessions, socket state, or all server-side dependency calls.

## 2. Comparing live mirroring and replay

| Criterion | Live traffic mirroring | Recorded traffic replay |
|---|---|---|
| Timing | Nearly simultaneous with production requests | After requests have been recorded |
| Data source | Live requests passing through proxy/gateway | Stored request or event recordings |
| Representativeness | Reflects current traffic and live distribution at runtime | Reflects collected dataset; may be stale or miss flows |
| Repeatability | Hard to reproduce exact same request sequence and state | Can replay the same dataset multiple times |
| Rate control | Driven by source traffic rate and mirror percentage | Can set rate, concurrency, order, and schedule |
| Dependency state | Uses current production state if pointed there | Depends on snapshots, seeded data, and replay environment |
| Side effects | Risk of executing writes a second time during mirroring | Risk of repeating side effects on every replay run |
| Latency | Observes near real-time behavior; shadow responses do not reflect client latency | Measured in replay environment, not raw production latency |
| Data security | Copies may hold live sensitive data in transit | Data stored longer; requires governance, sanitization, and access control |
| Cost | Adds Candidate load while production runs | Storage cost and replay compute; can run off-hours |
| Best suited for | Request compatibility, behavior under live traffic, data-specific bugs | Regressions, bug reproduction, comparing versions on identical inputs, controlled load tests |

Neither technique guarantees correctness on its own. Mirroring may miss requests due to sampling or proxy limits; replay may lack prior database state and preceding event sequences. Interpret results within the scope of data actually tested.

## 3. Live mirroring is not Canary

Both mirroring and Canary can send requests to a new version, yet their purpose and user impact differ.

| Characteristic | Mirroring | Canary |
|---|---|---|
| Original requests | Continue going to Stable | A slice of original requests shifts to Candidate |
| Candidate responses | Normally discarded | Returned to users selected into Canary |
| Users affected by new responses | No under normal mirror flow | Yes |
| Candidate load | Receives extra copies alongside Stable load | Receives allocated traffic slice |
| Goal | Test behavior and compare without changing user responses | Evaluate the new version on a slice of real users |
| Post-test decision | Results inform whether to begin Canary | Can raise weight, hold, or roll back |

For example: setting Canary weight to 10% routes roughly 10% of original requests to Candidate and returns Candidate responses to clients. Setting mirror to 10% keeps original requests served by Stable, sends extra copies to Candidate, and never uses copy responses as official responses.

Thus, mirroring is a pre-traffic-shift validation technique, whereas Canary is an incremental traffic-shifting strategy. A system can run mirroring first and only then start Canary.

## 4. When to use live traffic mirroring?

Live mirroring works well when you need to observe Candidate under requests actually hitting production right now:

- Check whether the new application parses real requests, headers, and payloads properly.
- Detect differences in response schemas or processing logic.
- Evaluate Candidate when traffic varies naturally by hour, route, tenant, and region.
- Catch bugs triggered only by rare production data or parameter combinations.
- Observe CPU, memory, connection pool, and dependency usage under production-like traffic.

For example, a new version of `catalog-api` changes product filtering logic. Operations routes original requests to Stable while mirroring 10% of read requests to Candidate. Candidate logs normalized responses and processing metrics for comparison against Stable. Users continue receiving responses from Stable.

Mirroring is especially suited for read requests or side-effect-free processing. For write requests, isolation must be designed before enabling mirroring.

## 5. When to use recorded traffic replay?

Replay works well when repeatability and control are required:

- Reproducing a specific failing request or request sequence.
- Comparing two versions against the exact same set of requests.
- Regression testing after bug fixes.
- Testing varying rates or concurrency levels.
- Generating load in staging independent of live production traffic.
- Inspecting behavior across specific historical time windows or route groups.

For example, a bug triggers only when users update their cart after changing a shipping address. Operations selects the relevant request sequence, strips sensitive data, prepares matching state in staging, and replays it in order. Candidate can be re-tested repeatedly after each fix without waiting for users to trigger that scenario again.

Replay also helps performance testing, provided replay speed is controlled. Replaying historical requests too fast can create higher load than production and make results unrepresentative.

## 6. Side-effect risk: the first thing to control

Requests do more than read data. They can create orders, charge money, send emails, publish messages, update inventory, enqueue jobs, or trigger webhooks. If mirrored or replayed requests hit shared production dependencies, side effects happen twice (or more).

Example:

~~~text
Order creation request
       |
       +--> Stable: creates real order
       |
       +--> Candidate mirror: may create duplicate order
~~~

Discarding Candidate's response does not undo operations inside Candidate. Proxies only drop shadow responses; they do not automatically roll back databases, messages, or external calls.

Control measures:

1. **Separate databases:** Candidate writes to a dedicated database or prepared test data copy.
2. **Separate message brokers:** use dedicated topics/queues and test consumers.
3. **Block external side effects:** disable real emails, SMS, payments, webhooks, and outbound write APIs; substitute stubs or sandboxes.
4. **Use read-only identities:** grant read-only rights to Candidate when only comparing read processing.
5. **Idempotency:** use proper idempotency keys on target systems when write paths must be tested.
6. **Isolate schedulers and workers:** prevent Candidate from running duplicate crons, consumers, or background workers alongside Stable.
7. **Tag requests:** set `shadow` or `replay` in internal metadata so the application recognizes them and enforces safe policies.

Do not rely on checking a simple header that clients could spoof. Internal proxies should strip external forged values and attach authenticated metadata themselves. Backends must verify request origin and apply isolation policies accordingly.

## 7. Live mirroring on Kubernetes with Istio

Istio `VirtualService` supports routing original requests to the primary backend and mirroring a percentage to another subset. The example below sends all original requests to Stable and mirrors 20% of matching requests to Candidate:

~~~yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: catalog-api
  namespace: production
spec:
  host: catalog-api
  subsets:
    - name: stable
      labels:
        track: stable
    - name: candidate
      labels:
        track: candidate
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-api
  namespace: production
spec:
  hosts:
    - catalog.example.com
  http:
    - route:
        - destination:
            host: catalog-api
            subset: stable
          weight: 100
      mirror:
        host: catalog-api
        subset: candidate
      mirrorPercentage:
        value: 20
~~~

Key takeaways:

- Primary route has weight 100 to Stable.
- Mirror percentage 20 means roughly 20% of matching requests are copied to Candidate per Istio policy.
- Candidate receives extra copies; this is not an 80/20 split.
- Mirrored request responses are not returned to clients.
- Exact behavior depends on Istio version, gateways, retries, and routing configs; verify in staging first.

Both Deployments need labels matching the subsets:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api-candidate
  namespace: production
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-api
      track: candidate
  template:
    metadata:
      labels:
        app: catalog-api
        track: candidate
        version: "3.2.0"
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:3.2.0
          ports:
            - containerPort: 8080
~~~

Stable needs Pod labels `app: catalog-api` and `track: stable`. Service `catalog-api` must select both groups so Istio can resolve subsets; Service and port declarations must match the active cluster configuration.

Apply and verify in staging:

~~~bash
kubectl apply -f catalog-api-mirror.yaml
kubectl get virtualservice catalog-api -n production -o yaml
kubectl get destinationrule catalog-api -n production -o yaml
kubectl get pods -n production -l app=catalog-api -L track,version
kubectl get endpointslice -n production -l kubernetes.io/service-name=catalog-api
~~~

These commands verify configs and endpoints; they do not prove actual mirrored request counts. Confirm via access logs, metrics, or traces on Candidate carrying `traffic_type=shadow`.

## 8. Recording and preparing data for replay

A replay dataset should store application-layer requests using a versioned schema. Avoid capturing raw packets or all headers by default, as data may contain credentials and personal details.

Example sanitized record:

~~~json
{
  "schema_version": 1,
  "record_id": "capture-000184",
  "captured_at": "2026-11-30T10:15:20.125Z",
  "method": "POST",
  "path": "/v1/cart/preview",
  "headers": {
    "content-type": "application/json",
    "accept-language": "vi"
  },
  "body": {
    "items": [
      {"sku": "SKU-100", "quantity": 2}
    ],
    "region": "south"
  },
  "source_version": "3.1.0",
  "traffic_type": "user"
}
~~~

Preparation steps:

1. Define testing goals and choose target routes/requests.
2. Capture only necessary fields; strip `Authorization`, cookies, API keys, and secrets.
3. Mask or pseudonymize personal info, addresses, phone numbers, emails, and sensitive data.
4. Check whether stored data complies with organizational policies and retention limits.
5. Save timestamps, sequence order, or correlation IDs if request chains must be reproduced.
6. Version the capture schema so replay tools parse formats reliably.
7. Prepare matching data and dependencies in the replay environment.
8. Verify the dataset contains no operations capable of causing unintended side effects.

If a request depends on prior session, cart, or entity state, capturing only the final request may fail to reproduce bugs. Record the related request sequence or seed equivalent initial state in the test environment.

## 9. Controlled replay

A replay controller should support:

- Selecting records by time, route, request type, or error group.
- Capping requests/second and concurrency.
- Preserving order within a session when logic is order-dependent.
- Maintaining relative time intervals or accelerating intentionally.
- Attaching replay run IDs and record IDs to logs/traces.
- Stopping or resuming from checkpoints without unexpected side effects.
- Recording succeeded, failed, timed-out, or skipped records.

Illustrative pseudocode:

~~~text
for record in selected_records:
    request = sanitize_and_transform(record)
    request.headers["X-Test-Traffic"] = "replay"
    request.headers["X-Replay-Run"] = replay_run_id

    wait_until_rate_limit_allows_send()
    response = send_to_candidate(request)

    save_result(
        replay_run_id,
        record.record_id,
        response.status,
        response.duration,
        compare_with_baseline(record)
    )
~~~

This is conceptual logic; real implementations must use proper replay/load-test tooling and never inject client-spoofable internal headers into production. Replay should target only designated environments with explicit side-effect policies.

### Pacing modes

| Mode | Description | When to use |
|---|---|---|
| Original pacing | Preserves relative timing from original capture | Observing behavior under historical traffic cadence |
| Fixed rate | Sends at a predetermined requests/second | Comparing two versions at identical throughput |
| Accelerated | Speeds up by a factor, e.g., 2x or 5x | Capacity testing in test environments |
| Burst | Sends a batch of concurrent requests in a short window | Testing concurrency limits and spike resilience |
| Sequential | Sends each request after the previous completes | Reproducing order-dependent flows; not representative of parallel load |

Do not accelerate arbitrarily if Candidate shares databases or capacity-limited dependencies. Monitor CPU, memory, connection pools, queue lag, and downstream latency; halt replay if the test system or dependencies breach thresholds.

## 10. Comparing results between Stable and Candidate

The goal goes beyond checking whether requests return HTTP 200. Compare outputs on identical inputs and understand valid differences.

| Item | How to compare | Notes |
|---|---|---|
| HTTP status | Compare status codes between Stable and Candidate | Some endpoints may alter statuses under a new contract |
| Response schema | Compare required fields, data types, and structure | Ignore validly dynamic fields such as timestamps |
| Business result | Compare totals, statuses, lists, or computed values | Requires business-aware comparison rules |
| Errors | Compare new errors, resolved errors, and exception types | Separate bad inputs from version regressions |
| Latency | Compare p50/p95/p99 under matching load | Asynchronous mirroring yields no client latency for Candidate |
| Resources | Compare CPU, memory, connections, and queues | Mirror load gives Candidate additional requests |
| Side effects | Verify no duplicate production transactions or events | Cross-check databases and sandbox brokers |

With live mirroring, Candidate responses typically do not return to the gateway as user responses. To compare, Candidate must log normalized outcomes or emit metrics/logs linked by request ID. You cannot infer user latency from shadow processing time unless proxies measure or record separately.

With replay, identical records can run against Stable and Candidate in separate passes. Keep input data and environment state equivalent; if the first pass mutates the database and the second reads modified data, comparison is invalid. Use snapshot/resets, fixtures, or isolated environments to hold initial state constant.

Unstable fields can be normalized before diffing:

- Newly generated timestamps.
- Random IDs.
- Trace IDs or request IDs.
- Business-irrelevant element ordering.
- Environment-permitted field differences.

Never strip meaningful discrepancies such as calculated amounts, access decisions, transaction statuses, or missing data merely to make diffs look clean.

## 11. Protecting data and privacy

Both traffic mirroring and replay can copy payloads containing sensitive info. Replay raises risk further because data is persisted and outlives the original request.

Required controls:

- Minimize collected fields to only what is necessary.
- Redact or tokenize credentials, cookies, tokens, and personal data before storage.
- Encrypt captured data in transit and at rest.
- Enforce role-based read/write permissions and log audit accesses.
- Set retention and deletion workflows per data policy.
- Never use production data in staging without proper authorization.
- Never log sensitive bodies or headers simply for debugging convenience.
- Use synthetic data whenever scenarios can be reproduced without real data.

With live mirroring, Candidate must also be secured as a system exposed to production data. If Candidate sits in a less trusted network or account, restrict payloads, permissions, and dependency paths.

## 12. Limitations and causes of skewed results

### Live mirroring

- Proxies may skip mirroring some requests due to sampling or resource caps.
- Copied requests may reach Candidate later than original requests.
- Proxies may alter certain headers or metadata depending on implementation.
- Candidate does not necessarily share identical session or transaction state.
- Mirrored requests can increase backend and downstream load.
- Side effects can duplicate if unisolated.
- Shadow responses are discarded and do not represent client experience.

### Recorded replay

- Captures may omit headers, bodies, sequences, or context.
- Historical data may no longer match current schemas, databases, or dependencies.
- Fast replay alters concurrency and ordering.
- Anonymized data may lose properties that triggered bugs.
- A single isolated request may fail to reconstruct prior state.
- Replay can recreate side effects on every run.
- Staging latency cannot substitute for production measurements.

When a bug fails to reproduce, check capture completeness, initial state, request order, clocks, dependencies, feature flags, and pseudonymized user data.

## 13. Selection and operational workflow

| Question | Choose live mirroring when… | Choose replay when… |
|---|---|---|
| Need to test ongoing live traffic? | Yes | Not mandatory |
| Need to repeat exact same inputs multiple times? | Difficult | Yes |
| Need to test rare flows from the past? | Wait for recurrence | Can select saved records |
| Need to test under natural load? | Yes | Only with properly paced replay |
| Need direct control over speed and concurrency? | Constrained by source traffic and mirror policy | Directly controllable |
| Need to run in isolated staging? | Possible if mirror routes to staging | Well suited |
| Are there write requests? | Must isolate side effects | Must isolate side effects and reset data |

Recommended runbook:

**Step 1 – Define the test question**

- Testing incoming production requests or reproducing a recorded bug?
- Checking compatibility, regression, capacity, or correctness?
- Define metrics and pass/fail criteria before running.

**Step 2 – Classify requests and side effects**

- Separate read requests, write requests, and background tasks.
- Identify databases, queues, payments, emails, webhooks, and external dependencies.
- Choose isolation or mocking for Candidate.

**Step 3 – Prepare Candidate**

- Use explicit image digests and release IDs.
- Sync required configurations.
- Restrict permissions and network access.
- Separate metrics, logs, and traces by traffic type.

**Step 4 – Choose the technique**

- Use live mirroring to observe current requests.
- Use replay when identical inputs, repeatability, and rate control are needed.
- Combine both: mirror to discover real scenarios, selectively capture, then replay to reproduce and fix bugs.

**Step 5 – Run bounded trials**

- Start with a low mirror rate or replay rate.
- Monitor Candidate and dependency load.
- Verify requests cause zero production side effects.
- Stop immediately on misrouting, data leaks, or threshold breaches.

**Step 6 – Evaluate and clean up**

- Compare responses, business outcomes, errors, and latencies.
- Confirm every request carries the right traffic type tag.
- Store results by release ID and replay run ID.
- Disable mirroring/replay, revoke test credentials, and clean up temporary resources.
- Use passing results only as partial evidence before Canary or cutover.

## 14. Practice: comparing live mirroring with replay

Run in a lab or staging with dedicated Candidate, test database, and versioned telemetry. Never mirror live writes into production or replay side-effecting data directly.

**Step 1 – Prepare two versions**

- Deploy Stable and Candidate with distinct image digests.
- Attach `service_version`, `release_id`, and `traffic_type`.
- Provision a dedicated Candidate database or fixture.
- Disable real payments, emails, webhooks, and workers.

**Step 2 – Test live mirroring**

- Configure mirroring for a small percentage of read requests to Candidate.
- Keep original routing at 100% to Stable.
- Send representative traffic through the gateway.
- Confirm Stable returns responses to clients.
- Confirm Candidate receives copies and shadow responses never return to clients.
- Measure Candidate request counts, errors, latency, and resources.

**Step 3 – Capture a request batch**

- Select a specific time window or route.
- Save method, path, allowed headers, sanitized body, and timestamp.
- Strip tokens, cookies, and personal data.
- Attach record IDs and schema versions.
- Verify request chains include enough context to reproduce flows.

**Step 4 – Replay the same dataset**

- Prepare initial fixtures or snapshots.
- Replay at original pacing, then try a higher fixed rate within lab limits.
- Store replay run IDs and per-record results.
- Reset data between runs if requests mutate state.
- Compare Stable and Candidate outputs on identical inputs.

**Step 5 – Induce a controlled failure**

- Pick a reproducible discrepancy-inducing request.
- Confirm live mirroring detects the discrepancy when the request occurs.
- Save the sanitized record.
- Replay the record to verify reproduction after fixing Candidate.
- Confirm new outputs pass criteria.

**Step 6 – Conclude**

- Disable mirror rules or replay jobs.
- Verify Candidate no longer receives test requests.
- Confirm zero side effects or test data leaked to production.
- Save reports and evidence by release ID.

### Record log sheet

| Item | Result to record |
|---|---|
| Technique | Live mirroring / Recorded replay |
| Source | Route, capture window, or record set |
| Candidate | Version, image digest, release ID |
| Rate / speed | Mirror percentage, replay rate, and concurrency |
| Completeness | Headers/body/context and request ordering |
| Side effects | Isolated dependencies and verification outcome |
| Security | Redacted fields, access controls, and retention |
| Outcomes | Status, response diff, business diff, errors |
| Performance | Latency, CPU, memory, queues, and downstream load |
| Limitations | Unreproducible requests or state |
| Conclusion | Pass / Fail / Inconclusive and next steps |

## 15. Completion criteria

A traffic mirroring or replay test is verifiable when the operations team proves:

- The chosen technique fits the goal and original request handling is clearly understood.
- Live mirroring never lets Candidate responses alter official user responses.
- Replay uses a dataset with clear schema, provenance, and timestamps.
- Requests are tagged to separate user, shadow, and replay traffic.
- Side effects and production dependencies are isolated or controlled.
- Candidate has required configurations and initial input state for the test objective.
- Mirror percentages or replay rates stay within resource budgets.
- Responses and business results are compared under clear rules.
- Captured data is sanitized, protected, and deleted per retention.
- Testing can be stopped, zero remaining test traffic verified, and evidence archived by release ID.

Live mirroring provides near-real ongoing requests; replay provides identical inputs for controlled, repeatable testing. Understanding their differences in state, timing, side effects, and data lets operations teams apply both to evaluate Candidates before shifting production traffic.
