# Representing self, collection, next, and Business Relations

> **Module:** INTEGRATION_API_REST — designing REST APIs based on resources, URIs, HTTP methods and status codes, with explicit data contracts. Practical topics include pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing with Java/Spring or equivalent technologies.  
> **Chapter:** Hypermedia.  
> **Focus:** Representing `self`, `collection`, `next`, and **business relations** in REST APIs, enabling clients to discover resources and next steps from responses instead of relying solely on manually assembled URIs.

## 1. Problem: How Does a Client Know the Next Step?

A B2B application needs to display an order list, open order details, view an invoice, and load the next page. A common integration pattern hardcodes URIs in the frontend:

```text
GET /api/orders?status=PAID&size=20&page=0
GET /api/orders/{id}
GET /api/invoices/{invoiceId}
GET /api/orders?status=PAID&size=20&page=1
```

This works initially. However, when the backend switches to cursor pagination, changes the invoice path, or forbids viewing invoices for certain order types, the client ends up holding scattered URL and status rules.

**Hypermedia** lets the server return data **alongside meaningful links**:

- `self`: links to the resource that the current representation describes.
- `collection`: from an item, links to the collection containing that item.
- `next`: from a page of results, links to the next page.
- **Business relations**: from an order, links to customer, invoice, shipment, cancellation policy, or another related domain-defined resource.

Example of a result page:

```json
{
  "_links": {
    "self": {"href": "/api/orders?status=PAID&size=2"},
    "next": {"href": "/api/orders?status=PAID&size=2&cursor=eyJ..."}
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-102",
        "status": "PAID",
        "_links": {
          "self": {"href": "/api/orders/ord-102"},
          "collection": {"href": "/api/orders"},
          "https://api.example.com/rels/invoice": {
            "href": "/api/invoices/inv-102"
          }
        }
      }
    ]
  }
}
```

This follows **HAL** (Hypertext Application Language) conventions with media type `application/hal+json`. Clients can look up `_links.next.href` to fetch the next page without incrementing `page` or decoding `cursor`.

**Learning outcomes:** after this lesson, you can explain the semantics of each relation, produce properly scoped HAL responses, design state- and permission-driven business links, implement them in Spring HATEOAS, specify OpenAPI contracts, and write traversal tests.

## 2. What Is a Link Relation?

An HTTP hyperlink carries more than a target URI. It has a **link relation**, describing the meaning of the connection from the **current context** (*link context*) to the **target resource** (*link target*).

```mermaid
flowchart LR
    C["Context: Order ord-102"]
    C -->|"rel=self"| S["/api/orders/ord-102"]
    C -->|"rel=collection"| L["/api/orders"]
    C -->|"rel=invoice"| I["/api/invoices/inv-102"]
```

A link can be modeled simply as:

```text
(context, relation, target, [link attributes])
```

- **Context:** the response/representation that the link describes.
- **Relation:** the meaning of the connection, such as `self` or `next`.
- **Target:** the `href` destination.
- **Other attributes:** display title, expected media type, language, or template flag depending on format.

Under the **RFC 8288** Web Linking model, common relation names may be registered in the registry; extension relations may be identified by URIs. Never invent a different meaning for standardized relation names.

### 2.1. Distinguishing URI from Relation

```json
{
  "_links": {
    "self": {
      "href": "/api/orders/ord-102"
    }
  }
}
```

`self` is the **relation**; `/api/orders/ord-102` is the **target**. The client looks up the meaning "current resource" and uses the server-provided target.

If the server changes the target to `/v2/orders/ord-102`, clients navigating via links can keep working, provided methods/representations and related contracts remain compatible. **Hypermedia does not guarantee every API change is backward-compatible**: clients still depend on relation semantics, data schemas, states, and supported methods.

### 2.2. A Link Is Not Automatically an Action

`href` in a HAL link usually identifies a **resource address**, not whether to `POST`, `PUT`, or `DELETE`. For instance:

```json
{
  "_links": {
    "https://api.example.com/rels/payment-options": {
      "href": "/api/orders/ord-102/payment-options"
    }
  }
}
```

The link indicates a resource holding payment options exists. It is **not sufficient** to assert that sending `POST` to `href` will pay, which body fields are needed, or where the idempotency key goes.

To describe operations with methods and input fields, APIs can use **HAL-FORMS**, **Siren**, profile/affordance metadata, or another form contract. Those structures must be documented under the corresponding media type rather than inferred solely from `rel`.

## 3. self: The Current Resource or Representation

### 3.1. Meaning

`self` links to the **resource identified as the current context** of the representation. In an order detail response:

```http
GET /api/orders/ord-102 HTTP/1.1
Host: api.example.com
Accept: application/hal+json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "id": "ord-102",
  "status": "PAID",
  "totalAmount": 1250000,
  "_links": {
    "self": {"href": "/api/orders/ord-102"}
  }
}
```

The client can store and follow `self` to reload the current state. `self` is not an "update" method, nor does it imply the resource is read-only via GET. Allowed HTTP methods and mutation contracts must be documented separately.

### 3.2. self on a Result Page

For filtered/paginated sets, the context is the **specific page of results**, not necessarily the entire collection:

```json
{
  "_links": {
    "self": {
      "href": "/api/orders?status=PAID&size=20&cursor=abc123"
    }
  }
}
```

Omitting `cursor` or `status` from `self` causes the link to point to **the first page or a different slice**, rather than the current page. Therefore, define the page representation URI with normalized query parameters, including size limits and ordering.

To let clients return to the full collection, provide another suitably named link, such as `collection` when the context is an item, or a domain-specific relation if required.

### 3.3. Is self Always the Canonical URL?

Not necessarily. A system with multiple URIs/representations may define a dedicated canonical URI. When a canonical link is needed, use the proper relation and policy; **do not assume `self` is always synonymous with a single canonical link across every representation**.

What matters is that `self` matches the **representation context** the client received, rather than pointing arbitrarily to another endpoint just because they share an ID.

## 4. collection: Which Set Does an Item Belong To?

