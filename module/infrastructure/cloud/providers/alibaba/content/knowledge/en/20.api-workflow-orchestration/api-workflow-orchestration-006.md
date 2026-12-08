# Event Rules, Filtering, Transformation, and Event Routing

An e-commerce application on Alibaba Cloud emits `OrderPaid` once a payment transaction is confirmed. The warehouse needs the event to create a shipping task, finance needs to issue an invoice, and the CRM system wants only **paid orders from the Vietnam market**. If Order Service had to invoke each system directly over HTTP, it would be tightly coupled to every downstream address, timeout, retry policy, and availability. **Alibaba Cloud EventBridge** places events onto an **event bus**, using **event rules** to filter, transform content, and route to targets under a consistent contract.

However, configuring a rule is more than pasting JSON and clicking Save. A **wrong pattern** can match zero events; an **overly broad rule** can leak sensitive fields; a **Template transform** can emit invalid JSON types or drop the event ID; a failing **HTTP target** can trigger retries and duplicate effects; and fanning out to three targets **does not create a single ACID transaction across all three systems**. Building reliable event flows requires understanding the exact processing pipeline: **source → bus → pattern match → per-target transform → delivery/retry → consumer business transaction**.

This lesson belongs to the **API and Workflow Orchestration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The module teaches Alibaba Cloud application integration from RAM/VPC, ECS/OSS/RDS to containers, serverless, and event processing—emphasizing security, scalability, observability, and cost control. Our running example uses **Spring Boot Order Service on ECS/SAE/ACK, RDS as source of truth, an EventBridge custom event bus, Function Compute (FC), Simple Message Queue (SMQ), ApsaraMQ for RocketMQ, and an HTTP API/CRM**.

> **Reference scope as of 29/11/2026:** focuses primarily on **EventBridge event buses + event rules**, distinct from **Event Streams** (1:1 streaming/ETL pipelines) or **EventHouse** (event storage and analytics). Alibaba Cloud updates product editions, target types, regional support, quotas, and pricing over time: before production, verify official docs and the Console/API for your **exact region and account**. Code and JSON in this lesson use **synthetic data**, not real resources; never publish to production or modify live business rules solely for practice.

## 1. Learning objectives

After this lesson, learners can:

1. Describe **EventBridge buses, sources, events, patterns, rules, transformers, and targets**, and the order data flows through them.
2. Distinguish **default/system event buses** from **custom event buses**, and event buses from Event Streams/EventHouse.
3. Read a CloudEvents 1.0 envelope; explain `specversion`, `id`, `source`, `type`, `subject`, `time`, and `data`.
4. Write JSON **event patterns** using exact, prefix/suffix/contains, anything-but, numeric, cidr, exists, null, and array matching.
5. Understand **AND across fields, OR within value arrays**, nested structures, case sensitivity, and common reasons patterns fail to match.
6. Configure and explain four transformation methods: **Complete Event**, **Partial Event**, **Constant**, and **Template** with JSONPath and escaping.
7. Design **fan-out up to five targets/rule**, routing to FC, RocketMQ/SMQ/RabbitMQ, EventBridge, HTTP/HTTPS, and supported destinations.
8. Build event-driven orchestration without conflating **delivery success** with **business transaction success**.
9. Design retries, dead-letter handling, idempotency, outboxes, schema versioning, and controlled event replay.
10. Apply RAM least privilege, VPC/private connectivity, auth/secrets, data minimization, and webhook protection.
11. Read event tracking/metric monitoring to trace filtered events, transform failures, target throttling, and fan-out costs.
12. Complete labs on pattern truth tables, template mappings, routing matrices, and safe rule-change runbooks.

## 2. EventBridge is an event router, not a synchronous RPC call

~~~mermaid
flowchart LR
  OS["Order Service on ECS/SAE/ACK"] -->|"Publish CloudEvent"| BUS["EventBridge Custom Event Bus"]
  BUS --> R1["Rule: OrderPaid, market=VN"]
  BUS --> R2["Rule: OrderPaid"]
  BUS --> R3["Rule: OrderCanceled"]
  R1 -->|"Template"| FC["FC: issue invoice"]
  R1 -->|"Partial"| CRM["HTTP/HTTPS CRM API"]
  R2 -->|"Complete"| MQ["SMQ/RocketMQ fulfillment queue"]
  R3 -->|"Complete"| STOCK["Inventory compensation consumer"]
~~~

The **event emitter** only knows the schema contract, bus, and `PutEvents` permission; it does not need to know how many targets subscribe. **Receivers** declare their own capabilities, addresses, and permissions and scale independently. DMS/RDS, API Gateway, FC, CloudFlow, EventBridge, and MQs each have distinct roles:

| Service | Typical role | Does NOT replace |
|---|---|---|
| **EventBridge Event Bus** | Many-to-many event filtering, transformation, and routing | Business transaction engine, database |
| **EventBridge Event Stream** | End-to-end 1:1 high-throughput integration/ETL | Arbitrary bus fan-out rules |
| **EventBridge EventHouse** | Storing/querying/analyzing event history per product | Guaranteeing downstream side effects committed |
| **Function Compute (FC)** | Serverless business handler receiving events | Multi-target transaction coordinator |
| **CloudFlow** | Stateful orchestration with retries and steps | Order source of truth without a DB |
| **ApsaraMQ RocketMQ/SMQ/RabbitMQ** | Buffering, consuming, retries, DLQs, and decoupling | EventBridge's full content-based multi-source routing |
| **API Gateway / API Destination** | Exposing/calling HTTP APIs, auth/rate controls | Event bus retention/transaction state |
| **RDS/PolarDB** | Authoritative business state, transactions, outbox | Per-target event routing |
| **CloudMonitor/SLS/ARMS** | Metrics, logs, traces, alerts | Guaranteeing delivery or data correctness |

### 2.1. Event buses and API choreography

In **choreography**, Order Service emits `OrderPaid` and other systems react autonomously. EventBridge routes events, but **does not manage the overall business lifecycle of the order**. For workflows like **reserve → payment → shipment → compensate**, use a state machine/saga orchestrator or workflow (CloudFlow + RDS) to track completion invariants. An `OrderPaid` event reaching FC does not mean the invoice succeeded or the warehouse received everything.

### 2.2. Event-first does not skip data validation

Event payloads typically carry **references and minimal snapshots**, while the system of record stays in the DB. For example, `OrderPaid` carries `orderId, paymentId, tenantId, paidAt, eventVersion`; consumers query fresh data and authorization when needed. Never embed full card numbers, secret keys, or personal addresses just for "convenience," since fan-out copies sensitive fields to every target.

## 3. Default event bus and custom event bus

**Event bus overview (21/08/2026)** docs define:

| Bus type | Created by | Typical sources | Notes |
|---|---|---|---|
| **Default/system** | Pre-created per region by EventBridge | Integrated Alibaba Cloud service events: OSS, ECS, RDS, ActionTrail/Config | Do not modify the base bus config; add rules to subscribe |
| **Custom** | User-created and managed | App/SDK/webhook events, custom MQ sources, SaaS integrations | User owns schemas, publishers, names, and policies |

**Alibaba Cloud service events publish to the default bus**, while **custom application events publish to a custom bus** per official taxonomy. Never publish custom `OrderPaid` events to `default` just to avoid custom-bus fees; publishing mechanisms and authorizations follow bus type.

### 3.1. Bus → rules → targets structure

~~~mermaid
flowchart TD
  CLOUD["OSS / ECS / Cloud service events"] --> DEFAULT["Default event bus"]
  APP["Spring Boot / SaaS / Webhook events"] --> CUSTOM["Custom event bus"]
  DEFAULT --> CR["Cloud ops rules"]
  CUSTOM --> B1["Rule A: OrderPaid VN"]
  CUSTOM --> B2["Rule B: OrderCanceled"]
  CUSTOM --> B3["Rule C: high-value orders"]
  B1 --> F["Function Compute invoice"]
  B1 --> CRM["CRM HTTP API"]
  B2 --> Q["SMQ inventory"]
  B3 --> AUDIT["RocketMQ risk monitoring"]
~~~

### 3.2. Designing buses for isolation

A shared `commerce-prod` bus consolidates events across bounded contexts, but requires governance:

- **Ownership:** which teams may publish to the bus?
- **Schema governance:** which `source/type` pairs are permitted and how are they versioned?
- **Access:** RAM policy `eventbridge:PutEvents` scoped to the bus ARN, never wildcarded across all buses.
- **Environments:** never share one bus between test and production.
- **Region:** direct rules require same-region sources/targets unless using supported cross-region paths.
- **Naming:** clear ``environment + domain + owner``, e.g., `commerce-prod`, free of sensitive data.
- **Quotas/billing:** rule counts per bus, throughput, and event volume carry limits and costs.

**A single bus with multiple rules does not provide strong tenant isolation.** For high tenant data sensitivity, isolate buses/accounts/boundaries or enforce source/target authorization rather than relying solely on `data.tenantId` filters.

## 4. CloudEvents 1.0: event envelope and business payload

EventBridge adopts the **CloudEvents 1.0** structure per 2026 docs, separating **context attributes** (metadata) from `data` (payload).

~~~json
{
  "specversion": "1.0",
  "id": "ev-demo-order-1001-v3",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "subject": "orders/order-1001",
  "time": "2026-11-29T03:00:00Z",
  "datacontenttype": "application/json",
  "aliyuneventbusname": "commerce-lab",
  "data": {
    "orderId": "order-1001",
    "tenantId": "merchant-demo",
    "market": "VN",
    "status": "PAID",
    "amountMinor": 350000,
    "currency": "VND",
    "paymentId": "pay-demo-874",
    "schemaVersion": 1
  }
}
~~~

This is a **CloudEvents-style example with Alibaba Cloud's bus attribute** for `PutEvents`, not a native OSS/ECS payload. `source`, `type`, and `data` are application-defined to establish a testable contract between producers and consumers.

### 4.1. Which fields are used for matching?

| Field | Purpose | Filter example |
|---|---|---|
| `specversion` | CloudEvents version | `["1.0"]` when needed |
| `id` | Event ID within source scope | Trace/dedup, never permissions |
| `source` | Who emitted the event | `["com.shop.orders"]` |
| `type` | Event category | `["com.shop.order.paid.v1"]` |
| `subject` | Related object | Prefix `orders/` |
| `time` | Event timestamp | Logs/tracing; avoid arbitrarily treating epoch strings as numeric |
| `data` | Business payload | `data.status`, `data.market`, `data.amountMinor` |
| `aliyuneventbusname` | Target bus on API publish | `commerce-lab` |
| `datacontenttype` | Content format | `application/json` |

**`source + id` should uniquely identify each distinct business event.** Still, producers retrying after timeouts may reuse or regenerate IDs; **EventBridge tracking/dedup does not replace target idempotency**. Use `eventId` for tracing and a **business effect key** like `invoice:order-1001:v3` to issue invoices exactly once.

### 4.2. `type` must convey business semantics, not Java class names

Good: `com.shop.order.paid.v1`, `com.shop.order.cancelled.v1`, `com.shop.product.image_uploaded.v1`.

Poor: `ChangeEvent` or `GenericUpdate` for everything; targets must inspect deep payloads and easily misroute.

Keep names stable within a contract; on breaking schema changes, version `type` or use consistent schema registry metadata. Never change `type` without updating rules, as exact filters will silently stop matching.

### 4.3. Event time vs publish time

