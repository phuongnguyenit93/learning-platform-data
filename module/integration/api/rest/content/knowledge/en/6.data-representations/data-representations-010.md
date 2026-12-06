# Field Naming Conventions, Nested Structures, and Representing Relationships

A REST API must help clients understand what field names mean, which resource a nested object belongs to, and how to access related data. Syntactically valid JSON alone is not enough to build an easy-to-use, stable contract.

In the `INTEGRATION_API_REST` module, this lesson focuses on the data representation contract between client and server. Examples use an order system and can be implemented with Java/Spring or equivalent technologies. REST does not mandate JSON, `camelCase`, or a single way to represent relationships. The choices below are conventions of the example API, which must be published in contract documentation.

After this lesson, you will be able to name fields consistently; distinguish nested values from independent resources; choose among IDs, summaries, and links; design requests and responses separately; and identify structural changes that can break clients.

## 1. Public representations are not storage structures

A resource is a concept exposed by the API, such as an order at `/orders/ord_8f2`. The returned JSON is a representation of the resource at read time. It does not have to mirror a database record or an ORM object.

For example, a table may have `order_id`, `customer_fk`, `created_at`, and `risk_score`. The API can expose `id`, a `customer` object, `createdAt`, while omitting the risk score. Renaming a database column does not need to force clients to change code if the API contract remains unchanged.

| Aspect | Internal structure | API contract |
| --- | --- | --- |
| Names | Follow database or code conventions | Follow concepts clients use |
| Relationships | Foreign keys, join tables, object references | IDs, summaries, links, or collections |
| Properties | May include sensitive operational data | Expose only fields in the contract and permitted to read |
| Changes | Driven by implementation needs | Must evaluate client compatibility |

Having a large relationship graph in the domain model does not mean responses must contain the entire graph. Every representation needs an intentional data boundary.

## 2. Field naming conventions

### 2.1. Pick one casing style

The example API uses `camelCase` for JSON fields:

```json
{
  "id": "ord_8f2",
  "customerId": "cus_42",
  "createdAt": "2026-11-17T08:30:00Z",
  "totalAmount": "500000",
  "currency": "VND"
}
```

An API may use `snake_case` if that is the shared convention. What matters is applying it consistently across requests, responses, and child objects. Avoid mixing `customer_id`, `createdAt`, and `TotalAmount` within a representation.

JSON names do not have to match Java property names. If they differ, map explicitly in DTOs or converters. Never let renaming an internal property accidentally change the public contract.

### 2.2. Name by business meaning

| Purpose | Suggested name | Name to avoid | Reason |
| --- | --- | --- | --- |
| Current resource identifier | `id` | `pk`, `rowKey` | Avoid tying clients to storage mechanisms |
| Reference by identifier | `customerId` | `customer` as an unexplained string | Distinguish IDs from objects |
| Related object | `customer` | `customerDataObject` | Use domain nouns |
| Collection | `items`, `members` | `itemListArray` | Plural names already convey a collection of elements |
| Multi-value state | `status` | `isDone` | Booleans cannot express multi-step workflows |
| Action capability | `canCancel` | `flag1` | Expresses what the client needs to know |
| Timestamp | `createdAt`, `expiresAt` | `date`, `time` | Distinguish events and value types |
| Quantity with fixed unit | `timeoutSeconds` | `timeout` | Prevent clients from guessing units |

Short names are helpful only when still clear. `amount` inside a `price` object may be clear enough; at the root level with multiple fees, it usually needs a more specific name.

For booleans, choose `active`, `hasAttachments`, or `canCancel` by meaning rather than forcing an `is` prefix on every field. Avoid double negatives like `isNotDisabled`. Distinguish stored state from current action permission: `canCancel` may depend on the caller, permissions, and order state. The server must still re-validate when receiving a cancel request.

### 2.3. Names must pair with types, units, and value ranges

