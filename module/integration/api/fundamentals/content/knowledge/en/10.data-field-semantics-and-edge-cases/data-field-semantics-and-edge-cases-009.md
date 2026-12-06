# Identifiers, Business Codes, and Mutable Display Values

## 1. Why Should Display Names Never Be Used as API Keys?

A retail company sells an “Insulated Bottle 500 ml”, product code `SKU-BINH-500`, and catalog ID `prod_01J8X4M8`. After rebranding, the product name becomes “Urban Insulated Bottle 500 ml”; the warehouse team also changes the SKU under a new convention. If the order system links to products solely by name or mutable code, legacy orders, integration events, and reports risk failing to resolve the right product.

This is a **field semantics** issue, not just picking `string` or crafting a URI. Three values may all “identify” a product in conversation, yet they serve distinct purposes:

- **Resource identifier:** lets systems reference the exact same entity within a published identity scope.
- **Business code:** lets humans or business processes recognize, reconcile, enter, and look up entities; codes can have their own rules for mutability, uniqueness, and reuse.
- **Display value:** describes the entity in UI or documents by language, context, and time; typically mutable while the entity stays the same entity.

This lesson belongs to the **Data Field Semantics and Edge Cases** chapter in module `INTEGRATION_API_FUNDAMENTALS`. When designing an API as a communication contract between systems, integration teams must specify which identifiers are durable, which codes are used for reconciliation, which values are display-only, and how renames, code changes, merges, deletions, and data migrations behave.

**Learning outcomes:** You will be able to distinguish the three field categories, design schemas/URIs independent of display labels, define uniqueness and code-change rules, maintain referential integrity across systems, and test security, compatibility, caching, and historical data.

## 2. Three Distinct Roles of a Data Field

### 2.1. Identifier: Answers “Is This the Same Entity?”

An **identifier** is a value used by a system or contract to denote an object within a defined scope. For example, `productId` can be a product's stable public key in the Catalog API.

```json
{
  "productId": "prod_01J8X4M8",
  "sku": "SKU-BINH-500",
  "displayName": "Bình giữ nhiệt 500 ml"
}
```

Requests like `GET /v1/products/prod_01J8X4M8` and events like `ProductUpdated` can use `productId` to refer to the same object even after `sku` or `displayName` changes.

**Stability is a contract commitment**, not a magical property of a data type. A key is durable only if the system commits not to reassign it arbitrarily, manages entity merges/splits, and maintains mappings for the published lifetime.

### 2.2. Business Code: Answers “Which Code Does This Process Use to Refer/Look Up?”

Business codes such as SKUs, order numbers, customer codes, contract numbers, invoice numbers, or warehouse codes are widely used in screens, documents, partner exchanges, and reconciliation.

These codes **do not necessarily share the same lifecycle**:

- Invoice numbers governed by accounting and retention rules may have to remain immutable by policy.
- SKUs may change when adjusting catalog structure, branding, or warehouse systems.
- Order numbers may be unique per company, per year, or per channel depending on the contract.
- Customer codes from CRM A can collide with codes from CRM B without referring to the same person.

Therefore, **never assume business codes are always mutable, nor always immutable**. Define edit permissions, uniqueness scope, change history, effective windows, and reuse policies separately for each code type.

### 2.3. Display Value: Answers “What Will the User See?”

`displayName`, `label`, `title`, `description`, or `shortName` are presentation values. They can change due to:

- Typo fixes, rebranding, or organization renames.
- Translation or localization, e.g., Vietnamese vs. English.
- Context differences: short mobile labels vs. full document titles.
- Privacy rules: names masked or truncated based on viewer permissions.

Display values **should never serve as keys to update data, join relationships, or deduplicate transactions**. Two products named “White T-Shirt” do not prove they are the same product. Conversely, differing names do not prove two records are different entities.

### 2.4. Quick Comparison

| Criterion | Resource Identifier | Business Code | Display Value |
|---|---|---|---|
| Primary purpose | Reference an entity consistently | Data entry, lookup, documents, reconciliation | Presentation, human recognition |
| Example | `productId = "prod_01J8X4M8"` | `sku = "SKU-BINH-500"` | `displayName = "Bình giữ nhiệt"` |
| Uniqueness scope | Must be published: global, tenant, or domain | Determined by business policy | Usually not required to be unique |
| Mutability | Should stay stable within committed scope | Depends on code type and policy | Frequently mutable |
| Reusable? | Usually never reissued to another entity | Only if business contract permits, with history handling | Can duplicate and be reused |
| Use as foreign key / in events? | Usually recommended | Only with clear guarantees and code-change mechanisms | Not recommended |
| Display to humans? | Possible, though often unfriendly | Usually suitable | Best suited |
| Include in URLs? | Usually suitable | Can be used for lookups with clear rules | Only with dedicated slug/redirect handling |

## 3. Same Field Name Does Not Guarantee Same Meaning

