# Documenting Business Rules Beyond Schema Expressiveness

An OpenAPI specification can state that `quantity` is an integer from 1 to 20, `currency` must be `VND`, and `shippingAddress` is required when the customer selects home delivery. Yet a schema cannot know whether the account is suspended, whether inventory remains in stock at order lock time, whether a promo code has exhausted its usage quota, or whether a quoted price has expired. Those constraints depend on **business state, timing, identity, and external systems**.

With schemas alone, a client can send completely valid JSON and still receive `409 Conflict` or `422 Unprocessable Content`. Without supplemental business-rule documentation, integrators have to guess why and what to do next. Conversely, prose-only documentation without standardized schemas prevents SDKs and test tools from catching syntax errors automatically. **Trustworthy integration documentation combines structured data models with behavioral business contracts.**

This lesson belongs to the chapter **Specifications and Documentation for Integration** in the **INTEGRATION_API_FUNDAMENTALS** module. Aligned with treating APIs as communication contracts between systems, we connect request-response models, HTTP, data constraints, errors, authorization, concurrency, security, reliability, and compatibility into a practical method for documenting rules that are readable, testable, and maintainable.

After completing this lesson, you will be able to:

- Distinguish accurately what JSON Schema/OpenAPI can express versus what requires business-rule documentation.
- Author rules with stable IDs, applicability conditions, sources of truth, evaluation timing, exceptions, and error responses.
- Express multi-branch conditions cleanly using decision tables, examples, and state diagrams.
- Tie business rules to endpoints, auth, idempotency, concurrency, and operation lifecycles.
- Structure documentation so it translates into contract/behavior tests and remains versioned.
- Avoid ambiguous documentation that causes clients to mis-retry, miscalculate totals, or assume permissions.

## 1. Schemas Describe Shape; Contracts Also Describe Behavior

Consider two structurally valid requests:

```json
{
  "currency": "VND",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ]
}
```

```json
{
  "currency": "VND",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ]
}
```

In terms of sent payload, these two JSON bodies are identical. Yet at the first timestamp, inventory held 10 units; at the second timestamp, inventory was empty. Responses differ because **system state changed**, not because JSON changed.

An API contract therefore spans at least three layers:

| Layer | Core contents | How to document |
|---|---|---|
| **Structure** | Types, required fields, lengths, formats, enums, nesting | JSON Schema inside OpenAPI |
| **Business semantics** | Who can do what, when, under what conditions, calculations, invalid reactions | Rule specs, decision tables, state machines, examples |
| **Interaction behavior** | Endpoints, HTTP statuses, headers, retries, idempotency, concurrency, errors | OpenAPI operations, response contracts, interaction rules and flows |

One layer cannot substitute for another. **A schema-valid request is not guaranteed to be permitted**, and great prose never replaces runtime input validation.

## 2. What Can JSON Schema Actually Express?

Avoid the misconception that "schemas only check types." **JSON Schema expresses a rich set of structural constraints**, especially in OpenAPI 3.1 built on JSON Schema 2020-12.

| Condition category | Example | Standard schema capability |
|---|---|---|
| Data types | `quantity` is integer | `type` |
| Value bounds | `quantity` between 1 and 20 | `minimum`, `maximum` |
| String length & patterns | `clientOrderRef` max length 64 | `minLength`, `maxLength`, `pattern` |
| Allowed values | `currency` is `VND` | `enum`, `const` |
| Required fields | `items` must be present | `required` |
| Array size | 1–50 order lines | `minItems`, `maxItems` |
| **Whole-element** uniqueness | No two identical objects in array | `uniqueItems` |
| Intra-object conditional rules | Delivery requires shipping address | `if` / `then` / `else` |
| Field presence dependencies | Presence of A requires B | `dependentRequired` |
| Alternative structures | Body matches one of several shapes | `oneOf`, `anyOf`, `not` |
| Combined structural constraints | Sub-branches share constraints | `allOf`, `dependentSchemas` |
| Date/time formats | `date-time` string format | `format`, **depends on validation mode/tooling** |

Notably, **`format` is not always enforced as an assertion by runtime validators**: depending on dialect, config, and implementation, it may act primarily as an annotation. Never assume writing `format: date-time` in OpenAPI guarantees the backend rejects malformed timestamps.

### 2.1. Example: Schema Expressing a Conditional Rule

An order request includes `fulfillmentMethod` and a shipping address. Using `if/then` is completely valid:

```yaml
type: object
required:
  - fulfillmentMethod
  - items
properties:
  fulfillmentMethod:
    type: string
    enum: [delivery, pickup]
  shippingAddress:
    $ref: '#/components/schemas/ShippingAddress'
  items:
    type: array
    minItems: 1
    items:
      $ref: '#/components/schemas/OrderItem'
allOf:
  - if:
      properties:
        fulfillmentMethod:
          const: delivery
      required:
        - fulfillmentMethod
    then:
      required:
        - shippingAddress
```

This schema expresses: **when `fulfillmentMethod=delivery`, `shippingAddress` must appear**. There is no need to pull purely structural rules out of the schema just because they depend on another field.

However, the schema **does not check** whether the address lies in an active delivery zone today, whether the caller is authorized to order for this tenant, or how shipping fees calculate against current rate tables.

### 2.2. Notable Limitations

With standard JSON Schema, several conditions are hard or impossible to express portably:

- **External state:** whether an account is active, current stock levels, or remaining coupon uses.
- **Dynamic cross-field comparisons:** e.g., `endAt` must exceed `startAt` for arbitrary timestamps; standard keywords lack general field-value comparison operators.
- **Cross-element aggregations:** total `quantity` across all items must not exceed 30, even when each line is valid.
- **Sub-property uniqueness:** every `sku` must be unique even when quantities differ; `uniqueItems` compares **entire elements**, not a `sku` key.
- **Cross-request interactions:** an order can be confirmed only once; a promo code has a global cap of N redemptions.
- **Caller permissions:** only tenant admins may cancel orders.
- **Time- and transaction-bound rules:** coupon expires at commit time; payment must be captured before shipping.
- **Side effects and coordination:** atomic inventory reservation, webhook dispatch, rollbacks, or compensation.

You can build **custom keywords**, rule engines, or extensions to enforce extra checks, yet they are **not automatic parts of standard JSON Schema**; third-party tools may ignore or fail to enforce them. Therefore, business-semantic rules must be **published explicitly** regardless of implementation technology.

## 3. Classifying Rules Before Writing Documentation

Systems are easier to maintain when rules are grouped by category, guiding documentation placement, HTTP statuses, and tests.

