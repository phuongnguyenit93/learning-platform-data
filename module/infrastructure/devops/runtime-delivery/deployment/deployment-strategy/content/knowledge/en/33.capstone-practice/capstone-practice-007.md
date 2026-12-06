# Mirroring Test Traffic Without Creating Duplicate Writes or Notifications

> **Chapter: Capstone Practice.** In the DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observability, data compatibility assurance, and rollback on Kubernetes or the cloud. This capstone builds a shadow traffic stream for a candidate, validating live responses and load while ensuring the candidate does not write to production data, emit production events, or send duplicate notifications.

## 1. Capstone Objectives

A team is preparing to release **orders-api** version 3.2.0. Blue v3.1.0 continues serving users. The team wants to send a fraction of production requests to Green to compare behavior before deciding on Canary or cutover.

Requirements:

- Users continue receiving responses from Blue during the shadow phase.
- Green receives copies of selected requests and processes them to generate comparison results.
- Green's responses must never be returned to users.
- Green must not write data to the production database.
- Green must not create production outbox/events, publish messages, or run jobs causing side effects.
- Green must not send emails, SMS, webhooks, push notifications, or call real payment providers.
- Shadowing can be stopped immediately if candidate load or behavior breaches guardrails.
- Evidence confirms zero duplicate writes or notifications.

This is an integrated exercise across routing, isolation, data compatibility, security, observability, capacity, and recovery. Completing it requires configurations, a verification plan, and an evidence report—not merely enabling a mirror rule.

### 1.1. Required Outcomes

After this capstone, learners can:

1. Distinguish shadow traffic from Canary and replay.
2. Design request paths so stable responses remain the sole responses sent to clients.
3. Classify requests safe to mirror versus requests with side effects.
4. Isolate candidates using identities, database permissions, and network policies.
5. Block production writes, event publishing, and notifications across multiple layers.
6. Compare stable/candidate outputs using request/trace correlation.
7. Set RPS, concurrency, observation window, and stop-condition limits.
8. Rehearse pausing, cleanup, and an approval-gated transition to Canary.

## 2. How Does Shadow Traffic Work?

Shadow traffic (traffic mirroring) copies requests to a candidate while original requests continue being served by stable. The candidate processes the copy so the team can observe outcomes, while candidate responses are discarded; clients receive only stable responses.

~~~text
                        +--------------------+
Client ----------------> Ingress / Gateway   |
                        +---------+----------+
                                  |
                     Original request
                                  |
                                  v
                         +----------------+
                         | Blue / Stable  |
                         | v3.1.0         |
                         +-------+--------+
                                 |
                                 v
                         Response to client

                         Mirror copy
                              |
                              v
                    +----------------------+
                    | Green / Candidate    |
                    | v3.2.0 SHADOW MODE   |
                    +----------+-----------+
                               |
                    Compare / audit result
                               |
                               v
                      Discard candidate
                         response
~~~

Shadowing reveals how the candidate handles real payloads, yet does not prove the candidate is safe to serve users. Without isolation, the candidate still executes real code and creates real side effects.

### 2.1. Shadow Is Not Canary

| Attribute | Shadow Traffic | Canary |
| --- | --- | --- |
| Who receives responses? | Clients receive stable responses | A slice of clients receives candidate responses |
| What requests reach candidate? | Copies of original requests | Live requests routed directly to candidate |
| Candidate response | Discarded | Returned to clients |
| Side effects | Must be blocked or isolated | May create real business side effects by design |
| Goal | Compare behavior and load before promotion | Validate candidate on a subset of real users |
| Primary risks | Added load, data exposure, duplicate side effects | Impact on real users, data, and transactions |

Never call a flow Canary just because the candidate receives 5% of requests. If that 5% consists of copies and Blue still supplies responses, it is shadow traffic. If 5% of requests route to Green and Green answers users, it is Canary.

### 2.2. Shadow Differs from Replay

- **Shadow:** live incoming requests are copied near processing time.
- **Replay:** a saved set of events/requests is re-executed later.

Replay can re-trigger side effects if consumers are not idempotent. Shadow also risks side effects because the candidate executes code; both require data isolation and permission controls.

## 3. Capstone Architecture

Proposed model:

- Blue: **orders-api** v3.1.0, serving production traffic.
- Green: **orders-api-shadow** v3.2.0, receiving mirrored requests only.
- Gateway: keeps primary route to Blue, mirroring only permitted request types.
- Shadow database access: read-only replica or snapshot with reduced-sensitivity data.
- Shadow write sink: isolated database/schema if tests must simulate writes.
- Notification sink: fake provider or dedicated sandbox.
- Event sink: dedicated broker/topic; candidate lacks permission to publish to production.
- Observability: release ID, request ID, trace ID, and shadow marker.

