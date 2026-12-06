# Sharing a Requester, Managing Connections, and When to Dispose

`RSocketRequester` is the Spring facade for sending multiple requests over an RSocket connection. For a single target server with the same connection configuration, an application typically creates one shared requester and injects it into multiple services. The requester supports concurrent calls; requests are multiplexed over the shared connection. Creating a new requester per operation increases connection count, SETUP overhead, and network resources.

The requester lifecycle must have a clear owner. A shared bean should not be arbitrarily disposed by a service when that service finishes its work. The application should keep the requester in the Spring container, stop request-emitting streams during shutdown, and call `dispose()` when the entire application or the component owning the connection shuts down.

## Learning Objectives

After this lesson, learners can:

- Explain why a single `RSocketRequester` can be shared across multiple services.
- Create a requester as a Spring bean and inject it via constructor.
- Distinguish builder, requester, request spec, and the underlying connection.
- Understand when connections are established and how requests share a connection.
- Manage multiple requesters by endpoint, configuration, or connection identity.
- Distinguish reconnect from session resumption.
- Choose the right time to call `dispose()` and check requester state.
- Design shutdown, testing, and connection lifecycle observability.

## 1. Why Share a Requester?

RSocket is a bidirectional multiplexed protocol. A single connection can carry many concurrent request streams. Each request has its own stream ID; independent streams travel together over one transport connection. Consequently, one requester can serve calls from multiple components in the application.

For example, a realtime application has `DeviceQueryService`, `DeviceEventPublisher`, and `DeviceStreamService`. All three call the same RSocket server. If each service creates its own requester, the application may open three connections to the same endpoint even though they share the same MIME types, setup metadata, and connection identity. A singleton requester lets those services share the connection and configuration.

| Organization | Behavior | Consequence |
|---|---|---|
| One shared requester for the same endpoint/configuration | Multiple concurrent requests over shared connection | Fewer connections, leverages RSocket multiplexing |
| Each service creates its own requester | Each requester manages its own connection | Increases handshakes, sockets, and keepalives |
| Each request creates a new requester | Connections are repeatedly created per operation | Wastes resources, easily creates short-lived connections |
| One requester per distinct endpoint or identity | Separates connections along configuration boundaries | Easier security and lifecycle control |

Spring documents that a requester created by `tcp(...)` or `webSocket(...)` can be used concurrently; requests share a single connection, and the connection can be re-established on subsequent requests after being lost. Sharing a requester is the natural usage of this API.

## 2. Distinguishing Builder, RSocketRequester, and Request Spec

The three objects have distinct roles:

| Object | Role | Where to Use |
|---|---|---|
| `RSocketRequester.Builder` | Configuration collector to create a requester | During bean initialization |
| `RSocketRequester` | Facade living alongside the client/connection | Inject and share across services |
| `RequestSpec` / `RetrieveSpec` | Describes a specific request: route, data, metadata, response type | Created fresh on every call |

Do not hold a `RequestSpec` as a shared object across multiple requests. Every call should start with `requester.route(...)`, add required data/metadata, and end with `retrieveMono`, `retrieveFlux`, or `send`.

`RSocketRequester.Builder` is a configuration object. Complete configuration and create the requester; do not use the builder itself as a client to send requests. If a requester is needed for another endpoint or configuration, create a separate bean/requester from the corresponding configuration.

## 3. Creating a Singleton Requester in Spring

By default, a bean declared with `@Bean` has singleton scope. You can create a requester for a service from the builder provided by Spring Boot:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.rsocket.RSocketRequester;

@Configuration
public class RSocketClientConfiguration {

    @Bean(destroyMethod = "dispose")
    RSocketRequester telemetryRequester(
            RSocketRequester.Builder builder) {

        return builder.tcp("rsocket.internal", 7000);
    }
}
~~~

This bean has two effects:

- Every component injecting `RSocketRequester` with the same qualifier receives the exact same instance.
- Spring calls `dispose()` when the bean is destroyed while closing the application context.

Calling `builder.tcp(...)` creates a requester/client using a shared connection. It does not necessarily open a socket right at that configuration line. According to Spring documentation, the connection is established transparently on the first request and reused for subsequent requests.

