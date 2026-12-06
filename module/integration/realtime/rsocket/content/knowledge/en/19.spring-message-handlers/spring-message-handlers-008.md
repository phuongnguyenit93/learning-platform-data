# Receiving SETUP and METADATA_PUSH with @ConnectMapping

In RSocket, a connection has its own lifecycle alongside business requests and streams. When a client opens a connection, it sends a SETUP frame so both sides agree on initial parameters, and may include data or metadata identifying the client. While the connection is active, either side can also send METADATA_PUSH to announce updated connection-wide metadata.

Spring Framework provides the <code>@ConnectMapping</code> annotation to receive both of these connection-level messages. A handler can register the newly connected client, inspect setup information, update tenant context, or receive metadata changes while the session is active. This is a connection-lifecycle handling mechanism, distinct from <code>@MessageMapping</code>, which handles request interactions on individual streams.

## 1. How Do SETUP and METADATA_PUSH Differ?

SETUP is the first frame a client sends when creating a new RSocket connection. This frame carries protocol setup information such as version, keepalive interval, lifetime, data MIME type, and metadata MIME type. The client can attach data, metadata, or both to provide initial information to the server.

METADATA_PUSH is a connection-level frame that can be sent after the connection has been established. It carries new metadata without being tied to a specific business request or stream. Either side can use it to announce updated context throughout the connection lifecycle.

| Characteristic | SETUP | METADATA_PUSH |
| --- | --- | --- |
| Timing | At the start of a connection | After the connection has been established |
| Purpose | Initialize the session and supply initial info | Update or announce connection-wide metadata |
| Data | Can include both data and metadata | Carries metadata only |
| Route | Can include a route in setup metadata | Can include a route in metadata push to select a handler |
| Frequency | Once per new connection | Can occur multiple times during the connection lifecycle |
| Scope | Entire connection | Entire connection |
| Response type | Not a business request-response | No business response |

An important point: SETUP is not a regular route request. It establishes the session before business requests begin. Likewise, METADATA_PUSH does not open a new stream and does not replace request-response.

## 2. Which Frames Does @ConnectMapping Handle?

<code>@ConnectMapping</code> maps a method to the initial SETUP frame and subsequent metadata push notifications. The method supports parameter types similar to <code>@MessageMapping</code>, except the data comes from SETUP or METADATA_PUSH.

The annotation can declare a route pattern:

- <code>@ConnectMapping("client.connect")</code> only receives connection setups or metadata pushes whose route matches <code>client.connect</code>.
- <code>@ConnectMapping("client.context")</code> receives metadata pushes with the route <code>client.context</code>.
- <code>@ConnectMapping</code> without a pattern matches all connection setups and metadata pushes.

The route is extracted from routing metadata. When using Composite Metadata, the route is an entry with MIME type <code>message/x.rsocket.routing.v0</code>; other metadata entries can carry tenant, client context, or tracing data.

A controller can declare separate handlers for SETUP and METADATA_PUSH:

~~~java
@Controller
public class ConnectionLifecycleController {

    private final ClientRegistry clientRegistry;

    public ConnectionLifecycleController(ClientRegistry clientRegistry) {
        this.clientRegistry = clientRegistry;
    }

    @ConnectMapping("client.connect")
    Mono<Void> onConnect(
            @Payload ClientSetup setup,
            @Header("tenant") TenantMetadata tenant,
            RSocketRequester requester) {

        return clientRegistry.register(
            setup.clientId(),
            tenant.tenantId(),
            requester
        );
    }

    @ConnectMapping("client.context")
    Mono<Void> onMetadataPush(
            @Header("client-context") ClientContext context) {

        return clientRegistry.updateContext(context);
    }
}
~~~

The example illustrates two different routes. The first handler reads the setup payload and tenant metadata; the second handler receives a metadata entry sent after the connection is active. The types <code>ClientSetup</code>, <code>TenantMetadata</code>, <code>ClientContext</code>, and <code>ClientRegistry</code> are application-defined domain types.