Two systems might both have an `id` field that **identifies different objects**. Example:

```json
{
  "productId": "prod_01J8X4M8",
  "catalogId": "cat_01J7",
  "externalReferences": [
    {
      "system": "WMS-A",
      "externalId": "000845"
    },
    {
      "system": "MARKETPLACE-B",
      "externalId": "845"
    }
  ]
}
```

`externalId = "000845"` identifies an entity **within the WMS-A namespace**, and is not automatically the same key as `"845"` from Marketplace B. If a system converts both to integer `845`, it can create false mappings.

Questions every field contract should answer:

1. **What does it identify?** A product, product variant, package, or document line?
2. **Who issues it?** Catalog, OMS, ERP, or shipping partner?
3. **Where is it unique?** Globally, per tenant, per store, per year, or per business type?
4. **Can it change?** If so, who may edit it and are aliases kept?
5. **Do old values remain valid?** For lookup, reconciliation, or historical display only?
6. **Can it be deleted/reissued?** How are legacy references handled?
7. **What may clients do with it?** Read, search, update, link relationships, or display only?

A `code` field lacking answers to these questions is **an underspecified contract**, even if JSON Schema declares `"type":"string"`.

## 4. Durable Identifiers and Data Type Choices

### 4.1. Opaque IDs: Clients Must Not Parse Internal Structure

An API may use UUIDs, ULIDs, prefixed strings like `ord_...`, or auto-incrementing numeric keys. To clients, however, IDs should be treated as **opaque identifiers**: store and transmit them verbatim without parsing creation dates, server regions, tenant numbers, or database shards from ID contents.

Example:

```http
GET /v1/orders/ord_01JABCD HTTP/1.1
Host: api.example.test
Accept: application/json
```

Clients must not construct `ord_01JABCE` to fetch the next order, or deduce that order 101 must follow order 100 from the ID alone. For pagination, use published cursors and links; **never add to or subtract from ID values**.

### 4.2. When IDs Are Numeric, Watch Client Precision Limits

64-bit integers can exceed JavaScript `Number`'s exact integer range (max safe integer `2^53 - 1`). A very large numeric ID in JSON risks rounding if a client parses it as `number`.

If an API serves multiple languages and the ID is not used for arithmetic, **string identifiers are generally safer**:

```json
{
  "orderId": "9223372036854775807"
}
```

`"9223372036854775807"` transmits intact as a string. This differs from a `quantity` or measurement that genuinely needs arithmetic. Never use `number` merely because an ID consists solely of digits.

### 4.3. Leading Zeros, Case Sensitivity, and Unicode

The codes below are **three distinct strings** unless the contract defines normalization rules:

```text
000845
845
SKU-AbC
SKU-ABC
```

Stripping leading zeros breaks customer codes, postal codes, and partner keys. Never convert IDs or business codes to numbers and reformat them when they have no numeric quantity semantics.

For alphabetic or Unicode codes, publish **case sensitivity**, whitespace trimming, allowed character sets, and Unicode normalization. Two visually identical strings can have different Unicode sequences. Never apply case-folding or Unicode normalization in one system while another compares raw strings, as this creates collisions or failed lookups.

### 4.4. Secret-Looking IDs Are Not Access Control

Hard-to-guess IDs deter simple enumeration, yet **are not an authorization mechanism**. For `GET /v1/orders/{orderId}`, the server must still verify the caller has permission for that specific order. Never place tokens, sensitive national IDs, or personal data in URIs solely for routing convenience.

## 5. Business Codes Have Separate Lifecycles and Uniqueness Scopes

### 5.1. Never Claim “Unique” Without Stating the Scope

`orderNumber = "000123"` may be unique **within one store and fiscal year**, yet not across the entire enterprise. In integration payloads:

```json
{
  "orderId": "ord_01JABCD",
  "orderNumber": "000123",
  "storeId": "store_9",
  "fiscalYear": 2026
}
```

A business lookup key may be the tuple:

```text
(storeId, fiscalYear, orderNumber)
```

If a client sends `GET /orders/by-number/000123` while the server holds multiple orders sharing that number across stores, the request is **ambiguous**. The endpoint must require scope parameters or return a clear semantic error, never picking a random order.

### 5.2. Codes May Be Generated Before or After Creation

An entity can receive a `resourceId` immediately upon creation while its official business code is assigned only upon approval:

```json
{
  "invoiceId": "inv_01JXYZ",
  "invoiceNumber": null,
  "status": "DRAFT"
}
```

Once the invoice is finalized, `invoiceNumber` gets populated per numbering rules. That does not mean `invoiceId` changed. For legally regulated documents, editing or reissuing numbers after issuance may be restricted; **policies must be confirmed against business rules and regulations**, not inferred from the name `invoiceNumber`.

### 5.3. Codes May Change by Policy

For example, Catalog updates `sku`:

```text
productId: prod_01J8X4M8
Old SKU:   SKU-BINH-500
New SKU:   SKU-URBAN-500
```

If `sku` may change, the API must clarify:

- Who is authorized to request changes and under what conditions?
- Is the old code kept as a lookup alias, and for how long?
- Can the old code be reissued to another product? If so, how are historical lookups protected?
- Which events are emitted to OMS, WMS, Search, and partners?
- How are lookup caches and indexes refreshed?
- Do historical orders store the purchase-time SKU as a snapshot, or always display the current SKU?

Changing a code is a **business event** once partners reference it, not merely a silent database string update.

## 6. Display Names Are Never Identity, Even When They Look “Unique”

### 6.1. One Name Can Refer to Many Entities

Two customers named “Nguyễn An”; two products named “White T-Shirt”; two sites named “Central Warehouse”. Never use display names to identify targets in write commands:

```json
{
  "productName": "White T-Shirt",
  "quantity": 1
}
```

That request cannot identify the product variant, color, or size when multiple matches exist. Order creation contracts should require the verified variant or resource ID:

```json
{
  "variantId": "var_01JWHITE-M",
  "quantity": 1
}
```

Display names can be sent alongside as informational confirmation for users, yet **never replace authoritative reference keys**.

### 6.2. One Entity Can Have Multiple Names by Context

Example:

```json
{
  "productId": "prod_01J8X4M8",
  "displayNames": {
    "vi-VN": "Bình giữ nhiệt 500 ml",
    "en-US": "Insulated bottle 500 ml"
  },
  "shortLabel": "Bottle 500 ml"
}
```

Another API might use `Accept-Language` to return a single localized `displayName`. When representations vary by language header, apply caching rules like `Vary: Accept-Language` appropriately. Translations may not cover every language; the contract should define fallbacks.

Clients must never encode business logic like “if product name contains ‘Bottle’, apply tax X”. Use product types, classification codes, or explicit business attributes for such decisions.

### 6.3. Display Names Are Untrusted Data

User-entered names can contain quotes, HTML characters, Unicode, or newlines. UIs must **escape/encode properly for the rendering context** to avoid XSS or malformed documents; backends also need length validation and published rules. Never arbitrarily ban valid characters solely to patch frontend bugs; separate safe storage from safe rendering.

## 7. Should URIs Use IDs, Business Codes, or Slugs?

Suppose you are exposing a product detail endpoint.

| URI | Advantages | Trade-offs |
|---|---|---|
| `/v1/products/prod_01J8X4M8` | Stable across name/SKU changes; unambiguous entity | Less human-friendly. |
| `/v1/products/by-sku/SKU-BINH-500` | Convenient for warehouse integrations or manual entry | Needs uniqueness, encoding, aliases, and SKU-change handling. |
| `/v1/products/binh-giu-nhiet-500ml` | Readable on web pages | Changes when name changes, collides easily, needs redirects/aliases. |
| `/v1/products/prod_01J8X4M8-binh-giu-nhiet` | Combines stable ID with descriptive slug | Server must define which path part is the ID and which slug part may change. |

HTTP does not mandate one URI style. What matters is **reliably identifying the right entity, maintaining stability or an evolution strategy**, and keeping clients independent of display names.

### 7.1. Separate Canonical Endpoints from Lookup Endpoints

Illustrative design:

```http
GET /v1/products/prod_01J8X4M8 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-prod_01J8X4M8-v6"

{
  "id": "prod_01J8X4M8",
  "sku": "SKU-URBAN-500",
  "displayName": "Urban Insulated Bottle 500 ml",
  "_links": {
    "self": {"href": "/v1/products/prod_01J8X4M8"}
  }
}
```

A business-code lookup endpoint:

```http
GET /v1/products/by-sku/SKU-URBAN-500 HTTP/1.1
Host: api.example.test
Accept: application/json
```

can return the representation or `303 See Other` pointing to the canonical URI per contract. The benefit is that **clients look up by code, yet store references by ID**.

### 7.2. When Slugs or Codes in URIs Change

For read-only URIs published long-term, the server may maintain aliases or controlled redirects to the new URI:

```http
HTTP/1.1 308 Permanent Redirect
Location: /v1/products/prod_01J8X4M8
Cache-Control: public, max-age=300
```

**Do not apply permanent redirects mechanically**: `308` preserves the HTTP method, which has consequences for POST/PATCH; redirects may also be cached and require authorization checks. When the goal is solely directing a client to read another resource via GET, `303 See Other` carries different semantics and can fit better. For APIs using canonical URIs exclusively, write interactions avoid slug dependencies altogether.

### 7.3. Percent-Encode Business Codes in Paths or Queries

Codes containing `/`, `#`, `?`, spaces, or Unicode must be percent-encoded at the proper positions. Never concatenate raw strings and assume every proxy/backend decodes identically:

```text
Business code: ACME/2026#17
Path segment (illustrative): ACME%2F2026%2317
```

If proxies decode `%2F` differently, a code containing a slash in a **path segment** can be split into multiple segments. When such characters are permitted, consider **query parameters** for lookup with explicit encoding and authorization rules, rather than an ambiguous path API. Avoid putting sensitive personal info in URLs when safer identifiers exist.

## 8. Renaming, Re-coding, Merging, and Splitting Entities

### 8.1. Renaming Does Not Create a New Entity

A product updates `displayName`; `productId` stays unchanged. Clients must update display representations upon receiving a new version/event, rather than creating a new row because the name differs.

### 8.2. Changing a Code Does Not Require Changing the ID

`sku` can change per policy while the ID stays durable. If external systems used SKU as a key, plan a **migration path**: emit code-change events, keep aliases, update mappings, and verify sync.

### 8.3. Merging Two Profiles Requires Explicit Identity Mapping

Suppose a CRM identifies two duplicate customer profiles and merges them:

```text
customerId c_17  +  customerId c_92  ->  canonical customerId c_17
```

Never simply delete `c_92` and leave legacy orders, tickets, and invoices dangling. Define policies for:

- Which ID becomes **canonical** and which becomes an alias/tombstone.
- Whether to return a redirect, `404`, `410`, or a merged-entity response (depending on security and contract).
- Whether historical links retain the old ID or migrate, and whether an audit record explains the merge.
- Whether merging complies with legal and privacy rules—not every pair of matching names should be merged.
- Which fields and version numbers `CustomerMerged` events carry so consumers do not re-apply merges.

**Entity merging is a business decision**, not an automatic name or email comparison.

### 8.4. Splitting One Entity into Multiple Entities

A “product” previously sharing one ID later splits into multiple variants or SKUs. A one-to-one mapping of the old ID cannot always be preserved. The contract must state whether the old ID represents a parent entity or a retired entity, and how clients select new variants.

### 8.5. Soft Deletion and Code Reuse

A code deleted from active records may still appear in historical orders, invoices, reports, or old events. If that code is reissued to a new entity, late-processing consumers can misattribute data.

Hence, for business codes used as references, define **no reuse** or **time/scope-qualified reuse** explicitly. Canonical IDs of two distinct entities must never be equated merely because they shared a code in different periods.

## 9. Current Data and Historical Data Can Intentionally Differ

An order is finalized on 2026-11-01 when the product is named `"Insulated Bottle 500 ml"` with SKU `"SKU-BINH-500"`. On 2026-11-27, Catalog changes the name and SKU.

When viewing the old order, should users see the new name/SKU or the purchase-time name/SKU? There is no single answer: **it depends on business requirements**.

A representation can separate both sources of truth:

```json
{
  "orderId": "ord_01JABCD",
  "items": [
    {
      "productId": "prod_01J8X4M8",
      "skuAtPurchase": "SKU-BINH-500",
      "nameAtPurchase": "Bình giữ nhiệt 500 ml",
      "quantity": 2,
      "unitPriceAtPurchase": 249000
    }
  ],
  "createdAt": "2026-11-01T10:00:00Z"
}
```

`productId` links to the current entity, while `skuAtPurchase` and `nameAtPurchase` are **historical snapshots**. If the UI also wants current catalog details, the API can link to `GET /v1/products/{id}` or expose a `currentProductSummary` with documented freshness.

An order name differing from today's catalog name **is not automatically a sync bug**. The two values answer different questions: “what was purchased at that time?” and “what does Catalog currently call this product?”

Especially for prices, taxes, contracts, and legal documents, never automatically update historical snapshots merely because current product labels changed.

## 10. Semantically Clear Schemas: An Identifier Is Not Just Any String

JSON Schema and OpenAPI validate **types, limits, and structure**, yet cannot establish all business semantics on their own. The contract needs field names, descriptions, examples, and lifecycle rules.

