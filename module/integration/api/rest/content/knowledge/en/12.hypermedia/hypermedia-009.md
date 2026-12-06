# Discovering APIs from an Entry Point Instead of Assembling URIs in Clients

> **Scope:** This lesson belongs to the **INTEGRATION_API_REST** module, **Hypermedia** chapter. Learners practice designing REST APIs grounded in resources, URIs, HTTP methods, and status codes with explicit data contracts. The focus is turning an API into a set of resources **discoverable from an entry point** via semantic links, instead of forcing clients to know and concatenate paths ahead of time. Examples use HTTP/JSON, HAL, Siren, OpenAPI, and Java/Spring; the principles apply equally across equivalent technologies.

## 1. Scenario: The Client Knows Too Much About Server Paths

Suppose a mobile app needs to view an order list, open details, pay, and request cancellation. An early client version is written like this:

~~~javascript
// Anti-pattern: client assumes path structure.
const base = "https://api.example.test/v1";
const listUrl = base + "/orders";
const orderUrl = base + "/orders/" + orderId;
const cancelUrl = base + "/orders/" + orderId + "/cancel";
const paymentUrl = base + "/orders/" + orderId + "/payments";

// Client also assumes cancelling/paying is always permitted.
~~~

When the server moves cancellation to a trackable resource at `/order-cancellations`, relocates payment resources, or enforces a rule allowing cancellation only before shipment, older clients break. The client is coupled to **URI layout conventions** and **business-state rules** that the server ought to communicate via contracts.

Hypermedia design takes another approach:

1. The client knows **one stable entry point**, such as `GET https://api.example.test/entry`.
2. Responses publish **link relations** such as "orders list," "create order," or "contract profile."
3. The client picks the relation matching its goal, reads the target URI, and continues following links in the next representation.
4. When an action is no longer valid, the server can omit advertising that action; meanwhile, the endpoint **must** still authenticate and verify permissions/state when called.

**Core principle:** clients depend on **relation semantics and representation contracts**, not string concatenation to predict next-step URIs.

### 1.1. Learning Objectives

After this lesson, learners can:

- Distinguish resource URIs, entry points, link relations, link targets, and **affordances** (advertised capabilities/actions).
- Design representations allowing clients to discover follow-up resources and operations.
- Apply hypermedia via JSON bodies or HTTP `Link` headers, distinguishing them from `Location`.
- Evaluate HAL, Siren, URI Templates, and the limits of each approach in describing actions.
- Write clients that follow link relations rather than joining `/orders/{id}` and guessing URLs.
- Safeguard authentication, authorization, SSRF, redirects, caching, idempotency, and action lifecycles.
- Implement Java/Spring examples, document contracts in OpenAPI, and test changing URIs without breaking clients.

## 2. Foundational Concepts: Semantic Links vs. Plain URLs

| Concept | Question Answered | Example |
|---|---|---|
| **Entry point** | Where does the client start discovery? | `https://api.example.test/entry` |
| **Resource** | Which identifiable resource? | Order `ord_916` |
| **Representation** | What does the server state about the resource right now? | JSON of order state and links |
| **Link target** | Which URI does the link point to? | `/v1/orders/ord_916` |
| **Link relation (rel)** | *Why* does the target relate to the current resource? | `self`, `next`, business relation "orders" |
| **Affordance** | What action can be taken, with which method/media type/inputs? | Create order via POST per published request template |
| **Profile / documentation** | Where does the client learn relation and representation semantics? | Profile URI or media type / rel docs |
| **URI Template** | Which variables may clients supply to build a URI, and under what rules? | `/v1/orders{?status,limit,cursor}` |

A bare URL only says "where to go." A link with `rel` says "**why to go there**." An informative affordance can also say "**which operation is offered, using which method, and sending which representation**."

Example of two links sharing the same target with different meanings:

~~~json
{
  "_links": {
    "https://rels.example.test/orders": {
      "href": "/v1/orders"
    },
    "https://rels.example.test/create-order": {
      "href": "/v1/orders",
      "type": "application/json"
    }
  }
}
~~~

Here `orders` means "discover collection," while `create-order` means "offer to create an order." **HAL links do not carry HTTP methods natively**: clients learn `create-order` rules from relation docs/profiles, or use formats describing actions explicitly like Siren or HAL-FORMS. Never assume every link uses GET or that seeing `create-order` permits blindly POSTing any body.

### 2.1. Relations Are Semantic Contracts, Not Method Names

Common relations carry standardized meanings, such as `self`, `next`, `prev`, and `profile`. Domain-specific operations such as "create order," "request cancellation," or "confirm delivery" should use **documented relation URIs**, for example:

- `https://rels.example.test/orders`: viewable orders collection.
- `https://rels.example.test/create-order`: order creation operation with a defined request/response contract.
- `https://rels.example.test/request-cancellation`: request order cancellation subject to business rules.
- `https://rels.example.test/payment-options`: resource for discovering payment options.

These URIs are **example namespaces only**. Custom relation names do not automatically become IANA-registered standard relations. Organizations must maintain stable semantic documentation for clients—especially for actions: method, media type, body schema, HTTP statuses, and retry behavior.

### 2.2. Hypermedia Does Not Replace the Rest of the Contract

Clients still need to know:

- The entry point or bootstrap mechanism to locate it.
- Media types and how to decode representations.
- Meanings of supported link relations and actions.
- Data types, validation, required fields, and error handling.
- HTTP methods, status codes, authentication/authorization policies, idempotency, and version compatibility.

Hypermedia spares clients from **hardcoding internal URI graphs**, yet never means clients need zero documentation or can execute workflows without learning their semantics.

## 3. End-to-End Scenario: MayShop Order

Suppose an e-commerce system includes:

- **Customers:** view their orders, place orders, pay when eligible, view shipments.
- **Support staff:** view orders within authorized scope and request cancellations when eligible.
- **Payment service:** processes transactions and notifies results via trusted webhooks.
- **Reporting service:** runs background exports and returns a monitor URI.

Simplified states:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: Create order
    PENDING_PAYMENT --> PAID: Payment verified
    PENDING_PAYMENT --> CANCELLED: Valid cancellation
    PAID --> SHIPPED: Handed to carrier
    PAID --> CANCELLATION_REQUESTED: Cancellation request received
    CANCELLATION_REQUESTED --> CANCELLED: Cancellation process completed
    CANCELLATION_REQUESTED --> PAID: Cancellation request rejected
    SHIPPED --> DELIVERED: Delivery succeeded
~~~

This is an **illustrative state machine**, not a claim that every system shares this workflow. Key takeaway: **action eligibility depends on current state and permissions**. Clients should not manually construct `/cancel` to try on every order; the server advertises valid relations in the current representation.

## 4. Entry Point: Just One Stable URI to Bootstrap

For example, the client is configured with:

~~~http
GET /entry HTTP/1.1
Host: api.example.test
Accept: application/hal+json
Authorization: Bearer <access-token>
~~~

Response using **HAL** (`application/hal+json`):

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "_links": {
    "self": {
      "href": "https://api.example.test/entry"
    },
    "https://rels.example.test/orders": {
      "href": "/v1/orders"
    },
    "https://rels.example.test/create-order": {
      "href": "/v1/orders",
      "type": "application/json"
    },
    "https://rels.example.test/report-jobs": {
      "href": "/v1/report-jobs"
    },
    "profile": {
      "href": "/profiles/mayshop-order"
    }
  }
}
~~~

