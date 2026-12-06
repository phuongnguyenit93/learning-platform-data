# Routing Metadata and Route Names

In an RSocket application, a single connection can carry many independent interactions. The server needs to know which handler each request should be routed to, while the payload still contains the business data to process. RSocket solves message-level routing using routing metadata: the client sends a route name in metadata, and the server uses that name to locate the matching handler.

Routing metadata separates control information from business data. For example, when a client invokes route <code>orders.find</code>, the route indicates that the request should go to the order-lookup feature; the payload carries the order ID to look up. The two parts serve different purposes and are decoded differently.

## 1. Distinguishing Data, Metadata, and Route

An RSocket Payload can contain two independent parts:

| Component | Purpose | Examples |
| --- | --- | --- |
| Data | Business content of the message. | Order ID, user details, sensor readings. |
| Metadata | Information describing or controlling the message. | Route, tenant, authentication info, correlation ID, tracing context. |

Data is typically serialized into JSON, CBOR, Protobuf, or a format agreed upon by both sides. Metadata has its own MIME type so the receiver knows how to decode it. A message can have no data, no metadata, or both, depending on the interaction and application contract.

A route is a value inside routing metadata. It answers the question "which feature does this message invoke?" Data answers the question "what data does that feature need to process?" For example:

~~~text
RSocket request
  |
  +-- metadata
  |     |
  |     +-- routing: orders.find
  |     +-- tenant: tenant-42
  |     +-- tracing: trace context
  |
  +-- data
        |
        +-- { "orderId": "ORD-2026-018" }
~~~

A route name is not an IP address, TCP port, or HTTP URL. It is an application-layer identifier sent in the metadata of an RSocket interaction. Many different routes can be handled over the same transport connection.

## 2. How Routing Metadata Works

RSocket defines the MIME type for routing metadata as <code>message/x.rsocket.routing.v0</code>. The content of routing metadata is a sequence of tags. Each tag is UTF-8 encoded and prefixed with a length byte; because the length field occupies one byte, an individual tag is limited to at most 255 bytes after encoding.

At the application level, the tag is typically a route name such as <code>orders.find</code> or <code>inventory.stock.watch</code>. The server-side framework reads the routing metadata, extracts the route name, and matches it against registered handlers.

The processing flow can be visualized as follows:

~~~text
Client
  |
  |  route = "orders.find"
  |  data  = OrderQuery(orderId)
  v
RSocket Payload
  |
  +-- routing metadata
  |       "orders.find"
  |
  +-- data
          OrderQuery
  |
  v
RSocket Server
  |
  |  read routing metadata
  |  find handler matching route
  v
@MessageMapping("orders.find")
  |
  v
OrderService.find(...)
~~~

When metadata contains only a single metadata type, both sides can use the metadata MIME type agreed upon for the session. In applications that need to carry multiple metadata types at once, RSocket commonly uses Composite Metadata with MIME type <code>message/x.rsocket.composite-metadata.v0</code>. Composite Metadata wraps multiple entries, each with its own MIME type and content. This allows routing metadata to coexist with authentication, tracing, or other business metadata.

Routing metadata and Composite Metadata are two distinct concepts: routing metadata is the routing content; Composite Metadata is the outer wrapper format used to carry multiple metadata entries. Do not confuse the MIME type of Composite Metadata with the MIME type of the route entry inside it.

## 3. Naming Routes Clearly and Stably

A route name is part of the communication contract between client and server. When client and server are deployed or released independently, changing a route can prevent older clients from finding the handler. Therefore, route names need consistent conventions and should be managed like APIs.

A readable convention is to use segments by business domain, resource, and action:

| Route | Meaning |
| --- | --- |
| <code>orders.find</code> | Find an order. |
| <code>orders.create</code> | Create an order. |
| <code>orders.events.watch</code> | Watch order events. |
| <code>inventory.stock.get</code> | Read stock quantity. |
| <code>inventory.stock.watch</code> | Watch stock changes. |
| <code>users.profile.update</code> | Update user profile. |

A good route should:

- Express a business capability or resource, without depending on internal Java class names or method names.
- Follow a consistent naming convention, such as lowercase with dot-separated hierarchy.
- Be specific enough to prevent two handlers from unintentionally matching the same route.
- Remain stable across internal refactorings.
- Have a compatibility strategy when contract changes are needed, such as adding a versioned route or maintaining the old route during a transition period.