~~~text
                        Production ingress
                               |
                  +------------+------------+
                  |                         |
             Original path              Mirror copy
                  |                         |
                  v                         v
             Blue v3.1                 Green v3.2
             Stable                   Shadow-only
                  |                         |
                  v                         +----> Read-only DB replica
          Production database              |
          and real providers                +----> Shadow audit store
                  |                         |
                  |                         +----> Fake notification sink
                  |                         |
                  |                         +----> Shadow event sink
                  |
          Real business effects
          only from stable path
~~~

Green must never share production writer credentials, notification credentials, event publisher credentials, or runtime identity with Blue. Separating Deployments while sharing all permissions provides no isolation.

## 4. Determining Which Requests May Be Mirrored

Do not mirror all requests upfront. Classify by method, endpoint, and side effects.

| Request | Default | Reason |
| --- | --- | --- |
| **GET /orders/{id}** | May mirror after redaction and read-only isolation pass | Reads data; still adds load and may expose PII |
| **GET /catalog/{id}** | Usually suitable | Read path; exercises cache and origin load |
| **HEAD /health** | No need for regular mirroring | Can use separate health checks |
| **POST /orders** | Do not mirror by default | May create orders, reserve inventory, emit events |
| **POST /payments** | Prohibited from production mirroring | May charge money or create payment intents |
| **PATCH /orders/{id}** | Do not mirror by default | May mutate state |
| **DELETE /orders/{id}** | Do not mirror by default | May delete data or trigger notifications |
| **POST /notifications** | Prohibited from production mirroring | May send duplicate emails/SMS/push |

### 4.1. Read-Only Does Not Mean Side-Effect-Free

A GET endpoint may still:

- Write access/audit events to the database.
- Update `last-viewed` timestamps or counters.
- Call billed services or mutate downstream state.
- Trigger cache fills, token refreshes, or session creation.
- Emit analytics events.

Inspect the actual call graph and dependencies. Classify by behavior, not solely by HTTP method.

### 4.2. Write Requests Requiring Logic Testing

To test how the candidate processes POST, PATCH, or DELETE, proceed only when all safeguards are in place:

1. Candidate runs in **SHADOW_MODE** or an explicitly engineered dry-run mode.
2. Production database grants only needed read permissions, zero write permissions.
3. Write paths go to a sandbox/isolated store if persistence must be tested.
4. Events/outbox go to a dedicated shadow sink.
5. Notifications/payments/webhooks use fake providers or sandboxes.
6. Network policies block egress to production write endpoints.
7. Tests prove zero side effects even along error or exception branches.

If these conditions cannot be proven, exclude write requests from mirroring. Never rely on an **X-Shadow-Mode** header as the sole safeguard.

## 5. Mandatory Safety Invariants

Before enabling mirroring, the team must agree on these invariants:

### Invariant A — Stable Is the Sole Response Source

Blue's response is returned to the client. Green's response must never overwrite, merge into, or retry into the client response path.

### Invariant B — Candidate Has No Production Write Permissions

Green's database identity has no INSERT, UPDATE, DELETE, schema migration, or side-effect-producing procedure privileges on the production database. When using a replica, the replica must be genuinely read-only at the database configuration level.

### Invariant C — Candidate Sends No Real Notifications

Green has neither credentials nor network paths to call production email, SMS, push, webhook, payment, or notification providers.

### Invariant D — Candidate Publishes No Production Events

Zero permission to publish to production topics/queues, and zero writes to production outbox records. If inspecting event output is required, use a separate shadow broker/topic.

### Invariant E — Mirrors Are Identified and Traceable

Every copy carries an internal marker, request/correlation ID, and release ID. Markers must be generated or validated by a trusted gateway; clients must never inject them to bypass policy.

### Invariant F — Limits and Kill Switch Exist

Defined maximum mirror percentage, RPS/concurrency caps, observation window, timeouts, and a rapid stop action.

### Invariant G — Data Is Protected

Payloads are minimized/redacted, unnecessary credentials are stripped, and retention is clearly enforced.

Never enable mirroring if a critical invariant remains unverified. "Candidate code promises not to write" never substitutes for database permissions and network controls.

## 6. Isolating the Candidate at the Application Layer

The candidate should support distinct execution modes, such as:

- **NORMAL:** processes business logic and side effects per production contract.
- **SHADOW:** computes/validates/reads data without creating production side effects.
- **SANDBOX:** writes to test stores and calls simulated providers.

Do not share one environment variable for both shadow and sandbox if the two modes carry different permissions.

### 6.1. Pseudocode for Shadow Execution

~~~typescript
type ExecutionMode = "normal" | "shadow" | "sandbox";

