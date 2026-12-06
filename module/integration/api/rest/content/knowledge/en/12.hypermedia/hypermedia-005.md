# Affordances and Describing Executable Operations

## 1. From a Link to an Actionable Capability

In a REST API, clients often need to know not only **where a resource lives**, but also **given its current state, what they can do next**. A draft order may allow editing a note, submitting for confirmation, or cancelling; once shipped, those actions may no longer be valid.

If clients must hardcode every URL and guess actions from strings like `status = "DRAFT"`, interfaces break easily whenever business rules evolve. **Hypermedia** offers another path: server responses carry links and descriptions of relevant operations so clients can **discover the next step from the current representation**.

An **affordance** in an API context is information indicating an interaction that can be performed on a resource: where to call, with which HTTP method, what content to send, and when the action makes sense. The concept stems from how an object "affords" possible uses; applied to APIs, affordances turn a representation from a passive data packet into part of an **interaction-control contract**.

This lesson belongs to the **Hypermedia** chapter of the `INTEGRATION_API_REST` module. Learners combine resource, URI, HTTP method, and status design with data contracts, authentication/authorization, idempotency, OpenAPI, error handling, and testing using Java/Spring or equivalent technologies.

After this lesson, you will be able to:

1. Distinguish **link**, **link relation**, **affordance**, **action/form**, and **workflow/state transition**.
2. Design responses indicating valid operations according to **resource state and caller permissions**.
3. Describe actions via purpose, URI, HTTP method, media type, input fields, preconditions, and response handling.
4. Understand the capabilities and limits of **HAL**, **Siren**, HTTP headers, OpenAPI, and profile/extension contracts.
5. Design clients that discover links and actions rather than concatenating URLs or parsing display text.
6. Understand why affordances are **point-in-time hints**, never replacements for server-side permission and state checks.
7. Build, document, and test hypermedia REST API examples using Java/Spring.

## 2. How Does an Affordance Differ from an Ordinary URL?

Consider an API returning an order:

```json
{
  "id": "ord-42",
  "status": "DRAFT",
  "totalMinorUnits": 158000
}
```

A client knowing `PATCH /orders/ord-42` ahead of time can try modifying the order. Yet if that operation is allowed only when status is `DRAFT`, the client has to know the rule and assemble the path itself. Adding links improves resource discovery:

```json
{
  "id": "ord-42",
  "status": "DRAFT",
  "_links": {
    "self": {"href": "/orders/ord-42"},
    "collection": {"href": "/orders"}
  }
}
```

This is a **HAL**-like representation: it links to the resource itself and its collection. However, looking only at `href`, the client **does not know whether to send PATCH or POST, which media type to use, or which fields may change**. A richer *action affordance* describes how to interact.

| Concept | Question Answered | Example |
| --- | --- | --- |
| URI | Where is the resource/interaction target located? | `/orders/ord-42` |
| Link | From this resource, which resources can be reached? | `self`, `collection`, `next` |
| Link relation (`rel`) | What is the relationship/semantics of the link? | `self`, `next`, custom relation URI for "cancellation request" |
| Affordance | What kind of interaction can be performed? | Edit note while the order is a draft |
| Action/form | How is that interaction submitted? | `PATCH`, `application/merge-patch+json`, field `note` |
| State transition | What is the valid business outcome of the action? | `DRAFT → SUBMITTED` |
| HTTP precondition | How should version preconditions be protected? | `If-Match` with strong ETag |

**A plain link does not automatically describe a complete action.** Some hypermedia formats express links without standardizing forms/actions; others provide dedicated structures for methods, media types, and fields.

## 3. Link Relations Are Semantics, Not Arbitrary Variable Names

Example:

```json
{
  "_links": {
    "self": {"href": "/orders/ord-42"},
    "next": {"href": "/orders?cursor=opaque"},
    "https://api.example.test/rels/request-cancellation": {
      "href": "/orders/ord-42/cancellation-requests"
    }
  }
}
```

Clients should not process links by first/second position in the object. They need to inspect **relation types**. For registered relations, short names like `self` or `next` apply. For custom domain relations, use a **stable relation URI** to avoid naming collisions, such as:

```text
https://api.example.test/rels/request-cancellation
```

The relation URI above is an API-defined example; **it is not an IANA-registered relation**. Link documentation should explain its meaning, states where it appears, interaction mechanics, and supported media types. Clients relying on server-published relations let the server change target URIs without client logic changes.

### What Not to Do

```javascript
// Anti-pattern: client builds URLs from IDs and knows every route ahead of time.
const cancelUrl = "/orders/" + order.id + "/cancel";
await fetch(cancelUrl, {method: "POST"});
```

This couples the client to specific path layouts and breaks easily when the API changes routes, splits services, or adds workflow endpoints. Instead, the client can look up `href` via a meaningful relation or action name. **That does not mean every API must use hypermedia**; it is an architectural choice requiring contracts and tests.

## 4. What Should an Affordance Describe?

Depending on format, action metadata may cover:

| Component | Description | Example: Edit Note Operation |
| --- | --- | --- |
| **Name/purpose** | Stable identifier for clients to recognize the action | `update-note` |
| **Target** | URL per current representation | `/orders/ord-42` |
| **HTTP method** | Execution method per HTTP contract | `PATCH` |
| **Request media type** | How to serialize the request body | `application/merge-patch+json` |
| **Input model / fields** | Allowed values, types, and constraints | `note: string, maxLength: 200` |
| **Preconditions** | State, permissions, version, or other prerequisites | Order still `DRAFT`; send `If-Match` |
| **Outcome** | Success status, target resource, new relations | `204`; re-GET `self` |
| **Expected errors** | Conflict, validation, precondition, permission | `409`, `412`, `422`, `403` |

