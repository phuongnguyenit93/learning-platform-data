# Arrays, Nested Elements, and Optional Data in the DSL

## 1. Objectives and Scope

Most JSON APIs do not return only flat objects. An order-listing response may contain an `orders` array; each order contains an `items` array; each item has `price`, `attributes`, and `discounts` objects; fields such as `note`, `trackingCode`, or `promotion` may be absent, `null`, or carry concrete values. A seemingly small change — such as `items` turning from array to object, `quantity` turning from integer to string, or dropping a field consumers rely on — can break integration even while HTTP status stays 200.

In **HTTP Contract DSL**, we must express the exact structures consumers depend on while avoiding locking meaningless values. If tests compare an entire large JSON sample verbatim, the provider can become locked to exact element counts, order, or fixture IDs. If tests check only that the response is JSON, nested structural bugs can slip past.

This lesson belongs to the **HTTP Contract DSL** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module covers practicing contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract (SCC), from consumer interactions to provider verification, stub generation, versioning, data isolation, and CI/CD.

The focus is expressing **arrays, nested objects, and optional data** in Spring Cloud Contract **Groovy HTTP DSL**, combining JSONPath matchers, request/response examples, fixture data, and compatibility thinking. Pact JVM examples are used for comparison where helpful; do not mix Pact APIs with SCC.

After this lesson, you can:

1. Represent arrays of primitives, arrays of objects, objects inside arrays, and multi-level nested arrays.
2. Use JSONPath to check fields buried deep inside JSON structures.
3. Choose equality, type, regex, and element-count constraints per consumer need.
4. Distinguish absent fields, `null`, empty strings, empty arrays, and empty objects.
5. Design separate interactions when fields may appear or be absent.
6. Write consumer/provider tests for Spring/Jackson without depending on random data.
7. Detect breaking changes in nested JSON before deployment.

## 2. Running Problem: Order Response

`order-service` provides the endpoint:

~~~http
GET /api/orders/ORD-TEST-1001 HTTP/1.1
Accept: application/json
~~~

Response:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "status": "CONFIRMED",
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "price": {
        "amount": 125000,
        "currency": "VND"
      },
      "attributes": {
        "color": "blue",
        "size": "M"
      }
    },
    {
      "sku": "SKU-456",
      "quantity": 1,
      "price": {
        "amount": 89000,
        "currency": "VND"
      },
      "attributes": {}
    }
  ],
  "shipping": {
    "method": "STANDARD",
    "trackingCode": null
  },
  "appliedCoupons": [],
  "note": "Deliver during business hours"
}
~~~

Here there are at least six layers of commitments that may matter:

- **`items`** must be an array, not an object or JSON string.
- Each **`items[*]`** is an object containing `sku`, `quantity`, and `price`.
- **`price.amount`** is numeric; `price.currency` carries unit meaning.
- **`attributes`** is an object; on the second item it is empty.
- **`appliedCoupons`** is an empty array, distinct from an absent field.
- **`trackingCode`** is `null`; `note` is an optional field depending on API design.

Do not assume every consumer needs all six. `checkout-service` might read only `items` and totals; `shipping-ui` might need `trackingCode`. Contracts should reflect real consumer needs rather than blindly mirroring provider DTOs.

## 3. Distinguish JSON Structure from Data Meaning

| Component | JSON structure | Contract question |
| --- | --- | --- |
| `items` | Array | Can it be empty? Must there be at least one element? |
| `items[0]` | Object | Which fields are required by the consumer? |
| `items[0].sku` | String | Any string or `SKU-...` pattern needed? |
| `items[0].quantity` | Number | Integer or decimal? Must it exceed 0? |
| `items[0].price` | Object | Does it have `amount` and `currency`? |
| `items[0].price.currency` | String | Any string or strictly `VND`? |
| `shipping.trackingCode` | Null/String/Missing | Which states are valid and how does consumer handle them? |
| `appliedCoupons` | Array | Does empty mean no coupons or did provider drop the field? |

Type matchers check only types, not all business rules. For example, `quantity = -1` is still an integer; `currency = "ABC"` is still a string. When consumers depend on value domains, add suitable matchers/validators or supplementary logic tests.

## 4. Basic Spring Cloud Contract Groovy DSL Syntax

Example contract source for `order-service`:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name "getConfirmedOrder"
    description "Fetch confirmed order including item list"

    request {
        method GET()
        urlPath("/api/orders/ORD-TEST-1001")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-TEST-1001",
            status: "CONFIRMED",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

In Groovy, square brackets can represent either a **list** or a **map** depending on syntax. In the body above:

- `items: [ ... ]` creates a list.
- Inner `[sku: ..., quantity: ...]` creates a map/object.
- `body(...)` uses named arguments to describe the top-level JSON object.

Read nesting carefully; writing `items: [sku: "SKU-123"]` creates a **map**, not a list of one map. A difference of just two characters changes the JSON type the consumer receives.

### Comparing Both Structures

Wrong if the contract expects an array:

~~~groovy
body(
    items: [sku: "SKU-123", quantity: 2]
)
~~~

Conceptual result:

~~~json
{
  "items": {
    "sku": "SKU-123",
    "quantity": 2
  }
}
~~~

Right when the contract expects an array:

~~~groovy
body(
    items: [
        [sku: "SKU-123", quantity: 2]
    ]
)
~~~

Result:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

## 5. Declaring Arrays of Primitive Values

Arrays do not have to contain objects. An API may return tags, supported currencies, or IDs:

~~~json
{
  "tags": ["priority", "fragile"],
  "retryDelaysSeconds": [1, 2, 5],
  "eligible": [true, false]
}
~~~

DSL declaration:

~~~groovy
body(
    tags: ["priority", "fragile"],
    retryDelaysSeconds: [1, 2, 5],
    eligible: [true, false]
)
~~~

Distinguish:

- An array of strings only versus an array containing numbers.
- Integer `2` versus string `"2"`.
- Ordered array versus a set unordered in business semantics.
- Empty array `[]` versus an absent field.

If the consumer treats `tags` as an unordered set, locking the example order can make the contract overly brittle. Ordering, element count, and type rules must be chosen based on consumer needs and matcher support in your SCC version.

## 6. Arrays of Multiple Objects

~~~groovy
Contract.make {
    name "listOrderItems"
    description "Order can contain multiple items"

    request {
        method GET()
        urlPath("/api/orders/ORD-TEST-1001/items")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            items: [
                [sku: "SKU-123", quantity: 2],
                [sku: "SKU-456", quantity: 1]
            ]
        )
    }
}
~~~

