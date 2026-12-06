# Understanding Shadow Traffic and Mirroring Request Copies to a Test Version

**Shadow traffic** is a technique that copies a portion of requests going to the production version and sends the copies to a test version. The production version continues processing the requests and returning responses to users; responses from the shadow version are discarded and do not replace real responses. This allows the operations team to observe how the new version handles production-like data and load without exposing its results to the user-facing path.

This lesson belongs to the **Traffic Mirroring** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. It helps learners understand request mirroring, distinguish shadow traffic from Canary and A/B testing, choose mirroring points, protect data and prevent side effects, implement mirroring on Kubernetes/service mesh or reverse proxies, and evaluate results before making a release decision.

## 1. How does shadow traffic work?

In request mirroring, a router or proxy creates a copy of a request and sends that copy to a shadow backend. The original request still goes to the stable backend along the normal path.

```text
                         Client
                           |
                           v
                      Gateway / Proxy
                           |
                 +---------+----------+
                 |                    |
         Original request        Request copy
                 |                    |
                 v                    v
             Stable v1             Shadow v2
                 |                    |
                 v                    v
        Response to client    Response discarded
                                      |
                                      v
                              Log / Metric / Compare
```

For example, `checkout-api:v1` receives a request to calculate shipping fees. The gateway forwards the original request to `v1` and simultaneously sends a copy to `v2`. Users still receive the result from `v1`; `v2` processes the copy and writes metrics or comparison results to a separate observation store. If `v2` fails or is slow, its error response is not returned to the client through the mirror path.

Shadow traffic is useful for checking:

- Whether the new version can parse production payloads and handle real-world data cases.
- Whether new queries, algorithms, or logic produce different results compared to the current version.
- Performance, CPU, RAM, connection pools, and latency of the new version under near-real load.
- Compatibility with APIs, message schemas, legacy data, and edge cases.
- System behavior on requests that are hard to reproduce with manual test datasets.

Mirroring does not prove that all production behavior is safe. Shadow responses are usually not used to answer clients, so a separate mechanism is needed to collect and compare results. Additionally, copied requests can cause side effects if the shadow application writes to a database, sends notifications, or calls external services.

## 2. Original request flow and shadow request flow

A typical deployment follows these steps:

1. The client sends a request to the production address.
2. The gateway/proxy forwards the original request to the stable backend.
3. The mirror component creates a copy according to a configured percentage or condition.
4. The copy is sent to the shadow backend; metadata may be added to identify it as a mirrored request.
5. Stable processes the request and returns the response to the client along the normal flow.
6. Shadow processes the copy; its response is not used as the production response.
7. Metrics, logs, traces, or computation results are collected to compare the two versions.

The key distinction is that **discarding the response** does not mean **skipping execution**. The shadow backend still consumes CPU, RAM, and database connections, and may perform write operations. If a request contains commands to create an order, process a payment, or send an email, the copy may execute the action a second time unless designed to prevent it.

### Synchronous or asynchronous mirroring?

Many proxies send mirror traffic without waiting for the shadow response before returning the original response. This reduces direct impact on client latency, but it does not guarantee that shadow receives every request: an overloaded shadow backend, network errors, or queue limits can drop copies. Some implementations may read or buffer the request body before forwarding, so it can still affect proxy memory, I/O, and processing time.

Do not assume every platform has the same semantics. You must verify the implementation regarding when copying happens, how bodies are handled, timeouts, retries, sampling, payload limits, and behavior when shadow is unhealthy.

## 3. Distinguishing Shadow Traffic, Canary, Blue-Green, and A/B Testing

These techniques can all run a new version alongside the current version, but their responses and goals differ.

| Technique | Requests to the new version | Response used for users? | Goal |
| --- | --- | --- | --- |
| **Shadow traffic** | Request copies are sent to the test version | No; shadow responses are discarded | Observe behavior and compare without changing production responses |
| **Canary** | A portion of real requests is routed to the new version | Yes; clients receive responses from the new version | Evaluate the release on a portion of users/traffic |
| **Blue-Green** | Traffic is switched from the Blue environment to Green | Yes; Green returns production responses after cutover | Switch environments after verifying Green |
| **A/B Testing** | Users are split into variants according to an experimental design | Yes; each group receives the experience of its assigned variant | Measure impact on user behavior or product outcomes |

