# Representing Single Resources, Collections, and Metadata with Appropriate Structures

An API can return the same kind of data across multiple contexts: details of one order, a list of orders, and information about how that list was queried. If all three are represented with arbitrary structures, integrators are left guessing which part is business data, which is navigation info, and whether a result represents the complete dataset.

This lesson focuses on **choosing the shape of a JSON response according to the resource's meaning**, defining schemas so both systems share the same interpretation, and keeping structures stable as the API evolves. The running example is an Orders API synchronizing between sales and accounting systems; the same principles apply to customers, products, invoices, or other resources.

## 1. Choose the Structure from the Meaning of the Result

Before choosing field names, answer three questions:

1. Does the result describe **a specific single resource** or **a collection of resources**?
2. Does the response need information about **pagination, filters, ordering, total count, or next-page paths**?
3. Does a piece of information belong to **the resource itself**, **the result set**, or **the HTTP protocol**?

| Scenario | Usually appropriate shape | Meaning |
| --- | --- | --- |
| View a single order by ID | JSON object | One entity with named properties |
| Return multiple orders without extra metadata | JSON array, or object wrapping an array per API convention | A collection that can hold 0, 1, or more items |
| Return a list with pagination, filters, links | Object containing data array and metadata objects | Separates items from information about the result set |
| Return transfer conditions, caching, content type, request tracing | HTTP status and headers | Protocol-layer information |

**Cardinality is part of the contract**: an endpoint returning a list must keep the list type even when there is exactly one result; an endpoint returning a single resource keeps an object type. Never dynamically switch types based on current record count.

In the examples below, the API consistently uses an outer wrapper object (envelope) with a **"data"** field: an object for order details and an array for lists. This is an **illustrative design convention**, not a mandatory rule of HTTP or JSON.

## 2. Representing a Single Resource with a Clear Object

When a client calls a specific URI such as:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

The API can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-901-v3"

{
  "data": {
    "id": "ord_901",
    "status": "paid",
    "customer_id": "cus_42",
    "total": {
      "amount": 125000,
      "currency": "VND"
    },
    "created_at": "2026-11-25T08:30:00Z"
  },
  "links": {
    "self": "/v1/orders/ord_901"
  }
}
~~~

Here:

- **"data"** holds the representation of a single order. Fields **"id"**, **"status"**, **"customer_id"**, **"total"**, and **"created_at"** all describe the resource.
- **"total"** is an object because an amount must accompany its currency; **"amount"** in this example is an integer in VND. The API contract must specify units and rounding rules.
- **"links.self"** gives the resource's URI; this is navigation information. A minimal API can omit this field if the URI is already clear and clients do not need links.
- **ETag** describes the representation version for caching or conditional requests, so it sits in an HTTP header.

An object fits because properties have names, types, and individual semantics. Returning a one-element array like **[{"id": "ord_901", ...}]** forces clients to handle collections even when the endpoint promises a single resource.

There is no need to embed the entire customer inside every order. Using only **"customer_id"**, embedding a **"customer"** object, or providing a link to the customer depends on access needs, data volume, viewing permissions, and related resource lifecycles. Crucially, **never arbitrarily alternate between a string ID and an object for the same field**.

If an ID does not exist or the caller is not permitted to know the resource exists, the API can use **404 Not Found** per its resource publication policy; never fabricate an empty order or empty array instead.

## 3. Representing Lists: Arrays and Wrapper Envelopes

A collection of resources often has a display or query order, making an **array** the natural way to represent its items:

~~~json
[
  {"id": "ord_901", "status": "paid"},
  {"id": "ord_902", "status": "paid"}
]
~~~

A top-level array has the advantage of brevity and easy iteration. It can suit small endpoints without pagination or metadata. However, if you later need to return cursors, total counts, or links, changing the top level from an array to an object is a contract change that can break old clients.

For integration APIs that frequently fetch data in batches, an explicit **envelope** can be helpful:

~~~http
GET /v1/orders?status=paid&limit=2 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "ord_901",
      "status": "paid",
      "customer_id": "cus_42",
      "total": {"amount": 125000, "currency": "VND"},
      "created_at": "2026-11-25T08:30:00Z"
    },
    {
      "id": "ord_902",
      "status": "paid",
      "customer_id": "cus_77",
      "total": {"amount": 86000, "currency": "VND"},
      "created_at": "2026-11-25T09:00:00Z"
    }
  ],
  "meta": {
    "returned_count": 2,
    "pagination": {
      "limit": 2,
      "has_more": true,
      "next_cursor": "cur_example_02"
    }
  },
  "links": {
    "self": "/v1/orders?status=paid&limit=2",
    "next": "/v1/orders?status=paid&limit=2&cursor=cur_example_02"
  }
}
~~~

The client reads items from **"data"**, inspects **"meta.pagination.has_more"** or **"links.next"**, and requests the next page. The cursor here is only an illustrative string; in real systems, clients must treat cursors as **opaque values**, never decoding or inferring positions from their internal structure.

Different response sections handle different responsibilities:

| Component | Scope | Rule |
| --- | --- | --- |
| **data** | Resources in the current page | Always an array in list endpoints; each item follows the order schema |
| **meta.returned_count** | Current page | Actual count of items in **data**, may be smaller than **limit** |
| **meta.pagination.limit** | Current page | Item limit applied to the request |
| **meta.pagination.has_more** | Navigation | Indicates whether the API expects a subsequent page |
| **meta.pagination.next_cursor** | Navigation | Token for the next query; **null** when none remains |
| **links.self / links.next** | URI navigation | URIs for the current query and next page; preserve required filters |

**"limit" is not the total record count**; **"returned_count" is not the total records matching the filter**. If providing **"total_count"**, specify the point in time at which the matching count was evaluated, whether it is exact or estimated, and its query cost. Many large systems intentionally omit total counts because counting is expensive or data mutates continuously.

Not every collection needs an envelope. Base the decision on real needs, but **every endpoint needs one documented, consistently maintained response shape**.

## 4. Distinguishing Resource Metadata, Result-Set Metadata, and HTTP Metadata

The word *metadata* is commonly used for very different kinds of information. Placing each in the right spot helps clients read the contract accurately:

| Group | Example | Recommended placement |
| --- | --- | --- |
| Business attributes of the resource | **created_at**, **updated_at**, order status, creator | Inside the resource object under **data** |
| Information about the result set | **returned_count**, pagination, applied limit, total count if any | Collection's **meta** |
| Navigation links | Self URI, next-page URI | **links** or according to a chosen hypermedia standard |
| Protocol information | **Content-Type**, **ETag**, **Last-Modified**, **Cache-Control**, **Retry-After** | HTTP headers per each header's semantics |
| Request tracing information | Request ID, trace context | Consistent header such as **X-Request-Id** per custom convention or **traceparent** per standard |

For instance, **created_at** indicates when an order was created, so it is business data. **ETag** supports representation freshness checks, so it belongs to the protocol layer. **returned_count** describes *the result page*, not any single order.

Pagination links can also live in the HTTP **Link** header per RFC 8288, in the body, or in both if clearly justified. If the same piece of information appears in multiple places, define the source of truth and ensure values never contradict.

Metadata is not a dumping ground for things outside the model: secrets, access keys, hard-to-protect internal data, or raw database queries should never be exposed merely for debugging convenience.

## 5. Edge Cases That Must Be Stabilized Early

### 5.1. An Empty List Is Still a List

When filters are valid yet match no orders:

~~~http
GET /v1/orders?status=cancelled&limit=2 HTTP/1.1
~~~

~~~json
{
  "data": [],
  "meta": {
    "returned_count": 0,
    "pagination": {
      "limit": 2,
      "has_more": false,
      "next_cursor": null
    }
  },
  "links": {
    "self": "/v1/orders?status=cancelled&limit=2",
    "next": null
  }
}
~~~

The normal HTTP status is **200 OK**. An empty array means *the query was valid and the result set currently has zero elements*. It differs from **404** on a single-ID lookup endpoint, and differs from **204 No Content** because 204 carries no response body for the client to parse.

### 5.2. A Single Element in a List Must Not Turn into a Single Object

~~~json
{
  "data": [{"id": "ord_901", "status": "paid"}],
  "meta": {"returned_count": 1}
}
~~~

This abbreviated example illustrates the rule that **data remains an array** when the list has one element. In an API using the earlier envelope, real responses must still include all promised pagination and link fields per the schema.