| Rule category | Question | Example |
|---|---|---|
| **Format/structure** | Does data match expected shape? | Every item has `sku` and `quantity` |
| **Cross-field/intra-request** | Are fields within one request consistent? | `delivery` requires `shippingAddress`; total quantity ≤ 30 |
| **Reference integrity** | Does the ID exist within scope? | `sku` exists in the tenant's catalog |
| **Authorization/business permission** | Is the caller allowed to act? | Only the order owner may request cancellation |
| **Dynamic eligibility** | Are current criteria satisfied? | Coupon applies to these items at the current time |
| **State transition** | Does current state allow this transition? | Only paid orders may ship |
| **Uniqueness/idempotency** | Is the operation duplicated? | Same `clientOrderRef` does not create two orders |
| **Concurrency/consistency** | What happens under simultaneous requests? | Two clients race for the last item in stock |
| **Calculation** | How are totals, taxes, and fees computed? | Rounding to currency minor units |
| **Temporal** | When is the rule active? | Coupon expires at 23:59:59 store time |
| **External dependency** | Does outcome depend on another system? | Payment provider returns pending status |
| **Operational limits** | What usage caps and timeouts apply? | Per-tenant quotas, batch sizes |
| **Privacy/data lifecycle** | When is data stored, masked, or exposed? | Mask email when caller permissions change |

One rule can span multiple categories. For example, "a promo code is limited to 100 total uses" is both an eligibility condition and requires an **atomic counter/transaction** when two requests race for the last redemption.

## 4. Running Case Study: Order Creation API

Suppose the system exposes:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: "checkout-2026-ord-801"
Content-Type: application/json

{
  "clientOrderRef": "client-801",
  "currency": "VND",
  "fulfillmentMethod": "delivery",
  "shippingAddress": {
    "country": "VN",
    "provinceCode": "HCM",
    "line1": "12 Sample Street"
  },
  "items": [
    {"sku": "SKU-001", "quantity": 2},
    {"sku": "SKU-002", "quantity": 1}
  ],
  "couponCode": "WELCOME"
}
```

Examples here use the `example.test` domain and synthetic IDs, not live transactions. The server calculates totals from its authoritative price catalog, checks tenant permissions, and reserves stock before confirming order acceptance.

### 4.1. What Belongs to Schema vs Business Rules?

| Condition | Solvable by schema? | Needs extra docs/logic? |
|---|---|---|
| `currency` is `VND` | Yes: enum | Explain currency units and behavior on currency changes |
| `items` has 1 to 50 elements | Yes: `minItems/maxItems` | Needed if batches have distinct side-effect limits |
| Per-line `quantity` from 1 to 20 | Yes | No, if purely a static bound |
| `delivery` requires `shippingAddress` | Yes: `if/then` | Yes, to define supported delivery zones |
| Two lines share `sku` with different quantities | `uniqueItems` is insufficient | Yes: disallow duplicate SKUs by business key |
| Sum of `quantity` across lines ≤ 30 | Not expressible with common standard keywords | Yes: calculation rule and error |
| Inventory sufficient at commit | No | Yes: authoritative source and atomicity |
| Coupon valid and within quota | No | Yes: timezone, quota, stacking priority |
| How long quoted prices remain valid | No | Yes: snapshot/price version and stale-quote handling |
| Tenant permitted to place orders | Not by schema alone | Yes: authorization and visibility |
| One intent never creates two orders on retry | No | Yes: idempotency key and dedup |
| Order status when payment is uncertain | No | Yes: workflow, `202`/`200`/status endpoint |

The goal is not turning every constraint into prose. **Keep stable structural rules in schemas; define dynamic conditions and behaviors as explicit rules with examples and dedicated tests.**

## 5. Using OpenAPI for Schemas and Linking to Business Rules

The OpenAPI 3.1 snippet below is an **illustrative abbreviated contract**; dynamic rules are referenced in `description` and supplemental docs rather than expecting OpenAPI to enforce them.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order and request inventory reservation
      description: |
        Applicable business rules:
        - BR-ORDER-001: valid active account/tenant.
        - BR-ORDER-002: maximum total quantity 30.
        - BR-ORDER-003: each SKU appears at most once.
        - BR-ORDER-004: inventory is reserved atomically.
        - BR-ORDER-005: coupon must be valid at confirmation.
        - BR-ORDER-006: prices are locked from authoritative source.
        - BR-ORDER-007: retries for the same intent do not create duplicate orders.
        See detailed business rules documentation for evaluation timing,
        exceptions, error codes, and client recovery steps.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created and inventory reserved
        '400':
          description: Payload fails contract validation
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '409':
          description: State/resource conflict
        '422':
          description: Syntactically valid request violating business rules
        '429':
          description: Rate limit exceeded
        '503':
          description: Temporarily unable to accept safely
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [clientOrderRef, currency, fulfillmentMethod, items]
      properties:
        clientOrderRef:
          type: string
          minLength: 1
          maxLength: 64
        currency:
          type: string
          enum: [VND]
        fulfillmentMethod:
          type: string
          enum: [delivery, pickup]
        shippingAddress:
          $ref: '#/components/schemas/ShippingAddress'
        items:
          type: array
          minItems: 1
          maxItems: 50
          items:
            $ref: '#/components/schemas/OrderItem'
        couponCode:
          type: string
          minLength: 1
          maxLength: 40
      allOf:
        - if:
            properties:
              fulfillmentMethod:
                const: delivery
            required: [fulfillmentMethod]
          then:
            required: [shippingAddress]
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 20
    ShippingAddress:
      type: object
      additionalProperties: false
      required: [country, provinceCode, line1]
      properties:
        country:
          type: string
          enum: [VN]
        provinceCode:
          type: string
          minLength: 1
        line1:
          type: string
          minLength: 1
```

Production specs must still add full response bodies/schemas, Problem Details, `Location`/identifiers, idempotency guarantees, exact security schemes/scopes, and examples. Here the focus is **linking rule IDs to operations**.

### 5.1. Schemas Do Not Replace Rule Engines

The backend must enforce business rules even if a client or SDK already validated the schema. Clients can bypass SDKs and call the API directly, and a valid schema cannot guarantee database state remains unchanged between check time and commit time.

Never write "Rule BR-ORDER-004 is enforced by JSON Schema" when inventory checking actually happens in another service.

## 6. Building a Rule Catalog with Stable IDs

Instead of scattering vague sentences like "the order must be valid" across pages, maintain a **rule catalog** with identifiers that APIs, tests, error codes, and docs can reference.