This example has **two objects**. Without adding suitable matching rules, generated tests may require those exact values, elements, or sizes per the toolchain's default DSL behavior. Do not assume a two-element array example automatically means the provider can return any number of elements.

### When to Keep a Fixed List?

A fixed list fits when the contract genuinely commits to those exact elements, e.g., an endpoint listing two predefined configuration states. It does not fit when the endpoint returns a list of orders depending on database contents.

For dynamic data, use:

- Short yet meaningful examples.
- Matchers for field types and formats.
- Element-count constraints if needed by consumers.
- Provider-side fixtures creating matching data conditions.

## 7. Objects Nested Inside Objects

Suppose each item has `price`, and `price` has `currency`:

~~~json
{
  "sku": "SKU-123",
  "price": {
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Groovy DSL:

~~~groovy
body(
    sku: "SKU-123",
    price: [
        amount: 125000,
        currency: "VND"
    ]
)
~~~

Here `price` is a **map**, not an array. Mistakenly writing `price: [[amount: ...]]` turns `price` into an array of one object, breaking Java consumer DTOs like:

~~~java
record Price(long amount, String currency) {}
record Item(String sku, Price price) {}
~~~

If `price` is a JSON object, Jackson deserializes it into `Price`. If `price` becomes an array, the same DTO normally cannot read it unless the project uses a very specific custom deserializer.

## 8. Objects Nested Inside Array Elements

This is a common pattern in commerce APIs:

~~~groovy
body(
    orderId: "ORD-TEST-1001",
    items: [
        [
            sku: "SKU-123",
            quantity: 2,
            price: [
                amount: 125000,
                currency: "VND"
            ],
            attributes: [
                color: "blue",
                size: "M"
            ]
        ]
    ]
)
~~~

Conceptual result:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "price": {
        "amount": 125000,
        "currency": "VND"
      },
      "attributes": {
        "color": "blue",
        "size": "M"
      }
    }
  ]
}
~~~

From a contract perspective, the path to `price.amount` on the first element is `items[0].price.amount`. JSONPath pinpoints a field inside nested structures when writing matchers.

## 9. Arrays Nested in Objects and Arrays Nested in Arrays

### Object Containing a Child Array

~~~json
{
  "shipment": {
    "packageIds": ["PKG-01", "PKG-02"],
    "carrier": "LOCAL"
  }
}
~~~

Groovy:

~~~groovy
body(
    shipment: [
        packageIds: ["PKG-01", "PKG-02"],
        carrier: "LOCAL"
    ]
)
~~~

### Array of Arrays

A statistics API might return a matrix:

~~~json
{
  "dailyQuantities": [
    [2, 3, 5],
    [1, 0, 4]
  ]
}
~~~

Groovy:

~~~groovy
body(
    dailyQuantities: [
        [2, 3, 5],
        [1, 0, 4]
    ]
)
~~~

Do not use nested arrays merely because sample data is convenient to construct; matrix structures imply row/column positional semantics. If consumers need to know which day each number represents, objects with named fields may evolve more cleanly. Contract testing protects the current schema; it does not prove that schema is the best design.

## 10. JSONPath for Nested Elements

In SCC's `bodyMatchers`, JSONPath identifies where to apply matching rules. For the Order response:

| JSONPath | Points to |
| --- | --- |
| `$.orderId` | Order ID |
| `$.items` | Items array |
| `$.items[0]` | First array element |
| `$.items[0].sku` | First element's SKU |
| `$.items[0].price.amount` | Amount inside price object |
| `$.items[*].sku` | SKUs across array elements |
| `$.shipping.trackingCode` | Tracking code inside shipping |
| `$.items[0].attributes.color` | Color of first item |

Notation:

- `$` is the JSON root.
- Dot traverses object properties.
- `[0]` selects a concrete element by position.
- `[*]` selects matching elements across an array.

Do not use JSONPath to index `0` if the API can validly return an empty array and you want verification to pass in that case. An expression selecting a non-existent element is not equivalent to an assertion accepting an empty array.

### Use Wildcards Intentionally

Matchers with `$.items[*].sku` can check SKUs across multiple elements depending on engine and matcher. However, wildcards do not automatically enforce minimum element count or proper array presence. When "at least one item" is required, specify occurrence/size constraints separately or add a test scenario representing that condition.

## 11. Matching Rules for Nested Fields

SCC response matcher example:

~~~groovy
response {
    status OK()
    headers {
        contentType(applicationJson())
    }
    body(
        orderId: "ORD-TEST-1001",
        items: [
            [
                sku: "SKU-123",
                quantity: 2,
                price: [
                    amount: 125000,
                    currency: "VND"
                ]
            ]
        ]
    )
    bodyMatchers {
        jsonPath('$.items[0].sku', byRegex('SKU-[A-Z0-9-]+'))
        jsonPath('$.items[0].quantity', byType())
        jsonPath('$.items[0].price.amount', byType())
        jsonPath('$.items[0].price.currency', byEquality())
    }
}
~~~

Here:

- `sku` follows pattern `SKU-...`; the provider does not have to return `SKU-123` if real data differs while honoring the committed format.
- `quantity` must match the example's type (integer).
- `amount` is checked by corresponding numeric type.
- `currency` uses equality since consumers may have VND-specific handling.