**Explanation:** the client does not need `/v1/orders` at compile time. It locates the link with rel `https://rels.example.test/orders` and follows `href`. If tomorrow the collection moves to `/v2/customer-orders` or another permitted gateway route, the server updates the entry point target; clients reading the new link keep working provided semantics stay compatible. This reduces URI coupling without **automatically guaranteeing every change is backward-compatible**.

The server may tailor returned links per caller permissions, yet **hiding links never replaces authorization**. Even when a user cannot see the order-creation link, the POST endpoint must still verify tokens and policies.

### 4.1. What Should and Should Not Appear in the Entry Point?

**Include** high-level relations such as resource collections, profiles, supported contracts/versions, and entry actions for key journeys. Entry point URIs should be long-lived, officially published, and rarely changed.

**Exclude** individual orders, database fields, full internal endpoint dumps, secret keys, or path-construction rules like `/v1/{table}/{id}`. The entry point is a **semantic map**, not a router dump.

`/.well-known/...` can be used if the organization adopts and registers/designs a proper well-known mechanism; never invent an arbitrary well-known path and treat it as a universal standard. In this lesson `/entry` is the API-published entry point.

### 4.2. Only One Bootstrap Configuration per Environment

Clients can hold:

~~~text
Production: https://api.example.test/entry
Staging:    https://staging-api.example.test/entry
~~~

From there, clients follow link relations without hardcoding `/v1` or infrastructure paths. When a link is a relative URI like `/v1/orders`, clients resolve it **against the source representation's URI** using standard URI resolution, never arbitrary string concatenation.

## 5. Navigating from the Entry Point to Order Lists and Details

### 5.1. Client Selects the "orders" Rel

After choosing rel `https://rels.example.test/orders`, the client requests:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/hal+json
Authorization: Bearer <access-token>
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "_links": {
    "self": {"href": "/v1/orders?limit=2"},
    "next": {"href": "/v1/orders?limit=2&cursor=opaque_abc"},
    "https://rels.example.test/create-order": {
      "href": "/v1/orders",
      "type": "application/json"
    }
  },
  "count": 2,
  "_embedded": {
    "https://rels.example.test/order": [
      {
        "id": "ord_916",
        "status": "PENDING_PAYMENT",
        "_links": {
          "self": {"href": "/v1/orders/ord_916"}
        }
      },
      {
        "id": "ord_917",
        "status": "SHIPPED",
        "_links": {
          "self": {"href": "/v1/orders/ord_917"}
        }
      }
    ]
  }
}
~~~

`count` here is only the **number of items on the current page**, not the total orders in the database. If an API requires total counts, define a contract and weigh counting costs. The `next` link drives next-page navigation: clients never inspect cursor logic or construct `?page=2`. `_embedded` provides summary data, while `self` on each item lets clients open details via the server-published URI.