| ID | Summary rule | Source of truth | Evaluation time | Typical rejection |
|---|---|---|---|---|
| `BR-ORDER-001` | Caller belongs to active tenant with create permission | Identity/tenant policy | Before business processing | `403` or `404` per visibility |
| `BR-ORDER-002` | Sum of line quantities ≤ 30 | Validated payload | On request intake | `422 TOTAL_QUANTITY_EXCEEDED` |
| `BR-ORDER-003` | No two items share the same SKU | Normalized payload | On request intake | `422 DUPLICATE_SKU` |
| `BR-ORDER-004` | Each SKU has enough available stock to reserve | Inventory ledger/reservation | Atomic reservation step | `409 INSUFFICIENT_STOCK` |
| `BR-ORDER-005` | Coupon active, eligible, and within quota | Promotion service & usage ledger | At order confirmation | `422 COUPON_NOT_APPLICABLE` or conflict per reason |
| `BR-ORDER-006` | Totals computed from trusted prices and policies | Price catalog/quote version | At price lock | `409 PRICE_QUOTE_STALE` when quote expired |
| `BR-ORDER-007` | Same idempotency key/intent never creates two orders | Idempotency store + business ref | Claim before side effects; check on retry | Replay, `409` in-progress, mismatch per contract |
| `BR-ORDER-008` | Only valid state transitions allowed | Order state machine | Before transition and at commit | `409 INVALID_ORDER_STATE` |
| `BR-ORDER-009` | Delivery only to supported regions | Shipping policy | At order confirmation | `422 DELIVERY_REGION_UNSUPPORTED` |
| `BR-ORDER-010` | Never send notifications before order commits | Order transaction/outbox | Post business commit | Internal invariant; no HTTP error by itself |

**BR IDs stay stable**, while HTTP statuses and error codes are documented explicitly. The rule catalog should never become a place to alter behavior arbitrarily without version management.

Rule IDs can cross-link OpenAPI descriptions, business docs, tests, and authorized logs. If a rule changes meaning substantially, evaluate whether a **rule version** or a new rule ID is needed to avoid breaking clients.

## 7. Template for Documenting a Complete Business Rule

A useful rule says far more than "promo code must be valid." Include these fields:

| Field | Content |
|---|---|
| **Rule ID / name** | Stable identifier, e.g., `BR-ORDER-005` |
| **Purpose** | Why the rule exists |
| **Scope** | Applicable operations, entities, tenants, actors |
| **Trigger** | Which action causes evaluation |
| **Inputs** | Request fields and external data used |
| **Source of truth** | Authoritative system for each input |
| **Preconditions** | Conditions required before evaluating |
| **Decision/logic** | Rule stated with precision |
| **Evaluation time** | Timestamp/point used for the decision |
| **Atomicity/concurrency** | How quota/stock races are resolved |
| **Exceptions** | Exclusions, precedence, exception policies |
| **Success effect** | System state changes when accepted |
| **Failure contract** | HTTP status, `type`/`code`, expected client response |
| **Examples/boundaries** | Passing, failing, and threshold cases |
| **Owner/version** | Responsible team and effective version |
| **Test mapping** | Test IDs proving enforcement |

Simple rules do not need lengthy write-ups; for rules touching money, permissions, inventory, or cross-system integration, these fields expose hidden assumptions before they cause bugs.

### 7.1. Example Rule Card: BR-ORDER-005 (Coupon Validation)

**Illustrative normative specification:**

> When an order is finalized, a coupon applies only if the code exists within the order's tenant, is active, the finalization instant falls within its validity window, order items meet eligibility rules, and redemption count has not hit its cap. Holding a coupon redemption must be arbitrated atomically alongside persisting the order confirmation. Clients must never compute the final payable total by subtracting percentages locally; the server returns the finalized total.

Additional clarifications needed:

- **Sources:** Promotion service owns policy; usage ledger tracks quota.
- **Evaluation instant:** evaluated at transaction/business commit time on the server, not the client device clock.
- **Timezone:** validity dates use store timezone or UTC? If local time applies, specify conversion and DST handling.
- **Boundaries:** `validFrom <= evaluatedAt < validUntil` in this example; the upper bound is **exclusive**.
- **Eligibility:** applies to all items or specific SKUs/categories? Does shipping count toward minimum spend?
- **Stacking:** can two coupons or loyalty points be combined?
- **Concurrency:** if one redemption remains and two requests arrive simultaneously, only one secures the quota.
- **Failure outcome:** if invalid, return an error so the client can prompt the user—**do not silently price the order at full price** if the contract requires user confirmation of totals.
- **Security:** never leak remaining global quota, user lists, or secret promo rules in public errors.
- **Owner:** pricing/promotion team; tested by rule ID and boundary timestamps.

Thus a schema line saying "`couponCode` is a string" is merely the starting point.

## 8. Decision Tables: Eliminating Ambiguity Across Conditions

When multiple conditions interact, long prose invites the question "which rule takes precedence?" Decision tables make every branch explicit.

Coupon example:

| Coupon exists? | Active? | Within validity window? | Items eligible? | Quota remaining? | Outcome |
|---|---|---|---|---|---|
| No | — | — | — | — | `COUPON_NOT_FOUND` or masked message per policy |
| Yes | No | — | — | — | `COUPON_NOT_APPLICABLE` |
| Yes | Yes | No | — | — | `COUPON_EXPIRED` |
| Yes | Yes | Yes | No | — | `COUPON_NOT_ELIGIBLE` |
| Yes | Yes | Yes | Yes | No | `COUPON_LIMIT_REACHED` |
| Yes | Yes | Yes | Yes | Yes | Apply coupon once quota hold succeeds |

A dash ("—") means the condition does not affect **that illustrative branch's decision**, not that the input field may be omitted.

### 8.1. Decision Tables Do Not Automatically Justify Error Precedence

If a coupon is both expired and out of quota, the table above evaluates **expired** first. That is a contract decision to publish if clients branch on error codes. Another API might intentionally return a generic `COUPON_NOT_APPLICABLE` to avoid leaking promo state.

Separate two concerns:

1. **Business decision:** should the order accept this coupon?
2. **External signal:** what details are exposed to the client, and in what precedence?

Do not let accidental `if`-statement order in code dictate public error semantics. For sensitive policies, a generic public error code may be safer, while internal docs and tests record exact reasons.

### 8.2. Boundary Cases Must Be Explicit

If a coupon expires at `2026-11-30T00:00:00+07:00`, saying "valid through November 29" is ambiguous for clients in other time zones.

State time comparisons in terms of instants, authoritative timezone, and inequality operators:

```text
validFrom <= serverDecisionInstant < validUntil
```

