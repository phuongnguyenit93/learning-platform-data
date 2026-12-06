# Preventing Duplicate Data Writes, Payments, or Notifications from Side Effects

> **Chapter:** Traffic Mirroring  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** designing traffic mirroring/shadow traffic to test a new version without duplicating transactions or creating side effects; isolating databases, payments, notifications, queues, webhooks, and external dependencies on Kubernetes or cloud.

## 1. Learning objectives

After this lesson, learners can:

1. Explain how traffic mirroring copies requests to a shadow environment and why shadow responses do not replace production responses.
2. Identify side effects that can occur when a request is executed twice.
3. Design isolation boundaries so copied requests do not write to production databases, charge money, or send real emails/SMS/push notifications.
4. Configure shadow mode, dependency stubs/sandboxes, dedicated queues, and network egress policies.
5. Verify via logs, metrics, and audits that no production side effects originate from mirrored traffic.
6. Stop mirroring and handle incidents if the shadow environment accidentally calls dependencies or writes real data.

## 2. How does traffic mirroring work?

**Traffic mirroring** (also called shadow traffic) is a technique that copies an incoming live request and sends that copy to another backend to test the behavior of a new version. The production backend still processes the original request and returns the response to users. Responses from the shadow backend are normally discarded and not returned to users.

For example, the Gateway receives an order creation request:

1. The original request is sent to `checkout-api:v1`.
2. The Gateway sends a copy of the request to `checkout-api:v2-shadow`.
3. v1 processes the real transaction and returns the response to the client.
4. v2-shadow processes the copy to observe errors, latency, queries, or calculation results.
5. The Gateway discards the shadow response; shadow results are recorded only in the experimental observability system.

```text
                         +--> checkout-api v1 (production)
Client --> Gateway ------|       |
                         |       +--> Production DB
                         |       +--> Real Payment
                         |       +--> Real Notification
                         |       |
                         |       +--> Response to client
                         |
                         +-- mirror copy --> checkout-api v2-shadow
                                                  |
                                                  +--> Separate Shadow DB
                                                  +--> Payment stub/sandbox
                                                  +--> Notification sink
                                                  +--> Shadow queue
                                                  |
                                                  +--> Results for observation only
                                                       (not returned to client)
```

Key point: the Gateway only copies requests. It **does not automatically make the shadow application read-only**, does not automatically block write SQL commands, and does not automatically prevent payments or notifications. If v2-shadow runs the same business code with production credentials and dependencies, it can execute the exact same side effects a second time.

Therefore, the goal of a safe design is:

> **Allow copied requests to traverse the logic under test while blocking or substituting all side effects that could affect users and production data.**

Traffic mirroring differs from Canary. With Canary, a portion of real requests shifts to the new version and its responses are returned to users. With mirroring, original requests remain handled by Stable; shadow only observes and has no authority to create additional production impact.

## 3. Side effects that can be duplicated

POST requests are not the only risky ones. An endpoint designed as GET might still write business logs, update last-seen timestamps, increment counters, or trigger unexpected actions. Always inspect actual application and dependency behavior rather than relying solely on HTTP methods.

| Component | Side effects that can duplicate | Consequence |
|---|---|---|
| Database | INSERT/UPDATE/DELETE, triggers, stored procedures | Orders, records, or balances created/modified twice |
| Payment gateway | Authorize, capture, refund, charge | Customers have funds held or charged twice |
| Email/SMS/push | Confirmations, OTPs, payment reminders | Users receive duplicate notifications or test info |
| Message broker | Publish events, enqueue jobs | Workers process orders or payments twice |
| Webhooks/external APIs | Calling partners, CRM, ERP, shipping | Partners receive duplicate commands and act on them |
| Object storage | Writing/deleting files, generating reports | Production files overwritten or deleted |
| Cache/session | Writing keys, invalidating cache, updating sessions | Users logged out or cache data corrupted |
| Scheduler/worker | Cron, retries, background jobs | Periodic jobs executed twice |
| Audit/billing | Recording usage, billing, issuing invoices | Billing and reconciliation figures corrupted |

A single order creation request can trigger multiple side effects: writing the order, reserving inventory, authorizing payment, publishing events, and sending emails. Blocking only the payment call is insufficient if shadow still writes orders or publishes events to production queues.

## 4. Designing safety boundaries for the shadow environment