Example JSON Schema 2020-12 for a product representation:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Product",
  "type": "object",
  "required": ["id", "sku", "displayName", "status"],
  "properties": {
    "id": {
      "type": "string",
      "minLength": 1,
      "description": "Opaque canonical product ID; stable across SKU and display-name changes; not reused for another product."
    },
    "sku": {
      "type": "string",
      "minLength": 1,
      "description": "Business code unique within the Catalog tenant; may be changed only by authorized SKU-change workflow."
    },
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 200,
      "description": "Human-readable label; may change without changing product identity."
    },
    "status": {
      "type": "string",
      "enum": ["ACTIVE", "DISCONTINUED"]
    },
    "externalReferences": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["system", "externalId"],
        "properties": {
          "system": {"type": "string"},
          "externalId": {"type": "string"}
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

This is an **illustrative schema** for a hypothetical API. Commitments like “stable”, “unique within tenant”, and “only changed via workflow” live in `description`; JSON Schema cannot enforce them across the database or system solely via `type`.

### 10.1. Separate Request Schemas

**Do not** reuse `ProductResponse` wholesale as a PATCH/POST schema allowing clients to edit `id` or `status`. Separate them:

- `CreateProductRequest`: required inputs; server may assign ID and codes.
- `UpdateProductDisplayRequest`: editable presentation fields.
- `ChangeSkuRequest`: code-change request checking authorization, uniqueness, and auditing.
- `ProductResponse`: canonical ID, current code, labels, and read-only links.

Fields may share names across schemas, yet **write permissions and missing/`null` semantics** must be published per operation.

### 10.2. Do Not Treat `format` or `pattern` as a Uniqueness Guarantee

A pattern like `^[A-Z0-9-]+$` protects SKU syntax, yet **does not verify availability or reuse eligibility**. Uniqueness checks must execute at the authoritative source within an appropriate transaction boundary to stop concurrent duplicate creations.

### 10.3. External Identifiers Combine Namespace and Value

When storing mappings, prefer this model:

```json
{
  "system": "ERP-SEA",
  "tenantId": "company_22",
  "externalId": "000845",
  "canonicalProductId": "prod_01J8X4M8"
}
```

The mapping key can be `(system, tenantId, externalId)`. Never rely on a single global `externalId` across the enterprise if source systems can collide.

## 11. Looking Up by Business Code: Designing Unambiguous APIs

An API can offer **lookup** by business code for integration convenience, returning results containing the canonical ID:

```http
GET /v1/products?sku=SKU-URBAN-500 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "prod_01J8X4M8",
      "sku": "SKU-URBAN-500",
      "displayName": "Bình giữ nhiệt Urban 500 ml"
    }
  ]
}
```

If SKU is unique only within a tenant, queries must bind to the authenticated tenant or authorized scope parameters. Missing matches must also have clear behavior: empty list vs. `404` per endpoint contract. If a code matched via a legacy alias, the response may include `matchedBy: "legacySku"` or deprecation status under a defined schema.

### 11.1. Never Use Display Names for Unique Identification

`GET /v1/products?name=White%20T-Shirt` should be treated as a **search**, typically returning a sorted, paginated list rather than a unique match. Write operations require the verified resource ID/URI selected afterward.

### 11.2. Changed Codes and Old URLs

When an old code is retired, an alias can be supported during a transition period. However, if the old code is **reissued** to another product, the alias becomes ambiguous. Pick a consistent policy rather than silently “preferring the newest” or “picking the latest record”. Systems requiring strict reconciliation may need code lookups qualified by **effective date and namespace**.

### 11.3. Do Not Mistake Cached Lookups for Write Decisions

A search index may lag behind updates. A client looks up a SKU and gets `productId` from cache; when placing an order, OMS must still verify product/variant eligibility against the authoritative system per business rules. Search locates candidates; it is not the pricing or inventory authority.

## 12. Code-Change Events and Multi-System Synchronization

When codes or labels change, consumers should receive the **stable ID** to correlate updates to the right entity. Illustrative event:

```json
{
  "eventId": "evt_901",
  "eventType": "ProductSkuChanged",
  "occurredAt": "2026-11-27T09:00:00Z",
  "productId": "prod_01J8X4M8",
  "version": 12,
  "oldSku": "SKU-BINH-500",
  "newSku": "SKU-URBAN-500"
}
```

Clients should not use `oldSku` as the key to look up the current product when `productId` is available. Consuming systems should update their **code copy** or related mapping by ID, never arbitrarily altering the product ID.

```mermaid
sequenceDiagram
    participant C as Catalog
    participant B as Event Broker
    participant W as WMS
    participant O as OMS
    C->>C: Change SKU, keep productId unchanged
    C->>B: ProductSkuChanged(productId, oldSku, newSku, version=12)
    B-->>W: Deliver event
    B-->>O: Deliver event
    W->>W: Update mapping by productId
    O->>O: Update current reference; keep old order snapshots
    B-->>O: Redeliver duplicate event
    O->>O: Ignore already-applied eventId/version
```

### Synchronization Commitments Needed

| Aspect | Contract Question |
|---|---|
| **Authoritative source** | Who is authorized to set official codes and emit events? |
| **Event identity** | Is `eventId` unique and how are duplicates handled? |
| **Entity identity** | Is `productId` stable and non-reusable? |
| **Ordering** | If `version=13` arrives before `version=12`, how do consumers handle it? |
| **Effective time** | Does `occurredAt` or `effectiveAt` govern which code applies to a document? |
| **Sync lag** | How do clients know when their local code copy was last updated? |
| **Replay/reconciliation** | If events are lost, how do consumers query the authoritative source? |
| **Security** | Do events contain private data or codes that must not be shared externally? |

Events can also arrive late or be redelivered when a consumer finishes processing yet loses the ACK. Design for idempotency, version checks, and source reconciliation rather than assuming “exactly-once” delivery solely from using a message broker.

## 13. How Identifier and Code Changes Affect Caching, URIs, and Versioning

### 13.1. Caching by ID Provides Stability

The URI `/v1/products/prod_01J8X4M8` stays unchanged when `displayName` and `sku` update. When the representation changes, a new ETag or cache policy lets clients fetch fresh content without changing URIs. For SKU or slug lookups, systems must also manage **stale cache keys**, aliases, and redirects.

### 13.2. Renames Do Not Require a New API Version When Permitted by Contract

When `displayName` changes from “Insulated Bottle” to “Urban Insulated Bottle”, the schema still has `displayName: string`. When permitted by contract, this is a normal data update. Yet if a client **hardcoded** a product name in business logic, it breaks despite an unchanged schema. That is an **implicit dependency** that must be eliminated.

### 13.3. Changing Field Meaning Is a Contract Change

If `sku` previously identified each variant's stock code and after an upgrade identifies an entire product family, that is a **semantic change** that can break integrations even while remaining `string`. Introduce a new field (e.g., `variantSku`), a new contract version, or an explicit migration plan instead of silently redefining fields.

### 13.4. Aliases May Need Expiration Dates

When retaining old codes as aliases, publish the support window, lookup consistency guarantees, and post-expiration behavior. Never issue permanent redirects and then reuse the same code for another object if clients might save stale links.

## 14. Are Names, Emails, and Phone Numbers User Identifiers?

Values like emails, phone numbers, usernames, and real names **can serve as lookup hints for finding an account**, yet must not be assumed immutable identity keys.

- **Email** can change, be recycled, or belong to a shared inbox; sharing an email over time does not guarantee the same person.
- **Phone number** can change, be shared, or transfer owners; also requires country-code and formatting normalization.
- **Username** can change when users rebrand or change display preferences.
- **Display name** can duplicate and has privacy/localization considerations.
- **External identity subject** from an identity provider has its own issuer scope and lifecycle; never compare `sub` alone across different issuers.

A user resource might look like:

```json
{
  "userId": "usr_01J9XYZ",
  "username": "an.nguyen",
  "displayName": "Nguyễn An",
  "email": "an@example.test",
  "emailVerified": true,
  "externalIdentities": [
    {
      "issuer": "https://identity.example.test",
      "subject": "ext_00421"
    }
  ]
}
```

`userId` is the internal ID published by the API under stability commitments. Email and username serve login/contact purposes with their own rules for changes, verification, and reuse. With OAuth/OIDC data, never infer access privileges from a display name or unverified email claimed by an untrusted system.

**Security:** Avoid `/users/{email}` paths when unnecessary, as emails in URIs end up in logs and browser history. When changing emails, verify ownership and ensure profile updates cannot become account-takeover vectors.

## 15. IDs, Business Codes, Idempotency Keys, and Correlation IDs Are Four Different Things

One order creation request can involve multiple identifiers:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: create-order-intent-0f6a8
Content-Type: application/json
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{
  "customerId": "c_17",
  "clientReference": "WEB-CART-771"
}
```

The server might return:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_01JABCD
Content-Type: application/json

{
  "id": "ord_01JABCD",
  "orderNumber": "000123",
  "clientReference": "WEB-CART-771",
  "status": "CREATED"
}
```

| Value | Role | Usage Rules |
|---|---|---|
| `id = ord_01JABCD` | Order resource identifier | Use for references, updates, event links, and canonical queries. |
| `orderNumber = 000123` | Business code for customers and documents | Look up by agreed scope, change policy, and reuse rules. |
| `clientReference` | Client/partner-supplied reference | Must know namespace; never assume globally unique or canonical ID. |
| `Idempotency-Key` | Identifies **one write intent** across retries | API defines scope, TTL, payload matching, and duplicate handling. |
| `traceparent` / correlation ID | Links observability telemetry across hops | Use for diagnostics; **never** substitute for authorization or idempotency. |

Each identifier serves a distinct purpose; **never use a trace ID as a deduplication key merely because it looks unique**. A retry can generate a new trace ID while needing the exact same idempotency key for the same business intent.

When a client loses a `201` response after server commit, it may not know `orderId`; thus it needs a key or client request ID persisted **before the first attempt** to look up and recover. Generating a new `clientReference` or `Idempotency-Key` on every retry increases the risk of duplicate orders.

## 16. Errors and API Responses When Codes Change or Become Invalid

Each lookup/operation needs consistent error codes. No single status code fits every case; align responses with endpoint semantics.

| Case | Possible Response | What Must Be Documented |
|---|---|---|
| GET by nonexistent ID | `404 Not Found` | May conceal existence per authorization policy. |
| GET by permanently deleted ID with known history | `410 Gone` if appropriate | Not every API is required to reveal prior existence. |
| GET by business code not found | `200` with empty list or `404` depending on endpoint style | Distinguish collection search from single-resource lookup. |
| Duplicate business code within uniqueness scope | `409 Conflict` | Authoritative constraint, preventing race conditions. |
| Syntactically invalid code | `400` or `422` per policy | Validation never coerces to a “close” code. |
| Ambiguous-scope code | `400`/`409` per contract | Never pick an entity arbitrarily. |
| PATCH code change with stale `If-Match` | `412 Precondition Failed` | Client reloads latest version before deciding. |
| Insufficient permission to change code | `403 Forbidden` | ID may be readable while code modification is denied. |
| Alias pointing to canonical URI | `303` or appropriate read-lookup redirect per contract | Never redirect write commands arbitrarily. |
| Downstream system not yet synced to new code | Reflect lag or undetermined state | Never alter authoritative ID/business truth due to stale replicas. |

For JSON errors, `application/problem+json` (RFC 9457) can include application error codes and actionable guidance. Never leak other tenants' codes, personal data, or internal mappings in error responses.

Example already-used code error:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/sku-already-used",
  "title": "SKU already used in this catalog",
  "status": 409,
  "detail": "Choose a different SKU for this tenant."
}
```

Never return another tenant's record to explain why a code collided unless the caller is authorized to view that data.

## 17. Designing a Verifiable Business-Code Change Workflow

Suppose a manager needs to change SKU from `SKU-BINH-500` to `SKU-URBAN-500` without corrupting historical orders.

An illustrative workflow:

1. **Verify identity and permissions:** caller is authorized to modify SKUs within that catalog/tenant.
2. **Identify by canonical ID:** request targets `productId`, not the old name or old SKU.
3. **Verify version:** client sends `If-Match` or equivalent condition to avoid updating stale data.
4. **Validate new code:** syntax, scoped uniqueness, and non-reuse rules.
5. **Commit change and history:** authoritative source updates the SKU, saves version/audit record and alias (if policy allows).
6. **Emit change:** use event/outbox or reliable sync carrying `productId` and version so downstream systems update.
7. **Reconcile:** verify WMS/OMS mappings and search indexes; alert on persistent drift.
8. **Preserve document snapshots:** retain purchase-time SKU/name if historical contracts require it.

Example code-change request using a request resource:

```http
POST /v1/products/prod_01J8X4M8/sku-change-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: change-sku-prod-01J8X4M8-req-17