### 5.3. Missing Fields and Null Values Are Not Synonymous

For every field, the contract must distinguish:

- **Omitted:** the field is not returned in this representation or is optional.
- **null:** the field is present yet currently has no value under defined semantics.
- **[]**: a valid collection that currently contains zero elements.
- **{}**: a valid object with no properties; never arbitrarily substitute it for a missing resource.

For instance, **"next_cursor": null** can be defined as the end of pagination, whereas omitting **"customer_id"** vs **"customer_id": null** can carry different meanings in an API supporting guest checkouts. The schema must define which fields are required and which types allow `null`.

### 5.4. HTTP Status Codes Still Carry Their Own Semantics

Rules to maintain alongside body choices:

| Scenario | Common HTTP status | Body |
| --- | --- | --- |
| Read single resource | 200 OK | Resource object or envelope containing object |
| Read collection successfully, even if empty | 200 OK | Array or envelope containing array |
| Create resource synchronously | 201 Created | May return resource representation; **Location** usually points to new URI |
| Success with no body returned | 204 No Content | No body |
| Resource by ID does not exist | 404 Not Found | Per API error contract |

Never inspect only JSON to guess success or failure: HTTP status codes and error structures are also part of the communication contract.

## 6. Using JSON Schema to Lock Structural Meaning

The list response example in Section 3 can be described using JSON Schema Draft 2020-12 below. **$defs.order** defines the order representation and can be reused in the single-resource endpoint schema.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrdersListResponse",
  "type": "object",
  "required": ["data", "meta", "links"],
  "properties": {
    "data": {
      "type": "array",
      "items": {"$ref": "#/$defs/order"}
    },
    "meta": {
      "type": "object",
      "required": ["returned_count", "pagination"],
      "properties": {
        "returned_count": {"type": "integer", "minimum": 0},
        "pagination": {
          "type": "object",
          "required": ["limit", "has_more", "next_cursor"],
          "properties": {
            "limit": {"type": "integer", "minimum": 1},
            "has_more": {"type": "boolean"},
            "next_cursor": {"type": ["string", "null"]}
          }
        }
      }
    },
    "links": {
      "type": "object",
      "required": ["self", "next"],
      "properties": {
        "self": {"type": "string"},
        "next": {"type": ["string", "null"]}
      }
    }
  },
  "$defs": {
    "order": {
      "type": "object",
      "required": ["id", "status", "customer_id", "total", "created_at"],
      "properties": {
        "id": {"type": "string"},
        "status": {"type": "string"},
        "customer_id": {"type": "string"},
        "total": {
          "type": "object",
          "required": ["amount", "currency"],
          "properties": {
            "amount": {"type": "integer", "minimum": 0},
            "currency": {"type": "string", "pattern": "^[A-Z]{3}$"}
          }
        },
        "created_at": {"type": "string", "format": "date-time"}
      }
    }
  }
}
~~~

This schema defines the **types and presence** of fields: **data** must be an array, **returned_count** a non-negative integer, **has_more** a boolean, and **next_cursor** either a string or null. **format: date-time** uses RFC 3339 date-time representation; test suites must enable format validation if the schema validator does not validate formats by default.

Several **relational invariants** are not expressed in this schema and must be verified by business logic tests:

- **returned_count** must equal the number of items in **data**.
- **returned_count** does not exceed the applied **limit**, if the contract defines limit as maximum page size.
- When **has_more = false**, **next_cursor** and **links.next** must be **null** under the example convention.
- When **has_more = true**, the API must provide a way to fetch the next page; here both cursor and next link must be non-null.

The schema for **GET /v1/orders/{id}** defines **data** as an object referencing **order**, rather than an array. In real projects, schemas should be published via OpenAPI or equivalent contract docs so clients, servers, and test suites share them. When evolving schemas, evaluate compatibility before adding required fields, changing types, renaming fields, or altering envelope shapes.

## 7. Design Choices and Consequences for Integrating Systems