If grace periods, store-local timezones, or order-placement vs commit timestamps apply, model them explicitly rather than letting clients guess.

## 9. Defining States and Transitions Instead of Vague Prose

A schema can enumerate `status`:

```yaml
status:
  type: string
  enum: [reserved, payment_pending, paid, shipping, cancelled]
```

Yet an enum tells nothing about **which state can transition to which**, nor the preconditions and side effects of each step.

Illustrative state machine:

```mermaid
stateDiagram-v2
  [*] --> Reserved: create order, hold inventory
  Reserved --> PaymentPending: submit payment request
  PaymentPending --> Paid: provider confirms outcome
  Reserved --> Cancelled: cancel per policy
  PaymentPending --> Cancelled: only after confirming no capture or compensating
  Paid --> Shipping: order cleared for dispatch
  Paid --> Cancelled: after verified refund/restock workflow
```

This diagram is a **simplified model**; real systems may need `cancel_pending`, partial refunds, fraud review, or unknown outcomes.

### 9.1. Document Preconditions and Side Effects Alongside Transitions

| Transition | Preconditions | Action/side effect | Error when invalid |
|---|---|---|---|
| `Reserved → PaymentPending` | Order not cancelled | Write payment operation/outbox | `409 INVALID_ORDER_STATE` |
| `PaymentPending → Paid` | Authoritative payment confirmation, matching amount/currency | Post ledger / mark paid exactly once | Keep UNKNOWN / reconcile if unclear |
| `Paid → Shipping` | Delivery allowed, stock held, fraud checks passed | Emit fulfillment command with stable ID | `409 NOT_READY_TO_SHIP` |
| `Reserved → Cancelled` | No charge exists or cancellation allowed | Release reservation | `409 CANNOT_CANCEL` on conflict |
| `Paid → Cancelled` | Verified refund flow available | Refund/compensation with audit trail | Never treat refund timeout as refund success |

**A transition is a business contract** spanning permissions, preconditions, outcomes, errors, and recovery. The `status` field reflects that contract—it is not the contract itself.

## 10. Rules Depending on Time, Dynamic Data, and External Sources

Unlike a fixed `maxLength: 64`, an "in stock" rule changes every second. Docs must tell clients **when an observation remains trustworthy**.

Examples:

| Rule | Dynamic source | Confirmation point | What must not be promised |
|---|---|---|---|
| Stock sufficient | Reservation ledger | At atomic inventory hold | Prior `GET` stock guarantees `POST` succeeds |
| Quoted price valid | Price catalog/quote snapshot | At quote/order lock | UI prices stay locked forever |
| Coupon has quota | Promotion usage ledger | At atomic quota claim | Checking a coupon earlier guarantees application |
| Order creation permission | IAM/tenant policy | When server processes request | Valid token grants access to every order |
| Address deliverable | Shipping coverage policy | At order confirmation | Valid province code guarantees shippability |
| Payment completed | Provider/ledger | When provider confirms | Client timeout means no charge occurred |

### 10.1. Avoid the "Check First, Use Later" Trap

An API may expose:

```http
GET /v1/products/SKU-001/availability HTTP/1.1
```

and return `available: true`. Between that `GET` and the subsequent `POST`, someone else may buy the last unit. **`GET` availability reflects state at observation time**, not a hold.

To provide guarantees, expose an explicit **reservation** operation with an expiry, reservation ID, and usage rules—or validate and hold stock atomically during order creation.

Documentation should state clearly:

> Inventory returned by GET is informational only. Only a successful order-creation response carrying a reservation reference confirms inventory has been held under current policy.

This prevents clients from making promises to end users that the API never guaranteed.

### 10.2. Pricing and Rounding Must Be Contractual

For money, document:

- `amountMinor` scaling per currency, with explicit rules for zero-decimal or three-decimal currencies.
- Whether prices are tax/fee inclusive or exclusive.
- Order of applying coupons, taxes, and shipping fees.
- Rounding rules and at which step rounding occurs.
- Whether prices lock via `quoteId`/`quoteVersion` or recalculate at commit.
- When prices change after user confirmation, what error the server returns and what the client does next.

Never write simply "server calculates total" and leave client and server implementing divergent math.

## 11. Access Rules Differ from Schema Validation

A structurally valid request can still be unauthorized:

```http
POST /v1/tenants/tenant-B/orders HTTP/1.1
Authorization: Bearer <token-of-tenant-A>
Content-Type: application/json

{"currency":"VND","items":[{"sku":"SKU-001","quantity":1}]}
```

If the token cannot operate on Tenant B, the server rejects it per access and visibility policy. Matching the JSON schema does not grant permission.

An access-rule doc should clarify:

| Permission dimension | Question |
|---|---|
| Identity | Is caller a user, application, or service account? |
| Tenant scope | Which tenant owns the resource? Where is the trusted tenant source? |
| Operation permission | May caller create/cancel/refund orders? |
| Object-level permission | Does caller have rights to **this specific order**? |
| Field-level permission | May caller view/edit each field? |
| Time/context | Do permissions depend on state, environment, or expiry? |
| Error visibility | Return `403` or `404` to avoid leaking resource existence? |

Do not repeat all of this inside every field's `description`; keep a shared **Authorization and Access Rules** section and link to it from operations.

**Never disclose internal authorization logic that helps attackers bypass controls.** Public contracts must clarify permitted scopes, roles, and error handling without revealing sensitive fraud-detection heuristics.

## 12. Turning Rules into Actionable HTTP Error Contracts

A response saying "business rule failed" does not tell the client whether to fix input, reload state, or wait and retry. Document **HTTP status**, **machine-readable error code**, and **next client action**.

| Case | Typical HTTP consideration | Domain error code | Client action |
|---|---|---|---|
| Unparseable JSON or malformed structure | `400 Bad Request` | `INVALID_REQUEST` | Fix request syntax |
| Valid structure, total quantity > 30 | `422 Unprocessable Content` | `TOTAL_QUANTITY_EXCEEDED` | Reduce quantities, resubmit valid intent |
| Duplicate SKU in body | `422` | `DUPLICATE_SKU` | Merge or fix line items |
| Ineligible coupon | `422` or contract-chosen code | `COUPON_NOT_APPLICABLE` | Prompt user to adjust |
| Stock changed | `409 Conflict` | `INSUFFICIENT_STOCK` | Re-read availability, adjust order |
| Stale quote/version | `409` or `412` with HTTP preconditions | `PRICE_QUOTE_STALE` | Fetch fresh quote, re-confirm |
| Unauthorized on tenant/order | `403` or `404` per visibility | `ACCESS_DENIED` | Do not retry same request |
| Idempotency key currently processing | `409` per contract | `IDEMPOTENCY_IN_PROGRESS` | Keep same key, wait/poll |
| Idempotency key bound to different payload | `422` or `409` per contract | `IDEMPOTENCY_KEY_MISMATCH` | Stop retrying; mint new key only if truly new intent |
| Overload or quota | `429`/`503` as appropriate | `RATE_LIMITED` / `TEMPORARILY_UNAVAILABLE` | Backoff/deadline per guide |
| External system outcome uncertain | `202`/status endpoint or documented error | `OUTCOME_UNKNOWN` | Lookup/reconcile; never duplicate operations |

