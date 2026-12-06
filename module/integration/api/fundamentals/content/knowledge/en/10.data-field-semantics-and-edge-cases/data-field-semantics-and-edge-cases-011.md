# Designing References, Embedded Data, and Point-in-Time Snapshots

When designing integration APIs, not all information appearing in a response shares the same lifecycle. An order may **reference** a current customer, **embed** a subset of customer details for a quick summary view, and **store a snapshot** of product name and selling price at checkout time for future reconciliation. Without clearly documenting these three semantics, clients easily mistake one field for live data, accidentally mutate historical records, or rely on stale copies.

This lesson belongs to the **Data Field Semantics and Edge Cases** chapter in the API design fundamentals module. The goal is to pick the right representation across systems, identify each field's source of truth, express timestamps explicitly, and capture those constraints in the API contract.

## 1. Three Representations Serving Three Distinct Goals

Suppose a sales system sends orders to an accounting system. Each order includes customer details, products, and unit prices at the time the transaction is confirmed.

| Representation | Example in Order | What Can Clients Understand? | Key Caution |
| --- | --- | --- | --- |
| **Reference** | **customer_id: "cus_42"**, **product_id: "prd_17"** | Identifies another resource only | Fetching current state may require querying the source resource |
| **Embedded data** | **customer: {"id": "cus_42", "display_name": "An"}** | Related data included directly in response | Clarify completeness, freshness, and whether it may be used for updates |
| **Snapshot** | **product_snapshot: {"name": "Insulated Bottle", "unit_price": ...}** | Values captured for a defined event or instant | Must specify capture time, data source, and immutability rules |

These three patterns **are not mutually exclusive**. A reference preserves a durable link; an embedded object supports fast reads; a snapshot preserves historically significant facts. The same product can appear via all three in one payload, yet they **are not synonymous**.

The most important design question is: **does this value represent the live entity or a recorded fact from a specific point in time?**

## 2. Designing References: Identity and Relationships

A reference expresses that resource A relates to resource B without copying all of B.

~~~json
{
  "id": "ord_901",
  "customer_id": "cus_42",
  "sales_channel_id": "web_vn",
  "items": [
    {
      "product_id": "prd_17",
      "quantity": 2
    }
  ]
}
~~~

Here, **customer_id** identifies the customer, **product_id** identifies the product, and **quantity** belongs to the order line item rather than being a product attribute.

### 2.1. IDs, URIs, and Links Have Different Roles

Two common reference styles exist:

- **Stable domain ID**, such as **"cus_42"**, used to link resources under the contract.
- **URI link** indicating how to locate or interact with a resource, such as **"/v1/customers/cus_42"**.

A response can provide both:

~~~json
{
  "customer_id": "cus_42",
  "links": {
    "customer": "/v1/customers/cus_42"
  }
}
~~~

An ID is not necessarily a URI; URIs can change across API routes or versions. If a design treats URIs as canonical identifiers, document their stability guarantees explicitly. Especially in multi-system integrations, never assume ID **"42"** means the same entity in CRM and ERP. Contracts can attach source system identifiers or mapped references:

~~~json
{
  "customer_ref": {
    "system": "crm",
    "id": "cus_42"
  }
}
~~~

A **customer_ref** object helps when an ID is unique only within a **system**. However, avoid adding nested wrapper objects if the entire API already uses unified IDs with no need to disambiguate source systems.

### 2.2. Defining Reference Existence Semantics

The contract must answer:

1. May clients send any ID, or only IDs belonging to the caller's tenant/authorized scope?
2. When a reference is created, does the server validate that the target exists and is eligible?
3. When a target is deactivated, renamed, or deleted, do historical references remain valid?
4. May clients change a reference during an update, or is the relationship immutable after confirmation?

**Authorization must be checked when resolving references**, even when IDs look unguessable. Cross-tenant references must never be treated as valid simply because an ID exists in the database. Depending on resource visibility policy, APIs may return **403 Forbidden** or **404 Not Found**; keep error messages consistent to avoid leaking data.