**Consistency note on this example:** the initial request `GET /v1/orders` and `_links.self` shows a canonical URL with `limit=2` (this pagination example's default), illustrating how servers can surface canonical representation URIs. Real implementations must explicitly document default page sizes and ensure the returned body matches the `self`-linked representation.

### 5.2. Opening Order Details: Follow `self` Instead of Appending IDs

The client reads `_embedded[order][0]._links.self.href` and calls GET:

~~~http
GET /v1/orders/ord_916 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
Authorization: Bearer <access-token>
~~~

Response while awaiting payment:

~~~json
{
  "id": "ord_916",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": "250000",
  "_links": {
    "self": {"href": "/v1/orders/ord_916"},
    "collection": {"href": "/v1/orders"},
    "https://rels.example.test/payment-options": {
      "href": "/v1/orders/ord_916/payment-options"
    },
    "https://rels.example.test/request-cancellation": {
      "href": "/v1/orders/ord_916/cancellations",
      "type": "application/json"
    }
  }
}
~~~

A shipped order returns a different representation:

~~~json
{
  "id": "ord_917",
  "status": "SHIPPED",
  "currency": "VND",
  "totalAmount": "170000",
  "_links": {
    "self": {"href": "/v1/orders/ord_917"},
    "collection": {"href": "/v1/orders"},
    "https://rels.example.test/tracking": {
      "href": "/v1/shipments/shp_45"
    }
  }
}
~~~

The client discovers `tracking` without guessing shipment IDs from `orderId`. The cancellation link is omitted because the server does not advertise direct cancellation in this state. Still, if a client replays a saved cancellation link, the server **must verify** current state and return an error such as `409 Conflict`, since links can go stale or permissions can be revoked.

### 5.3. Never Equate "Link Present" with "Action Guaranteed to Succeed"

A link expresses a **suggested capability when the representation was created**. By the time the client invokes it:

- State may have changed due to another actor.
- Tokens may have expired or permissions may have been revoked.
- The resource may have been deleted or become temporarily unavailable.
- The request may fail validation, rate limits, or idempotency checks.

Thus, servers must never treat emitting a link as their sole authorization check. Hypermedia **guides clients**, while the backend **enforces invariants and authorization**.

## 6. Expressing Actions: HAL Links vs. Siren Actions

In HAL, `_links` conveys relations and targets; plain HAL alone does not convey full methods, body schemas, or side effects. To describe executable actions with complete affordances, adopt an action-capable media type like **Siren**, or extend with **HAL-FORMS** or application profiles/metadata.

Illustrative Siren response for an order eligible to request cancellation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.siren+json

{
  "class": ["order"],
  "properties": {
    "id": "ord_916",
    "status": "PENDING_PAYMENT"
  },
  "links": [
    {
      "rel": ["self"],
      "href": "/v1/orders/ord_916"
    }
  ],
  "actions": [
    {
      "name": "request-cancellation",
      "title": "Request order cancellation",
      "method": "POST",
      "href": "/v1/orders/ord_916/cancellations",
      "type": "application/json",
      "fields": [
        {
          "name": "reason",
          "type": "text"
        }
      ]
    }
  ]
}
~~~

This conveys **method POST**, destination, and input field. However, `type: "text"` or field name `reason` does not fully capture enum values, lengths, permissions, state constraints, or idempotency. Those rules still require documentation and testing. Media type formatting pays off only when clients truly support that media type; never switch Content-Type from HAL to Siren without content negotiation and a migration contract.

### 6.1. Which Format Should You Choose?

| Approach | Best Fit | Limitations |
|---|---|---|
| **HAL** (`application/hal+json`) | Navigation via `_links` and nested data in `_embedded` | Does not natively describe full HTTP methods/bodies for actions |
| **Siren** (`application/vnd.siren+json`) | Entities, links, and actions with methods/fields | Clients must support Siren syntax, semantics, and versions |
| **HAL-FORMS** | Action/submit templates layered on HAL | Adds profile/template contracts and extra complexity |
| **JSON:API links** | APIs adhering to JSON:API links and resource shapes | Does not natively define workflow actions outside JSON:API conventions |
| **HTTP Link header** | Header-level relations, works with non-JSON bodies | Link metadata only; must agree on how clients read and follow |
| **Custom JSON with `links/actions`** | Closed ecosystems with simple contracts | Must maintain custom parsers, semantics, versioning, and tooling |

No single format suits every team. Choose based on discoverability needs, real client/SDK capabilities, workflow complexity, standardization, and operational cost. Avoid "almost-HAL" payloads tagged with an invalid HAL media type.

## 7. HTTP `Link` Header and `Location`: Two Distinct Concepts

Hypermedia can appear in response headers:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?limit=20&cursor=opaque_next>; rel="next"
Link: </profiles/orders>; rel="profile"

{"data":[{"id":"ord_916"}]}
~~~

The `Link` header communicates targets and relations per Web Linking semantics. Clients must still parse delimiters, brackets, parameters, and resolve relative URIs against context accurately. Never parse with naive `split(",")` or `split(";")`, because link syntax and quoted-strings can contain delimiters; use a proper HTTP Link parser.

### 7.1. Comparing `Location` and `Link`

| Header | HTTP Meaning | Example |
|---|---|---|
| `Location` | Identifies newly created primary resource on `201`, or redirect target on `3xx` | `201 Location: /v1/orders/ord_916` |
| `Link` | Describes one or more typed relationships relative to response context | `Link: </v1/orders?cursor=...>; rel="next"` |
| `Content-Location` | Identifies URI matching the representation in the response per HTTP semantics | Not a substitute for `Location` or `Link` |

Synchronous order creation example:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/orders/ord_916
Link: </v1/orders>; rel="collection"
Content-Type: application/hal+json

{
  "id": "ord_916",
  "_links": {
    "self": {"href": "/v1/orders/ord_916"},
    "collection": {"href": "/v1/orders"}
  }
}
~~~

`Location` identifies the **created resource**, while `Link` and `_links` aid discovering related resources. Both can be used together; if repeating the same relation in headers and body, ensure they stay consistent.

### 7.2. Asynchronous Work Also Needs a Tracking Path

If a POST triggers a slow report generation job:

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v1/operations/op_42
Retry-After: 3
Content-Type: application/hal+json

{
  "id": "op_42",
  "status": "QUEUED",
  "_links": {
    "self": {"href": "/v1/operations/op_42"}
  }
}
~~~

Here, the convention points `Location` to an application-published **operation monitor**; `202` does not automatically force every API to use this header. Once finished, `GET /operations/op_42` can advertise rel `https://rels.example.test/result` pointing to the report, or return `303 See Other` with `Location` to the result resource. Document the choice clearly, especially since some clients follow redirects automatically.

## 8. URI Templates: When Is Client URI Construction Allowed?

The rule "do not assemble URIs" does not prohibit clients from supplying query parameters. A collection may support filtering, sorting, and pagination. The difference is **the server publishes the URI Template and valid variables**, and the client applies a standardized expansion algorithm rather than guessing path and query syntax.

HAL example with `templated: true`:

~~~json
{
  "_links": {
    "https://rels.example.test/search-orders": {
      "href": "/v1/orders{?status,limit,cursor}",
      "templated": true
    }
  }
}
~~~

This is a **URI Template** using `{?status,limit,cursor}` syntax. Given variables:

~~~json
{"status":"PAID","limit":20}
~~~

The logical expansion is:

~~~text
/v1/orders?status=PAID&limit=20
~~~

A compliant URI Template library must encode values and apply expression syntax accurately. Never use `String.replace("{status}", rawInput)` on arbitrary data, because `&`, `#`, `?`, spaces, and Unicode characters can alter URI structure or introduce bugs.

### 8.1. Rules to Publish Alongside Templates

- Which variables are permitted and their types: `status` enum, `limit` integer 1–100, `cursor` opaque token.
- Which variables are required, defaulted, optional, or repeatable.
- Semantics of filters, sorting, timezones, currencies, and maximum query length.
- Which resources are returned and what access controls apply.
- Pagination rules: when the server already issues a full `next` link, clients should **follow next** instead of editing `cursor`.

Hypermedia templates **never eliminate validation**. Clients can still build out-of-range URLs, tamper with queries, or access expired links; servers must reject invalid inputs per contract.

### 8.2. URI Templates vs. Concrete Links Serve Different Roles

| Type | Example | How the Client Uses It |
|---|---|---|
| Concrete link | `/v1/orders/ord_916` | GET exact URI provided |
| Next-page link | `/v1/orders?cursor=opaque_next` | GET link verbatim; never guess next cursor |
| URI Template | `/v1/orders{?status,limit}` | Expand via library using published variables/types |
| Action with body | `POST /v1/orders/ord_916/cancellations` | Use method and schema defined by profile/action; never guess from href |

Templated links enable user-driven queries without granting arbitrary SQL-like search power. Enforce field–operator allowlists, filter cost budgets, and consistent authorization.

## 9. Walking Through an API Journey: Link → Representation → Action → Link

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as REST API
    C->>API: GET /entry
    API-->>C: 200 + orders/create-order rels
    C->>API: GET href of orders rel
    API-->>C: 200 + item self + next
    C->>API: GET item self href
    API-->>C: 200 + payment-options/cancellation rels
    C->>API: POST action per published semantics
    API-->>C: 201 + Location or 202 + monitor
    C->>API: GET result/monitor URI
    API-->>C: 200 representation + next rels
~~~

The workflow backbone is **relations**, not route strings. For both `201` and `202`, the client reads `Location` per respective semantics and follows fresh links onward. The client never needs to predict IDs, storage locations, or backend endpoint versions.

### 9.1. What Should the Client Know Ahead of Time?

An ordering client needs to understand the workflow, e.g.:

1. Locate `orders` to display the list.
2. Locate `create-order`, read method/body requirements from docs or affordance, and send the request.
3. After `201`, follow `Location` of the new order and read its representation.
4. If `payment-options` is present, display payment choices; never assume every order is payable.
5. If `request-cancellation` is present, offer cancellation per contract.
6. With `next`, keep paging through the list without constructing offsets/cursors.

**What the client needs to know is interaction goals and semantics**, while concrete target URIs come from the API. You do not need to write a generic AI hypermedia interpreter to benefit; a purpose-built client supporting a finite set of known rels is practical.

### 9.2. A Missing Link Is Not an HTTP Error Condition

If a representation omits `request-cancellation`, the client hides the cancel action (or shows it disabled with UX guidance if defined by the domain contract). Never fabricate `/cancel` to "try anyway." Note that a missing link may result from permissions, state, profile version, or server policy; clients **should not infer a single cause** unless the representation states it explicitly.

## 10. Comparing Two Client Styles

**Static-path client:**

~~~javascript
async function cancelOrder(orderId, reason) {
  return http.post(
    "/v1/orders/" + encodeURIComponent(orderId) + "/cancel",
    {reason}
  );
}
~~~

**Affordance/hypermedia-driven client:**

~~~text
orderRepresentation = GET(orderLink.href)
action = findAction(
    orderRepresentation,
    "https://rels.example.test/request-cancellation"
)
if action absent:
    disableCancellation()
else:
    validateActionContract(action)
    POST(action.href, {"reason": selectedReason})
    followLocationOrRelevantRel()
~~~

In the second example, `POST` comes from the relation/affordance contract, **not guessed from the URL**. If the representation carries only HAL `_links` without methods, the client relies on `request-cancellation` documentation specifying POST with media type and schema. If using Siren actions, the client reads `method` straight from the representation.

Changing the route from `/v1/orders/{id}/cancel` to `/v1/orders/{id}/cancellations` need not break the second client, provided relation and behavior stay compatible and the client is authorized for the new target.

## 11. Designing Resilient Discovery Clients

### 11.1. General Algorithm

A hypermedia client must not "fall back to guessing" paths. Core flow:

~~~text
entry = GET(configuredEntryPoint, Accept=expectedMediaType)
assertSuccessful(entry)
root = parseByContentType(entry)

ordersLink = findRelation(root, "https://rels.example.test/orders")
if ordersLink missing:
    showFeatureUnavailable()
else:
    ordersUri = safelyResolve(entry.uri, ordersLink.href)
    page = GET(ordersUri)
    renderOrders(page)

    while userRequestsNextPage:
        next = findRelation(page, "next")
        if next missing:
            stopPagination()
        else:
            page = GET(safelyResolve(page.uri, next.href))
            appendOrders(page)

    selected = findRelation(selectedOrderItem, "self")
    order = GET(safelyResolve(page.uri, selected.href))
    renderOrderAndAvailableActions(order)
~~~

This assumes the client **already understands** the media type and `orders`/`next`/`self` relations. Clients must handle error statuses, permissions, timeouts, malformed representations, multi-valued relations, and URIs outside trusted origins.

### 11.2. Three Things Clients Must Never Assume

1. **Never equate rel with path:** `orders` does not imply `/orders`. The target could be `/v2/purchases` or any server-published URI.
2. **Never guess methods from routes:** `/orders/{id}/cancellations` cannot be called with POST merely from its path; methods come from affordances or relation docs.
3. **Never assume links stay valid forever:** URIs change, action eligibility expires, and resources are deleted. Clients must handle `404`, `409`, `410`, or `403` per contract semantics.

### 11.3. Minimal Java HTTP Client

Java 17+ example using `HttpClient` and Jackson to **read a rel** from the HAL root; focused on discovery rather than a complete production SDK:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Set;

public final class DiscoveredOrdersClient {
    private static final String ORDERS_REL =
        "https://rels.example.test/orders";
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("api.example.test"); // Configure per trusted environment.

    private final HttpClient http = HttpClient.newHttpClient();
    private final ObjectMapper json = new ObjectMapper();
    private final URI entry = URI.create("https://api.example.test/entry");

    public JsonNode loadOrders(String token) throws Exception {
        HttpRequest rootReq = HttpRequest.newBuilder(entry)
            .header("Accept", "application/hal+json")
            .header("Authorization", "Bearer " + token)
            .GET()
            .build();
        HttpResponse<String> root = http.send(
            rootReq, HttpResponse.BodyHandlers.ofString());
        if (root.statusCode() != 200) {
            throw new IllegalStateException(
                "Entry point HTTP " + root.statusCode());
        }

        JsonNode entryJson = json.readTree(root.body());
        JsonNode ordersLink =
            entryJson.path("_links").path(ORDERS_REL);
        String href = ordersLink.path("href").asText(null);
        if (href == null || href.isBlank()
                || ordersLink.path("templated").asBoolean(false)) {
            throw new IllegalStateException(
                "Orders link missing or unsupported");
        }

        URI ordersUri = resolveAllowed(entry, href);
        HttpRequest listReq = HttpRequest.newBuilder(ordersUri)
            .header("Accept", "application/hal+json")
            .header("Authorization", "Bearer " + token)
            .GET()
            .build();
        HttpResponse<String> list = http.send(
            listReq, HttpResponse.BodyHandlers.ofString());
        if (list.statusCode() != 200) {
            throw new IllegalStateException(
                "Orders HTTP " + list.statusCode());
        }
        return json.readTree(list.body());
    }

    static URI resolveAllowed(URI base, String href) {
        URI target = base.resolve(href).normalize();
        if (!"https".equalsIgnoreCase(target.getScheme())
                || target.getHost() == null
                || !ALLOWED_HOSTS.contains(
                    target.getHost().toLowerCase())) {
            throw new SecurityException("Untrusted hypermedia link");
        }
        if (target.getUserInfo() != null) {
            throw new SecurityException("Credentials in URL");
        }
        return target;
    }
}
~~~

This is a compact sample, **not a production client library**. Real apps must verify Content-Type, schemas, timeouts, network errors, redirects, `401/403/429/503` statuses, token audiences, multi-valued links, and configurable **trusted ports/hosts** per environment. If a client follows partner links, never forward internal API bearer tokens to third parties; use separate authentication mechanisms.

`resolveAllowed` illustrates destination checks. When dealing with IPv6, IDNs, redirect chains, DNS rebinding, proxies, or download storage links, network/credential policies must go deeper than a single host set. Never rely on host allowlists alone to block SSRF in server-side services with internal network reachability.

### 11.4. One Rel Can Have Multiple Links

A relation may offer multiple targets or representations differing by language or media type. Some formats allow a relation to map to an array of links. Clients need selection logic based on `type`, `hreflang`, profile, or contract rules instead of assuming parsers always get a single object.

For instance, a client supporting both `application/json` and `application/pdf` when downloading a report should match links by `type` rather than grabbing the first link expecting JSON.

## 12. Java/Spring Server Design: Publishing Rels Instead of Exposing Internal Routers

The Spring MVC examples below use Maps to render exact HAL shapes; larger systems can use Spring HATEOAS or hypermedia libraries for media types, link builders, and models. The goal is clarifying **server responsibilities**, not prescribing one library for every project.

### 12.1. Entry Point Controller

~~~java
import java.net.URI;
import java.security.Principal;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class EntryPointController {
    private static final String ORDERS_REL =
        "https://rels.example.test/orders";
    private static final String CREATE_ORDER_REL =
        "https://rels.example.test/create-order";

    private final URI publicBaseUri =
        URI.create("https://api.example.test");
    private final OrderAuthorization authorization;

    public EntryPointController(OrderAuthorization authorization) {
        this.authorization = authorization;
    }

    @GetMapping(value = "/entry", produces = "application/hal+json")
    public ResponseEntity<Map<String, Object>> entry(Principal principal) {
        Map<String, Object> links = new LinkedHashMap<>();
        links.put("self",
            Map.of("href", publicBaseUri.resolve("/entry").toString()));
        links.put(ORDERS_REL,
            Map.of("href", publicBaseUri.resolve("/v1/orders").toString()));
        links.put("profile",
            Map.of("href", publicBaseUri.resolve(
                "/profiles/mayshop-order").toString()));

        if (authorization.canCreateOrder(principal)) {
            links.put(CREATE_ORDER_REL,
                Map.of("href",
                    publicBaseUri.resolve("/v1/orders").toString(),
                       "type", "application/json"));
        }
        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("application/hal+json"))
            .cacheControl(CacheControl.noStore())
            .body(Map.of("_links", links));
    }
}