These codes are **illustrative choices**, not a universal mandate forcing one status for all business rules. What must hold is **consistent mapping for identical situations**, HTTP-appropriate semantics, and clear signals guiding safe client recovery.

### 12.1. Using Structured Problem Details

RFC 9457 defines `application/problem+json` for HTTP API errors. Example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "One or more items do not have sufficient quantity available when placing the order.",
  "code": "INSUFFICIENT_STOCK",
  "ruleId": "BR-ORDER-004",
  "instance": "/v1/operations/op_123"
}
```

Here:

- `type` identifies the problem category; example URLs are not live endpoints.
- `title` summarizes; `detail` aids human reading and is not a machine protocol for client branching.
- `status` echoes the HTTP status per Problem Details.
- `code` and `ruleId` are **API-defined extension members**, not required by the RFC.
- `instance` points to the error occurrence/operation and grants no resource permissions by itself.

Clients should branch on contracted `type`/`code` fields, **never by parsing `detail` prose**. Public errors must never leak exact internal stock counts, tenant lists, fraud signals, or sensitive internals.

### 12.2. Defining Errors When Multiple Rules Fail Together

If a request both exceeds total quantity and contains duplicate SKUs, which error should the server return?

Publish one explicit strategy:

1. **First-error:** return the highest-priority failure under a deliberate evaluation order.
2. **Multiple violations:** return all independent validation/business failures inside a structured extension array.
3. **Security-first:** check authorization first and avoid revealing validation details for resources the caller cannot access.

When returning multiple violations, define an explicit error-extension schema and avoid contradictory reports—for instance, evaluate coupons and inventory only after structural validation passes.

```json
{
  "type": "https://api.example.test/problems/business-rule-violation",
  "title": "Order request failed validation rules",
  "status": 422,
  "code": "BUSINESS_RULE_VIOLATION",
  "violations": [
    {
      "ruleId": "BR-ORDER-002",
      "code": "TOTAL_QUANTITY_EXCEEDED",
      "pointer": "/items"
    },
    {
      "ruleId": "BR-ORDER-003",
      "code": "DUPLICATE_SKU",
      "pointer": "/items"
    }
  ]
}
```

`violations`/`pointer` are custom API extensions here. If using JSON Pointers, specify the syntax clearly; remember not every business violation maps neatly to a single JSON field.

## 13. Business Rules and Retry Behavior

Business-rule failures are rarely fixed by resending the exact same request repeatedly.

| Error type | Auto-retry? | Why |
|---|---|---|
| `DUPLICATE_SKU` | No | Unchanged payload remains invalid |
| `COUPON_NOT_APPLICABLE` | Usually no | Must change intent or confirm policy |
| `INSUFFICIENT_STOCK` | No unbounded retries | User may need to choose a lower quantity |
| `PRICE_QUOTE_STALE` | Never silently accept new price | Must fetch new quote and confirm |
| `IDEMPOTENCY_IN_PROGRESS` | Wait/poll with same key | Intent is actively processing |
| `429` / `503` | Within policy and safety semantics | Requires backoff and retry budget |
| Timeout after `POST` order creation | Outcome uncertain | Use idempotency/status lookup; never mint new key |

Documentation saying "Retry on 409" without distinguishing `INSUFFICIENT_STOCK`, `PRICE_QUOTE_STALE`, and `IDEMPOTENCY_IN_PROGRESS` leads clients into dangerous retries.

**Error rules must give concrete guidance**, such as: "keep the same key," "fetch fresh price and re-confirm," "fix payload," "do not auto-retry," or "poll status endpoint."

## 14. Documenting Invariants, Atomicity, and Concurrency Control

Saying "do not oversell stock" is insufficient when two buyers check out concurrently.

```text
Inventory SKU-001 = 1

Request A: reads stock = 1 → valid
Request B: reads stock = 1 → valid
Request A: creates reservation 1
Request B: creates reservation 1
→ Without atomic arbitration, 2 units were reserved from stock of 1
```

Rule **BR-ORDER-004** must state the invariant:

> Total active reserved quantity plus dispatched quantity must never exceed available inventory at the business arbitration point. Checking and persisting reservations for a SKU must execute under concurrency control ensuring no two independent requests consume the same final unit.

This specifies the **observable guarantee**; public docs need not expose exact DB locks or internal algorithms, yet must define the response given to the losing request (e.g., `409 INSUFFICIENT_STOCK`) and what clients can rely on after `201`.

### 14.1. Define Exactly When Success Is Committed

If `POST /v1/orders` returns `201 Created` with `status: reserved`, clarify:

- Is the order record durably committed?
- Is the inventory reservation durable, and when does it expire?
- Is the price locked or recalculated before payment?
- Can unpaid orders enter fulfillment?
- What happens if a payment callback arrives late?

If the endpoint merely **accepts a request for later processing**, returning `202 Accepted` with a status endpoint is a different pattern. **Never confuse `202` with completed side effects.**

### 14.2. Preconditions and Versioning

If an operation succeeds only while the order is at version 7, use `ETag`/`If-Match` or a version field with clear semantics. `412 Precondition Failed` signals an unmet HTTP precondition; `409` signals a business state conflict.

Never vaguely advise "resend if version is stale" without specifying whether the client must re-read data and resolve conflicts first.

## 15. Idempotency Is a Cross-Request Business Rule

A single request schema cannot verify whether **an identical request was already processed previously**. Idempotency contracts should specify:

| Property | What must be clear |
|---|---|
| Header/format | `Idempotency-Key`, length and syntax limits |
| Scope | Tenant, client application, operation |
| What defines an intent | Same order, locked quote, same item set |
| Request fingerprint | Which business fields must match |
| In-progress | Wait, `409`, or `202`/polling |
| Completed replay | How stored result/ID is returned |
| Payload mismatch | HTTP status and error code |
| TTL/retention | How long keys are remembered; risks after TTL |
| Recovery | Timeout after commit or unknown downstream outcome |

For example, two requests sharing a key with different quantities must not count as "the same intent" merely because `clientOrderRef` matches. When retrying after a timeout, **keep the same key and payload** per contract; changing the key risks creating duplicate orders.

Internal storage details may evolve, while client-observable behavior must remain stable.

## 16. Distinguishing Human Descriptions from Executable Enforcement

Different tools serve different roles for business rules:

| Medium | Strengths | Limitations |
|---|---|---|
| OpenAPI / JSON Schema | Data contracts, machine-readable specs, SDK generation | Does not replace stateful business logic |
| Structured Markdown / descriptions | Semantics, exceptions, examples, ownership | Not directly executed at runtime |
| Decision tables | Multi-condition combinations, precedence | Requires complete inputs and outcomes |
| State machines / Mermaid | States and transitions | Needs guards, side effects, and race notes |
| Gherkin / BDD | Scenarios directly linkable to tests | Does not prove full coverage |
| Policy / rule engine | Executes dynamic versioned rules | Needs DSL governance, testing, audit, security |
| DMN / decision model | Structured decision tables | Needs tooling/runtime and shared semantics |
| Contract tests | Evidence backend honors documented rules/examples | Does not replace concurrency/fault testing |

### 16.1. Vendor Extensions in OpenAPI

OpenAPI supports **specification extensions** prefixed with `x-`. Teams might include:

```yaml
x-business-rules:
  - id: BR-ORDER-004
    documentation: https://docs.example.test/rules/BR-ORDER-004
    errorCode: INSUFFICIENT_STOCK
  - id: BR-ORDER-005
    documentation: https://docs.example.test/rules/BR-ORDER-005
    errorCode: COUPON_NOT_APPLICABLE