No single attribute—not even `method`—captures everything. For example, `POST /orders/ord-42/cancellation-requests` may mean **creating a cancellation request**, not guaranteeing immediate order cancellation; status `202 Accepted` or `201 Created` depends on the model, and clients must monitor the cancellation-request resource.

"Required," "length," and "enum" field rules can be described via schemas/metadata. However, **dynamic business rules** like "cancellable only within 15 minutes of confirmation" usually cannot be fully expressed in static JSON Schema. In those cases, representations enable action discovery while the server enforces final rules.

## 5. End-to-End Example: Order Lifecycle

Assume the Order API has a simplified state model:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: submit
    DRAFT --> CANCELLED: cancel
    SUBMITTED --> CONFIRMED: payment confirmed
    SUBMITTED --> CANCELLED: cancellation accepted
    CONFIRMED --> CANCELLING: request cancellation (if eligible)
    CANCELLING --> CANCELLED: cancellation completed
    CANCELLING --> CONFIRMED: cancellation rejected
    CANCELLED --> [*]
```

This diagram is a **lesson assumption**, not a universal model for every order system. Payments and refunds may require additional states, sagas, and specific cancellation policies. Here the goal is observing how **affordances evolve with state**.

### Published Operation Matrix

| Order Status | Authorized Caller | Advertised Actions | Additional Conditions |
| --- | --- | --- | --- |
| `DRAFT` | Order owner | `update-note`, `submit-order`, `request-cancellation` | Current version, validation |
| `SUBMITTED` | Order owner | View status, optionally `request-cancellation` | Cancellation window open, task incomplete |
| `CONFIRMED` | Order owner | View order; request cancellation if policy permits | Timeframe, item type, shipping/payment state |
| `CANCELLING` | Order owner | Track cancellation request | No duplicate cancellations |
| `CANCELLED` | Order owner | View order, contact support if needed | Cancellation no longer advertised |
| Any | Caller lacking read access | Do not return confidential representation | Verify auth/authz before responding |

In our simplified model, we focus on `DRAFT` and `CANCELLED`. Clients **do not need to replicate a full state table** to decide whether to show a "Cancel" button if they obtain active affordances from responses.

### What Does the Client See in Each State?

```mermaid
flowchart LR
    GET["GET /orders/{id}"] --> AUTH{"Can view?"}
    AUTH -- "No" --> DENY["401/403/404 per policy"]
    AUTH -- "Yes" --> STATE{"State and policy"}
    STATE -- "DRAFT" --> D["self + update-note + submit + cancel"]
    STATE -- "CONFIRMED" --> F["self + cancel if still eligible"]
    STATE -- "CANCELLED" --> C["self; cancel omitted"]
    D --> UI["Client renders actions from representation"]
    F --> UI
    C --> UI
```

The diagram sketches server-side flow. In practice, **read permission does not imply action permission**. Policies often differ across personal accounts, administrators, agents, and operations roles.

## 6. HAL: Convenient Links, But Not Self-Describing Forms

**HAL** (*Hypertext Application Language*) expresses resources and links, commonly with `application/hal+json`. Example `DRAFT` order:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.test
Accept: application/hal+json

HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "ord-42-v7"

{
  "id": "ord-42",
  "status": "DRAFT",
  "note": "Morning delivery",
  "_links": {
    "self": {"href": "/orders/ord-42"},
    "collection": {"href": "/orders"},
    "https://api.example.test/rels/request-cancellation": {
      "href": "/orders/ord-42/cancellation-requests"
    }
  }
}
```

This lets the client **locate targets by relation**. However, standard HAL **lacks a general action/form model defining method, body type, and input fields**. The `request-cancellation` link alone does not prove the client should GET or POST. Knowing from relation documentation that it uses `POST` relies on an **external convention/contract outside HAL**.

Options when deeper action metadata is needed:

1. Use HAL for navigation and **relation contracts/documentation** (e.g., OpenAPI) for action details.
2. Use a **hypermedia type with actions/forms**, such as Siren, when supported by expected clients.
3. Extend the representation with a custom `actions` field under a documented profile; do not claim that custom extension is a built-in HAL feature.

Never label an arbitrary response containing `_links` as "full HATEOAS support." Hypermedia's value lies in **relations and contract-driven client navigation**.

## 7. Siren: Describing Links and Actions Together

**Siren** is a JSON-based hypermedia format (commonly `application/vnd.siren+json`) using `entities`, `links`, `properties`, and `actions`. An action can describe `name`, `href`, `method`, `type`, and form `fields`.

Example `DRAFT` order with an edit-note action and a cancellation-request action:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.siren+json
ETag: "ord-42-v7"
Cache-Control: private, no-store

