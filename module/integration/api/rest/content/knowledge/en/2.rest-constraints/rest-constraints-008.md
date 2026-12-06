# Hypermedia Driving Application State Transitions

A response can return more than data. It can also tell the client where it stands, which resources it can navigate to, and which business requests it can send next. When a client picks its next step based on controls embedded in a received representation, hypermedia is driving the application flow.

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson explains the mechanism commonly known as **HATEOAS — Hypermedia as the Engine of Application State**. Examples connect hypermedia to resources, URIs, HTTP methods, status codes, data contracts, and operational requirements of a Java/Spring API or equivalent technology.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish client-side application state from server-managed resource state.
- Explain the roles of links, relations, media types, and submission controls.
- Design representations with options tailored to business state and caller permissions.
- Write client flows following received relations and controls rather than constructing every URI manually.
- Recognize hypermedia's limits regarding authorization, concurrent updates, retries, and contract compatibility.

## 2. From Plain Data to Data with Controls

### 2.1. Client Knows Every Path Upfront

A simple response might contain only:

~~~json
{
  "id": "ord-1042",
  "status": "CONFIRMED",
  "version": 7,
  "total": 350000,
  "currency": "VND"
}
~~~

To cancel the order, the client might have to hardcode rules:

~~~text
If status is CONFIRMED:
    show Cancel button
    build /orders/{id}/cancellations
    send POST with body structure hardcoded in client
~~~

This approach creates multiple coupling points: path templates, allowed status sets, user permissions, and cancellation payload structure. If the server moves the endpoint or alters cancellation eligibility rules, many clients may have to update simultaneously.

Not all dependencies can or should be removed. Clients still must understand the business domain and data contracts. Hypermedia places specific options and addresses for the current interaction into the representation, reducing how much clients must infer on their own.

### 2.2. Server Returns Next Options Too

A control-rich representation might include:

~~~json
{
  "id": "ord-1042",
  "status": "CONFIRMED",
  "version": 7,
  "links": [
    {
      "rel": "self",
      "href": "/orders/ord-1042",
      "type": "application/vnd.example.order+json"
    }
  ],
  "actions": [
    {
      "rel": "https://api.example.test/rels/cancel-order",
      "href": "/orders/ord-1042/cancellations",
      "method": "POST",
      "contentType": "application/vnd.example.cancellation-request+json",
      "fields": [
        {
          "name": "reason",
          "type": "string",
          "required": true,
          "allowedValues": ["CUSTOMER_REQUEST", "OTHER"]
        },
        {
          "name": "expectedOrderVersion",
          "type": "integer",
          "required": true,
          "value": 7
        }
      ]
    }
  ]
}
~~~

A client understanding the `cancel-order` relation can locate the matching control and use `href`, `method`, and input descriptions to build the request. The concrete address comes from the server; the business meaning of the relation and control format come from the contract the client supports.

**The `links`, `actions`, and `fields` structure and `application/vnd.example.*+json` media types in this lesson are an illustrative design, not an existing JSON standard.** Server and client must agree on processing rules before use. Merely adding these field names to JSON does not automatically make any arbitrary client understand the API.

## 3. Two Kinds of State to Distinguish

### 3.1. Resource State

Resource state is business information managed by the server. For example, order `ord-1042` is `CONFIRMED`, with a shipping address, item list, and version `7`.

In our illustrative model, the lifecycle might be:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm
    DRAFT --> CANCELLED: cancel
    CONFIRMED --> SHIPPED: hand off to carrier
    CONFIRMED --> CANCELLED: cancel when eligible
    SHIPPED --> DELIVERED: delivered successfully
~~~

This is a business model for learning, not a mandatory lifecycle for every system. Payments, inventory, permissions, or deadlines can make transition rules more complex.

### 3.2. Application State

Application state describes the client's interaction progress: viewing a list, which order is selected, entering a cancellation reason, or viewing an outcome. Navigating from list to detail is an application-state transition even though the order itself has not changed.

| Interaction | How Application State Changes | Must Order State Change? |
|---|---|---|
| Follow link to list | Client is viewing order collection | No |
| Follow link to detail | Client is viewing a specific order | No |
| Select cancel control | Client prepares cancellation request | Not yet |
| Server executes cancellation | Client receives request outcome | Yes, per example contract |
| Re-read order | Client has new representation and options | Reading does not require mutating order state |

