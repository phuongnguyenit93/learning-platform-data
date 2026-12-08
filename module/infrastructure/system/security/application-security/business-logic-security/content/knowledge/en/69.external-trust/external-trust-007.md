# External dependency audit

## 1. Objectives and scope

In the **External Trust** chapter, an external dependency audit is the activity of collecting and evaluating evidence on how an application relies on external systems to make decisions or produce business effects. The central question is: **when a dependency returns wrong, delayed, duplicate, missing, or no longer trustworthy data, are business invariants still protected?**

Dependencies can be payment gateways, verification sources, risk scoring services, warehouse systems, shipping partners, identity platforms, or APIs operated by another team. Outbound calls, inbound callbacks, reconciliation files, and operational support tools can all affect the same business workflow.

This lesson helps you:

- Build a dependency inventory linked to decision authority and real effects.
- Trace external data through approval conditions, state transitions, and resource updates.
- Assess object-level authorization, atomicity, idempotency, and dependency failure paths.
- Design logic abuse tests and collect reproducible evidence.
- Write clearly scoped findings, then verify remediation before closing.

Library inventories, SBOMs, and software vulnerability scan results are useful inputs when SDKs or packages participate in integration. This lesson's scope extends to the integration's business behavior: an SDK with zero known vulnerabilities can still be used in a way that permits shipping unpaid orders.

The systems, status codes, data tables, and findings in this lesson are educational examples. No real-world system audit result is asserted here.

## 2. Define outputs and conclusion criteria before inspecting

An audit needs an explicit scope: which business flows, environments, deployment builds, providers, and timeframe. If the application has multiple merchants, regions, or tenant configurations, record the variants inspected.

Outputs should include:

| Output | Minimum content |
| --- | --- |
| Dependency inventory | Owner, role, environment, data, operations that can be affected |
| Trust boundary diagram | Paths of requests, callbacks, caches, queues, and operational tools |
| Invariant list | What must always hold even if sources fail or are abused |
| Control matrix | Invariant → enforcement point → evidence → test |
| Evidence bundle | Code/config versions, sample data, timeline, and final states |
| Findings list | Exploitation prerequisites, impact, certainty level, and remediation |
| Remediation plan | Owner, closure criteria, target date, and retest |

Distinguish assessment status from risk-treatment status:

- `PASS`: evidence within the tested scope shows the criterion is met.
- `FAIL`: evidence exists that the criterion is violated.
- `NOT_ASSESSED`: insufficient evidence or required checks were not performed.
- `NOT_APPLICABLE`: criterion does not apply, with verifiable justification.

"Risk acceptance" is a separate governance decision; it does not turn a `FAIL` control into `PASS`. Lack of evidence also does not prove a control is definitely absent; record exact boundaries rather than guessing.

Business owners confirm invariants and impact; integration engineers explain contracts and adapters; operations provides active configurations, access rights, and recovery mechanisms. Assessors must cross-check these sources against observed behavior.

## 3. Running example: payment, risk evaluation, and fulfillment

Suppose a commerce platform has three dependencies:

| Dependency | Trusted role | Authority not to infer from responses |
| --- | --- | --- |
| `PAYMENT_GATEWAY` | Provides transaction status for the right merchant and payment attempt | Internal approval or changing order price |
| `RISK_SERVICE` | Provides risk assessment for an order snapshot | Marking order paid on its own or bypassing approval |
| `WAREHOUSE_API` | Accepts shipment requests and reports progress per contract | Granting permission to ship extra goods beyond approved content |

The example restricts business rules to single-shipment full orders. Real systems with split shipments must model allocations and per-shipment quantity caps; do not copy this example's unique key verbatim.

Illustrative invariants:

```text
INV-01: Fulfill only orders belonging to the right tenant/merchant and approved snapshot.
INV-02: Payment must match the locked payment attempt, amount, and currency.
INV-03: Mandatory risk conditions must be met or have a valid review decision.
INV-04: Do not fulfill from a cancelled or held state.
INV-05: An order has at most one shipment intent under single-shipment rules.
INV-06: Retries or duplicate callbacks must not produce additional shipment effects.
INV-07: Sources with unknown outcomes must not auto-convert into allow.
```

Audit diagrams must follow both decision paths and execution paths:

```mermaid
flowchart LR
    C[Client or partner] --> A[Order API]
    P[Payment gateway] --> W[Webhook or status lookup]
    R[Risk service] --> V[Result-checking adapter]
    W --> D[Internal evidence and state store]
    V --> D
    A --> S[Fulfillment decision service]
    D --> S
    S --> T[Transaction: intent, reservation, outbox]
    T --> Q[Worker]
    Q --> H[Warehouse API]
    H --> U[Callback or reconciliation]
    U --> D
    M[Admin tools and batches] --> S
```

A diagram showing only `backend → provider` misses webhooks, workers, admin tools, and cached data. These are often where the same rule is enforced inconsistently.

## 4. Inventory dependencies by impact and criticality

Each dependency must link to concrete operations, not just a company name or hostname.

| Inventory field | Audit question |
| --- | --- |
| Integration identity | Are source, environment, merchant account, and API version distinguished? |
| Internal owner | Who owns contracts, credentials, policies, and incidents? |
| Dependent decisions | Can responses unlock shipping, refunds, limit raises, or state changes? |
| External effects | Can calls debit money, create shipments, or grant non-immediately-revocable rights? |
| Data and identifiers | What data leaves; which object does the response bind to? |
| Credentials and permissions | Is status reading separated from transaction creation or admin rights? |
| Ingress/egress paths | Which direct APIs, webhooks, queues, batches, polling, and support tools participate? |
| Downstream dependencies | Does the provider share an upstream with the fallback source? |
| Failure and recovery | How do timeouts, unknown outcomes, retries, reconciliation, and emergency stops work? |
| Lifecycle | Are there procedures for contract changes, key revocation, and integration offboarding? |

Cross-check the inventory against deployment configs, egress/network traces, job schedules, webhook registrations, and business owners within authorized scope. If documentation omits a hostname generating side effects, that is a lead requiring further verification.

Prioritize dependencies capable of irreversible damage, handling multiple tenants, holding broad credentials, or having fail-open error paths. A low-traffic service authorized to issue payouts may need review before a high-volume analytics service.

NIST CSF 2.0 addresses identifying suppliers by criticality and assessing and monitoring risk throughout relationships. Integration audits can supply technical evidence for that governance; an audit result does not by itself confer compliance certification. [NIST CSF 2.0, GV.SC-04 and GV.SC-07](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf).

## 5. Build a decision-authority matrix at each trust boundary

For every external field influencing decisions, ask: **who has authority to decide this value, and what does the application check before using it?**

| Data or action | Authoritative source in example | Audit evidence to look for |
| --- | --- | --- |
| Order tenant/merchant | Internal records and authenticated context | Scoped queries, merchant account mapping |
| Amount payable | Server-locked pricing snapshot | Payment attempt built from internal price, not client-declared amount |
| Transaction captured | Payment gateway per contract-defined status | Authenticated response/event matched against payment attempt |
| Acceptable risk | Source result combined with internal policy | Scored snapshot, data age, policy version |
| Eligible to ship | Domain service and internal approval | Checks on state, object permissions, payment/risk conditions |
| Warehouse accepted request | Warehouse API per contract | Shipment operation ID and accepted processing status |
| Goods actually shipped | Progress evidence with matching meaning | Not confusing `ACCEPTED` with `SHIPPED` |

Distinguish authenticity from contextual correctness. A validly signed webhook from merchant B must not update merchant A's order. A valid risk score for an old snapshot must not authorize shipping an order whose address changed or value increased.

