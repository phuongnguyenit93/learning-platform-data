# Aligning Routes, Composite Metadata, and Data Formats Between Java and JavaScript

A Java/Spring application can communicate with a browser over RSocket without changing interaction models. What must be aligned is the wire contract: transport, route, data MIME type, metadata MIME type, encoding of each metadata entry, and payload schema. If Java and JavaScript follow the same conventions, both sides can exchange request-response, fire-and-forget, streams, and channels over a single WebSocket connection.

In the browser, RSocket typically runs over WebSocket because browsers cannot open raw TCP sockets. The Java server can still use RSocket Java and Spring Messaging; WebSocket is simply the transport carrying RSocket frames. This lesson builds a sample contract with the route `devices.status`, composite metadata, and JSON, then shows how to extend it for custom metadata or streaming data.

## Learning Objectives

After this lesson, learners can:

- Explain the role of WebSocket when a browser communicates with an RSocket server.
- Align routes between Spring `@MessageMapping` and a JavaScript client.
- Distinguish the MIME type of the entire metadata section from the MIME type of each entry inside composite metadata.
- Encode routes using `encodeRoute` and `encodeCompositeMetadata` in `rsocket-js`.
- Configure Java/Spring and JavaScript to share `application/json` for data.
- Select compatible serializers and binary encoders in the JavaScript client.
- Register decoders for custom metadata in Spring.
- Design a shared JSON schema, including dates/times, large integers, and optional fields.
- Test browser-to-Java connections and diagnose route, metadata, codec, and WebSocket issues.

## 1. What Does an Interoperability Contract Contain?

RSocket splits a message into two independent parts:

- **Data** contains business content, such as JSON describing the device to query.
- **Metadata** contains control or context information, such as route, authentication, tracing, and correlation ID.

These two parts can use different encodings. The MIME types of data and metadata are declared in the SETUP frame and apply to the connection. Each request's metadata can contain multiple independent entries if the connection uses composite metadata.

| Component | Value in example | Scope |
|---|---|---|
| Transport | WebSocket | Connection between browser and server |
| Endpoint | /rsocket | WebSocket path on the server |
| Data MIME type | application/json | Data of payloads on the connection |
| Metadata MIME type | message/x.rsocket.composite-metadata.v0 | How metadata is packaged on the connection |
| Routing entry MIME type | message/x.rsocket.routing.v0 | One entry inside composite metadata |
| Route | devices.status | Selects the Spring handler |
| Data schema | DeviceStatusQuery | Request JSON content |
| Response schema | DeviceStatus | Response JSON content |

You can view this contract as a two-layer agreement: route and metadata determine where the request is dispatched; data MIME type and schema determine how both sides interpret the content.

~~~mermaid
flowchart TD
    B[Browser application] --> JS[rsocket-js client]
    JS --> WS[WebSocket binary frames]
    WS --> SERVER[Spring Boot RSocket server]
    SERVER --> ROUTE[Composite metadata]
    ROUTE --> HANDLER[@MessageMapping devices.status]
    SERVER --> JSON[application/json data]
    JSON --> DTO[DeviceStatusQuery DTO]
    HANDLER --> RESPONSE[DeviceStatus JSON]
    RESPONSE --> B
~~~

Key point: `devices.status` is the route located in metadata. There is no need to repeat the route inside the JSON body unless that route also serves as a distinct business field.

## 2. The Browser Uses the WebSocket Transport

Java RSocket supports TCP and WebSocket. Browsers provide the WebSocket API but do not expose raw TCP sockets to JavaScript running on a web page. Thus, the architecture typically takes this shape:

- The browser opens `ws://` in development or `wss://` in production.
- WebSocket carries binary RSocket frames.
- The RSocket server handles SETUP, requests, responses, streams, and flow control as usual.

RSocket over WebSocket is the RSocket protocol framed directly over WebSocket. It is not STOMP over WebSocket, SockJS, or a custom JSON protocol.

### Configuring the Spring Boot WebSocket endpoint

With a WebFlux application using Reactor Netty, Spring Boot can attach RSocket to the Web Server:

~~~yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
~~~