`time` is the **business event creation time** declared by the producer. EventBridge may attach publish time/region metadata. If a producer goes offline for 30 minutes, `time` and EventBridge arrival time diverge. End-to-end latency metrics must distinguish **business commit → publish → bus receive → target ACK → consumer business commit**.

## 5. An event rule has three parts: pattern, transform, targets

An **EventBridge event rule** consists of:

1. **Basic information:** rule name, description, bus/region/owner.
2. **Event pattern:** JSON matching conditions.
3. **Targets:** 1–5 supported destinations, each selecting its **transformation method** and delivery config.

~~~mermaid
flowchart LR
  E["Incoming CloudEvent"] --> PAT{"Pattern matches?"}
  PAT -->|"No"| SKIP["No delivery by this rule"]
  PAT -->|"Yes"| FAN["Fan-out per target"]
  FAN --> TF1["Target 1: Template transform"]
  FAN --> TF2["Target 2: Complete event"]
  FAN --> TF3["Target 3: Partial event"]
  TF1 --> FC["FC"]
  TF2 --> MQ["RocketMQ/SMQ"]
  TF3 --> HTTP["HTTP API"]
  FC --> MON["Metrics & consumer logs"]
  MQ --> MON
  HTTP --> MON
~~~

Per **Manage event rules (11/03/2026)**, one rule supports up to **5 event targets**, and direct targets must reside in the **same region** as the rule per published limits. For cross-account/cross-region routing, use **EventBridge-to-EventBridge mechanisms or documented cross-region integrations** rather than assuming direct cross-region FC/RDS targets work.

### 5.1. An unmatched event is not a delivery failure

If an event doesn't match `OrderPaid`, EventBridge **simply skips that rule's targets**; it is not a retryable error or DLQ event. When a consumer receives nothing:

- Check whether the bus actually received the event.
- Check whether the rule is **Enabled**.
- Check whether the JSON pattern matches—correct `source/type/status` casing?
- Inspect target/transform and delivery errors separately once matched.

**DLQs capture delivery failures** where configured, **not unmatched events**. To audit unmatched events, create a proper audit rule with data minimization, or query Event Tracking within retention and permissions.

### 5.2. Fan-out does not create exactly-once delivery

One event matching a 3-target rule creates three independent delivery attempts. The FC target can succeed while the CRM target times out and retries. "Issue invoice + ship order + update CRM" is not atomic. Each consumer requires idempotency and compensation for non-reversible side effects.

## 6. Matching rules: AND across keys, OR across values

Per **Event patterns (07/08/2026)** docs:

- **AND across keys** in the JSON pattern; all field constraints must hold.
- **OR across values in an array** for the same field.
- **Nested fields** in the pattern must mirror the event's JSON structure.
- **Case-sensitive** literal matching on JSON values; no automatic trimming or lowercasing.
- **Extra fields** in the event are ignored if unmentioned by the pattern.
- **Required pattern fields** absent from the event do not match, except explicit `exists:false`.
- **Regex is not supported** in JSON event patterns; use published prefix/suffix/contains/numeric/operators.

### 6.1. AND/OR example

Match when:

- `source=com.shop.orders`
- `type=paid.v1 OR refunded.v1`
- `data.market=VN`
- `data.status=PAID OR REFUNDED`

~~~json
{
  "source": ["com.shop.orders"],
  "type": [
    "com.shop.order.paid.v1",
    "com.shop.order.refunded.v1"
  ],
  "data": {
    "market": ["VN"],
    "status": ["PAID", "REFUNDED"]
  }
}
~~~

Note that **independent ORs across `type` and `status` produce a Cartesian product**: `type=paid.v1, status=REFUNDED` still matches if other fields align. To enforce paired constraints **(paid, PAID) OR (refunded, REFUNDED)**, create **two separate rules** or normalize a combined field in the schema; never assume two arrays zip positionally.

### 6.2. Truth table example

| Source | Type | Market | Status | Match? |
|---|---|---|---|---|
| orders | paid | VN | PAID | **Yes** |
| orders | refunded | VN | REFUNDED | **Yes** |
| orders | paid | SG | PAID | No |
| orders | canceled | VN | CANCELED | No |
| orders | paid | VN | REFUNDED | **Yes by independent OR**, likely business-invalid |
| orders | paid | vn | PAID | No, case mismatch |

A clean, strict rule for **paid** orders only:

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN"],
    "status": ["PAID"]
  }
}
~~~

### 6.3. No regex and do not read operators like SQL

Patterns use EventBridge JSON operators, not `WHERE`, `LIKE`, PCRE, or JMESPath conditions. **`contains`** performs substring matching, not regex or arbitrary array-element matching; **`prefix`/`suffix`** are string operators, not S3-style `*` globs.

## 7. Exact, prefix, suffix, and contains

| Operator | Pattern value example | Matches when |
|---|---|---|
| Exact | `"PAID"` | Exact string and case |
| Prefix | `{"prefix": "orders/"}` | `subject` starts with `orders/` |
| Suffix | `{"suffix": ".jpg"}` | `subject` ends with `.jpg` |
| Contains | `{"contains": "Error"}` | String contains substring `Error` |

### 7.1. Prefix on subject

~~~json
{
  "source": ["com.shop.orders"],
  "subject": [{"prefix": "orders/"}]
}
~~~

Matches `subject=orders/abc` but not `subject=order/abc`. If `subject` embeds a tenant ID, prefix filters help routing but **never replace tenant authorization**.

### 7.2. Suffix for OSS object uploads

Suppose an OSS event has `source=acs.oss` and `subject` holds the object path per real event format:

~~~json
{
  "source": ["acs.oss"],
  "subject": [
    {"suffix": ".jpg"},
    {"suffix": ".png"}
  ]
}
~~~

**Inspect a real sample event for the exact OSS event type**: some sources populate `subject` with an ARN-style path or URL-encoded key rather than a bare filename. `suffix=.jpg` does not match `.JPG` due to case sensitivity. Never assume every JPEG upload automatically matches this rule.

### 7.3. Contains for error codes and descriptions

~~~json
{
  "type": [
    {"contains": "Error"},
    {"contains": "Failure"}
  ]
}
~~~

Useful for broad alerting, though it can match unexpected event types sharing the substring. Production alerts should pin **exact service sources** and allowable event types rather than matching `"Error"` loosely.

## 8. anything-but: exclusion conditions

### 8.1. Excluding INITIALIZING state

~~~json
{
  "data": {
    "state": [
      {"anything-but": "INITIALIZING"}
    ]
  }
}
~~~

Events with `data.state` unequal to `INITIALIZING` match. If the field is **absent**, do not assume "not INITIALIZING" matches automatically; use `exists` per published semantics.

### 8.2. Excluding multiple values

~~~json
{
  "data": {
    "environment": [
      {"anything-but": ["dev", "sandbox"]}
    ]
  }
}
~~~

For staging/prod separation, an **allowlist `["production"]`** is safer: if a producer emits `environment="unknown"`, `anything-but` still matches. For production actions, **positive allowlists** beat broad exclusions.

### 8.3. Prefix exclusion

~~~json
{
  "source": [
    {"anything-but": {"prefix": "acs."}}
  ]
}
~~~

Selects custom sources not starting with `acs.`, yet **application-declared `source` is not a security boundary**; a malicious producer holding `PutEvents` can write any source string. Lock down RAM permissions and validate producer identities.

## 9. Numeric ranges and numeric comparisons

EventBridge supports `numeric` operators against **JSON numbers** within documented bounds.

### 9.1. Routing high-value orders

~~~json
{
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "amountMinor": [
      {"numeric": [">", 999999, "<", 10000000]}
    ],
    "currency": ["VND"]
  }
}
~~~

Here `amountMinor` is an **integer in defined minor units** (note many VND systems use whole VND; define contracts clearly). This matches only when `amountMinor` is a JSON **number**, not string `"350000"`. Never convert monetary strings to imprecise floats blindly.

### 9.2. Numeric limits

Per 08/2026 documentation:

- Numeric matching covers **−1.0e9 to +1.0e9**.
- Precision up to **15 total digits and 6 decimal places**.
- Supports operators `=`, `>`, `<`, `<=` (and valid range pairs) per docs.
- Never compare string prices like `"12.50"` with numeric ranges.
- For amounts or IDs exceeding bounds, **emit a normalized classification field** like `riskBand=HIGH` from the producer/normalizer and exact-match it; authoritative monetary checks always live in the service.

**Never replace payment checks with EventBridge numeric filters**: filters only route; they do not verify signatures, validity, or balances.

### 9.3. Multiple numeric keys form AND

~~~json
{
  "data": {
    "score": [{"numeric": [">", 80]}],
    "retryCount": [{"numeric": ["<", 3]}]
  }
}
~~~

Matches only when `score>80 AND retryCount<3`. If `retryCount` is missing, the event will not match. Set explicit producer/normalizer defaults and test schema regressions.

## 10. CIDR, exists, null, empty strings, and arrays

### 10.1. CIDR for IPv4

~~~json
{
  "data": {
    "sourceIp": [
      {"cidr": "10.0.0.0/24"}
    ]
  }
}
~~~

Documentation covers **IPv4 CIDRs** in event data; do not assume IPv6 matches automatically. **CIDR filters are not firewalls**: `sourceIp` inside event JSON is producer-supplied data, not a verified network peer IP. Protect endpoints with VPCs, SGs, WAF, and API Gateway.

### 10.2. Checking field existence

~~~json
{
  "data": {
    "state": [
      {"exists": false}
    ]
  }
}
~~~

Matches events **lacking `data.state`** per semantics. When the field is present with `null`, that is a different case:

~~~json
{
  "data": {
    "state": [null]
  }
}
~~~

And empty string:

~~~json
{
  "data": {
    "state": [""]
  }
}
~~~

**Missing ≠ null ≠ empty string.** During schema upgrades, switching a producer from omitting a field to sending `state:null` alters routing without touching any rule.

### 10.3. Array intersection

If an event carries `data.tags=["priority","email"]` and the pattern looks for `priority`:

~~~json
{
  "data": {
    "tags": ["priority"]
  }
}
~~~

EventBridge matches when **the event's field array intersects the pattern's value array**, regardless of order; however, if the event changes `tags` to a string `"priority,email"`, array intersection no longer applies.

### 10.4. Nested fields must mirror real structure

Event:

~~~json
{
  "type": "com.shop.order.paid.v1",
  "data": {
    "payment": {
      "status": "CAPTURED"
    }
  }
}
~~~

Correct pattern:

~~~json
{
  "data": {
    "payment": {
      "status": ["CAPTURED"]
    }
  }
}
~~~

Writing `{"data.payment.status":["CAPTURED"]}` fails because it looks for a flat dotted key rather than nested JSON. **If an app puts a serialized JSON string inside `data`**, EventBridge does not parse that string before filtering; emit structured JSON or pre-process safely.

## 11. Building testable rules

### 11.1. Write the contract before touching the Console

Rule: **invoice-VN-paid-v1**.

~~~yaml
# Design contract (NOT an EventBridge API schema).
rule_name: invoice-vn-paid-v1
bus: commerce-lab
owners: finance-platform
source_contract: com.shop.orders
types:
  - com.shop.order.paid.v1
market: VN
status: PAID
targets:
  - function_compute_invoice
  - shipping_queue
excluded:
  - order_cancelled
  - draft_payment
  - cross_region_without_approval
observability:
  - match_count
  - delivery_failure_count
  - target_business_outcome_count