interface OrderAuthorization {
    boolean canCreateOrder(Principal caller);
    boolean canRequestCancellation(Principal caller, OrderView order);
}

record OrderView(String id, String status, String currency) {}
~~~

**Note:** domains in code are examples; `OrderAuthorization` must use trusted identities authenticated by Spring Security rather than arbitrary headers. `publicBaseUri` must come from environment config or **trusted proxy** metadata; never accept raw client-spoofable `Host`/`Forwarded` headers to construct malicious links.

### 12.2. Detail Controller with State-Driven Affordances

~~~java
import java.net.URI;
import java.security.Principal;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
public class OrderHypermediaController {
    private static final String CANCEL_REL =
        "https://rels.example.test/request-cancellation";
    private static final String PAYMENT_REL =
        "https://rels.example.test/payment-options";

    private final URI publicBaseUri =
        URI.create("https://api.example.test");
    private final OrderReadUseCase orders;
    private final OrderAuthorization authorization;

    public OrderHypermediaController(
            OrderReadUseCase orders, OrderAuthorization authorization) {
        this.orders = orders;
        this.authorization = authorization;
    }

    @GetMapping(value = "/{id}", produces = "application/hal+json")
    public ResponseEntity<Map<String, Object>> get(
            @PathVariable String id, Principal principal) {
        // findVisibleOrder must verify owner/tenant and read permissions.
        OrderView order = orders.findVisibleOrder(principal, id);
        URI orderUri =
            publicBaseUri.resolve("/v1/orders/" + order.id());

        Map<String, Object> links = new LinkedHashMap<>();
        links.put("self", Map.of("href", orderUri.toString()));
        links.put("collection", Map.of("href",
            publicBaseUri.resolve("/v1/orders").toString()));

        if ("PENDING_PAYMENT".equals(order.status())) {
            links.put(PAYMENT_REL, Map.of("href",
                orderUri.toString() + "/payment-options"));
        }
        if (authorization.canRequestCancellation(principal, order)) {
            links.put(CANCEL_REL, Map.of(
                "href", orderUri.toString() + "/cancellations",
                "type", "application/json"));
        }

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("id", order.id());
        body.put("status", order.status());
        body.put("currency", order.currency());
        body.put("_links", links);

        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("application/hal+json"))
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}