The `collection` relation is typically used **from a member** to the set containing that member.

Example GET on order details:

```json
{
  "id": "ord-102",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/api/orders/ord-102"
    },
    "collection": {
      "href": "/api/orders"
    }
  }
}
```

**Client behavior:** while viewing details, the user can follow `collection` to return to the order list in an appropriate context.

### 4.1. collection Does Not Mean "Next Page"

`collection` expresses **membership in a set**, not forward pagination. The next page uses `next`. Never substitute `collection` for `next` and expect clients to construct `page+1` queries.

### 4.2. An Item Can Belong to Multiple Collections

For example, product `p-42` belongs to both the general catalog and the "promotional items" group. Depending on the model and hypermedia format, a single relation may have **multiple link targets**:

```json
{
  "id": "p-42",
  "_links": {
    "self": {
      "href": "/api/products/p-42"
    },
    "collection": [
      {"href": "/api/products", "title": "All products"},
      {"href": "/api/promotions/summer/products", "title": "Promotional products"}
    ]
  }
}
```

Clients should not assume `_links.collection` is always a single object if the contract permits arrays. Emitting multiple targets must reflect **actual collection memberships** and API access policies.

If a client needs to return to the **exact filtered list the user was viewing**, a `collection` link to `/api/products` may not preserve the original filter/sort. You can link to filtered sets where appropriate or let the client retain the `self` link of the list page it came from. Avoid stuffing entire UI navigation histories into resource links solely to mimic a Back button.

## 5. next: Navigating to the Next Result Page

In **collection pagination**, `next` links from the current page to the following page under the **same query rules**.

```mermaid
flowchart LR
    P1["Page 1<br/>ord-105, ord-104"]
    P2["Page 2<br/>ord-103, ord-102"]
    P3["Page 3<br/>ord-101"]
    P1 -->|"rel=next"| P2
    P2 -->|"rel=next"| P3
```

An illustrative HAL page:

```http
GET /api/orders?status=PAID&size=2 HTTP/1.1
Accept: application/hal+json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "_links": {
    "self": {
      "href": "/api/orders?status=PAID&size=2"
    },
    "next": {
      "href": "/api/orders?status=PAID&size=2&cursor=c_v1_f3A"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-105",
        "status": "PAID",
        "_links": {
          "self": {"href": "/api/orders/ord-105"},
          "collection": {"href": "/api/orders"}
        }
      },
      {
        "id": "ord-104",
        "status": "PAID",
        "_links": {
          "self": {"href": "/api/orders/ord-104"},
          "collection": {"href": "/api/orders"}
        }
      }
    ]
  }
}
```

Token `c_v1_f3A` here is only an **illustrative placeholder string**. Real tokens must be server-issued with scope enforcement and integrity checks if they encode query-affecting parameters.

### 5.1. next Must Preserve Query Scope

If the first page used:

```text
status=PAID
size=2
sort=createdAtDesc
tenant=from authenticated principal
```

then `next` must continue **the same result set and ordering**. Do not let a frontend resubmit a `PAID` cursor alongside a `CANCELLED` filter or modified size while the backend blindly accepts the old marker.

Rules:

1. Server **builds the complete next link** using normalized query parameters and the issued cursor.
2. Cursors are **opaque data**; clients do not parse or alter positions.
3. Server binds/validates cursors against filter, sort, tenant, and expiry, while **re-checking permissions on every request**.
4. When changing filter or sort, the client restarts from the first page instead of reusing an old cursor.
5. On expired cursors, return a contracted error (e.g., `400` with Problem Details) guiding the client to reload from page one.

### 5.2. When Is next Absent?

If at query time the server determines no further items remain for the next page, it can **omit `next`** from `_links`:

```json
{
  "_links": {
    "self": {
      "href": "/api/orders?status=PAID&size=2&cursor=c_v1_end"
    }
  },
  "_embedded": {
    "orders": [
      {"id": "ord-101", "_links": {
        "self": {"href": "/api/orders/ord-101"}
      }}
    ]
  }
}
```

Avoid returning `"next": null` in HAL when the contract uses **absence of the relation** to signal no further page. For empty responses, preserve the published shape and handle `_embedded` naming consistently.

Absence of `next` **does not guarantee** no new data will arrive in the future. It only describes the state within that query's scope and timestamp per server semantics.

### 5.3. next Does Not Create an Immutable Snapshot

If a new order arrives while a client paginates, keyset pagination avoids duplicates from offset drift, yet deletions, updates to sort/filter fields, or late-arriving data can still cause discrepancies. If the business requires traversing **a fixed point-in-time snapshot**, the API needs dedicated snapshot/watermark mechanisms and expiration rules.

Hypermedia solves **how to discover the path forward**, not every pagination data-consistency problem.

## 6. Domain Business Relations

Beyond `self`, `collection`, and `next`, an API needs to tell clients **how domain resources relate**:

- An order has a **customer** who placed it.
- An order has an **invoice** once an invoice is issued.
- An order has a **shipment/tracking** resource once handed to a carrier.
- An order has **payment options** while awaiting payment.
- An order has **cancellation rules** or cancellation requests in specific states.

Paid order example:

```json
{
  "id": "ord-102",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/api/orders/ord-102"
    },
    "collection": {
      "href": "/api/orders"
    },
    "https://api.example.com/rels/customer": {
      "href": "/api/customers/c-23"
    },
    "https://api.example.com/rels/invoice": {
      "href": "/api/invoices/inv-102"
    }
  }
}
```

Here, `customer` and `invoice` are **domain relations**, identified by custom URIs. Targets can change while relation semantics stay intact.

### 6.1. Standard Relations vs. Extension Relations