review: security_and_finance
~~~

### 11.2. Minimum match matrix

| Test ID | Event | Expected |
|---|---|---|
| POS-01 | paid / VN / PAID / numeric amountMinor | Match |
| POS-02 | paid / VN / PAID + extra field | Match |
| NEG-01 | created / VN / PENDING | No |
| NEG-02 | paid / SG / PAID | No |
| NEG-03 | paid / vn / PAID | No (case-sensitive) |
| NEG-04 | paid / VN / missing status | No |
| NEG-05 | paid / VN / status=null | No |
| NEG-06 | paid / VN / status="paid" | No |
| SEC-01 | payload contains sensitive PII | **Producer rejects or transform extracts minimal fields** |

When updating rules, run **golden event samples** through pattern tests before touching production; watch incoming vs matched counts in Event Tracking post-rollout.

### 11.3. Patterns do not validate business truth

A spoofed event with `type=com.shop.order.paid.v1` and `data.status=PAID` matches if allowed onto the bus even without real payment. **Producer authorization + source validation + transactions/outboxes** are mandatory. Invoice consumers should verify `paymentId/orderId` against authoritative ledgers before acting.

## 12. Event transformation runs after pattern matching

**Event transformation** converts matched events into each **target's** expected payload. It **does not decide which events match** (that's the pattern's job) and **does not turn target delivery into a transaction**. **Event transformation (11/03/2026)** docs list four methods:

| Method | Payload sent to target | When to use |
|---|---|---|
| **Complete Event** | Entire CloudEvents envelope and `data` | Target understands CloudEvents and needs full trace context |
| **Partial Event** | Value extracted from one JSONPath | Target only needs one field/subtree |
| **Constant** | Fixed string/payload | Event acts purely as a signal without needing data |
| **Template** | Payload built from multiple JSONPath/constant variables | Target expects a custom schema or stripped fields |

Diagram:

~~~mermaid
flowchart TD
  E["CloudEvent matched"] --> T{"Transform method per target"}
  T --> ALL["Complete: envelope + data"]
  T --> PART["Partial: one JSONPath value"]
  T --> CONST["Constant: fixed content"]
  T --> TEMP["Template: variables + interpolation"]
  ALL --> C1["FC handler accepting CloudEvent"]
  PART --> C2["SMQ business payload"]
  CONST --> C3["Heartbeat handler"]
  TEMP --> C4["CRM HTTPS API schema"]
~~~

### 12.1. Complete Event

Input:

~~~json
{
  "specversion": "1.0",
  "id": "ev-demo-1001-v1",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "time": "2026-11-29T03:00:00Z",
  "data": {"orderId": "order-1001", "market": "VN"}
}
~~~

Output **preserves the entire event** within integration limits. Suits `InvoiceConsumer` using a CloudEvents parser to verify `source/type/id` before reading `data.orderId`.

**Risk:** Complete Event forwards any PII, internal metadata, or unneeded fields present. When routing to third-party HTTP endpoints, prefer **Template/Partial** and review data-sharing policies beforehand.

### 12.2. Partial Event

JSONPath:

~~~text
$.data
~~~

Output for the event above:

~~~json
{"orderId":"order-1001","market":"VN"}
~~~

With `$.data.orderId`, output may be just a bare string `order-1001` rather than an object; test exact serialization per target. **Partial drops `id/source/type` if extracting only `$.data`.** Consumers deduplicating by CloudEvent ID must either put `eventId` inside `data` or use a Template.

**Do not confuse transformation JSONPath with event pattern JSON**: patterns use JSON arrays/operators to match; JSONPath **extracts** values post-match.

### 12.3. Constant

Sample payload:

~~~json
{"action":"warmCache","job":"product-catalog"}
~~~

Every matching event delivers the **same fixed payload**. Works for detail-free triggers. Targets still need idempotency and rate limits against repeated arrivals. Never use Constant for per-`orderId` workflows since business identity is stripped.

### 12.4. Template

Templates extract multiple variables and render a custom payload—essential when target APIs have their own schemas.

Input business event:

~~~json
{
  "specversion": "1.0",
  "id": "ev-demo-1001-v1",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "time": "2026-11-29T03:00:00Z",
  "data": {
    "orderId": "order-1001",
    "market": "VN",
    "status": "PAID",
    "amountMinor": 350000,
    "currency": "VND",
    "customerEmail": "demo@example.test"
  }
}
~~~

Variable definitions in the Template UI (JSONPath values):

~~~json
{
  "eventId": "$.id",
  "orderId": "$.data.orderId",
  "market": "$.data.market",
  "amount": "$.data.amountMinor",
  "currency": "$.data.currency"
}
~~~

Template sent to `InvoiceFunction`:

~~~text
{
  "eventId": "${jsonEscape(eventId)}",
  "task": "ISSUE_INVOICE",
  "orderId": "${jsonEscape(orderId)}",
  "market": "${jsonEscape(market)}",
  "amountMinor": ${amount},
  "currency": "${jsonEscape(currency)}"
}
~~~

Expected output:

~~~json
{
  "eventId": "ev-demo-1001-v1",
  "task": "ISSUE_INVOICE",
  "orderId": "order-1001",
  "market": "VN",
  "amountMinor": 350000,
  "currency": "VND"
}
~~~

**This is an illustrative config**; verify with transformation preview and the real target type. Leaving `${amount}` unquoted preserves JSON numeric type, so guarantee the JSONPath resolves to a **valid number** rather than null or text. Different targets/transformers serialize strings/numbers slightly differently—verify actual output.

### 12.5. Templates should preserve identity

If output carries only `orderId` without `eventId` or `version`, targets struggle to detect:

- Producer retry duplicates.
- Events arriving via multiple buses/rules.
- Old broker messages hitting a newly deployed consumer.
- Multiple payments/refunds sharing one `orderId`.

Preserve `eventId`, `source/type/schemaVersion`, and appropriate business effect keys while stripping PII. Propagate `traceId` and `correlationId` for cross-system tracing, yet never use `traceId` as a business idempotency key since one request can produce multiple effects.

## 13. JSONPath and escaping techniques in Templates

### 13.1. JSONPath extracts values; it is not a loop language

| JSONPath | Extracted value from sample |
|---|---|
| `$.id` | `ev-demo-1001-v1` |
| `$.source` | `com.shop.orders` |
| `$.type` | `com.shop.order.paid.v1` |
| `$.data.orderId` | `order-1001` |
| `$.data.market` | `VN` |
| `$.data.amountMinor` | `350000` |

2026 docs state Template variables accept **JSONPath or fixed strings**, and **variable definitions do not support nesting**. Never define nested variable trees expecting recursive evaluation; build nested JSON structures **inside the Template** referencing flat variables.

### 13.2. Missing JSONPaths leave literal placeholders behind

If a producer renames `data.orderId` to `data.order_id` while the rule keeps `$.data.orderId`, the variable may fail to resolve and emit literal `${orderId}` in the output per docs.

Downstream risks:

- Issuing an invoice with literal orderId = `${orderId}`.
- Returning HTTP 400 and filling EventBridge retries/DLQs.
- Returning HTTP 200 and saving corrupt records due to weak validation.
- Colliding multiple side effects onto the same broken idempotency key.

**Mitigations:** schema contracts, required fields, golden transformation tests, consumer schema validation, and alerts on unexpanded placeholders.

### 13.3. JSON escaping for strings containing quotes

If `data.note` holds `Customer wrote "Urgent", morning delivery`, the template:

~~~text
{"note": "${note}"}
~~~

produces invalid JSON:

~~~text
{"note":"Customer wrote "Urgent", morning delivery"}
~~~

Use `${jsonEscape(note)}`:

~~~text
{"note": "${jsonEscape(note)}"}
~~~

**`jsonEscape`** escapes characters for valid JSON strings; it does not make content business- or SQL-safe. Downstreams must still validate lengths, consent, tenants, XSS, and injection per context.

### 13.4. HTML escaping

For HTML notification outputs, docs provide `htmlEscape(...)` to prevent injecting raw HTML/scripts from variables. Still, **never send unreviewed HTML templates to users** solely because `htmlEscape` is used—also guard email headers, URL safety, and marketing consent rules.

### 13.5. Type-loss hazards

| Input type | Template variable | Target may receive |
|---|---|---|
| JSON number `350000` | `"${amount}"` | **String `"350000"`**, breaking numeric schemas |
| JSON number `350000` | `${amount}` | Numeric if output renderer supports it |
| JSON string `VN` | `${market}` | Invalid JSON since string lacks quotes |
| JSON string `VN` | `"${jsonEscape(market)}"` | Valid JSON string |
| Missing field | Unreplaced placeholder | Invalid output or corrupted business logic |
| JSON null | `"${field}"` | String `"null"` or alternate serialization |

**Never assume "Template preview looks fine" makes a production contract safe** until tested with nulls, empty strings, Unicode, quotes, backslashes, numeric overflow, arrays, and schema versions.

## 14. Transformation is not automatic Data Loss Prevention

Templates stripping `customerEmail` from target output do not erase it from the **original event already published onto the bus**, which may persist in Event Tracking/logs per retention and permissions. If PII must not live on the event bus, **strip it at the producer** before publishing rather than relying solely on per-target projections.

### 14.1. Per-target data minimization

| Target | Needs only | Does NOT need |
|---|---|---|
| FC invoice | `eventId,orderId,paymentId,amount,currency` | Street address, card number |
| SMQ fulfillment | `eventId,orderId,warehouseId,market` | Payment token |
| CRM HTTP | `orderId,market,segment` with consent | Internal fraud score, raw PII |
| Risk monitor | `eventId,orderId,riskBand` | Full order payload if unauthorized |
| Analytics OSS/SLS | De-identified event matching schema | AccessKeys, session cookies |

If CRM truly needs email addresses for campaigns, business owners must approve **purpose, consent, retention, and data transfer**; EventBridge rules never grant new data-access rights. Payload minimization does not replace IAM/HTTPS/target authentication.

### 14.2. Rule filters are not authorization

A source can emit `data.tenantId="A"`, and a rule simply matches strings. A **malicious producer with `PutEvents` permission lacking validation** can forge events routed to target A. Enforce producer identity + IAM, provenance/signatures, target authorization, and source-of-truth checks.

## 15. Routing one event to multiple targets

### 15.1. Fan-out on a single rule

~~~mermaid
flowchart TD
  E["OrderPaid VN event"] --> P{"Rule: type=paid, market=VN"}
  P -->|"Matched"| D1["Target1: FC invoice (Template)"]
  P -->|"Matched"| D2["Target2: SMQ fulfillment (Partial)"]
  P -->|"Matched"| D3["Target3: CRM HTTPS (Template)"]
  P -->|"Matched"| D4["Target4: RocketMQ analytics (Complete)"]
  D1 --> I["Invoice DB transaction"]
  D2 --> W["Warehouse consumer"]
  D3 --> C["CRM HTTP API"]
  D4 --> A["Analytics"]
~~~

One rule allows up to **5 targets**, each capable of receiving a distinct payload. **Never assume target 1 executes before target 2**; deliveries run independently with separate retries and can arrive out of order.

### 15.2. One rule with many targets vs many rules?