{
  "class": ["order"],
  "properties": {
    "id": "ord-42",
    "status": "DRAFT",
    "note": "Morning delivery"
  },
  "links": [
    {"rel": ["self"], "href": "/orders/ord-42"},
    {"rel": ["collection"], "href": "/orders"}
  ],
  "actions": [
    {
      "name": "update-note",
      "title": "Edit note",
      "method": "PATCH",
      "href": "/orders/ord-42",
      "type": "application/merge-patch+json",
      "fields": [
        {"name": "note", "type": "text", "value": "Morning delivery"}
      ]
    },
    {
      "name": "request-cancellation",
      "title": "Request order cancellation",
      "method": "POST",
      "href": "/orders/ord-42/cancellation-requests",
      "type": "application/x-www-form-urlencoded",
      "fields": [
        {"name": "reason", "type": "text"}
      ]
    }
  ]
}
```

In this example:

- `links` locate related resources; `actions` describe interaction capabilities.
- `name` is the programmatic key identifying the action type; `title` is a localizable display label.
- `method` and `type` specify the HTTP method and request media type.
- `fields` hint at form inputs. For `application/x-www-form-urlencoded`, clients encode `reason=...`; for `application/merge-patch+json`, JSON object construction and `null` semantics must follow the media type/endpoint contract.
- Siren fields **do not replace a full JSON Schema**, particularly for nested objects, cross-field constraints, preconditions, or complex payload formats.

Described actions reflect **capabilities at GET time**, not a guarantee that the next POST/PATCH will succeed. State or permissions may change after the response is sent.

### When the Order Is Cancelled

The server may return:

```json
{
  "class": ["order"],
  "properties": {
    "id": "ord-42",
    "status": "CANCELLED",
    "note": "Morning delivery"
  },
  "links": [
    {"rel": ["self"], "href": "/orders/ord-42"},
    {"rel": ["collection"], "href": "/orders"}
  ],
  "actions": []
}
```

The client hides "Edit note" and "Request cancellation" because those affordances are absent. Still, clients must handle server rejections for previously advertised actions because GET responses can become stale.

## 8. Links and Forms Do Not Replace HTTP Semantics

Hypermedia helps clients **discover** capabilities, yet execution must still honor HTTP:

| Action | Typical HTTP Method | Example Success Status | Notes |
| --- | --- | --- | --- |
| View order | `GET` | `200 OK` | GET is safe semantically; causes no business side effects |
| View next page | `GET` via `next` link | `200 OK` | Cursor must preserve filters/authorization |
| Edit subset of fields | `PATCH` | `200` or `204` | Explicit patch media type, atomic handling, ETag |
| Replace whole representation when permitted | `PUT` | `200` or `204` | PUT idempotency and preconditions |
| Create cancellation request as child resource | `POST` | `201` or `202` depending on created vs. processing | Prevent duplicates and document follow-up resource |
| Delete resource when genuinely deleting | `DELETE` | `200` or `204` | Do not use DELETE if "cancel order" has its own lifecycle/audit |

For cancellation requests, modeling a child resource `/orders/{id}/cancellation-requests` centers on the **cancellation-request resource** instead of turning every business action into RPC. Not every workflow needs this URI pattern; choose models reflecting actual lifecycles and contracts.

### HTTP Headers Also Convey Partial Capability Information

Example:

```http
HTTP/1.1 200 OK
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/merge-patch+json
ETag: "ord-42-v7"
Link: </orders>; rel="collection"
```

`Allow` commonly appears on `405 Method Not Allowed` responses and may appear elsewhere; it lists methods supported on the resource per HTTP semantics. `Accept-Patch` advertises supported patch-document media types. `Link` carries relations. **These headers do not inherently express complete permission rules, business states, or form schemas**.

Note that `OPTIONS` is not a universally standardized "API listing every dynamic per-user action." An API may return extra metadata in OPTIONS, but clients should depend on it only when specified in the contract.

## 9. Conditional Affordances and State Changing Over Time

Suppose a client GETs an order at `T1` and receives the `request-cancellation` action. By `T2`, the warehouse begins shipping; per business rules, the order is no longer eligible to cancel.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: GET /orders/ord-42
    A->>D: Read state + permissions
    D-->>A: DRAFT, version=7
    A-->>C: 200 Siren; cancel action, ETag v7
    Note over A,D: Another operation transitions order to SUBMITTED, version=8
    C->>A: POST cancellation-requests (referencing stale state)
    A->>D: Check permissions + current state
    D-->>A: No longer eligible for cancellation
    A-->>C: 409 Conflict or 412 if stale If-Match
    C->>A: Re-GET order
    A-->>C: New representation, updated actions
```

This is a *time-of-check/time-of-use* (TOCTOU) scenario: permissions and conditions evaluated during GET **do not replace checks at write time**.

Designs require two layers:

1. **Affordance presentation layer:** advertise only actions expected to be valid when generating the representation, avoiding useless UI prompts.
2. **Execution layer:** enforce authentication, resource authorization, state transitions, concurrency, invariants, and input validation when executing the operation.

When lost updates are a risk, clients send the representation's strong ETag in `If-Match`, and servers check it at write time. Use **412 Precondition Failed** when `If-Match` mismatches; use **409 Conflict** for business-state conflicts unrelated to HTTP preconditions. Never skip validation because "the action was advertised."

## 10. Affordances and Authentication/Authorization

Affordances are **not security clearances**. An API should not advertise dangerous operations to unauthorized users, yet even if an action is hidden, callers can still send raw HTTP requests to the URI. The server must enforce permissions on **every request**.