**Matchers apply only at the specified path.** A matcher at `$.items[0].quantity` does not automatically protect all `items[*].quantity`. When lists have multiple elements, apply matchers and cardinality across the whole collection per active DSL/version capabilities.

### Watch Matcher Helpers Across Versions

Spring Cloud Contract provides matchers such as `byEquality`, `byType`, and `byRegex`; exact syntax or how generators translate them into assertions can differ across releases. Code in this lesson illustrates common patterns; in real projects, pin your SCC plugin version and verify generated tests/stubs during pipeline execution.

## 12. Fix Value or Check Type Only?

Within `items`, not every field needs equality:

| Field | Example | Suggested matcher | Reason |
| --- | --- | --- | --- |
| `sku` | `SKU-123` | Regex or string type | Real SKU may vary. |
| `quantity` | `2` | Integer type, plus range if needed | Value depends on order. |
| `price.amount` | `125000` | Numeric type | Price varies, yet needs right representation. |
| `price.currency` | `VND` | Equality if only VND supported | Currency unit affects calculations. |
| `status` | `CONFIRMED` | Equality when consumer branches | Important discriminator. |
| `shipping.method` | `STANDARD` | Equality if scenario needs this method | Not any string is valid. |

Type matchers do not prove `quantity > 0`. SKU regexes do not prove the SKU exists in the database. Rules concerning business consistency, such as `sum(itemTotals)` equaling `totalAmount`, normally require dedicated business tests or custom assertions.

## 13. When Is Array Element Count Part of the Contract?

Common cases:

1. **List must have at least one element.** E.g., a confirmed order must have items.
2. **List may be empty.** E.g., `appliedCoupons = []` when no coupons apply.
3. **List has at most N elements.** E.g., API returns at most 20 records per page.
4. **List must have exactly N elements.** Only when the consumer relies on an exact count, e.g., a tuple-like min/max pair.

In SCC versions supporting occurrence matchers, you can write something like:

~~~groovy
bodyMatchers {
    jsonPath('$.items', byType {
        minOccurrence(1)
    })
}
~~~

The purpose is expressing element-count constraints beyond collection type checking. Occurrence syntax and applicability must be verified on your project's specific SCC version; do not treat the snippet as a guarantee for every DSL engine or JSONPath variant.

### A Common Mistake

Writing only:

~~~groovy
jsonPath('$.items[0].sku', byType())
~~~

does not fully express a contract that every element has `sku` and at least one element exists. Empty scenarios must be described/tested intentionally rather than expecting JSONPath index 0 to behave in some unverified way.

## 14. An Empty Array Is a Meaningful Value

Suppose an order has no applied coupons:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "appliedCoupons": []
}
~~~

In DSL:

~~~groovy
body(
    orderId: "ORD-TEST-1001",
    appliedCoupons: []
)
~~~

Do not confuse these cases:

~~~json
{"appliedCoupons": []}
~~~

~~~json
{"appliedCoupons": null}
~~~

~~~json
{}
~~~

They may be handled differently by consumers:

- `[]`: collection exists, currently has zero elements.
- `null`: property is present without a collection value.
- Absent: producer omitted the property.

A Java DTO may use `List<String>`, yet how Jackson maps missing vs null depends on constructors, null handling, default values, and validation. Testing only `[]` does not prove the consumer safely handles `null` or missing.

## 15. `null`, Missing, Empty String, and Empty Object

These four cases differ:

~~~json
{"trackingCode": null}
~~~

~~~json
{}
~~~

~~~json
{"trackingCode": ""}
~~~

~~~json
{"tracking": {}}
~~~

SCC examples can represent `null` values:

~~~groovy
body(
    trackingCode: null
)
~~~

To make a field **absent**, omit that key from the body:

~~~groovy
body(
    shippingMethod: "STANDARD"
)
~~~

To make an empty object:

~~~groovy
body(
    attributes: [:]
)
~~~

To make an empty array:

~~~groovy
body(
    appliedCoupons: []
)
~~~

These examples describe expected data; with response matchers and serializers omitting nulls, verify the actual JSON emitted by the provider and whether generated tests check key presence. Never assume JSON `null`, Java `null`, and absent keys are equivalent.

## 16. Optional Data: Two Meanings to Distinguish

A field called "optional" can have at least two meanings:

**Meaning A — the request is not required to send the field.**

~~~json
{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Or:

~~~json
{
  "sku": "SKU-123",
  "quantity": 2,
  "note": "Gift wrap"
}
~~~

**Meaning B — the provider response sometimes includes the field and sometimes omits it.**

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "PENDING"
}
~~~

Or:

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "SHIPPED",
  "trackingCode": "TRK-1001"
}
~~~

These two meanings require different test approaches. On the request side, a stub may need to accept both absent and present `note`. On the response side, the provider must be verified through appropriate states/interactions, avoiding assuming request optional syntax applies verbatim to responses.

## 17. Optional in Spring Cloud Contract Requests

In Groovy DSL versions supporting optional request matchers, a property on the **consumer/request side** can be marked with `optional(regex(...))`. Conceptual example:

~~~groovy
Contract.make {
    name "reserveWithOptionalNote"
    description "Checkout may or may not send an order note"

    request {
        method POST()
        url("/api/reservations")
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            quantity: 2,
            note: $(consumer(optional(regex('[A-Za-z ]+'))),
                    producer("Handle with care"))
        )
    }

    response {
        status CREATED()
    }
}
~~~

In this example:

- The **consumer side** of the request specifies which requests the stub accepts.
- The **producer side** supplies a deterministic sample value so generated provider tests can send a concrete request.
- `optional` marks the field as allowed to be absent during stub request matching, per DSL/version support.