- **ID:** this lesson uses opaque strings; clients store and send them back without parsing prefixes to infer business logic or performing arithmetic. This is a contract choice, not a REST requirement. Hard-to-guess IDs do not replace authorization checks.
- **Timestamp:** use strings with UTC or offset, such as `2026-11-17T08:30:00Z`. Distinguish from calendar dates like `deliveryDate: "2026-11-20"`, which do not identify a timezone-bound instant.
- **Money:** specify unit and precision. For example, use decimal string `"500000"` with `currency: "VND"`. Another API may choose minor-unit integers, provided it publishes interpretation rules and bounds.
- **Business status:** describe the value set such as `pending`, `confirmed`, `cancelled`; avoid forcing clients to guess internal numeric codes.
- **Quantity:** specify valid range, such as `quantity` being a positive integer in line-item creation requests.

Never change IDs from strings to numbers or money from strings to JSON numbers merely because sample values look equivalent. Clients may have generated types, validation, and storage per the old contract.

## 3. Absent fields, `null`, and empty arrays

These three representations do not automatically carry the same meaning:

```json
{}
```

```json
{
  "deliveryInstructions": null
}
```

```json
{
  "deliveryInstructions": "Call before delivery"
}
```

In this example's default response, `deliveryInstructions` is always present; `null` means no delivery instructions yet. If field selection is supported, it may be absent because the client did not request it. Documentation must distinguish the two cases.

Required presence and nullability are two independent questions. A field can be required to appear while permitting `null`.

For collections included in a response, use an empty array to represent zero elements:

```json
{
  "attachments": []
}
```

If a collection has not been loaded or is represented only by a link, do not use `[]` as a placeholder for loaded-and-empty data. Clients might misread it as having no attachments. Fields omitted due to access rights also need clear rules; avoid leaking sensitive information merely through whether a field is present.

### Semantics in partial updates

With JSON Merge Patch and media type `application/merge-patch+json`, omitted properties are left unchanged; properties with `null` request removing the property from the target document. The API must validate operations against resource rules, such as rejecting removal of required fields. If storing an explicit `null` with its own meaning is needed, choose an update format capable of expressing it.

If using dedicated update DTOs over `application/json`, define the API's own semantics. Do not assume every `PATCH` request follows JSON Merge Patch. A Java DTO with only a `String` field receiving `null` is usually insufficient to distinguish an omitted property from an explicitly sent `null`; binding must preserve presence when the domain needs to distinguish them.

## 4. When should objects be nested?

Nesting objects is helpful when a group of properties forms a cohesive concept:

```json
{
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine1": "12 Duong A",
    "locality": "Khu vuc B",
    "countryCode": "VN"
  }
}
```

In this example, `shippingAddress` is a snapshot of the address belonging to the order at placement time. A customer editing their profile address later does not automatically alter a confirmed order's shipping address.

Compared to flat fields like `shippingRecipientName`, `shippingAddressLine1`, `shippingLocality`, a nested object preserves semantic grouping and avoids repeated prefixes. However, adding nesting layers purely for structure can make clients harder to work with:

```json
{
  "order": {
    "details": {
      "information": {
        "shipping": {
          "address": {
            "addressLine1": "12 Duong A"
          }
        }
      }
    }
  }
}
```

Layers like `details` and `information` add no business concept. If the representation is already an order, there is no need to wrap it in `order` unless that envelope serves a defined purpose, such as holding out-of-resource metadata.

There is no universal maximum depth for all APIs. Evaluate:

1. Does each layer represent a concept clients understand?
2. Does the child object depend on the parent's lifecycle, or is it managed independently?
3. Will payloads grow sharply as relationships grow?
4. Do clients actually consume deeply nested layers?
5. Do updates, authorization, and caching for child data need separation from the parent?

## 5. Distinguish values, snapshots, and related resources

An object appearing inside JSON is not enough to conclude it is an independent resource.

| Data kind | Example | Contract characteristics |
| --- | --- | --- |
| Value owned by resource | Package dimensions | Needs no separate ID or URI |
| Business snapshot | Confirmed shipping address | Preserves historical data as of a defined time |
| Summary of another resource | Customer inside order response | Has its own ID; contains only a subset of fields |
| Child resource | Order line item | May have an order-scoped ID and operations via child URI |
| Related collection | Payment history | Can be large; needs dedicated endpoint and pagination |