| Scenario | What Should the Representation Do? | What Must the Execution Endpoint Do? |
| --- | --- | --- |
| Guest unauthorized to view order | Do not reveal confidential content | Return `401`, `403`, or `404` per policy |
| Owner viewing DRAFT | Show actions valid for owner | Verify edit permission, state, and ETag on PATCH |
| Read-only staff | Omit write actions in this role's representation | Reject unauthorized PATCH/POST |
| Permission revoked after GET | Stale action may remain in client cache | Reject on the next write request |
| Unauthorized to view sensitive fields | Do not advertise sensitive fields/forms | Ensure validation/error messages do not leak data |

Security considerations when emitting hypermedia:

- **Tenant isolation:** generate actions only on resources the caller is permitted to view and act upon.
- **CORS, CSRF, and browser credentials:** state-changing actions must still enforce CSRF defenses with cookie-based sessions; hypermedia does not exempt you.
- **Caching:** representations with permission- or state-dependent affordances need proper cache controls to avoid cross-user leaks. `Cache-Control: private` or `no-store` should be considered per data sensitivity.
- **SSRF/open redirect in clients:** if a server-side client follows links emitted by another API, restrict trusted sources, schemes, and allowed hosts; never treat arbitrary `href` values as safe.
- **Input validation:** action metadata guides clients; user input must still be validated server-side.

A client normally renders advertised actions while preparing UX for errors if permissions or state changed. Having the "Cancel" button disappear upon refresh is normal behavior in stateful systems.

## 11. Designing Clients Around Relations/Actions Instead of Hardcoded Routes

A hypermedia client should use **stable semantic identifiers** to pick actions.

### Anti-Pattern: Inferring from Status and Building URLs

```typescript
// Fragile when server changes routes or adds new business rules.
if (order.status === "DRAFT") {
  await fetch("/orders/" + order.id + "/cancel", {
    method: "POST"
  });
}
```

### Action-Driven Approach

```typescript
type SirenAction = {
  name: string;
  title?: string;
  method?: string;
  href: string;
  type?: string;
  fields?: Array<{name: string; type?: string; value?: unknown}>;
};

type SirenOrder = {
  properties?: {id?: string; status?: string};
  links?: Array<{rel: string[]; href: string}>;
  actions?: SirenAction[];
};

function findAction(
  representation: SirenOrder,
  name: string
): SirenAction | undefined {
  return (representation.actions ?? []).find(a => a.name === name);
}

const cancel = findAction(orderRepresentation, "request-cancellation");
if (cancel) {
  showCancelButton(async (reason: string) => {
    // Target, method, and content type come from the affordance.
    // Only follow trusted hrefs satisfying same-origin policy.
    const target = new URL(cancel.href, apiBaseUrl);
    assertAllowedApiUrl(target);

    const form = new URLSearchParams({reason});
    const response = await fetch(target.toString(), {
      method: cancel.method ?? "GET",
      headers: {
        "Content-Type": cancel.type ?? "application/x-www-form-urlencoded"
      },
      body: form.toString(),
      credentials: "include"
    });
    await handleResponse(response);
  });
}
```

This is **TypeScript pseudocode** where `orderRepresentation`, `apiBaseUrl`, `showCancelButton`, `assertAllowedApiUrl`, and `handleResponse` are project-defined. It applies specifically to the form-urlencoded action in this lesson. Production clients must restrict allowed HTTP methods, verify schemes/hosts, handle CSRF/tokens, timeouts, HTTP errors, idempotency keys, and precondition headers per contract. **Never automatically invoke every discovered action**: clients need explicit user intent or an authorized workflow trigger.

Clients can rely on:

- `rel` for navigation, such as `self` or `next`.
- `action.name` to identify operation semantics within the chosen format.
- `method`, `href`, `type` to build requests.
- Published schemas/profiles to validate inputs and build forms.
- HTTP statuses, Problem Details, and resulting links to determine next steps.

When an unknown action appears, clients should not crash. When a known action disappears, clients should hide/disable the button and accept the server's current state.

## 12. Media Types, Schemas, and Input Semantics

An affordance may declare a text `note` field, yet a JSON API needs an explicit contract:

```http
PATCH /orders/ord-42 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "ord-42-v7"

{"note":"Deliver after 5 PM"}
```

Here `application/merge-patch+json` defines **PATCH content semantics**: object members are merged, and `null` can signify deleting a property. If a client guesses `application/json` or `form-urlencoded`, the server may respond with **415 Unsupported Media Type**.

A complete action specification for complex applications typically needs:

1. **Exact media type**, not merely "JSON."
2. **Request schema** (JSON Schema/OpenAPI schema or profile documentation) for types and constraints.
3. **Operation semantics**: replace, append, delete, submit request, confirm, etc.
4. **HTTP conditions** such as `If-Match` or `Idempotency-Key` if required by the contract.
5. **Outcomes**: 200/201/202/204, tracking URLs, validation/conflict errors.

Simple form-field lists cannot express nested objects or cross-field rules. Link to schemas or media type profiles where needed. Remember that **OpenAPI does not inject actions into runtime responses**; it documents potential operations at the static contract level.

## 13. OpenAPI and Hypermedia Complement Each Other

Two common misconceptions: "We have OpenAPI listing endpoints, so hypermedia adds no value" or "With hypermedia, we need no contract documentation."