Do not put user IDs, order IDs, or values that change per request into the route. Those values belong in the payload or contextual metadata. For example, using <code>orders.find</code> as the route and passing <code>orderId</code> in data is easier to test, authorize, and aggregate metrics on than a route like <code>orders.find.ORD-2026-018</code>.

Route names should also never contain secrets, access tokens, or personal data. Routes frequently appear in logs, metrics, and traces; treat them as API identifiers observable by operational infrastructure.

## 4. Declaring Routes on the Server with Spring Boot

In Spring Boot RSocket, handlers can be declared with <code>@MessageMapping</code>. The annotation value is the route the server uses to map requests to the method.

~~~java
@Controller
public class OrderRSocketController {

    private final OrderService orderService;

    public OrderRSocketController(OrderService orderService) {
        this.orderService = orderService;
    }

    @MessageMapping("orders.find")
    public Mono<OrderView> find(OrderQuery query) {
        return orderService.find(query.orderId());
    }

    @MessageMapping("orders.events.watch")
    public Flux<OrderEvent> watch(OrderWatchRequest request) {
        return orderService.watch(request.orderId());
    }

    @MessageMapping("orders.create")
    public Mono<OrderView> create(CreateOrderCommand command) {
        return orderService.create(command);
    }
}
~~~

Here, the route is used to select the method; method parameters represent data decoded into the corresponding Java types. <code>Mono&lt;OrderView&gt;</code> represents a single or empty result, while <code>Flux&lt;OrderEvent&gt;</code> represents a stream of multiple events. The return type also participates in determining how the interaction is handled.

The route is part of the message mapping, not the bean name or method name. You can rename the Java method without changing the route if the external contract remains unchanged. Conversely, changing the string in <code>@MessageMapping</code> is a contract change that clients must know about.

Spring also supports route patterns and route variables via the framework's mapping mechanism. When using dynamic patterns, agree on conventions with clients and explicitly test for overlapping or ambiguous cases. For public APIs or routes shared across teams, static and explicit routes are usually easier to manage.

## 5. Calling Routes from the Client with RSocketRequester

<code>RSocketRequester</code> provides a high-level API for building requests. The <code>route(...)</code> method specifies the route name; <code>data(...)</code> attaches the business payload; the <code>retrieve...</code> method specifies the expected response type.

Example request-response call:

~~~java
Mono<OrderView> result = requester
    .route("orders.find")
    .data(new OrderQuery("ORD-2026-018"))
    .retrieveMono(OrderView.class);
~~~

The client sends route <code>orders.find</code> in routing metadata and sends <code>OrderQuery</code> in data. The server finds the <code>@MessageMapping("orders.find")</code> method, decodes data into <code>OrderQuery</code>, and returns <code>OrderView</code>.

Example request-stream subscription:

~~~java
Flux<OrderEvent> events = requester
    .route("orders.events.watch")
    .data(new OrderWatchRequest("ORD-2026-018"))
    .retrieveFlux(OrderEvent.class);

events.subscribe(
    event -> log.info("Order event: {}", event),
    error -> log.error("Unable to watch order", error)
);
~~~

Each element emitted by the server becomes a value in the <code>Flux</code>. The client can compose this stream with Reactor operators, apply timeouts, handle errors, or cancel the subscription when monitoring is no longer needed.

For fire-and-forget:

~~~java
Mono<Void> sent = requester
    .route("orders.audit.record")
    .data(new AuditRecord("ORD-2026-018", "VIEWED"))
    .send();
~~~

<code>send()</code> does not provide a business response from the handler. The Publisher completing indicates that the client-side send operation has completed per the API semantics; it is not proof that the server-side business logic has processed and persisted the data successfully. If confirmation of processing outcome is required, use request-response or a dedicated acknowledgment mechanism.

With request-channel, the client can send a data stream and receive a response stream:

~~~java
Flux<StockUpdate> updates = requester
    .route("inventory.stock.sync")
    .data(stockCommandFlux)
    .retrieveFlux(StockUpdate.class);
~~~