{
  "newSku": "SKU-URBAN-500",
  "reason": "CATALOG_REBRANDING"
}
```

If approval or async sync is needed, the server can return `202 Accepted` with a tracking URI per **contract conventions**; if updating directly via conditional PATCH, document success status and the new validator. Do not assume every SKU change requires POST: choose the operation based on business lifecycle and audit/approval needs.

```mermaid
flowchart LR
    A[User requests SKU change] --> B[Catalog checks permissions and uniqueness]
    B --> C{Valid?}
    C -- No --> D[Return error, no change]
    C -- Yes --> E[Commit new SKU + audit + version]
    E --> F[Publish event by productId]
    F --> G[OMS keeps old snapshot, updates current ref]
    F --> H[WMS updates mapping]
    F --> I[Search index updates read data]
    G --> J[Reconcile lag and conflicts]
    H --> J
    I --> J
```

## 18. Contract Testing Checklist

Do not check only that a JSON response contains `id`, `sku`, and `displayName`. Tests must verify **identity continuity**, uniqueness, authorization, and source-system state as data mutates.

| Scenario | What to Prove |
|---|---|
| `displayName` changed | `productId` and order links stay intact; UI reflects new name per cache policy. |
| SKU changed | ID stays unchanged, new SKU valid, old SKU follows alias policy, event carries correct version. |
| Two products share a name | Search can return both; write commands require exact ID. |
| Two external systems share an `externalId` | Mapping by `system/tenant` prevents cross-contamination. |
| Code with leading zeros | `000845` is not parsed as number `845`; round-trip preserves string intact. |
| Numeric ID exceeding `2^53 - 1` | Clients do not round when contract uses string. |
| Case, Unicode, whitespace in codes | Normalized/compared per contract; no unintended duplicates. |
| Two concurrent requests claim the same new SKU | Only one succeeds within the uniqueness scope. |
| Lookup by old code after change | Lookup/alias returns right entity or expired status per contract. |
| Previously used code reissued | Historical records are never misattributed to the new entity. |
| Merging two customers | Canonical ID, aliases, old orders, audits, and permissions stay consistent. |
| Slow downstream replica | Mappings are not lost; clients see freshness and can reconcile. |
| User from another tenant knows `productId` | Cannot read/write unauthorized data if attributes are tenant-scoped. |
| URL contains code with `/` or `#` | Encoding and routing do not alter target resource unexpectedly. |
| `201` response lost | Retrying with same idempotency key does not duplicate entity; result is retrievable. |
| Code change with stale `If-Match` | Rejected by precondition; newer version not overwritten. |
| Code-change event replayed/out-of-order | Consumer deduplicates and checks version; does not revert code to old state. |
| Localized names | API/UI returns right language or fallback; labels never used as keys. |
| Schema changes meaning of `sku` | Versioning/contract tests catch impacted clients. |