| Relation | Kind | Meaning in Example | What Can the Client Do? |
|---|---|---|---|
| `self` | Common/registered relation | Current resource | Follow link to fetch current representation |
| `collection` | Common/registered relation | Set the item belongs to | Navigate to related list |
| `next` | Common/registered relation | Next page in sequence | Continue pagination |
| `prev` | Common/registered relation | Previous page in sequence | Navigate backward if supported |
| `https://api.example.com/rels/invoice` | Extension relation | Order's invoice | Open invoice subject to access control |
| `https://api.example.com/rels/customer` | Extension relation | Order's customer | Open customer resource if permitted |
| `https://api.example.com/rels/payment-options` | Extension relation | Payment options resource | Retrieve options and further documented actions |
| `https://api.example.com/rels/tracking` | Extension relation | Shipping/tracking info | View delivery status |

`api.example.com` URIs are **hypothetical examples**; real systems must use a namespace they own, publish, and maintain. Never assume arbitrary strings like `"pay"` or `"approve"` are registered relations.

### 6.2. Using CURIEs to Shorten Extension Relations in HAL

HAL supports **CURIE** notation to abbreviate extension relation names. Example:

```json
{
  "id": "ord-102",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/api/orders/ord-102"
    },
    "collection": {
      "href": "/api/orders"
    },
    "curies": [
      {
        "name": "shop",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "shop:invoice": {
      "href": "/api/invoices/inv-102"
    },
    "shop:customer": {
      "href": "/api/customers/c-23"
    }
  }
}
```

Per this declaration, `shop:invoice` resolves to `https://api.example.com/rels/invoice`. It keeps JSON concise and scoped, provided the client understands HAL CURIE rules or uses a compliant library.

**Do not mistake `curies` for a direct link to an invoice resource.** It is a template for expanding relation names; `shop:invoice` and `shop:customer` hold the actual navigational targets.

### 6.3. Avoid Endpoint Names in Place of Business Semantics

Compare two styles:

```json
{
  "_links": {
    "getInvoice": {
      "href": "/api/invoices/inv-102"
    }
  }
}
```

versus:

```json
{
  "_links": {
    "https://api.example.com/rels/invoice": {
      "href": "/api/invoices/inv-102"
    }
  }
}
```

`getInvoice` reflects how a developer thinks about an RPC call, whereas `invoice` is a **domain relationship** between an order and an invoice. Well-designed relations express stable semantics independent of method names in source code or controller endpoints.

Some relations genuinely represent operations, yet still require explicit action execution contracts to avoid assuming "see a link, send a POST."

## 7. State-Dependent Links and Business Behavior

A core advantage of hypermedia is **links appearing in line with resource state**. Example:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit
    PENDING_PAYMENT --> PAID: payment succeeded
    PENDING_PAYMENT --> CANCELLED: cancel
    PAID --> FULFILLING: start fulfillment
    FULFILLING --> SHIPPED: ship
    SHIPPED --> DELIVERED: deliver
```

These transitions illustrate a hypothetical domain; each system must specify who has transition permissions, preconditions, transactions, and reversibility.

### 7.1. Example: Order Awaiting Payment

```json
{
  "id": "ord-103",
  "status": "PENDING_PAYMENT",
  "_links": {
    "self": {"href": "/api/orders/ord-103"},
    "collection": {"href": "/api/orders"},
    "https://api.example.com/rels/payment-options": {
      "href": "/api/orders/ord-103/payment-options"
    },
    "https://api.example.com/rels/cancellation-policy": {
      "href": "/api/orders/ord-103/cancellation-policy"
    }
  }
}
```

The server emits `payment-options` only if the caller has permission to **view payment options** in this state. The target is a readable resource, not a command executing a transaction.

### 7.2. Example: Paid Order with Invoice

```json
{
  "id": "ord-103",
  "status": "PAID",
  "_links": {
    "self": {"href": "/api/orders/ord-103"},
    "collection": {"href": "/api/orders"},
    "https://api.example.com/rels/invoice": {
      "href": "/api/invoices/inv-103"
    }
  }
}
```

At this stage, the server omits `payment-options` since it is no longer meaningful; instead, `invoice` appears if the invoice exists and the caller is authorized to access it.

**Important:** an absent relation **does not always mean** the behavior is permanently forbidden. A link might be absent due to current state, permissions, compact projections, disabled feature flags, uncreated resources, or transient errors. Contracts must document when links are expected; clients handle absence safely.

### 7.3. Never Use Link Lists to Replace Authorization

Even when an API hides a payment link from unauthorized users, a client can still call a known URI or replay an old link. Therefore:

- **Showing a link** only hints at available navigation/capabilities; it never grants access.
- Every request to a target endpoint must undergo **authentication, authorization, and current-state checks**.
- Servers must guard against race conditions: a cancel link may be emitted while `PENDING_PAYMENT`, yet before the user clicks, the order transitions to `PAID`.
- Return `403`, `404`, `409`, or `412` per exact semantics instead of assuming clients follow link flows faithfully.

## 8. Hypermedia and State-Changing Actions

Hypermedia is not just link lists for GET. A client may need to know **how to perform an action**: HTTP method, target URI, body format, required fields, and preconditions.

### 8.1. Navigation Links vs. Action Affordances

| Information | Plain HAL Link | Form/Action with Metadata |
|---|---|---|
| Business relation | Has `rel` | May have relation/name |
| Target address | Has `href` | Has target/action URL |
| HTTP method | **Not inherently present** | Can declare `POST`/`PATCH`/`DELETE` |
| Body Content-Type | Not inherently present | Can specify |
| Required input fields | Not fully described | Can be described |
| `If-Match` or idempotency key | Needs separate contract | Can be expressed or referenced |
| Valid permission | **Always checked on server** | **Still always checked on server** |

Avoid returning only:

```json
{
  "_links": {
    "pay": {"href": "/api/orders/ord-103/pay"}
  }
}
```

and expecting clients to guess whether to `POST` or `GET`. Besides needing to define `pay` as an extension relation, **GET must never be used to charge money or mutate state**.

### 8.2. Example Explicitly Described Action

With **HAL-FORMS** (media type `application/prs.hal-forms+json`), an operation template can be described. This example **illustrates core fields** and does not replace a full payment contract:

```http
HTTP/1.1 200 OK
Content-Type: application/prs.hal-forms+json