HATEOAS belongs to REST's uniform interface constraint. Roy Fielding emphasizes that clients start from an entry URI plus understood media types, then select next steps from options provided by the server. Hypermedia does not require representations to be HTML. [Roy Fielding's explanation of hypertext-driven APIs](https://roy.gbiv.com/untangled/2008/rest-apis-must-be-hypertext-driven).

### 3.3. Hypermedia Does Not Conflict with Stateless

The server does not need to store in memory that "this client just opened the cancel screen" to understand the next request. The cancellation request must still carry needed credentials and inputs. The server reads current business state and evaluates the request.

The client keeps its interaction context, while the server stores orders and business rules. Links and actions are part of the representation, requiring no conversational session pinned to a specific instance.

## 4. Elements That Make Hypermedia Meaningful

### 4.1. Link: From Current Context to Target

A link has a context, a relation, and a target. Example inside an order representation:

~~~json
{
  "rel": "self",
  "href": "/orders/ord-1042",
  "type": "application/vnd.example.order+json"
}
~~~

`href` identifies the target; `rel` describes the relationship to the context; `type` in this illustrative format hints at the target's media type. The actual response must still carry an accurate `Content-Type`.

RFC 8288 describes the Web Linking model and passing links via the `Link` header. Extension relations can use identifying URIs. A relation URI expresses relationship semantics; it is not identical to a target endpoint and does not require clients to automatically fetch a document at that URI. [RFC 8288, Sections 2 and 2.1.2](https://www.rfc-editor.org/rfc/rfc8288.html#section-2).

Example of a pagination link conveyed in a header:

~~~http
Link: </orders?cursor=eyJpZCI6MTA0Mn0>; rel="next"
~~~

Encountering a link does not force a client to follow it. It selects relations matching its goal, supported formats, and trust policy.

### 4.2. Relation: Meaning Is More Stable Than Location

Two links may both point to valid URIs yet carry different meanings. Clients need to know whether they are accessing the next page, the current resource, or a related business resource.

| Element | Example | What Does the Client Use It For? |
|---|---|---|
| Standard relation | `self`, `next`, `prev` | Understand relationship per corresponding definition |
| Illustrative business relation | `https://api.example.test/rels/cancel-order` | Identify option to submit cancellation request |
| Target address | `/orders/ord-1042/cancellations` | Send request to the location provided by server |
| Display label if any | `Cancel Order` | Render for users, never use as a stable processing key |

Changing the display label must not break the client's ability to recognize the operation. Conversely, keeping the relation while changing its meaning from "request cancellation" to "refund" is a dangerous contract break.

### 4.3. Action Controls: Needing More Than a URL

The address `/orders/ord-1042/cancellations` alone does not tell which method to use, what to send, or in what format. To guide data submission, the representation must describe those details or point to a contract the client understands.

Conventions of our illustrative format:

| Field | Rule in This Lesson |
|---|---|
| `links` | List of `GET` navigation options |
| `links[].rel` | Relation semantics; client searches by this value |
| `links[].href` | Target URI-reference, resolved against the representation's base URI |
| `actions` | Advertised controls for submitting business requests |
| `actions[].method` | HTTP method of the control |
| `actions[].contentType` | Media type of the request body |
| `fields[].name` and `type` | Input field name and type in JSON body |
| `fields[].required` | Field required by contract |
| `fields[].allowedValues` | Values permitted in the current control |
| `fields[].value` | Server-supplied value to fill into the example request |

Do not generalize the "link equals GET" rule from this table to every hypermedia format. Methods and payload submission rules depend on the active media type and relation semantics.

`expectedOrderVersion` is an illustrative business precondition, not a standard HTTP mechanism. The server must check it; a client editing that value cannot alter the real version of the order.

### 4.4. Media Types and Processing Contracts

`application/json` specifies JSON syntax, but does not define `actions` as a form or dictate which method follows `href`. Those rules must be documented by a media type, profile, or agreed representation contract.

You can use a standardized hypermedia format or design a custom one when justified and supportable. Either way, clarify:

- How clients locate and interpret relations.
- How URI-references resolve and how URI templates (if any) expand.
- How inputs are gathered, methods selected, and requests encoded.
- Behavior for unknown fields, relations, or controls.
- How errors, empty data, and asynchronous results are represented.

A `+json` suffix or custom media type name does not supply those rules automatically. Documentation and two-sided implementations together form a usable contract.

## 5. Complete Flow: Discovering, Viewing, and Cancelling an Order

### 5.1. Starting from the Entry URI

Suppose the client is configured with entry URI `https://api.example.test/api` and supports the example format:

~~~http
GET /api HTTP/1.1
Host: api.example.test
Accept: application/vnd.example.api+json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.api+json
Cache-Control: private, no-store

{
  "links": [
    {
      "rel": "https://api.example.test/rels/orders",
      "href": "/orders?limit=20",
      "type": "application/vnd.example.orders+json"
    }
  ]
}
~~~

The client finds the `orders` relation, resolves `href` to an absolute URI, and sends the request. It does not need prior knowledge of whether the collection lives at `/orders` or `/sales/orders`.

The entry URI, relation meanings, and media types remain prior knowledge. "Not assembling URIs" does not mean "knowing nothing before calling the API."

### 5.2. Following Links from Collection to Detail

~~~http
GET /orders?limit=20 HTTP/1.1
Accept: application/vnd.example.orders+json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.orders+json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "ord-1042",
      "status": "CONFIRMED",
      "links": [
        {
          "rel": "self",
          "href": "/orders/ord-1042",
          "type": "application/vnd.example.order+json"
        }
      ]
    }
  ],
  "links": [
    {
      "rel": "self",
      "href": "/orders?limit=20",
      "type": "application/vnd.example.orders+json"
    },
    {
      "rel": "next",
      "href": "/orders?cursor=eyJpZCI6MTA0Mn0&limit=20",
      "type": "application/vnd.example.orders+json"
    }
  ]
}
~~~