```

These are **custom extensions**, not OAS standards every tool understands. Without linters, tests, or runtime tooling reading them, they remain purely descriptive metadata.

Never add a custom keyword assuming independent validators, SDK generators, or partners will automatically enforce the rule.

### 16.2. Rules Need a Single Source of Truth for Meaning

If the wiki says "coupon valid through 23:59," OpenAPI says `validUntil` inclusive, and code executes `evaluatedAt < validUntil`, three sources disagree.

A governed contract source defines:

- **Rule owner** accountable for semantics.
- Normative definition and version.
- OpenAPI snippets and public docs linked by the same ID.
- Test cases checking identical thresholds and boundaries.
- Review workflow for rule edits.
- Documentation release synchronized with API releases.

Everything need not be "generated from a single YAML file"; the goal is **eliminating conflicting sources of truth**.

## 17. Business-Rule Docs Must Anticipate the Client's Perspective

An integrating partner typically asks:

1. **What fields must I send?** — schema, requiredness, patterns, media types.
2. **Am I authorized to do this?** — auth, scopes, tenant, object/field permissions.
3. **What data drives the server's decision?** — stock, price, coupon, state.
4. **When is the decision locked in?** — on intake, at commit, on provider confirmation.
5. **Can things change between GET and POST?** — dynamism and consistency.
6. **What do I do on failure?** — fix data, refresh quote, poll, retry, or stop.
7. **What if the response is lost?** — idempotency key, operation ID, status lookup.
8. **How sure am I the operation succeeded?** — `201`, `202`, terminal states, side effects.
9. **What stays stable across versions?** — statuses, rule IDs, aliases, deprecations.

Documentation saying only "requests must satisfy current business policies" answers almost none of these.

### 17.1. Publish the Observable Contract Without Exposing Secret Algorithms

For fraud/risk rules, never publish scoring formulas or internal thresholds. Document safely instead:

> Requests may be rejected if the account is ineligible under risk policy. The API returns `ORDER_REVIEW_REQUIRED` or `ORDER_REJECTED` accordingly; clients must not retry by altering identity fields to bypass controls. Status lookup or authorized verification workflows are provided where permitted.

Contracts still disclose **observable behavior and valid recovery paths** while protecting security algorithms.

## 18. Documentation Lifecycle: Author Alongside the API, Not Post-Deploy

A sound design lifecycle:

```mermaid
flowchart TD
  A["Define use cases, actors, states, and invariants"] --> B["Classify: schema vs business rules"]
  B --> C["Write JSON Schema/OpenAPI and rule IDs"]
  C --> D["Decision tables, state machines, HTTP/error contracts"]
  D --> E["Positive/negative/boundary examples"]
  E --> F["Generate SDKs, run parsers and contract tests"]
  F --> G["Product + domain + security + ops review"]
  G --> H["Deploy with canary/monitoring"]
  H --> I["Reconcile live behavior and docs post-release"]
```

### 18.1. Cross-Functional Review

| Role | What to confirm |
|---|---|
| Product/domain owner | Accurate rule intent, exceptions, boundaries |
| API designer | HTTP methods/statuses/headers, schemas, compatibility |
| Backend engineer | Feasibility, transactions, sources of truth, concurrency |
| Security/Privacy | Permissions, tenant isolation, sensitive data, error exposure |
| QA/test engineer | Decision tables, boundaries, races, failure scenarios |
| SRE/Operations | Timeouts, idempotency, logging, metrics, recovery |
| Client/SDK maintainer | Parsing, retries, sample code, migration paths |
| Partner representative | Docs clear enough to integrate without guessing |

Documentation that was accurate at sign-off yet un-updated when policy changes is still a contract defect.

## 19. Changing Business Rules: Config Data vs Breaking Changes

Some business rules change frequently:

- Maximum order limits.
- Supported delivery regions.
- Discount policies.
- Shippable statuses.
- Account verification rules.

Not every configuration change breaks schemas, yet it can be **behaviorally breaking**.

For example, the API used to allow total `quantity <= 30`, then tightens to `<= 10`. Schemas still specify per-line `maximum: 20` and `maxItems: 50`; clients still send valid JSON, yet previously accepted requests now fail. That is a **semantic compatibility concern**.

### 19.1. Impact Classification

| Change | Schema diff | Business/SDK impact |
|---|---|---|
| Lower total quantity cap 30 → 10 | Possibly unchanged | Legacy clients' valid requests start failing |
| Add new delivery region | Possibly unchanged | Typically widens eligibility |
| Remove delivery region | Possibly unchanged | Existing customers/orders impacted |
| Change tax calculation | Possibly unchanged | Totals/billing semantics shift |
| Add `risk_review` order status | May alter enum | Legacy SDKs may fail parsing or handling |
| Switch `409` to `422` for same rule | Changes response docs | Client retry/error logic may diverge |
| Change coupon timezone | Schema unchanged | Edge behaviors change |
| Change reservation TTL | Possibly unchanged | Retries, payment flows, and UX impacted |

Version reviews must inspect **behavioral rules and deployed clients**, not merely whether JSON fields are additive.

### 19.2. Grandfathering and Rule Versioning

When a new policy rolls out, decide whether previously created operations follow the old rule.

Example:

```text
Policy v1: lock price quote for 30 minutes.
Policy v2: lock price quote for 10 minutes.