{
  "id": "ord-103",
  "status": "PENDING_PAYMENT",
  "_links": {
    "self": {
      "href": "/api/orders/ord-103"
    }
  },
  "_templates": {
    "default": {
      "title": "Initiate payment request",
      "method": "POST",
      "target": "/api/orders/ord-103/payment-attempts",
      "contentType": "application/json",
      "properties": [
        {
          "name": "paymentMethodId",
          "required": true
        }
      ]
    }
  }
}
```

Here metadata declares **POST** and the input field. Production endpoints still require authentication rules, idempotency keys, `202/201/409` statuses, error details, and asynchronous payment handling if applicable. Do not treat this snippet as a full production payment design.

**Note:** plain HAL uses `_links`/`_embedded`; HAL-FORMS and Siren add their own action descriptions. **Never mix properties from one format arbitrarily into another media type** and claim standard compliance.

### 8.3. Does Every API Need Hypermedia?

Not every product requires hypermedia-driven workflow navigation. For machine-to-machine integrations with fixed contracts, versioned URIs, and managed OpenAPI/SDKs, plain JSON APIs can suffice. Hypermedia shines when:

- Clients need to **discover related resources**.
- Workflows are stateful and valid next steps change with state.
- Servers want control over pagination links without clients constructing URIs.
- Systems involve many resource types or diverse long-lived clients.
- New capabilities must be introduced compatibly for relation-aware clients.

In return, servers must maintain stable relations/profiles, generate accurate links, test across states, and maintain format-aware client libraries.

## 9. HAL: Representing Links and Embedded Resources

**HAL** relies on special members:

- `_links`: maps relation names to a link object or array of link objects.
- `_embedded`: related resources embedded in the response to save round-trips.
- `href`: link target URI.
- `templated`: marks a URI Template requiring expansion before use.
- `title`, `type`, and other link attributes: optional metadata per format/need.

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "_links": {
    "self": {"href": "/api/orders?status=PAID&size=2"},
    "next": {"href": "/api/orders?status=PAID&size=2&cursor=c_v1_f3A"},
    "curies": [{
      "name": "shop",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    }]
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-105",
        "status": "PAID",
        "_links": {
          "self": {"href": "/api/orders/ord-105"},
          "collection": {"href": "/api/orders"},
          "shop:invoice": {"href": "/api/invoices/inv-105"}
        }
      },
      {
        "id": "ord-104",
        "status": "PAID",
        "_links": {
          "self": {"href": "/api/orders/ord-104"},
          "collection": {"href": "/api/orders"}
        }
      }
    ]
  }
}
```

`shop:invoice` appears only for orders with an invoice that the caller is authorized to view. Clients must not assume `_embedded.orders` includes **every** detail field of an order; it can be a summary projection. Follow `self` and the resource contract whenever full current data or actions are needed.

### 9.1. Embedded Resources Do Not Replace Relations

Embedding orders inside a list optimizes round-trips, yet items should still carry `self` so clients can open full details independently. `_embedded` is not the primary mechanism defining relationships; `_links` provides navigable targets and semantics.

Over-embedding inflates payloads, triggers N+1 queries, and risks leaking data. Use pagination, projections, and proper access policies; avoid embedding complete payment histories and customer records just because a relation exists.

### 9.2. URI Templates

A link with `templated: true` can hold a URI Template, such as:

```json
{
  "_links": {
    "curies": [{
      "name": "shop",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    }],
    "shop:search": {
      "href": "/api/orders{?status,size}",
      "templated": true
    }
  }
}
```

Clients need an **RFC 6570-compliant URI Template** library to expand `status` and `size` with proper encoding. Never send the literal `/api/orders{?status,size}` as a finished URI.

Allow only API-accepted parameters, constrain values, and verify permissions server-side. Listing `status` and `size` in a template never grants access to every status across every tenant.

### 9.3. HAL and Other Hypermedia Formats

| Format / Mechanism | Characteristics | When to Choose? |
|---|---|---|
| **HAL JSON** (`application/hal+json`) | Simple `_links` and `_embedded` for navigation | Resource graphs and pagination |
| **HTTP Link header** (RFC 8288) | Transports relations in headers independent of JSON body | Metadata links, non-HAL bodies, pagination |
| **HAL-FORMS** | Adds templates describing actions and inputs | Workflows needing method/body affordances |
| **Siren** | Represents entities, links, actions, and sub-entities | Metadata-rich workflows/actions |
| **JSON:API** | Dedicated rules for `links`, resources, and relationships | APIs adopting the full JSON:API contract |
| **Plain JSON + custom links** | Custom `links` structure and semantics | Systems with strong reasons and readiness to maintain custom contracts |

Never label payloads with `application/hal+json` if they deviate from HAL structure. Whichever format is selected, clients and OpenAPI must agree on how links are parsed. Never ship half HAL and half JSON:API without documenting a new format.

## 10. HTTP Link Headers Alongside HAL

Hypermedia can live in HTTP headers. Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders/ord-102>; rel="self"
Link: </api/orders>; rel="collection"

{
  "id": "ord-102",
  "status": "PAID"
}
```

For lists:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders?status=PAID&size=2>; rel="self"
Link: </api/orders?status=PAID&size=2&cursor=c_v1_f3A>; rel="next"

{"data":[{"id":"ord-105"},{"id":"ord-104"}]}
```

`Link` headers convey relations without **describing JSON body shapes or complete actions**. Headers and HAL bodies can be used together where sensible, provided they **never contradict each other**. If a proxy/gateway injects links, verify the final relations and targets clients observe.

RFC 8288 allows multiple link-values inside a single header field per HTTP syntax. Examples here split headers for readability; runtimes or gateways may combine them validly.

## 11. How Should a Hypermedia Client Navigate?

A minimal client only needs to know the API **entry point** and the relations it cares about, then follow links:

```mermaid
flowchart TD
    ENTRY["GET /api<br/>API entry point"] --> DISCOVER["Find orders link relation"]
    DISCOVER --> PAGE["GET orders collection"]
    PAGE --> NEXT{"rel=next present?"}
    NEXT -->|Yes| PAGE2["GET next href"]
    NEXT -->|No| END["End of current page sequence"]
    PAGE --> ITEM["Select item / follow self"]
    ITEM --> REL{"invoice relation present?"}
    REL -->|Yes| INVOICE["GET invoice href"]
    REL -->|No| NO["Do not display invoice navigation"]
```

### 11.1. Entry Point Can Advertise Collections

```http
GET /api HTTP/1.1
Accept: application/hal+json
```

```json
{
  "_links": {
    "self": {"href": "/api"},
    "curies": [{
      "name": "shop",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    }],
    "shop:orders": {"href": "/api/orders"},
    "shop:catalog": {"href": "/api/products"}
  }
}
```

The client recognizes `shop:orders` and follows the server-provided URI. It does not need `/api/orders` hardcoded in source code, though it still needs **relation semantics and media type** knowledge for valid navigation.

### 11.2. Client Pseudocode

```text
entry = http.get(apiEntryPoint, Accept="application/hal+json")
ordersUrl = requireLink(entry, "shop:orders").href

page = http.get(ordersUrl)
while true:
    render(page._embedded.orders)

    next = optionalLink(page, "next")
    if next is absent:
        break

    // Preserve server-issued href; resolve relative URIs properly.
    page = http.get(resolveUri(page.requestUri, next.href))
```

The client **does not** decode cursors, increment page numbers, assume every page holds the same item count, or reuse user A's links in user B's session.

### 11.3. Resolving Relative URIs and Navigation Security

An `href` like `/api/orders/ord-102` is a valid relative URI-reference in context. Clients must resolve it against the response's base URI per standard URI rules rather than concatenating strings arbitrarily.

Client safeguards:

- Never automatically forward sensitive Authorization headers to an **untrusted host** merely because a link points there.
- Enforce origin/scheme allowlists matching the API and redirect boundaries.
- Use HTTPS for protected traffic; reject `javascript:` or disallowed schemes in browsers.
- Handle missing, altered, or invalid links with observable errors rather than silently falling back to hardcoded URIs outside the contract.
- For stable SDKs, test compatibility against relations and representations rather than exact full URL strings.

## 12. Spring Boot with Spring HATEOAS

Spring HATEOAS offers `Link`, `EntityModel`, `CollectionModel`, `PagedModel`, and link builders for hypermedia responses. In Spring Boot, `spring-boot-starter-hateoas` is normally included for HAL serialization support.

### 12.1. DTO and Collection Relation Naming

```java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(
        String id,
        String status,
        String invoiceId
) {}
```

`@Relation` specifies the names used when the framework determines item and collection relations. For `_embedded.orders`, test serialization on your actual Spring HATEOAS version, especially when wrapping DTOs in `EntityModel` or working with erased generic list types.

### 12.2. Illustrative Controller

```java
import java.security.Principal;
import java.util.List;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.UriComponentsBuilder;

@RestController
public class OrderCollectionController {
    private final OrderQueryService service;

    public OrderCollectionController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping(
        path = "/api/orders",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    public ResponseEntity<CollectionModel<EntityModel<OrderView>>> list(
            @RequestParam(defaultValue = "PAID") String status,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String cursor,
            Principal principal) {

        // Service checks identity, tenant, permissions, filter,
        // size bounds, and cursor before querying.
        OrderSlice slice = service.findVisible(principal, status, size, cursor);

        List<EntityModel<OrderView>> items = slice.items().stream()
                .map(this::toModel)
                .toList();

        CollectionModel<EntityModel<OrderView>> page =
                CollectionModel.of(items);

        page.add(Link.of(listHref(status, size, cursor)).withSelfRel());

        if (slice.nextCursor() != null) {
            page.add(Link.of(
                    listHref(status, size, slice.nextCursor())
                ).withRel(IanaLinkRelations.NEXT));
        }

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(page);
    }

    private EntityModel<OrderView> toModel(OrderView order) {
        EntityModel<OrderView> model = EntityModel.of(order);

        model.add(Link.of(itemHref(order.id())).withSelfRel());
        model.add(Link.of("/api/orders")
                .withRel(IanaLinkRelations.COLLECTION));

        // Advertise relation only when invoice exists and caller
        // is allowed to see it. Real authorization must also run
        // on the invoice endpoint itself.
        if (order.invoiceId() != null) {
            model.add(Link.of(invoiceHref(order.invoiceId()))
                .withRel("https://api.example.com/rels/invoice"));
        }
        return model;
    }

    private String listHref(String status, int size, String cursor) {
        UriComponentsBuilder builder =
                UriComponentsBuilder.fromPath("/api/orders")
                    .queryParam("status", status)
                    .queryParam("size", size);

        if (cursor != null) {
            builder.queryParam("cursor", cursor);
        }
        return builder.encode().build().toUriString();
    }

    private String itemHref(String id) {
        return UriComponentsBuilder.fromPath("/api/orders/{id}")
                .encode().buildAndExpand(id).toUriString();
    }

    private String invoiceHref(String id) {
        return UriComponentsBuilder.fromPath("/api/invoices/{id}")
                .encode().buildAndExpand(id).toUriString();
    }
}
```

`OrderQueryService`, `OrderSlice`, and actual DTOs are project-defined types. `OrderSlice` might hold `List<OrderView> items` and `String nextCursor`. These examples are **not standalone runnable code** and do not replace Spring Security configuration, repositories, error handling, or tests.

### 12.3. Items to Complete Before Production