| Aspect | OpenAPI | Hypermedia in Responses |
| --- | --- | --- |
| Primary purpose | Static API contract: paths, methods, parameters, schemas, responses | Discovering links and actions **in the current resource context** |
| Dynamic state/role behavior | Can note conditions in text/schema, cannot select runtime actions | Server selects advertised actions per state, role, and policy |
| Input format | Very strong with schemas, required fields, examples | Format-dependent; action fields can be simple, paired with schemas |
| SDK generation | Convenient for code generation and contract tests | Clients learn next steps from responses |
| URI evolution | Generated clients tie to paths unless wrapped in discovery | Relations/actions stay stable when target URIs change |
| Access control | Documents security schemes | Presents affordances per permissions at GET time; does not replace enforcement |

Real systems can use **both**: OpenAPI to specify resources, methods, schemas, and errors; hypermedia to surface actions **currently meaningful** in the resource's state.

### Illustrative OpenAPI Snippet

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    get:
      summary: Return order representation with affordances
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Order and currently available actions
          headers:
            ETag:
              description: Entity tag for conditional updates
              schema: { type: string }
          content:
            application/vnd.siren+json:
              schema:
                $ref: '#/components/schemas/SirenOrder'
  /orders/{id}/cancellation-requests:
    post:
      summary: Create cancellation request if still eligible
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/x-www-form-urlencoded:
            schema:
              type: object
              required: [reason]
              properties:
                reason:
                  type: string
                  minLength: 1
                  maxLength: 200
      responses:
        '201': { description: Cancellation request resource created }
        '409': { description: Order no longer eligible for cancellation }
        '403': { description: Not authorized to request cancellation }
components:
  schemas:
    SirenOrder:
      type: object
      description: Simplified Siren representation of the Orders API
      properties:
        class:
          type: array
          items: { type: string }
        properties: { type: object }
        links:
          type: array
          items: { type: object }
        actions:
          type: array
          items: { type: object }
```

This is a **simplified schema to illustrate relationships**, not a full Siren schema, and omits full responses/Problem Details. Production APIs must define detailed schemas, auth, idempotency, version preconditions, and error contracts. `actions` is dynamic, so OpenAPI does not guarantee a given action always appears in every response.

## 14. Java/Spring Design: Generating Actions from State and Permissions

One implementation pattern builds Siren representations at the API layer using **domain snapshots and policy rules**. Avoid duplicating "which orders get a Cancel button" as hand-coded conditions across every client.

### 14.1. Simplified Representation Model

```java
// Spring Boot 3 / Java 17+, imports omitted for brevity.
record SirenLink(List<String> rel, String href) {}

record SirenField(String name, String type, Object value) {}

record SirenAction(
    String name,
    String title,
    String method,
    String href,
    String type,
    List<SirenField> fields
) {}

record SirenOrder(
    @JsonProperty("class") List<String> classes,
    Map<String, Object> properties,
    List<SirenLink> links,
    List<SirenAction> actions
) {}

record OrderSnapshot(
    UUID id, String status, String note, long version
) {
    String etag() {
        return "\"order-" + id + "-v" + version + "\"";
    }
}
```

`SirenOrder` is a Siren subset used in this example. `@JsonProperty("class")` outputs the expected Siren `class` key instead of `classes`. In APIs with multiple entities, links, and schemas, model the chosen format completely or use a vetted library.

### 14.2. Controller Emitting Dynamic Actions

```java
@RestController
@RequestMapping("/orders")
class OrderRepresentationController {
    private final OrderQueryService orders;
    private final OrderPolicy policy;