Order quote Q1 created while v1 was active.
Client confirms Q1 after 12 minutes, once v2 is active.
```

You cannot just "read the latest config" if the contract promised Q1 30 minutes. Options include:

- **Grandfather** quotes created before the cutoff under v1.
- Apply v2 to all unfinalized orders while publishing notices and handling customer expectations.
- Persist `policyVersion`/`quoteExpiresAt` on the record for deterministic evaluation.
- Require clients to fetch a new quote when impactful rules change.

**Rule versions** can be internal metadata or public fields if clients inspect them. Metadata alone creates no consistency; supporting data and execution logic are still required.

## 20. Integration Examples: From Schema-Valid Request to Business Response

Consider three cases.

### 20.1. Case A — Invalid Shape

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "checkout-case-a"

{
  "clientOrderRef": "client-801",
  "currency": "VND",
  "fulfillmentMethod": "delivery",
  "items": [{"sku": "SKU-001", "quantity": 0}]
}
```

Structural violations: `shippingAddress` missing for `delivery`, and `quantity=0` below `minimum: 1`. The server can return `400` detailing schema violations. There is no need to query inventory or coupons before structural validation and authorization pass.

### 20.2. Case B — Schema-Valid, Violates Dynamic Rule

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "checkout-case-b"

{
  "clientOrderRef": "client-802",
  "currency": "VND",
  "fulfillmentMethod": "pickup",
  "items": [{"sku": "SKU-001", "quantity": 2}]
}
```

Suppose SKU-001 has only 1 reservable unit left. The JSON is **structurally valid**, yet the server responds:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "ruleId": "BR-ORDER-004"
}
```

The client must not retry `quantity=2` endlessly. It can refresh availability and prompt the user to lower the quantity.

### 20.3. Case C — Eligible, Order Confirmed

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "checkout-case-c"

{
  "clientOrderRef": "client-803",
  "currency": "VND",
  "fulfillmentMethod": "pickup",
  "items": [{"sku": "SKU-001", "quantity": 1}]
}
```

Once atomic stock check and hold succeed, the server may return:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_803
Cache-Control: no-store

{
  "id": "ord_803",
  "status": "reserved",
  "currency": "VND",
  "totalMinor": 245000,
  "reservationExpiresAt": "2026-11-27T12:15:00Z"
}
```

The contract must clarify what deadline `reservationExpiresAt` represents: whether the system auto-cancels the reservation afterward, whether late payments can still succeed, and how clients verify state via `GET`. A `date-time` schema field conveys none of that on its own.

### 20.4. Lost Response Does Not Create a New Intent

If Case C committed yet the HTTP response was lost, the client retries **with the same idempotency key and payload** to receive `ord_803` per contract. Never mint a new key solely due to timeout. Complete rule documentation also specifies how to look up orders by `clientOrderRef` or operation ID when needed.

## 21. Turning Business Rules into Test Scenarios

Every rule ID should have passing, failing, and boundary tests. Example using Given–When–Then:

```gherkin
Feature: BR-ORDER-004 - Reserve inventory on order creation

  Scenario: Sufficient inventory
    Given tenant A is permitted to place orders
    And SKU-001 has 2 reservable units
    When client creates an order for 2 units of SKU-001
    Then API returns 201
    And exactly one reservation of quantity 2 is committed

  Scenario: Insufficient inventory
    Given SKU-001 has 1 reservable unit
    When client creates an order for 2 units of SKU-001
    Then API returns 409 with code INSUFFICIENT_STOCK
    And no reservation is committed for this intent
```

### 21.1. Concurrency Tests Cannot Be Skipped

```gherkin
Scenario: Two requests race for the last available unit
  Given SKU-001 has 1 reservable unit
  And two authenticated clients submit distinct order intents
  When both requests attempt to order 1 unit of SKU-001 concurrently
  Then at most one intent reserves inventory successfully
  And total reservations never exceed 1 unit
  And the losing request receives the documented conflict response
```

A sequential unit test ("call A then B") does not prove concurrency control. Run stress, transaction, and chaos tests, and inspect **final persistent state** after races.

### 21.2. Rule IDs Link Docs, Tests, and Logs

An internal trace record might log:

```json
{
  "operation": "createOrder",
  "decision": "rejected",
  "ruleId": "BR-ORDER-004",
  "errorCode": "INSUFFICIENT_STOCK",
  "correlationId": "req_12ac"
}
```

Never log raw `Authorization` headers, payment tokens, or sensitive PII. If a `ruleId` reveals internal fraud heuristics, public logs/responses should emit only a generic code while reserving details for authorized operational telemetry.

## 22. Business Rule Test Matrix

| Test group | Scenario | Expected outcome |
|---|---|---|
| Schema | Missing `items` | Structural error per contract |
| Conditional schema | `delivery` without address | Rejected via `if/then` |
| Duplicate SKU | Two items with same SKU, different quantities | Rejected by `BR-ORDER-003` |
| Total quantity | Valid per-line, sum > 30 | Rejected by `BR-ORDER-002` |
| Boundary | Sum equals 30 | Accepted if other rules pass |
| Coupon before start | `evaluatedAt < validFrom` | Not applied |
| Coupon at `validUntil` | Exclusive upper bound | Not applied |
| Coupon quota | Two requests race for last use | Quota cap never exceeded |
| Stock race | Two orders race for last unit | No over-reservation |
| Reference integrity | SKU outside tenant | Handled per visibility/lookup contract |
| Authorization | Tenant A caller creates for Tenant B | Rejected without leaking info |
| Price changed | Stale quote after price update | Stale quote error / re-confirm |
| Timezone | Coupon across local midnight | Correct instant/timezone evaluation |
| Idempotency | Retry after lost response | Single order, same result ID |
| Payload mismatch | Same key, different quantity | Rejected |
| Order status | Cancel already-shipped order | Follows state machine, no blind rollback |
| Payment unknown | Provider times out after charge | Never blindly double-charge |
| Error precedence | Payload fails both schema and business rules | Consistent validation order |
| Privacy | Public errors omit quota/fraud details | Sensitive details undisclosed |
| Rule version | Quote v1 confirmed after v2 activated | Follows grandfathering policy |
| Legacy clients | Old client encounters new error code | Safe fallback |
| Monitoring | Rule rejections spike post-rollout | Dashboards and alerts trigger |
| Reconciliation | Operation in uncertain state | Status/polling/reconciliation available |
| Documentation drift | Backend rule changes without doc update | Review/CI pipeline catches mismatch |