In this configuration, the endpoint is served through the existing Web Server, for example `ws://localhost:8080/rsocket`. When using this embedded mode, do not declare `spring.rsocket.server.port`; WebSocket uses the application's HTTP port. Attaching RSocket to the Web Server requires Reactor Netty.

If you want to run a standalone RSocket WebSocket server, configure transport and port according to Spring Boot's embedded server model. Distinguish the two deployment modes to avoid connecting to the wrong port or wrong path.

### Notes when deploying for browsers

- Production should use `wss://` to protect data and metadata in transit.
- Reverse proxies must support HTTP Upgrade and keep WebSocket connections open long-term.
- The client path must match `mapping-path` on the server.
- The server or gateway should validate Origin against an allowed website list.
- The browser WebSocket API does not let applications arbitrarily attach HTTP headers to the handshake like a normal HTTP client. If using tokens, pass them in RSocket setup metadata or request metadata per security policy.
- Do not put access tokens in the query string of the WebSocket URL because URLs often appear in logs, proxies, and observability tools.
- The browser WebSocket API uses native WebSocket; the `ws` package is unnecessary. `ws` is typically used in Node.js environments.

## 3. Aligning Routes Between Java and JavaScript

In Spring, routes are declared with `@MessageMapping`. In JavaScript, routes are encoded as a metadata entry with MIME type `message/x.rsocket.routing.v0`.

Example choosing a single route:

~~~text
devices.status
~~~

Java-side handler:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

@Controller
public class DeviceStatusController {

    private final DeviceStatusService statusService;

    public DeviceStatusController(DeviceStatusService statusService) {
        this.statusService = statusService;
    }

    @MessageMapping("devices.status")
    public Mono<DeviceStatus> status(
            @Payload DeviceStatusQuery query) {

        return statusService.findStatus(query.deviceId());
    }
}
~~~

When a client sends a request to route `devices.status`, Spring finds the corresponding handler and decodes data into `DeviceStatusQuery`.

Route conventions should be agreed upon:

- Use lowercase and dots to separate functional groups, e.g., `devices.status`, `devices.events`, `devices.readings`.
- Do not use slashes on one side and dots on the other without an explicit mapping rule.
- Preserve exact letter casing; do not rely on a framework normalizing routes automatically.
- Use route versioning when breaking contract changes are needed, e.g., `devices.status.v2`.
- Put the route in metadata; put business data in the data payload.

Spring supports a class-level route prefix and a method-level sub-route. For example, `@MessageMapping("devices")` on a class and `@MessageMapping("status")` on a method produce the full route `devices.status`. When coordinating Java and JavaScript, document the full route in the API contract to avoid misunderstandings about prefix concatenation.

## 4. Composite Metadata: One Payload Containing Multiple Entries

Composite metadata is a metadata format that combines multiple entries—each with its own MIME type—into a single metadata payload. For example, a request can contain:

- Routing entry: `message/x.rsocket.routing.v0`.
- Authentication entry: authentication MIME type defined by RSocket.
- Tracing entry: tracing MIME type.
- Custom application metadata: custom MIME type.

The MIME type of the entire metadata payload is:

~~~text
message/x.rsocket.composite-metadata.v0
~~~

The MIME type of the route entry is:

~~~text
message/x.rsocket.routing.v0
~~~

These two values serve different roles. `metadataMimeType` in SETUP declares how the overall metadata is packaged. Each entry inside composite metadata has its own MIME type so the responder knows how to decode that entry.

~~~mermaid
flowchart TD
    P[Metadata payload] --> CM[Composite metadata]
    CM --> R[Routing entry]
    CM --> A[Authentication entry]
    CM --> T[Tracing entry]
    CM --> X[Custom application entry]
    R --> RT[message/x.rsocket.routing.v0]
    A --> AT[Authentication MIME]
    T --> TT[Tracing MIME]
    X --> XT[Custom MIME]
~~~

Spring `RSocketRequester` uses composite metadata by default. When calling `.route("devices.status")`, Spring automatically encodes the routing entry. JavaScript must explicitly encode the route entry and composite metadata.