## 3. Sending SETUP Information from the Client

<code>RSocketRequester.Builder</code> allows customizing the SETUP frame before opening the connection:

| Method | Effect |
| --- | --- |
| <code>dataMimeType(MimeType)</code> | Selects the data MIME type for the connection |
| <code>metadataMimeType(MimeType)</code> | Selects the metadata MIME type for the connection |
| <code>setupData(Object)</code> | Places initial data into SETUP |
| <code>setupRoute(String, Object...)</code> | Places a route into SETUP metadata |
| <code>setupMetadata(Object, MimeType)</code> | Adds a metadata entry into SETUP |

Example of a client declaring a route and identifying data:

Assume <code>strategies</code> is an <code>RSocketStrategies</code> instance that has registered encoders/decoders for the application's data types as shown in the next section.

~~~java
MimeType tenantMimeType = TENANT_MIME;

RSocketRequester requester = RSocketRequester.builder()
    .rsocketStrategies(strategies)
    .setupRoute("client.connect")
    .setupData(new ClientSetup("client-17", "desktop"))
    .setupMetadata(
        new TenantMetadata("tenant-42"),
        tenantMimeType
    )
    .tcp("localhost", 7000);
~~~

This snippet creates an <code>RSocketRequester</code> over TCP. The builder can prepare the requester ahead of time; the connection is established when the requester begins performing an interaction. When the connection opens, the client sends SETUP with route <code>client.connect</code>, data <code>ClientSetup</code>, and tenant metadata. The server uses <code>@ConnectMapping("client.connect")</code> to receive that information.

For WebSocket, replace the <code>tcp</code> call with <code>webSocket(URI.create("ws://localhost:8080/rsocket"))</code> if the server exposes the corresponding endpoint. How SETUP is sent and how <code>@ConnectMapping</code> handles it do not change across transports.

Data and metadata in SETUP are optional. If sending Java objects instead of <code>String</code> or <code>byte[]</code>, client and server must configure compatible encoders/decoders through <code>RSocketStrategies</code>. The data MIME type and metadata MIME type chosen at the connection level apply to messages on that connection.

## 4. Decoding Metadata into Headers

<code>@Header</code> does not automatically decode every metadata entry. Spring uses <code>MetadataExtractor</code> to convert serialized metadata into name-value pairs accessible as headers in handler methods.

<code>DefaultMetadataExtractor</code> natively supports routing metadata and stores the route under the <code>route</code> key. For custom MIME types, the application needs an appropriate decoder and must register the entry to extract.

Example of registering tenant metadata:

~~~java
private static final MimeType TENANT_MIME =
    MimeTypeUtils.parseMimeType("application/vnd.example.tenant+json");
private static final MimeType CONTEXT_MIME =
    MimeTypeUtils.parseMimeType("application/vnd.example.client-context+json");

@Bean
RSocketStrategies rsocketStrategies() {
    return RSocketStrategies.builder()
        .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
        .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
        .metadataExtractorRegistry(registry -> {
            registry.metadataToExtract(
                TENANT_MIME,
                TenantMetadata.class,
                "tenant"
            );
            registry.metadataToExtract(
                CONTEXT_MIME,
                ClientContext.class,
                "client-context"
            );
        })
        .build();
}
~~~

The example uses Jackson JSON encoder/decoder and registers the metadata entry as the <code>tenant</code> header. The encoder/decoder classes must be on the classpath; the project must choose codecs matching the MIME types agreed upon between client and server. If metadata is sent as JSON, both sides must use the same schema and serialization rules.

After configuring the extractor, the handler can receive the value with <code>@Header("tenant")</code>. If the extractor has not registered the custom MIME type or lacks a corresponding decoder, the header may be missing or fail to decode. In that case, inspect the <code>RSocketStrategies</code> configuration, MIME types, and encoders/decoders on both sides.

## 5. Receiving SETUP with @ConnectMapping

SETUP typically contains information needed to identify the connection and initialize initial context. Common items include:

- Client ID or client type.
- Tenant or permitted data scope.
- Application contract version.
- Metadata for authentication or tracing according to an agreed mechanism.
- Initial configuration details such as locale or subscription groups.

For example, a handler can register the connection in a registry:

~~~java
@ConnectMapping("client.connect")
Mono<Void> onConnect(
        @Payload ClientSetup setup,
        @Header("tenant") TenantMetadata tenant,
        RSocketRequester requester) {

    if (setup == null || setup.clientId() == null
            || setup.clientId().isBlank() || tenant == null) {
        return Mono.error(
            new IllegalArgumentException("clientId is required")
        );
    }

    return clientRegistry.register(
        setup.clientId(),
        tenant.tenantId(),
        requester
    );
}
~~~

<code>RSocketRequester</code> is the requester tied to that connection. The server can retain this requester to proactively send requests back to the client later, such as asking the client to sync state or delivering notifications. Manage the requester according to the connection lifecycle and remove it when the connection closes.

If SETUP handling returns an error, the new connection can be rejected. This is a suitable place to check mandatory setup conditions, though the handler should not be used to perform all time-consuming startup work.

## 6. Receiving METADATA_PUSH After the Connection Is Active

Once the connection is established, the client can send updated metadata using <code>sendMetadata()</code>. This API performs a METADATA_PUSH and returns <code>Mono&lt;Void&gt;</code>.

Example of a client updating display locale and application state:

~~~java
MimeType contextMimeType = CONTEXT_MIME;

Mono<Void> updateContext = requester
    .route("client.context")
    .metadata(
        new ClientContext("vi-VN", "FOREGROUND"),
        contextMimeType
    )
    .sendMetadata();

updateContext.subscribe(
    ignored -> {},
    error -> log.error("Failed to send client context", error)
);
~~~

<code>route("client.context")</code> puts the route into metadata to select the handler. <code>metadata(...)</code> adds the context entry. <code>sendMetadata()</code> emits a METADATA_PUSH instead of a normal request-response.

On the server, the handler receives the metadata push:

~~~java
@ConnectMapping("client.context")
Mono<Void> onClientContext(
        @Header("client-context") ClientContext context) {

    return clientRegistry.updateContext(context);
}
~~~

<code>sendMetadata()</code> does not produce a business response from the server. Completion of <code>Mono&lt;Void&gt;</code> indicates that the metadata send operation finished per the client API; it does not confirm that the server successfully updated the context. If the client needs business confirmation, send a separate request-response or design an acknowledgement route.

METADATA_PUSH has connection-level scope. Do not use it to replace per-request metadata such as correlation ID or authorization for a specific operation. Per-request metadata should be attached to the request itself.

## 7. @ConnectMapping Does Not Return Data

A <code>@ConnectMapping</code> method is not a request-response handler and must not return a payload to the peer. The return type must be <code>void</code> or <code>Mono&lt;Void&gt;</code>.

~~~java
@ConnectMapping("client.connect")
Mono<Void> register(ClientSetup setup) {
    return clientRegistry.register(setup);
}
~~~

<code>Mono&lt;Void&gt;</code> allows performing asynchronous work before completing connection setup handling. When handling a new connection terminates with an error, the connection can be rejected. For a metadata push on an active connection, the handler still produces no response payload; errors should be logged and handled according to application policy.

Do not return <code>Mono&lt;ClientInfo&gt;</code>, <code>Flux&lt;Event&gt;</code>, or a business object from <code>@ConnectMapping</code>. If you need to send a response back to the client, use a dedicated <code>@MessageMapping</code> route with request-response.

## 8. Do Not Block the SETUP Handler with Reverse Requests to the Client

Inside <code>@ConnectMapping</code>, the server can receive an <code>RSocketRequester</code> to send reverse requests to the client. However, SETUP handling must complete before the connection becomes ready for regular requests. If the handler waits for a reverse request to complete before returning <code>Mono&lt;Void&gt;</code>, the two sides can deadlock waiting on each other or delay setup.