Never use names or emails as reference keys: they can change, duplicate, or be reassigned. Use stable identifiers and document whether they can ever be reissued to another entity.

### 2.3. Deleting Referenced Resources

Existing orders should not lose history when a product is discontinued. Options include:

- Retaining references to deactivated or archived records.
- Allowing references to become unresolvable directly while keeping historical IDs.
- Storing snapshots of critical transaction-time attributes.

Never automatically redirect references to a “replacement” product merely due to similar names. If replacement relationships exist, model them explicitly with clear business semantics.

## 3. Embedded Data: Convenient Reads Within Clear Boundaries

In some UI screens or integrations, clients need the customer name alongside the order without making an extra call to the customer API.

~~~json
{
  "id": "ord_901",
  "customer_id": "cus_42",
  "customer": {
    "id": "cus_42",
    "display_name": "An Nguyễn",
    "tier": "gold"
  }
}
~~~

Here **customer** is an embedded representation assembled when the server builds the response. It may contain only a **subset** of customer properties. Clients must not assume the embedded object is the complete customer record or resend it to update the customer.

### 3.1. When Should You Embed?

Embedding works well when related details are frequently read alongside the parent resource, remain small, and have clear update ownership. For instance, embedding shipping method code and name lets reporting systems display orders without querying each method individually.

Deep embedding bloats payloads and introduces cycles: order embeds customer, customer embeds all orders. Therefore, APIs must limit depth, item count, and embedded fields.

One way to let clients opt in is an **include** parameter:

~~~http
GET /v1/orders/ord_901?include=customer HTTP/1.1
Accept: application/json
~~~

Without **include**, the response returns only **customer_id**; when **include=customer** is requested and authorized, the server includes **customer**. This is an **optional API convention**, not a built-in HTTP feature. The contract must define valid `include` values, expansion limits, corresponding schemas, and fallback behavior if related data cannot be fetched.

### 3.2. Avoid Ambiguity Between Copies and Sources of Truth

If CRM owns customer names, an embedded customer object inside an order response is a **read-only** projection of CRM data unless the contract states otherwise. Clients updating an order must not expect changing the embedded object to rename the customer in CRM.

A contract can publish:

| Field | Owner / Semantics | Editable via Order Endpoint? |
| --- | --- | --- |
| **customer_id** | Order → customer relationship | Only if business rules permit reassigning customers |
| **customer.display_name** | Current name from CRM | No |
| **customer.tier** | Tier computed by CRM | No |
| **shipping_note** | Order delivery note | Yes, per permissions and order state |

If clients may read embedded data without editing it, mark fields **read-only** in the contract, e.g., via OpenAPI. In plain JSON Schema, `readOnly` is an annotation and must not be mistaken for server-side authorization enforcement.

### 3.3. Freshness and Consistency of Embedded Data

Embedded data may come from the same database, a cache, or another service. A response does not automatically guarantee that every field reflects **the exact same point in time**.

For example, the order was read at 10:00:00 while the customer name came from a 09:58:00 cache. If the API requires strict consistency, build mechanisms that truly deliver it; adding a timestamp field to the body does not magically make data a consistent snapshot.

You can include **embedded_as_of** or **source_updated_at** when freshness metadata adds practical value, while defining each clearly:

- **embedded_as_of**: when the embedded representation was fetched/captured per API convention.
- **source_updated_at**: when the source record was last updated at the source system, if known.
- **fetched_at**: when the integration layer retrieved the data.

These three timestamps can differ; never lump them under a generic **timestamp** name.

## 4. Snapshots: Preserving Facts at a Business Milestone

Suppose product **prd_17** is currently named “Insulated Bottle 500 ml” with list price 120,000 VND; a month later its name or price changes. Invoices and totals of past orders must still reflect the agreement **when the transaction was confirmed**.

Therefore, an order line stores both the product ID and a snapshot of transaction-critical fields:

~~~json
{
  "product_id": "prd_17",
  "quantity": 2,
  "product_snapshot": {
    "sku": "BT-500",
    "name": "Bình giữ nhiệt 500 ml",
    "unit_price": {
      "amount": 120000,
      "currency": "VND"
    },
    "captured_at": "2026-11-25T08:30:00Z"
  }
}
~~~

**product_id** continues pointing to the current product, while **product_snapshot** records transaction values as of **captured_at**. Changing the product's name or price in the catalog **must not silently rewrite snapshots of confirmed orders**.

### 4.1. Snapshots Need Not Copy the Entire Record

Store only fields needed to reconstruct business state: SKU, point-of-sale name, agreed unit price, applicable taxes/fees, or discounts applied. Never duplicate every product column, especially sensitive or irrelevant fields such as internal configuration, stock intake history, or operational details.

A snapshot is an **intentional data contract**, not an arbitrary database dump.

For instance, to reconstruct payment totals, the order needs currency, discounts, taxes, rounding, and final amount rules. Storing only catalog list price while omitting applied discounts leaves the snapshot incomplete for reconciliation.

### 4.2. Which Timestamps Must Be Recorded?

A system may track multiple distinct timestamps:

| Timestamp Field | Meaning to Define |
| --- | --- |
| **occurred_at** | When the business event happened, e.g., order placement |
| **captured_at** | When the system recorded values into the snapshot |
| **effective_at** | When a policy, price, or agreement takes effect |
| **source_updated_at** | When the source record was modified in its owning system |
| **as_of** | Point in time requested by a historical query, if supported |

Never assume these timestamps are equal. For an offline order synced late, **occurred_at** precedes **captured_at**. For a price list taking effect Dec 01 yet entered Nov 27, **effective_at** differs from **source_updated_at**.

Use RFC 3339 timestamps with explicit timezone/offset, such as **2026-11-25T08:30:00Z**. When business rules rely on **local calendar dates** such as invoice dates or billing cycles, define the date and business timezone explicitly instead of slicing UTC strings.

### 4.3. Transaction Snapshots Differ from Point-in-Time Queries

Two distinct needs are often both called “snapshots”:

1. **Persisted business snapshots** captured when an event happens—such as product/price inside a confirmed order. These reconstruct transactions and normally never change arbitrarily.
2. **Point-in-time queries**—such as reading a product's state as of Nov 25. This is possible only if the source maintains version history, temporal tables, or equivalent storage.

An API might support:

~~~http
GET /v1/products/prd_17?as_of=2026-11-25T08%3A30%3A00Z HTTP/1.1
~~~

However, **as_of** here is merely an illustrative optional contract parameter. Never assume every API supports historical queries, retains history for every timestamp, or that a response timestamp guarantees cross-system snapshot consistency.

When an API publishes point-in-time query support, document time resolution, version selection at the boundary, retention horizon, behavior when history is unavailable, and how retroactive corrections are handled.

## 5. Combining References, Embedded Data, and Snapshots in One Response

The response below illustrates an order where **customer** displays current customer info near read time while **product_snapshot** reconstructs the transaction:

~~~http
GET /v1/orders/ord_901?include=customer HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": {
    "id": "ord_901",
    "status": "confirmed",
    "confirmed_at": "2026-11-25T08:30:00Z",
    "customer_id": "cus_42",
    "customer": {
      "id": "cus_42",
      "display_name": "An Nguyễn"
    },
    "items": [
      {
        "product_id": "prd_17",
        "quantity": 2,
        "product_snapshot": {
          "sku": "BT-500",
          "name": "Bình giữ nhiệt 500 ml",
          "unit_price": {
            "amount": 120000,
            "currency": "VND"
          },
          "captured_at": "2026-11-25T08:30:00Z"
        }
      }
    ],
    "total": {
      "amount": 240000,
      "currency": "VND"
    }
  }
}
~~~

This example assumes no taxes or discounts; **total.amount** equals **quantity × unit_price.amount**. In production systems, totals must follow transaction pricing rules rather than always multiplying current catalog prices directly.

**Reading the contract by layer:**