A safe shadow environment should have defense in depth. Do not rely on a single environment variable or a single header to prevent side effects.

### 4.1. Separating runtime and identity

- Run shadow workloads in a dedicated namespace, service account, or workload identity.
- Use a dedicated image/version and configuration so shadow requests are identifiable in logs.
- Never attach production payment keys, notification credentials, or production DB write permissions to shadow Pods.
- Grant least privilege: read only needed data from approved sources; write permissions exist only on isolated shadow resources.
- Separate secrets, IAM roles, cloud service accounts, and network policies between Stable and Shadow.

If a shadow Pod uses the same service account with write access to the production DB as a live Pod, a configuration mistake in the app can cause side effects even when shadow mode is enabled.

### 4.2. Isolating dependencies and data

| Dependency | Production | Shadow |
|---|---|---|
| Database | Production DB | Sanitized snapshot, read-only replica, or dedicated shadow DB |
| Payment | Live account and credentials | Mock stub or sandbox account |
| Notification | Real email/SMS/push provider | Internal sink/inbox, no external delivery |
| Message broker | Production topics/queues | Dedicated broker/namespace/topics |
| Webhook | Real partner endpoint | Mock server or test endpoint |
| Object storage | Production bucket | Shadow bucket with separate lifecycle |
| Cache | Production cache | Separate cache namespace/cluster |
| Scheduler | Production jobs | Disable shadow scheduler or use an independent test schedule |

Never let shadow share resources simply because service names match. If a shared dependency is unavoidable, specify which operations are read-only and enforce them via permissions at the dependency layer.

### 4.3. Blocking egress to side-effecting services

An important safeguard is restricting outbound connections from shadow. If the application is misconfigured with a production payment endpoint, a network policy or egress gateway can still block the connection.

Apply:

- Default-deny egress for shadow workloads.
- Open only DNS and approved internal endpoints.
- Allow payment sandboxes, notification sinks, and shadow brokers only when actually needed.
- Block domains/IPs of production payment providers, email/SMS providers, and partner webhooks.
- Monitor egress gateway/firewall logs to detect blocked connection attempts.

Do not rely solely on DNS allowlists if the app can connect via raw IP or an alternate proxy. Network policies must fit the actual CNI, service mesh, cloud firewall, and egress architecture.

## 5. Preventing production data writes

The database is where silent side effects happen most easily. A shadow request can succeed and return expected calculation results while simultaneously inserting duplicate orders, altering inventory, or updating production state.

### 5.1. Three safe approaches for handling databases

**Approach A — Read from production sources in read-only mode**

Shadow may need near-production data to compare results. In that case:

- Use an approved read replica or snapshot.
- Grant the database user `SELECT` privileges only on required schemas.
- Do not grant `INSERT`, `UPDATE`, `DELETE`, `DDL`, `EXECUTE` on side-effecting procedures, or admin privileges.
- Use masked/tokenized data if sensitive information is present.
- Monitor replica lag and cap queries so shadow does not hurt production read capacity.

Configuring read-only transactions in application code alone is insufficient if the database credentials still hold write permissions. Enforce permissions independently at the DB and network layers.

**Approach B — Write to a dedicated shadow database**

If write logic must be tested, use a separate DB with a schema compatible with the new version:

- Each environment or release can have its own namespace/database.
- Use credentials that can write only to the shadow DB.
- Separate storage, backups, retention, and test data.
- Reset data per procedure so prior mirror runs do not skew subsequent tests.
- Never share triggers, extensions, or linked servers that can reach production.

This tests SQL, constraints, and transactions without modifying live data.

**Approach C — No-op or dry-run for write operations**

If the goal is testing logic prior to commit, implement a dry-run mode in the application:

1. Run validation and calculations.
2. Build intended commands/results in memory or a shadow audit store.
3. Do not commit production transactions.
4. Do not emit events or trigger external side effects.
5. Record comparison outputs in a dedicated observability system.

Dry-run must be explicitly designed in code. Simply rolling back a transaction at the end of a request is unsafe if triggers, external procedures, or non-DB side effects occur inside the transaction.

### 5.2. Never share transactions with original requests

A mirrored request is independent. It must not join the production request's transaction, share a transaction ID capable of committing live data, or draw write permissions from production connection pools.