Shadow traffic is appropriate when a team wants to observe the new version without letting its responses affect users yet. Canary is appropriate when both the response and the real journey of a group of users need to be validated. A/B testing usually requires a hypothesis, cohort assignment, and statistical analysis methodology; shadowing does not automatically create a valid A/B test.

A team can use shadow traffic first, then Canary, and only then promote fully. For example, shadow checks payload handling and load; Canary validates new responses on a small scope; finally, a rollout or Blue-Green transition makes the new version primary.

## 4. Choosing the request mirroring point

The mirror point should be located where the request path can be observed and controlled without increasing risk to the production flow.

| Mirror point | How it works | When appropriate | What to verify |
| --- | --- | --- | --- |
| API Gateway / Cloud Load Balancer | Copies requests before sending them to the backend | Many clients enter through a centralized entry point | Body support, sampling, timeouts, and provider data policies |
| Ingress / Gateway API controller | Mirrors requests at the cluster entry layer | Services run on Kubernetes and the controller supports it | API/feature support, route status, and implementation limits |
| Service mesh sidecar / waypoint | Proxy in the mesh copies requests to a shadow destination | Microservices needing per-service or per-route mirroring | Control plane, data plane, mTLS, headers, and telemetry |
| Reverse proxy | Configures mirror subrequests to a separate upstream | Teams self-operating NGINX/Envoy/HAProxy or equivalent proxies | Body buffering, reloads, upstream security, and behavior on shadow failure |
| Application | Code actively sends a copy to a shadow worker or endpoint | Need business-logic payload filtering or transformation | Avoid latency impact, avoid duplicate side effects, and manage retries |

Prefer mirroring at a single point where scope can be controlled and both original requests and copies can be observed. If there are multiple ingresses or internal call paths bypassing the gateway, a single mirror point may not cover all traffic. Conversely, mirroring at multiple layers can duplicate the same request; clearly identify which requests have already been mirrored and use a correlation ID to detect duplicate copies.

## 5. Mirroring a portion of traffic

You do not need to send 100% of production requests to shadow. The mirror rate should be based on testing objectives, shadow version capacity, and infrastructure cost.

| Illustrative mirror rate | Goal | When to be cautious |
| ---: | --- | --- |
| 1% | Check connectivity, payload parsing, and basic flows | Low traffic may not yield enough samples |
| 5–10% | Observe more request types and data variations | Measure capacity and side effects before increasing |
| 25–50% | Test significant load or infrequent flows | Shadow resource usage may scale nearly linearly with copied request volume |
| 100% | Evaluate nearly the entire traffic distribution | Can nearly double part of processing load and create data risks if not isolated |

Mirror rate is usually request-based sampling or a proxy-specific mechanism, not a guarantee that every request type is sampled uniformly. Inspect distribution by method, path, tenant, region, body size, and transaction type. If you mirror only 5% of total requests while rare payment requests are seldom picked, the team may miss critical flows.

You can combine percentage with filter conditions, such as mirroring only `GET /checkout/quote` or only requests whose tenant belongs to a test group. For write requests, mirror only when side-effect prevention mechanisms or an isolated data environment are in place.

## 6. Preventing side effects when replaying requests

This is the most critical requirement when sending production copies to a test application. Mirrored requests usually preserve the method, path, headers, and possibly the body. If shadow behaves identically to production, a single request can cause two writes or two external system calls.

Examples of risks:

- `POST /orders` creates a second duplicate order.
- A payment endpoint calls the provider and charges the customer again.
- The service sends two emails or two SMS messages to the same person.
- A worker emits a new event causing consumers to perform duplicate actions.
- A webhook is sent again to a partner.
- Shadow writes to the production database, corrupting data or affecting real queries.

Risk mitigation measures:

1. **Read-only mode:** configure the shadow application as read-only or block write operations at the application/database layer.
2. **Data isolation:** use a separate database, cache, queue, object storage, and search index for shadow.
3. **Egress blocking:** prevent shadow from calling production payment gateways, email/SMS providers, webhooks, or partner APIs.
4. **Dependency mocking:** use sandboxes or mocks for services with side effects.
5. **Idempotency:** if write flows must be tested, use idempotency keys and a separate namespace; do not rely on it as the sole safeguard when two environments share data.
6. **Exclude dangerous requests:** filter out unsuitable methods/paths or transaction groups before mirroring.
7. **Shadow metadata:** attach an internal flag so the application knows the request is a copy and switches to a no-side-effect mode.

Do not simply add an `X-Shadow-Request: true` header and assume it is safe. The application must verify that header through a trusted entry path, client headers must not be allowed to spoof it, and all write/call-out paths must actually honor shadow mode. If shadow has write permissions to the same production database, a bug in code can still corrupt data.

## 7. Protecting data and credentials

Production requests may contain personal data, tokens, cookies, addresses, payment data, or sensitive business information. Copying requests means copying data; the team must define which data is permitted to enter the test environment.

Before enabling mirroring:

- Capture only the fields needed for the testing goal; strip or mask unnecessary data.
- Replace production tokens/cookies with shadow-specific credentials or remove them if downstream authentication is not required.
- Tokenize or synthesize emails, phone numbers, addresses, customer IDs, and identifying information.
- Use encrypted and authenticated channels between the proxy and shadow backend.
- Restrict read access to shadow logs, traces, payloads, and data stores.
- Set an appropriately short retention period with deletion and audit mechanisms.
- Do not log raw bodies, Authorization headers, or cookies without justification and proper authorization.

Do not forward `Authorization` headers, session cookies, or partner credentials verbatim to shadow by default. If the test version needs to authenticate against dependencies, issue dedicated least-privilege credentials that only access sandboxes. Ensure mirrored requests do not bypass network boundaries or policies of the test environment.

## 8. Comparing results between stable and shadow

Because shadow responses are not returned to clients, the team needs a way to collect results for evaluation. You can use structured logs, metrics, traces, comparison tables, or a comparison worker.

A comparison workflow might look like this:

1. Attach a shared `trace_id` or `correlation_id` to both the original request and the copy.
2. Tag `release_id`, `backend_role=stable|shadow`, and `mirror_sample` in telemetry.
3. Collect status, latency, exceptions, and normalized business results.
4. Normalize non-meaningful differences such as timestamps, internal request IDs, or unstable field ordering.
5. Compare key values such as shipping fees, taxes, eligibility status, or routing decisions.
6. Classify discrepancies: expected differences, data-induced differences, execution errors, or logic bugs.
7. Store results by version and request group so failure conditions can be reproduced.

Example comparison table:

| Request ID | Stable result | Shadow result | Assessment |
| --- | --- | --- | --- |
| `req-001` | Fee 25,000 VND | Fee 25,000 VND | Match |
| `req-002` | Fee 0 VND due to waiver | Fee 15,000 VND | Investigate waiver rule |
| `req-003` | HTTP 200 | HTTP 500 | Shadow processing error |
| `req-004` | Duration 80 ms | Duration 145 ms | Performance delta to evaluate |

Do not compare raw responses mechanically. Certain fields change with time, random IDs, result ordering, or asynchronous data. Define beforehand which fields must match exactly, which have tolerances, and which are ignored. Do not store sensitive payloads solely for comparison; prefer storing normalized values or safe fingerprints.

## 9. Configuring mirroring on a service mesh with Istio

Istio `VirtualService` supports mirroring requests to a destination. The example below routes original requests to stable and mirrors 10% of requests to the shadow Service:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: checkout
  namespace: checkout
spec:
  hosts:
    - checkout.example.com
  http:
    - route:
        - destination:
            host: checkout-stable
            port:
              number: 80
          weight: 100
      mirror:
        host: checkout-shadow
      mirrorPercentage:
        value: 10.0