### 18.1. Testing over HTTP

```bash
# Retrieve by canonical identifier
curl -i -H 'Accept: application/json' \
  'https://api.example.test/v1/products/prod_01J8X4M8'

# Look up business code within published API scope
curl -i -H 'Accept: application/json' \
  'https://api.example.test/v1/products?sku=SKU-URBAN-500'
```

`example.test` is an illustrative domain, not a live API. In real environments, include authentication per policy and correlate logs/traces. There is no need to use real personal data to test duplicate codes or unguessable IDs.

## 19. Case Study: Syncing Catalog with Warehouse and Marketplace

A business operates Catalog, WMS, and Marketplace:

- Catalog issues stable `productId` values like `prod_01J8X4M8`.
- WMS uses `externalId = "000845"` in namespace `WMS-SEA`.
- Marketplace uses `externalId = "845"` in namespace `MP-VN`.
- Catalog currently has SKU `SKU-BINH-500` and Vietnamese display name `Bình giữ nhiệt 500 ml`.
- The product team wants to change SKU to `SKU-URBAN-500` and display name to `Bình giữ nhiệt Urban 500 ml`.
- Some old orders were recorded while the old SKU was active.
- One team member proposes using `displayName` as the sync key because buyers can read it easily.
- Another service proposes converting all `externalId`s to integers to “save space”.