- **data.id**, **status**, **confirmed_at**, **items.quantity**, and **total** belong to the order.
- **customer_id** references a customer; **customer** is a selective embedded projection.
- **items[].product_id** references the live product.
- **items[].product_snapshot** holds transaction values captured at confirmation time.

**Source-system changes affect each part differently:** changing **customer.display_name** can show up on the next order read; changing **product.name** or catalog list price leaves saved **product_snapshot** untouched; hiding or discontinuing the product never erases historical names and prices.

## 6. Designing Schemas That Express Exact Semantics

Schemas specify not only “object vs. string” but also **required vs. optional**, **immutability**, **units**, and **timestamps**. Example JSON Schema Draft 2020-12 snippet for a line item:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderItem",
  "type": "object",
  "required": ["product_id", "quantity", "product_snapshot"],
  "properties": {
    "product_id": {
      "type": "string",
      "minLength": 1,
      "description": "Current referenced product ID"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "product_snapshot": {
      "type": "object",
      "description": "Values recorded upon order confirmation",
      "required": ["sku", "name", "unit_price", "captured_at"],
      "properties": {
        "sku": {"type": "string"},
        "name": {"type": "string"},
        "unit_price": {
          "type": "object",
          "required": ["amount", "currency"],
          "properties": {
            "amount": {"type": "integer", "minimum": 0},
            "currency": {"type": "string", "pattern": "^[A-Z]{3}$"}
          }
        },
        "captured_at": {"type": "string", "format": "date-time"}
      }
    }
  }
}
~~~

This schema ensures **product_id** is a string, **quantity** is a positive integer, and **product_snapshot** contains required fields. Here **amount** is an integer in the contract-defined currency unit; if supporting fractional units or different precisions, document exact representations. `format: date-time` denotes time syntax, though some JSON Schema validators validate `format` only when format-assertion mode is enabled.

Several rules must be enforced by business logic or persistence:

- **product_id** must be valid within permitted scope, or accepted under published historical-reference policies.
- **product_snapshot** must be constructed from actual confirmation-time data/agreements rather than carelessly pulling the latest list price afterward.
- After confirmation, snapshots may change only via controlled adjustment workflows, leaving audit trails or adjustment versions rather than silent overwrites.
- Monetary values must satisfy transaction rules for totals, taxes, discounts, and rounding.

In OpenAPI, **readOnly** can annotate that **customer** or **product_snapshot** cannot be edited via order update endpoints. The server must still enforce permissions and business rules; schema annotations never replace update access control.

## 7. Edge Cases When Underlying Data Changes

| Scenario | Reference | Embedded Data | Historical Snapshot |
| --- | --- | --- | --- |
| Product renamed | **product_id** unchanged | Embedded name may update on next read | Purchase-time name stays unchanged |
| Product price changed | Link to product stays intact | Embedded list price may change | Historical line-item price stays unchanged |
| Customer deactivated | ID can still remain for history | Customer info may stop being returned | Valid snapshots remain per retention policy if business requires |
| Client permissions narrowed | Server checks on dereferencing | Omit fields outside current permissions | Snapshots also require access control, never exposed unconditionally |
| Source data out of sync | ID may exist while receiver cannot resolve yet | Embedded copy may be stale/missing | Snapshot must bind to a defined capture step |
| Confirmed order refunded | Reference still points to original resource | Live details may change | Record adjustment/refund event rather than altering original price |

### 7.1. Unresolvable Reference on Read

If **customer_id** exists on an order yet the customer record was deleted or is temporarily unreachable, the API must define behavior. Options include returning the order with **customer_id** and omitting the embedded field, returning **customer: null** per schema, or erroring if related data is mandatory. Be consistent and avoid leaking sensitive details. `null`, absent fields, and `{}` do not automatically carry the same meaning.

### 7.2. Related Resource Contains Partial Fields

An embedded object containing only name and ID does not mean other fields of the source resource are `null`. Specifically, clients must never submit a **partial embedded object** as the full replacement body for the source resource, which would accidentally wipe data.