In this case, the route still identifies the handler for the channel interaction. The Publisher passed to <code>data(...)</code> is the client's input stream; <code>retrieveFlux(...)</code> represents the output stream returned by the server. Both directions have their own lifecycle and data demand.

## 6. Combining Routing Metadata with Other Metadata

A request may also need a tenant ID, authentication info, correlation ID, or tracing context. These values should not be stuffed into the route name or business data if their role is message context.

When using Spring RSocket, custom metadata can be attached with a MIME type agreed upon by both sides. The following example illustrates passing tenant metadata:

~~~java
MimeType tenantMimeType =
    MimeTypeUtils.parseMimeType("application/vnd.example.tenant");

Mono<OrderView> result = requester
    .route("orders.find")
    .metadata(new TenantMetadata("tenant-42"), tenantMimeType)
    .data(new OrderQuery("ORD-2026-018"))
    .retrieveMono(OrderView.class);
~~~

For multiple metadata entries to coexist, the session must use Composite Metadata as its metadata MIME type, and both sides must register or support the MIME types of each entry. Spring RSocket can perform encoding and decoding through metadata encoders/decoders configured in <code>RSocketStrategies</code>.

On the server side, metadata can be extracted with <code>@Header</code> if the framework has converted it into a corresponding header, or using the metadata extraction mechanism suited to your Spring version. Example handling concept:

~~~java
@MessageMapping("orders.find")
public Mono<OrderView> find(
        OrderQuery query,
        @Header("tenant") String tenantId) {
    return orderService.findForTenant(tenantId, query.orderId());
}
~~~

The specific header name depends on how <code>MetadataExtractor</code> is configured and which metadata key is mapped. Client and server must agree on names, MIME types, formats, and decoding rules; simply sending a metadata object without configuring a matching decoder will not automatically turn it into a Java header.

Composite Metadata is useful when multiple independent concerns share the same request:

| Metadata Entry | Role |
| --- | --- |
| Routing metadata | Select handler or route. |
| Authentication metadata | Carry credentials or token per agreed security mechanism. |
| Tenant metadata | Identify tenant to enforce data boundaries. |
| Tracing metadata | Propagate trace/span context across services. |
| Custom metadata | Carry additional business context when needed. |

Each entry should have its own MIME type and explicit contract. Do not use an arbitrary entry and leave the receiver guessing the format via string parsing.

## 7. Route Names and Interaction Models

The route specifies which capability is invoked; the interaction model defines how data is exchanged. The same route naming convention can be used across different interaction models, but the contract between client and server must agree on the response model.

| Interaction Model | Typical Client API | Typical Handler Signature | Example Route |
| --- | --- | --- | --- |
| Request-response | <code>retrieveMono(T.class)</code> | <code>Mono&lt;T&gt;</code> | <code>orders.find</code> |
| Fire-and-forget | <code>send()</code> | <code>Mono&lt;Void&gt;</code> or handler returning no business response | <code>orders.audit.record</code> |
| Request-stream | <code>retrieveFlux(T.class)</code> | <code>Flux&lt;T&gt;</code> | <code>orders.events.watch</code> |
| Request-channel | <code>data(Publisher).retrieveFlux(T.class)</code> | Accepts <code>Flux&lt;I&gt;</code> and returns <code>Flux&lt;O&gt;</code> | <code>inventory.stock.sync</code> |

Do not infer the interaction model solely from the route name. A route named <code>orders.events.watch</code> suggests a stream, but it is the client API call and handler signature that define how the exchange works. If the client calls <code>retrieveMono</code> while the handler returns a non-completing stream, the request may not yield the expected result.

## 8. Handling Invalid Routes and Routing Errors

A request may fail to find a handler for several reasons:

- The client sends a misspelled route name or uses an obsolete route.
- The server has not yet implemented the corresponding handler.
- The route pattern does not match the actual metadata value.
- Multiple mappings conflict or are ambiguous.
- Client and server do not agree on how routes are delimited or normalized.

When no matching handler exists, the server can terminate the interaction with an error. The client must handle errors asynchronously on the <code>Mono</code> or <code>Flux</code>; do not assume every error is a network error. Classify routing errors, authentication errors, business errors, and transport errors to decide whether to retry.

Useful practices:

1. Declare routes in constants or a shared contract class when client and server live in the same build ecosystem.
2. If the two sides release independently, publish a route catalog and contract versions.
3. Add contract tests verifying that critical routes have handlers and can be invoked by clients.
4. Log the route name on errors, but avoid logging sensitive data or full authentication metadata.
5. When changing a route, maintain the old route during a transition period if previous client versions are still active.

## 9. Security When Using Routing Metadata

A route name is client-supplied data. The server must never treat the fact that a client invoked a route as proof that the client is authorized to perform that operation. Routing and authorization are two separate steps.

For example, <code>orders.find</code> may be callable by multiple tenants, yet the server must still verify that the user is allowed to view the specific order and that the order belongs to the appropriate tenant. Never rely solely on a client-sent tenant ID in metadata to decide access rights; that value must be bound to an authenticated principal.

Principles to follow:

- Authenticate the connection or request according to the system's security mechanism.
- Check permissions per route and on the resources referenced by the payload.
- Verify tenant context against the authenticated principal.
- Restrict which routes each type of client is allowed to invoke.
- Do not include tokens, passwords, or personal data in route names.
- Do not log credentials or sensitive metadata in logs, traces, or metrics.
- Limit metadata and data sizes to reduce the risk of abnormal resource consumption.

Metadata is part of the message protocol; it is not inherently encrypted or protected simply because it sits outside data. If network transit protection is required, configure TLS and appropriate authentication mechanisms for the transport/session.

## 10. Testing Routing Metadata and Route Names

Verify both sides of the contract: the client emits the right route and the server maps to the right handler. With Spring, you can write integration tests that start an RSocket server over a test transport and use <code>RSocketRequester</code> to send requests to actual routes.

At the Reactor pipeline testing level, <code>StepVerifier</code> helps verify responses and errors:

~~~java
StepVerifier.create(
        requester.route("orders.find")
            .data(new OrderQuery("ORD-2026-018"))
            .retrieveMono(OrderView.class))
    .assertNext(order -> {
        assertEquals("ORD-2026-018", order.orderId());
    })
    .verifyComplete();
~~~

Test cases should include:

- Valid route returns the expected data type.
- Stream route emits multiple items and completes properly.
- Fire-and-forget route produces no business response.
- Non-existent route returns an error observable by the client.
- Tenant metadata is decoded and enforces data boundaries properly.
- Missing or malformed required metadata is rejected.
- Legacy clients calling old routes during compatibility windows continue to work if the system commits to supporting them.
- Sensitive routes reject principals lacking sufficient permissions.

If testing encoding directly at a low level, verify the MIME type, UTF-8 tags, and length limits according to the RSocket format. In most Spring applications, use the framework's routing and metadata APIs rather than assembling bytes manually.

## 11. Common Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Server cannot find handler | Client route and <code>@MessageMapping</code> do not match. | Compare exact route names and verify the mapping is registered. |
| Data decodes to wrong type | Client and server disagree on data MIME type or schema. | Align serializers, MIME types, and DTO versions. |
| Custom metadata does not appear on server | Composite Metadata, MIME type, or extractor/decoder not configured. | Check metadata MIME type and <code>RSocketStrategies</code>. |
| Dynamic route matches wrong handler | Overlapping patterns or unclear hierarchy conventions. | Clarify patterns and add boundary test cases. |
| Request rejected despite valid route | Authentication, tenant, or resource-permission failure. | Check principal and authorization policy separately from routing. |
| Logs and metrics have too many labels | Using dynamic IDs as routes or labels. | Use stable route names; put dynamic IDs into controlled logs or traces. |

## 12. Key Takeaways

- Routing metadata carries the route name so the server can locate the handler for a message.
- Data holds business content; metadata holds routing and contextual information.
- The routing metadata MIME type is <code>message/x.rsocket.routing.v0</code>; Composite Metadata can wrap routing together with other metadata entries.
- In Spring RSocket, <code>RSocketRequester.route(...)</code> sends the route from the client and <code>@MessageMapping(...)</code> declares the handler on the server.
- Route names are API contracts: keep them stable, follow conventions, and plan compatibility strategies when changing them.
- Routes do not replace authentication or authorization. The server must still verify the principal, tenant, and resource access permissions.
- Test valid routes, non-existent routes, custom metadata, all interaction models, and unauthorized access cases.