If shadow needs to verify state after the original request, read from a replica/snapshot or pass a controlled data snapshot. Never allow shadow to update production records just to "sync state."

### 5.3. Checking permissions at the database layer

A conceptual sample configuration:

```sql
-- Illustrative PostgreSQL example:
CREATE ROLE checkout_shadow_reader LOGIN PASSWORD 'SET_VIA_SECRET_MANAGER';
GRANT CONNECT ON DATABASE checkout_readonly TO checkout_shadow_reader;
GRANT USAGE ON SCHEMA public TO checkout_shadow_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO checkout_shadow_reader;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
GRANT SELECT ON TABLES TO checkout_shadow_reader;

-- Do not grant INSERT, UPDATE, DELETE, TRUNCATE, or schema ownership.
```

This is a read-privilege example, not an as-is script for every DBMS. Adjust owners, schemas, default privileges, and sequence/view/function permissions for your actual DB. In particular, a function granted `EXECUTE` can cause side effects; do not grant function execution casually.

### 5.4. Verifying zero production writes

Evidence should come from multiple sources:

- Database audit/activity logs show zero `INSERT`/`UPDATE`/`DELETE` from shadow identities.
- Shadow connections point strictly to declared read replicas or shadow databases.
- Shadow DB roles lack write privileges.
- Egress/network policies prevent Pods from reaching writable production DB endpoints.
- Order/inventory/balance counts before and after mirroring match in test environments or via proper audits.

Do not merely search for the string "shadow" in application logs. Inspect connection identities at the DB layer to catch misconfigurations.

## 6. Preventing duplicate payments

Payments are high-severity side effects. A mirrored authorize/capture request sent to shadow can create a second charge if shadow uses production API keys or live endpoints.

### 6.1. Mandatory rules

- Shadow must never hold production payment credentials.
- Egress to live payment provider endpoints must be blocked.
- Use a fake adapter or separate sandbox account to test integration flows.
- Mark sandbox transactions clearly; never use real card data.
- Never perform real captures/refunds from the shadow environment.
- Log every payment adapter call and confirm the destination is a stub/sandbox.

### 6.2. Swapping the payment adapter in shadow mode

Applications should call through an abstraction, such as `PaymentGateway`. In production, the adapter uses the real provider; in shadow, it is swapped for a stub or sandbox:

```javascript
class ShadowPaymentGateway {
  async authorize(request) {
    return {
      status: "simulated",
      transactionId: "shadow-" + request.orderId,
      amount: request.amount,
      currency: request.currency
    };
  }

  async capture() {
    return { status: "suppressed" };
  }

  async refund() {
    return { status: "suppressed" };
  }
}
```

This code only illustrates the adapter contract. Shadow IDs need a dedicated namespace and must not be written to production transaction tables. To test protocol integration with a payment provider, configure separate sandbox credentials and endpoints; never toggle a flag while keeping live keys.

### 6.3. Idempotency keys do not replace isolation

Idempotency keys help providers recognize duplicate operations and return prior results instead of charging again, provided the provider supports them and keys are managed properly. However:

- Shadow requests might generate different keys and create new transactions.
- Providers may scope keys by merchant/account or expiration window.
- Not all APIs support idempotency.
- Other actions in the request can still cause DB or downstream side effects even if payment is not double-charged.

Thus, idempotency is a safeguard for real transactions, not a justification to let mirrored traffic hit live payment systems. Shadow must be blocked from live payments before relying on any deduplication mechanism.

## 7. Preventing duplicate emails, SMS, and push notifications

Notifications are often sent asynchronously via queues or provider SDKs. When mirroring an order-creation request, both v1 and v2 may enqueue confirmation notifications.

### 7.1. Using a notification sink

Instead of delivering to real recipients, shadow uses one of these:

- An email sink capturing all messages into a test inbox.
- An SMS provider sandbox or mock server that does not transmit over telecom networks.
- A push notification stub writing payloads to an internal dashboard.
- An adapter storing notification intents in a shadow table to compare contents.

Never use real email addresses or phone numbers in test data. If templates must be tested, use synthetic recipients and internal domains.

### 7.2. Separating credentials and endpoints

Shadow must not possess production API keys for email/SMS/push providers. Network egress must block live endpoints. Provider configurations should be validated at startup and fail-closed if live credentials are detected in shadow mode.

Example configuration:

```yaml
runtime:
  mode: shadow
notifications:
  adapter: sink
  endpoint: http://notification-sink.shadow.svc
payments:
  adapter: stub
events:
  publishMode: shadow-only
```

These keys are illustrative; the application must actively enforce them. Merely putting `mode: shadow` in a ConfigMap without code reading it or while adapters still target live endpoints provides zero protection.

### 7.3. Checking enqueued notifications as well

Even if the email-sending SDK is stubbed, if shadow still publishes an `OrderCreated` event to a production topic, production consumers can send real notifications. Check the entire chain:

```text
Shadow request
    -> Shadow application
    -> Shadow outbox / Shadow topic
    -> Shadow consumer
    -> Notification sink

Must NOT enter:
Production outbox / topic
    -> Production consumer
    -> Live Email/SMS/Push provider
```

## 8. Isolating message brokers, webhooks, and background jobs

### 8.1. Queues and event brokers

- Use a dedicated broker, namespace, or topic for shadow.
- Never use production consumer groups or subscriptions.
- Never publish shadow events to production topics.
- Separate dead-letter queues and retry queues.
- Disable auto-forwards, bridges, or connectors that could forward shadow messages back to production.
- Attach release IDs and shadow request IDs for traceability.

To test consumer logic, run shadow consumers with access only to shadow topics. Never create new consumer groups on production topics if consumers can perform real side effects.

### 8.2. Webhooks and partner APIs

Webhooks such as shipping, CRM, ERP, or payment partners require mock endpoints or sandboxes. Block egress to production hosts and verify DNS/proxies cannot route requests to live endpoints.

To test webhook signatures, use dedicated test secrets. Never forward production signatures or tokens into the shadow environment.

### 8.3. Background workers and schedulers

A shadow Pod might start cron jobs, schedulers, or consumers automatically on startup. During traffic mirroring, requests might enqueue jobs that shadow workers process a second time.

Measures:

- Disable schedulers/cron in the shadow deployment.
- Enable shadow workers only on dedicated queues where handlers have zero production side effects.
- Use separate namespaces/job queues.
- Verify init containers and startup hooks do not run production migrations or tasks.
- Prevent shadow from creating Kubernetes CronJobs or cloud scheduled tasks sharing production identities.

## 9. Building shadow mode into the application

Traffic routers do not understand full business logic. An execution mode inside the application tells side-effecting adapters how to behave.

### 9.1. Distinguishing request sources at trusted boundaries

Metadata like `X-Shadow-Request: true` or internal request context can be passed for logging and adapter selection. However, headers sent by external clients are untrusted evidence.

The Gateway must strip matching headers from external requests, then attach metadata onto mirrored copies itself. Applications trust metadata only from authenticated Gateways/identities. Never use a lone header as a security mechanism; DB permissions, credentials, and network policies must still block side effects.

### 9.2. Side-effect adapters

Encapsulate external operations behind clear interfaces:

- `PaymentGateway`
- `NotificationSender`
- `EventPublisher`
- `WebhookClient`
- `ObjectStorage`
- `InventoryWriter`
- `Audit/BillingClient`

In shadow mode, each adapter uses a stub, sink, sandbox, or isolated storage. By default, if a safe adapter cannot be configured, the application should refuse to start or reject shadow requests rather than falling back to production.

### 9.3. Do not rely on scattered checks in business logic

An error-prone approach is sprinkling "if shadow then skip" conditions in a few places. A new code path can easily omit the check and trigger a real payment. Better practices:

1. Use dependency injection to select adapters right at the composition root.
2. Use separate credentials and network policies.
3. Separate production/shadow configs and validate at startup.
4. Write tests proving shadow cannot instantiate live adapters.
5. Emit audit metrics counting operations intercepted by sinks/stubs.

Pseudocode example:

```javascript
function buildDependencies(config) {
  if (config.runtimeMode === "shadow") {
    return {
      payment: new ShadowPaymentGateway(),
      notifications: new NotificationSink(),
      events: new ShadowEventPublisher(),
      database: createShadowDatabaseClient(config.shadowDatabaseUrl)
    };
  }

  return {
    payment: new LivePaymentGateway(config.livePaymentSecret),
    notifications: new LiveNotificationSender(config.liveNotificationSecret),
    events: new ProductionEventPublisher(),
    database: createProductionDatabaseClient(config.productionDatabaseUrl)
  };
}
```