Do not set `metadataMimeType` to `application/json` and then pass a composite metadata buffer into it. Doing so causes the server to interpret composite bytes as JSON metadata and likely report malformed metadata or fail to find the route.

## 5. Encoding Routes in JavaScript with rsocket-js

The example below uses the `rsocket-js` 0.x API to demonstrate `encodeRoute` and `encodeCompositeMetadata`. The npm packages of `rsocket-js` are published independently; lock the packages to the same compatible API line in the lockfile.

Install packages for the example:

~~~bash
npm install --save-exact rsocket-core@0.0.29-alpha.0 rsocket-websocket-client@0.0.29-alpha.0
~~~

Browser client example:

~~~javascript
import {
  RSocketClient,
  JsonSerializer,
  IdentitySerializer,
  BufferEncoders,
  APPLICATION_JSON,
  MESSAGE_RSOCKET_COMPOSITE_METADATA,
  MESSAGE_RSOCKET_ROUTING,
  encodeCompositeMetadata,
  encodeRoute,
} from "rsocket-core";

import RSocketWebsocketClient from "rsocket-websocket-client";

const client = new RSocketClient({
  serializers: {
    data: JsonSerializer,
    metadata: IdentitySerializer,
  },
  setup: {
    keepAlive: 60000,
    lifetime: 180000,
    dataMimeType: APPLICATION_JSON.string,
    metadataMimeType: MESSAGE_RSOCKET_COMPOSITE_METADATA.string,
  },
  transport: new RSocketWebsocketClient(
    {
      url: "wss://api.example.com/rsocket",
    },
    BufferEncoders
  ),
});

async function findDeviceStatus(deviceId) {
  const socket = await client.connect();

  const metadata = encodeCompositeMetadata([
    [
      MESSAGE_RSOCKET_ROUTING,
      encodeRoute("devices.status"),
    ],
  ]);

  return new Promise((resolve, reject) => {
    socket.requestResponse({
      data: {
        deviceId,
      },
      metadata,
    }).subscribe({
      onComplete: (response) => resolve(response.data),
      onError: (error) => reject(error),
    });
  });
}

findDeviceStatus("sensor-17")
  .then((status) => console.log("Device status:", status))
  .catch((error) => console.error("RSocket request failed:", error));
~~~

In the example:

- `dataMimeType` declares that data uses JSON.
- `metadataMimeType` declares that overall metadata is composite metadata.
- `JsonSerializer` converts JavaScript objects to JSON when sending and converts received JSON back into objects.
- `IdentitySerializer` preserves the already-encoded metadata buffer.
- `BufferEncoders` supplies the binary encoding required for composite metadata.
- `encodeRoute("devices.status")` produces routing metadata in the extension format.
- `encodeCompositeMetadata(...)` packs the routing entry into the metadata payload.
- `requestResponse(...)` sends both data and metadata in the same request.

In the browser, `RSocketWebsocketClient` uses the browser's built-in WebSocket. If running the example in Node.js, you must provide a WebSocket implementation suitable for Node according to the package instructions.

### Why does metadata use IdentitySerializer?

`encodeCompositeMetadata(...)` already produces bytes in the exact protocol format. If `JsonSerializer` is used for metadata, the serializer may turn the composite buffer into a JSON string or another representation, altering the bytes the server needs to decode.

Practical rules:

- Data is a business object: use `JsonSerializer` if the connection declares `application/json`.
- Pre-encoded composite metadata: use `IdentitySerializer`.
- The transport must use a binary encoder compatible with the encoded metadata.

Do not assemble routes manually by concatenating strings or writing byte lengths by hand when `encodeRoute` is available. That function handles the encoding rules of the routing extension.

### Note on rsocket-js versions

The WebSocket client documentation on rsocket.io states that legacy examples apply to the 0.x API. The TypeScript `1.0.0-alpha` branch is a rewrite with breaking package and API changes; 0.x documentation cannot be copied verbatim to the alpha branch.

The code in this lesson uses the 0.x API for illustration. Do not mix `rsocket-core`, transport, and composite metadata packages from different version lines. Before using in a production system, verify the release status, maintenance, security, and compatibility of the chosen npm versions; the `alpha` suffix indicates the API has not reached a 1.0 stability commitment.