1. **Authorization:** `service.findVisible` must resolve tenant from a trusted principal and return only authorized items/relations. Never trust tenant values from query params or cursors.
2. **Page size:** enforce server-side bounds (e.g., 1–100) and handle sort/filter/stale cursors per contract.
3. **URI generation:** use a trusted configured base URI/host. Never emit links pointing to arbitrary domains from untrusted `Host` or `Forwarded` headers behind a reverse proxy.
4. **Business relations:** the invoice link should be added only after verifying the caller has permission to discover it; `invoiceId != null` is **insufficient** in multi-tenant systems.
5. **Consistency:** return items and cursor from the same ordering and scope. Compute `nextCursor` from the last item actually returned, not the extra row queried to check `hasMore`.
6. **Empty collections:** Spring HATEOAS may require explicit type/collection relation hints when a list is empty. Test `_embedded` shape and client handling for empty responses.
7. **CURIEs:** the controller uses full relation URIs to avoid CURIE config dependencies. If emitting `shop:invoice` with `curies`, configure a `CurieProvider` in Spring HATEOAS and test JSON serialization.
8. **Caching:** private orders use `no-store` here; if private caching is allowed, design `ETag`, `Cache-Control`, and `Vary` with proper scope.
9. **Method semantics:** when linking to write operations, accompany them with affordances/contracts stating method and schema, and re-verify state/authorization at execution time.
10. **Error responses:** invalid/expired cursors and denied permissions need accurate HTTP status codes, optionally returning `application/problem+json` per RFC 9457.

### 12.4. Building Links Without Manual URI Concatenation

Spring HATEOAS provides `linkTo`/`methodOn` to derive links from controller mappings alongside utilities like `WebMvcLinkBuilder`. This reduces hardcoded path coupling during endpoint refactors. However, accurate URI generation still depends on routing, reverse proxies, URI templates, query parameters, and trusted host policies.

When behind an API Gateway, ensure forwarded headers are accepted only from **trusted proxies**. Trusting arbitrary client-sent `X-Forwarded-Host` values can inject attacker-controlled links. Issued links must use valid schemes/hosts, particularly for HTTPS and business callbacks.

## 13. How Does OpenAPI Describe Hypermedia?

OpenAPI documents operations, request/response schemas, and media types. To support hypermedia, declare **the link relations appearing in representations** alongside their conditions and meanings.

Simplified example:

```yaml
openapi: 3.0.3
info:
  title: Order API
  version: 1.0.0
paths:
  /api/orders:
    get:
      summary: List orders using cursor pagination
      description: >
        HAL response includes rel=self for the current page and rel=next
        when another page exists. Embedded items carry self and collection.
        Clients must not inspect or modify the next cursor.
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PAID, PENDING_PAYMENT, SHIPPED]
            default: PAID
        - name: size
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
          description: Opaque cursor supplied by rel=next
      responses:
        '200':
          description: >
            Page of orders. next may be absent when no further items exist
            within the cursor scope.
          content:
            application/hal+json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid cursor or query parameters
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: {type: string}
                  title: {type: string}
                  status: {type: integer}
                  detail: {type: string}
        '401':
          description: Authentication required
        '403':
          description: Insufficient permissions
components:
  schemas:
    HalLink:
      type: object
      required: [href]
      properties:
        href:
          type: string
        templated:
          type: boolean
        title:
          type: string
    OrderSummary:
      type: object
      properties:
        id: {type: string}
        status: {type: string}
        _links:
          type: object
          description: >
            self, collection, and domain relations.
            Extension relations are defined at the rel URI documentation.
          additionalProperties: true
    OrderPage:
      type: object
      required: [_links]
      properties:
        _links:
          type: object
          properties:
            self:
              $ref: '#/components/schemas/HalLink'
            next:
              $ref: '#/components/schemas/HalLink'
          additionalProperties: true
        _embedded:
          type: object
          properties:
            orders:
              type: array
              items:
                $ref: '#/components/schemas/OrderSummary'
```

**Limitations of OpenAPI:** schemas describe `_links` structure, yet cannot verify all **business state transitions and permission rules** causing links to appear or vanish. Provide state-based examples, per-relation documentation, contract tests, and end-to-end tests.

OpenAPI also includes a **Link Object** describing relationships between responses and operations in the spec. It is useful yet **not the same** as `_links` inside a runtime HAL response. Distinguish design documentation from the runtime hypermedia clients receive.

## 14. Testing with MockMvc and Contract Tests

### 14.1. What to Verify

| Test ID | Scenario | Expected Result |
|---|---|---|
| HYP-01 | GET first page | 200 and `application/hal+json`, includes `_links.self.href` |
| HYP-02 | Page with remaining data | Includes `_links.next.href` preserving filter/size |
| HYP-03 | Final page | Omits `_links.next` per contract |
| HYP-04 | Item in `_embedded` | Has `self` matching ID and `collection` pointing to set |
| HYP-05 | Order with issued invoice | Has `invoice` relation with valid target |
| HYP-06 | Order without invoice | Does not fabricate an `invoice` link |
| HYP-07 | Order state changes | Relations update with state and business eligibility |
| HYP-08 | Unauthorized user | No sensitive links leaked; target endpoint enforces permissions |
| HYP-09 | Wrong-scope/expired cursor | 4xx per contract; wrong page never returned |
| HYP-10 | Following `next` link | Returns correct next page without duplicates from bad cursor |
| HYP-11 | Empty list response | Response shape handled cleanly by client |
| HYP-12 | URI with special characters | Links encoded properly; no tokens leaked in query |
| HYP-13 | Proxy with forged Host header | Links never point to untrusted hosts |
| HYP-14 | Multiple relation targets | Client handles object/array links per contract |
| HYP-15 | HTTP Link header if used | Relations and targets match body consistently |
| HYP-16 | API changes path keeping relations | Clients following rel/href keep navigating seamlessly |

### 14.2. MockMvc Example