Separate reverse requests into an independent asynchronous task:

~~~java
@ConnectMapping("client.connect")
Mono<Void> onConnect(
        ClientSetup setup,
        RSocketRequester requester) {

    requester.route("client.initialize")
        .data(new InitializeClient("welcome"))
        .retrieveMono(Void.class)
        .subscribe(
            ignored -> {},
            error -> log.warn("Client initialization request failed", error)
        );

    return clientRegistry.register(setup);
}
~~~

This example illustrates launching a reverse request without waiting for it inside the SETUP processing flow. In a real system, manage the subscription, timeout, and errors of the independent task; avoid creating unmanaged or unmonitored background work.

If the client needs to send confirmation that initialization is done, design a separate route such as <code>client.initialize.ack</code> and handle it with <code>@MessageMapping</code>.

## 9. Using Metadata Push to Update Connection Context

Metadata push is useful for information scoped to the entire connection that can change while the session exists:

| Information | Use METADATA_PUSH? | Notes |
| --- | --- | --- |
| Client locale or timezone | Possible | When it applies broadly to subsequent interactions on the connection. |
| Foreground/background state | Possible | Useful for notification or data delivery policies. |
| Subscription preferences | Possible | Must synchronize with active streams under clear rules. |
| Tenant ID | With caution | Must verify tenant against authenticated identity; do not trust client-declared metadata. |
| New access token or credentials | Possible per security design | Must properly validate, rotate, and revoke permissions. |
| Correlation ID of a single request | Not recommended | Should be sent in that request's metadata. |
| Large business payload | Not suitable | Use a dedicated request or stream. |

Metadata push is only a notification. If the server updates internal context, decide whether in-flight requests use the old or new context. For long-lived streams, you can apply the new context to subsequent messages, cancel and resubscribe the stream, or require the client to open a new connection. Do not leave this behavior dependent on undefined race conditions.

## 10. Securing Connection Information

Both SETUP and METADATA_PUSH carry connection-scoped information, so handling must be tied to authentication and lifecycle management:

- Authenticate the client using a proper mechanism; do not treat self-declared client ID or tenant ID as proof of identity.
- Check access permissions before registering a connection or permitting routes.
- Do not write raw tokens, passwords, or credentials into logs.
- Bound metadata size and validate structure before storing.
- Bind metadata pushes to the connection's authenticated principal.
- When credentials expire or permissions are revoked, close or restrict the connection per policy.
- Do not allow metadata pushes to arbitrarily switch tenants or escalate privileges.

Metadata can be protected with TLS on the transport. However, transport encryption does not replace server-side identity verification and authorization checks.

## 11. Managing Requester and Connection Lifecycle

If the server stores <code>RSocketRequester</code> by client ID, the registry must remove entries when the connection closes. Otherwise, the application can retain dead requesters and keep sending data into inactive sessions.

A typical management pattern includes:

1. When SETUP is accepted, create an entry associated with the connection ID and requester.
2. Attach an <code>onClose()</code> handler to detect when the connection ends.
3. When METADATA_PUSH arrives, update the context of the corresponding connection.
4. When the connection closes, remove the entry, stop related streams, and release resources.
5. If the same client ID reconnects, use a connection ID or generation to prevent an old session's close callback from deleting the new entry.

The handler can receive <code>RSocketRequester</code> and pass it to a lifecycle-aware registry. Connection-close tracking should be integrated at the connection management or lifecycle layer appropriate for the Spring/RSocket version in use; do not assume every requester always exposes an underlying RSocket directly.

## 12. Testing SETUP and METADATA_PUSH

Test both frame types separately since they differ in timing, data, and impact.