| Design | Good when | Downsides |
|---|---|---|
| **One rule → many targets** | Identical match criteria and owner/governance | Editing pattern affects every target on the rule |
| **Many rules → 1 target each** | Consumers differ in eligibility/owner/lifecycle | More rules, cost/ops, overlap risk |
| **One rule → MQ → multiple consumer groups** | Need buffering, offline replay/retention, consumer scaling | MQ management, ordering/partitioning |
| **EventBridge-to-EventBridge** | Cross-account routing, domain boundaries | Extra hop, IAM, loop prevention, and cost |
| **Event Stream 1:1** | Continuous ETL/synchronization | Lacks arbitrary multi-target fan-out rules |

If invoices apply to all `status=PAID` while CRM wants `market=VN`, use **two rules** with distinct conditions rather than matching everything and making consumers discard unwanted messages. Targets must still validate inputs since filters are not security boundaries.

### 15.3. One event can match multiple rules

Suppose `OrderPaid VN` matches both `all-paid` and `high-value-paid`. If **both rules point to the same target**, that target can receive **two deliveries** for the same business event. That is expected behavior, not a broker bug. Track **rule names/target IDs**, enforce idempotency keys, and avoid unintended overlapping rules.

### 15.4. Target acknowledgement is not effect completion

EventBridge pushing to SMQ gets an ACK once the queue accepts the message. That **does not mean Fulfillment shipped the order**. Similarly, FC accepting an event and enqueuing another job returns invocation success before business completion. **Final SLOs must measure business state**, not EventBridge delivery metrics alone.

## 16. Target types supported in 2026 docs

Per **Manage event rules (03/2026)** and **Event targets overview**, supported targets may include:

| Group | Example targets | Notes |
|---|---|---|
| **Serverless** | Function Compute | Function version/alias, execution role, retries |
| **Message queue** | ApsaraMQ for RocketMQ | Topic type, consumer groups, message semantics |
| **AMQP** | ApsaraMQ for RabbitMQ | Exchange/vhost/routing key and auth |
| **Lightweight queue** | SMQ (MNS) | Visibility, retention, receive/delete semantics |
| **Event forwarding** | EventBridge bus | Same-region/cross-account paths per support, loop guards |
| **HTTP/HTTPS** | Gateways and API destinations | Credentials, TLS, throttling, idempotency |
| **Notifications** | Direct Mail / DingTalk | Consent, templates, failure policies |
| **Relational sinks** | ApsaraDB RDS for MySQL or self-managed MySQL where supported | Credentials, schema mapping, DB transaction uniqueness |

Do not assume every target type supports every transformation, region, account, or SLA. The **5 targets per rule** cap applies per rule, not across the entire account.

### 16.1. Function Compute (FC)

When targeting FC:

1. Verify region/function/alias and target event format.
2. Pick Complete Event if the handler parses CloudEvents; Template/Partial if it expects plain business fields.
3. Bound invocation permissions, concurrency, timeouts, and retries.
4. Handler validates schema/source/idempotency and authorizes data.
5. Commit business outcomes to RDS/logs; **never ACK business success before commit**.
6. Alert separately on FC invocation errors and EventBridge delivery failures.

**FC does not replace data transactions.** If a function calls a payment gateway and times out before reading the response, retries can double-charge unless the API/provider enforces idempotency keys.

### 16.2. SMQ/RocketMQ/RabbitMQ

Routing from EventBridge into an MQ provides:

- Buffering when consumers go offline.
- Per-consumer scaling and backpressure.
- MQ-native DLQs/visibility/retries.
- Decoupling EventBridge delivery lifecycles from consumer processing.

Note the **two retry layers**: EventBridge→MQ and MQ→consumer. Consumers can receive duplicates from either layer. Enforce business-effect idempotency and correlate EventBridge IDs with message keys.

### 16.3. HTTPS/HTTP targets

HTTP POST calls can time out after the target **already committed** its transaction, causing EventBridge retries to send duplicates. Targets need:

- Authentication (mTLS/OAuth/API key per integration) and TLS.
- `Idempotency-Key`/body event ID per API contract.
- Sensible deadlines/timeouts and 429/5xx retry semantics.
- Rate limits and backpressure.
- 2xx returned only once requests are **safely persisted** per target contract.
- Clear error codes: 4xx permanent vs 429 retryable per EventBridge connector policy.
- Never place credentials or PII in URL query strings or logs.

### 16.4. API Destinations and Connections

Per **Manage API Destinations (21/06/2026)**, EventBridge separates:

- **Connection:** defines networking and authentication.
- **API Destination:** defines HTTP method, URL, and API metadata.
- One Connection can serve multiple API Destinations.
- Authentication options include **Basic**, **OAuth Client Credential**, and **API Key** per docs.
- Multiple rules can reference the same API Destination for centralized endpoint updates.

**Basic Auth is Base64-encoded only**, not encrypted; send strictly over HTTPS and manage passwords via supported secret stores. Having a working HTTPS URL does not prove the target authenticates event provenance or prevents replays.

## 17. Cross-account and cross-region routing

### 17.1. When is it needed?

Suppose an organization owns **Account A (commerce-prod)** and **Account B (audit/central-ops)**. Account A wants to send minimized `OrderPaid` events to Account B's audit bus without granting Account B read access to orders RDS.

Per **Route events across Alibaba Cloud accounts (2026)**, EventBridge provides **EventBridge target → Other Alibaba Cloud account** specifying **Account ID, Event Bus Name**, and **Complete Event** in the official workflow alongside matching trust policies.

~~~mermaid
flowchart LR
  APP["Account A: Order service"] --> BUS1["A: commerce-prod bus"]
  BUS1 --> RULE["A: audit-export rule"]
  RULE -->|"EventBridge target + cross-account authorization"| BUS2["Account B: audit bus"]
  BUS2 --> R2["B: audit rule"]
  R2 --> SLS["SLS/authorized processing"]
~~~

**Important:** cross-account forwarding **does not override data residency rules**; verify target region/account, RAM trust, sensitive fields, and network costs. If a cross-account flow supports Complete Event only, **sanitize at the producer or an intermediary** beforehand rather than assuming Template is available on every connector.

### 17.2. Preventing loops

If rule A forwards all `OrderPaid` events to B and rule B forwards them back to A, you get a **routing loop, retry storm, and bill spike**. Mitigations:

- Separate `source/type`/namespaces per bus with target route allowlists.
- Never deploy bidirectional catch-all forwarding.
- Attach `originBus`, `hopCount`, or route provenance metadata where supported and enforce checks in adapters/handlers.
- Cap `maxHops` in app connectors and dedup `source+id`.
- Test negative cases in labs; never test loops in production.
- Monitor abnormal spikes in inbound events relative to business commits.

### 17.3. Same-region rule defaults vs special routing

2026 limits docs note targets of a **single event rule** must be same-region per product specs, while separate **use cases** exist for cross-account and cross-region transfer setups. Never state "any rule can target FC in another region directly." For DR/multi-region, use **supported EventBridge forwarding, replication, or application publishers**, testing IAM/region quotas under data-residency approvals.

## 18. Reliability: delivery retries, DLQs, and event persistence

### 18.1. Event buses vs event streams

**EventBridge Retry and Dead Letter (11/03/2026)** documents **retries, fault tolerance, and DLQs for Event Streams / Message Integration**. Meanwhile, **Event Buses and Event Rules** carry integration-specific target delivery/retry settings. **Never assume "every bus rule retries 176 times"** from reading an Event Streams page.

| Context | What to check |
|---|---|
| **Bus rule → FC/SMQ/HTTP** | Target/region-specific rule delivery/retry settings |
| **Event Stream** | Backoff/exponential retries, fault tolerance, DLQ behavior |
| **MQ consumer** | RocketMQ, SMQ, or RabbitMQ visibility/retries/DLQs |
| **FC async invocation** | Function async retries and dead-letter destinations |
| **Business outbox** | Dispatcher retries, unique event IDs, reconciliation |

### 18.2. Event Stream retry defaults — do not generalize to all rules

Specifically for **Event Streams** (03/2026 docs):

| Policy | Attempts | Interval |
|---|---|---|
| **Backoff retry (default)** | Up to **3 retries** | Random **10–20 seconds** |
| **Exponential decay** | Up to **176 retries over 1 day** | 1s, 2s, 4s... capped at **512s** |
| **Fault tolerance allowed** | When retries exhaust: send to DLQ if configured, else discard | Stream continues |
| **Fault tolerance prohibited** | When retries exhaust: task pauses, status `Ready` | Requires manual remediation |

**DLQ is disabled by default** in Event Streams docs; enabling fault tolerance allowed without a DLQ **discards** failed messages after retries. Event Stream DLQ targets can be RocketMQ, SMQ, Kafka, or EventBridge. These figures serve for **layer comparison**, not as guarantees for every Event Bus rule.

### 18.3. DLQs do not solve every failure

- **Unmatched** events are not delivery failures.
- If a producer fails to publish, the bus never sees the event; you need a transactional outbox or durable producer.
- If a consumer receives an event from MQ and business logic fails, EventBridge already got its MQ ACK; handle via **consumer-side retries/DLQs**.
- EventBridge target retries can duplicate side effects if ACKs are lost.
- DLQs themselves have quotas/retention and fail if IAM/endpoints break.

**DLQ runbooks** must specify owners, storage, retention, rule mappings, inspection tools, root-cause fixes, rate-capped redrives, and business idempotency. Never re-drive an entire DLQ blindly without checking which effects already committed.

## 19. Transactional outbox: never lose events after DB commit

### 19.1. Dual-write failure

In Spring Boot:

~~~text
BEGIN TRANSACTION
  UPDATE orders SET status='PAID'
COMMIT
PUBLISH OrderPaid to EventBridge
~~~

If the process crashes **after COMMIT and before PUBLISH**, the order sits PAID in RDS with no invoice/shipping event. Publishing before COMMIT risks consumers processing rolled-back transactions. **MySQL transactions and EventBridge API calls are not automatically atomic.**

### 19.2. Outbox pattern

~~~mermaid
sequenceDiagram
  participant API as Order Service
  participant DB as RDS MySQL
  participant DISP as Outbox dispatcher
  participant EB as EventBridge
  participant T as Invoice/Shipping target
  API->>DB: BEGIN, update order PAID, insert event row
  DB-->>API: COMMIT
  DISP->>DB: Fetch unpublished events
  DISP->>EB: PutEvents (same stable source/id)
  EB-->>DISP: Publish response
  DISP->>DB: Mark published
  EB->>T: Rule match + transform + delivery
  T-->>EB: Target acceptance
~~~

If the dispatcher crashes after EventBridge ACKs but before marking published, it re-publishes; downstreams must be idempotent. Store `eventId, eventType, businessKey, schemaVersion, createdAt, publishedAt, attempts, lastError` with minimal payloads.

### 19.3. Producer transaction pseudocode

~~~sql
-- RDS MySQL LAB: logic example only, do not run in production.
START TRANSACTION;

UPDATE orders
SET status='PAID', version=version+1
WHERE id='order-demo-1001'
  AND status='PENDING_PAYMENT';

-- Insert OrderPaid into outbox ONLY when affected_rows=1.
INSERT INTO outbox (
  event_id, aggregate_id, event_type, schema_version, payload_json
) VALUES (
  'ev-demo-order-1001-v3', 'order-demo-1001',
  'com.shop.order.paid.v1', 1,
  '{"orderId":"order-demo-1001","market":"VN","status":"PAID"}'
);

COMMIT;
~~~

**Running this SQL script without checking affected rows can emit bogus events**: real application transactions must verify updated row counts, unique constraints, and business state before inserting outbox rows; if not 1, roll back or no-op. Never concatenate SQL strings or store real PII in outboxes.