## 6. Configuring Java/Spring with the Same JSON Contract

Spring Boot provides `RSocketRequester.Builder` and `RSocketStrategies`. With `spring-boot-starter-rsocket`, Boot auto-configures Jackson CBOR/JSON codecs when the corresponding dependencies are present. To make the contract with the browser explicit, the Java client should declare `application/json` explicitly.

Example Java client connecting to the same WebSocket endpoint:

~~~java
import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.util.MimeTypeUtils;

@Configuration
public class RSocketClientConfiguration {

    @Bean
    RSocketRequester browserCompatibleRequester(
            RSocketRequester.Builder builder) {

        return builder
                .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
                .metadataMimeType(MimeTypeUtils.parseMimeType(
                        "message/x.rsocket.composite-metadata.v0"))
                .webSocket(URI.create(
                        "wss://api.example.com/rsocket"));
    }
}
~~~

When calling:

~~~java
public Mono<DeviceStatus> findStatus(String deviceId) {
    return requester
            .route("devices.status")
            .data(new DeviceStatusQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
}
~~~

Spring automatically encodes the route into routing metadata and serializes the DTO with the encoder matching `application/json`. This is the exact same route and data contract used by the browser client in the previous section.

You do not always need to configure `RSocketStrategies` manually. If Boot has already registered JSON codecs, using the auto-configured builder is sufficient. If you build strategies manually, ensure both encoders and decoders for JSON exist on the client/server; declaring `dataMimeType` alone does not install codecs.

## 7. DTOs and JSON Schemas Must Match

Java-side DTO example:

~~~java
public record DeviceStatusQuery(
        String deviceId
) {}

public record DeviceStatus(
        String deviceId,
        String state,
        String observedAt
) {}
~~~

JSON request sent by the browser:

~~~json
{
  "deviceId": "sensor-17"
}
~~~

JSON response from Java:

~~~json
{
  "deviceId": "sensor-17",
  "state": "ONLINE",
  "observedAt": "2026-11-22T09:30:00Z"
}
~~~

JavaScript receives an object with the same field names:

~~~javascript
{
  deviceId: "sensor-17",
  state: "ONLINE",
  observedAt: "2026-11-22T09:30:00Z"
}
~~~

Several schema conventions should be agreed upon beforehand:

| Data type | Interoperability convention |
|---|---|
| Field names | Use the same camelCase or configure explicit mapping |
| Dates and times | ISO-8601 string with timezone, preferably UTC |
| Enums | Strings with stable values like `ONLINE`, `OFFLINE` |
| Booleans | Use only `true` or `false`, do not substitute strings |
| Large integers | Use decimal strings if values may exceed JavaScript's safe integer limit |
| Currency or exact decimals | Use decimal strings or an explicit decimal convention |
| Binary | Use Base64 in JSON or a binary payload with its own MIME type |
| Optional fields | Clearly specify the difference between missing fields and `null` |
| Versioning | Use route version or a `schemaVersion` field per the contract |

A Java `long` can hold values larger than JavaScript's safe integer limit (2^53 - 1). If Java sends large numbers as JSON numbers, JavaScript can round them and lose precision. For IDs, sequences, or counters that may exceed this limit, serialize them as strings.

Similarly, `BigDecimal` should not be casually converted into a JavaScript number if exact precision must be preserved. Use decimal strings or a numeric convention tested on both sides.

## 8. Data MIME Type and Metadata MIME Type Are Not Interchangeable

There are two connection-level MIME types:

- `dataMimeType`: format of the data payload, e.g., `application/json`.
- `metadataMimeType`: packaging format for metadata, e.g., `message/x.rsocket.composite-metadata.v0`.

Inside composite metadata, each entry has its own MIME type. For example, the route entry has MIME type `message/x.rsocket.routing.v0`; tracing metadata can use a tracing MIME type; application metadata can use a custom MIME type.

| Level | Example | Used for |
|---|---|---|
| Data MIME type | `application/json` | Decoding the body into a DTO |
| Metadata payload MIME type | `message/x.rsocket.composite-metadata.v0` | Decoding the composite metadata structure |
| Metadata entry MIME type | `message/x.rsocket.routing.v0` | Decoding the route |
| Custom metadata entry MIME type | `text/plain` or application MIME type | Decoding correlation ID, tenant hint, or other context |

Do not place the route inside `application/json` data just because data uses JSON. Also do not set composite metadata to `application/json`; these are two independent encodings.

## 9. Reading Custom Metadata in Spring

Spring `DefaultMetadataExtractor` supports routing metadata `message/x.rsocket.routing.v0` out of the box and extracts the route into the `route` header. For other metadata entries, the application needs to provide a decoder and register how to extract them.

For example, if the browser also sends a correlation ID as `text/plain`, Java can register a metadata extractor:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.codec.json.Jackson2JsonDecoder;
import org.springframework.http.codec.json.Jackson2JsonEncoder;
import org.springframework.messaging.rsocket.RSocketStrategies;
import org.springframework.util.MimeTypeUtils;

@Configuration
public class RSocketMetadataConfiguration {

    @Bean
    RSocketStrategies rSocketStrategies() {
        return RSocketStrategies.builder()
                .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
                .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
                .metadataExtractorRegistry(registry ->
                        registry.metadataToExtract(
                                MimeTypeUtils.TEXT_PLAIN,
                                String.class,
                                "clientContext"))
                .build();
    }
}
~~~

Then JavaScript can add the entry:

~~~javascript
import {
  TEXT_PLAIN,
  MESSAGE_RSOCKET_ROUTING,
  encodeCompositeMetadata,
  encodeRoute,
} from "rsocket-core";

const metadata = encodeCompositeMetadata([
  [
    MESSAGE_RSOCKET_ROUTING,
    encodeRoute("devices.status"),
  ],
  [
    TEXT_PLAIN,
    "web-dashboard",
  ],
]);
~~~

The Spring handler can receive the extracted metadata via a header:

~~~java
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;

@MessageMapping("devices.status")
public Mono<DeviceStatus> status(
        @Payload DeviceStatusQuery query,
        @Header("clientContext") String clientContext) {

    log.debug("Request source: {}", clientContext);
    return statusService.findStatus(query.deviceId());
}
~~~

`clientContext` is only an example of non-sensitive metadata. Do not use a client-declared value to enforce access permissions or tenant security boundaries. For custom metadata, agree on MIME type, encoding, and decoder on both sides; if no decoder is registered for an entry, Spring cannot automatically interpret its contents.

If using custom `RSocketStrategies` in a Spring Boot application, ensure those strategies still include the JSON encoders/decoders the application needs. You can extend Boot's existing configuration rather than replacing the entire codec registry with one missing JSON.

## 10. Authentication Metadata and Routing Metadata

Authentication can also be a separate entry inside composite metadata. For example, a bearer token uses the MIME type of the RSocket Authentication Metadata Extension. Route and token can coexist inside the request's composite metadata:

~~~javascript
import {
  MESSAGE_RSOCKET_ROUTING,
  MESSAGE_RSOCKET_AUTHENTICATION,
  encodeCompositeMetadata,
  encodeRoute,
  encodeBearerAuthMetadata,
} from "rsocket-core";

const metadata = encodeCompositeMetadata([
  [
    MESSAGE_RSOCKET_ROUTING,
    encodeRoute("devices.status"),
  ],
  [
    MESSAGE_RSOCKET_AUTHENTICATION,
    encodeBearerAuthMetadata(accessToken),
  ],
]);
~~~

Function names and constants must be imported from the exact selected version of `rsocket-js`. The server must configure Spring Security RSocket to understand the corresponding authentication metadata.

In the `rsocket-js` 0.x API used in the example, `MESSAGE_RSOCKET_AUTHENTICATION` is the MIME type of the authentication extension; `encodeBearerAuthMetadata` encodes the bearer scheme along with the token. On the Spring Security side, enable JWT authentication via the `.jwt(...)` DSL and supply a `ReactiveJwtDecoder`. Do not replace this entry with a plain token string under a custom MIME type if you want to use Spring Security's standard decoder.

Key principles:

- Do not put tokens inside JSON data if the server already supports authentication metadata.
- Do not log composite metadata containing credentials.
- The browser should send tokens in SETUP or request metadata according to the chosen security model; do not put tokens in the query string.
- Use `wss://` in production.
- Authentication and authorization must still be enforced on the server; routes are not a security mechanism.

If sharing one connection across multiple users, per-request credentials generally ensure each request is authenticated under the corresponding principal. If identity is bound at SETUP, manage connections per identity and do not share that connection across principals.

## 11. Streaming Interactions Still Use the Same Routes and Codecs

Request-stream and request-channel also use the same route and metadata encoding. The difference lies in the interaction lifecycle and the number of payloads.

Java handler returning a stream:

~~~java
@MessageMapping("devices.readings")
public Flux<DeviceReading> readings(
        @Payload DeviceReadingQuery query) {

    return readingService.stream(query.deviceId());
}
~~~

JavaScript initiating a request-stream:

~~~javascript
const metadata = encodeCompositeMetadata([
  [
    MESSAGE_RSOCKET_ROUTING,
    encodeRoute("devices.readings"),
  ],
]);

socket.requestStream({
  data: {
    deviceId: "sensor-17",
  },
  metadata,
}).subscribe({
  onSubscribe: (subscription) => {
    subscription.request(32);
  },
  onNext: (reading) => {
    console.log("Reading:", reading);
  },
  onError: (error) => {
    console.error("Stream failed:", error);
  },
  onComplete: () => {
    console.log("Stream completed");
  },
});
~~~

The number `32` is the initial demand in the example; the client can request additional items once it finishes processing a batch of data. This is RSocket/Reactive Streams backpressure. Do not request an infinite number of items if the application has no reason to and cannot keep up with the producer's rate.

For long-lived streams, handle cancellation when the UI component unmounts or the user leaves the screen. Do not keep unused subscriptions alive, because the server may continue producing data and holding resources.

## 12. Route Versioning and Schema Changes

Routes and JSON schemas are two contracts that can evolve independently. An incompatible change may require a new route version:

~~~text
devices.status.v1
devices.status.v2
~~~

When making backward-compatible schema changes, prefer:

- Adding optional fields rather than changing the type of existing fields.
- Preserving the meaning and names of existing fields.
- Providing explicit defaults when older clients omit new fields.
- Never renaming published enum values if clients might store/cache those values.
- Removing fields only after older clients have upgraded or after a sunset period.

For example, a new version of `DeviceStatusQuery` can add `includeMetrics` as an optional field. Older servers can ignore unknown fields if Jackson is configured accordingly; however, both sides must still agree on how unknown fields are handled. Do not rely on serializer defaults without testing.

## 13. Interoperability Testing Between Java and the Browser

An integration test should verify every layer of the contract rather than merely checking that the WebSocket opens successfully.

| Check | Browser client | Java/Spring server |
|---|---|---|
| Transport | Connects to exact `wss://host/rsocket` | Correct WebSocket mapping path |
| SETUP | Sends `application/json` | Accepts JSON data MIME type |
| Metadata payload | Sends composite metadata | Decodes composite metadata |
| Routing | Encodes `devices.status` | Matches `@MessageMapping("devices.status")` |
| Data | Sends JSON object matching schema | Decodes into `DeviceStatusQuery` |
| Response | Decodes JSON object | Encodes `DeviceStatus` |
| Custom metadata | Sends entry with custom MIME type | Registers metadata extractor/decoder |
| Authentication | Sends token in expected location | Authenticates and authorizes |
| Streaming | Requests demand and cancels | Respects backpressure and cancellation |
| Failure | Displays protocol/transport error | Logs route and failure reason |

Recommended test cases:

1. Browser calls request-response and receives the expected `DeviceStatus`.
2. Wrong route is rejected or fails to match a handler per policy.
3. Missing routing metadata is rejected.
4. Wrong `metadataMimeType` causes the client to receive a metadata error; verify logs on both sides.
5. Incompatible data MIME type prevents the JSON decoder from processing the payload.
6. JSON missing a required field triggers validation per the contract.
7. Custom metadata is extracted cleanly into the header.
8. Invalid or expired token is rejected.
9. Stream emits only the requested demand and stops when the client cancels.
10. WebSocket proxy preserves Upgrade, path, and long-lived connections.

You can use browser DevTools to inspect the WebSocket handshake, connection status, and binary frames. RSocket frame contents are binary; you cannot read routes or JSON directly as if viewing a plain HTTP request body. Use an RSocket frame logger or protocol testing tool to inspect them when needed.

## 14. Common Errors and Diagnostics

| Symptom | Common cause | How to fix |
|---|---|---|
| WebSocket 404 | Wrong mapping path | Match browser URL against `mapping-path` |
| WebSocket handshake rejected | Proxy does not support Upgrade or Origin is disallowed | Check gateway, Origin policy, and WebFlux server |
| Connection opens but SETUP rejected | Invalid MIME type or setup payload | Compare `dataMimeType` and `metadataMimeType` |
| Spring cannot find handler | Missing or improperly encoded route | Use `encodeRoute` and verify `@MessageMapping` name |
| `metadata is malformed` | Composite metadata was re-serialized or wrong MIME type | Use `IdentitySerializer` for composite metadata |
| Route matches but body fails to decode | Mismatched data serializer or data MIME type | Align on `application/json` and JSON codecs |
| Spring does not see custom metadata | Missing decoder/extractor registration | Configure `metadataExtractorRegistry` |
| Server reads raw JSON string instead of DTO | Incompatible decoder or content type | Check JSON decoder and data MIME type |
| JSON number corrupted in browser | Value exceeds JavaScript safe integer limit | Serialize large numbers as strings |
| Browser cannot connect over TCP | Browsers do not support raw TCP | Use the WebSocket transport |
| Stream consumes excessive memory | Excessive demand or uncancelled subscription | Adjust demand and subscription lifecycle |

## 15. Pre-Integration Contract Checklist

- [ ] Browser and server use compatible RSocket protocol versions.
- [ ] Browser uses the WebSocket endpoint and server supports the WebSocket transport.
- [ ] Path and `ws`/`wss` scheme match the environment.
- [ ] Both sides declare the same data MIME type.
- [ ] Both sides declare the same metadata payload MIME type.
- [ ] Java and JavaScript use the exact same route strings.
- [ ] Routes are encoded using the routing metadata extension.
- [ ] Composite metadata is preserved in binary form.
- [ ] JSON schemas have consistent field names, data types, and null rules.
- [ ] Large integers, decimals, and date/times have clear conventions.
- [ ] Custom metadata has a defined MIME type and matching decoder.
- [ ] Authentication metadata is protected and never logged.
- [ ] Streaming implements backpressure and cancellation.
- [ ] Integration tests run a browser client against the Java server.

## Conclusion

To enable Java/Spring and JavaScript in the browser to communicate over RSocket, align the WebSocket transport, routes, MIME types, and data schemas. Routes are placed in routing metadata `message/x.rsocket.routing.v0`; when multiple entries are needed, they are packed in composite metadata `message/x.rsocket.composite-metadata.v0`. Data can use `application/json`, with Jackson in Java and `JsonSerializer` in JavaScript. Spring automatically encodes routes via `RSocketRequester.route(...)`, while `rsocket-js` uses `encodeRoute(...)` and `encodeCompositeMetadata(...)`. When these conventions match, both platforms can exchange request-response and streaming interactions without sharing internal implementations.

## References

- [Spring Framework Reference – RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Boot Reference – RSocket](https://docs.spring.io/spring-boot/reference/messaging/rsocket.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket JavaScript Guide](https://rsocket.io/guides/rsocket-js/)
- [RSocket JavaScript WebSocket Client Guide](https://rsocket.io/guides/rsocket-js/client/rsocket-websocket-client/)
- [rsocket-js npm package – rsocket-core](https://www.npmjs.com/package/rsocket-core)
- [rsocket-js npm package – rsocket-websocket-client](https://www.npmjs.com/package/rsocket-websocket-client)