This is an architectural example. In real systems, mode selection must rely on controlled workload identity/configuration, and live credentials must never be mounted into shadow Pods so a code bug cannot accidentally instantiate a production adapter.

## 10. Example of isolating shadow workloads on Kubernetes

Suppose namespace `checkout-shadow` only receives mirrored requests from an internal Gateway. The shadow Deployment uses mock adapters, a shadow DB, and no production secrets.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api-shadow
  namespace: checkout-shadow
spec:
  replicas: 2
  selector:
    matchLabels:
      app: checkout-api-shadow
  template:
    metadata:
      labels:
        app: checkout-api-shadow
        traffic-mode: shadow
    spec:
      serviceAccountName: checkout-shadow
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          env:
            - name: RUNTIME_MODE
              value: "shadow"
            - name: PAYMENT_ADAPTER
              value: "stub"
            - name: NOTIFICATION_ADAPTER
              value: "sink"
            - name: EVENT_PUBLISH_MODE
              value: "shadow-only"
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: checkout-shadow-db
                  key: url
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
```

This manifest assumes the application implements the corresponding adapters. Secret `checkout-shadow-db` holds only the shadow DB connection. Never mount production or live payment secrets into this namespace.

### 10.1. Default-deny egress

An illustrative NetworkPolicy blocking all outbound connections from shadow Pods:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: checkout-shadow-deny-egress
  namespace: checkout-shadow
spec:
  podSelector:
    matchLabels:
      traffic-mode: shadow
  policyTypes:
    - Egress
  egress: []
```

This policy is a strict block; with a NetworkPolicy-capable CNI, selected Pods cannot make outbound connections, including DNS. If shadow needs DNS or access to the shadow DB/notification sink, add narrow rules permitting only necessary destinations, such as DNS in the system namespace and specific labeled/namespaced services. Never open egress to the entire Internet or production subnets just "to make it run."

NetworkPolicy takes effect only if enforced by the CNI. On cloud or service meshes, add matching egress firewalls, security groups, service entries, or policies. Test from inside the shadow Pod that production payment/notification endpoints are unreachable.

### 10.2. Dedicated Service and route for mirroring

- Create a separate Service for shadow.
- Gateway sends copies only to the shadow Service; never include the shadow Service in production response-serving routes.
- Do not expose a public Ingress directly to shadow.
- Only the Gateway/authorized service account may call the shadow endpoint.
- Apply rate limits and concurrency limits so mirroring does not overload the cluster.

If the router does not support discarding shadow responses, configure the product's proper mirror/asynchronous mode. Never create two regular upstreams and load-balance 50/50, as that is traffic splitting rather than mirroring.

## 11. Reducing load and protecting data when mirroring traffic

### 11.1. Sampling and rate limits

You do not need to mirror 100% of requests. You can:

- Sample 1%, 5%, or by endpoint type.
- Prioritize requests representing critical flows.
- Drop requests with large payloads or sensitive data if masking is unavailable.
- Cap shadow QPS, concurrency, timeouts, and queues.
- Drop mirror copies when shadow overloads rather than slowing production requests.

Sampling must not leave important traffic groups untested without supplemental testing. Document the actual rate and filter criteria when interpreting results.

### 11.2. Minimizing sensitive data

Request copies may carry access tokens, cookies, addresses, phone numbers, emails, payment details, or personal info. Before mirroring:

- Forward only necessary headers; strip cookies/session tokens and production credentials.
- Mask/tokenize sensitive body fields if testing remains meaningful.
- Use synthetic identities or dedicated tokens for shadow.
- Restrict read permissions for logs, traces, and shadow databases.
- Set short retention and test-data deletion workflows.
- Do not log full payloads by default.

If masking alters the logic under test, use an approved data snapshot or controlled test fixture. Never take raw production data and broaden access permissions for the shadow environment.

### 11.3. Protecting production from impact

Mirroring extra requests means added load on the network, Gateway, cluster, and possibly read dependencies. Monitor:

- Shadow and Gateway CPU/memory.
- DB read QPS, replication lag, and connection pools.
- Network bandwidth, packet loss, and request timeouts.
- Mirror system queue depth.
- Original request error rates and latency.

If mirroring increases production latency or saturation, lower sampling or turn off mirroring. Original requests always take precedence over copies.