The client follows `next` without parsing cursor internals or computing the next page itself. Once an item is picked, it follows `self` in the item's context to read details. Collection context and item context must be clearly separated when looking up relations.

If no next page remains, the API may omit `next` per contract. Following pagination links does not automatically guarantee a consistent snapshot across reads; data may change between calls unless the API provides that guarantee.

### 5.3. Reading Details and Choosing a Control

The client receives the order representation with `actions` as in Section 2.2. For an authorized caller and eligible order, the `cancel-order` action appears. If the user chooses to cancel, the client builds the body from inputs and the supplied version:

~~~http
POST /orders/ord-1042/cancellations HTTP/1.1
Content-Type: application/vnd.example.cancellation-request+json
Accept: application/vnd.example.cancellation+json
Authorization: Bearer <access-token>

{
  "reason": "CUSTOMER_REQUEST",
  "expectedOrderVersion": 7
}
~~~

Method, target, and request content type come from the action. Desired response media type belongs to the contract the client supports for that relation. There is no universal rule that request `contentType` matches response media type.

### 5.4. Server Executes and Returns Result Resource

In this example, cancellation executes synchronously. On success, the server creates a resource recording the cancellation:

~~~http
HTTP/1.1 201 Created
Location: /orders/ord-1042/cancellations/can-31
Content-Type: application/vnd.example.cancellation+json
Cache-Control: private, no-store

{
  "id": "can-31",
  "status": "APPLIED",
  "reason": "CUSTOMER_REQUEST",
  "links": [
    {
      "rel": "self",
      "href": "/orders/ord-1042/cancellations/can-31",
      "type": "application/vnd.example.cancellation+json"
    },
    {
      "rel": "https://api.example.test/rels/order",
      "href": "/orders/ord-1042",
      "type": "application/vnd.example.order+json"
    }
  ]
}
~~~

`APPLIED` is a status defined by the example contract. Do not infer that every API creating a cancellation request cancels immediately: another system may only accept it for deferred processing with a matching status code and tracking resource.

The client follows the `order` relation to read the updated representation. If policy forbids cancelling again, the new representation no longer advertises `cancel-order`:

~~~json
{
  "id": "ord-1042",
  "status": "CANCELLED",
  "version": 8,
  "links": [
    {
      "rel": "self",
      "href": "/orders/ord-1042",
      "type": "application/vnd.example.order+json"
    }
  ],
  "actions": []
}
~~~

An empty actions list does not mean all interactions are over; the client can still read or navigate via recognized links.

### 5.5. Viewing the Full Journey

~~~mermaid
flowchart LR
    A[Entry URI] -->|orders relation, GET| B[Collection]
    B -->|item self, GET| C[Order Detail]
    C -->|cancel-order action, POST| D[Cancellation Result]
    D -->|order relation, GET| E[New Order Representation]
~~~

The diagram helps learners picture a journey. An actual client must inspect options in each response. If an action is absent or an error occurs, it takes the corresponding branch instead of blindly executing a pre-drawn chain.

## 6. Advertised Controls Are Not Execution Permits