Exact `optional` helper names and valid placement must be checked against your Spring Cloud Contract version; do not assume every DSL/matcher type shares identical features. In particular, **never use a response optional matcher just because requests support `optional()`**.

If the provider must distinguish two behaviors when `note` is absent vs present, the easiest-to-review approach is usually two named contract interactions, alongside tests verifying provider default logic.

## 18. Optional Responses: Do Not Blindly Apply Request Matchers

Suppose endpoint `/api/shipments/SHIP-01` has two states:

While awaiting shipment:

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "PENDING"
}
~~~

Once handed to the carrier:

~~~json
{
  "shipmentId": "SHIP-01",
  "status": "SHIPPED",
  "trackingCode": "TRK-1001"
}
~~~

A clear option is writing **two contracts** representing both cases:

| Contract | Test data state | Response |
| --- | --- | --- |
| `getShipmentPending` | Shipment not yet handed over | `status=PENDING`, no `trackingCode` |
| `getShipmentShipped` | Shipment handed over | `status=SHIPPED`, has `trackingCode` |

Shipped example:

~~~groovy
Contract.make {
    name "getShipmentShipped"
    description "When shipment is handed to carrier, return trackingCode"

    request {
        method GET()
        urlPath("/api/shipments/SHIP-SHIPPED")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            shipmentId: "SHIP-SHIPPED",
            status: "SHIPPED",
            trackingCode: "TRK-1001"
        )
    }
}
~~~

Pending example:

~~~groovy
Contract.make {
    name "getShipmentPending"
    description "When shipment is still pending, response has no trackingCode"

    request {
        method GET()
        urlPath("/api/shipments/SHIP-PENDING")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            shipmentId: "SHIP-PENDING",
            status: "PENDING"
        )
    }
}
~~~

**Important note:** omitting `trackingCode` in the pending body does not automatically guarantee generated provider tests reject extra fields. A JSON object matcher may allow unexpected keys depending on generator/configuration. If the **absence** of the field is a mandatory rule, inspect generated assertions and add explicit absence checks via JSONPath or Jackson JSON nodes in suitable tests.

Crucially, the consumer must be able to distinguish both states by `status`; consumer tests must also exercise both payloads, not just provider contracts.

## 19. When to Use One Contract vs Split Multiple Contracts?

Split contracts when consumers must handle **different behaviors**:

- Empty response vs populated response.
- `PENDING` shipment without `trackingCode` vs `SHIPPED` with `trackingCode`.
- Request omitting optional field triggers default vs request with field triggers specific option.
- Outcomes with different validation error structures.

Consider keeping one contract when:

- Differences lie solely in dynamic data values already accurately bounded by matchers.
- An array of 1, 2, or 20 elements shares the exact same shape and the consumer does not depend on exact count.
- SKU, `orderId`, or timestamps vary in value without changing type/format.

Do not duplicate every combination of optional fields into separate contracts if they carry no behavioral difference. With $N$ independent fields, up to $2^N$ combinations exist; contract suites need representative scenarios matching consumer needs, while property-based or unit tests cover additional combinations.

### Quick Decision Rule

~~~text
Does the difference alter what the consumer observes or handles?
    |
    +-- Yes --> Write separate interaction or explicit matcher/constraint.
    |
    +-- No  --> Use one shape contract and appropriate matchers.
~~~

Never use "optional" as an excuse to skip testing a field that carries business meaning for the consumer.

## 20. Optional Fields Inside Each Array Element

Suppose `items` may contain `discount`:

~~~json
{
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "discount": {
        "amount": 10000,
        "reason": "LOYALTY"
      }
    },
    {
      "sku": "SKU-456",
      "quantity": 1
    }
  ]
}
~~~

This differs from making the entire `items` array optional. `items` is always an array, while **each element** may or may not have `discount`.

In Groovy, an example can be written:

~~~groovy
body(
    items: [
        [
            sku: "SKU-123",
            quantity: 2,
            discount: [
                amount: 10000,
                reason: "LOYALTY"
            ]
        ],
        [
            sku: "SKU-456",
            quantity: 1
        ]
    ]
)
~~~

This example illustrates **two element variants**. It does not automatically create a rule "discount may be present or absent on any element" in every DSL matcher. If the consumer needs both forms, pick a clear strategy:

1. Two interactions with fixtures representing each case, if it affects behavior.
2. Matchers for element shape and the `discount` field when present.
3. Consumer deserializer/handler tests covering both elements with and without `discount`.

Never assert only `items[0].discount` and conclude all array elements are protected.

## 21. Empty Arrays and Arrays Without Valid Elements

A paginated API may return:

~~~json
{
  "page": 0,
  "size": 20,
  "totalElements": 0,
  "items": []
}
~~~

Whereas a search finding matches returns:

~~~json
{
  "page": 0,
  "size": 20,
  "totalElements": 1,
  "items": [
    {"sku": "SKU-123", "available": 7}
  ]
}
~~~

Two contracts are needed when consumers handle them differently: empty-state screen vs populated list. Providing `items=[]` means **an array exists with zero data**, not API failure or HTTP 404.

### Empty Page Contract

~~~groovy
Contract.make {
    name "searchStockReturnsEmptyPage"
    description "Search with no matches still returns HTTP 200 and empty items"

    request {
        method GET()
        urlPath("/api/stocks?query=NO-MATCH")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            page: 0,
            size: 20,
            totalElements: 0,
            items: []
        )
    }
}
~~~

With Spring MVC, note that DSL request URLs with embedded query strings may be handled differently from `urlPath` with `queryParameters`; choose exact syntax for your SCC version when performing real query matching. The focus here is body schema and empty collections.

### Cardinality Matcher Traps

Do not use `minOccurrence(1)` if `items=[]` is a valid state. Conversely, do not use only `byType()` on `items` assuming the API guarantees at least one item. Element-count requirements must be declared explicitly per endpoint/interaction.

## 22. Pagination, Size Limits, and Array Ordering