**Questions:**

1. Identify the canonical identifier, business code, external references, and display value; do they share the same uniqueness scope?
2. Why are both proposals—using `displayName` and casting `externalId` to integers—dangerous?
3. Design a `ProductResponse` representation and mapping schema between Catalog and WMS/Marketplace.
4. When changing SKU, which fields should the event carry so downstream systems update the right product?
5. Should historical orders preserve purchase-time SKU/name, use current name, or both? Explain based on business requirements.
6. When an older event `version=11` arrives after `version=12`, what should the consumer do?
7. If two users concurrently request the same new SKU, what mechanism guarantees uniqueness?
8. If one day Catalog must merge two product IDs, what should the API do with old URIs and mappings?
9. What security tests are needed when looking up products by code across two different tenants?

**Suggested Solutions:**

- **(1)** `productId` is the Catalog identifier; `sku` is the business product code; `displayName` is a label; external references must include `system`/`tenant`. Each has its own scope and lifecycle.
- **(2)** Names can duplicate, change, and be localized; casting `"000845"` to `845` strips leading zeros and can collide with codes from other namespaces.
- **(3)** Use canonical `id`/`productId`, `sku`, `displayName`, and a list `externalReferences: [{system, tenantId, externalId}]`. Schemas document uniqueness and lifecycle in the contract; backends enforce constraints.
- **(4)** Event includes `eventId`, `productId`, `version`, `oldSku`, `newSku`, timestamp, and issuer; consumers handle duplicates and ordering.
- **(5)** Store snapshot `skuAtPurchase` and `nameAtPurchase` to protect history; optionally display current name alongside for clear UI needs.
- **(6)** Never overwrite newer versions with old events; ignore or reconcile per ordering/version policy.
- **(7)** Unique constraint or suitable transaction at the authoritative source, combined with `409` errors and concurrency condition checks.
- **(8)** Define canonical ID, alias/tombstone/redirect, audit, and relationship migration per business rules; never merge solely by matching names.
- **(9)** Enforce tenant authorization on both lookups and canonical URIs; never treat unguessable IDs as proof of permission or leak another partner's mappings.

**Extension exercise:** Build a matrix of `field name – purpose – issuer – uniqueness scope – mutability – reusability – sync mechanism – testing approach` for `productId`, `sku`, `displayName`, `externalId`, `orderNumber`, and `idempotencyKey`.

## 20. Takeaways

**Identifiers, business codes, and display labels cannot substitute for one another merely because all are typed as `string`.** Identifiers keep reference relationships stable; business codes have dedicated uniqueness, validity, and change policies; names/labels serve users and may duplicate, change, or be localized.

A durable integration API must publish **what each identifier denotes, who issues it, where it is unique, whether it can change/be reused, and what happens to legacy references**. When integrating multiple systems, store external IDs with namespaces, retain historical snapshots when required, handle versioned code-change events, enforce authorization, and never assume a timeout means a request was not executed. Embedding these rules in schemas, URIs, and error flows eliminates implicit dependencies and allows systems to evolve independently without corrupting data.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (resource identification, methods, statuses, and validators); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (URIs, percent-encoding, and URI references); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) (schema structure and constraints); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (HTTP contract description); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (error representation).