In the illustrative contract, `customer.displayName` reflects the current name the caller is permitted to see when reading the order, not the historical name printed on an invoice. If a historical name is needed, use a dedicated field such as `billingCustomerName` and document the snapshot timing.

A product's current name and its name at purchase time can also differ. An unexplained `name` field leaves clients unsure whether data can change after order completion. Model current display needs and historical retention needs explicitly.

## 6. Three ways to represent relationships

### 6.1. Include only the ID

```json
{
  "id": "ord_8f2",
  "customerId": "cus_42"
}
```

This approach is compact and typically suits create or relationship-update requests. Clients rely on docs or endpoint conventions to fetch the corresponding customer.

It fits well when clients already have related data or need only the identifier. On the flip side, a screen showing names of many customers might trigger extra requests if the API lacks an appropriate bulk/summary mechanism.

For polymorphic relationships pointing to multiple resource types, a bare ID alone may be insufficient. The contract needs a resource type or resolvable link; never force clients to infer types from ID prefixes.

### 6.2. Embed a summary

```json
{
  "id": "ord_8f2",
  "customer": {
    "id": "cus_42",
    "displayName": "Nguyen An"
  }
}
```

Summaries serve common display needs without fetching the full profile. Documentation should define a schema such as `CustomerSummary` with clear fields and presence rules.

Avoid making `customer` a string in some endpoints/parameters and an object in others without an explicit union contract. Keep the object type consistent, or separate `customerId` and `customer` with distinct purposes.

Embedding a summary does not mean clients can edit the customer by sending that object back to an order update endpoint.

### 6.3. Provide links

```json
{
  "id": "ord_8f2",
  "_links": {
    "self": {
      "href": "/orders/ord_8f2"
    },
    "customer": {
      "href": "/customers/cus_42"
    }
  }
}
```

Links indicate where to access related resources. `_links` here is a convention of the example API; using this key alone does not make an API compliant with a specific hypermedia standard. When adopting an existing standard, follow its exact structure and media type.

`href` values starting with `/` in this lesson are URI-references resolved against the API origin. Absolute URIs may be published when needed, provided link resolution rules are consistent.

Clients should treat URLs as opaque targets to follow rather than parsing path segments to infer internal relationships. URLs do not replace authorization: accessing `/customers/cus_42` must still check the caller's permissions.

### 6.4. Combine deliberately

A response can both embed a summary for display and provide links to fetch additional data.

| Need | Typically suitable choice | What must be documented |
| --- | --- | --- |
| Assign customer to new order | `customerId` in request | Existence, access rights, and assignment rules |
| Show customer name on order page | `customer` as summary | Current name vs. snapshot |
| Open customer details | `customer` link | Target endpoint has its own permissions and contract |
| Read all payments | Collection link | Pagination and payload bounds |
| Represent confirmed shipping address | Nested snapshot object | Does not change with profile address |

There is no need to publish `customerId`, `customer.id`, and multiple redundant URLs simultaneously just in case. When values repeat, designate the canonical source and keep them consistent.

## 7. Collections and relationship cardinalities

### 7.1. Bounded one-to-many

Line items can be embedded when counts have reasonable business bounds and clients need them to read an order:

```json
{
  "id": "ord_8f2",
  "items": [
    {
      "id": "line_1",
      "product": {
        "id": "prd_17",
        "name": "Binh giu nhiet"
      },
      "quantity": 2,
      "unitPriceAmount": "250000"
    }
  ],
  "currency": "VND"
}
```

Unit prices here share the order-level `currency`. If multiple currencies are allowed in one order, this convention is insufficient; currency must appear at the appropriate scope.

Line items carry a stable `id` within the order. Never use array index as an identifier because inserting or reordering elements shifts indices. If element order carries business meaning, publish the ordering rule or a dedicated `position` field.

### 7.2. Large or unbounded collections