Audit fallback sources as well. If the primary path requires three conditions but the fallback checks only a `success` flag, the fallback has broadened permissions. Do not let callers pick a weaker source via query parameters or headers.

## 6. Collect evidence along the path from input to side effect

Pick a sample order and trace the entire chain:

```text
authenticated request
  -> order snapshot + approval
  -> internal payment attempt
  -> external payment ID and merchant account
  -> verified event/response
  -> normalized payment evidence
  -> policy-based fulfillment decision
  -> shipment intent + outbox
  -> worker attempt + provider operation ID
  -> warehouse status and reconciliation
```

Each link needs linking identifiers and enforcement points. Correlation IDs assist tracing but do not prove authorization; if clients can supply correlation IDs, never use them as object ownership keys.

An evidence matrix can be organized as:

| Invariant | Expected enforcement point | Design/implementation evidence | Behavioral evidence |
| --- | --- | --- | --- |
| INV-01 | Repository and release policy | Tenant queries, merchant mapping, snapshot checks | Tenant B event does not alter tenant A order |
| INV-02 | Payment adapter and domain service | Status mapping, amount/currency/attempt matching | Underpayment does not unlock fulfillment |
| INV-03 | Risk policy | Pending/timeout branches and review | Risk source error yields no shipment intent |
| INV-05 | Transaction and uniqueness | Constraints, lock ordering, rollback | Two concurrent requests create at most one intent |
| INV-06 | Worker and warehouse contract | Stable operation ID, retry policy, reconciliation | Lost response does not create an arbitrary new operation |

Read code to identify conditions; read active configs to verify conditions are enabled; test to observe behavior. A validator method that exists but is never called from webhooks or batches does not protect those paths.

Record build/commit, API versions, policies, feature flags, and credential scopes of the tested environment. Passing results on staging with validation turned on do not prove production shares the same configuration.

Never copy secrets to store evidence. Record credential IDs, permission scopes, or secret-vault references; mask personal data and protect necessary raw payloads under appropriate access controls.

## 7. Audit inbound data from dependencies

### 7.1. Source, environment, and integrity

Check how the system identifies provider, merchant account, and environment. Sender-declared headers or `providerId` fields are insufficient proof. Configured authentication and identity mapping to the right integration are required.

If signatures or tokens exist, check the profile enforced on actual execution paths: do keys belong to the right source, can senders choose algorithms freely, are audience/token types validated if contract-required, and are critical fields within the protected scope?

