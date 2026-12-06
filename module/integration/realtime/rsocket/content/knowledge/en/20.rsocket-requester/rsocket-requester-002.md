# Declaring setupRoute, setupData, and setupMetadata

In RSocket, a connection begins with a **SETUP** frame. This frame carries session initialization parameters, MIME types for data and metadata, as well as initial data or metadata if provided by the requester. Spring Framework lets you configure that content through three methods on **RSocketRequester.Builder**: **setupRoute**, **setupData**, and **setupMetadata**.

These three methods serve connection-level context. They are useful when the client needs to introduce the connection type, send initialization info, provide credentials, or select a handler to process connection events on the server side. They do not replace the route, data, and metadata of individual requests after the session has been established.

This lesson places these APIs in the context of realtime RSocket over TCP or WebSocket, with Java and Spring Messaging examples. The focus is on understanding precisely which information belongs in SETUP, how MIME types are encoded, and how the server receives data using **@ConnectMapping**.

## Learning Objectives

After this lesson, you can:

- Explain the role of the SETUP frame in the lifecycle of an RSocket connection.
- Distinguish between setupRoute, setupData, and setupMetadata.
- Configure the data MIME type and metadata MIME type for a connection.
- Use composite metadata when combining a route with multiple metadata entries.
- Send initialization info using RSocketRequester.Builder.
- Receive setup data, route, and metadata on the server using @ConnectMapping.
- Configure the corresponding metadata extractor and codecs.
- Distinguish connection-level metadata from per-request metadata.
- Protect credentials and manage the requester lifecycle.

## 1. The SETUP Frame and Connection Initialization Content

The requester establishes the transport first, then sends an RSocket SETUP frame so both sides agree on the session parameters. SETUP can declare:

- The data MIME type used to interpret the connection's data.
- The metadata MIME type used to interpret the connection's metadata.
- Optional setup data.
- Optional setup metadata, which may contain a route or other metadata entries.

Initialization flow:

~~~mermaid
sequenceDiagram
    participant C as RSocketRequester
    participant S as RSocket server
    participant H as @ConnectMapping
    C->>S: Open TCP or WebSocket transport
    C->>S: SETUP (MIME types, setup data, setup metadata)
    S->>H: Dispatch connection event and SETUP content
    H-->>S: Complete Mono<Void> processing
    S-->>C: Connection ready
    C->>S: REQUEST_RESPONSE / REQUEST_STREAM / ...
~~~

Both setup data and setup metadata are optional. If there is no connection-level data to send, the requester can omit them. There is no need to create an empty object just to fill the SETUP frame.

### 1.1. Connection-Scoped MIME Types

The data MIME type and metadata MIME type are declared in SETUP and apply to messages on that connection. This allows both sides to know how to decode data and metadata without renegotiating on every request.

Data and metadata MIME types are two independent configurations:

| Configuration | Used to Interpret |
|---|---|
| dataMimeType | Data in SETUP and request/response payloads |
| metadataMimeType | Metadata in SETUP and request/response payloads |

For data, Spring can infer the MIME type from registered decoders. For metadata, the default is composite metadata so it can carry multiple entries with their own MIME types. Typically, there is no need to change these two default values if the client and server use the same set of codecs.

## 2. Distinguishing the Three Methods

The three methods configure different parts of SETUP:

| Method | Content | Example |
|---|---|---|
| setupRoute(route, vars...) | Route in SETUP metadata | client.connect.{tenant} |
| setupData(data) | Initial data of the connection | Application name, client version |
| setupMetadata(value, mimeType) | An initial metadata entry | Bearer token, client context |

### 2.1. setupRoute: Route for the Connection Event

setupRoute adds a route to the metadata of the SETUP frame. On the server, this route can be used to select the matching @ConnectMapping. For example:

~~~java
.setupRoute("client.connect.{tenant}", tenantId)
~~~

This route describes the connection type or handling group at connection time. It does not become the default route for all subsequent requests. Each business request still needs its own route via requester.route(...).

### 2.2. setupData: Initial Data

setupData puts a value into the data section of SETUP:

~~~java
.setupData("client=dashboard;version=2.4")
~~~

Suitable information can be the application name, client version, or non-sensitive initialization configuration. The server receives this value in @ConnectMapping through the payload parameter.