Event histories, comments, or payments grow over time. Embedding them all in every response makes network payloads and query costs hard to control. Links can be used instead:

```json
{
  "id": "ord_8f2",
  "_links": {
    "payments": {
      "href": "/orders/ord_8f2/payments"
    }
  }
}
```

The collection endpoint defines its own pagination and ordering. If `paymentCount` is exposed, state what scope it counts, as of when, and whether it respects the same visibility permissions as the collection.

A preview array of a few elements must not be presented as the entire collection. Field names and metadata must inform clients that the data is partial and provide a way to read further.

### 7.3. Many-to-many with attributes of its own

A user can belong to multiple groups, with a role and join date for each membership. This is more than a `groupIds` array:

```json
{
  "id": "mem_91",
  "user": {
    "id": "usr_12"
  },
  "group": {
    "id": "grp_7"
  },
  "role": "editor",
  "joinedAt": "2026-11-01T09:00:00Z"
}
```

`membership` can be modeled as a resource when it needs its own identity, role updates, authorization, or independent lifecycle. Decide based on domain operations and client needs rather than copying join tables mechanically.

### 7.4. Optional relationships

An unassigned order can use:

```json
{
  "id": "ord_8f2",
  "assignee": null
}
```

When assigned, `assignee` is a summary object. Docs must specify that `null` means unassigned, rather than unloaded or unauthorized to view. If those states require different client handling, do not collapse them into one ambiguous value.

## 8. A complete response

Default representation of an order in the example API:

```json
{
  "id": "ord_8f2",
  "status": "confirmed",
  "customer": {
    "id": "cus_42",
    "displayName": "Nguyen An"
  },
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine1": "12 Duong A",
    "locality": "Khu vuc B",
    "countryCode": "VN"
  },
  "deliveryInstructions": null,
  "items": [
    {
      "id": "line_1",
      "product": {
        "id": "prd_17",
        "name": "Binh giu nhiet"
      },
      "quantity": 2,
      "unitPriceAmount": "250000"
    }
  ],
  "totalAmount": "500000",
  "currency": "VND",
  "createdAt": "2026-11-17T08:30:00Z",
  "_links": {
    "self": {
      "href": "/orders/ord_8f2"
    },
    "customer": {
      "href": "/customers/cus_42"
    },
    "payments": {
      "href": "/orders/ord_8f2/payments"
    }
  }
}
```

Raw JSON alone does not express the full contract. Also publish:

- `customer` and `product` are summaries of independent resources, not full records.
- `shippingAddress` is a snapshot stored with the order; profile edits do not retroactively update it.
- `items` is the complete collection within the API's line-item cap; line IDs only need uniqueness within the parent order.
- `unitPriceAmount` is the locked-in price; `product.name` in this example is the current name. Historical naming requires a dedicated snapshot field.
- `deliveryInstructions` is required to be present in the default representation while allowing `null`.
- `totalAmount` is computed by the server. The example has no fees or discounts, so total equals twice the unit price.
- Monetary fields are decimal strings in the same `currency`, not JSON floating-point numbers.
- The customer link must point to the exact ID in the summary; payments are read via a separate collection.

Put field names, types, required fields, nullability, array bounds, and schemas like `CustomerSummary` in OpenAPI or equivalent docs. Describe snapshot semantics, read timing, and total calculation in prose. Declaring type `object` alone is insufficient for a clear contract.

## 9. Requests and responses have different responsibilities

The response above is not a template for clients to send back verbatim when creating an order. A create request may contain only:

```http
POST /orders
Content-Type: application/json
```

```json
{
  "customerId": "cus_42",
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "addressLine1": "12 Duong A",
    "locality": "Khu vuc B",
    "countryCode": "VN"
  },
  "items": [
    {
      "productId": "prd_17",
      "quantity": 2
    }
  ]
}
```

`customerId` and `productId` are references the client proposes using. The server checks existence, access rights, active status, and business constraints—not merely string syntax.