    OrderRepresentationController(OrderQueryService orders,
                                  OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    @GetMapping(path = "/{id}", produces = "application/vnd.siren+json")
    ResponseEntity<SirenOrder> get(
            @PathVariable UUID id, Authentication authentication) {
        // Query must enforce access rights by user + tenant.
        OrderSnapshot order = orders.findAuthorized(id, authentication);
        String base = "/orders/" + order.id();

        List<SirenAction> actions = new ArrayList<>();

        if ("DRAFT".equals(order.status())
                && policy.canEditNote(authentication, order)) {
            actions.add(new SirenAction(
                "update-note", "Edit note", "PATCH",
                base, "application/merge-patch+json",
                List.of(new SirenField("note", "text", order.note()))
            ));
        }

        if (policy.canRequestCancellation(authentication, order)) {
            actions.add(new SirenAction(
                "request-cancellation", "Request cancellation", "POST",
                base + "/cancellation-requests",
                "application/x-www-form-urlencoded",
                List.of(new SirenField("reason", "text", null))
            ));
        }

        SirenOrder body = new SirenOrder(
            List.of("order"),
            Map.of("id", order.id().toString(),
                   "status", order.status(),
                   "note", order.note() == null ? "" : order.note()),
            List.of(
                new SirenLink(List.of("self"), base),
                new SirenLink(List.of("collection"), "/orders")
            ),
            actions
        );
        return ResponseEntity.ok()
            .eTag(order.etag())
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
```

`OrderQueryService` and `OrderPolicy` are project abstractions. The controller **never infers permissions from the client**, delegating instead to services/policies. `OrderSnapshot.etag()` is illustrative; production systems must ensure strong entity tags and versions capture every change to protected representations. If representations vary by permissions or locale while emitting the same strong ETag, revisit validator generation per variant.

### 14.3. Endpoints Still Re-Verify on Execution

```java
@RestController
@RequestMapping("/orders")
class OrderCommandController {
    private final OrderCommandService commands;

    OrderCommandController(OrderCommandService commands) {
        this.commands = commands;
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<Void> updateNote(
            @PathVariable UUID id,
            @RequestHeader("If-Match") String ifMatch,
            @RequestBody JsonNode patch,
            Authentication authentication) {
        // Validate schema, field allowlist, permissions, state,
        // version, and transaction inside the service.
        String newEtag = commands.updateNote(
            id, ifMatch, patch, authentication);
        return ResponseEntity.noContent().eTag(newEtag).build();
    }

    @PostMapping(
        path = "/{id}/cancellation-requests",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    ResponseEntity<Void> requestCancellation(
            @PathVariable UUID id,
            @RequestParam("reason") String reason,
            Authentication authentication) {
        URI createdUri = commands.requestCancellation(
            id, reason, authentication);
        return ResponseEntity.created(createdUri).build();
    }
}
```

This sample illustrates **routing contracts and separation of responsibilities**, not a standalone compilable application. Service methods, security, validation, authorization, transactions, policies, outbox, error handling, and idempotency all require full implementation. If cancellation requests are processed asynchronously without creating the resource immediately per contract, return `202 Accepted` with a tracking URL instead of automatically returning `201`.

Crucially: `get()` only builds actions expected to be available; `updateNote()` and `requestCancellation()` must **enforce the same rules at write time**. Advertising an action while omitting server-side enforcement is a design flaw.

## 15. Errors, ETags, Idempotency, and Follow-Up Outcomes

A helpful affordance guides the client to **recoverable steps after an error**. Document these cases:

| Scenario | Typical HTTP Status | What Should the Client Do? |
| --- | --- | --- |
| Action media type unsupported | `415 Unsupported Media Type` | Send the published `type` per contract |
| Malformed action request body | `400 Bad Request` | Fix request representation |
| Invalid field values | `422 Unprocessable Content` per policy | Display field errors without parsing `detail` prose |
| Update with stale ETag | `412 Precondition Failed` | Re-GET and retrieve fresh affordances/ETag |
| Action invalidated by state change | `409 Conflict` | Re-GET resource and update UI |
| Caller lacks permissions | `401` or `403` depending on cause | Authenticate or show unauthorized state |
| Cancellation request created | `201 Created` | Follow `Location` to cancellation request |
| Asynchronous task accepted | `202 Accepted` | Follow link to processing status |
| Transient system failure | `503 Service Unavailable` when appropriate | Bounded retry depending on operation safety |

Problem Details example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order/cancellation-unavailable",
  "title": "Cannot request cancellation in current state",
  "status": 409,
  "detail": "The order has changed state. Reload before continuing.",
  "instance": "/orders/ord-42/cancellation-requests",
  "code": "order.cancellation_unavailable"
}
```

`code` is an API extension under RFC 9457. Clients should branch on `type` or published stable codes, not parse prose messages. When status changes between GET and action execution, normal recovery is **re-GETting the resource for fresh affordances**, not retrying POST indefinitely.

### Idempotency for Unsafe Actions

HTTP `POST` creating a cancellation request or `PATCH` can mutate state. If a client times out after sending, it **cannot be sure whether the server committed**. For operations where duplicates could create two requests or double charges, consider:

- `Idempotency-Key` scoped by caller, endpoint, and payload per contract.
- Database unique constraints, such as at most one active cancellation request per order.
- A status-tracking endpoint for the created resource.
- Bounded retries with backoff; never replay blindly without safety guarantees.

Presence of an action in a response **does not confer idempotency**. HTTP methods, operation semantics, and deduplication mechanisms must be designed explicitly.

## 16. Affordances on Collections and Pagination

Hypermedia applies to collections as well as single resources. A collection can advertise:

- `self`: URI of the current collection page.
- `next`, `prev`: continue paging when results remain.
- `item` or entity links: paths to individual elements.
- `create-order`: action to create a new resource when authorized.

HAL-like list example:

```json
{
  "items": [
    {"id": "ord-42", "status": "DRAFT"},
    {"id": "ord-41", "status": "SUBMITTED"}
  ],
  "_links": {
    "self": {"href": "/orders?limit=2"},
    "next": {"href": "/orders?limit=2&cursor=opaque"}
  }
}
```

The `next` relation lets clients **follow the server-returned path** rather than incrementing `offset` or building cursors. `next` disappears at the final page. Clients should not assume `next` guarantees frozen data; list consistency during traversal is a separate contract (live, anchored, or snapshot if supported).

An order-creation action belonging to a **collection** can be expressed with a Siren action or another format. In plain HAL, a collection link alone does not describe the POST payload. Place affordances on the exact representation the client interacts with instead of stuffing the entire system's action catalog into an unrelated object.

## 17. Evolving and Advertising Affordances Across API Versions

A key reason to use hypermedia is reducing dependence on specific paths. Still, **semantic identifiers** are also contracts:

1. Keep `rel` and `action.name` stable when operation meaning is unchanged.
2. You can change `href` behind the same relation as long as behavior stays compatible.
3. When an action no longer applies, **omit** it from the current representation; clients handle missing actions gracefully.
4. When adding new actions, older clients should safely ignore unrecognized ones.
5. When changing media type, method, input semantics, or outcomes, assess whether it breaks affordance-driven clients.
6. When changing an action's meaning, consider a new relation/name or contract version rather than silently repurposing the old one.
7. Define an **entry point** so clients can discover root resources; clients cannot discover a system out of thin air without a starting point.

Hypermedia clients do not mean "zero code changes when business workflows change." Clients still need to understand relations/actions and operation semantics. The payoff is eliminating needless coupling to URI layouts and state-based action selection rules.

### Choosing a Format by Need

| Need | Viable Options | Considerations |
| --- | --- | --- |
| Primarily resource navigation and pagination | HAL, JSON:API links, or HTTP Link | Links do not specify methods or forms |
| In-representation actions/forms | Siren or an action-capable media type/profile | Clients must understand format and action semantics |
| Schemas, validation, SDKs, and mocks | OpenAPI/JSON Schema | Complementary; does not replace runtime affordances |
| HTTP headers for capabilities | `Allow`, `Accept-Patch`, `Link`, `ETag` | Insufficient for dynamic business policies |
| State- and permission-dependent actions | Server builds affordances from policy | Must re-check at execution time |

## 18. Testing to Prove Affordances Are Reliable

Testing hypermedia **is more than asserting `_links` or `actions` exists**. You must verify alignment across action metadata, HTTP contracts, and server behavior.

### Test Matrix

| Scenario | Expected Representation | Execution Verification |
| --- | --- | --- |
| `DRAFT` order, owner | `update-note` and `request-cancellation` present | Valid PATCH/POST succeeds per contract |
| `CANCELLED` order | No edit/cancel actions | Manual request still rejected |
| Read-only user | Read links present; no write actions | Unauthorized PATCH/POST returns 403/404 per policy |
| State changed after GET | Old affordances may be stale | Stale action returns 409/412; re-GET refreshes actions |
| Stale ETag | Representation may be cached on client | Server returns 412, preventing lost updates |
| Wrong Content-Type | Action advertises valid media type | Requests with another media type return 415 |
| Missing or invalid form fields | Input description present | Server returns 400/422; no commit |
| Client encounters unknown new action | Representation includes extra action | Client does not crash, ignores unknown action |
| Action URI changes, name/rel unchanged | New `href` in response | Client continues invoking via affordance |
| Another tenant's resource | No unauthorized data or affordances | Cross-tenant access prevented |
| GET returns gateway error body | No valid affordances | Client falls back per HTTP status |

### Sample MockMvc Test for Siren

```java
// JUnit/MockMvc sketch; fixtures and security identities provided by project.
@Test
void draftOrderAdvertisesUpdateAndCancelActions() throws Exception {
    UUID orderId = seedOrder("DRAFT");
    mockMvc.perform(get("/orders/{id}", orderId)
            .accept("application/vnd.siren+json")
            .with(user("owner")))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.parseMediaType("application/vnd.siren+json")))
        .andExpect(jsonPath("$.actions[?(@.name=='update-note')]")
            .isNotEmpty())
        .andExpect(jsonPath("$.actions[?(@.name=='request-cancellation')]")
            .isNotEmpty());
}

@Test
void cancelledOrderDoesNotAdvertiseCancellation() throws Exception {
    UUID orderId = seedOrder("CANCELLED");
    mockMvc.perform(get("/orders/{id}", orderId)
            .accept("application/vnd.siren+json")
            .with(user("owner")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.actions").isEmpty());

    // Yet the server must still reject manual POSTs:
    mockMvc.perform(post("/orders/{id}/cancellation-requests", orderId)
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("reason", "Changed mind")
            .with(user("owner")))
        .andExpect(status().isConflict());
}
```

This is **illustrative code**, assuming `seedOrder`, security fixtures, and MockMvc setup. Depending on JsonPath matcher versions, filter expressions can be replaced by parsing the body and looking up actions by `name`. What matters is testing **both presence/absence and actual server enforcement**, without locking down `actions` array ordering.

### Contract Tests for Methods and Media Types

For every advertised action, verify:

1. `href` falls within allowed scope and resolves validly.
2. `method` is within the client-supported set.
3. `type` matches the endpoint, especially for PATCH and forms.
4. `fields` match input schemas without conflicting names or types.
5. Submitting valid data with an authorized identity yields the expected outcome.
6. Submitting invalid data or stale ETags fails accurately without unintended side effects.

A response advertising a neat "Cancel" action whose POST always returns 405 is a contract bug. Likewise, if the endpoint accepts only JSON while the action advertises `application/x-www-form-urlencoded`, clients discover the URI yet fail when using it.

## 19. Common Anti-Patterns

1. **Treating every URL as a complete affordance:** missing method, relation, or operation schema.
2. **Using UI labels as identifiers:** client checks `title = "Cancel order"`; breaks on localization. Use stable `name`/`rel`.
3. **Hardcoding URIs from IDs in clients:** fails to leverage server-published links/actions.
4. **Advertising actions incompatible with state:** client displays actions guaranteed to be rejected.
5. **Treating actions in GET as permanent authorization:** forgetting to re-verify on write endpoints.
6. **Embedding all business rules in clients:** when server policies change, older UIs act wrongly.
7. **Inventing a custom `actions` field and calling it standard Siren/HAL:** conflating custom extensions with published standards.
8. **Omitting input or media type descriptions:** clients know they can act, not what to send.
9. **Using OPTIONS alone to determine all dynamic actions:** `Allow` cannot replace state-driven authorization/policies.
10. **Ignoring stale representations:** clients assume old actions always work and fail to handle 409/412 + re-GET.
11. **Putting GET responses with sensitive actions in shared caches:** other users see unauthorized UI or data.
12. **Blindly following all links from untrusted data:** introduces SSRF risks, token leaks, or unintended side effects.
13. **Claiming hypermedia replaces OpenAPI:** drops schema, error, and versioning contracts.
14. **Testing only that `actions` is non-empty:** misses actual method/type/permission bugs.

## 20. Practice Exercise: Designing Affordances for an Order Management Service

A retail company exposes `GET /orders/{id}`, `PATCH /orders/{id}`, and `POST /orders/{id}/cancellation-requests`. The API serves mobile, web, and customer-support systems. Each client knows the root URI `/orders`, while subsequent paths must be discovered through representations.

### Business Requirements

- `DRAFT` orders: owner can edit notes and request cancellation.
- `SUBMITTED` orders: owner can request cancellation only if shipping has not started.
- `CONFIRMED` orders: can request cancellation if within the allowed time window.
- `CANCELLED` orders: no edit/cancel actions remain.
- Read-only staff must not see write actions, even though they can view orders.
- The server re-checks permissions and state **again** when executing actions.
- For conditional updates, clients send `If-Match` to detect concurrent edits.

### Task A — Design Relation and Action Names

Create a catalog covering relations `self`, `collection`, `next`, `request-cancellation`, and actions `update-note`, `request-cancellation`. For custom business relations, use stable documented URIs. Never use localized display labels for client identification.

### Task B — Write Two Representations

Write Siren representations for:

1. Owner's `DRAFT` order: view links and both actions.
2. Owner's `CANCELLED` order: view links, empty `actions`.

Specify `href`, `method`, `type`, `fields`, and ETag. Explain why `self` stays present in both states while actions change.

### Task C — Moving from HAL to Operation Descriptions

You currently have a HAL response containing only `_links.self` and `_links.collection`. Propose two approaches: keeping HAL with relation/OpenAPI documentation, or adopting Siren to describe actions. Compare engineering cost, SDK complexity, and discoverability benefits.

### Task D — Build a Client Without Hardcoded URLs

The client must:

- Look up actions by `name`, never matching `title`.
- Use provided `href` values and verify trusted sources.
- Use published methods and media types.
- Hide/disable buttons when actions are absent.
- Re-GET and render updated actions upon receiving `409`/`412`.
- Never auto-execute actions upon receiving a representation.

### Task E — Implement and Test

Build a Java/Spring controller emitting actions from state/policy while execution endpoints still enforce permissions. Write tests covering actions by status, role, stale ETag, wrong media type, invalid fields, and changing URIs while keeping `name` stable so the client keeps working.

### Design Solution Hints

| State / Role | Expected Links | Expected Actions | Server Must Check on Execution |
| --- | --- | --- | --- |
| `DRAFT` / owner | `self`, `collection` | `update-note`, `request-cancellation` | Permissions, state, version, input |
| `SUBMITTED` / owner, still cancellable | `self`, `collection` | `request-cancellation` | Latest state, cancellation window |
| `CONFIRMED` / owner, window expired | `self`, `collection` | No cancel action | State, deadline, permissions |
| `CANCELLED` / owner | `self`, `collection` | None | Reject all further cancellation attempts |
| Any / read-only staff | `self` if authorized to read | No write actions | Enforce write permissions independently |

### Grading Rubric (100 Points)

| Criterion | Points |
| --- | ---: |
| Accurate grasp of affordance, rel, action, and state | 20 |
| Valid representation and media type design | 20 |
| Discovery over hardcoding, graceful fallback UX | 15 |
| Safe authorization, state checks, and concurrency | 20 |
| Java/Spring, OpenAPI, and contract tests | 15 |
| Security, versioning, and trade-offs | 10 |

## 21. Self-Check Questions

1. Is `{"href":"/orders/42"}` enough to describe how to cancel an order? Why or why not?
2. What does `rel` explain that `href` does not?
3. In Siren, how should clients use `action.name` differently from `action.title`?
4. Why is HAL well suited for expressing links yet lacks a complete built-in form model?
5. What details are needed for a client to send a PATCH with the right media type and version?
6. If an action was advertised on GET but vanishes due to a state transition, how should the endpoint respond?
7. Why does having an action in a response never justify skipping authorization on POST/PATCH?
8. Why should the server omit write actions from representations served to read-only users?
9. Can an action's URI change without changing `name`/relation? Under what conditions is that compatible?
10. Why must clients tolerate unknown new actions and removed old actions?
11. What do `Allow`, `Accept-Patch`, and `Link` headers describe, and what do they leave unspecified?
12. How do OpenAPI and hypermedia differ in static vs. dynamic guarantees?
13. If an action returns `202 Accepted`, how should the client track the workflow's status?
14. Why must caching of representations with permission-dependent affordances be restricted?
15. Which test proves the `request-cancellation` action is both accurately advertised and impossible to abuse once ineligible?

**Key takeaway:** affordances elevate hypermedia from mere URL lists into **semantically meaningful interaction guides**. Servers describe relations, actions, methods, media types, and inputs fitting the resource's state; clients discover and invoke them per contract instead of guessing routes or parsing UI text. Yet affordances reflect capability **only when the response was generated**: endpoints must still enforce permissions, state, versions, and business invariants at execution time. Hypermedia and OpenAPI complement each other so APIs remain both discoverable and backed by explicit data contracts.