### 7.3. Data from Multiple Instants in One Response

A response can hold **customer** from near read time alongside **product_snapshot** from months ago. That is valid when documented explicitly. Never attach a single response-level timestamp claiming every field is consistent at that instant.

If a use case demands a **cross-resource consistent snapshot**, build explicit transaction boundaries, read versions, or consistency guarantees. In distributed systems, querying multiple services sequentially **does not guarantee** all values share the same logical instant.

### 7.4. Privacy and Historical Retention

Snapshots enable reconciliation, yet can retain personal data longer than intended. Store only attributes genuinely needed by business rules, and define read access, retention periods, and deletion/anonymization handling per policy. “Immutability” for accounting or auditing does not exempt systems from protecting or minimizing sensitive data.

## 8. Impacts on Reliability, Performance, and Contract Evolution

### 8.1. Performance and Reliability

An order response embedding 100 full product records inflates payload size and triggers extra product-service queries. API design must balance fetch cost against client convenience:

- **Reference only:** small payloads, clean source of truth; clients may make extra requests and handle partial failures when related services are down.
- **Selective embedding:** reduces client round-trips, yet shifts retrieval cost to the server and requires caching and expansion limits.
- **Stored snapshot:** reads transaction details without calling catalog; trades off storage cost, versioning, and capture-time accuracy.

When caching embedded objects, define freshness semantics. **ETag** or **Last-Modified** support HTTP caching and conditional requests, yet do not prove absolute synchronization across underlying source services.

### 8.2. API Evolution

Changing a field from an ID string to an object, or from a live object to a snapshot, is a **structural and semantic change** that breaks clients. For example:

~~~json
{"product": "prd_17"}
~~~

and

~~~json
{"product": {"id": "prd_17", "name": "Bình giữ nhiệt 500 ml"}}
~~~

are incompatible for clients expecting **product** to be a string. A cleaner evolution keeps **product_id** and adds **product_summary** or **product_snapshot** with distinct names and semantics, verifying older clients ignore unknown fields.

Even when both are objects, changing **product_snapshot.name** from **purchase-time** name to **current** name is a severe contract violation despite passing JSON Schema. Validate **semantics**, not just syntax.

## 9. Decision Workflow for Every Field

When adding a relationship or field to an API, decide step by step:

1. **Source of truth:** which system owns the value; does it belong to the primary or related resource?
2. **Purpose:** does the client need an identifier to act, info to display, or evidence of a past event?
3. **Temporality:** does the field describe current state, near-read state, or a fixed historical milestone?
4. **Mutability:** which fields update, who may update them, and what happens when the source changes or is deleted?
5. **Cost and access:** request count, response size, embed limits, authorization, and retention limits.
6. **Contract:** field name, type, nullability, timestamp format, currency units, and validation rules.
7. **Testing:** test live renames/price changes, broken references, changed permissions, stale caches, late captures, and transaction edits.

### Applied Scenario

An accounting system pulls orders from a sales API. Accountants need to see the **current customer name**, while also reprinting invoices with **exact transaction-time item names, unit prices, and billing addresses** years later. Some products may be deleted from the catalog.

Design the order fields and answer:

- Which fields should be **references**, which **embedded for reading**, and which **stored as snapshots**?
- When customer names or catalog prices change, which fields on past invoices may change?
- Which timestamp should snapshots bind to? How should the system behave if catalog records are deleted or unauthorized?
- Which edge cases would you test to prove historical data is never unintentionally altered?

**Hint:** use **customer_id** as a reference, an embedded **customer_summary** for current display details, and **billing_snapshot** containing transaction-time billing info at confirmation. Line items keep **product_id** for traceability and **product_snapshot** for name, price, taxes, or discounts applied. The contract must specify timestamps and immutability scopes for each snapshot.

**Key takeaway:** References answer **“which object?”**, embedded data answers **“what else is useful to read right now?”**, and snapshots answer **“which values were recorded at which instant?”**. A reliable integration API defines all three explicitly, especially when underlying source data evolves over time.