### 6.1. Options Depend on State and Caller

| Resource State | Caller | May Advertise Cancel? |
|---|---|---|
| `CONFIRMED`, within cancel window | Order owner with cancel permission | Yes |
| `CONFIRMED` | Read-only user | No |
| `SHIPPED` | Order owner | No, if a separate return flow is required |
| `CANCELLED` | Order owner | No, if contract has no re-cancel operation |

The server should construct controls from business policies and permissions rather than merely comparing the `status` string. A `CONFIRMED` order might already be past its cancellation deadline or in an irreversible stage.

### 6.2. Re-Verify When Receiving the Request

Suppose the client reads the order at 10:00:00 and sees the cancel action. At 10:00:02, the warehouse hands the order to the carrier. At 10:00:03, the cancellation request arrives.

The server must re-evaluate permissions, version, and cancellation eligibility at execution time. Checking and updating must be coordinated via transactions or proper concurrency control, avoiding a gap between "checked" and "written."

The received action reflected options the server advertised in a prior context. It does not lock the resource, reserve a slot, or guarantee future requests will succeed.

### 6.3. Missing Links Are Not an Authorization Mechanism

Callers can craft URIs directly, reuse old responses, or modify requests. Endpoints still require authentication and resource-level authorization checks.

A server might also omit an option due to state, permissions, unimplemented features, or presentation policy. Clients should not assume a single cause unless the contract states it clearly.

If the product needs to explain why cancellation is unavailable, the API can add reason codes or supporting info. Weigh what may be disclosed to avoid leaking sensitive info through control lists.

## 7. Concurrent Updates, Errors, and Retries

### 7.1. The Example's Version Condition

`expectedOrderVersion: 7` instructs the server to cancel only if the order version still matches. If the actual version changed, the illustrative API may return a conflict error and a link to re-read:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/vnd.example.error+json
Cache-Control: private, no-store

{
  "code": "ORDER_VERSION_CONFLICT",
  "message": "The order has changed. Please reload before choosing an action.",
  "links": [
    {
      "rel": "https://api.example.test/rels/order",
      "href": "/orders/ord-1042",
      "type": "application/vnd.example.order+json"
    }
  ]
}
~~~

This is an illustrative error contract. After re-reading, the client evaluates the updated controls rather than silently bumping the version and retrying a side-effecting operation regardless of the user's current intent.

### 7.2. Distinguishing Business Preconditions from If-Match

HTTP provides `ETag` and `If-Match` for conditional requests; `If-Match` uses strong comparison. An unmet HTTP precondition can yield `412 Precondition Failed`; `409 Conflict` expresses conflict with the resource's current state. [RFC 9110 on If-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1), [codes 409 and 412](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10).

Identify the target resource accurately. If an ETag was read from `/orders/ord-1042` and a request is sent to `/orders/ord-1042/cancellations`, do not assume `If-Match` on the sub-URI checks the parent order's ETag. The contract must resolve conditions on the right resource; this lesson uses an explicit business version field.

### 7.3. Having an Action Does Not Make POST Idempotent

If a cancellation request times out, the client does not know whether the server executed it. Following the action and sending `POST` again does not automatically guarantee creating only one cancellation outcome.

The API must choose a handling strategy: contract-based idempotency keys, duplicate-prevention constraints, or outcome query and reconciliation endpoints. If using idempotency keys, specify subject scope, payload binding, retention duration, and concurrent-duplicate handling.

Hypermedia can offer options to query outcomes; preventing duplicate side effects must still be implemented by the server and backing systems.

## 8. How Clients Consume Hypermedia

### 8.1. Interaction Algorithm

~~~text
1. Call entry URI with supported media type.
2. Check status code and Content-Type.
3. Parse representation per known contract.
4. Find relation matching the user's goal.
5. Resolve href against the representation's base URI.
6. Verify target falls within the client's trust boundary.
7. For a understood action, collect inputs and build request per description.
8. Send request; handle success, error, and incomplete outcomes.
9. Use the new representation to decide the next step.
~~~

If the API uses redirects or mechanisms setting a distinct base URI, the client must handle them properly. Do not blindly concatenate paths onto the initial domain in all cases.

### 8.2. Searching by Relation Instead of Array Index

Java pseudocode:

~~~java
String cancelRel = "https://api.example.test/rels/cancel-order";

Optional<Action> cancellation = orderView.actions().stream()
    .filter(action -> cancelRel.equals(action.rel()))
    .findFirst();