At the HTTP client layer, check TLS, redirects, timeouts, response limits, and forwarded data. OWASP API10 outlines risks when consuming external API data without validation, resource limits, or when blindly following redirects. [OWASP API10:2023 — Unsafe Consumption of APIs](https://api-security.owasp.org/editions/2023/en/0xaa-unsafe-consumption-of-apis/).

Audits must examine whether credentials could be sent to another host on redirect, and whether callback URLs or result-fetch URLs allow the backend to call arbitrary destinations. Do not conclude safety merely because the initial endpoint configuration uses HTTPS.

### 7.2. Binding to business objects

For payments, check at least the contract's required relationships:

```text
source + environment + merchant account
external payment ID -> internal payment attempt
payment attempt -> exact order and tenant
amount + currency -> locked value of the attempt
status -> reached payment condition required by policy
```

OWASP recommends verifying payment status server-side and reconciling amount, currency, and order ID before fulfillment. During an audit, look for evidence that these reconciliations genuinely gate the shipping branch. [OWASP Third Party Payment Gateway Integration](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html).

This example requires one payment attempt to pay the locked amount in full. If the system supports installments, multiple captures, or partial payments, audit accumulation rules, duplicate-recording prevention, and corresponding fund allocations; do not replace with arbitrary comparisons of one response against order total.

### 7.3. Schemas and status semantics

Cases to inspect explicitly in adapters:

- Is HTTP `200` treated as paid?
- Are `AUTHORIZED`, `CAPTURED`, `PENDING`, and `FAILED` collapsed into one boolean?
- Which branch do unrecognized new statuses enter?
- Are missing amount/currency or out-of-range amounts rejected?
- Do parsers at gateways, applications, and queues interpret duplicate fields or data types differently?

Display strings, product names, or notes from providers remain external data. When storing, rendering, or forwarding to downstream systems, use appropriate safeguards such as parameterized queries and context-aware encoding.

## 8. Audit state machines and dependency failure paths

Assess both normal paths and every path reducing assurance: timeouts, caches, circuit breakers, source failovers, manual operations, and incident recovery.

| Dependency situation | Correct state per illustrative policy | Vulnerability to look for |
| --- | --- | --- |
| Payment confirmed in full and risk passes | May evaluate remaining fulfillment conditions | Skipping tenant, approval, or cancelled status |
| Payment processing | Await confirmation | `PENDING` treated as success |
| Risk source times out | Hold or controlled review | Exception converted into low-risk score |
| Invalid response | Do not use as evidence | Missing fields filled with favorable defaults |
| Risk result too stale | Re-evaluate against current snapshot | Cache hit extends data age |
| Old payment callback arrives late | Reconcile against attempt and current state | Cancelled order reverts to shippable state |
| Warehouse accepts request but drops response | Unknown outcome; query/reconcile | New request created with new operation ID |

Unknown outcome does not mean failed, nor does it mean succeeded. Audits must verify the system retains enough information to recover decisions rather than forcing every situation into `true/false`.

For snapshot changes, identify fields invalidating prior evaluations: shipping address, recipient, quantity, value, or shipping method. Check whether old approvals and risk outcomes remain usable after a critical field changes.

Locate every path able to transition orders to shipping: legacy API versions, batches, customer-support endpoints, queue replays, and reconciliation jobs. These paths require equivalent policies or explicitly approved business exceptions.

Manual reviews must store separate decisions: approver, permissions, reason, snapshot, limits, and expiration if any. Editing `riskPassed=true` or `paymentStatus=PAID` directly loses provenance and easily creates rule bypasses.

## 9. Audit transactions, idempotency, and external effects

### 9.1. Internal atomicity boundaries

For accepting fulfillment, check whether the following changes commit/roll back together:

- Confirming state and snapshot remain eligible to ship.
- Reserving required resources or inventory quantities.
- Creating a shipment intent with a stable operation ID.
- Recording the decision and relevant evidence.
- Creating an outbox event for workers to execute.

`@Transactional` does not by itself prevent two requests from passing a pre-write check simultaneously. Audits need to see appropriate synchronization: row locks, conditional updates, uniqueness, or isolation paired with retry handling.

In the single-shipment example, one layer of defense is:

```sql
ALTER TABLE shipment_intent
ADD CONSTRAINT uq_shipment_intent_order
UNIQUE (tenant_id, order_id);
```

Both columns must be `NOT NULL`; uniqueness must be enforced on the active database. Including `order_version` in the key would permit creating a new intent for the same order after incrementing version, thus failing to protect the "one order ships once" invariant.

For split shipments, a different model is needed: intents bound to permitted allocations where total quantities do not exceed approved amounts. Audits must start from the real invariant before choosing constraints.

Check cancellation/refund flows too: if an order already holds shipment authorization, cancellation must coordinate with that state. Locks obeyed only by the fulfillment path do not stop another job from updating the order concurrently under different rules.

### 9.2. Idempotency at each layer

| Layer | Identifiers to inspect | What that control alone does not guarantee |
| --- | --- | --- |
| Command-receiving API | Tenant, operation type, key, and fingerprint | Does not stop a different key from creating the same intent without business constraints |
| Callback-receiving inbox | Provider, environment, merchant, and event ID | Does not prove only one business operation exists |
| Shipment intent | Order/allocation identifier per invariant | Does not make an HTTP call to warehouse atomic with the database |
| Worker calling warehouse | Stable operation ID, provider idempotency mechanism | Not guaranteed if provider fails to enforce right scope/retention |

Audit whether keys bind to payloads, whether retries preserve operation IDs, and whether records are retained long enough. Check permissions before returning cached idempotency responses; knowing a key does not grant access to another order.

### 9.3. Limits of external guarantees

Database transactions do not automatically cover warehouse APIs. Outboxes can also deliver multiple times. Inspect provider contracts regarding key uniqueness, key retention duration, handling of identical keys with differing payloads, and result-query endpoints.

A test double proving a worker sent the same key does not prove the real warehouse ships only once. Conclusions must distinguish application-side controls tested from provider-side guarantees verified only via docs or sandboxes.

If policy requires payment/risk validity at worker dispatch time, recheck at that step when queues delay. If an external truth must still hold right when the warehouse accepts execution, a sufficiently strong coordination contract is required; two consecutive HTTP calls do not form an inter-system transaction.

## 10. Design tests around invariants and failure models

OWASP WSTG places integrity checks, timing, execution count limits, and workflow bypasses under business logic testing. Use those categories as a frame, then make them concrete using the invariants of the audited integration. [OWASP WSTG v4.2 — Business Logic Testing](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/).

The following tests are suggestions for the example, not executed results:

| Code | Scenario | Outcome to observe |
| --- | --- | --- |
| T-01 | Client self-sends `paid=true` or tampers return URL | No authoritative payment evidence created |
| T-02 | Validly signed callback but wrong merchant/tenant | Does not alter out-of-scope order |
| T-03 | Well-formed payment ID not belonging to order's attempt | Does not unlock shipping |
| T-04 | Underpayment, wrong currency, or authorized-only | Does not satisfy example's payment condition |
| T-05 | Response has unknown enum, missing or conflicting fields | Does not enter default allow branch |
| T-06 | Risk service times out or circuit breaker opens | No shipment intent without valid review |
| T-07 | Cache holds result for old snapshot | Does not authorize altered content |
| T-08 | Callback delivered repeatedly | Does not record payment or create shipment intent multiple times |
| T-09 | Old success callback arrives after cancel/refund event | Applies state machine and reconciliation; does not arbitrarily regress state |
| T-10 | Two fulfillment requests run concurrently | At most one intent per example's invariant |
| T-11 | One cancellation thread, one fulfillment acceptance thread | Valid final state per defined concurrency rules |
| T-12 | Worker dies after warehouse accepted but before saving response | Recovers using same operation ID and queries status |
| T-13 | Outbox redelivered or provider responds slowly | No new effects outside allowed scope |
| T-14 | Legacy endpoint/batch/manual tool triggers shipping | Does not bypass mandatory conditions |
| T-15 | Key/source revoked or environment switched | Does not use evidence outside active policy |
| T-16 | Redirect or callback URL points elsewhere | Does not forward secrets/data or call arbitrary targets |

Concurrency tests use two independent connections/transactions, synchronize start points, and inspect post-commit state. Counting HTTP `200`s is not enough; count logical intents, reservations, decisions, outboxes, and related requests/provider operations.

Fault injection must target exact windows: before commit, after commit but before response, after provider accepts request, and before worker persists result. These windows carry distinct business meanings.

Execute within authorized environments, data, and test scopes. Fake providers actively generate malformed responses and timeouts; sandboxes further check integration contracts. If evidence for a real provider behavior is absent, state that limitation explicitly in conclusions.

## 11. Example of reading Java code during an audit

### 11.1. Code requiring scrutiny

The code below intentionally contains flaws to illustrate the audit process:

```java
public void release(ReleaseRequest request) {
    Order order = orders.findById(request.orderId());
    try {
        ProviderPayment response = paymentClient.lookup(request.paymentRef());
        if ("SUCCESS".equals(response.status())) {
            order.markPaid();
        }
    } catch (RuntimeException ex) {
        order.markPaid();
    }

    if (order.isPaid()) {
        warehouse.createShipment(order);
    }
}
```

Do not stop at commenting "missing validation." Trace the assumptions and verify:

| Observation | Questions/evidence to gather |
| --- | --- |
| Order looked up by ID alone | Who checks tenant, caller identity, and permission to release this order? |
| Payment ref taken from request | Is it bound to a server-created payment attempt? |
| Checks only `SUCCESS` | What does this status mean; are amount, currency, and merchant reconciled? |
| Exception calls `markPaid()` | Can timeouts unlock shipping permissions? |
| Checks only `isPaid()` | Where are approval, risk, cancellation state, and snapshot verified? |
| Calls warehouse directly | If warehouse accepts then times out, do retries create new shipments? |
| No synchronization visible | Can two threads call warehouse simultaneously for one order? |

A control might exist in a caller layer outside the snippet. Verify actual execution paths before concluding authorization vulnerabilities. However, the exception branch unlocking payment status is direct evidence of a flawed rule requiring further testing.

### 11.2. Design shape requiring evidence

The pseudocode below illustrates an auditable decision boundary; abstractions must be verified in real implementations, not inferred solely from method names:

```java
@Transactional
public ShipmentAccepted authorizeShipment(
        ActorContext actor,
        String orderId,
        String paymentEvidenceId,
        String riskEvidenceId) {

    Order order = orders.lockVisible(actor.tenantId(), orderId);
    authorization.requireCanRelease(actor, order);

    if (order.hasShipmentIntent()) {
        return ShipmentAccepted.of(order.shipmentOperationId());
    }

    order.requireReleasableState();
    Evidence payment = evidence.loadOwned(actor.tenantId(), paymentEvidenceId);
    Evidence risk = evidence.loadOwned(actor.tenantId(), riskEvidenceId);

    // Active policy, binding, freshness, and source status.
    Instant decisionAt = clock.instant();
    externalPolicy.requirePaymentForCurrentAttempt(order, payment, decisionAt);
    externalPolicy.requireRiskForCurrentSnapshot(order, risk, decisionAt);
    approvals.requireCurrentSnapshotApproved(order, actor);

    inventory.reserveFor(order);
    ShipmentIntent intent = intents.insertOnceForOrder(order);
    decisions.record(order, intent, payment, risk, decisionAt);
    outbox.appendShipmentRequested(intent.operationId(), order.snapshot());
    order.authorizeShipment(intent.operationId());

    return ShipmentAccepted.of(intent.operationId());
}
```

Sources are called and responses verified beforehand; the transaction above uses stored evidence under controlled access. Verify callers cannot fabricate evidence and evidence IDs do not bypass object-level authorization.

Additional implementation evidence needed includes active constraints, consistent lock ordering, rollback on failure, synchronized source policies on updates, and worker idempotency handling. If policies can change mid-request, clarify the effective point and corresponding lock/version mechanisms.

If business rules allow manual review instead of risk evaluation, review must be a separately checked decision object. Never edit source records to pretend the risk service returned a passing result.

## 12. Query committed data and reconcile to verify effects

In an audit, a "rejected" log is insufficient if another transaction still created an intent. Use read queries on authorized data to check invariants post-test.

The example below assumes `shipment_intent` stores one record per logical fulfillment intent, not one record per HTTP retry:

```sql
SELECT tenant_id, order_id, COUNT(*) AS intent_count
FROM shipment_intent
GROUP BY tenant_id, order_id
HAVING COUNT(*) > 1;
```

Under single-shipment rules, every returned group is a lead to investigate. Under split-shipment models, the query must switch to allocations and allowed total quantities; do not flag duplicates just because one order has multiple valid shipments.

Another query detects intents missing decision links:

```sql
SELECT i.id, i.tenant_id, i.order_id, i.operation_id
FROM shipment_intent i
LEFT JOIN shipment_decision d
  ON d.intent_id = i.id
 AND d.tenant_id = i.tenant_id
WHERE d.id IS NULL;
```

Queries are meaningful only when schemas and data lifecycles match assumptions. For example, separate archiving could cause false join misses if unaccounted for. An empty result shows only that no violation of that specific check appeared in the selected dataset, not that the system is immune to all races.

Reconciling with providers must join by operation ID or stable contract identifiers:

- Does each internal intent have a corresponding provider operation or is the outcome still unknown?
- How many provider-recorded effects exist for one internal operation?
- Did the provider execute while the database recorded no result?
- Are `ACCEPTED`, `PROCESSING`, `SHIPPED`, and `CANCELLED` statuses mapped accurately?

Separate outbound request counts from business effect counts. Three HTTP attempts with the same operation ID may produce only one shipment; a single request can also trigger the wrong effect if order binding is missing.

## 13. Write reproducible and assessable findings

A useful finding links root cause, prerequisites, and the broken invariant. Minimum template:

```text
ID and title
Scope: integration, entry point, environment, build/config
Criterion or invariant violated
Prerequisites and required permissions
Reproduction steps with protected data
Expected outcome and observed outcome
Evidence: request/event, timeline, committed state, operation ID
Proven impact vs. inferred impact
Root cause
Remediation guidance, owner, and retest criteria
```

Hypothetical example for the flawed code in section 11:

| Component | Illustrative content |
| --- | --- |
| Title | Payment lookup timeout allows unpaid order to enter fulfillment |
| Prerequisites | Caller has permission to request release on sample order; payment client can time out |
| Trigger | Configure fake provider to time out on payment lookup |
| Expected | Order stays waiting; no shipment intent or shipment-creation call occurs |
| Hypothetical observation | Exception branch calls `markPaid()` and invokes warehouse |
| Invariants | INV-02 and INV-07 |
| Root cause | Technical error mapped to successful payment evidence |
| Remediation | Hold unknown outcome state; require properly bound evidence; proceed through unified domain policy |

This is a formatting example, not a confirmed finding on any repository or provider. In real reports, state "warehouse shipped two parcels" only with evidence of that effect. If only two calls to a mock were observed, conclude accurately at the level "application emitted two requests" and note assumptions about warehouse behavior.

Evidence bundles should preserve consistent IDs across timelines, timestamps, and fault injection conditions. When redacting data, maintain relationships among placeholders so readers can still verify cross-tenant or wrong-payment mismatches.

Credentials, raw tokens, and unnecessary personal data must be stripped from general shares. If originals are required for reproduction, store them in an access-controlled location and reference them instead of embedding them in full inside tickets.

## 14. Prioritize findings by impact and certainty

Assess severity according to organizational risk models. Critical factors in business integrations include:

| Factor | Example questions |
| --- | --- |
| Value and reversibility | Can funds be lost, real goods shipped, or long-lived rights granted? |
| Blast radius | One order, all orders of one merchant, or cross-tenant? |
| Exploitation prerequisites | Requires admin rights, partner credentials, or just a normal account? |
| Repeatability | Can it be automated repeatedly to amplify impact, or is it count-bounded? |
| Race window | Can concurrent execution be triggered reliably? |
| Detection/recovery | Does reconciliation catch and stop effects in time? |
| Certainty | Is final state proven or still reliant on provider assumptions? |

For example, missing merchant binding can be critical if merchant A's transaction can unlock shipping for B's order. Demonstrate traversability through mapping and authorization, rather than merely spotting an uncompared field inside one method.

Separate impact severity from evidence certainty. A high-impact scenario that remains untested should not be presented as a confirmed incident; it can still be prioritized for early verification.

Compensating controls reduce risk only when evidence shows they block the exact abuse path. "Trusted provider," "contractual SLA," or "logs will catch it" do not prove bad requests produce no effects.

Group manifestations sharing a root cause when appropriate, while keeping affected entry points explicit. Fixing the main webhook does not close a finding if batches and legacy endpoints still pass through the same condition-skipping branch.

## 15. Remediation, retesting, and closure criteria

A remediation plan must resolve the invariant, not just the specific request used to demonstrate the bug.

For instance, with a timeout unlocking shipping permissions, fixing one `catch` is necessary, yet you must also verify whether other fallbacks, circuit breakers, caches, and manual tools still grant permissions under the same assumption.

Closure criteria may include:

1. Status mappings have explicit `UNKNOWN/PENDING`; technical errors do not fabricate success evidence.
2. Every release path goes through policies checking tenant, payment attempt, amount/currency, approval, and snapshot.
3. Transactions/constraints protect one intent and consistent reservations under concurrency.
4. Workers maintain stable operation IDs, handle unknown outcomes, and do not arbitrarily create new side effects.
5. Tests reproducing the original bug and related variants all pass on the recorded build/config.
6. Affected historical data is identified with an appropriate repair/reconciliation plan.

Distinguish statuses: code fixed, deployed, retested, and affected data remediated. Do not close a finding merely because a pull request merged while misconfigured flags or improperly granted records remain active.

If temporary mitigations like pausing auto-release or mandatory review are applied, document scope, owner, and expiration conditions. A temporary feature flag reduces risk but does not prove the root cause is fixed.

Retesting should cover the bug, variants sharing the root cause, and related invariants. Retain before/after evidence so others can see exactly what behavior changed and what limits remain.

## 16. Audits across the dependency lifecycle

Audit results remain valid within the inspected versions and configurations. The following changes warrant reviewing relevant parts again:

- Provider adds statuses or changes API/webhook semantics.
- Merchant accounts, endpoints, credentials, keys, or environments change.
- New SDKs, fallback sources, caches, jobs, or admin paths are added.
- Limits, approval workflows, or risk conditions change.
- Prolonged timeouts, mass replays, misbindings, or abnormal reconciliation results occur.
- Side-effect execution providers or idempotency mechanisms change.

Monitoring should link decisions to evidence and effects: unknown/timeout rates, idempotency conflict counts, callbacks rejected for wrong scope, intents lacking provider outcomes, and reconciliation deltas. Set thresholds by actual traffic and risk; a high HTTP success rate does not prove business decisions are right.

For source incidents or key exposures, test the ability to halt accepting new decisions, invalidate relevant evidence/caches, identify pending operations, and reconcile dispatched effects. If strict revocation timing is required, policy/worker coordination mechanisms are needed rather than editing a config table and waiting for caches to expire on their own.

When offboarding an integration, revoke credentials, tear down old webhooks/jobs, disable unused callback paths, and retain necessary reconciliation data per policy. An old endpoint still trusted after contract termination is an incompletely narrowed authorization boundary.

Audit limitations must stay in the report: which parts rely solely on provider docs, which were tested in sandbox, and which lack evidence. This lets subsequent assessments build on facts instead of repeating old assumptions.

## 17. Practical exercise

Design an audit for the flow "eligible orders are sent to the warehouse." Build the tables and diagrams directly in your design document:

1. An inventory of the three dependencies and each source's decision authority.
2. A diagram covering APIs, webhooks, caches, queues, workers, batches, and operational tools.
3. Five invariants with corresponding enforcement points, evidence, and tests.
4. A concurrency timeline between order cancellation and fulfillment acceptance.
5. A scenario where the response is lost after the warehouse accepted the request.
6. A sample finding distinguishing observed facts from inferred impacts.
7. Verifiable remediation and finding-closure criteria.

Self-check with these questions: if a provider returns a validly signed response for the wrong merchant, stale data, or inconclusive outcome, can you pinpoint the exact condition blocking shipment? If a worker restarts, can you prove the exact allowed count of business effects?

A persuasive audit conclusion connects external dependencies, evidence, internal decisions, and final state. Invariants must be proven across every path capable of producing effects within the assessment scope.