Do not use setup data as a place to send business queries for individual operations. Data that changes per request must go into the payload of the corresponding request.

### 2.3. setupMetadata: Initial Metadata

setupMetadata adds a metadata entry to SETUP along with a MIME type:

~~~java
.setupMetadata(accessToken, BEARER_MIME_TYPE)
~~~

Metadata is suitable for connection-level information such as credentials, client capabilities, or context determined when opening a session. The value must have a compatible encoder on the client and a corresponding decoder/extractor on the server.

Do not send per-request trace context in setup metadata if each request has its own trace. Information that only has meaning for a single interaction should be sent as metadata on that request.

## 3. Configuring RSocketRequester.Builder

The following example opens a TCP connection and sends a route, data, and two metadata entries:

~~~java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeTypeUtils;
import org.springframework.util.MimeType;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;

public class DeviceConnectionFactory {

    private static final MimeType COMPOSITE_METADATA =
            MimeType.valueOf(
                    "message/x.rsocket.composite-metadata.v0");

    private static final MimeType CLIENT_CONTEXT_MIME_TYPE =
            MimeType.valueOf(
                    "message/vnd.acme.client-context.v1");

    public RSocketRequester connect(
            String host,
            int port,
            String tenantId,
            String accessToken,
            String clientContext) {

        return RSocketRequester.builder()
                .dataMimeType(MimeTypeUtils.TEXT_PLAIN)
                .metadataMimeType(COMPOSITE_METADATA)
                .setupRoute("client.connect.{tenant}", tenantId)
                .setupData("client=dashboard;version=2.4")
                .setupMetadata(
                        new BearerTokenMetadata(accessToken),
                        BearerTokenMetadata.BEARER_AUTHENTICATION_MIME_TYPE)
                .setupMetadata(
                        clientContext,
                        CLIENT_CONTEXT_MIME_TYPE)
                .tcp(host, port);
    }
}
~~~

The example uses strings for setup data and client context for clarity. If using BearerTokenMetadata, add a compatible Spring Security RSocket dependency and configure the authentication mechanism on the server.

Points to note:

1. dataMimeType is set to text/plain because the example sends a string.
2. metadataMimeType is composite metadata.
3. setupRoute adds a route for SETUP.
4. setupData adds initial data.
5. Two calls to setupMetadata add two independent entries.
6. tcp(host, port) creates a requester using TCP.

RSocketRequester can be created before the transport actually connects. The connection is established when the application starts sending requests; the requester reuses the shared connection for subsequent requests throughout its lifecycle.

### 3.1. Connecting via WebSocket

The same setup configuration can use WebSocket instead of TCP:

~~~java
RSocketRequester requester = RSocketRequester.builder()
        .setupRoute("client.connect.{tenant}", tenantId)
        .setupData("client=dashboard;version=2.4")
        .setupMetadata(accessToken, BEARER_MIME_TYPE)
        .websocket(URI.create(
                "https://api.example.com/rsocket"));
~~~

In current Spring Framework, the builder method is websocket(URI). An HTTP/HTTPS URI is used as the WebSocket endpoint address; HTTPS corresponds to transport-secured WebSocket.

The transport only determines how the connection is made. The meaning of setupRoute, setupData, and setupMetadata does not change between TCP and WebSocket.

## 4. setupRoute and @ConnectMapping on the Server

@ConnectMapping handles the SETUP frame when a connection starts. If a route pattern is declared, Spring can select the handler based on the route sent via setupRoute.

Example:

~~~java
@Controller
public class ConnectionController {

    private final ConnectionRegistry connectionRegistry;

    public ConnectionController(
            ConnectionRegistry connectionRegistry) {
        this.connectionRegistry = connectionRegistry;
    }

    @ConnectMapping("client.connect.{tenant}")
    public Mono<Void> onConnect(
            @DestinationVariable("tenant") String tenant,
            @Payload String setupData) {

        return connectionRegistry.register(
                tenant,
                setupData);
    }
}
~~~

When the client sends setupRoute("client.connect.{tenant}", tenantId), Spring dispatches the setup event to the handler with the matching route pattern. @DestinationVariable receives the tenant value extracted from the route, and @Payload receives the setup data.