| Choice | When suitable | Considerations |
| --- | --- | --- |
| Top-level array | Short results, simple structure, rarely changes | Hard to add response-level metadata without changing shape |
| Envelope object with **data**, **meta**, **links** | Lists needing pagination, navigation, metadata | Adds one nesting layer; requires consistent field naming |
| Array of resource objects | Ordered lists needing iteration, filtering, or pagination | Must define identity keys, ordering, and next-page retrieval |
| Object map keyed by ID | Primary need is direct lookup by key | Dynamic keys are harder to constrain in schemas; cannot replace list ordering |
| Embed related resources | Clients routinely need related data in one request | Larger payloads, more complex authorization and freshness |
| Return IDs or links to related resources | Keeps representations lean, separates resource lifecycles | Clients may need extra requests or batching mechanisms |

A common problem is designing similar endpoints with inconsistent names: one uses **items**, another **records**, another **results**, even though all represent lists. Such variations multiply branching logic in integrators. Standardize on one convention across the API and allow exceptions only when semantics genuinely differ.

For pagination, publish at least:

- How stable ordering is defined (e.g., by **created_at**, then by **id** to break ties).
- Meaning of **limit**, maximum allowed value, and behavior when clients request above the maximum.
- How cursors or offsets work, expiration windows if any, and termination conditions.
- Whether filters and sort order are preserved across subsequent pages.
- Whether mutating data during traversal can cause duplicates or skipped items; if a consistent snapshot is needed, the API must provide an appropriate mechanism.

For example, when syncing 30,000 orders, a client **must not assume a page of 100 items is the complete result**. The client should follow **links.next** until it is `null`, track processed IDs per sync requirements, and handle deduplication if data can shift between pages.

~~~js
let nextUrl = "/v1/orders?status=paid&limit=100";

while (nextUrl !== null) {
  const response = await fetch(nextUrl);
  if (!response.ok) throw new Error("Unable to load orders list");

  const body = await response.json();
  for (const order of body.data) {
    await syncOrder(order); // Client-defined business handler
  }

  nextUrl = body.links.next;
}
~~~

This illustrative snippet assumes **links.next** uses a same-origin URI and the API honors its defined contract; production clients must also handle authentication, rate limits, timeouts, and retries per integration policy.

## 8. Representation Mistakes to Avoid

| Error-prone representation | Consequence | Fix |
| --- | --- | --- |
| Detail endpoint sometimes returns object, sometimes array | Clients must guess types from data | Commit to one schema per response kind |
| Empty list returns **null** or **{}** | Loses collection semantics | Return **[]** in the list data field |
| Setting **total_count** equal to current page size | Clients misread total matching records | Use **returned_count** and only return total when computable and well-defined |
| Putting **has_more** inside each order element | Page metadata duplicated and error-prone | Place result-set metadata at the collection level |
| Switching monetary amounts between integer and string across orders | Clients struggle to validate and compute accurately | Define consistent types, units, precision, and rules |
| Returning **next_cursor** without defining stop condition | Clients loop forever or miss data | Explicitly define **has_more**, `null` cursor, and next link |
| Making **ETag** or **Cache-Control** business properties | Blurs content and HTTP mechanisms | Use HTTP headers for their intended functions |

## 9. Workflow for Choosing a Structure for a New Endpoint

1. **Determine cardinality:** single resource, list, or aggregate result?
2. **Define the business object:** which attributes belong to the resource, and which relations should use IDs, links, or embedded objects?
3. **Identify needed metadata:** pagination, totals, filters, links; which info belongs in HTTP headers?
4. **Pick a fixed shape:** direct or envelope; consistent field names regardless of element count.
5. **Describe via schema:** types, required fields, nullability, date-time formats, and numeric units.
6. **Test edge cases:** 0/1/n elements, ID not found, last page, expired cursor, optional values, errors, and data changes across pages.
7. **Check evolution readiness:** can old clients keep processing if metadata or optional fields are added?

### Self-Check Question

An API exposes **GET /v1/products** for product synchronization. Currently it returns a top-level array, but a new requirement asks for cursor pagination and the number of records returned per page. Would you keep the top-level array and move metadata into headers, or migrate to an envelope with **data**, **meta**, and **links**? State the impact on existing clients, how to define the new schema, and how to distinguish an empty page from a product ID not found.

**Key takeaway:** JSON shape is part of the API contract. Objects represent single resources, arrays represent item collections, metadata describes result-set scope or navigation, and HTTP headers convey protocol info. Clear and stable structures let integrating systems process data accurately without guessing from each response.