In this operation, the server determines `id`, `createdAt`, locked prices, and `totalAmount`. The API needs an explicit policy for out-of-contract input fields: reject or handle per published rules. Separate input DTOs prevent accidentally letting clients overwrite internal attributes.

Never treat nested objects as cascading update instructions. If an order endpoint accepted `customer.displayName`, clients would need to know whether it renames the customer. A more controllable design accepts only order-owned values and mutable references on the order endpoint; edit customer profiles through their own operations with their own permission checks.

Collection update semantics must also be clear. An `items` array can mean replace all, append, or patch items by ID. JSON shape alone does not determine behavior or idempotency. The contract must state how items are matched, replacement scope, and how omitted items are handled.

## 10. Mapping DTOs in Java/Spring

Do not return ORM entities directly with graphs like `Order → Customer → Orders → Customer ...`. Graph serialization risks infinite loops, unintended queries, or leaking out-of-contract fields. Loop-breaking annotations alone do not design an API boundary.

The example below uses Java records and Jackson to describe the response, not an entity:

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.OffsetDateTime;
import java.util.List;

record CustomerSummary(String id, String displayName) {}
record ProductSummary(String id, String name) {}

record ShippingAddressResponse(
    String recipientName,
    String addressLine1,
    String locality,
    String countryCode
) {}

record OrderItemResponse(
    String id,
    ProductSummary product,
    int quantity,
    String unitPriceAmount
) {}

record LinkResponse(String href) {}

record OrderLinks(
    LinkResponse self,
    LinkResponse customer,
    LinkResponse payments
) {}