interface OrderReadUseCase {
    OrderView findVisibleOrder(Principal caller, String id);
}
~~~

This code intentionally highlights **domain- and authorization-driven link selection**. IDs in URIs must be server-generated identifiers that are validated/encoded; never concatenate raw user input into target URIs. Real implementations should use properly encoding URI builders rather than `String + "/cancellations"` when queries, fragments, or paths vary—centralized in a shared `LinkFactory`. Crucially, the cancellation POST endpoint must **re-verify** permissions and state inside a transaction; never assume calls are valid merely because the prior GET returned the link.

If using Spring HATEOAS, `Link`, `EntityModel`, or representation models reduce boilerplate, yet **never let controller method names define all semantics**. Business relations still require definitions, documentation, and contract tests.

### 12.3. Creating Resources and Returning Consistent `Location`

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CreateOrderController {
    private final OrderCommandUseCase useCase;
    private final URI publicBaseUri =
        URI.create("https://api.example.test");

    public CreateOrderController(OrderCommandUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping(value = "/v1/orders", consumes = "application/json")
    public ResponseEntity<?> create(
            @RequestBody CreateOrderRequest request) {
        // Real service must authenticate, authorize, validate
        // data, pricing, state, idempotency, and persist durably.
        CreatedOrder created = useCase.createAuthorized(request);
        URI location = publicBaseUri.resolve(
            "/v1/orders/" + created.id());
        return ResponseEntity.created(location)
            .contentType(org.springframework.http.MediaType
                .parseMediaType("application/hal+json"))
            .body(Map.of(
                "id", created.id(),
                "status", created.status(),
                "_links", Map.of(
                    "self", Map.of("href", location.toString()))));
    }
}

record CreateOrderRequest(String shippingAddressId) {}
record CreatedOrder(String id, String status) {}

interface OrderCommandUseCase {
    CreatedOrder createAuthorized(CreateOrderRequest request);
}
~~~

This snippet illustrates the HTTP response shape; production integration requires reading the caller from security context/`Principal`, adding business DTO validation, and wiring a shared `LinkFactory`. Never assume a method named `createAuthorized` guarantees authentication; real code, policies, and tests must enforce it. `201` can omit a body if the contract needs only Location, yet returning a HAL body lets clients resume discovery immediately.

## 13. OpenAPI and Hypermedia Contracts Complement Each Other

OpenAPI documents possible endpoints and responses for SDK generation, validation, and testing. Hypermedia injects **current links and affordances** into runtime responses. Both should stay aligned:

| Question | OpenAPI | Runtime Hypermedia |
|---|---|---|
| What fields does POST create order take? | `requestBody` schema | Action/profile may reference schema |
| What does a successful POST return? | `201` + `Location` header + response schema | New order's `self` link in body |
| Can an order be cancelled right now? | General conditions/domain errors | `request-cancellation` relation appears when eligible |
| Where is the next page? | Schema describing `next` | Current response contains actual href |
| Which errors must be handled? | `400/401/403/409/412/429/5xx` and Problem Details | Error representation may link to recovery paths |

### 13.1. Simplified OpenAPI for Entry Point and Orders

~~~yaml
openapi: 3.1.0
info:
  title: Mayshop Hypermedia API
  version: 1.0.0
paths:
  /entry:
    get:
      operationId: discoverApi
      summary: Entry point to discover supported relations
      security:
        - bearerAuth: []
      responses:
        '200':
          description: API link map scoped to caller permissions
          content:
            application/hal+json:
              schema:
                $ref: '#/components/schemas/EntryPoint'
        '401':
          description: Authentication required
  /v1/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [shippingAddressId]
              properties:
                shippingAddressId: {type: string}
      responses:
        '201':
          description: Order created
          headers:
            Location:
              required: true
              schema: {type: string, format: uri-reference}
          content:
            application/hal+json:
              schema:
                $ref: '#/components/schemas/Order'
          links:
            CreatedOrder:
              operationId: getOrder
              parameters:
                id: '$response.body#/id'
        '400': {description: Invalid request}
        '403': {description: Forbidden from creating order}
        '409': {description: State or idempotency conflict}
  /v1/orders/{id}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Viewable order with current links
          content:
            application/hal+json:
              schema:
                $ref: '#/components/schemas/Order'
        '404': {description: Order not found or not disclosed}
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    HalLink:
      type: object
      required: [href]
      properties:
        href: {type: string}
        templated: {type: boolean}
        type: {type: string}
    EntryPoint:
      type: object
      required: [_links]
      properties:
        _links:
          type: object
          additionalProperties:
            $ref: '#/components/schemas/HalLink'
    Order:
      type: object
      required: [id, status, _links]
      properties:
        id: {type: string}
        status: {type: string}
        currency: {type: string}
        _links:
          type: object
          additionalProperties:
            $ref: '#/components/schemas/HalLink'
~~~

**Important distinction:** `links` inside an **OpenAPI Response Object** (such as `CreatedOrder`) documents operation relationships in the **OpenAPI spec**; it does not automatically emit `_links` in runtime JSON. Actual `_links` come from the server's HAL representation and are parsed by clients at runtime. Test both contract layers rather than assuming OpenAPI links turn an API into HATEOAS.

This OpenAPI sample is condensed, omitting full relations, states, error schemas, idempotency, and collection paging. Production specs should document rel URIs, profiles, action preconditions, versions, and authorization rules. `additionalProperties` here demonstrates rel extensibility: unknown rels can be ignored safely, yet **never** allow clients to auto-execute unrecognized actions.

### 13.2. Relation Profiles Must Stay Stable

A profile for `https://rels.example.test/request-cancellation` should answer:

- When is the action offered and who is authorized?
- What are the HTTP method, media type, request schema, and validation rules?
- On success: `201 Created` for a cancellation resource, or `202 Accepted` for a background operation?
- Key errors: `400`, `401`, `403`, `404`, `409`, `412`, `429`?
- Are `Idempotency-Key`, `If-Match`, retries, and result-polling required?
- Which business status codes apply, and can cancellation be asynchronous or rejected?

Clients are built against this profile rather than fetching new docs on every request. Hypermedia supplies **current URIs and live availability**; profiles supply stable semantics so clients invoke actions accurately.

## 14. Security When Clients and Servers Follow Links

Hypermedia reduces path coupling, yet careless adoption opens new vulnerabilities. A link is **external input**, not an unconditional license to send requests anywhere.

### 14.1. SSRF and Untrusted Link Targets

Especially dangerous when a **backend server** parses external JSON and blindly fetches every `href` inside it. If an external party returns:

~~~json
{
  "_links": {
    "next": {
      "href": "http://127.0.0.1:8080/internal/admin"
    }
  }
}
~~~

a server-side crawler or API aggregator must never blindly fetch that URI. Restrict schemes, hosts, ports, and destination IP ranges; block redirects into private/loopback/link-local networks; guard against DNS rebinding; and enforce egress policies. **Never turn user-supplied public URLs into trusted inputs for internal services**.

For mobile/browser clients following links from your own API, risks include opening spoofed pages, sending bearer tokens to the wrong origin, or navigating to URIs carrying sensitive parameters. Tailor defenses to client type rather than mechanically applying a single host allowlist across cross-domain workflows.

### 14.2. Do Not Forward Tokens to Unintended Origins

Suppose the API returns a link to download a report from object storage or a partner checkout page. Clients **must never automatically** attach `Authorization: Bearer <api-token>` to requests targeting a new host. Tokens typically carry audiences/scopes meant strictly for the origin API; forwarding them externally leaks credentials.

Design rules:

1. Distinguish **same-origin internal links** from **cross-origin links**.
2. Enforce HTTPS schemes, hosts, and redirects per trust policy.
3. Attach tokens only when targets match audience/scope; use dedicated partner auth flows or scoped/time-limited download URLs where appropriate.
4. Never trust client-echoed `href` strings on the server; servers must validate permissions and target resources.
5. Minimize sensitive URLs in logs, query strings, and referrers.

### 14.3. Hiding Affordances Is Not Authorization

The server may omit `request-cancellation` when an order cannot be cancelled, yet a malicious client can still POST directly to a previously seen URI. The endpoint must verify:

- Valid token/identity matching owner or authorized role.
- Order state at **mutation time**.
- Business invariants, payment conditions, and concurrency.
- `Idempotency-Key` or preconditions when duplicate-prevention is required.
- Access permissions on result and monitor resources as well.

A secure flow pairs **GET representations offering suggested links** with **POST actions authorized inside transactions**. Never rely on omitting links as your sole defense against BOLA/IDOR.

## 15. Caching, ETag, and Link Mutability

Links are not permanent fixtures. When an order moves from `PENDING_PAYMENT` to `PAID`, the representation may:

- Drop `payment-options` or `request-cancellation`.
- Add `tracking`, `invoice`, or `refund-request`.
- Change target URIs even while keeping relation names.

Clients caching representations too long may display expired actions. Remedies:

- For sensitive data and rapidly changing affordances, use `Cache-Control: no-store` or short TTLs with proper validation rules.
- Use `ETag` on representations and conditional GET `If-None-Match` to save bandwidth when unchanged.
- Whenever state or **meaningful link sets** change, update the representation validator accordingly; never retain an old ETag simply because certain DB columns did not change.
- When user permissions change, check cache partitioning: the same URI can yield different representations per principal.
- When using `Vary` for content negotiation (e.g., `Accept`, `Accept-Language`), configure and test caches carefully. `Vary` alone never guarantees authorization safety.

### 15.1. Conditional GET Example

~~~http
GET /v1/orders/ord_916 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
If-None-Match: "ord_916-state-v3"
Authorization: Bearer <access-token>
~~~

If the matching representation has not changed:

~~~http
HTTP/1.1 304 Not Modified
ETag: "ord_916-state-v3"
Cache-Control: private, max-age=5
Vary: Accept
~~~

Once state and affordances change, `200 OK` returns a fresh ETag, body, and link set. `304` is valid only when validators match per HTTP semantics and the selected representation is unchanged; never abuse `304` to bypass permission checks.

### 15.2. Should the Entry Point Be Cached?

If the entry point varies by permissions, a shared cache can leak private links or serve the wrong relation map across users. The conservative default is `Cache-Control: no-store`. If the entry point is public and identical for every caller, reasonable caching with versions/ETags works, provided route changes factor in client propagation windows.

Do not force clients to "re-GET the entry point every millisecond"; clients can cache it in memory for a session TTL and refresh when a link stops working. Use bounded retry/refresh strategies to avoid infinite discovery loops.

## 16. HTTP Semantics Remain the Foundation of Hypermedia

HATEOAS never permits distorting HTTP meanings. Relations and targets must pair with accurate methods, statuses, caching, validation, pagination, and idempotency rules.

| Action | Typical Method / Status | What Hypermedia Adds |
|---|---|---|
| Read entry point | `GET 200` | Advertises top-level relations |
| List orders | `GET 200` | `self`, `next`, `prev`, item links |
| Create order | `POST 201` when created | `Location` and `self` of new order |
| Start background task | `POST 202` when queued | Link/Location to operation monitor |
| View running task | `GET 200` + `RUNNING` | Link to operation itself and relevant actions |
| Completed task | `GET 200` + result link, or `303` | Locate result resource |
| Conditional update | `PATCH`/`PUT` + `If-Match` | Action/profile documents preconditions and payloads |
| Request cancellation | `POST` to cancellation resource per contract | Advertised only when meaningful |
| Too many requests | `429` optionally with `Retry-After` | Client slows down polling |

### 16.1. Link Actions and Idempotency

If a client calls a POST action and drops connection before receiving the response, it must not assume failure and retry unboundedly. For side-effecting operations like creating orders, cancelling, or paying, specify `Idempotency-Key` in profile/action contracts, define scope/retention, and return the original operation/resource on valid retries. Hypermedia **does not automatically make POST idempotent**.

### 16.2. Background Processing State

An action can yield an operation resource that completes asynchronously. Clients follow `Location` or the published monitor rel, observe `QUEUED/RUNNING/SUCCEEDED/FAILED`, and poll with backoff. Never assume an advertised action link means the task completes synchronously or is guaranteed to succeed.

### 16.3. Errors Can Also Guide Recovery

A `409 Conflict` when an order is no longer cancellable can use `application/problem+json` with `type`/`code` and, if useful per contract, a link to the latest resource so the client can refresh. Never turn errors into HTTP 200 merely to include `_links` in every body. Links are **supplementary guidance**; HTTP status codes must still accurately describe request outcomes.

## 17. API Evolution: Changing URIs While Keeping Relations

This benefit must be verified empirically, not merely claimed:

**Internal Version A:**

~~~json
{
  "_links": {
    "https://rels.example.test/orders": {
      "href": "/v1/orders"
    }
  }
}
~~~

**Internal Version B:**

~~~json
{
  "_links": {
    "https://rels.example.test/orders": {
      "href": "/v2/customer-purchases"
    }
  }
}
~~~

If resource semantics and media types remain compatible, clients following the `orders` rel can switch to the new target without changing URI-assembly code. However, breaking changes to JSON, states, auth, methods, or the meaning of `orders` cannot be masked by keeping the rel intact. **Relation stability is necessary in a hypermedia strategy, not a free pass to skip versioning.**

### 17.1. Steps to Migrate a Static-Path System

1. **Inventory clients and routes:** who is hardcoding `/v1/orders/{id}`, `/cancel`, page numbers, or payment paths?
2. **Define a small relation set:** entry point, orders, create-order, self, next, request-cancellation, result, and profile.
3. **Add links to existing representations:** no need to rewrite every endpoint at once; layer `_links` and content negotiation incrementally.
4. **Update clients gradually:** start with clients knowing the entry point and rels, replacing each manual URL concatenation with link traversal.
5. **Test route changes in staging:** e.g., switch `/orders/{id}/cancel` to `/orders/{id}/cancellations` without editing discovery clients.
6. **Support legacy clients during a defined window:** redirects or gateway adapters where appropriate, communicating clear deprecation dates.
7. **Monitor telemetry and retire old routes:** only after verifying usage, error rates, client versions, and rollback plans.

Adopting hypermedia does not mandate rewriting an entire API onto a new framework. Start with **entry point + self + next + key action relations**, then expand where clear value emerges.

### 17.2. What Needs Versioning?

- **Relation contracts:** changing relation semantics breaks clients relying on them. Introduce a new relation instead of mutating old meanings.
- **Media types/schemas:** changing required fields, representations, action shapes, or profiles may require compatibility/versioning mechanisms.
- **Entry point:** keep extremely stable; it can link out to differently versioned API groups.
- **Target URIs:** can change more freely if clients traverse links, keeping caching, bookmarks, and saved links in mind.
- **Business workflows:** when old operations cease to be permitted, clients must handle missing affordances or clear errors rather than relying on path changes alone.

## 18. Observability: Measuring Whether Clients Actually Discover Links

If servers emit HAL yet clients still hardcode URLs, hypermedia is pure decoration. Track:

| Metric / Outcome | Meaning |
|---|---|
| Requests to `/entry` by client type/version | Are clients bootstrapping, or hitting hardcoded routes directly? |
| `404` rates on retired routes after target moves | Shows clients still assembling old URIs |
| `4xx` rates on state-dependent actions | Shows clients invoking unadvertised actions or stale links |
| Media type / unknown relation parse errors | Compatibility between served representations and clients |
| Cache hit/miss, `304`, stale representations | Are link sets refreshed properly on state changes? |
| Follow-up GETs via `next` links | Are clients using published pagination? |
| Retry/duplicate POST rates with Idempotency-Key | Are clients handling network errors properly? |
| End-to-end journey latency from discovery to completion | Does hypermedia add unacceptable round-trip overhead? |

Never log raw bearer tokens, full URLs holding sensitive data, or PII purely for discovery analytics. Attach correlation IDs, resource types, rels, and client versions safely per privacy policies.

### 18.1. Performance Trade-Offs

Hypermedia can add GET round-trips if clients fetch entry points and each representation before acting. Mitigate overhead via:

- Selective `_embedded` resources to avoid per-item detail GETs.
- Sensible caching for public resources and stable links.
- Allowing clients to resume from previously issued URIs while valid, rather than restarting from `/entry` on every single step.
- Returning updated representations and links directly inside successful POST responses.
- Bounding graph depth/size to avoid N+1 network round-trips.

Avoid embedding entire collections or every relation into massive payloads. Base embedding choices on use cases, item counts, permissions, and bandwidth budgets. Measure end-to-end p95 latency rather than single-endpoint latency in isolation.

## 19. Testing Hypermedia Contracts

Tests must prove two things: **the server emits links matching state and permissions**, and **the client follows links instead of guessing routes**.

### 19.1. Server Test Matrix

| Scenario | Expectation |
|---|---|
| GET entry point with order-read permission | `200`, valid HAL, includes `orders` and `profile` rels |
| GET entry point with order-create permission | Includes `create-order` rel |
| GET entry point without create permission | Omits `create-order`; POST still rejects unauthorized calls |
| GET collection with more pages | Includes `next` rel with valid cursor URI |
| GET collection final page | No erroneous `next` or cyclic link |
| GET item in `PENDING_PAYMENT` | Includes policy-permitted links/affordances |
| GET item in `SHIPPED` | Omits direct cancellation if disallowed; includes tracking when allowed |
| Read permission revoked | Item GET or action rejected even with saved old link |
| POST create order succeeds | `201` + Location + `self` matching new resource |
| POST background report | `202` + operation URI per contract |
| GET completed operation | Valid `result` link or `303 Location` |
| Resource/target moved to new route | Rel and semantics preserved; clients follow new link seamlessly |
| Relative URI links | Clients resolve accurately against source URI |
| Content negotiation across media types | `Content-Type` and body match chosen format or return proper error |
| Stale ETag after state transition | Never wrongly returns `304` keeping outdated actions |
| `Link` header alongside body `_links` | Consistent rels/targets per policy |

### 19.2. Client Tests, Including Malicious Links

| Scenario | Client Expectation |
|---|---|
| Optional rel missing | Hide/disable feature, never guess URL |
| Unknown new rel present | Ignore safely, never auto-execute action |
| Multiple links under one rel | Select by supported media type/profile |
| Unsupported `templated` link | Report unsupported feature or expand with compliant library |
| Target is `https://api.example.test/v2/orders` | Follow link without prepending old `/v1` |
| Target is `http://127.0.0.1/...` | Reject per trust policy |
| Target is external host while holding API bearer token | Never forward token to untrusted host |
| Multi-hop redirects / loops | Bounded hops and target validation at every step |
| `401/403` response | Handle auth/permission failure without infinite retries |
| POST action returns `409` due to state change | Reload representation and surface error |
| POST response lost | Retry per idempotency contract without duplicate side effects |
| `next` link with expired cursor | Handle error and restart query where appropriate |

### 19.3. MockMvc Illustrating Conditional Affordances

~~~java
// Illustrative assertions: requires @WebMvcTest, Spring Security,
// mocked use cases/authorization, and test fixtures.

mockMvc.perform(get("/entry")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        "application/hal+json"))
    .andExpect(jsonPath(
        "$._links['https://rels.example.test/orders'].href"
    ).exists());