For dynamic rules, use controlled test clocks and isolated test provisioning rather than depending on "today's date" or shared-environment stock counts. Boundary and race tests yield far higher confidence than happy-path payloads alone.

## 23. Common Documentation Mistakes

**"Schemas cannot express multi-field conditions."** Overstated: JSON Schema supports `if/then/else`, `dependentRequired`, `oneOf`, and more. Distinguish intra-document structural rules from stateful business rules.

**"Adding a `description` is enough."** Vague descriptions omit sources of truth, evaluation times, exceptions, error codes, and retry rules.

**"Passing schema means the request will succeed."** Permissions, stock, coupons, quotes, and concurrency can all reject valid JSON.

**"JSON Schema `uniqueItems` forbids duplicate SKUs."** It compares whole elements, not uniqueness by `sku` when other properties differ.

**"Coupon is valid because GET check coupon returned true."** Quotas and conditions can shift before commit; verify under published guarantees.

**"If two rules fail, returning any error is fine."** Error precedence or multi-violation contracts must be explicit so clients do not depend on accidental code order.

**"A decision table is an executable rule."** Prose tables only describe logic; enforcement requires mappings, runtime code, and tests.

**"Just list a status enum."** Enums reveal nothing about guards, transitions, side effects, or compensation.

**"Document 400 for every error."** Clients cannot tell whether to fix data, re-read state, wait, or stop retrying.

**"Business rules can omit permissions as internal policy."** Authorization is integral to API behavior; document it clearly while protecting sensitive data.

**"Having an Idempotency-Key means success semantics need no explanation."** Keys do not clarify downstream exactly-once bounds or terminal states on their own.

**"Policy changes without schema changes are non-breaking."** Tightening caps, altering prices, or changing time zones can break live clients.

**"Every fraud/risk detail must be published."** Publish observable contracts and valid remediation paths while keeping secret heuristics protected.

**"Schema tests cover all rules."** Concurrency races, time windows, external state, and idempotency demand dedicated tests.

## 24. Exercise: Rewriting Ambiguous Documentation

An order endpoint originally says:

> "Send a valid product list. The system checks inventory, coupon codes, and customer status. If valid, the order is created. Otherwise, an error is returned."

Turn it into an integrable contract by answering:

1. What makes an item valid? Which schema governs `sku`/`quantity`?
2. Are there caps on **total** quantity or duplicate SKUs?
3. Is inventory merely checked or **reserved** at a specific step?
4. In which timezone are coupons valid, can they stack, and how are quotas arbitrated?
5. If an account is restricted, does the client see `403` or a domain error?
6. If a quote expires, does the server silently recalculate at the new price?
7. If two concurrent requests claim the last stock unit, what are the responses and invariants?
8. If POST times out, which identifier lets the client check for the existing result?
9. If payment is asynchronous, how are `201/202` and terminal states defined?
10. When policies change, which rule version applies to previously created orders?

**A complete solution** includes: JSON Schema for structural rules; rule IDs for dynamic rules; sources of truth and evaluation timestamps; a coupon decision table; an order state machine; an error matrix and `application/problem+json` examples; idempotency/timeout policies; and at least one race-condition test.

Internal DB lock or queue names are unnecessary if they are implementation details, yet **observable guarantees that clients rely on must never be omitted**.

## 25. Checklist for Documenting Business Rules Beyond Schemas

- [ ] Clearly separated JSON Schema constraints from dynamic/cross-request rules.
- [ ] Schemas cover types, requiredness, bounds, enums, structure, and conditional fields.
- [ ] Did not assume `format` or custom keywords auto-enforce in every validator.
- [ ] Rules beyond schema have stable IDs, scopes, and owners.
- [ ] Purpose, trigger, inputs, and sources of truth are documented.
- [ ] Evaluation timing, timezone, and inclusive/exclusive bounds are stated where needed.
- [ ] Decision tables clarify overlapping conditions.
- [ ] Clear policy defines precedence for simultaneous violations and safe error disclosure.
- [ ] State machines/transitions and side effects cover multi-step workflows.
- [ ] Atomicity/concurrency guarantees cover quotas, stock, uniqueness, and payments.
- [ ] Idempotency, retries, and unknown outcomes cover side-effecting operations.
- [ ] Auth, tenant, object, and field permissions plus visibility policies are documented.
- [ ] Monetary calculations, precision, rounding, quotes, and server-authoritative totals are defined.
- [ ] Response/error schemas, HTTP statuses, stable error codes, and client actions are specified.
- [ ] Positive, negative, boundary, race, and failure-recovery examples exist.
- [ ] Rule IDs map directly to regression and contract tests.
- [ ] Docs distinguish public guarantees from confidential implementation internals.
- [ ] Compatibility, deprecation, grandfathering, and rule versioning policies exist.
- [ ] OpenAPI, SDK guides, and business docs contain zero contradictions.
- [ ] Change reviews update docs alongside code/policy edits to prevent drift.
- [ ] Public errors and examples omit PII, sensitive quotas, and security heuristics.
- [ ] Metrics/alerts track rule rejections, retries, unknown states, and drift.
- [ ] Tested against real clients, not merely schema validators on static payloads.
- [ ] Every rule answers the core question: "what should the client do next?"

**Conclusion:** Schemas are the essential foundation for describing **payload structure and intra-document conditions**, yet an API contract must also explain **who may act, when, against which state and authoritative data, under what guarantees, with which errors, and how to recover**. Giving business rules clear IDs, scopes, conditions, timing, error codes, examples, and tests aligns backend, SDK, QA, and partners on the exact same behavior—making integrations reliable when systems change or fail.

### References

- **OpenAPI Specification 3.1** — paths, requests/responses, schemas, descriptions, security, and specification extensions: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12** — validation, conditionals `if/then/else`, `dependentRequired`, `uniqueItems`, `format`: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics** — methods, statuses, preconditions, and communication semantics: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs** — structured errors and extension members: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 7396 — JSON Merge Patch** — difference between omitted fields and `null` in partial updates: https://www.rfc-editor.org/rfc/rfc7396
- **OWASP API Security Top 10 (2023)** — object/function-level authorization, resource limits, and business flows: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **OMG Decision Model and Notation (DMN)** — reference for structuring decision tables and policies: https://www.omg.org/dmn/
- **Consumer-driven contract testing (Pact)** — verifying client/provider expectations: https://docs.pact.io/