The illustrative test assumes the app configures `spring-boot-starter-hateoas`, security, tenant isolation, and order fixtures; **these are not executed test results**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHypermediaContractTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void firstPagePublishesSelfAndNext() throws Exception {
        // Assumes fixture seeds > 2 visible PAID orders.
        mockMvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("size", "2"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.next.href").exists())
            .andExpect(jsonPath(
                    "$._embedded.orders[0]._links.self.href").exists())
            .andExpect(jsonPath(
                    "$._embedded.orders[0]._links.collection.href")
                    .value("/api/orders"));
    }

    @Test
    void lastPageDoesNotInventNextLink() throws Exception {
        // Fixture has only 1 PAID order in query scope.
        mockMvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("size", "20"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.next").doesNotExist());
    }
}
```

Real tests should isolate fixtures per test method, supply appropriate principals/tenants, and verify `_embedded.orders` serialization under the active serializer. Beyond asserting "link exists," **follow the actual returned URI** to verify accessibility and preserved filters rather than asserting only static path strings.

### 14.3. Testing State- and Permission-Driven Links

A valuable test sequence:

1. Seed a `PENDING_PAYMENT` order in tenant A without an invoice.
2. GET details as an authorized tenant A user; verify `payment-options` is present and `invoice` is absent.
3. Transition order to `PAID`, create an authorized invoice, GET again; verify `invoice` appears and `payment-options` disappears per contract.
4. Call with a tenant B account; verify neither details nor tenant A's invoice link can be read.
5. Call a known invoice URI without permission; target server still rejects regardless of link absence.

**Key point:** link tests do not replace authorization tests on target endpoints. Even if a client guesses a URL, the backend must guard the resource via permission policies.

### 14.4. Testing Client Independence from Hardcoded Paths

In an integration test, a mock server can change the target of `shop:invoice` from `/api/invoices/inv-102` to `/api/billing/invoices/inv-102` while preserving the relation and target representation. A well-designed client will **follow href** and keep working.

This proves reduced coupling **to URIs**. It does not guarantee compatibility if you break relation semantics, body schemas, auth scopes, or HTTP methods without a migration strategy.

## 15. Common Anti-Patterns

### 15.1. self Pointing to a Different Resource

A representation of `/api/orders/ord-102` returns `self: /api/orders`. Clients trying to reload the order end up fetching the collection. Bind `self` to the exact context; use `collection` when pointing to the containing set.

### 15.2. Using collection Instead of next

A frontend wants the next page and appends `page=2` to `collection`. This defeats server-driven navigation and breaks with cursors. Always follow the current page's `next` link.

### 15.3. next Dropping Filters or Sort Order

Page one filters by `status=PAID`, yet `next` points to `/api/orders?cursor=...` without scope and the server fails to preserve scope inside the cursor. Page two mixes orders of other statuses. The server must issue complete links/tokens and enforce scope on subsequent requests.

### 15.4. Using a GET Link for Write Operations

A client visits `GET /orders/42/cancel` and the backend cancels the order. GET must be safe per HTTP; crawlers and prefetches can trigger unintended mutations. Use appropriate state-changing methods with authentication, CSRF protection where needed, and explicit affordances/contracts.

### 15.5. Treating Link Presence as Authorization

The backend emits an `invoice` link and forgets authorization on `GET /invoices/{id}`. Other users can guess URLs. Links are hints; target resources must protect themselves.

### 15.6. Arbitrary, Undocumented Relation Names

Each team uses different names: `invoice`, `getInvoice`, `bill`, `downloadBill`. Clients end up writing per-endpoint adapters. Define a stable relation vocabulary via URIs/registries with clear semantic docs.

### 15.7. Calling Arbitrary JSON "HAL"

A response contains `links: {"next":"..."}` yet sets `Content-Type: application/hal+json`, causing HAL clients to miss `_links.next.href`. Media type and structure must match.

### 15.8. Embedding Every Resource to Avoid Every Request

A collection of hundreds of orders embeds full payment histories, customers, and shipments for every item—spiking latency, memory, sensitive data exposure, and N+1 queries. Choose projections and bounded embedding wisely.

### 15.9. Testing Only IDs and Bodies, Ignoring Links

An API returns 200 with valid fields while `next` is broken, `collection` is missing, or invoice links leak across tenants. Test relations, targets, conditional presence, and authorization.

### 15.10. Building Absolute Links from Untrusted Host Headers

If an API uses raw client-sent `Host`/`X-Forwarded-Host` headers to generate links, responses can point to malicious domains. Configure trusted proxies, host allowlists, or a trusted base URL.

### 15.11. Clients Decoding Cursors to Fabricate next

A client spots Base64URL or JSON inside a cursor, decodes it, and edits lastId as an "optimization." This breaks the opaque cursor contract and creates security risks. Clients follow `next.href` blindly without assuming token internals.

### 15.12. Relying on Array Order Instead of Relations

A frontend reads `_links[2]` or assumes "the third link is the invoice." HAL `_links` is a map keyed by relation; serialization order is never a semantic contract. Look up links by relation and handle arrays when permitted by the contract.

## 16. Caching, Errors, and Operability

### 16.1. Can Hypermedia Be Cached?

Yes, provided HTTP caching rules and data sensitivity are respected:

- For public catalogs, `Cache-Control: public, max-age=...` with ETag/Last-Modified can work well.
- For per-user or per-tenant orders, use `private` or `no-store` depending on sensitivity.
- State- or permission-dependent relations can change; stale caches may hold outdated links, so **target servers must always validate current conditions**.
- If content negotiation produces variants (HAL/JSON, languages), configure `Vary` and variant-aware ETags.

**304 Not Modified** works for conditional GETs on HAL representations when validators remain valid. A 304 carries no body, and caches/clients reuse stored HAL representations. Never treat ETag/304 as authorization or a guarantee that workflow state will stay unchanged afterward.

### 16.2. Returning Errors When Following a Stale Link

Suppose a detail view held an invoice link, then invoice permissions were revoked or the resource was deleted. Following the link may return:

- `401` if valid authentication is missing.
- `403` if permissions are insufficient.
- `404` if the resource does not exist or is hidden per policy.
- `409` if the business operation conflicts with current state.
- `412` if `If-Match` on a write operation no longer matches.
- `400` for invalid/expired cursors per contract.

Return `application/problem+json` (RFC 9457) for clear error descriptions. Clients must handle errors like any HTTP client rather than assuming every link stays valid forever.

### 16.3. Link Observability and Auditing

Useful metrics/checks:

| Signal | Purpose |
|---|---|
| 4xx/5xx failure rate when following `next` | Detect broken links/cursors or permission changes |
| Rate of resources missing expected state relations | Verify state-to-link mapping and authorization |
| Unusual spikes in link targets returning 404 | Catch data integrity or URI generation bugs |
| p95/p99 latency of collections with embedded items | Spot N+1 queries or oversized payloads |
| JSON size and embedded item count | Control bandwidth and client memory |
| Cursor expired / scope mismatch rates | Tune TTLs and guide SDK behavior |
| External hosts detected in hrefs | Detect reverse-proxy misconfigurations or host injection |
| Contract tests after route/controller changes | Verify relations continue navigating properly |

Never log bearer tokens, URLs containing sensitive data, or full raw cursors purely for analytics. Log relation names, sanitized route templates, correlation IDs, and standardized error codes per data policy.

## 17. Practice Exercises

### Exercise A — Distinguish self, collection, and next

A request returns:

```json
{
  "_links": {
    "self": {"href": "/api/orders?status=PAID&size=2"},
    "next": {"href": "/api/orders?status=PAID&size=2&cursor=c_v1_x"}
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-102",
        "_links": {
          "self": {"href": "/api/orders/ord-102"},
          "collection": {"href": "/api/orders"}
        }
      }
    ]
  }
}
```

Answer:

1. How do `self` at the page level and `self` at the item level differ?
2. Is `collection` a link to the next page?
3. Why does the `next` link retain `status=PAID` and `size=2`?
4. If the last page omits `next`, what should the client conclude and what **should it not** conclude?
5. If the client changes `status=CANCELLED`, should it reuse `cursor=c_v1_x`?

### Exercise B — State-Based Business Relations

An order has three states: `PENDING_PAYMENT`, `PAID`, `SHIPPED`.

- When `PENDING_PAYMENT`, a payment-options resource exists.
- When `PAID`, an invoice may have been issued.
- When `SHIPPED`, a tracking resource exists.

Design three HAL responses with `self` and `collection`; choose at least three **domain relation URIs**. Explain why the absence of a link is insufficient to prove the user definitely lacks permission or the business permanently forbids the action.

### Exercise C — A Link Is Not a POST Command

A team adds:

```json
{
  "_links": {
    "pay": {"href": "/api/orders/ord-103/pay"}
  }
}
```

and instructs clients to use this link to charge money. Identify missing details: whether the relation has a namespace/documentation, method, body, media type, idempotency key, state, and permissions. Propose switching to an action affordance with metadata or an explicit contract, and explain why **GET must never charge money**.

### Exercise D — Spring HATEOAS and Contract Tests

Write a controller returning `CollectionModel<EntityModel<OrderView>>` with:

- Collection `self` preserving current filter and size.
- `next` built from a server-issued cursor, present only when another page exists.
- Each item having `self` and `collection`.
- Items with a viewable invoice including domain relation `invoice`.
- Other tenants' resources excluded from `_embedded` and never leaked via links.
- Response using `application/hal+json`, proper HTTP status, and cache policy.

Write at least six MockMvc tests covering **following next**, final page, state-driven domain relations, omitting unauthorized relations, and URI generation behind a trusted reverse proxy.

### Exercise E — Review an Existing API

An existing API returns:

```json
{
  "data": [{"id":"ord-102"}],
  "links": {
    "next": "/api/orders?page=2",
    "invoice": "/api/invoices/inv-102"
  }
}
```

Propose a migration plan toward HAL or a consistent hypermedia contract without breaking legacy clients immediately. Cover how to:

1. Define relations and media type.
2. Maintain backward compatibility via versioning/content negotiation or a transition period.
3. Add `self` and `collection` in the right contexts.
4. Switch `next` to an opaque cursor if required by the business.
5. Document in OpenAPI, add tests, and enforce authorization on the invoice link.

## 18. Pre-Production Review Checklist

- [ ] `self` points to the exact resource/context described by the current representation.
- [ ] `collection` is used accurately for items belonging to a set, never confused with `next`.
- [ ] `next` points to the next page preserving filters, sort order, page size, and cursor scope.
- [ ] `next` is omitted on the final page per contract; immutable data is not promised without snapshots.
- [ ] Business relations have stable names/URIs, are documented, and avoid arbitrary method names.
- [ ] Clients look up links by relation, handle relative URIs, and handle multi-targets where applicable.
- [ ] Navigation links are not assumed to fully describe write methods/bodies; actions have dedicated affordances/contracts.
- [ ] Hypermedia reflects current state/capabilities, while target endpoints still verify permissions and state.
- [ ] Other tenants' links, sensitive data, and unauthorized resources are never leaked.
- [ ] `application/hal+json` media type is used only when genuinely returning compliant HAL structure.
- [ ] `_embedded` carries only needed projections, avoiding N+1 queries or bloated payloads.
- [ ] URI templates are flagged, expanded, and encoded properly rather than treated as finished links.
- [ ] Hosts/schemes are never built from untrusted forwarded headers.
- [ ] Cache-Control, ETag, Vary, and error handling match representation semantics and sensitivity.
- [ ] OpenAPI documents relations, presence conditions, formats, cursors, and relevant status codes.
- [ ] Tests verify relations, targets, link following, final pages, permissions, states, and errors.
- [ ] Changing endpoint paths does not break relation-following clients when semantics stay compatible.

## 19. Takeaways

In a hypermedia-driven REST API, **`self`** lets clients identify the current resource; **`collection`** connects an item to its containing set; **`next`** leads to the next page within the pagination scope; and **business relations** link resources to customers, invoices, payments, shipments, and meaningful domain concepts.

Link relations provide **meaning and navigation targets**, never prove authorization by themselves, and do not fully specify methods/bodies for write operations. Good design combines stable relations, clear media types, accurate URIs/next cursors, state-appropriate links, per-request authorization, and tests that **actually follow returned links**. Hypermedia delivers its value when clients navigate via relational contracts without needing to know every internal server URI layout.