mockMvc.perform(get("/v1/orders/ord_916")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['https://rels.example.test/request-cancellation'].href"
    ).exists());

mockMvc.perform(get("/v1/orders/ord_917")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['https://rels.example.test/request-cancellation']"
    ).doesNotExist());
~~~

These are **assertions**, not a standalone runnable test class. Mock `OrderReadUseCase`, `OrderAuthorization`, caller identities, and state rules properly. Beyond link presence/absence, test real action POSTs after state changes and cross-tenant attempts to confirm the backend never relies on link hiding.

### 19.4. The Most Important Test: Changing Paths Without Editing the Client

An integration/consumer test should:

1. Configure the client with only `https://api.example.test/entry` and documented rels.
2. Server A returns rel `orders` pointing to `/v1/orders`.
3. Server B preserves semantics and media type, returning target `/v2/customer-purchases` with updated item `self` links.
4. Run the exact same client binary and verify it still reads lists and details cleanly.
5. Move the `request-cancellation` target under the same relation; verify the client invokes it via documented method/schema.
6. Verify handling when old links expire, vanish, or get blocked by origin policy.

If the test fails because the client assembled `"/orders/" + id` somewhere, you have pinpointed real coupling to fix. This demonstrates hypermedia's actual benefit far better than checking whether JSON contains `_links`.