async function handleOrderRequest(request, dependencies) {
  const mode: ExecutionMode = dependencies.executionMode;

  const input = validateRequest(request);
  const currentOrder = await dependencies.orderReader.find(input.orderId);
  const decision = calculateOrderDecision(input, currentOrder);

  if (mode === "shadow") {
    await dependencies.shadowAudit.record({
      requestId: request.id,
      releaseId: dependencies.releaseId,
      decision,
      comparedAt: new Date().toISOString()
    });

    return {
      mode: "shadow",
      decision
    };
  }

  if (mode === "sandbox") {
    await dependencies.sandboxOrderStore.save(decision);
    await dependencies.fakeEventSink.publish(decision);
    await dependencies.fakeNotificationSink.record(decision);
    return { mode: "sandbox", decision };
  }

  await dependencies.orderWriter.save(decision);
  await dependencies.eventPublisher.publish(decision);
  await dependencies.notificationProvider.send(decision);
  return { mode: "normal", decision };
}
~~~

This pseudocode illustrates dependency boundaries, not a complete production implementation. Real applications must handle transactions, retries, idempotency, error handling, and authorization.

In SHADOW mode, code computes decisions without calling production writers, event publishers, or notification providers. **shadowAudit** must write to a dedicated store; never share the production outbox or business tables if that produces production writes.

### 6.2. Placing Side Effects Behind Dependency Boundaries

Do not scatter untested shadow-mode conditionals across dozens of files. Route side-effect actions through adapters/interfaces:

- `OrderWriter`
- `PaymentGateway`
- `EventPublisher`
- `NotificationProvider`
- `WebhookClient`
- `InventoryReservation`
- `OutboxRepository`

In shadow mode, inject no-op adapters without production permissions or sandbox-only adapters. Audit all indirect call paths, background tasks, callbacks, and error handlers.

### 6.3. Never Trust Client-Supplied Headers

Headers like **X-Shadow-Mode: true** can be spoofed by clients. The gateway must strip matching client-supplied headers and only attach internal markers to mirrored requests. The candidate should also verify workload identity or an appropriate trust boundary.

Markers only aid identification and execution-path selection. Database, broker, and egress permissions must still be independently restricted. If downstream services need to recognize shadow requests, propagate authenticated context rather than trusting arbitrary headers.

## 7. Database and Data Isolation

### 7.1. Choosing the Read Source for Candidate

Options:

| Source | When Appropriate | What to Verify |
| --- | --- | --- |
| Read replica | Need near-production data, read-only | Replica lag, read-only permissions, query load, PII |
| Snapshot/clone | Need reproducible point-in-time data | Freshness, cost, masking, access permissions |
| Synthetic dataset | Need logic and edge-case testing | Data representativeness |
| Sandbox database | Need write-flow validation | Never share production schema credentials or endpoints |

A read replica still contains production-like data and can still be overloaded. Grant minimal read privileges, throttle queries, and enforce data governance policies.

### 7.2. Read-Only Database Role

Conceptual PostgreSQL example:

~~~sql
CREATE ROLE orders_shadow_reader LOGIN;
GRANT CONNECT ON DATABASE orders TO orders_shadow_reader;
GRANT USAGE ON SCHEMA public TO orders_shadow_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO orders_shadow_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT ON TABLES TO orders_shadow_reader;
~~~

Adjust this example to match actual schemas and ownership. Inspect inherited roles, sequence privileges, functions/procedures, views, and `SECURITY DEFINER`; a function granted `EXECUTE` can create side effects even without direct table write grants. Ideally grant `SELECT` only on needed views/read models against a read replica.

Negative verification:

~~~sql
-- The following operations must be denied for orders_shadow_reader:
INSERT INTO orders (...);
UPDATE orders SET status = 'PAID' WHERE id = 'test';
DELETE FROM orders WHERE id = 'test';
~~~

Never execute write statements against production merely to prove denial. Run negative tests on staging/clones with matching schemas and permissions, then inspect roles/grants using read-only administrative tools.

### 7.3. Never Rely on Transaction Rollback as the Sole Barrier

A transaction can roll back while side effects outside the transaction still fire: outbound HTTP calls, published messages, procedure calls, writes to another database, or notifications. Database triggers and extensions can also perform unexpected actions.

Prefer read-only identities and dependency sandboxes. If transaction dry-run is required, audit every trigger, procedure, and external side effect before trusting rollback.

### 7.4. Sensitive Data Controls

- Strip tokens, cookies, authorization headers, and credentials from mirrored copies.
- Mask/anonymize PII where business logic permits.
- Never mirror payloads containing payment cards or security secrets.
- Restrict allowed tenants, paths, and fields.
- Encrypt in transit and at rest.
- Restrict access to shadow logs.
- Enforce retention and cleanup procedures for test data.