### 19.4. Publish response does not guarantee downstream completion

The `PutEvents` API returns per-entry status and `FailedEntryCount` per docs. **HTTP 200 does not guarantee every batch entry succeeded**; handle partial failures, retries, and stable event IDs. After EventBridge ACKs, rule matching, transformation, and target delivery run as separate pipelines that can fail independently.

## 20. Idempotency and dedup: mandatory at every target

### 20.1. Business effect keys

| Target | Business key | Invariant |
|---|---|---|
| Invoice FC | `invoice:orderId:paymentVersion` | Never issue two valid invoices for one payment |
| Shipping MQ | `fulfillment:orderId:shipRequestVersion` | Never create duplicate fulfillment orders |
| CRM HTTP | `crmSync:orderId:eventVersion` | Never create duplicate contacts/tickets |
| Analytics | `source+eventId` or batch dedup key | Never double-count the same event |
| Refund handler | `refund:paymentId:refundAttemptId` | Never refund twice |

**EventBridge retries, producer timeouts, and overlapping rules all cause duplicates.** In-memory dedup stores fail across restarts and scale-outs; use durable unique constraints or atomic compare-and-set, treating duplicates as **no-op successes**.

### 20.2. Example ledger (illustrative, non-executable)

~~~sql
-- RDS MySQL LAB.
START TRANSACTION;

INSERT INTO processed_effects(effect_key, processed_at_utc)
VALUES ('invoice:order-demo-1001:v3', UTC_TIMESTAMP(3));
-- UNIQUE(effect_key) guards against concurrent duplicates.
-- Create invoice + outbox ONLY if INSERT succeeds.
-- On duplicate key: roll back and ACK no-op.
-- If invoice creation fails: roll back claim so event retries.

COMMIT;
~~~

With external payment gateways, a local DB unique ledger **cannot make external API calls atomic**. Supply provider idempotency tokens where offered, query transaction state on timeouts, and reconcile.

## 21. Schema evolution and avoiding "silent rule death"

### 21.1. Changes that break routing

| Producer change | Consequence |
|---|---|
| `type` changes `paid.v1` → `paid.v2` | Exact v1 rules stop matching v2 |
| `market` changes `VN` → `vn` | Case-sensitive mismatch drops events |
| `status` moves into `data.payment.status` | Old nested path stops matching |
| `amountMinor` changes number → string | Numeric filters stop matching |
| `customerId` removed | Template JSONPath fails to resolve |
| `source` renamed during Java package refactor | Rules pinned to old source miss events |
| `subject` URL-encoding changes | Prefix/suffix patterns diverge |
| Producer emits `null` instead of omitting field | `exists`/null filter behavior changes |
| New extra fields added | Old patterns still match, yet Complete Event forwards extra data |
| Target API changes contract | EventBridge delivery hits 400 or target ingests bad payload |

### 21.2. Expand–migrate–contract for events

1. **Expand**: producer keeps old fields while adding new non-breaking fields.
2. **Migrate**: create/test v2 rules in lab or shadow rules with safe no-op targets.
3. **Controlled dual-consume**: if needed, consumers accept v1+v2 while deduping to avoid double effects.
4. **Switch**: switch producer types/transforms/target contracts with change tickets and metrics.
5. **Contract**: remove old fields/types/rules only after retention/replay windows expire and consumers confirm.
6. **Rollback**: keep a path to revert routing without losing business events via outbox/replay.

Never delete old rules immediately upon deploying v2 producers, as **old producer pods or retried batches** may still be in flight.

### 21.3. Schema Registry

EventBridge provides **Schemas** in its product matrix for certain event types and integrations, aiding documentation, codegen, and validation where supported. **Registering a schema does not make producers and targets validate automatically** unless integrated into contract gates. Maintain producer tests, consumer compatibility tests, and golden event-pattern tests.

## 22. Security: IAM, trusted sources, and target protection

### 22.1. RAM least privilege

EventBridge defines RAM policies/actions such as:

- `eventbridge:PutEvents` for publishers targeting a specific custom bus.
- `eventbridge:CreateRule`/`UpdateRule`/`DisableRule`/`DeleteRule` restricted to platform operators.
- `eventbridge:UpdateTargets`/`DeleteTargets` gated behind change approval since changing destinations can exfiltrate data.
- `ListRules`/`ListTargets` for read-only auditors.
- `AliyunEventBridgeReadOnlyAccess` or scoped custom read-only roles for operations.
- Target delivery roles/trust policies scoping EventBridge access to FC/MQ/RDS.

**Never grant `eventbridge:*` on `*` to an app needing only publish access.** Verify exact resource ARNs and RAM actions against current EventBridge docs for your region before applying.

### 22.2. Illustrative policy JSON (do not deploy directly)

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["eventbridge:PutEvents"],
      "Resource": [
        "acs:eventbridge:ap-southeast-1:1234567890123456:eventbus/commerce-lab"
      ]
    }
  ]
}
~~~

Account ID is fake. In production, verify policy syntax, trusted identities, resource naming, RAM action support, and principals. On ECS/ACK/SAE, prefer **RAM roles/STS or workload identities** over long-lived AccessKeys embedded in code or container images.

### 22.3. Publisher input validation

Producers must enforce:

- Allowed event source/type lists and `schemaVersion`.
- Valid `id`, stable across retries.
- Business transaction committed before emitting; no speculative events.
- `tenantId, orderId, market` sourced from authoritative server context.
- No API tokens, card details, or full personal addresses inside payloads.
- Event size/batch limits; never compress raw PII to bypass size checks.
- Publish rate limits/quotas and backpressure when EventBridge throttles.

**EventBridge patterns do not verify whether a payment is genuine.** Only the source of truth and business signatures/authorization establish that an order was paid.

### 22.4. HTTP targets must prevent SSRF, leakage, and replays

Never construct target URLs dynamically from event data like `https://${customerProvidedUrl}`. API destinations need **domain allowlists**, TLS, authentication/secret management, timeouts, and redaction of Authorization tokens from logs. Webhook receivers need signatures/auth and nonces/idempotency. EventBridge connection auth (Basic/OAuth/API Key) **does not replace inbound application authorization controls**.

### 22.5. Data residency, PII, and retention

- Buses, targets, logs, and DLQs live in specific regions with data residency implications.
- Complete Event can transmit more fields than intended.
- Event Tracking shows event details; restrict who can inspect PII.
- DLQs/replays/archives can retain raw events longer than normal requests.
- Masking inside one target does not protect copies sent to other targets.
- Deleting user records must account for event logs, downstream stores, and policy-mandated retention.

**Never treat an event bus as an infinite immutable archive.** For compliance/auditing, use explicit EventHouse/OSS/SLS archival or audit ledgers with tight retention and access controls.

## 23. 2026 quotas and capacity planning

**EventBridge Limits (10/03/2026)** sets **region/event bus/event rule** caps; do not interpret them as guaranteed performance SLAs for every workload.

| Item | Value in Limits 2026 | Must verify |
|---|---|---|
| Default bus per region | **1** | Regions supporting EventBridge |
| Custom buses per region | **50** | Quota Center for increases |
| Rules per bus | **50** | Governance, duplicate rules |
| Default bus throughput | **10,000 events/s** | Burst behavior, quotas, target rates |
| Custom bus throughput | **3,000 events/s/bus** | Ingest capacity and throttling |
| Targets per rule | **5** | Same-region target limit |
| Single event message size | **256 KB** in Limits 2026 | API/SDK compatibility, billing units |
| Messages per batch | **16** | Batch API |
| Total batch size | **1 MB** in Limits 2026 | Legacy API docs cite lower caps |
| Template size | **10,240 characters** | Transformed string payload |
| Transformer value size | **10,240 characters** | JSONPath/variable/template limits |
| Event `id` max length | **128 characters** | Alphanumeric start, valid chars |
| Event `source` max length | **128 characters** | Contract |
| Event `subject` max length | **512 characters** | ARN/object paths |
| Event `type` max length | **64 characters** | Versioning conventions |

### 23.1. Mind discrepancies between old API docs and 2026 product limits

Older **PutEvents API** docs (**09/03/2023**) cite **64 KB** max per event and **256 KB** per batch, whereas **EventBridge Limits 03/2026** cites **256 KB** per event and **1 MB** per batch. This reflects **documentation/API version differences**, so never assume both apply identically across every SDK.

**Safe application engineering:**

1. Keep payloads **small, ideally under 64 KB** unless strictly needed.
2. Pass `OSS object references` or IDs for large artifacts instead of embedding PDFs/images/receipts.
3. Verify limits for your exact **API endpoint/SDK/version/region/edition** with batch integration tests.
4. Handle `FailedEntryCount` and payload-too-large errors explicitly instead of retrying forever.
5. Alert when approaching bus throughput, rule counts, or template size limits.

### 23.2. Fan-out multiplies delivery attempts

Suppose a bus receives **2,000 events/s**; 40% match rule A with **3 targets** and 20% match rule B with **2 targets** (assuming independent evaluation):

\[
R_{\mathrm{matched,A}}=2000\times0.4=800/s
\]

\[
R_{\mathrm{delivery,A}}=800\times3=2400/s
\]

\[
R_{\mathrm{matched,B}}=2000\times0.2=400/s
\]

\[
R_{\mathrm{delivery,B}}=400\times2=800/s
\]

That yields **3,200 initial target deliveries/s**, before retries or other rules. **2,000/s bus ingress** does not mean 2,000/s downstream load. If an HTTP target handles only 300 req/s yet receives 800/s, insert a queue, throttle, sample (where business-valid), or switch to rate-limited MQ consumers.

### 23.3. Per-layer sizing

| Layer | Common bottleneck | Metric |
|---|---|---|
| Producer/outbox | DB commits, dispatcher throughput | Pending outbox age, publish error count |
| Event bus | Event ingress quota, bus throttling | Inbound events/s, 429/flow-control |
| Pattern engine | Rule count, regex-like patterns | Matched/unmatched distribution |
| Transformer | Templates/missing JSONPaths, value sizes | Transform failures/invalid outputs |
| Event targets | Per-target rate limits or auth | Delivery failures/response time |
| MQ | Consumer lag, retention, DLQs | Ready, inflight, oldest age |
| FC | Concurrency, cold starts, timeouts | Invocations, throttled/errors, p95/p99 |
| HTTP/CRM | 429, network/TLS, provider budgets | 2xx/4xx/5xx, request duration |
| RDS | Connections, locks, unique ledger indexes | Commit latency, deadlocks, business duplicates |

**Adding another rule** never increases an HTTP target's capacity. Fix target scaling and buffering first.

## 24. Event Tracking: separating receive, filter, and deliver

Per **Event Tracking (21/08/2026)**, the older feature **Event Query** was renamed **Event Tracking**, keeping equivalent functionality to inspect event details/traces by event ID on custom buses or time ranges for supported system events.

### 24.1. Tracing an event in sequence

~~~mermaid
flowchart LR
  P["Producer / PutEvents"] --> R["Receive event"]
  R --> F["Filter event (pattern evaluation)"]
  F -->|"Matched"| D["Deliver event"]
  F -->|"Unmatched"| N["No delivery for rule"]
  D -->|"Target accepted"| OK["Target success recorded"]
  D -->|"Target failed"| ERR["Delivery failure / retry policy"]
  ERR --> DLQ["DLQ if configured/supported"]
  OK --> B["Business consumer processes separately"]
~~~