## 12. Comparing shadow results without executing side effects

The goal is comparing v1 and v2 behavior, not letting both mutate the same real state.

You can compare:

- Response statuses and response bodies after removing unstable fields.
- Calculated values such as fees, discounts, taxes, and projected inventory.
- SQL query plans, query counts, latency, and schema errors.
- Intended event payloads before publishing.
- Notification contents generated in the sink.
- Business rule decisions and error codes.

Do not compare volatile fields like timestamps, generated IDs, or field ordering directly if they carry no business meaning. Normalize results before diffing.

Example:

```text
Request ID: req-123

v1 (production response):
  orderTotal = 250000
  discount = 20000
  status = accepted

v2 (shadow result):
  orderTotal = 250000
  discount = 25000
  status = accepted

Comparison:
  status matches
  orderTotal differs
  discount differs
  -> record a shadow discrepancy
  -> do not update production order or charge payment
```

If v2 calculates a different discount, log the discrepancy in the shadow result store for developers to analyze. Never call an order adjustment API or re-charge to "confirm" the result.

## 13. Proving shadow causes zero production side effects

A mirror run is considered safe only with evidence from both application and infrastructure layers.

| Check | Expected evidence | Where to verify |
|---|---|---|
| Production database | Zero writes from shadow identity | DB audit/activity logs, DB roles |
| Live payments | Zero requests from shadow workload | Egress logs, provider dashboard, credential inventory |
| Email/SMS/push | Zero deliveries from shadow | Provider delivery logs, notification sink |
| Production queues | Zero publishes from shadow identity | Broker ACLs/audits, topic metrics |
| Partner webhooks | Zero outbound connections to live endpoints | Firewall/egress logs |
| Object storage | Zero writes/deletes to production buckets | IAM audits and storage access logs |
| Shadow database | Test data matching release/request IDs | Shadow DB audit |
| Shadow notification sink | Payloads captured without external delivery | Sink dashboard |
| Original traffic | Production responses still served by Stable without significant latency increase | Gateway metrics and traces |

Automate tests verifying:

1. Shadow Pods cannot read production payment/notification secrets.
2. Shadow DB roles lack production write permissions.
3. Network policies block live endpoints.
4. Calling payment/notification adapters in shadow only creates records in stubs/sinks.
5. Publishing events in shadow appears only in shadow topics.
6. Disabling shadow mode or missing safe configuration fails closed.

Do not simply check an inbox for "no emails seen." The provider might have received a request and not delivered it yet. Cross-check provider request/delivery logs and egress logs.

## 14. Runbook when shadow is found to have caused side effects

If a mirrored request touches a production dependency, act in order:

1. **Stop mirroring immediately** at the Gateway/service mesh/cloud load balancer to halt further copies.
2. **Block egress** from shadow workloads to production payments, notifications, webhooks, brokers, and DBs.
3. **Collect evidence:** request IDs, trace IDs, release ID, Pod identity, DB audits, payment provider logs, notification/broker logs.
4. **Determine scope:** count of mirrored requests, timestamps, side-effect types, affected data records, and related transactions.
5. **Do not auto-delete or refund** before reconciling. Refunds, order cancellations, or record deletions are themselves side effects requiring approval and audit trails.
6. **Reconcile and compensate:** coordinate with business owners/providers to resolve duplicate charges, emails, orders, or messages per proper runbook.
7. **Remediate the shadow environment:** strip live credentials, fix adapters, policies, and tests; re-enable mirroring only after zero-side-effect checks PASS.
8. **Document root cause and prevention:** identify which control failed and update tests and alerts.

If real payments or sensitive data may be affected, trigger the corresponding incident/security process. Deleting shadow Pods does not undo transactions, emails, or events already emitted.

## 15. Practice: mirroring checkout-api v2 without duplicating transactions

**Context:** `checkout-api:v1` is processing production orders. The team wants to mirror 5% of requests to `checkout-api:v2-shadow` to compare fee and promotion calculations. Requests can create orders, reserve inventory, call payments, publish events, and send emails.

### Tasks