@JsonInclude(JsonInclude.Include.ALWAYS)
record OrderResponse(
    String id,
    String status,
    CustomerSummary customer,
    ShippingAddressResponse shippingAddress,
    String deliveryInstructions,
    List<OrderItemResponse> items,
    String totalAmount,
    String currency,
    OffsetDateTime createdAt,
    @JsonProperty("_links") OrderLinks links
) {}
```

Implementation practices to preserve:

1. Application layer or mapper builds DTOs from authorized data after permission checks. Serializers should not traverse arbitrary ORM relations.
2. `@JsonProperty("_links")` maps Java field `links` to the public JSON key.
3. Timestamp serialization must output the committed string format. Choosing `OffsetDateTime` alone does not guarantee JSON format if mapper settings change.
4. The include annotation signals intent to retain `deliveryInstructions` even when `null`; actual JSON tests are still needed when custom configurations or serializers exist.
5. Build monetary fields from exact decimal types like `BigDecimal` under clear scale rules, then format strings per contract; avoid computing money with `double`.
6. `items` is a list loaded within authorized scope; never return `null` when the contract mandates an array.

Order creation requests need separate DTOs such as `CreateOrderRequest` and `CreateOrderItemRequest`. They do not include server-managed fields simply because the response does. Input validation and relationship authorization must happen before persisting data.

## 11. Relationship expansion and representation freshness

Some APIs support bounded expansion:

```http
GET /orders/ord_8f2?expand=items.product
```

`expand` is a custom parameter of this example API, not a built-in REST syntax. If supported, publish:

- Valid expansion paths and error responses for unsupported values.
- Maximum depth, item count, and cost limits.
- Which fields are added and whether existing types remain stable.
- Required permissions for expanded resources and fields.
- Behavior when related data is deleted or unauthorized.

You can keep `product` as a summary and add `productDetails` with its own schema, or keep the base object structure and append documented fields. Avoid changing `product` from a string into an object solely when a parameter is passed if that forces clients to handle unexpected type shifts.

If an order response embeds the customer's current name, a customer rename changes the order representation even if the order record did not change. ETags or freshness checks must reflect the data actually included in the representation. Checking only the order's `updatedAt` timestamp can cause the server to validate a cache as fresh while embedded data has changed.

Application caches must also isolate representation choices like `expand`, field selection, and user scope when content depends on permissions. This is a consequence of the data contract, not just query optimization.

## 12. Contract changes and compatibility

| Change | Client risk | Handling approach |
| --- | --- | --- |
| `customerId` to `customer.id` | Access path changes | Keep old contract during transition or release new contract version |
| `items: []` to `items: null` | Array iteration code can fail | Keep published array rule |
| String ID to number | Type mismatch or precision loss | Keep public ID type stable |
| String money to JSON number | Decoders and arithmetic change | Introduce new field or contract version when needed |
| Snapshot to live current data | Historical meaning shifts | Use a separately named and documented field |
| Making previously optional input required | Old requests get rejected | Reasonable default or migration plan |

Adding response fields is usually compatible if clients ignore unknown fields, though clients with closed schemas or strict decoders can still fail. Adding enum values can also break clients using closed value sets.

Specify how unknown fields and values are handled, and test against actual clients. Keeping the URI unchanged does not guarantee compatibility if structure or data semantics changed.

## 13. Common mistakes and fixes

### Returning entities directly and patching gradually with annotations

Symptom: adding an ORM relationship automatically introduces a new object in responses; renaming a Java property changes a JSON key. Define the public schema, create DTOs, and map explicitly. Annotations serve the chosen contract.

### Unbounded bidirectional nesting

Symptom: `order.customer.orders[0].customer...` or payloads growing unboundedly on real data. Choose one bounded nesting direction; use summaries or links for the reverse direction. A customer's orders belong in a scoped, paginated collection.

### One field taking multiple undocumented shapes

Symptom: `customer` is sometimes a string, sometimes an object or array. Keep types stable. If a domain genuinely needs a union type, document its variants and discriminator in the schema; do not emit multiple shapes merely for serialization convenience.

### Treating a preview as the whole collection

Symptom: response includes five comments without indicating more exist. Publish completeness, pagination metadata, or continuation links; do not lead clients to mistake truncated data for complete data.

### Accepting an entire nested object for updates

Symptom: clients do not know whether editing a customer name inside order JSON updates the customer profile. Define DTOs per operation; separate changing relationships, editing order-owned values, and updating independent resources, each with matching permissions and rules.

## 14. Practice exercise

Design `/projects/{projectId}` with these requirements:

- A project has a name, owner, and creation date.
- A project owns a storage-limit configuration.
- Members have roles and join dates; the collection can be very large.
- An overview page needs only the owner's name and the count of members the caller is permitted to see.
- Ownership can be transferred with sufficient permissions, without editing the new owner's profile through the project request.

Tasks:

1. Write the default response; classify value objects, summaries, and independent relationships.
2. Choose how to represent members and explain the decision to embed or link.
3. Write the ownership transfer request; identify non-updatable fields and relationship checks needed.
4. Define an absent-owner relationship if the domain allows that state.
5. Name one compatible change and one change requiring a client migration plan.

One approach is `owner` as a summary, `storagePolicy` as a value object, `visibleMemberCount` with clear permission scope, and a link to `/projects/{projectId}/memberships`. The ownership transfer request takes `ownerId`; the server verifies permissions, eligibility of the new owner, and transfer rules. If the domain requires an owner, do not add a `null` state just to make JSON more flexible.

## 15. Design self-check

Before handing off a schema, verify:

- Are names, types, units, and business semantics consistent?
- Are required presence and nullability separated?
- Is each collection complete, a preview, or a page; how do clients tell?
- Is each nested object a value, snapshot, summary, or independent resource?
- Are snapshot timing and live read timing clear?
- Does the structure avoid cycles and unbounded payload growth?
- Do clients have a path to read related data when summaries are insufficient?
- Do requests scope strictly to the operation and writable fields?
- Are permissions checked on the primary resource, relationships, and embedded fields?
- Do changes in related data affect freshness and caching?

When implementing, useful contract tests include: checking actual JSON keys and types; nullable required fields stay present; empty collections remain arrays; summaries leak no sensitive fields; links and IDs target the same resource; requests cannot overwrite server-managed fields; relationship types remain stable when expansion is enabled.

Naming conventions create consistency, nesting boundaries create meaning, and relationship representations determine how clients read and act on related data. Those decisions belong in the contract and examples rather than forcing clients to guess from incidental payloads.