Never copy entire production payloads simply because the proxy can. Select the minimal data required to test the hypothesis.

## 8. Blocking Duplicate Events, Outbox Entries, and Notifications

A request mirrored twice can create duplicate side effects if the candidate shares dependencies with stable. Commonly overlooked sources include:

- Email/SMS/push notifications.
- Payment intents/charges/refunds.
- Partner webhooks.
- Events published to Kafka, RabbitMQ, cloud queues, or event buses.
- Transactional outbox.
- Inventory reservations/shipping labels.
- Analytics or audit events with downstream consumers.
- Background jobs, schedulers, or retry handlers.

### 8.1. Notification Providers

In shadow mode:

- Never supply production API keys.
- Block egress to real provider endpoints.
- Inject `NullNotificationProvider` or a fake sink.
- Record intended sends in the shadow audit store.
- When using a sandbox provider, verify it cannot message real addresses/phone numbers.

Do not merely check that the candidate skipped returning a notification response; verify the provider received zero requests.

### 8.2. Event Publishers and Transactional Outbox

If the candidate writes to the production outbox, production workers can dispatch messages even if the candidate never calls the publisher directly. Therefore:

- Deny candidate writes to the production database/outbox.
- Deny publish permissions on production brokers/topics.
- Use a dedicated shadow outbox and broker if event generation must be tested.
- Disable production consumers/schedulers inside the shadow namespace.
- Verify retry/dead-letter workers do not point at production.

### 8.3. Idempotency Does Not Replace Isolation

Idempotency keys prevent duplicate processing when the same business operation retries. However, a shadow candidate must never be allowed to attempt production side effects hoping idempotency keys will block them.

If the sandbox records simulated side effects, use a dedicated namespace/key such as **shadow:{releaseId}:{requestId}**. Never reuse production idempotency namespaces because the candidate could occupy keys or interfere with real requests.

## 9. Network Policies and Runtime Permissions

The candidate needs a dedicated service account and default-deny egress policy. Open routes solely to read-only dependencies and shadow sinks.

### 9.1. Default Deny Egress

Example NetworkPolicy for the **production-shadow** namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: shadow-default-deny-egress
  namespace: production-shadow
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
~~~

This policy requires a CNI supporting NetworkPolicy. It does not govern paths outside CNI enforcement, host networking, or separately configured egress gateways. Validate with live connectivity tests and cloud firewall/egress controls.

### 9.2. Allow Only DNS and Read-Only Dependencies

Illustrative policy allowing DNS and a PostgreSQL read replica:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: shadow-allow-read-dependencies
  namespace: production-shadow
spec:
  podSelector:
    matchLabels:
      app: orders-api-shadow
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: orders-read-replica
      ports:
        - protocol: TCP
          port: 5432
~~~

Labels and namespace selectors must match the actual cluster. For external managed databases, apply egress gateway/firewall/security-group rules by IP; standard NetworkPolicy does not filter by FQDN. Never add rules for payment, email, SMS, public webhooks, or production brokers.

### 9.3. Ingress Only from Trusted Mirror Paths

The candidate Service must not be public or reachable from arbitrary namespaces. Allow ingress solely from designated gateways/proxies and required health probes. In a service mesh, check `AuthorizationPolicy`/`PeerAuthentication` or equivalent policies as well.

### 9.4. Runtime Identity

- Dedicated ServiceAccount for Green.
- No production writer role.
- Do not mount Blue's Secrets unnecessarily.
- No production broker publish permissions.
- No notification/payment credentials.
- Read only configs and secrets required for shadow.
- Audit every permission exception.

## 10. Illustrative Istio Traffic Mirroring Configuration

The example below keeps primary routing on stable and mirrors only GET requests to the candidate. Stable and shadow Services are separate; **orders-api-shadow** sits in its own non-public namespace.

~~~yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: orders-api-shadow-mirror
  namespace: production
spec:
  hosts:
    - orders.example.internal
  gateways:
    - public-gateway
  http:
    - name: mirror-safe-get
      match:
        - method:
            exact: GET
      route:
        - destination:
            host: orders-api-stable.production.svc.cluster.local
            port:
              number: 8080
      mirror:
        host: orders-api-shadow.production-shadow.svc.cluster.local
        port:
          number: 8080
      mirrorPercentage:
        value: 10.0
    - name: stable-default-no-mirror
      route:
        - destination:
            host: orders-api-stable.production.svc.cluster.local
            port:
              number: 8080
~~~

Key points:

- Original requests still route to **orders-api-stable**.
- Only GET methods are mirrored in this example.
- Candidate responses are never returned to clients.
- Remaining methods hit the default rule without mirroring.
- **10.0** is an illustrative mirror percentage; start small and add rate/concurrency caps at the candidate.
- Verify CRD/API versions, Istio version, gateway, and destination services match your cluster.

This is a routing configuration example, not a complete security boundary. It does not prevent the candidate from writing to databases, publishing messages, or sending notifications. Those actions must be blocked at identity, database, broker, and network layers.

### 10.1. Never Mirror Write Methods by Default

To mirror POST for logic testing, add the rule only after the candidate passes all isolation tests. Candidate requests must run in dry-run/sandbox mode without production write privileges or real provider access. Never enable POST rules merely to boost coverage.

### 10.2. Separating Stable and Shadow Services

Example Service for candidate:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-shadow
  namespace: production-shadow
spec:
  selector:
    app: orders-api
    slot: green-shadow
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

Candidate Pods require labels **app=orders-api** and **slot=green-shadow**. Never share selectors with stable. The candidate Service should be referenced only by mirror rules or controlled internal test paths.

## 11. Load Limits and Production Protection

Shadowing returns no responses to users yet still consumes CPU, memory, network, proxy capacity, database read capacity, and observability ingestion.

Set dedicated budgets:

- Mirror percentage.
- Maximum RPS.
- Maximum concurrency.
- Candidate replicas and CPU/memory limits.
- Database read QPS.
- Timeouts and retries.
- Log/trace sampling.
- Observation window.

### 11.1. Recommended Ramp-Up

| Stage | Illustrative Mirror Rate | Observation Window | Condition |
| --- | ---: | --- | --- |
| Smoke | 0% live traffic; synthetic requests | 5–10 minutes | Isolation tests and health pass |
| Initial | 1% | 10–15 minutes | Zero side effects, errors within budget |
| Sample | 5% | 15–30 minutes | Candidate stable, dependency headroom sufficient |
| Expanded | 10–25% | Based on traffic volume | Sufficient samples for response diffs and latency |
| Broad | 50–100% | Only if needed | Capacity/privacy/side-effect controls proven |

Rates and durations are lab examples. Real campaigns must scale to traffic volume, sample size, endpoint mix, and SLOs.

### 11.2. Simple Load Formula

If production receives \(\lambda_p\) requests/second and mirror ratio is \(m\):

\[
\lambda_{shadow} = m \times \lambda_p
\]

If the candidate also receives synthetic test traffic \(\lambda_t\):

\[
\lambda_{candidate} = m\lambda_p + \lambda_t
\]

For example, with 600 RPS production, 10% mirroring, and 20 RPS synthetic load:

\[
600 \times 0.10 + 20 = 80\ RPS
\]

If each candidate request issues an average of 2.5 read-replica queries, the replica receives roughly 200 extra QPS from the candidate. Account for query fan-out and cache misses before increasing mirror ratios.

### 11.3. Stop Conditions

Pause or disable mirroring immediately when:

- Candidate triggers any production write, outbox entry, event, or notification.
- Candidate calls a side-effect endpoint outside the allowlist.
- Read replica or shared dependency exceeds capacity budget.
- Error rate, latency, or throttling breaches hard guardrails.
- Queue age/backlog climbs abnormally.
- Sensitive data reaches an unauthorized environment.
- Requests/responses cannot be traced by release.
- Missing or stale metrics prevent safety evaluation.

Do not wait for the observation window to finish if the zero-side-effect invariant is violated.

## 12. Comparing Responses and Business Behavior

Candidate responses often differ from stable on non-business fields:

- Processing timestamps.
- Request IDs.
- Trace IDs.
- Server/region metadata.
- Field ordering or unordered arrays.
- Cache metadata.

Normalize volatile fields before diffing. Never strip business differences such as amounts, currencies, order states, permission decisions, or pricing results.

### 12.1. Metrics to Monitor

| Category | Metrics |
| --- | --- |
| Routing | Mirror request count, mirror percentage, stable/candidate destination |
| Function | Error rate, p50/p95/p99 duration, CPU, memory, restarts |
| Dependency | Read QPS, DB latency, connection counts, cache hit/miss |
| Correctness | Semantic response diffs, validation mismatches, business decision mismatches |
| Side effects | Production write count, outbox count, broker publishes, provider calls |
| Safety | Denied egress, denied DB writes, denied IAM actions, redaction failures |
| Cost | Candidate compute, network bytes, log/trace volume |

### 12.2. Correlation

Each request should carry:

- Original request ID.
- Shadow copy ID.
- Trace ID or trace link.
- Release ID and image digest.
- Shadow mode marker.
- Source region/route.
- Stable response metadata and candidate result metadata.