Paginated data response:

~~~json
{
  "page": 1,
  "size": 10,
  "totalElements": 27,
  "items": [
    {"id": "ORD-101", "createdAt": "2026-12-10T08:00:00Z"},
    {"id": "ORD-100", "createdAt": "2026-12-09T08:00:00Z"}
  ]
}
~~~

There are three distinct commitments:

1. **Shape:** `items` is an array; each item has `id` and `createdAt`.
2. **Cardinality:** `items` may contain `0..size` elements depending on page.
3. **Ordering:** `items` may be sorted descending by `createdAt`.

Type matchers and occurrence matchers can protect the first two. They do not automatically ensure items are sorted chronologically. If ordering is an important contract, write tests verifying ordering with appropriate fixtures or extra assertions.

For instance, a two-element ordered example response does not prove all production responses follow that order when matchers only check types. Conversely, exact-matching the entire list makes tests brittle under dynamic pagination.

## 23. Response Matchers and Both Consumer/Producer Sides in SCC

SCC has the concept of two sides for dynamic values: consumer side and producer side. Applicability depends on request vs response position.

| Position | Consumer side usually serves | Producer side usually serves |
| --- | --- | --- |
| Request | Matcher stub uses to accept consumer requests | Concrete sample request generated provider test sends |
| Response | Sample value stub returns to consumer | Matcher generated provider test applies to provider response |

Illustrative example for **response**:

~~~groovy
body(
    sku: $(consumer("SKU-123"),
           producer(regex('SKU-[A-Z0-9-]+')))
)
~~~

Meaning: the stub has a stable SKU for consumer tests, while provider verification permits other values satisfying `SKU-...`.

Illustrative example for **request**:

~~~groovy
body(
    sku: $(consumer(regex('SKU-[A-Z0-9-]+')),
           producer("SKU-123"))
)
~~~

Meaning: the stub accepts requests with pattern-matching SKUs, while generated provider tests send example `SKU-123`.

This inversion is easy to confuse. Never copy an expression between request and response without re-checking which side sends data and which verifies. Groovy DSL supports equivalent syntaxes like `value` or `$` depending on version; use one consistent convention across the project.

## 24. Java/Spring DTOs for Nested Data

Suppose the consumer uses Java records:

~~~java
import java.util.List;
import java.util.Map;

public record OrderView(
    String orderId,
    String status,
    List<LineItem> items,
    ShippingView shipping,
    List<String> appliedCoupons,
    String note
) {}

public record LineItem(
    String sku,
    Integer quantity,
    PriceView price,
    Map<String, String> attributes
) {}

public record PriceView(
    Long amount,
    String currency
) {}

public record ShippingView(
    String method,
    String trackingCode
) {}
~~~

To protect the contract, consumer tests should deserialize JSON from the stub through the **real `ObjectMapper`/client**, then execute logic consuming those fields. Never just construct `new OrderView(...)` directly in tests, which skips JSON field names, nested structures, and null behavior.

### Structural Consumer Test Example

~~~java
OrderView order = objectMapper.readValue(
    exampleResponseBody,
    OrderView.class
);

assertEquals("ORD-TEST-1001", order.orderId());
assertNotNull(order.items());
assertFalse(order.items().isEmpty());
assertEquals("SKU-123", order.items().get(0).sku());
assertEquals("VND", order.items().get(0).price().currency());
~~~

This illustrates assertions inside a consumer test, not a replacement for Pact provider verification or SCC-generated provider tests. Consumer tests protect the ability to **read and use responses**, while provider verification protects the provider's ability to **produce responses conforming to the contract**.

## 25. Bean Validation for Lists and Inner Elements

In Spring Boot using Jakarta Validation, request requirements can be expressed as:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record ReserveRequest(
    @NotEmpty List<@Valid ReserveItem> items,
    String note
) {}

