# Uniform Interface and Its Four Component Constraints

An application with readable URIs that returns JSON and uses `GET`, `POST`, `PUT`, and `DELETE` is still not enough to conclude it has a uniform interface under REST. One must examine how parties identify resources, how changes are expressed, what enables understanding messages, and how next steps are discovered.

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson analyzes those four questions through a flow for viewing and cancelling an order. The decisions connect directly to data contracts, HTTP semantics, authorization, caching, and testing when implementing with Java/Spring or equivalent technologies.

After this lesson, you should be able to:

- Name the four component constraints accurately and distinguish their roles.
- Distinguish resources, identifiers, representations, and HTTP messages.
- Read a representation containing links and action controls to execute the next step.
- Point out why a valid CRUD API or one with OpenAPI does not automatically satisfy the uniform interface.

## 1. What Does Uniform Interface Standardize?

A uniform interface is a **shared interaction interface between components**. Clients do not need to know which Java class, database table, or internal function handles a request. Parties rely on a common set of rules to identify resources, transfer representations, interpret messages, and move to the next interaction step.

Fielding specifies four components of this constraint in [Section 5.1.5 of his REST dissertation](https://www-test.ics.uci.edu/~fielding/pubs/dissertation/rest_arch_style.htm#sec_5_1_5):

| Component | English Name | Identifying Question |
|---|---|---|
| Identification of resources | Identification of resources | Which resource is being interacted with? |
| Manipulation of resources through representations | Manipulation of resources through representations | How are state or intent conveyed? |
| Self-descriptive messages | Self-descriptive messages | What enables understanding and processing the message? |
| Hypermedia as the engine of application state | Hypermedia as the engine of application state | Where can one go or what can be done next? |

These four components are not four HTTP methods. `GET`, `POST`, `PUT`, and `DELETE` are methods in a protocol commonly used to implement REST interactions; they do not map one-to-one to the four rows of the table.

"Uniform" also does not mean every response must share identical JSON fields or every resource must support every method. An order, a book cover image, and a search result list can have different representations. What is shared lies in how parties interpret identifiers, methods, metadata, content types, and interaction controls.

A practical consequence is that a team can change how orders are stored from one table structure to another without forcing clients to change, provided external contract semantics are preserved. Conversely, renaming a table and renaming API fields along with it out of mapping convenience exposes coupling to internal implementation.

## 2. First Component: Identification of Resources

### 2.1. A Resource Is an Identified Conceptual Entity

In our example, the resource is **order `o_42`**, identified by the URI:

```text
https://shop.example/orders/o_42
```

That resource is not identical to:

- The current row in the `orders` table.
- A Java instance of class `Order`.
- The JSON string inside a response.
- The `getOrder` method name on the server.

Those are implementations or manifestations of the resource at a given moment. An order remains the same order when its status transitions from `PLACED` to `CANCELLED`.

| Illustrative URI | Identified Resource |
|---|---|
| `/orders` | Collection of orders within authorized access scope |
| `/orders/o_42` | A specific order |
| `/orders?status=PLACED` | Collection of orders filtered by the URI condition |
| `/orders/o_42/cancellations` | Collection of cancellation records attached to the order |
| `/cancellations/c_9` | A specific cancellation record |

A collection or a filtered result can also be a resource. There is no need to force every resource to be a single entity backed by its own dedicated table row.

### 2.2. Identifier Differs from Representation

Suppose the server supports JSON for software and HTML for humans. The same order URI can serve the appropriate representation according to the system's content negotiation capabilities. Changing representation does not necessarily create a different order.

Conversely, one resource may be accessible via multiple URIs due to aliases or historical reasons. The identification constraint does not mean "each resource may only ever have a single URL string." When multiple URIs exist, specify the canonical URI and their relationship so clients do not get confused.

When an order changes status, there is no need to change its URI to `/orders-cancelled/o_42`. If you want to separately identify a historical record or an immutable snapshot, that is a decision to model an additional resource, distinct from changing a URI merely because current data changed.

### 2.3. Clients Use URIs as Identifiers, Not to Reverse-Engineer Storage

Clients may need to store URIs for later access, but should not infer that suffix `o_42` is a numeric database key or that URIs for all operations can be constructed via string concatenation.

For example, the client should not compute the cancellation URI with a rule like:

```text
cancelUri = orderUri + "/cancellations"
```

The server may change how that operation is routed. In the hypermedia section, the client receives the operation target from a server-provided control.

Naming URIs with nouns often helps express resources clearly, yet naming conventions are not the whole identification constraint. Merely replacing `/getOrder` with `/orders` while keeping bad dependencies and wrong semantics does not solve architectural issues.

## 3. Second Component: Manipulation Through Representations

### 3.1. A Representation Is Data Used to Communicate About a Resource

The server returns a representation for the client to observe. The client sends a representation or contract-defined input payload to express desired state or a processing request. The server decides execution based on method semantics, permissions, and business rules.

The client does not receive a reference to a Java object on the server to invoke `order.cancel()` remotely. Nor should it send an SQL statement updating the `status` column as part of this example's public interface.

A representation can be JSON, HTML, an image, or another suitable format. There is no requirement that every resource must be JSON, or that representations match persistence entity shapes.

### 3.2. Business Rules of the Order Cancellation Flow

This example selects the following rules:

1. Buyers may read and request cancellation of their own orders after authentication.
2. An order in `PLACED` status not yet handed to a carrier can still be cancelled.
3. A successful cancellation creates a cancellation record and transitions the order to `CANCELLED` within the same consistency boundary.
4. Order cancellation here does not yet describe refunds or inventory restoration. One must not assume those tasks have completed.
5. Once an order is cancelled or no longer meets conditions, new cancellation requests are rejected per contract.

The URIs and media types below are purely illustrative. `application/vnd.example.order+json` and `application/vnd.example.cancellation+json` are names invented for this lesson, not a published hypermedia standard. The `+json` suffix indicates JSON syntax foundation; it does not define the meaning of business fields or links by itself.

### 3.3. A Request Creating a Cancellation Record

Suppose the client has received a control permitting cancellation and its target endpoint. The request is:

```http
POST /orders/o_42/cancellations HTTP/1.1
Host: shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/vnd.example.cancellation+json

{
  "reason": "CUSTOMER_REQUEST"
}
```

The server verifies identity, permissions on the order, reason, and current status before saving. Once the cancellation record is created and the order status transitioned, the response may be:

```http
HTTP/1.1 201 Created
Location: /cancellations/c_9
Content-Type: application/vnd.example.cancellation+json
Cache-Control: no-store

{
  "id": "c_9",
  "reason": "CUSTOMER_REQUEST",
  "links": [
    {
      "rel": "self",
      "href": "/cancellations/c_9"
    },
    {
      "rel": "https://shop.example/rels/order",
      "href": "/orders/o_42"
    }
  ]
}
```

The outbound body expresses the cancellation reason per contract; it specifies no table names, transactions, or service method names. The returned body represents the cancellation record, while `Location` points to the new resource's URI. The `links` convention is explained in the hypermedia section.

This is one modeling choice, not a mandatory rule that every business action must have a separate "action resource." For another problem, updating a representation with `PUT` or `PATCH` may fit better, provided the contract and operation semantics are clear.

### 3.4. Do Not Equate Methods with Database CRUD Operations

| Method | Interpretation When Designing an Interface |
|---|---|
| `GET` | Retrieve a representation; client requests no business state change |
| `POST` | Request the target resource to process the enclosed payload according to its semantics; may create a resource as shown |
| `PUT` | Request creating or replacing target resource state per its representation and contract |
| `DELETE` | Request removing the association between the target URI and its current functionality; makes no promise on internal physical deletion |

Methods carry standard semantics that parties must honor. Business rules decide whether a request is accepted, not allowing a server to turn `GET` into an order-cancellation operation. Method definitions can be cross-checked in [RFC 9110, Section 9.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3).

Manipulation through representations also does not mean the client must send back every field the server previously returned. An input DTO can contain only allowed inputs; identifiers, buyer, totals, or system timestamps can remain server-managed data.

## 4. Third Component: Self-Descriptive Messages

### 4.1. Understanding Messages via Recognized Data and Conventions

An HTTP message carries more than a body. Target, method or status, headers, and payload together tell the recipient the purpose and how to process it.

| Message Component | Information Understood in Example |
|---|---|
| Target URI | Which order's cancellation collection the request acts on |
| `POST` | Request to process payload that may cause state changes |
| `Authorization` | Authentication credentials per chosen mechanism |
| `Content-Type` | Content type followed by the outbound body |
| `Accept` | Which representation types the client wants to receive |
| `201 Created` | A new resource was created |
| `Location` | URI of the new resource |
| `Cache-Control: no-store` | Directive not to store the corresponding request/response per cache directive semantics |
| Body | Data and controls per recognized media type |

In the example response, `no-store` is a directive telling compliant caches not to store the response. It does not forbid storing the order in a database, does not encrypt content, and does not replace authorization.

A component authorized to inspect the HTTP message can tell whether this is a read or write operation, whether the result succeeded or failed, and what caching policy applies without knowing internal service classes. That does not mean every proxy can inspect encrypted payloads or understand the full business domain.

### 4.2. Self-Descriptive Does Not Mean No Prior Protocol Knowledge Is Needed

A client still needs general or prior knowledge of:

- How to handle HTTP, URIs, and authentication credentials.
- Supported media types and their processing models.
- Meanings of link relations or action relations used by the client.
- Necessary business vocabulary, such as what "cancel order" means.

`application/json` only tells how to parse JSON syntax. It does not explain that `status: 7` means "awaiting shipment" or "cancelled," nor does it specify that a field named `url` should be requested with `GET`.

Media types and relation contracts establish shared meaning for structures. A custom media type name holds no magic either: if it is undefined and no client understands it, merely changing `Content-Type` to `application/vnd.example.order+json` does not make the message more useful.

Self-descriptiveness must be understood within the communication conventions supported by the recipient. It is not a promise that a program knowing neither HTTP, nor media types, nor the business domain can learn everything from a single JSON document.

### 4.3. No Reliance on an Implicit Conversation

A cancellation request must identify the right order, include needed credentials, and provide reason data per contract. A "cancel the one just viewed" message without a target—working only because the server remembers a `lastViewedOrder` variable for the client—makes the request's meaning depend on hidden conversational history.

The server may still read stored resource state to verify whether an order is cancellable. Business state such as orders or cancellation records differs from using conversational context to guess which resource a request refers to.

This trait relates to REST's stateless constraint, though the two concepts should not be collapsed into one. This lesson examines whether messages carry clear meaning under a shared interface; designing conversational state is a separate constraint to consider alongside it.

### 4.4. Error Messages Must Also Follow a Contract

If the order was handed to shipping before the cancellation request was processed, the example returns `409 Conflict` with business error code `ORDER_NOT_CANCELLABLE`. If JSON is malformed, return `400`; if the cancellation reason is outside supported values, this contract chooses `422`.

Do not return `200 OK` and hide failure inside an `ok: false` field. Clients, observability tools, and intermediaries need to see truthful HTTP outcomes.

Error responses must declare their media type and error structure, such as an agreed structure containing `code`, `message`, and `requestId`. Never send stack traces or SQL statements and expect clients to infer business meaning from internal error details.

## 5. Fourth Component: Hypermedia as the Engine of Application State

### 5.1. From "Knowing URLs" to "Receiving Next Options"

Hypermedia combines data with controls that enable transitioning to a next interaction step: links to follow to other resources, forms, or action descriptors to construct new requests. HTML is a familiar example: users follow links or fill forms without building paths out of database IDs.

In [his article explaining REST's hypertext requirement](https://roy.gbiv.com/untangled/2008/rest-apis-must-be-hypertext-driven), Fielding emphasizes that clients are driven by controls within representations, grounded in understanding media types and relations. Thus, HATEOAS does not eliminate prior knowledge; it concentrates that knowledge into shared conventions instead of hardcoded service-specific URL schemes and flows in clients.

A client typically starts with a known entry URI along with supported media types and relations. It follows relevant controls to achieve its goal; it does not need every endpoint address and service-specific navigation map shipped upfront.

HATEOAS stands for **Hypermedia As The Engine Of Application State**. It is a component of the uniform interface in REST's definition, not an optional extra you can omit while still claiming full compliance with this constraint.

### 5.2. Sketching an Illustrative Media Type

So the example does not rely on implicit meanings of JSON fields, we define how to interpret the order media type as follows:

| Element | Meaning in Example Contract |
|---|---|
| Fields `id`, `status`, `totalAmount`, `currency` | Order data; amounts are integers in the specified currency unit, here Vietnamese dong |
| `links` | List of links that may be followed to read resources with `GET` |
| `links[].rel` | Relationship of the target resource to the current representation |
| `links[].href` | Target URI reference; relative URIs resolve against the request URI that retrieved this representation |
| `actions` | Operations advertised in the current representation |
| `actions[].rel` | Business meaning of the operation |
| `actions[].href` | Target to send the operation request to, not inferred from `rel` |
| `actions[].method` | HTTP method to use |
| `actions[].type` | `Content-Type` of the operation body |
| `actions[].responseType` | Media type the client may request via `Accept` |
| `actions[].fields` | Input fields, types, required flags, and allowed value sets |

`self` and `collection` are used with their standard relation meanings. The extension relation `https://shop.example/rels/cancel` denotes the order-cancellation intent. That relation string is a semantic identifier, not an endpoint URI for the client to invoke.

The cancellation record media type uses its record fields plus the same `links` convention above. The relation `https://shop.example/rels/order` leads back to the associated order. In this example, there is no rule inferring write methods from link names.

This is a minimal sketch for the lesson, not a complete hypermedia specification ready to drop straight into production. A real design must also specify extensibility, compatibility, validation, and handling unknown elements.

### 5.3. Representation While the Buyer May Still Cancel

The buyer followed a link to their order and sent:

```http
GET /orders/o_42 HTTP/1.1
Host: shop.example
Authorization: Bearer <access-token>
Accept: application/vnd.example.order+json
```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order+json
Cache-Control: no-store

{
  "id": "o_42",
  "status": "PLACED",
  "totalAmount": 250000,
  "currency": "VND",
  "links": [
    {
      "rel": "self",
      "href": "/orders/o_42"
    },
    {
      "rel": "collection",
      "href": "/orders"
    }
  ],
  "actions": [
    {
      "rel": "https://shop.example/rels/cancel",
      "href": "/orders/o_42/cancellations",
      "method": "POST",
      "type": "application/json",
      "responseType": "application/vnd.example.cancellation+json",
      "fields": [
        {
          "name": "reason",
          "type": "string",
          "required": true,
          "enum": ["CUSTOMER_REQUEST", "ORDERED_BY_MISTAKE"]
        }
      ]
    }
  ]
}
```

A client understanding the media type searches `actions` by a relation it recognizes. When the user chooses to cancel, it reads `href`, `method`, media types, and input requirements from the action to build the earlier request. It does not need to know beforehand that the path must end in `/cancellations`.

Having only `"cancelUrl": "/..."` would be insufficient if the client did not know which method, body, or semantics belong to that relation. Those details can come from the media type and relation processing model rather than necessarily repeating everything in the exact JSON shape shown here.

### 5.4. Representation After Cancellation

After the `201` response creating the cancellation record, the client follows the link with relation `https://shop.example/rels/order` to re-read the order. The same order URI now yields a new representation:

```json
{
  "id": "o_42",
  "status": "CANCELLED",
  "totalAmount": 250000,
  "currency": "VND",
  "links": [
    {
      "rel": "self",
      "href": "/orders/o_42"
    },
    {
      "rel": "collection",
      "href": "/orders"
    }
  ],
  "actions": []
}
```

The JSON above is the body of a `200` response with the same order media type and `no-store` policy as before. The cancel action is no longer advertised. The client does not add a cancel button on its own by constructing the old URI merely because it saw that action in an earlier state.

This does not require the server to ship the entire lifecycle diagram for every order in every response. It provides valid transitions in the current context so the client knows what options are represented.

### 5.5. Distinguishing Resource State from Application State

| Concept | Example |
|---|---|
| Resource state | Order `o_42` is `PLACED` or `CANCELLED` in the system |
| Client-side application state | Viewing the order, choosing a reason, sending the request, then viewing the result |
| Hypermedia controls | Link back to list, order cancellation form, link to result |

"Engine of application state" refers to controls driving the client's interaction flow. It does not mean every `status` value in a database is application state, or that the server must store which screen the client is currently on.

The server can store durable business state for the order. The client keeps its interaction context and sends complete requests per contract. Thus, hypermedia works alongside statelessness instead of requiring a hidden server session.

## 6. Seeing All Four Components in One Flow

```mermaid
sequenceDiagram
    actor Buyer as Buyer
    participant Client as Media-Type-Aware Client
    participant API as Order API
    Client->>API: GET order URI received from link
    API-->>Client: 200 + media type + data + links/actions
    Buyer->>Client: Choose cancel and reason
    Client->>API: POST to action href + JSON reason
    API->>API: Re-verify permissions and current conditions
    API->>API: Save cancellation record and order state consistently
    API-->>Client: 201 + Location + cancellation record representation
    Client->>API: GET href of link back to order
    API-->>Client: 200 + CANCELLED order + cancel action gone
```

| Observation in Flow | Component Demonstrated |
|---|---|
| Order and cancellation record have distinct identifying URIs | Identification of resources |
| Client receives order data, sends reason, and receives cancellation record data | Manipulation through representations |
| Method, status, media type, and cache directives carry clear semantics | Self-descriptive messages |
| Client picks operation and target from action, then follows result link | Hypermedia as the engine of application state |

One component does not replace the others. Having URIs does not mean bodies have clear semantics. Having the right `Content-Type` does not mean next-step controls are provided. Having a `links` array does not mean write requests use proper methods or enforce authorization.

### 6.1. Advertised Controls Are Not an Immutable Guarantee

Between the time the client reads the order and sends the cancellation request, staff may have handed the order to a carrier. An action that was valid earlier does not guarantee future success.

The server must re-verify permissions and business conditions at processing time. If conditions changed, for instance returning `409`, the client re-reads state to choose an appropriate next step. Hiding an action in the UI is not a mechanism to block forged requests.

If the system uses version conditions like ETag and `If-Match`, document how clients obtain, send, and handle version mismatches. Hypermedia does not automatically provide concurrency control or database atomicity.

### 6.2. Having an Action Does Not Make `POST` Automatically Idempotent

If the cancellation record was created but the response was lost, the client still faces an uncertain outcome. Following the same action with a second `POST` without a defined retry mechanism does not guarantee receiving the same outcome.

This example has not designed an idempotency key yet. When adding one, specify key scope, identical-payload detection, concurrent duplicate handling, retention window, and replay behavior. Do not assume "having hypermedia" means "any request can be resent arbitrarily."

## 7. Applying in Java/Spring and API Contracts

You do not have to start with a specific hypermedia library. First, establish the rules and responsibilities of each part of the system.

| Implementation Part | Responsibility to Maintain |
|---|---|
| Controller | Map HTTP method, URI, headers, and media types of the contract |
| Input DTO | Accept only allowed reasons or inputs, validate structure |
| Business service | Check subject, order status, and perform cancellation consistently |
| Representation builder | Populate response with data, links, and appropriate actions |
| Shared authorization & business policy | Keep criteria for advertising actions consistent with execution criteria |
| Error mapper | Return stable HTTP statuses and error bodies without leaking internal details |
| Repository and transaction | Ensure order and cancellation data never end up half-updated |

A representation builder might follow this idea; this is pseudocode, not runnable Spring code:

```text
buildOrderRepresentation(order, currentPrincipal):
    check permission to read order
    build order data and permitted read links
    if current policy permits subject to request cancellation:
        add action with cancel relation, target, method, and input description
    return representation per defined media type

executeCancellation(orderId, currentPrincipal, request):
    authenticate, validate input
    within a consistent processing boundary:
        re-read and re-check permissions and cancellation conditions
        create cancellation record, transition order status
    return persisted result per HTTP contract
```

The two checks are not redundant: the representation-building step advertises current options, whereas the execution step decides whether to accept a specific request. Both must rely on consistent policies; execution must also guard against concurrent changes in the window between them.

Do not expose persistence entities directly and treat every field, getter, or ORM relationship as a public contract. Representation links do not have to mirror database foreign-key structures either.

### 7.1. Caching Must Suit Subject-Dependent Representations

Two users reading the same URI may receive different action options due to different permissions. If a representation contains personal data or subject-dependent actions, never use a public cache keyed solely by URI that serves one user's result to another.

The example uses `Cache-Control: no-store` to prevent storing order responses. Another design may use an appropriate private cache policy, provided it proves how variants are separated and data is protected. Merely adding a token to requests does not fix cache misconfigurations.

### 7.2. OpenAPI and Hypermedia Solve Different Needs

OpenAPI helps describe the contract: data types, headers, statuses, security, and supported operations. Media type and relation documentation helps clients understand how to process representations and transition meanings.

Hypermedia provides controls during an ongoing interaction: for this order, this caller, and this current state, which options are advertised and where to send them. An endpoint list or workflow diagram in documentation does not replace those controls.

Conversely, sending actions without defining their structure, semantics, and processing model is also insufficient. A client does not automatically understand a new relation merely by reading the relation's URI string.

### 7.3. Weighing Real Benefits and Costs

Suppose the path accepting cancellation requests moves from an old route to a new route. A client following `href` can keep working if the media type contract and relation semantics stay intact. A client hardcoding the old path will need updates or backward-compatibility routing on the server.

However, hypermedia does not make every change compatible. Changing the meaning of cancellation, changing input fields, or dropping a relation the client depends on can still break applications. Clients need a strategy when expected actions are absent or unsupported elements appear.

Representations with controls can also be larger, require suitable client tooling, and sometimes require extra read round-trips. Teams must weigh these costs against system change and integration needs. Choosing a different API style for another need is valid; what matters in this lesson is accurately stating which constraints a design actually satisfies.

## 8. Verifying Uniform Interface Through Observable Behavior

The checks below help build tests for an API following the example contract. These are practical implementation guidelines, not a claim that passing a few tests proves full REST compliance.

| Verification Target | Scenario | Expected Result |
|---|---|---|
| Stable identifier | Read order before and after cancellation | Order URI still identifies the same order; state data changes |
| Representation decoupled from storage | Change internal storage structure while keeping contract | Client needs no knowledge of new table or entity names |
| Correct method semantics | Send `GET` to view an order | Does not create cancellation records or change order status |
| Clear message semantics | Create cancellation record successfully | `201`, includes `Location`, body, and media type per contract |
| Valid media types | Client sends unsupported content type | Appropriate HTTP error per contract, not guessed parsing |
| Conditional actions | Same buyer reads a cancellable order and a cancelled order | Only the eligible representation advertises the cancel action |
| No path-template coupling | Server supplies a different cancel `href` in test environment | Client uses received target instead of string-building from order ID |
| Server-side protection | Send request directly despite missing action or lacking permission | Does not bypass authorization and business checks |
| Stale controls | Cancellation eligibility changes after client read | Does not wrongly cancel; returns appropriate error for client refresh |
| Client comprehension scope | Representation adds an unknown relation per extension rules | Client follows defined policy without guessing meaning from names |

For client tests, change the action path while keeping the relation and operation semantics unchanged. This directly catches URL-pattern coupling. Tests that merely assert the `links` array is non-empty miss cases where the client still ignores it.

For server tests, send operation requests directly as an unauthorized principal. Hiding the cancel button in responses or UI does not prove the operation is protected.

## 9. Misconceptions That Lead to Poor Design

| Misconception | Correction |
|---|---|
| "Uniform interface means four CRUD verbs" | The four components cover identification, representations, self-descriptive messages, and hypermedia; HTTP methods are part of the interaction mechanism |
| "Having noun URIs is enough" | Inspect the full contract and how clients actually transition between steps |
| "The resource is the JSON" | JSON is a representation; a resource has conceptual identity and may have other representations |
| "Self-descriptive means no documentation or prior knowledge needed" | Clients still need to understand the protocol, media types, and relations; goal is reducing hardcoded private conventions |
| "`application/json` explains every field" | It defines JSON syntax, not business semantics or controls |
| "Having `links` means full HATEOAS" | Controls must carry understood semantics and be used by clients to drive interaction |
| "If no action is advertised, the endpoint needs no protection" | Server must always enforce permissions and conditions when processing requests |
| "If the server sends an action, the operation is guaranteed to succeed" | Permissions or state may change before the request arrives |
| "HATEOAS stores the whole session on the server" | Clients hold interaction context; servers store resource state and provide matching controls |
| "Choosing JSON and Spring gives a uniform interface automatically" | Frameworks support HTTP; contract design and client/server behavior determine compliance |

## 10. Practice Exercise

Suppose a course-enrollment API currently returns:

```json
{
  "id": "en_17",
  "status": "PENDING"
}
```

The client currently constructs `/enrollments/en_17/withdraw` itself to withdraw an enrollment and always shows the withdraw button.

Improve the design by answering:

1. Is the identified resource the enrollment or the course? Does its URI need to change when approved?
2. Which data does the withdrawal body need? Which data must the server decide?
3. Which methods, statuses, media types, and errors make the messages clearly meaningful?
4. From which control and under which relation should the client learn it has the option to withdraw?
5. When the withdrawal deadline passes, how should the representation and execution behavior change?
6. If the operation path changes while the relation stays the same, will the client keep working?

One direction is to keep the enrollment URI, add a withdraw control with a defined relation and clear input specification, and advertise it only when appropriate for the subject and current state. The client uses the received control; the server still re-verifies upon processing. One can model a separate withdrawal record or update the enrollment resource per chosen contract, so long as a naming choice is not treated as a substitute for analyzing all four constraints.