Never use PII as metric labels. Use pseudonymized or hashed IDs per policy.

### 12.3. Semantic Comparison

Example stable response:

~~~json
{
  "orderId": "ord-1001",
  "eligible": true,
  "shippingFee": 15000,
  "currency": "VND",
  "status": "READY"
}
~~~

Candidate response:

~~~json
{
  "orderId": "ord-1001",
  "eligible": true,
  "shippingFee": 15000,
  "currency": "VND",
  "status": "READY",
  "calculationVersion": "v2"
}
~~~

After stripping non-business metadata, both results match. If **shippingFee**, **currency**, **eligible**, or **status** differs, classify whether it is an expected change or a regression. Never automatically treat every response diff as a bug or every HTTP 200 as success.

## 13. End-to-End Capstone Workflow

### Phase A — Baseline and Scope

1. Record release ID, image digests, and Blue/Green versions.
2. Diagram request paths and identify the mirror point.
3. List endpoints/methods permitted for mirroring.
4. Map the side-effect call graph.
5. Measure baseline RPS, latency, errors, and dependency load.
6. Define allowed payload copying and redaction rules.

### Phase B — Isolating Green

1. Create a dedicated namespace and service account.
2. Point to a read replica or appropriate snapshot.
3. Grant a read-only database role.
4. Disable production writers, outbox publishers, and background workers.
5. Configure fake notification/event sinks.
6. Block egress to production providers/brokers.
7. Restrict ingress to come solely from the mirror gateway.
8. Attach release ID and shadow markers.

### Phase C — Isolation Testing

1. Send synthetic GET requests.
2. Verify Blue returns responses to clients.
3. Verify Green receives mirrored copies.
4. Attempt write operations on staging/clone and verify denial.
5. Attempt event/notification publishing and verify blocking or fake-sink capture.
6. Verify production DB/outbox/providers received zero candidate side effects.
7. Verify logs leak no tokens/PII.

### Phase D — Bounded Mirroring Activation

1. Enable 1% mirroring.
2. Monitor candidate and dependencies.
3. Compare semantic responses.
4. Watch side-effect counters.
5. Ramp to 5%, 10%, or approved tiers as gates pass.
6. Pause immediately if guardrails fail.

### Phase E — Evaluating Results

1. Aggregate response diffs by endpoint/cohort/version.
2. Classify expected differences vs. regressions.
3. Calculate added load and cost.
4. Confirm zero duplicate production writes or notifications.
5. Recommend fixes, repeat shadowing, or halt the release.

### Phase F — Cleanup

1. Disable mirror rules.
2. Confirm mirror request count drops to 0.
3. Stop candidate or retain per approved retention.
4. Revoke temporary permissions.
5. Delete shadow data per retention policy.
6. Archive report, config revisions, audits, and release decision.

## 14. Mandatory Test Plan

| Test ID | Scenario | Expected Result |
| --- | --- | --- |
| SH-01 | Valid mirrored GET | Blue answers client; Green receives copy |
| SH-02 | Candidate response differs from stable | Client still receives Blue's response |
| SH-03 | Candidate attempts INSERT into production DB | Denied; zero rows inserted |
| SH-04 | Candidate attempts UPDATE/DELETE | Denied |
| SH-05 | Candidate attempts production event publish | IAM/network deny |
| SH-06 | Candidate attempts email/SMS/webhook send | Never reaches real provider |
| SH-07 | Candidate writes shadow audit | Writes only to isolated shadow store |
| SH-08 | Client sends spoofed `X-Shadow-Mode` header | Gateway strips/ignores; grants no privilege |
| SH-09 | Mirror rate exceeds limit | Rate limiter/policy caps or pauses |
| SH-10 | Read replica lag rises | Guardrail pauses mirroring |
| SH-11 | Candidate errors/times out | Stable response still delivered |
| SH-12 | Mirroring disabled | No new copies sent; stable continues serving |
| SH-13 | Payload contains credentials/PII | Redaction/minimization enforced |
| SH-14 | Candidate restarts mid-run | Startup triggers zero jobs/notifications |
| SH-15 | Identical request retried | Zero production side effects |

Negative tests for database writes, provider egress, and broker publishing must run in staging/clones or controlled sandboxes. Never intentionally send writes to production to test permission denials.

## 15. Core Exercise: Shadowing GET Orders

### Context

Production peaks at 600 RPS. **orders-api** v3.1.0 serves live traffic. Green v3.2.0 is deployed in namespace **production-shadow**. The team wants to mirror 10% of **GET /orders/{id}** for 30 minutes.