| Test case | How to execute | Expected outcome |
| --- | --- | --- |
| SETUP with route | Client uses <code>setupRoute("client.connect")</code> | Handler <code>@ConnectMapping("client.connect")</code> is invoked. |
| SETUP with data | Client uses <code>setupData(...)</code> | <code>@Payload</code> receives the decoded object. |
| SETUP with custom metadata | Client uses <code>setupMetadata(...)</code> | Extractor decodes metadata and <code>@Header</code> receives the value. |
| SETUP missing required info | Omit client ID or tenant | Server rejects the connection per policy. |
| Valid METADATA_PUSH | Client calls <code>route(...).metadata(...).sendMetadata()</code> | Corresponding metadata push handler is invoked. |
| Multiple METADATA_PUSH calls | Send different contexts | Server updates in processing order per contract. |
| Unmatched metadata push route | Send a different route | Handler with a specific pattern is not called. |
| Wrong metadata MIME type | Use an unregistered MIME type | Server handles decode error or ignores metadata per config; does not accept as valid header. |
| Connection closed | Dispose requester or drop transport | Registry removes requester and runs cleanup. |

You can use integration tests with a real RSocket server and requester. When testing asynchronous handlers, use <code>StepVerifier</code> or a timeout-bounded wait mechanism to confirm task completion. Do not use arbitrary sleeps because they make tests flaky.

## 13. Common Pitfalls

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| <code>@ConnectMapping</code> is not called | Client has not sent SETUP, setup route mismatches, or handler is not registered. | Check actual connection, <code>setupRoute</code>, and controller discovery. |
| SETUP handler receives no payload | Client did not call <code>setupData</code> or codec is incompatible. | Check data MIME type and encoder/decoder. |
| <code>@Header</code> returns missing metadata | MIME type was not registered in <code>MetadataExtractor</code>. | Configure <code>RSocketStrategies</code> and corresponding decoder. |
| METADATA_PUSH does not reach desired handler | Client did not send route metadata or route pattern mismatches. | Check <code>.route(...).sendMetadata()</code> and route mapping. |
| Client assumes server already applied metadata | Mistaking <code>Mono&lt;Void&gt;</code> from <code>sendMetadata()</code> for business acknowledgement. | Use a separate request-response route if confirmation is needed. |
| Connection setup is delayed | Handler waits for a reverse request to the client to finish. | Decouple the reverse request from the SETUP flow. |
| Registry retains closed requesters | Missing lifecycle cleanup or stale callback deletes new session. | Attach generation/connection ID and perform conditional cleanup. |

## 14. Key Takeaways

- <code>@ConnectMapping</code> handles SETUP when a connection starts and METADATA_PUSH throughout the connection lifecycle.
- SETUP can carry data, metadata, and a setup route; METADATA_PUSH carries only connection-level metadata.
- <code>RSocketRequester.Builder</code> uses <code>setupRoute</code>, <code>setupData</code>, and <code>setupMetadata</code> to prepare SETUP.
- Clients use <code>route(...).metadata(...).sendMetadata()</code> to send METADATA_PUSH.
- <code>@ConnectMapping</code> supports route patterns; if no pattern is declared, the method can match all setups and metadata pushes.
- The method returns only <code>void</code> or <code>Mono&lt;Void&gt;</code>; do not return business payloads.
- <code>MetadataExtractor</code> and <code>RSocketStrategies</code> must register decoders for custom metadata before reading with <code>@Header</code>.
- An error while handling a new SETUP can cause the connection to be rejected; do not wait on reverse requests inside the SETUP flow.
- METADATA_PUSH has no business acknowledgement. Use a separate request-response when confirmation of an update is required.
- Manage requesters, metadata context, and cleanup along the connection lifecycle to prevent resource leaks.

## References

- [Spring Framework — RSocket Reference: RSocketRequester and @ConnectMapping](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Framework — ConnectMapping API](https://docs.spring.io/spring-framework/docs/6.1.6/javadoc-api/org/springframework/messaging/rsocket/annotation/ConnectMapping.html)
- [Spring Framework — RSocketRequester.RequestSpec API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RequestSpec.html)
- [Spring Framework — RSocketStrategies.Builder API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/messaging/rsocket/RSocketStrategies.Builder.html)