The route is only routing data sent by the client. Do not treat the tenant in the route as proof that the client is authorized to access that tenant. The server must verify credentials and check permissions before registering or allocating resources for the connection.

### 4.1. Handler Without a Route Pattern

If no route pattern is declared, @ConnectMapping can receive all connections:

~~~java
@ConnectMapping
public Mono<Void> onAnyConnection(
        @Payload(required = false) String setupData) {

    return connectionRegistry.recordSetup(setupData);
}
~~~

A general handler can be used to record connections or apply common policies. If the application has multiple client types, route patterns help separate setup groups by purpose.

### 4.2. Return Rules for @ConnectMapping

@ConnectMapping is a connection-level handler, not an ordinary request-response endpoint:

- The method must return void or Mono<Void>.
- The method does not return a response payload.
- If setup processing emits an error, the new connection may be rejected.
- Setup processing must complete before requests on the connection begin.

Do not block @ConnectMapping waiting for another request sent over the newly established connection itself. If the server needs to proactively send requests to the client after connecting, start that work independently after the setup handler completes.

## 5. Receiving Setup Metadata

Metadata in SETUP can contain multiple entries. Spring uses RSocketStrategies and MetadataExtractor to decode metadata into named values, which handlers can then receive via @Header or @Headers.

Example of registering a custom metadata MIME type:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.util.MimeType;

@Configuration
public class RSocketMetadataConfiguration {

    static final MimeType CLIENT_CONTEXT_MIME_TYPE =
            MimeType.valueOf(
                    "message/vnd.acme.client-context.v1");

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
                .metadataExtractorRegistry(registry ->
                        registry.metadataToExtract(
                                CLIENT_CONTEXT_MIME_TYPE,
                                String.class,
                                "clientContext"))
                .build();
    }
}
~~~

Then @ConnectMapping can receive the decoded metadata:

~~~java
@ConnectMapping("client.connect.{tenant}")
public Mono<Void> onConnect(
        @DestinationVariable("tenant") String tenant,
        @Payload String setupData,
        @Header("clientContext") String clientContext) {

    return connectionRegistry.register(
            tenant,
            setupData,
            clientContext);
}
~~~

The name clientContext is the header name registered by the application in the metadata extractor. The MIME type and data type must match the value sent by the requester. If metadata is a complex object, register an appropriate encoder/decoder instead of assuming all Java types serialize automatically.

### 5.1. Built-in Route Metadata Support

Spring RSocket supports routing metadata message/x.rsocket.routing.v0 and composite metadata by default. The route from setupRoute can be used for @ConnectMapping dispatch.

For custom metadata MIME types, the application must register how to decode them. Metadata without a registered extractor may not appear as a header in the handler.

## 6. Composite Metadata and Configuration Order

By default, the metadata MIME type of RSocketRequester is:

~~~text
message/x.rsocket.composite-metadata.v0
~~~

Composite metadata allows a single metadata section to contain multiple entries, each with its own MIME type. For example:

| Entry | MIME type | Value |
|---|---|---|
| Routing | message/x.rsocket.routing.v0 | client.connect.tenant-42 |
| Authentication | message/x.rsocket.authentication.bearer.v0 | Bearer token |
| Client context | message/vnd.acme.client-context.v1 | dashboard;version=2.4 |

Composite metadata should be used when:

- Calling setupMetadata multiple times.
- Combining setupRoute with setupMetadata.
- Needing multiple independent metadata types in the same SETUP frame.

If you set the metadata MIME type to a single custom MIME type, Spring will assume the route (if present) is also encoded using that MIME type. When you need standard routing alongside other entries, keep composite metadata or configure a format both sides understand.

### 6.1. Avoiding Incompatible Format Mixing

The client and server must agree on:

- Whether the metadata section is composite metadata or not.
- The MIME type of each entry.
- The decoded data type.
- The codec used for encoding/decoding.
- The header name produced by the metadata extractor.

A client sending a string under a custom MIME type while the server expects a JSON object will result in decoding errors or metadata not being mapped as expected.

## 7. Codecs for Setup Data and Metadata

setupData is encoded according to the configured data MIME type. setupMetadata uses the MIME type passed in the call and the matching encoder. Therefore, builder declarations alone are not enough if the application sends custom data types.