## 20. Practice Exercise: Refactoring an Order Management Client

**Context:** the mobile team currently hardcodes three routes:

~~~text
GET  /v1/orders
GET  /v1/orders/{id}
POST /v1/orders/{id}/cancel
~~~

The backend team plans to restructure routes:

~~~text
GET  /v2/customer-purchases
GET  /v2/customer-purchases/{publicId}
POST /v2/cancellation-requests
~~~

New paths are illustrative; we are not assuming changing routes is mandatory. The API also introduces an asynchronous cancellation workflow returning `202` with a monitor URI. Shipped orders cannot be cancelled directly; other tenants must neither view nor cancel orders.

### 20.1. Tasks

1. **Design the HAL entry point** with at least `self`, `orders`, `create-order`, and `profile`.
2. **Design the collection** with two items, `_embedded`, item `self` links, and `next` for cursor pagination.
3. **Design two representations:** a `PENDING_PAYMENT` order eligible for cancellation request, and a `SHIPPED` order omitting direct cancellation affordance.
4. **Choose an action description approach:** HAL + relation profile or Siren actions with method/fields; explain trade-offs.
5. **Write client pseudocode** knowing only the entry point and rels, without assembling URLs from `id` or `version`.
6. **Write the HTTP flow for async cancellation:** `202 Accepted` response, `Location` to operation, client polling, `SUCCEEDED/FAILED` outcome.
7. **Design authorization:** roles, owner, token audience, blocking calls to stale cancel URIs after state changes, and preventing forged cross-host links.
8. **Add concise OpenAPI** for entry point, order resource, and cancel endpoint showing `201/202/409`, media types, and error responses.
9. **List at least 10 tests:** valid/missing rels, route change, state differences, cross-tenant, relative URIs, malicious links, redirects, stale cache, retry/idempotency, pagination.
10. **Write a short ADR** stating the hypermedia decision, client complexity, URI-evolution benefits, and post-rollout success metrics.