if (cancellation.isEmpty()) {
    showCancellationUnavailable();
    return;
}

Action action = cancellation.get();
URI target = representationUri.resolve(action.href());

requireTrustedTarget(target);
requireSupportedAction(action);

// Body is built from fields, user inputs, and relation contract.
// Send only when permitted by user or application goal.
showCancellationForm(action, target);
~~~

`Action`, validation helpers, and UI helpers are application-defined components. A real client needs decoders, HTTP handlers, error policies, and matching data models; this is not a complete program.

Never use `actions().get(0)` to assume cancellation, never match by display label, and never inspect URI suffixes to guess business meaning.

### 8.3. Unknown Relations and Unsupported Actions

A newer server may add relations an older client does not understand. Under extensible contracts, the client ignores unknown options per agreed rules instead of failing the entire representation.

Ignoring optional fields differs from ignoring required fields safely. When encountering an unsupported media type, method, or control, the client must not guess and fire a side-effecting request.

Hypermedia does not turn a client into an agent that understands arbitrary new business domains. A client knowing "cancel order" does not automatically understand "split order." Dynamic forms can assist some UI extensions, yet still need semantics, validation, and product decisions.

## 9. Server-Side Organization with Java/Spring

Generating hypermedia can be viewed as a representation-building step over domain data and caller policy. Routing supplies public URIs; business policy decides which options to advertise.

~~~text
HTTP adapter
    -> Fetch data and caller context
    -> Build representation
         -> Attach navigation links
         -> Consult policy to attach actions
    -> Return Content-Type, headers, and body

On receiving cancellation request
    -> Authenticate and validate input
    -> Verify permissions, version, and status
    -> Execute with appropriate concurrency control
    -> Build outcome representation
~~~

Adapter pseudocode:

~~~java
OrderView toView(Order order, Viewer viewer) {
    List<Link> links = new ArrayList<>();
    links.add(link("self", publicUris.order(order.id())));

    List<Action> actions = new ArrayList<>();
    if (orderPolicy.mayCancel(viewer, order)) {
        actions.add(cancellationAction(
            publicUris.cancellations(order.id()),
            order.version()
        ));
    }

    return new OrderView(
        order.id(),
        order.status(),
        order.version(),
        links,
        actions
    );
}
~~~

This snippet highlights responsibilities without tying to a specific library API version. Types and helpers like `OrderView`, `publicUris`, and `cancellationAction` are application-defined. The action builder must populate relation, method, media type, and fields per contract.

Two rules to preserve:

- Use the same authoritative policy source for advertising and execution; the endpoint must still re-evaluate against current state.
- Build URIs from trusted public routing configuration. Avoid returning internal hostnames or trusting arbitrary forwarded headers supplied by callers.

Avoid letting link generation trigger an extra database query per action per item on large collections. Choose summary representations and offer detailed controls when reading individual resources, so long as the contract makes this clear.

## 10. Caching, Pagination, and Safety When Following Links

### 10.1. Caching Must Account for Controls

If a representation contains per-caller actions, misconfigured caching can serve one user's options or data to another. Examples use `Cache-Control: private, no-store` to focus on interaction flow, not to prescribe one policy for every API.

When caching is needed, design shared scope, cache keys, lifetimes, and revalidation around data and permission policies. Even without HTTP caching, a response can go stale immediately upon receipt; the server must always re-check on execution.

### 10.2. Following `next` Reduces Coupling to Pagination Schemes

Clients following `next` can keep working when the server changes cursor format or address construction, provided relations and contracts remain compatible. Clients should not edit cursors or assume `next` always exists.

The server must still cap page sizes, enforce access permissions, and define ordering stability. Hypermedia aids page discovery without replacing full pagination design.

### 10.3. Do Not Forward Credentials to Arbitrary Targets

A link could point outside the current origin. Clients need policies governing origins, schemes, redirects, and transmitted credentials. Never automatically attach internal access tokens to every URI found in a response.

For server-side clients, following unvalidated URIs can also reach unintended internal targets. Trust boundaries should match the integration task rather than trusting any address simply because it appeared in an `href` field.

## 11. Hypermedia and OpenAPI Complement Each Other

OpenAPI can document requests, responses, schemas, status codes, and representation shapes. Hypermedia returns concrete addresses and options for a specific interaction in the current context.