Spring RSocket has RSocketStrategies to manage encoders, decoders, route matchers, and metadata extractors. Basic codecs support types such as String, byte array, and ByteBuffer. For DTOs or records, add the corresponding codecs, such as Jackson JSON or CBOR when supported by dependencies.

Example of String setup data without defining a separate DTO:

~~~java
.dataMimeType(MimeTypeUtils.TEXT_PLAIN)
.setupData("client=dashboard;version=2.4")
~~~

If using a record:

~~~java
public record ClientSetup(
        String clientName,
        String version,
        String locale) {
}
~~~

Register compatible encoders/decoders in RSocketStrategies on both the requester and the server, then use:

~~~java
.setupData(new ClientSetup(
        "dashboard",
        "2.4",
        "vi-VN"))
~~~

Do not manually serialize a DTO to JSON and then let Spring serialize the JSON string a second time unless intentional. Choose one clear data representation and MIME type.

## 8. Setup Metadata and Connection Security

Setup metadata is commonly used for connection-level security information, such as a bearer token. However, sending a token in SETUP does not automatically authenticate the client. The server needs to configure Spring Security RSocket or an equivalent authentication mechanism to verify credentials.

Example of sending bearer metadata:

~~~java
MimeType bearerMimeType =
        BearerTokenMetadata.BEARER_AUTHENTICATION_MIME_TYPE;

RSocketRequester requester = RSocketRequester.builder()
        .setupMetadata(
                new BearerTokenMetadata(accessToken),
                bearerMimeType)
        .tcp("localhost", 7000);
~~~

On the server:

- Verify the signature or look up the token according to the chosen mechanism.
- Check issuer, audience, expiration, and required claims.
- Create an authenticated Principal/Authentication.
- Use the Principal to authorize routes and tenants.
- Do not use self-declared tenant, role, or user ID in setup data as the source of authorization.

Do not log tokens. If connection tracing is needed, use an internal connection ID or a safe fingerprint instead of credentials.

### 8.1. Connection-Level Metadata Is Not Per-Request Metadata

Setup metadata is sent when the connection is established. If a token expires or is revoked while the connection remains open, sending a new token in a request does not automatically change the old setup metadata.

The system needs a policy for credential lifecycles:

- Limit the lifetime of the connection.
- Close and re-establish the connection when tokens need to be rotated.
- Or use per-request authentication mechanisms if required by the security model.

For data that changes with each operation, such as trace ID, correlation ID, or deadline, use per-request metadata:

~~~java
requester.route("orders.find")
        .metadata(correlationId, CORRELATION_ID_MIME_TYPE)
        .data(new OrderQuery(orderId))
        .retrieveMono(Order.class);
~~~

## 9. Setup Route Does Not Replace Request Route

A common design mistake is thinking setupRoute declares a default route for all messages. In reality:

| API | Timing | Purpose |
|---|---|---|
| setupRoute(...) | SETUP frame | Route the connection event to @ConnectMapping |
| route(...) | Each request | Route the request to @MessageMapping |

Example:

~~~java
RSocketRequester requester = RSocketRequester.builder()
        .setupRoute("client.connect.{tenant}", tenantId)
        .setupData("dashboard;version=2.4")
        .tcp("localhost", 7000);

Mono<DeviceStatus> status = requester
        .route("devices.status")
        .data(new DeviceQuery("sensor-17"))
        .retrieveMono(DeviceStatus.class);
~~~

client.connect.tenant-42 is used for processing when opening the connection. devices.status is the route of the request to fetch device status. The two routes have different lifecycles and purposes.

## 10. Requester Lifecycle and Changing Setup

Setup is sent only once when creating an RSocket session. Therefore, setup values cannot be changed by calling setupData or setupMetadata again on an already-created requester.

If the application needs to change connection-level context:

1. Create a new requester with new setup data/metadata.
2. Establish the new connection.
3. Route new requests to the new requester.
4. Close the old requester once no active interactions depend on it.

Do not create a new requester for every ordinary request. A single requester can serve many concurrent requests on the same connection. Only create a new connection when the endpoint, identity, or connection-level context actually changes.

## 11. Testing setupRoute, setupData, and setupMetadata

An integration test should verify data on both sides:

1. Start the RSocket server and register @ConnectMapping.
2. Create a requester with a setupRoute containing route variables.
3. Send setupData and one or more setupMetadata entries.
4. Verify that the handler receives the exact route variables and data.
5. Verify that the metadata extractor decodes entries according to their MIME types.
6. Send a business request using route(...) to prove setupRoute does not replace the request route.
7. Try an incorrect MIME type or codec to observe setup failures.
8. Try invalid credentials and verify the connection is rejected according to security policy.

Example of testing connection registration logic at the service level:

~~~java
StepVerifier.create(
        connectionRegistry.register(
                "tenant-42",
                "client=dashboard;version=2.4",
                "desktop"))
        .verifyComplete();
~~~

This is a unit test for the service called by @ConnectMapping. Integration tests still need a real RSocket requester to verify encoding, transport, the SETUP frame, and metadata extraction.

### 11.1. Scenarios to Test

| Scenario | Expected Result |
|---|---|
| Matching setupRoute present | @ConnectMapping with matching route is invoked |
| No setupRoute | General handler can process the connection |
| Setup data is String | Handler receives exact content |
| Multiple setupMetadata entries | Composite metadata decodes each entry |
| MIME type without decoder | Metadata fails to decode or setup fails per configuration |
| Invalid credentials | Security layer rejects the connection |
| Setup handler emits error | New connection is rejected |
| Request after setup uses another route | @MessageMapping matching the request route is invoked |

## 12. Common Mistakes

### Using setupRoute Instead of Request Route

setupRoute only attaches a route to SETUP. Each request still needs route(...) if the server routes by route metadata.

### Using setupData for Continuously Changing Business Data

Setup data has connection scope. Queries, commands, or payloads that vary per operation must be sent in the request.

### Calling setupMetadata Multiple Times Without Composite Metadata

Composite metadata is the appropriate format to carry multiple entries or combine a route with other metadata. Keep the default MIME type or compatible configuration on both sides.

### Setting a Single Custom MIME Type While Still Sending a Standard Route

When the metadata MIME type is not composite, the route (if any) is assumed to be encoded under that MIME type. This can prevent the server from reading standard routing metadata.

### Sending a DTO Without Registering a Codec

RSocketStrategies requires corresponding encoders/decoders. Check data MIME type, metadata MIME type, and codecs on both client and server.

### Trusting Tenant or Role in Setup Payload

Both setup route and data are sent by the client. They are inputs that must be validated, not proof of authentication or authorization.

### Keeping Setup Tokens Alive Too Long

Tokens in SETUP are tied to the session. Have expiration, revocation, and connection recreation policies aligned with the credential lifecycle.

### Making @ConnectMapping Wait for Requests on That Same Connection

SETUP must finish processing before requests can begin. The handler should only perform connection-level work and complete; launch subsequent communication independently.

## 13. Deployment Checklist

Before using setup APIs in production, confirm that:

1. setupRoute is only used for connection-level handling.
2. setupData contains appropriate initialization info, not per-request changing business queries.
3. setupMetadata has an explicit MIME type and compatible codec.
4. dataMimeType and metadataMimeType are agreed upon between both sides.
5. Composite metadata is used when there are multiple entries or setupRoute is combined with setupMetadata.
6. @ConnectMapping receives the exact route, payload, and decoded metadata.
7. The setup handler returns void or Mono<Void> and does not wait for requests on a connection whose setup is not yet complete.
8. Credentials are verified by the security layer.
9. Tenant context is authorized based on the Principal.
10. Tokens and secrets do not appear in logs.
11. Business requests still use their own route/data/metadata.
12. Integration tests cover the SETUP frame and metadata extraction.

## 14. Summary

setupRoute, setupData, and setupMetadata are three ways to configure the contents of the SETUP frame in RSocketRequester.Builder. setupRoute provides a route for the connection event; setupData carries initial data; setupMetadata adds metadata entries with their own MIME types. These values are connection-scoped and are received by the server through @ConnectMapping.

When combining a route with multiple metadata entries, use composite metadata to keep the routing format and individual entries independent. Configure codecs and MIME types consistently on both sides, verify credentials before trusting context, and use route(), data(), and metadata() for individual business requests. Designing a clear boundary between setup and request allows the RSocket connection to carry sufficient initialization context while keeping each interaction clean.

## References

- [Spring Framework Reference — RSocketRequester and Connection Setup](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocketRequester.Builder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.Builder.html)