public record ReserveItem(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
~~~

Key points:

- `@NotEmpty` on `List` requires the list to be non-null and non-empty.
- `@Valid` triggers nested validation on elements when validation is active.
- `@Min(1)` protects `quantity`'s value domain, not merely integer typing.
- `note` has no mandatory constraint in the example and may be null.

Validation constraints are application rules. SCC DSL must describe corresponding request/response cases, especially what errors occur when `items` is missing or `items=[]`. Never assume Bean Validation automatically generates HTTP contracts/stubs for all branches.

If `items=[]` is rejected by Bean Validation, the HTTP response may be 400 with an error body from the global exception handler. Contracts must declare the **status and shape** guaranteed to consumers, without citing internal Java exception names as commitments.

## 26. Jackson: Missing, `null`, and Defaults at the Boundary

A Java record:

~~~java
public record ShipmentView(
    String shipmentId,
    String trackingCode
) {}
~~~

When deserialized:

~~~json
{"shipmentId":"SHIP-01"}
~~~

and:

~~~json
{"shipmentId":"SHIP-01","trackingCode":null}
~~~

may both yield `trackingCode == null` under typical Jackson settings, yet this is no basis to conclude they are equivalent HTTP contracts. Settings like required creator properties, null handling, custom deserializers, validation, `JsonNode` inspection, or serialization inclusion can create major differences.

### Distinguishing Directly at the JSON Node

~~~java
JsonNode root = objectMapper.readTree(json);

boolean hasField = root.has("trackingCode");
boolean isNull = root.path("trackingCode").isNull();
boolean isMissing = root.path("trackingCode").isMissingNode();
~~~

With `JsonNode`:

- `has("trackingCode")` reports whether the property exists, even if its value is JSON `null`.
- `path(...).isNull()` identifies JSON `null`.
- `path(...).isMissingNode()` identifies a property absent at the queried location.

If the rule "PENDING never sends `trackingCode`" matters, verify the key is genuinely absent instead of asserting only Java `String == null`.

Never invent arbitrary defaults just to make contract tests pass. If a consumer silently replaces a missing `quantity` with `0`, a provider dropping `quantity` can go undetected. Defaults are safe only when the contract defines what missing means and the consumer agrees to it.

## 27. When Providers Emit Optional Fields Using `@JsonInclude`

Example provider DTO:

~~~java
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record ShipmentResponse(
    String shipmentId,
    String status,
    String trackingCode
) {}
~~~

With `NON_NULL`, a null `trackingCode` is normally omitted from the JSON response:

~~~json
{
  "shipmentId": "SHIP-PENDING",
  "status": "PENDING"
}
~~~

Switching to a configuration that always serializes nulls produces:

~~~json
{
  "shipmentId": "SHIP-PENDING",
  "status": "PENDING",
  "trackingCode": null
}
~~~

which is a representation change that can affect strict-schema consumers or code checking property presence.

For lists, `NON_NULL` does not drop empty arrays because `[]` is non-null. Other inclusion policies such as `NON_EMPTY` can drop empty collections; check the actual `ObjectMapper` configuration.

If the contract requires `items=[]`, a serializer omitting empty `items` can cause a breaking change. Provider tests should use the real `ObjectMapper` and web layer rather than mocking hardcoded JSON bodies in place of the verified implementation.

## 28. Provider Fixtures for Lists and Nested Structures

To verify responses with nested arrays, providers need reproducible test data:

~~~text
Order:
  orderId = ORD-TEST-1001
  status = CONFIRMED
  items:
    - SKU-123, quantity=2, amount=125000, currency=VND
    - SKU-456, quantity=1, amount=89000, currency=VND
~~~

Illustrative setup:

~~~java
@BeforeEach
void prepareOrder() {
    orderFixture.replaceOrder(
        "ORD-TEST-1001",
        List.of(
            new ItemFixture("SKU-123", 2, 125000L, "VND"),
            new ItemFixture("SKU-456", 1, 89000L, "VND")
        )
    );
}
~~~

Helpers like `replaceOrder` and `ItemFixture` are test-application helpers to implement in the project. The goal is deterministic state free of production databases, random IDs, or leftover data from earlier tests.

**If two tests use the same order ID while running concurrently against a shared database, they can overwrite each other.** Use separate databases/schemas, transaction isolation, unique fixture namespaces, or Testcontainers per job. Fixing an example in the contract does not require all tests to share the same mutable table.

## 29. Keeping Response Examples Stable Without Locking Dynamic Data

A contract example:

~~~json
{
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2,
      "price": {
        "amount": 125000,
        "currency": "VND"
      }
    }
  ]
}
~~~

can be reproduced on every consumer test run. Meanwhile, the real provider can return `SKU-456` and `quantity=1`, provided matchers reflect the range accepted by consumers.

Separate two questions:

1. **Are example values stable enough to generate stub/contract artifacts?**
2. **How compatible must real provider values be?**

Matching rules answer the second question. Avoid putting random UUIDs, `Instant.now()`, or shuffled collections directly into contract builders if that mutates artifacts needlessly across builds.

For responses needing dates/times or UUIDs, use stable examples and matching format matchers; require equality only if consumers depend on exact values. Never freeze runtime data solely to make generated provider tests pass.

## 30. JSONPath and Nested Validation Error Structures

An API returning multi-field errors:

~~~json
{
  "code": "VALIDATION_ERROR",
  "details": [
    {
      "path": "items[0].quantity",
      "messages": ["must be greater than or equal to 1"]
    },
    {
      "path": "items[1].sku",
      "messages": ["must not be blank"]
    }
  ]
}
~~~

SCC example:

~~~groovy
response {
    status BAD_REQUEST()
    headers {
        contentType(applicationJson())
    }
    body(
        code: "VALIDATION_ERROR",
        details: [
            [
                path: "items[0].quantity",
                messages: ["must be greater than or equal to 1"]
            ]
        ]
    )
    bodyMatchers {
        jsonPath('$.code', byEquality())
        jsonPath('$.details[0].path', byType())
    }
}
~~~

If the consumer needs only `code` and field `path`, do not hardcode exact message phrasing that may be localized. If the consumer displays provider messages verbatim and treats them as a contract, decide on tighter message matchers or explicit localization contracts.

Details like error ordering can be unstable. Tests needing only an array of right-shaped elements should not assume index 0 is always `quantity` if business rules do not promise ordering.

## 31. Same Endpoint, Multiple Array Request Variants

For `POST /api/reservations`:

Success request:

~~~json
{
  "items": [
    {"sku":"SKU-123","quantity":2}
  ]
}
~~~

Empty `items` request:

~~~json
{
  "items": []
}
~~~

Omitted `items` request:

~~~json
{}
~~~

Request with invalid element:

~~~json
{
  "items": [
    {"sku":"SKU-123","quantity":0}
  ]
}
~~~

Do not merge all four cases into one overly broad matcher hoping every branch returns the right status. When consumers depend on behavior:

| Scenario | Suggested contract name | Response |
| --- | --- | --- |
| One valid item | `createReservationWithItems` | 201 |
| Empty array | `rejectReservationWithEmptyItems` | 400 |
| Missing `items` | `rejectReservationWithoutItems` | 400 |
| `quantity = 0` | `rejectReservationWithInvalidQuantity` | 400 |

If the API does not distinguish missing from empty arrays, two interactions may still be needed to protect valid/invalid inputs; if consumers rely on only one case, prioritize contracts matching real consumer needs and place remaining cases in validation/unit/integration tests.

## 32. Comparing with Pact JVM for Nested Arrays

Pact is consumer-driven: consumers describe requests they send and responses they read. SCC typically uses contract DSLs managed in providers or shared contract repositories, then generates provider tests and stubs.