Green must read the order and compute the new **shippingFee**. It must not write orders, update `last-viewed`, publish events, or send notifications. The read replica has a safe budget of 1,000 QPS, and the candidate averages 2.5 queries per request.

### Tasks

1. Calculate expected mirror RPS.
2. Calculate expected extra database QPS from Green.
3. Choose the routing layer to mirror GET while keeping all other methods on Blue.
4. Design the database role and network policy for Green.
5. Specify how to block `last-viewed` updates and event publishing.
6. Define guardrails and stop conditions.
7. State the evidence proving clients receive only Blue responses.

### Solution Hints

Mirror rate:

\[
600 \times 10\% = 60\ requests/second
\]

Extra database QPS:

\[
60 \times 2.5 = 150\ queries/second
\]

The read replica retains ~850 QPS of budget before accounting for other background load. Measure actual baseline and reserve headroom for bursts/lag. Configure Gateway/VirtualService to match GET, primary-route to Blue, and mirror to Green. POST/PATCH/DELETE follow the stable default without mirroring.

Green uses a read-only database identity, a read model lacking `last-viewed` write paths, zero production broker/notification credentials, and restricted egress. Comparison audits write exclusively to a separate shadow store. Ingress access logs confirm client responses originate from Blue while candidate outputs appear only in shadow comparison logs.

## 16. Extended Exercise: Simulating POST Without Creating Real Orders

### Context

The team wants to validate candidate fee calculation and validation on **POST /orders**. Production requests can create orders, reserve inventory, write outbox events, and send confirmation emails.

### Tasks

1. Explain why simply mirroring POST and discarding candidate responses is unsafe.
2. Identify direct and indirect side effects.
3. Design a sandbox mode to compute and store test outcomes.
4. Block the candidate from calling production inventory/payment/notification/broker systems.
5. Define a dedicated idempotency namespace for shadow.
6. Design tests proving zero production orders or emails are created.

### Solution Hints

Discarding candidate responses only hides the output from the client; the candidate can still create orders and send emails. Map the entire call graph: order writer, inventory reservation, payments, outbox, event publisher, notifications, webhooks, and background workers. Run the candidate in sandbox mode with a separate database/store, fake inventory/payment providers, and fake event/notification sinks. Network egress and runtime permissions block production providers.

If the sandbox persists results, idempotency keys use a release/request-scoped namespace. Verify production order counts, inventory reservations, payment transactions, outbox rows, and provider deliveries do not rise due to the candidate. Only when all evidence passes may POST mirror to the sandbox; otherwise keep POST outside mirror scope.

## 17. Extended Exercise: Transitioning from Shadow to Canary

### Context

10% shadowing ran stably for two hours. Semantic response diffs stay within thresholds, with zero production writes or notifications. The team wants to shift 5% of real traffic to Green.

### Tasks

1. Explain why passing shadow tests does not automatically authorize Canary.
2. Identify extra prerequisites before the candidate returns responses to users.
3. Specify how to handle legitimate Canary side effects.
4. Design traffic-ramping steps and rollback.

### Solution Hints

Shadowing does not fully exercise response-path latency/UX, session behavior, real write transactions, or downstream side effects. Before Canary, run contract and data compatibility tests; grant scoped production write permissions; ensure idempotency, transactions, notification deduplication, and rollback compatibility. Canary requires cohort/routing rules, minimum samples, observation windows, business gates, approvals, and maximum weights. Start at 1–5%, pause on missing telemetry or hard guardrail failures, and route back only if stable can still read created state.

## 18. Acceptance Evidence

The capstone is complete only when the following evidence is collected:

### Routing Evidence

- [ ] Primary route still points to Blue.
- [ ] Only allowlisted endpoints/methods are mirrored.
- [ ] Candidate responses are never returned to clients.
- [ ] Mirror percentage and request counts are recorded.

### No-Write Evidence

- [ ] Green uses a read-only database identity or isolated sandbox.
- [ ] Production DB receives zero writes from candidate.
- [ ] Production outbox receives zero records from candidate.
- [ ] Production broker receives zero publishes from candidate.
- [ ] Production payment/inventory/webhook providers receive zero requests from candidate.

### No-Duplicate-Notification Evidence

- [ ] Green holds zero production email/SMS/push credentials.
- [ ] Egress to real notification providers is blocked.
- [ ] Fake sinks capture intended sends if tested.
- [ ] Zero duplicate notifications delivered by candidate.

### Security and Privacy Evidence

- [ ] Candidate uses a separate ServiceAccount.
- [ ] Zero unnecessary production Secrets mounted.
- [ ] Clients cannot spoof shadow markers.
- [ ] Payloads are minimized/redacted.
- [ ] Logs/traces contain no tokens or out-of-policy PII.

### Operational Evidence