With WebSocket, creation is similar:

~~~java
@Bean(destroyMethod = "dispose")
RSocketRequester notificationRequester(
        RSocketRequester.Builder builder) {

    return builder.webSocket(
            URI.create("wss://realtime.example.com/rsocket"));
}
~~~

Use `wss://` when WebSocket is protected by TLS. Endpoints, credentials, and TLS settings should come from environment configuration rather than being hardcoded in source code.

## 4. Injecting the Same Requester into Multiple Services

Use constructor injection so services receive the configured requester:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Mono;

@Service
public class DeviceQueryService {

    private final RSocketRequester requester;

    public DeviceQueryService(
            @Qualifier("telemetryRequester")
            RSocketRequester requester) {
        this.requester = requester;
    }

    public Mono<DeviceStatus> findStatus(String deviceId) {
        return requester
                .route("devices.status")
                .data(new DeviceStatusQuery(deviceId))
                .retrieveMono(DeviceStatus.class);
    }
}
~~~

Another service can use that exact same requester:

~~~java
@Service
public class DeviceEventPublisher {

    private final RSocketRequester requester;

    public DeviceEventPublisher(
            @Qualifier("telemetryRequester")
            RSocketRequester requester) {
        this.requester = requester;
    }

    public Mono<Void> publish(DeviceEvent event) {
        return requester
                .route("devices.events")
                .data(event)
                .send();
    }
}
~~~

Neither service needs to know the other is using the connection. They simply build independent request specs from the injected requester. Do not store the previous request's route/data in a shared mutable variable.

### Do Not Create a Requester Inside Every Method

The following pattern creates a new requester on every call and is generally a poor design:

~~~java
public Mono<DeviceStatus> findStatus(String deviceId) {
    RSocketRequester requester =
            RSocketRequester.builder().tcp("rsocket.internal", 7000);

    return requester.route("devices.status")
            .data(new DeviceStatusQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
}
~~~

The newly created requester has no clear lifecycle owner. If the method is called frequently, the application will spawn many clients/connections and struggle to close them at the right time. Create the requester in Spring configuration and inject it into services.

## 5. Multiple Concurrent Requests on One Connection

A shared requester can serve concurrent calls. Each request has its own route and payload; RSocket multiplexes them on the connection.

~~~java
public Mono<Tuple2<DeviceStatus, DeviceStatus>> compareDevices(
        String firstId, String secondId) {

    Mono<DeviceStatus> first = requester.route("devices.status")
            .data(new DeviceStatusQuery(firstId))
            .retrieveMono(DeviceStatus.class);

    Mono<DeviceStatus> second = requester.route("devices.status")
            .data(new DeviceStatusQuery(secondId))
            .retrieveMono(DeviceStatus.class);

    return Mono.zip(first, second);
}
~~~

`Mono.zip` subscribes to both publishers and waits for both results. Both requests can run concurrently on the same requester. There is no need to open two TCP connections just to perform two independent queries.

For streams, each call to `retrieveFlux(...)` creates a separate interaction. Stream demand and cancellation are handled per that interaction's semantics. Sharing a requester does not mean subscribers share one `Flux` or share data with one another; create a publisher per request.

### Sharing a Requester Does Not Mean Sharing Request State

Each call should declare its own:

- Route and route variables.
- Data payload.
- Per-request metadata such as correlation ID or authentication info per design.
- Expected response type.
- Timeout, retry, and error-handling policies for that business operation.

Do not keep a request spec object and mutate its route or data before each subscription. That can cause calls to race with one another and leak data across requests.

## 6. When Are Multiple Requesters Needed?

Sharing a requester works when calls target the same endpoint and connection configuration. Create separate requesters when a genuine boundary differs:

| Difference | Appropriate Organization |
|---|---|
| Different target servers | One requester per endpoint or endpoint group |
| TCP and WebSocket to different services | Separate requesters per transport |
| Different MIME types or codecs | Separate requesters with corresponding `RSocketStrategies` |
| Different TLS/client certificates | Separate requesters per security configuration |
| Identity authenticated in SETUP | Separate requester/connection per identity |
| Tenants with distinct connection-level context | Separate connections by tenant, with bounded count |
| Only route or payload differs | Share requester, create new request spec |

Do not create a requester per user if user information only needs to be passed at request scope. Per-request metadata can be used when the security protocol and server allow it. However, if identity is established in `SETUP`—via client certificate or setup metadata—the connection carries that identity; do not share a connection across different principals.

A per-tenant requester pool can be useful in some systems, but it must cap connection counts, enforce an idle eviction policy, and close requesters when a tenant becomes inactive. Avoid maintaining an unbounded map of requesters by tenant or user.

## 7. SETUP Metadata and Request Metadata Have Different Scopes

Information in the `SETUP` frame is used when initializing the connection. Data MIME type and metadata MIME type are chosen at connection level; setup data/metadata also belong to this scope. They are not the right place for changing user tokens or correlation IDs per call.

Per-request metadata is declared when building the request spec:

~~~java
public Mono<DeviceStatus> findStatus(
        String deviceId, String correlationId) {

    return requester.route("devices.status")
            .metadata(correlationId, CORRELATION_ID_MIME_TYPE)
            .data(new DeviceStatusQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
}
~~~

`CORRELATION_ID_MIME_TYPE` is an application-defined metadata MIME type that both sides must agree on. This example only illustrates per-request metadata; do not use a correlation ID as a credential.

With composite metadata, each entry has its own MIME type. Identity, tenant, or authorization data must be authenticated and verified on the server. Do not trust metadata merely because it arrived over an RSocket connection.

## 8. When Is a Connection Created and Reused?

When creating a requester via `RSocketRequester.Builder.tcp(...)` or `webSocket(...)`, Spring manages an RSocket client using a shared connection. Creating the requester does not necessarily mean TCP/WebSocket is already open at that moment. When the first request is executed, the connection is established and reused for subsequent requests.

A simplified lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Configured: builder.tcp / webSocket
    Configured --> Connected: first request needs sending
    Connected --> Connected: multiple multiplexed requests
    Connected --> Disconnected: transport lost
    Disconnected --> Connected: connection re-established
    Connected --> Disposed: dispose()
    Configured --> Disposed: dispose() before request
    Disposed --> [*]
~~~

When the connection is lost, in-flight requests may terminate with errors depending on timing and configuration. The connection is re-established for subsequent requests per the client's mechanism. Do not infer that all in-flight requests will automatically be replayed.

## 9. Distinguishing Reconnect and Session Resumption

Reconnect and resumption solve two related but distinct problems:

| Mechanism | Outcome | Impact on Active Streams |
|---|---|---|
| Reconnect | Recreates transport/connection so subsequent requests can run | In-flight requests may fail; application may have to reopen interactions |
| Session resumption | Reattaches to old protocol session if both peers retain sufficient state and resume buffers | Can continue valid streams per protocol state |
| Creating a new requester | Creates a new client/connection lifecycle | Does not restore requests or subscriptions of the old requester |

The underlying RSocket connector can be configured through the builder callback if keepalive, resume, or interceptors are needed:

~~~java
RSocketRequester requester = builder
        .rsocketConnector(connector -> connector
                .resume(new Resume()
                        .sessionDuration(Duration.ofMinutes(2))))
        .tcp("rsocket.internal", 7000);
~~~

This is an rsocket-java-level configuration example; `Resume` constructors and options may vary by dependency version. Check the API of the version in use and configure the server side accordingly.

If the application only needs a new connection for future requests, reconnect may suffice. If active streams must survive network drops, resumption must be designed and tested. Neither mechanism replaces business idempotency: timeouts or disconnects can occur after the server has already performed a side effect.

## 10. What Does dispose() Do?

`RSocketRequester` implements `reactor.core.Disposable`. The `dispose()` method is a shortcut to dispose the underlying `RSocketClient`, closing the transport connection and notifying subscribers. `isDisposed()` reports whether the requester has been disposed.

The `dispose()` and `isDisposed()` methods have been available since Spring Framework 5.3.7. If the project uses an older baseline, check that version's API and manage the lifecycle through the client/connector owned by the application.

~~~java
requester.dispose();

if (requester.isDisposed()) {
    log.info("RSocket requester has been disposed");
}
~~~

`dispose()` ends the lifecycle of the shared client. All services holding the same requester instance are affected together. After disposing, do not keep using that requester to send new requests; create a new requester in a new lifecycle if reconnection is needed.

### Do Not Dispose After Every Request

Do not do the following with a singleton requester:

~~~java
public Mono<DeviceStatus> findStatus(String deviceId) {
    return requester.route("devices.status")
            .data(new DeviceStatusQuery(deviceId))
            .retrieveMono(DeviceStatus.class)
            .doFinally(signal -> requester.dispose());
}
~~~

Every completed request would close the shared connection. Other services may have active requests or streams running on that same connection. `dispose()` belongs to the ownership lifecycle of the bean/connection, not the lifecycle of an individual request.

### dispose Is Not a Business Acknowledgement

Disposing a requester is only a transport/client lifecycle operation. It does not confirm that prior business operations committed or events finished processing. For safe shutdown, the application must stop producers, wait for critical tasks to finish per its policy, and only then dispose the requester.

## 11. Closing the Requester with Spring ApplicationContext

The simplest approach is declaring `destroyMethod = "dispose"` on the bean:

~~~java
@Bean(destroyMethod = "dispose")
RSocketRequester telemetryRequester(
        RSocketRequester.Builder builder) {
    return builder.tcp("rsocket.internal", 7000);
}
~~~

Spring invokes the destroy method when the application context closes and the bean is destroyed. This is a clean choice for requesters owned by the Spring container.

If a requester is created manually outside Spring, the component that created it must retain ownership and call `dispose()` on shutdown:

~~~java
public final class RSocketClientOwner implements AutoCloseable {

    private final RSocketRequester requester;

    public RSocketClientOwner(RSocketRequester requester) {
        this.requester = requester;
    }

    @Override
    public void close() {
        requester.dispose();
    }
}
~~~

Do not let multiple components assume they own the requester. Designate a single place responsible for closing the connection; other services merely use the injected instance.

### Shutdown Order

A practical shutdown sequence:

1. Stop accepting new work from schedulers, message listeners, or request-creating APIs.
2. Stop producers from emitting new requests/streams.
3. Wait for required tasks to complete within the application's configured drain window.
4. Cancel remaining streams according to the shutdown policy.
5. Dispose the requester and release related resources.
6. Let Spring close the application context and remaining beans.

`dispose()` does not automatically perform the entire business drain process. If the system needs certain transactions to complete before closing, coordinate them at the application layer before calling dispose.

## 12. Managing Requesters Received from Server Connections

Spring also allows server handlers to receive an `RSocketRequester` representing a client connection, such as in `@ConnectMapping` or `@MessageMapping`. This requester belongs to that specific connection, unlike the singleton requester an application creates on the client side to call a server.

~~~java
@Controller
public class ClientConnectionController {

    @ConnectMapping
    Mono<Void> connected(RSocketRequester requester) {
        connectionRegistry.register(requester);
        return Mono.empty();
    }
}
~~~

The example only registers the requester per connection; `connectionRegistry` is an application-managed component. `@ConnectMapping` handles SETUP, so it should not wait for a reverse request to the client to finish inside the SETUP handling pipeline. If notifications must be sent once the connection is ready, trigger them in a separate execution flow after the connection is established.

Do not store a client connection's requester in a global singleton variable shared across all clients. If reverse notifications need to be sent to connected clients, store requesters by connection identifier in a registry with an explicit lifecycle, remove entries when connections close, and handle disposed requesters.

A per-connection requester is not a global resource. When a client disconnects, reverse sends may fail and the registry must be cleaned up.

## 13. Observing and Diagnosing Connections

To manage shared requesters, monitor:

- Number of requesters created by endpoint and configuration.
- Actual active connections.
- Initial connection timestamp and reconnection events.
- Request counts by interaction model, latency, and error rate.
- Active streams, cancelled streams, and stream lifetimes.
- Dispose counts and connection close reasons.
- Timeouts or errors during reconnect/resume phases.

Do not include tokens, sensitive payloads, or personal data in logs. Controlled connection IDs, endpoint names, and correlation IDs can be used to correlate logs across services.

`RSocketRequester.isDisposed()` is useful for checking local disposal status. It is not a full server health check; an undisposed requester may still be awaiting connection or experiencing transport errors. To check remote service health, use a health request or dedicated connection metrics.

## 14. Testing Sharing and Disposal

A test suite should verify both sharing and lifecycle ownership:

| Test Case | What to Verify |
|---|---|
| Two services inject the same qualifier | Both receive the exact same requester bean |
| Multiple concurrent requests | Requests execute over the shared requester and receive accurate results |
| First request | Connection is established on request per builder's lazy mechanism |
| Multiple sequential calls | Requester reuses the connection rather than creating a new client each time |
| Transport interrupted | In-flight requests handle errors; subsequent requests follow configured reconnect behavior |
| Resume enabled | Only conclude streams continue after testing actual RESUME/RESUME_OK success |
| ApplicationContext closes | Destroy method calls dispose once per ownership |
| One request completes | Singleton requester remains operational for subsequent requests |
| Disposed requester | No longer used to send new requests |
| Multiple endpoints/identities | Requesters are not mixed up across configurations or principals |

Example of testing bean scope:

~~~java
assertThat(context.getBean("telemetryRequester"))
        .isSameAs(context.getBean("telemetryRequester"));
~~~

To test multiplexing, launch multiple concurrent calls using `Mono.zip` or `Flux.flatMap` and verify every response. Do not just count builder calls; observe actual connections or transport metrics to prove only one connection exists.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a requester in every method | Spawns many clients and connections | Put requester into a shared Spring bean |
| Every service disposes the singleton requester | Other services lose their connection | Only the owning bean closes the requester |
| Disposing after every request | Concurrent requests and other streams break | Dispose at end of lifecycle |
| Sharing requester across different SETUP-authenticated identities | Security contexts can mix | Separate requesters by connection identity |
| Putting changing user tokens into a singleton's setup metadata | Token does not change per request | Use per-request metadata or separate connections |
| Caching RequestSpec for reuse | Route/data state can be misapplied | Create a fresh spec for every call |
| Assuming reconnect automatically replays all active requests | Lost results or duplicate side effects on retry | Classify errors, enforce idempotency, and deliberately reopen streams |
| Not cleaning up per-client-connection requesters | Registry retains references to disconnected clients | Track close events and remove entries |
| Not disposing on shutdown | Transport/event-loop resources may remain alive | Declare destroy method or lifecycle owner |

## 16. Implementation Checklist

- [ ] One singleton requester per endpoint and matching connection configuration.
- [ ] Builder is only used during configuration and requester creation.
- [ ] Services inject the requester via constructor.
- [ ] Every request creates its own route/data/metadata spec.
- [ ] No new requester is created per message.
- [ ] Shared consuming services never dispose the requester.
- [ ] Owning bean has a dispose destroy method.
- [ ] Producers are stopped before the requester is disposed.
- [ ] Reconnect is distinguished from session resumption.
- [ ] Identity in SETUP is separated per connection; per-request metadata is used within its scope.
- [ ] Metrics exist for connections, requests, reconnects, errors, and disposals.
- [ ] Tests cover shutdown, network drops, concurrent requests, and multiple endpoints.

## Conclusion

`RSocketRequester` is designed to be shared across multiple components and send concurrent requests over a shared connection. Create the requester once in a Spring bean, inject it via constructor, and build a new request spec for each operation. Separate requesters when endpoints, transport settings, or connection-level identities differ. `dispose()` closes the shared client/transport and notifies subscribers, so only the bean owner should call it when the lifecycle ends. Stop new work and coordinate draining before calling dispose for an orderly shutdown.

## References

- [Spring Framework Reference – RSocketRequester](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocketRequester Javadoc – Spring Framework 6.2](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.html)
- [RSocketRequester.Builder Javadoc – Spring Framework 6.2](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.Builder.html)