Event Tracking answers:

1. Did the bus receive `id=...`?
2. Did the event match the **intended rule**?
3. Was the rule enabled at arrival time?
4. Was a delivery attempt sent to the target?
5. What status/error or latency did the target return?
6. Did output event details/target mappings match the schema?
7. Did the business consumer finish (requiring external app logs/DB checks)?

### 24.2. Not seeing a trace does not always mean the event wasn't emitted

Possible reasons:

- Producer called a different bus or region.
- Publish hit rate limits, permission denial, or batch partial failure.
- Wrong event ID, source, or time range/timezone in search.
- Retention/feature limits expired in Event Tracking.
- Rule disabled or unmatched, producing no delivery trace.
- Event reached MQ, yet consumer failed to ACK.

**Never re-emit events in production blindly** just because they are missing in the GUI: an earlier publish may have succeeded with a lost response, risking duplicate payments/invoices without idempotency.

## 25. Metric Monitoring and alerting

**View Metric Monitoring (17/07/2026)** exposes metrics for **custom event buses**:

| Metric | Meaning | Investigation |
|---|---|---|
| **Inbound event count/s** | Events successfully written to bus | Did producer traffic shift? |
| **Matched events count/s** | Events matching rules | Are rules capturing intended events? |
| **Unmatched events count/s** | Events matching zero rules | Schema drift or missing rules? |
| **Successful delivery count/s** | Successful target deliveries | Are targets reachable? |
| **Failed delivery count/s** | Failed target deliveries | 401/403/429/5xx, timeouts |
| **Downstream response time ms** | Publish to target ACK per monitor definition | Target latency/queuing |
| **Per-rule view** | Filter dashboard by rule | Which rule drives load or drops? |

**EventBridge delivery success does not equal business success.** For an SMQ target, successful delivery means the queue accepted the message; if the email consumer fails later, EventBridge doesn't know. Also monitor target-side `processed_success_total`, `dedupe_noop_total`, `DLQ_age`, `business_completion_lag_ms`, and RDS invariants.

### 25.1. Alert on SLOs, not raw metric names

- **P0:** Payment data routed to unauthorized targets or duplicate financial effects.
- **P1:** Invoice/shipping completion backlog breaches error budget; persistent target delivery failures.
- **P2:** Match rate drops to 0 after schema rollout; missing JSONPaths in transforms.
- **P3:** Abnormal producer publish spikes, unit cost jumps, unused rules.
- **Info:** Rules enabled/disabled/edited per change tickets; configuration drift.

Alerting on `unmatched events > 0` creates noise if the bus intentionally carries unsubscribed event types. Establish **expected match ratios** by source/type/traffic baseline and alert on deviations.

### 25.2. Correlation fields example

~~~json
{
  "eventId": "ev-demo-1001-v1",
  "source": "com.shop.orders",
  "eventType": "com.shop.order.paid.v1",
  "orderId": "order-1001",
  "ruleName": "invoice-vn-paid-v1",
  "targetId": "target-fc-invoice",
  "attempt": 2,
  "deliveryStatus": "RETRYING",
  "traceId": "trace-demo-6",
  "timestampUtc": "2026-11-29T03:01:05Z"
}
~~~

**This is a custom application logging schema**, not native Event Tracking API output. Never log raw PII or secrets; protect `orderId` logs under access policies.

## 26. Operating rules: create, enable, edit, disable, delete

**Manage event rules (03/2026)** outlines the Console path: **Event Buses → select region/bus → Event Rules → Create Rule**, defining **Basic Info → Event Pattern → Targets**. Operations include **Edit Pattern**, **Edit Targets**, **Enable**, **Disable**, and **Delete** with security confirmation where required.

### 26.1. Standard pre-change workflow

1. Select **account + region + bus** for the right environment; verify owner and change ticket.
2. Inventory existing rules/targets subscribing to the target event type.
3. Capture baseline event counts, matched/unmatched ratios, and delivery failures.
4. Prepare the JSON pattern with **positive/negative golden events**.
5. Test transform previews and target schemas (nulls, Unicode, numbers, quotes).
6. Verify target permissions, retries, DLQs/retention, and rate limits.
7. Estimate fan-out/cost impact and check region quotas.
8. Write a rollback plan: restore old patterns/targets without destroying evidence.
9. With approval, deploy/test in staging/canary and monitor.
10. Close the change only once business outcomes and audits PASS.

### 26.2. Editing patterns can drop events

Suppose an existing rule matches `paid.v1` and you immediately edit it to `paid.v2` while producers still emit v1 for several minutes. Those v1 events **do not match** and cannot be "retried" if no event archive/outbox exists. Safe strategy:

- Create a parallel v2 rule targeting a **side-effect-free test target**.
- Keep v1 active until all producers and consumers finish upgrading.
- When dual-routing to business targets, enforce idempotency.
- Disable v1 only inside an approved change window while watching unmatched metrics.
- Maintain outbox/replay windows to backfill any missed events.

### 26.3. Disable vs Delete

- **Disable:** stops forwarding matches while disabled; do not assume skipped events automatically replay upon re-enabling. Verify exact service/retention behavior.
- **Delete:** permanently removes the rule configuration in the Console per docs; rely on Git/IaC/backups.
- **Edit Targets:** alters destinations, equivalent to redirecting data egress; requires Security review.
- **Enable:** starts delivering matching events and may trigger bursts/backfills from sources depending on topology—monitor closely.

Never use "Disable then re-Enable" expecting EventBridge to replay missed events.

## 27. Infrastructure as Code, GitOps, and change review

### 27.1. Configuration organization conventions

An internal repository (this is **not** a prompt instruction to read files) might store:

~~~text
eventbridge/
  buses/
    commerce-lab.yaml
    commerce-prod.yaml
  rules/
    order-paid-vn-invoice-v1.json
    order-paid-vn-crm-v1.json
    order-canceled-restock-v1.json
  templates/
    invoice-request-v1.json
  tests/
    positive-event-samples.json
    negative-event-samples.json
~~~

None of these files are created by this lesson; it shows versioned rule governance. When using Terraform/ROS/OpenAPIs, verify **resource providers support the exact event pattern/transform/target fields** rather than inventing resource types or actions.

### 27.2. Pull-request rule review checklist

| Question | If missing |
|---|---|
| Is `source/type` allowlist exact? | Over-matching or dropped events |
| Do nested `data` fields match schema? | Zero matches |
| Do array OR values create unwanted pairs? | False positives |
| Are missing/null/case edge cases tested? | Schema drift breaks routing |
| Does Template preserve `eventId/businessKey`? | Duplicate side effects |
| Does Template strip PII/secrets? | Data leak |
| Are targets in the right account/region with owners? | Misrouting |
| Are HTTP auth/secrets properly set? | 401/403/PII leaks |
| Are retries/DLQs appropriate? | Lost events or storms |
| Is target-side idempotency implemented? | Duplicate invoices/shipments |
| Are quota/cost impacts estimated? | 429s or bill shock |
| Are rollback/canary/golden events ready? | Hard recovery |

### 27.3. Drift detection

Pull live configs via an authorized read-only account and diff against version control (`ruleName`, event pattern, targets, transform template, retry settings, enabled state). Unapproved manual Console edits can quietly divert data to unauthorized targets. Pair ActionTrail/control-plane logs with IAM conditions and approvals to curb drift.

## 28. TCO and reading EventBridge bills

**EventBridge Billing overview (06/07/2026)** and event-bus price schedules state:

- **Default/system event buses** bill differently from custom buses.
- **Custom event buses** bill per published event under the pricing policy.
- **Event pushes to custom targets** can bill per push.
- **Event pushes to Alibaba Cloud service targets** carry separate terms; check current pricing.
- **Event Streams** bill separately per event or CU, separate from buses.
- Events exceeding **64 KB** can count as multiple **billing events**.
- Downstream services like FC/MQ/HTTP gateways, SLS/log storage, RDS, and networking bill separately.

### 28.1. Unit price snapshot (not a future quote)

The event-bus price schedule published 23/10/2025 lists **USD 0.82 per 1 million published custom-bus events** and **USD 0.91 per 1 million pushes to custom targets**, while published default-bus events and Alibaba Cloud service targets were listed free in those respective line items. **Verify November 2026 pricing and your exact account terms before forecasting real bills**, as announcements/regions/SKUs/traffic vary.

### 28.2. Illustrative estimate

Assumptions:

- **10 million events/month** onto a custom bus, all under 64 KB.
- 40% match a custom HTTPS CRM target = **4 million pushes**.
- 100% match an Alibaba Cloud MQ target = **10 million pushes**.
- Zero retries, cross-region traffic, discounts, or taxes.
- **Applies only the pricing snapshot above** for EventBridge.

\[
C_{\mathrm{custom\ bus\ publish}}
=10\times0.82=8.20\ \mathrm{USD}
\]

\[
C_{\mathrm{custom\ HTTP\ push}}
=4\times0.91=3.64\ \mathrm{USD}
\]

\[
C_{\mathrm{illustrative\ EventBridge}}=11.84\ \mathrm{USD}
\]

This is **not total system cost**. Add FC/MQ subscriptions/usage, DB transactions, SLS/ARMS retention, API destination capacity, data transfer, retries, and ops.

### 28.3. Fan-out costs

Matching 4 targets does not bill as a single delivery; billing depends on **target types/units** and retry behavior. Replacing a **custom HTTPS** target with **SMQ + consumer** might cut direct custom-target push fees while adding SMQ requests, consumer compute, and latency; decide only after benchmarking and modeling TCO under the same SLO.

### 28.4. Narrower filters vs publish fees

Filters reduce **target invocations/deliveries** and downstream load, yet events published to a custom bus **can still incur ingestion charges** even if unmatched. Never assume "unmatched events cost nothing end-to-end." For very high-volume sources, consider **producer-side filtering** where business permits, or a 1:1 Event Stream for pipelines needing no fan-out.

## 29. Lab 1 — Reading and predicting event patterns (cloud-free)

**Objective:** complete a truth table without invoking `PutEvents`.

### 29.1. Pattern prompt

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN", "SG"],
    "amountMinor": [{"numeric": [">", 100000]}],
    "status": ["PAID"]
  }
}
~~~

### 29.2. Test cases

| Case | `source` | `type` | `market` | `amountMinor` | `status` | Match? |
|---|---|---|---|---|---|---|
| A | orders | paid | VN | 350000 | PAID | Yes |
| B | orders | paid | SG | 120000 | PAID | Yes |
| C | orders | paid | MY | 350000 | PAID | No |
| D | orders | created | VN | 350000 | PENDING | No |
| E | orders | paid | VN | 100000 | PAID | No (strict `>`) |
| F | orders | paid | VN | `"350000"` | PAID | No (string) |
| G | orders | paid | VN | 350000 | missing | No |
| H | orders | paid | vn | 350000 | PAID | No |
| I | orders | paid | VN | 350000 | PAID + extra metadata | Yes |

In the table, `orders` abbreviates `com.shop.orders` and `paid` abbreviates `com.shop.order.paid.v1`. Learners must explain **why** each case matches or fails, not merely check Yes/No.

### 29.3. Harder variant

To match **(VN AND amount>100000) OR (SG AND amount>500000)**, a single rule with `market=["VN","SG"]` and `amount>100000` wrongly matches **SG 200000**. Propose:

- Two explicit rules encoding the two conjunctions; or
- Producer computing a verified `riskBand`/`routingClass` field and exact-matching on it.