Example Pact DSL for a response with an `items` array:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact orderPact(PactDslWithProvider builder) {
    return builder
        .given("ORD-TEST-1001 exists")
        .uponReceiving("Checkout fetches an order with items")
        .path("/api/orders/ORD-TEST-1001")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("orderId", "ORD-TEST-1001")
            .array("items")
                .object()
                    .stringType("sku", "SKU-123")
                    .integerType("quantity", 2)
                .closeObject()
            .closeArray())
        .toPact();
}
~~~

This shows how Pact builds objects inside arrays with type matchers. Exact DSL method chaining/syntax must fit your Pact JVM version. In Pact, APIs like `eachLike`/`minArrayLike` exist depending on version to express repeated element shapes; never treat a single-element example as requiring count == 1 when matchers specify otherwise.

| Need | SCC Groovy HTTP DSL | Pact JVM |
| --- | --- | --- |
| Nested JSON example | Groovy maps/lists inside `body` | `PactDslJsonBody` with array/object |
| Nested field matcher | `bodyMatchers` + JSONPath | Pact DSL type/regex/array matchers |
| Optional request | Request-side optional matcher per DSL/version | Consumer interactions or matchers per Pact spec |
| Optional response | Interaction/response variants; check generated assertions | Describe needed responses and deserializer behavior |
| Contract suite | Files under `contracts` in provider project | Pacts per consumer/provider and version |
| Provider verification | Generated tests from SCC contracts | Pact verifier fetches pacts |

Do not put SCC syntax like `bodyMatchers { jsonPath(...) }` directly into Pact DSL, and do not use Pact `eachLike` as a default SCC function.

## 33. Nested Schema Evolution Changes That Can Break Compatibility

Suppose current contract:

~~~json
{
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2
    }
  ]
}
~~~

| Change | Risk |
| --- | --- |
| `items` array to object | Breaking JSON type. |
| Rename `items[].sku` to `items[].productCode` | Old consumers cannot read path. |
| `quantity` integer to string | DTOs and arithmetic logic may fail. |
| Delete `price.currency` inside nested object | Consumers computing/displaying money may fail. |
| Omit `items` when empty instead of `[]` | Consumers may fail to handle missing. |
| Change `discount` from `null` to missing | Breaking if consumers distinguish them. |
| Add object field inside item | Usually low risk if consumers ignore unknown fields, though strict deserializers can fail. |
| Change array order | Breaking if consumers depend on order. |
| Array allowed empty instead of always `>= 1` | Breaking if consumers assume at least one item. |

Migration strategy:

1. Identify which consumers depend on the field/path.
2. Add new fields or shapes backward-compatibly when possible.
3. Keep the old shape while older consumer versions remain supported.
4. Update consumer tests/stubs and contracts.
5. Run provider verification across the full required contract/version set.
6. Remove old fields/shapes only after migration per support policy.

When two shapes cannot coexist, consider a new API/media type version instead of abruptly breaking the same path.

## 34. CI/CD: Arrays and Optional Data Must Be Verified at Both Ends

A sound workflow:

~~~mermaid
flowchart TD
    A["Write DSL for array/nested/optional scenarios"] --> B["Store stable examples"]
    B --> C["Generate provider tests and stubs via SCC"]
    C --> D["Consumer tests read JSON via real client"]
    D --> E["Provider tests run against real implementation"]
    E --> F["Verify empty/missing/null/present cases"]
    F --> G["Publish versioned stub artifact"]
    G --> H["Deploy per compatibility policy"]
~~~

If the organization uses Pact Broker alongside:

~~~text
Consumer Pact test
    -> publish pact with consumer version
    -> provider verifier selects pact versions
    -> verify provider code
    -> publish verification with provider version
    -> can-i-deploy for target environment
~~~

SCC-generated stub artifacts and Pact Broker verification results are **two separate data streams**; they require independent versioning and ownership. An SCC contract passing in provider tests does not prove an independent consumer's Pact has been verified.

### Checking Still-Active Consumer Versions

A new provider returning `items=[]` or dropping `trackingCode` may pass the newest contract yet break older consumers. With Pact, provider CI must select pacts of consumer versions still deployed/released and supported, not just the latest main branch. With SCC, manage contract/stub versions under compatibility policies and check against relevant consumer versions.

## 35. Common Errors and Diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Provider test reports expected array yet actual object | Used map instead of list in Groovy body, or provider serializer changed shape | Check `body items: [[...]]` and actual JSON. |
| JSONPath cannot find `items[0]` | Empty or missing array | Separate empty case and cardinality rule. |
| Test PASSES even though one item lacks `sku` | Matcher targets index 0 or checks first example only | Inspect wildcards/element rules and generated assertions. |
| Test FAILS when list gets extra item | Equality or size constraint too tight | Use appropriate type/occurrence matchers. |
| Empty `[]` disappears at runtime | Jackson inclusion policy drops empty values | Inspect `ObjectMapper` config and DTO. |
| `trackingCode` `null` and missing treated identically | DTO masks presence difference | Check `JsonNode.has`/`isMissingNode`/`isNull`. |
| Request missing `note` rejected | Stub matcher requires field; optional request unconfigured | Use optional request DSL if supported or two interactions. |
| Optional response unprotected | Declared only one response with field, no absent case | Add interaction/state and consumer deserializer test. |
| Provider fixture causes varying list order | DB query lacks `ORDER BY` or shared data | Fix fixture; state ordering policy explicitly. |
| `quantity=0` accepted despite business rule | `byType` protects integer only | Add validation tests and suitable domain matchers. |
| Response contract differs from stub | Consumer/producer sides inverted | Compare request vs response matching semantics. |
| Passes locally, fails in CI | Timezone, random data, DB state, or plugin version differs | Use deterministic fixtures, pin versions, inspect generated tests. |
| Provider adds field and strict consumer parser fails | Verified only provider; didn't test consumer decoder | Run consumer deserialization tests against real stubs. |

## 36. Practice Exercise with Solutions

Provider `inventory-service` returns:

~~~json
{
  "sku": "SKU-123",
  "warehouses": [
    {
      "warehouseId": "WH-01",
      "bins": [
        {"binId": "B-01", "available": 5},
        {"binId": "B-02", "available": 2}
      ]
    }
  ],
  "note": null
}
~~~

### Task A — Analyze Shape

Identify:

- `warehouses` is an array.
- `warehouses[0]` is an object.
- `warehouses[0].bins` is an array.
- `bins[0].available` is an integer.
- `note` is present with value `null`.

### Task B — Write Groovy Body

~~~groovy
body(
    sku: "SKU-123",
    warehouses: [
        [
            warehouseId: "WH-01",
            bins: [
                [binId: "B-01", available: 5],
                [binId: "B-02", available: 2]
            ]
        ]
    ],
    note: null
)
~~~

### Task C — Write JSONPath

| Requirement | JSONPath |
| --- | --- |
| Warehouse list | `$.warehouses` |
| First warehouse ID | `$.warehouses[0].warehouseId` |
| Bin list in first warehouse | `$.warehouses[0].bins` |
| Quantity in first bin | `$.warehouses[0].bins[0].available` |
| Quantities in bins across warehouses | `$.warehouses[*].bins[*].available` |
| Note | `$.note` |

### Task D — Changing Rules

The provider wants to omit `note` when null, and occasionally return `warehouses=[]`. Decide:

1. Does the consumer distinguish `note` null from missing?
2. Can the consumer handle empty `warehouses`?
3. Should the contract have separate empty/present cases?
4. Which matchers need updating, and which validators/business tests must be added?

**Guided answer:** if the consumer requires a non-empty array, switching to `[]` is a breaking change requiring migration. If `note` is unused and the decoder ignores the difference, the change may be compatible, yet still needs verification. Include an empty case whenever UI or business logic has a corresponding branch. Type matchers do not prove `available >= 0`.

### Task E — Code Review

Which snippet satisfies `warehouses` being an array?

~~~groovy
// A
body(warehouses: [warehouseId: "WH-01"])

// B
body(warehouses: [[warehouseId: "WH-01"]])
~~~

**Answer:** B. A creates a map/object; B creates a list containing one map/object.

### Self-Check Questions

1. Why does `items: [sku: "..."]` differ from `items: [[sku: "..."]]`?
2. Does wildcard `$.items[*].sku` prove `items` is non-empty?
3. Are JSON `null` and an absent field identical?
4. Why should optional request matchers not be applied by default to responses?
5. Does `byType` on `quantity` guarantee positive quantities?
6. Should you test the consumer decoder even when provider verification PASSES?
7. When does changing array order become a breaking change?

**Answers:** (1) One is an object, the other is an array. (2) No, it does not enforce cardinality. (3) No. (4) Data directions and matcher semantics differ. (5) No. (6) Yes, especially with nullability or strict DTOs. (7) When consumers depend on element positions or order.

## 37. Checklist for Designing Contracts for Arrays, Nested Fields, and Optional Data

- [ ] Clarify root object vs root array.
- [ ] Use Groovy lists for JSON arrays, maps for JSON objects.
- [ ] Verify every nesting level matches the intended JSON type.
- [ ] Include in contracts only fields the consumer truly needs.
- [ ] Keep SKU, ID, and timestamp examples stable across artifact builds.
- [ ] Distinguish equality, type, regex, and domain-range validation.
- [ ] JSONPath points to exact nested fields or exact elements under check.
- [ ] Do not confuse index 0 with checking all elements.
- [ ] When element counts matter, declare explicit occurrence/size rules.
- [ ] Empty arrays considered as a dedicated scenario.
- [ ] Explicit decisions made for `null`, missing, empty string, empty array, and empty object.
- [ ] Never apply optional request semantics to responses without verification.
- [ ] If a nested field is optional, test the consumer with both present and absent cases.
- [ ] Production Jackson/`ObjectMapper` handles committed representations properly.
- [ ] Bean Validation for lists and nested items enabled when needed.
- [ ] Provider fixtures generate deterministic state and element counts.
- [ ] Tests do not rely on database ordering if the contract does not promise ordering.
- [ ] Consumers exercise real clients/decoders against stubs/responses.
- [ ] Provider verification executes against the real implementation, not mocked bodies.
- [ ] Generated SCC tests/stubs verified against the project's toolchain version.
- [ ] If using Pact, consumer/provider identities and verification results attach to exact versions.
- [ ] CI covers empty/missing/null/present cases needed by consumers.
- [ ] Breaking changes in nested fields handled through migration/version policies.

## 38. Summary

**Arrays, nested objects, and optional data are part of the HTTP contract, not merely JSON serialization details.** In Spring Cloud Contract Groovy DSL, list/map structures express shapes, while `bodyMatchers` and JSONPath select constraints for specific elements/fields. However, example structure, matchers, element counts, and optional semantics must be designed together.

A testing progression:

~~~text
Real consumer needs
     |
     v
JSON shape and required fields
     |
     v
SCC body: maps, lists, nested structures
     |
     v
JSONPath + matchers + cardinality policy
     |
     v
Explicit cases: empty / missing / null / present
     |
     v
Consumer decoder test + provider verification
     |
     v
CI/CD, versioned stubs or Pact verification
~~~

Three key principles:

1. **Right structure first, matchers second.** A misplaced pair of brackets turns an array into an object, and matchers cannot repair a broken schema.
2. **Optional does not mean "skip checking".** Clarify which states are valid and how consumers handle missing/null/empty differently.
3. **Do not substitute examples for business rules.** Stable sample data aids stub generation and reviews; matchers, validation, and behavioral tests protect types, element counts, value domains, and real semantics.

Combining expressive nested JSON DSL, isolated fixtures, and intentional optional scenarios lets Java/Spring teams catch integration bugs early, produce trustworthy stubs, and evolve APIs without accidentally breaking supported consumers.