| Question | Appropriate Source of Answer |
|---|---|
| What does the version field mean? | Data contract and domain documentation |
| How does the client interpret `cancel-order`? | Relation definition and processing contract |
| For this order and current caller, is cancellation advertised? | Runtime representation |
| Which URI to send to this time? | `href` inside the received control |
| Did the sent request succeed? | Status code, headers, and result representation |

Endpoint documentation does not generate runtime controls. Responses with links do not replace semantic docs, schemas, or security requirements. Document both parts according to how clients actually use them.

## 12. Value and Limits in API Development

### 12.1. Achievable Value

- Server controls target locations; clients rarely build paths from internal structures.
- Options reflect context, reducing duplicated display rules across clients.
- Discovery and pagination flows adapt better to address changes.
- APIs surface next steps right alongside the data users are viewing.

Value materializes when clients genuinely use controls and contracts stay stable. If clients ignore links and keep hardcoding URIs, adding hypermedia mostly inflates payloads.

### 12.2. Things That Still Need Design

- Client understanding of domain, relations, and media types.
- Compatibility when schemas or semantics evolve.
- Authorization, transactions, idempotency, and error handling.
- Round-trip counts, embedded data, and payload sizes.
- Representation construction costs and observability.

Changing `/orders/ord-1042/cancellations` to another URI may scarcely affect relation-following clients. Changing `reason` from a string code to a complex required object, or altering the meaning of `cancel-order`, can still break the contract.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| Having a `url` field means HATEOAS | Needs semantics, processing rules, and clients using controls to proceed |
| Every link mutates data | Many links support read navigation; data submissions need matching contracts |
| A relation URI is an endpoint | Relation identifies meaning; `href` identifies the interaction's target |
| Clients need no documentation | Clients still must understand representations, relations, data, and domain |
| Having an action guarantees success | State and permissions can change; server must re-verify |
| Hiding links secures endpoints | Direct requests still require permission checks |
| Every action should execute automatically | Execute only understood options authorized by user/application intent |
| Hypermedia eliminates versioning | Schema and semantic compatibility still need management |
| HATEOAS requires server-side step sessions | Interaction context can live on clients; requests stay self-contained |
| Naming a field `_links` is enough | Field names do not define format rules or make clients follow links |

## 14. Practice Designing and Verifying Behavior

You can practice with a small order resource and a permission mock:

1. Define the representation contract, relations, and `links`/`actions` rules.
2. Create an entry URI leading to the collection and item links to details.
3. Build the cancel action based on caller, status, deadline, and version.
4. Write a client searching by relation, resolving URIs, and rendering the form.
5. Change the server URI layout in a test scenario; verify the client still follows returned addresses.
6. Simulate state changing after read; verify server rejects properly and client reloads.
7. Test a read-only user; verify the action is omitted and direct requests remain blocked.
8. Add a new relation; verify old clients handle it per agreed extensibility rules.

Verification cases should focus on contract behavior:

| Scenario | Observable Outcome |
|---|---|
| Authorized user, eligible order | Action has expected relation, method, href, and inputs |
| User lacking cancel permission | Cancel not advertised; direct requests remain controlled |
| Order transitioned to non-cancellable state | Old controls cause no invalid state transition |
| Unknown action present | Client does not auto-execute or guess payloads |
| URI changed, contract preserved | Client uses new target from representation |
| Request timeout | Apply reconciliation/retry with side-effect protection |
| Data changes during pagination | Behavior honors published guarantees |

## 15. Self-Assessment Questions

**1. Does following a link from list to detail transition application state even if the order did not change?**

Yes. The client changes its interaction context, while reading does not require changing the order's business state.

**2. Does knowing the `cancel-order` relation beforehand violate hypermedia?**

No. Clients must understand semantics and formats; what should be reduced is hardcoding concrete URIs and inferring all runtime options from duplicated rules.

**3. Is it always a design bug if the server sends a cancel action and then returns a conflict error when the client calls it?**

No. State can change between two requests. The API needs an error contract, recovery path, and condition checks against authoritative state.

**4. Can you send an order's ETag as `If-Match` to a cancellation sub-collection and assume it protects the parent order?**

No. You must identify the evaluated resource accurately; if conditions involve another resource, explicit contracts and concurrency controls are needed.

**5. If a client only reads data and ignores links, can we conclude the flow is hypermedia-driven?**

No. One must examine whether the client picks next steps from received controls or from hardcoded addresses and flows.

Every representation carries information and can also offer semantic choices for the next step. The server advertises options in the current context; the client understands and chooses; the server remains responsible for validating and executing business rules when requests arrive.