**Never rely on pairing two arrays positionally**, as EventBridge evaluates independent ORs per array and AND across keys.

## 30. Lab 2 — Designing transforms that preserve identity

### 30.1. Input event

~~~json
{
  "specversion": "1.0",
  "id": "evt-lab-0007",
  "source": "com.shop.orders",
  "type": "com.shop.order.paid.v1",
  "time": "2026-11-29T03:15:00Z",
  "data": {
    "orderId": "order-007",
    "amountMinor": 195000,
    "currency": "VND",
    "market": "VN",
    "customerName": "Anh \"Bình\"",
    "paymentToken": "REDACTED-DEMO-ONLY"
  }
}
~~~

### 30.2. Four output alternatives

1. **Complete:** entire event. Explain why this leaks excessive PII/metadata.
2. **Partial `$.data.orderId`:** only `order-007`. Why does the consumer lose the event ID?
3. **Constant `{"job":"invoice"}`:** identical for every event. Why is this insufficient for invoicing?
4. **Template:** build output with `eventId, orderId, amountMinor, currency, market`, **omitting** `customerName/paymentToken`.

Proposed variable map:

~~~json
{
  "eventId": "$.id",
  "orderId": "$.data.orderId",
  "amount": "$.data.amountMinor",
  "market": "$.data.market",
  "currency": "$.data.currency"
}
~~~

Template:

~~~text
{
  "eventId": "${jsonEscape(eventId)}",
  "orderId": "${jsonEscape(orderId)}",
  "amountMinor": ${amount},
  "currency": "${jsonEscape(currency)}",
  "market": "${jsonEscape(market)}"
}
~~~

### 30.3. Edge cases to test

- `orderId` containing quotes or Unicode.
- `amountMinor` arriving as a string or null.
- Missing `market`.
- `schemaVersion=2` event with `data.order.id`.
- Empty or non-unique `eventId`.
- Template output exceeding 10,240 chars.
- HTTP target returning 200 while silently ignoring a mismatched body schema.
- Complete Event carrying unauthorized tokens/PII.

**Passing criteria:** valid JSON types, identity preserved, sensitive fields stripped, mappings accurate, and target schema validator active.

## 31. Lab 3 — Multi-target OrderPaid architecture

### 31.1. Business requirements

- Order Service on **SAE** confirms payment in **RDS**.
- Invoice FC processes all VN `OrderPaid` events.
- Shipping SMQ receives all captured `OrderPaid` events for both VN and SG.
- CRM HTTPS receives only VN orders with marketing consent.
- Risk monitor receives high-value paid orders without tokens or PII.
- Never issue duplicate invoices despite producer/target retries.
- Includes cost, latency, monitoring, and rollback plans.

### 31.2. Proposed design

~~~mermaid
flowchart TB
  APP["SAE Order Service"] --> DB["RDS: transaction + outbox"]
  DB --> DISP["Outbox dispatcher"]
  DISP --> BUS["EventBridge commerce-prod custom bus"]
  BUS --> A["Rule invoice-vn-paid"]
  BUS --> B["Rule shipping-paid"]
  BUS --> C["Rule crm-vn-consented"]
  BUS --> D["Rule high-value-risk"]
  A --> FC["FC invoice: Template with idempotency"]
  B --> SMQ["SMQ shipping: Complete or Template"]
  C --> HTTPS["CRM API Destination: minimized template"]
  D --> RISK["RocketMQ risk queue: references only"]
  FC --> I["Invoice DB ledger"]
  SMQ --> S["Shipping consumer ledger"]
  HTTPS --> CDB["CRM dedup record"]
  RISK --> MON["Risk review"]
~~~

### 31.3. Rule examples

**Invoice VN:**

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN"],
    "status": ["PAID"]
  }
}
~~~

**Shipping all captured:**

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {"paymentState": ["CAPTURED"]}
}
~~~

**CRM VN opted-in:**

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "market": ["VN"],
    "marketingConsent": [true]
  }
}
~~~

**Risk amount** (lab values within numeric filter bounds):

~~~json
{
  "source": ["com.shop.orders"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "amountMinor": [{"numeric": [">", 999999]}]
  }
}
~~~

Fields like `marketingConsent`/`paymentState` require a **contract with the authoritative producer**, and consent may be revoked **after the event**, so CRM must re-verify fresh consent before sending campaigns.

### 31.4. Threat model

| Risk | Guardrail |
|---|---|
| Spoofed `OrderPaid` producer | RAM publisher scope + source business validation |
| Overlapping rules double-invoicing | Unique effect-key in invoice DB |
| CRM leaks `paymentToken` | Template data minimization + outbound review |
| HTTP 429 and retry storm | Rate limits, retry budgets, target DLQs |
| Accidental rule disable | Change approval, unmatched alerts, outbox replay |
| FC timeout after commit | Idempotency ledger + provider reconciliation |
| API Destination credential leak | Secret management, rotation, access audits |
| Order event schema v2 | Expand/migrate/contract golden tests |

### 31.5. Go/No-Go

**GO** when rule truth tables, transforms, least privilege, regions, retries/DLQs, idempotency, and observability all have evidence. **NO-GO** on PII leaks, unreconciled payments, broken rule matches, conflating delivery with business outcomes, or missing rollback plans.

## 32. Lab 4 — Read-only Console inspection

**Never create/edit rules/targets, publish events, disable/delete resources, or re-drive DLQs in production.** With read-only sandbox access:

1. Confirm **account/region/event bus type**.
2. Inspect rule counts and Enabled/Disabled states.
3. Pick one rule, read its **event pattern**, and identify AND/OR and nested fields.
4. Inspect **targets list**, verify count under quota 5, target regions, and identities.
5. Read each target's **transformation type**; distinguish Complete, Partial, Constant, and Template.
6. Check JSONPath and template preview on a synthetic event if side-effect-free.
7. Inspect retry/DLQ settings for that exact rule/stream/target integration.
8. Inspect **Event Tracking** for a provided lab event ID, identifying receive/filter/deliver stages.
9. Inspect **Metric Monitoring**: inbound, matched/unmatched, delivery failures, response time.
10. Cross-check **RAM PutEvents**, target roles, and audit/config changes.
11. Review billing by resource/region/target type without pasting secrets into tickets.
12. Archive evidence/screenshots with **PII, account IDs, and credentials redacted** per policy.

### Lab report template

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Event rule, filter, transform and event routing
Region / Account / Bus Type / Bus Name:
Owner / Environment / Change Ticket:
Event producer, source/type schema and version:
Expected events per second / event size:
Rules and enabled state:
Event pattern positive & negative matches:
Nested fields / AND-OR / operators used:
Targets / count / region / account:
Transformation method per target:
Template JSONPath variables / escaping / schema preview:
Producer outbox and publish partial failure handling:
Consumer idempotency/effect key:
Retries / DLQ / failure semantics per integration:
Event Tracking receive/filter/deliver:
Inbound/matched/unmatched/delivery success/failure:
Business outcome SLO and correlation IDs:
RAM/publisher permissions/target auth/PII:
Estimated publish & push billing + downstream costs:
Change rollback/roll-forward and recovery evidence:
Go/No-Go / Owner / Security / DBA/SRE reviewers:
~~~

## 33. Troubleshooting: rules not delivering events as expected

| Symptom | Possibility | Check |
|---|---|---|
| `PutEvents` reports success yet FC doesn't run | Unmatched pattern, disabled rule, failed target | Event Tracking receive/filter/deliver |
| Event ID not found | Wrong bus/region, publish failed, retention/search window | Producer response/`FailedEntryCount` |
| Rule matches 0 post-deploy | `source/type` or nested `data` changed | Compare event sample vs pattern |
| Only some markets get events | Case-sensitive `VN` vs `vn` | Pattern values, source contract |
| `numeric` fails to match | `amountMinor` is a JSON string, overflow/range | Type/precision |
| Events missing `status` still route | Pattern filtered only `type`, not `status` | Add required field predicate |
| `paid`/`refunded` cross-match wrong pairs | Independent OR across arrays | Split rules |
| `exists:false` behaves unexpectedly | Missing field differs from `null` | Actual event JSON |
| Subject suffix misses OSS uploads | URL-encoded/cased object key, path format | Raw CloudEvent subject |
| JSONPath outputs unreplaced placeholder | Field rename/schema drift | Template variables vs sample |
| Template produces invalid JSON | Unescaped quotes/backslashes | `jsonEscape`, schema tests |
| Amount becomes text | Template quoted numeric variable | Transform output types |
| Complete Event leaks PII | Rule forwards full payload | Producer sanitize + per-target templates |
| CRM target receives two calls | EventBridge retries/overlapping rules/producer duplicates | Event ID, rule name, effect key |
| FC succeeds yet no invoice created | Handler enqueued job without committing business row | Invoice DB transaction/ledger |
| SMQ holds messages yet shipping stalls | Consumer lag/visibility/poison messages | SMQ metrics + consumer DLQ |
| HTTP target returns 401/403 | Credentials/permissions/TLS | Connection auth/secret rotation |
| HTTP 429s spike | Target rate limit, fan-out burst | Backpressure, MQ buffering |
| Target resource in another region | Direct rule region constraint | Target region/account topology |
| Cross-account forwarding fails | Trust policy, account ID, bus permissions | RAM cross-account use case |
| Routing loop | Events loop back to origin bus | Hop count/source allowlist |
| Rule edit drops business events | Disabled/unmatched during migration | Outbox/replay, staged rollout |
| Ingress 3,000/s hits custom bus ceiling | Quota/capacity | Regional bus limits, throttling |
| P99 spikes despite steady match rate | Target/downstream latency | Monitoring response time/FC/RDS |
| DLQ empty despite dropped events | Unmatched events are not failed deliveries | Pattern/Tracking |
| Sudden cost spike | Fan-out, retries, custom HTTP pushes, large payload units | Billing usage and target list |
| RBAC correct yet data leaks | Target credentials/Complete Event/direct consumers | Data minimization and auth boundaries |
| Rule deleted outside change process | Manual Console drift | ActionTrail/changes/IaC review |

### 33.1. Investigate layer by layer rather than guessing

~~~mermaid
flowchart TD
  S["Downstream missing business event"] --> P{"Producer committed & published?"}
  P -->|"No"| O["Check RDS outbox / PutEvents partial result"]
  P -->|"Yes"| B{"Bus received event?"}
  B -->|"No"| BR["Check region, bus, RAM, quota"]
  B -->|"Yes"| F{"Pattern matched?"}
  F -->|"No"| FP["Inspect source/type/data, rule enabled"]
  F -->|"Yes"| T{"Transformer output valid?"}
  T -->|"No"| TP["Fix JSONPath, schema, escaping"]
  T -->|"Yes"| D{"Target accepted delivery?"}
  D -->|"No"| DP["Check auth, region, retry/DLQ, 429/5xx"]
  D -->|"Yes"| C{"Business effect committed?"}
  C -->|"No"| CP["Check consumer logs, idempotency, DB/DLQ"]
  C -->|"Yes"| OK["Outcome correct; update evidence"]
~~~

Optimal order: **business commit → producer publish → EventBridge receive → rule match → transform → target delivery → consumer commit**. A green metric at an early layer does not prove downstream layers succeeded.