```

This is an illustrative configuration for a cluster with Istio installed and corresponding Services deployed. Verify the actual Istio version, API resources, host/port, namespace, gateway, and policies. `mirrorPercentage` limits the percentage of requests mirrored; responses from the mirror destination are not used in place of the primary route's response. Specific behavior for headers, bodies, and sampling must be verified against the running version.

Before applying, configure `checkout-shadow` in safe mode: no writes to production data, no calls to real payment/email/webhook systems, and only accepting requests from authorized proxies/mesh. Use metrics distinguishing `checkout-stable` and `checkout-shadow` to verify the actual mirror rate.

Check resources and telemetry in the cluster:

```bash
kubectl get virtualservice checkout -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api -L version
kubectl get service checkout-stable checkout-shadow -n checkout
```

Label and resource names must match the cluster configuration. `kubectl get` confirms that resources exist; it does not prove the proxy received the configuration or that requests are being mirrored. Inspect Istio proxy/config status and request metrics at the shadow backend.

## 10. Configuring mirroring with NGINX

NGINX provides the `ngx_http_mirror_module` module to create mirror subrequests. Simple example:

```nginx
location / {
    mirror /mirror;
    mirror_request_body on;

    proxy_pass http://checkout_stable;
}

location = /mirror {
    internal;
    proxy_pass http://checkout_shadow$request_uri;
    proxy_set_header Host $host;
    proxy_set_header X-Shadow-Request "true";
    proxy_set_header X-Original-URI $request_uri;
}
```

The example assumes `checkout_stable` and `checkout_shadow` upstreams are already defined in the `http` context. `mirror /mirror` creates an internal subrequest; the subrequest response is not used as the main request response. `mirror_request_body on` includes the body in the subrequest, but it may cause NGINX to read/buffer the request body before forwarding, affecting memory, I/O, and latency.

Before using in production, verify that the module is built/loaded, that `proxy_pass` preserves the intended URI, timeouts, and buffering properly, and confirm shadow performs no side effects. Run `nginx -t` before reloading and observe logs/metrics on both upstreams. Actual configurations may need URI, header, and mirror method adjustments based on NGINX version and topology.

## 11. Limitations of Kubernetes Gateway API and Service

A standard Kubernetes Service selects endpoints by selector; it does not automatically copy a request to two Services. Gateway API has filters and features that depend on version and controller; not all implementations support request mirroring identically.

When choosing Gateway API or an ingress controller, check:

- Whether the controller supports the corresponding request mirror/filter.
- The API version and feature support in the current cluster.
- Mirror percentage, body size, method/path filters, and timeouts.
- Whether mirror responses are excluded from client responses with the proper semantics.
- Whether the configuration was accepted by the controller and programmed into the data plane.
- How to measure original request counts and copies reaching shadow.

If the controller does not support it, you can use a service mesh or reverse proxy with mirroring capabilities. Do not try to simulate mirroring by adding both stable and shadow pods to one Service selector; doing so distributes original requests across both backends instead of sending a copy, altering production responses and turning the behavior into load balancing/Canary.

## 12. Managing load and fidelity of the test

Shadow traffic consumes additional resources. If 100% of requests are mirrored, the system may nearly double processing at the application tier, though actual overhead depends on body size, caching, database, background tasks, and filtered request ratio.

To keep the test safe and meaningful:

- Start at a low rate and increase based on measured capacity.
- Set CPU/memory requests/limits and quotas for shadow workloads.
- Monitor queues, connection pools, database load, and egress separately.
- Cap concurrency or rate at the shadow backend if possible.
- Use route/tenant sampling to prioritize flows needing evaluation.
- Do not let shadow contend for production resources to the point of degrading stable SLOs.
- Test large request bodies, uploads, streaming, and timeouts because they can increase copying overhead.

Shadow traffic also cannot always reproduce real conditions. If shadow uses a different database, cold cache, mocked dependencies, or masked data, performance and logic results may differ from production. Document what was reproduced, what was substituted, and which conclusions are constrained by the shadow environment.

## 13. Observing and evaluating shadow criteria

A shadow dashboard should include dedicated metric groups:

| Group | Metrics | Question |
| --- | --- | --- |
| Mirror coverage | Original requests, copies, ratio by route/method | Has shadow received the right types of requests to evaluate? |
| Processing quality | Status codes, exceptions, parse errors, timeouts | Does the new version handle production payloads successfully? |
| Logic equivalence | Match rate, discrepancy types and magnitudes | Which differences are expected and which are bugs? |
| Performance | p50/p95/p99, CPU, RAM, queue lag | Can shadow handle the target load? |
| Production resources | Stable latency/errors, proxy CPU/memory | Is mirroring impacting the primary service? |
| Side effects | Blocked writes, events, call-outs | Is shadow mode truly free of unintended effects? |
| Data protection | Masked payloads, access logs, retention | Is data handled per approved policy? |

Before enabling mirroring, define the run duration, minimum sample count, critical flows, and stop conditions. Stop or lower the rate immediately if the proxy overloads, stable latency increases, shadow causes side effects, or sensitive data is routed outside approved scope.

## 14. Practice: mirroring requests to a test version

**Context:** `checkout-api:v1` is serving production. The team prepared `v2` with a new fee calculation algorithm. The environment runs Kubernetes and Istio; the team wants to send 10% of fee quote requests to `v2` to compare results while users continue receiving responses from `v1`.

### Part A — Prepare the shadow backend

1. Create a separate Deployment/Service for `checkout-shadow` and label the release `v2-shadow`.
2. Configure read-only mode or an isolated database; block payments, emails, SMS, webhooks, and egress to external systems.
3. Remove or replace production credentials; use sandbox credentials if dependencies must be called.
4. Set up separate logs/metrics, correlation IDs, and a store for normalized results.
5. Verify readiness and capacity of the shadow backend.

### Part B — Enable mirroring at a low rate

1. Configure the primary route to keep sending 100% of requests to `checkout-stable`.
2. Configure mirroring for a small percentage of eligible requests to `checkout-shadow`.
3. Send test requests and confirm clients only receive responses from stable.
4. Verify shadow receives the right copies, carries identifying metadata, and causes no side effects.
5. Monitor proxy, stable, and shadow to ensure mirroring does not affect SLOs.

### Part C — Compare results

1. Collect normalized responses/results from stable and shadow by shared correlation ID.
2. Compare fees, applied rules, statuses, and processing errors.
3. Classify expected discrepancies versus discrepancies requiring investigation.
4. Increase the mirror rate only when sufficient capacity exists and prior step results are satisfactory.
5. Test large request bodies, edge cases, and infrequent flows.

### Part D — Stop mirroring and conclude

1. Disable the mirror filter/rule or set the mirror percentage to 0.
2. Verify stable still receives requests normally and shadow no longer receives new copies.
3. Wait for in-flight mirrored requests to finish; check remaining queues and tasks.
4. Reconcile data and confirm no side effects occurred.
5. Archive the results report, data scope, mirror rate, sample count, and test limitations.

### Result log sheet

| Item | Evidence to record |
| --- | --- |
| Mirror point | Gateway, mesh, proxy, or application; rationale for selection |
| Rate and filters | Sampling, method/path, cohort, and run duration |
| Coverage | Original requests, copies reaching shadow, mirror delivery errors |
| Responses | Confirmation client responses came from stable; shadow responses stored/compared separately |
| Side effects | Read-only, separate database, egress policy, and blocked write/call-out counts |
| Data | Masked/tokenized fields, credentials, access permissions, and retention |
| Results | Match rate, errors, latency, resources, and business discrepancies |
| Production impact | Stable SLOs and proxy load before/after enabling mirroring |
| Stopping mirror | Timestamp, confirmation of no new copies, and drained tasks |

## 15. Lab completion criteria

Learners complete this lesson when they can:

1. Explain shadow traffic and distinguish original requests from copies.
2. Distinguish mirroring from Canary, Blue-Green, and A/B testing based on responses returned to users.
3. Choose an appropriate mirror point at the gateway, service mesh, reverse proxy, or application layer.
4. Configure mirror rates/filters and verify copies actually reach the test backend.
5. Prevent unintended data writes, payments, notifications, and webhook calls.
6. Protect tokens, cookies, and sensitive data in mirrored requests and telemetry.
7. Compare stable/shadow results using correlation IDs and normalization rules.
8. Evaluate resource costs, sample coverage, and limitations of the shadow environment.
9. Turn off mirroring, verify stable continues serving, and store evidence of results.

Shadow traffic enables observing a test version using production-originated requests while users still receive responses from the stable version. The value of this technique depends on controlling side effects, protecting data, measuring coverage accurately, and comparing results per request.