### 20.2. Suggested Solution

Sample entry point:

~~~json
{
  "_links": {
    "self": {"href": "/entry"},
    "https://rels.example.test/orders": {
      "href": "/v2/customer-purchases"
    },
    "https://rels.example.test/create-order": {
      "href": "/v2/customer-purchases",
      "type": "application/json"
    },
    "profile": {"href": "/profiles/mayshop-order"}
  }
}
~~~

Order eligible for cancellation carries the relation:

~~~json
{
  "id": "ord_916",
  "status": "PENDING_PAYMENT",
  "_links": {
    "self": {
      "href": "/v2/customer-purchases/ord_916"
    },
    "https://rels.example.test/request-cancellation": {
      "href": "/v2/cancellation-requests",
      "type": "application/json"
    }
  }
}
~~~

Because `/v2/cancellation-requests` contains no order ID, the **action contract** must specify passing `orderId` in the request body or a protected context token/link. Example:

~~~http
POST /v2/cancellation-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 8e183a38-d775-4571-b961-55a0b4efcfb7
Content-Type: application/json

{
  "orderId": "ord_916",
  "reason": "CUSTOMER_REQUEST"
}
~~~

And when accepted for background processing:

~~~http
HTTP/1.1 202 Accepted
Location: https://api.example.test/v2/operations/op_cancel_61
Content-Type: application/hal+json

{
  "id": "op_cancel_61",
  "status": "QUEUED",
  "_links": {
    "self": {"href": "/v2/operations/op_cancel_61"}
  }
}
~~~

The client follows `Location` or the monitor rel to poll the result. **Never trust `orderId` in the body as proof of cancellation permission**: the backend must check user, tenant, state, and idempotency. If the action synchronously creates a cancellation-request resource, `201` with Location to that resource fits; align status code with what actually completed.

### 20.3. Suggested Grading Rubric

| Criterion | Points |
|---|---:|
| Entry point and relations with stable semantics | 20 |
| Collection/item representations and navigation | 15 |
| State- and permission-driven actions | 20 |
| Client avoids URI assembly, handles links/redirects safely | 20 |
| Proper HTTP/OpenAPI and idempotency/async flow | 15 |
| Route-change, security, and cache testing | 10 |
| **Total** | **100** |

A submission loaded with `_links` where the client still builds `/v1/orders/{id}/cancel` fails the goal. Conversely, a lean design using entry point, `self`, `next`, and a few core relations succeeds if it proves clients stay decoupled from internal paths.

## 21. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Client reads `id` and concatenates URLs | Coupled to route layout, hard to change versions/paths | Follow `self` and published relations |
| Naming rels after endpoint paths like `/v1/cancelOrder` | Rel changes whenever routes move, losing stability | Define rels by **business meaning**; server picks targets |
| Emitting `_links` without relation docs | Clients do not know methods, schemas, or side effects | Publish profile/rel docs, OpenAPI, and examples |
| Emitting all action links ignoring state | UI prompts invalid actions | Advertise affordances strictly per domain/policy |
| Relying solely on link hiding to protect endpoints | Callers still hit old URIs directly | Enforce authn/authz and state checks at endpoints |
| Treating HAL links as complete POST commands | Missing methods, payloads, and constraints | Use rel docs or action-capable media types |
| Conflating `Location` and `Link` | Clients confuse created resources with nav links | Use each header per HTTP semantics |
| Raw string replace on URI Templates | Broken encoding, malformed queries, injection | Use RFC 6570 libraries and validate inputs |
| Following links to any host forwarding Authorization | Token leaks, SSRF/open redirect risks | Enforce origin policy, token audiences, redirect checks |
| Caching links longer than domain state | Stale UI actions cause failed requests | Appropriate TTL/ETag, refresh, handle `409` |
| Re-GETting `/entry` before every single request | Needless latency and server load | Cache reasonably per permissions; follow still-valid links |
| Changing old relation semantics without versioning | Clients follow links and trigger wrong behavior | Preserve semantics; add new rels or version contracts |
| Adding OpenAPI `links` thinking runtime gets HAL | Runtime JSON still lacks `_links` | Emit links in runtime responses and test them |
| Using `GET` for cancellation/payment | Violates GET safety; prefetch/crawler hazards | Use proper methods/actions matching HTTP semantics |

## 22. Pre-Production Checklist for Hypermedia APIs

### Entry Point and Relations

- [ ] Stable bootstrap URI exists, configured cleanly per environment.
- [ ] Entry point representation uses proper media type and top-level relations.
- [ ] Standard relations and custom domain rels are distinguished and documented.
- [ ] Business rels document semantics, methods, payloads, statuses, and error handling.
- [ ] Clients do not concatenate routes from IDs or internal versions.

### Navigation and Actions

- [ ] Collections provide `self` and `next`/`prev` where suited; items include links.
- [ ] URI Templates are expanded/encoded accurately with validated variables, filters, and limits.
- [ ] Actions are advertised strictly by state and permissions at representation build time.
- [ ] Backend still authenticates, authorizes, and validates state when actions are invoked.
- [ ] `201 Location`, `202 monitor`, `303 Location`, and `Link` follow HTTP semantics.
- [ ] Clients tolerate missing rels, unknown rels, multi-targets, and expired links.

### Security and Performance

- [ ] Scheme/origin/host policies, redirect checks, and SSRF defenses exist if servers fetch URLs.
- [ ] Bearer tokens are never sent to external origins or mismatched audiences.
- [ ] URIs/cursors carry no secrets, sensitive data, or unprotected IDs.
- [ ] Caching, ETag, and TTL account for permissions and changing affordances.
- [ ] Link counts, depth, payloads, request rates, and timeouts are bounded.
- [ ] Hypermedia never allows unbounded query access or side effects via GET.

### Contracts and Operations

- [ ] OpenAPI, profile/relation docs, and runtime representations align.
- [ ] Tests cover states, permissions, pagination, status codes, and redirects.
- [ ] Tests verify URI changes require zero client code edits.
- [ ] Telemetry tracks old-route errors, client versions, action conflicts, and discovery overhead.
- [ ] Versioning policies cover media types/rel semantics and legacy client migrations.

## 23. Takeaways

**Discovering APIs from an entry point** lets clients locate follow-up resources and actions via **link relations**, instead of guessing paths and assembling strings from IDs. The entry point bootstraps discovery, `self` and `next` handle navigation, business relations convey intent, and action affordances/profiles specify methods, payloads, and preconditions.

Hypermedia delivers **flexibility in URI structure**, without replacing HTTP semantics, contract docs, idempotency, or authorization. Sound APIs combine meaningful runtime links with execution-time permission/state checks, bounded link traversal, and accurate caching/redirect rules. The definitive proof of value is **changing routes on the server while keeping relation-driven clients untouched**, and verifying the entire business journey continues to pass.