## 34. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "EventBridge event bus is a Kafka topic with infinite offsets/replay." | Buses handle routing; retention/replay differ from Event Streams/EventHouse/MQ. |
| "Default bus takes all custom OrderPaid events." | Custom apps publish to custom buses per taxonomy. |
| "Rules match using SQL WHERE." | Event patterns use JSON operators and nested arrays. |
| "Pattern fields combine with OR." | **AND across fields; OR across values of the same field**. |
| "Two same-length arrays zip positionally into pairs." | Independent ORs; split into separate rules for paired conditions. |
| "Regex works in EventBridge patterns." | Event pattern docs do not support regex. |
| "Omitting `status` from a pattern still requires `status` to exist." | Unmentioned fields are ignored. |
| "Missing, null, and empty string behave identically." | Each matches differently. |
| "`contains` supports arbitrary regex wildcards." | `contains` is a substring operator. |
| "String `amountMinor` matches numeric filters." | Requires a JSON numeric type. |
| "CIDR filters replace VPC firewalls." | It inspects an event field; it never authenticates network peers. |
| "Complete Event sends only `data`." | Complete sends the full CloudEvents envelope + `data`. |
| "Partial `$.data` keeps `eventId`." | Extracting `$.data` alone drops envelope attributes. |
| "Templates auto-escape JSON strings." | Use `jsonEscape` and test output. |
| "Missing JSONPaths always fail the Template." | Unreplaced placeholders can pass through and corrupt target data. |
| "Transforms provide bus-wide security masking." | Data already entered the bus; still minimize at the producer. |
| "A rule delivers to 5 targets in listed order." | No atomic ordering across targets by default. |
| "An event can match only one rule." | Events can match multiple rules/targets, creating duplicate deliveries. |
| "EventBridge target ACK means the order shipped." | Only transport delivery/acceptance; verify business outcomes separately. |
| "EventBridge retries 176 times for every event bus target." | 176 applies to Event Streams; check bus target policies separately. |
| "Unmatched events go to the DLQ." | Unmatched is not a delivery failure. |
| "DLQs are always on and retain forever." | Disabled by default with target-specific retention; inspect config. |
| "Having `id` prevents all duplicate processing." | Producer retries, rule overlaps, and side effects still need business dedup. |
| "RDS commit + PutEvents are automatically atomic." | Two separate systems; use transactional outbox. |
| "`PutEvents` HTTP 200 guarantees all entries succeeded." | Batch responses report individual failed entries. |
| "Any rule can target FC across regions directly." | Direct target region constraints apply; use supported forwarding. |
| "Adding targets adds zero cost." | Fan-out adds deliveries, target compute, and potential custom push fees. |
| "256 KB in Limits means every PutEvents SDK accepts 256 KB." | Legacy API docs cite smaller caps; test your actual SDK. |
| "Disabling/enabling a rule replays missed events." | No automatic replay guarantee. |
| "Raising bus quotas fixes slow HTTP targets." | Bottlenecks may lie in targets/consumers. |
| "Event source/type proves authentication." | Metadata is producer-supplied; enforce IAM/auth/business validation. |
| "API Destination Basic Auth encrypts credentials." | Basic uses Base64; require HTTPS and secret controls. |
| "High delivery success rate means business logic succeeded." | Verify business correctness, dedup, and end-to-end SLOs. |

## 35. Self-assessment questions

1. How do EventBridge event buses, event streams, and EventHouse differ?
2. Which event sources feed the default bus vs custom buses?
3. How do CloudEvents context attributes differ from the `data` payload?
4. Why is `source + id` important yet insufficient for business idempotency?
5. What components make up an event rule?
6. Where does EventBridge apply AND vs OR inside JSON patterns?
7. Do `type=["paid","refunded"]` and `status=["PAID","REFUNDED"]` pair up positionally?
8. When should you split into two rules instead of one rule with OR arrays?
9. How do exact, prefix, suffix, and contains differ?
10. Why do patterns lack regex, and why isn't `contains` a wildcard?
11. How do `anything-but` risks differ from positive allowlists?
12. Does a numeric filter match string `"350000"`?
13. What are the 2026 documented numeric and CIDR bounds?
14. Distinguish `exists:false`, `null`, and empty strings.
15. How do you write a nested pattern for `data.payment.status`?
16. How does an array field like `tags` match against a pattern array?
17. What are the four event transformation methods and their use cases?
18. How does `Partial $.data` impact deduplication?
19. Do Template variable definitions use JSONPath or SQL?
20. If `$.data.orderId` disappears, what happens to the template output?
21. Why is `jsonEscape` needed when building JSON strings?
22. When is `htmlEscape` appropriate?
23. What error occurs if a numeric JSON field gets quoted inside a Template?
24. How many targets can one event rule have, and what region limit applies?
25. Can one event match multiple rules and multiple targets simultaneously?
26. Why doesn't delivery success prove an invoice was generated?
27. When should you route to SMQ/RocketMQ instead of direct HTTP?
28. How do API Destinations and Connections differ?
29. Which authentication methods are supported for API Destinations in 2026 docs?
30. What IAM, payload, and loop considerations apply to cross-account EventBridge targets?
31. Why shouldn't Event Streams' 176-retry figure be assumed for every event bus rule?
32. Are DLQs for unmatched events or failed deliveries?
33. How does the outbox pattern close the RDS→EventBridge dual-write gap?
34. When `PutEvents` returns `FailedEntryCount > 0`, what must happen?
35. When an invoice target receives the same event twice, what invariant must hold?
36. Which rules/transforms break if schema v2 renames `data.orderId` to `data.order_id`?
37. Why doesn't pattern matching replace tenant authorization?
38. What are EventBridge 2026 limits on custom buses, rules, throughput, and batches?
39. Why do Limits 2026 and PutEvents API 2023 list different event sizes, and how do you stay safe?
40. With a custom bus at 2,000 events/s, rule A matching 40% into 3 targets and rule B matching 20% into 2 targets—what is the initial target delivery rate?
41. Which metrics do Event Tracking and Metric Monitoring expose?
42. Propose an alert when match rate drops abruptly to 0 post-deploy.
43. If a rule is disabled for 10 minutes, does re-enabling replay skipped events?
44. Why does rolling back a rule edit require outbox/replay rather than just reverting JSON?
45. Recap EventBridge and downstream cost drivers; why doesn't filtering make publishing free?
46. For `OrderPaid VN`, what are two mandatory negative tests?
47. How do you guarantee a transform never forwards `paymentToken` to CRM?
48. If a target hits 429s, which layer holds the bottleneck and how do you mitigate it?
49. Why can't `source` or EventBus event ID prove payment was truly captured?
50. What Go/No-Go evidence is required before enabling a production rule?

## 36. Alibaba Cloud documentation and verification sources

The references below are official sources cross-checked against updates published through **29/11/2026**. Examples separate **Event Bus rules**, **Event Streams**, legacy APIs, and regional features/pricing. Always verify **account editions, quotas, SDKs/APIs, endpoints, and pricing** before real deployments.

1. [EventBridge — What is EventBridge?](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge): event bus/event stream/EventHouse; EDA, CloudEvents, many-to-many; 08/2026.
2. [EventBridge — Event bus overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-bus-overview): default vs custom buses and event sources; 08/2026.
3. [EventBridge — Event source overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-source-overview): Alibaba Cloud events, custom SDK/webhook/MQ sources.
4. [EventBridge — Event overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-overview): CloudEvents 1.0 context/data/id/source/type; 03/2026.
5. [EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules): Create/Edit/Enable/Disable/Delete and 5 targets/same region; 03/2026.
6. [EventBridge — Event patterns](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-patterns): AND/OR, exact/prefix/suffix/contains/exclusion/numeric/CIDR/exists/array; 08/2026.
7. [EventBridge — Event patterns for streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-patterns-1): compare stream-specific filters; 03/2026.
8. [EventBridge — Event transformation](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-transformation): Complete, Partial, Constant, Template; 03/2026.
9. [EventBridge — Event transformation for streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-transformation-1): JSONPath, template variables, and jsonEscape/htmlEscape; 03/2026.
10. [EventBridge — Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview): FC, MQ, EventBridge, HTTP/HTTPS, notifications, and database targets.
11. [EventBridge — Limits](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits): 50 buses/region, 50 rules/bus, 5 targets, 3,000 custom events/s, message/batch/template limits; 03/2026.
12. [EventBridge — PutEvents API](https://www.alibabacloud.com/help/en/eventbridge/putevents): API publishing and response/failedEntryCount; 03/2023 page lists older limits than Limits 2026.
13. [EventBridge — API Destinations](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-api-destinations): Connections, Basic/OAuth/API Key, HTTP methods/network; 06/2026.
14. [EventBridge — RAM policies](https://www.alibabacloud.com/help/en/eventbridge/policies): PutEvents/rule management/resource-level actions.
15. [EventBridge — Route events across Alibaba Cloud accounts](https://www.alibabacloud.com/help/en/eventbridge/use-cases/route-events-across-alibaba-cloud-accounts): cross-account EventBridge forwarding and policies, 2026.
16. [EventBridge — Retry and Dead Letter](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter): **Event Streams** backoff/exponential, fault tolerance, DLQ; 03/2026.
17. [EventBridge — Event Streaming overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-stream-overview): 1:1 ETL/sync vs bus fan-out; 06/2026.
18. [EventBridge — Event Tracking](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-query-overview): Query renamed Tracking, receive/filter/deliver stages; 08/2026.
19. [EventBridge — View Metric Monitoring](https://www.alibabacloud.com/help/en/eventbridge/user-guide/view-metrics): inbound/matched/unmatched/delivery success/failure/downstream response time; 07/2026.
20. [EventBridge — Billing overview](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-overview): billing across buses/streams and resource categories; 07/2026.
21. [EventBridge — Event bus billing](https://www.alibabacloud.com/help/en/eventbridge/product-overview/billing-of-event-buses): snapshot of published custom bus/custom target prices/64 KB billing units; 10/2025.
22. [EventBridge — Manage event streams](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-streams): source/filter/transform/sink workflow, 03/2026.
23. [EventBridge — Getting started with custom source](https://www.alibabacloud.com/help/en/eventbridge/getting-started/connect-a-custom-event-source-to-eventbridge): custom bus/event rule/SMQ target and publishing.
24. [EventBridge — Alibaba Cloud service event sources](https://www.alibabacloud.com/help/en/eventbridge/user-guide/alibaba-cloud-service-event-sources): service events, ActionTrail/Config categories; 03/2026.
25. [EventBridge — Terms](https://www.alibabacloud.com/help/en/eventbridge/product-overview/terms): event rule, pattern, transformer, target, event house; 2026.
26. [Function Compute — Time triggers](https://www.alibabacloud.com/help/en/functioncompute/time-triggers): event/cron integration example, distinguishing recurring triggers from bus filters.
27. [CloudFlow — Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling): scheduled workflow orchestration, not an event rule automatically creating transactions.

**Conclusion:** On Alibaba Cloud, an **EventBridge event rule** combines three distinct tasks: **filtering** matching events via JSON patterns with AND/OR and supported operators; **transforming** payloads via **Complete/Partial/Constant/Template** as required by each target; and **routing** to one or more FC/MQ/EventBridge/HTTP targets within quota, region, and permission bounds. Yet **matching is not authorization, delivery success is not business completion, and fan-out is not a distributed transaction**. Reliable architectures pair **producer outboxes, schema contracts, minimized payloads, target idempotency, layer-appropriate retries/DLQs, Event Tracking/metrics, IAM, and change governance**—promoting rules to production only with **golden test, rollback/forward plan, SLO, and TCO evidence**.