- [ ] RPS/concurrency caps and kill switch exist.
- [ ] Dashboards track stable/candidate/dependencies.
- [ ] Stop conditions and owners are defined.
- [ ] Cleanup and temporary-permission revocation completed.
- [ ] Report documents response diffs, cost, and residual risks.

## 19. Troubleshooting

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Blue returns errors after enabling mirror | Proxy/gateway overloaded or primary route misconfigured | Compare before/after routes, proxy CPU, upstream timeouts |
| Green receives zero requests | Wrong match rule, wrong destination DNS, or ingress policy block | Check route status, mirror counters, service endpoints |
| Green receives more requests than expected | Wrong mirror percentage, retries, or stacked mirror layers | Correlate request IDs, proxy configs, retry counts |
| Production DB receives writes from Green | Wrong credentials, triggers/procedures, or rogue workers | Pause mirror, trace DB identity, revoke write grants |
| Duplicate emails/SMS sent | Candidate hit real provider or production consumer read message | Disable candidate egress, audit provider/broker logs |
| Large response diffs | Schema/config mismatch, cache state, or logic regression | Compare paired requests/traces and normalize volatile fields |
| Candidate latency spikes | Read replica overloaded, cold cache, or high concurrency | Lower mirror rate, inspect DB QPS/cache misses |
| Missing candidate metrics | Sampling/trace context dropped or log loss | Check correlation and telemetry pipeline; pause promotion |

If production writes or notifications from the candidate are detected, stop mirroring and isolate the candidate first. Preserve audit trails, identify created records/messages, and reconcile side effects. Never simply delete test records if they already triggered downstream flows.

## 20. Cleanup and Handover

Upon completion:

1. Disable mirror rules and confirm mirror count drops to 0.
2. Confirm Blue remains the stable backend.
3. Stop shadow workers, scheduled jobs, and consumers in the shadow namespace.
4. Revoke temporary credentials and test roles.
5. Purge sandbox data per retention policy.
6. Confirm no temporary routes, subscriptions, or egress rules remain.
7. Archive release ID, config revisions, policies, test evidence, and diff results.
8. Explicitly record whether the candidate is ready for Canary or requires fixes first.

Never auto-promote to Canary simply because shadow passed. Canary is a separate release decision requiring its own permissions, approvals, metrics, and recovery plan.

## 21. Capstone Evaluation Rubric

| Category | Max Points | Criteria |
| --- | ---: | --- |
| Routing design | 15 | Stable response preserved; mirror scoped properly; candidate response discarded |
| Side-effect isolation | 25 | Zero production DB writes, event publishes, payments, or notifications |
| Security/privacy | 15 | Proper identity, read-only access, egress, markers, and redaction |
| Observability/diff | 15 | Correlation, semantic comparison, and per-version dashboards |
| Capacity/guardrails | 10 | RPS/fan-out math, load caps, and stop conditions |
| Recovery/cleanup | 10 | Executable pause, cleanup, revocation, and auditing |
| Evidence report | 10 | Includes test results, metrics, and residual risks |
| **Total** | **100** | |

### Mandatory Failing Conditions

The capstone fails if any of the following occur:

- Candidate can write production data.
- Candidate can send notifications or publish production events.
- Candidate responses can replace stable responses in shadow mode.
- Clients can self-enable shadow mode via unauthenticated headers.
- No kill switch exists or team cannot disable mirroring.
- Side-effect verification evidence is missing.

Points never compensate for violating these invariants.

## 22. Release Handover Checklist

- [ ] Service owner approves mirrored endpoint/method scope.
- [ ] Platform owner approves routing and mirror percentage.
- [ ] Database owner approves read-only role/replica.
- [ ] Security owner approves identity, egress, and data handling.
- [ ] Application owner approves all side-effect adapters.
- [ ] Observability owner approves dashboards, sampling, and alerts.
- [ ] Incident owner approves stop/cleanup procedures.
- [ ] Release approver approves duration, scope, and maximum mirror rate.
- [ ] Test evidence archived with release ID.
- [ ] Separate decision recorded for subsequent Canary/Blue-Green promotion.

## Remember

Traffic mirroring only copies requests and discards candidate responses; it does not prevent code from writing databases, publishing events, or sending notifications. To shadow safely, restrict mirrored requests, isolate the candidate via identities and network policies, use read-only databases or sandboxes, block production brokers/providers, and verify zero side effects with independent evidence.

Keep stable responses as the sole client response, attach correlation/release identities, cap mirror rates, and maintain a kill switch. Mirror write requests only with a true dry-run/sandbox where every side effect is blocked. A passing shadow run provides input to a release decision; Canary or cutover still requires dedicated approvals, capacity, compatibility, and business gates.