1. Diagram the original and mirrored request flows, indicating which response returns to the client.
2. List every side effect in the order creation flow: DB, inventory, payment, event, notification, webhook, and worker.
3. Create a dedicated namespace and service account for shadow.
4. Configure a separate shadow DB or read-only replica; verify the DB role has zero production write rights.
5. Replace the payment adapter with a stub or sandbox account; prove zero production payment credentials exist.
6. Replace the notification sender with a sink; verify emails/SMS/push write only to the test inbox.
7. Separate broker/topics and consumer groups; ensure no shadow events enter production topics.
8. Disable schedulers and workers capable of running production jobs.
9. Apply egress policies, then attempt connections to live payment and notification providers; connections must be blocked.
10. Mirror a selected batch of requests, compare v1-v2 responses/business calculations, and save discrepancies to a shadow store.
11. Cross-check DB audits, provider logs, broker audits, and egress logs to prove zero production side effects.
12. Simulate misconfiguring a live payment endpoint in staging; confirm network/credential policies still block the request.
13. Stop mirroring, reclaim test resources, and write the report.

### Sample test matrix

| Test | Expected result | Evidence |
|---|---|---|
| Mirror read request | v1 returns response to client; v2 produces only shadow result | Gateway trace |
| Mirror order-creation request | v2 does not write production order | DB audit |
| Shadow calls payment adapter | Stub returns simulated; zero live charges | Adapter logs and provider logs |
| Shadow creates notification | Sink stores payload; zero emails/SMS/push sent | Sink dashboard and provider logs |
| Shadow publishes event | Events appear only in shadow topic | Broker audit |
| Shadow calls live webhook | Connection blocked | Egress logs |
| Shadow writes test data | Appears only in shadow DB | Shadow DB audit |
| Shadow exceeds load quota | Mirroring throttled/dropped; original requests stay stable | Gateway metrics |

### Self-check questions

1. **The Gateway discards shadow responses—is that enough to prevent side effects?**  
   *No. The shadow backend still executes code and can write DBs, charge payments, or send notifications if given production permissions and dependencies.*

2. **Can idempotency keys be used to let shadow call production payments?**  
   *No. Idempotency does not guarantee deduplication of all side effects and does not replace blocking live credentials/egress.*

3. **Why is rolling back the DB transaction at request end insufficient?**  
   *Triggers, stored procedures, message publishes, or external APIs may have already produced side effects outside the transaction.*

4. **Can shadow use a production read replica?**  
   *Yes, if approved, read-only, load-capped, and data-protected; it must never use write credentials or connect to primary with write rights.*

5. **Why separate queues and consumer groups?**  
   *If shadow publishes to production topics, real consumers can process the events and create unintended actions.*

6. **When can mirroring be re-enabled after an incident?**  
   *After identifying root cause, revoking live permissions/credentials, and verifying DB, payment, notification, queue, and egress isolation via tests.*

## 16. Checklist before enabling traffic mirroring

**Traffic flow**

- [ ] Original requests still processed and answered by Stable.
- [ ] Shadow responses discarded, excluded from regular load balancing.
- [ ] Sampling, rate limits, and concurrency limits configured.
- [ ] Request ID/trace ID present to trace copies.

**Side-effect isolation**

- [ ] Shadow runs with a dedicated namespace/service account.
- [ ] Zero production payment/notification credentials present.
- [ ] Production database is read-only or completely unreachable; all writes use a separate shadow DB.
- [ ] Payments use stubs/sandboxes, never calling live endpoints.
- [ ] Notifications use sinks, never sending real emails/SMS/push.
- [ ] Events/queues, consumer groups, and DLQs are separated.
- [ ] Webhooks, storage, caches, and workers are isolated.
- [ ] Production schedulers/cron do not run in shadow.
- [ ] Egress policies block side-effecting production dependencies.

**Verification and operations**

- [ ] Tested DB permissions, payment adapters, notification sinks, and broker ACLs.
- [ ] Verified via audit logs/provider logs that zero production side effects occurred.
- [ ] Sensitive payloads/headers/credentials stripped or properly masked.
- [ ] Shadow load does not affect production latency or capacity.
- [ ] Mirror kill switch and incident runbook in place.
- [ ] Re-enable only after safety checks pass and owner approves.

**Conclusion:** traffic mirroring lets you test a new version with real requests without changing user responses, but copies still execute code and can produce side effects. To prevent duplicate data writes, payments, or notifications, isolate identities, databases, payments, notifications, queues, webhooks, and network egress; use stubs/sinks/sandboxes for external operations; and prove via audit logs and tests that shadow cannot affect production.
