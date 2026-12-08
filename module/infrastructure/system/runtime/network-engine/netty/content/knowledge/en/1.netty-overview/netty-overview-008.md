# Distinguishing Netty, Reactor Netty, and Spring WebFlux

Netty, Reactor Netty, and Spring WebFlux frequently appear together in Java applications handling many network connections. They are closely related yet **do not serve the same role**: **Netty is a network I/O toolkit**, **Reactor Netty is a Reactive Streams integration layer over Netty**, and **Spring WebFlux is a reactive web application framework**.

Within module **RUNTIME_NETWORK_ENGINE_NETTY**, distinguishing these three layers helps identify precisely where to configure EventLoop, Channel, handler pipelines, codecs, TCP/UDP, ByteBuf, backpressure, TLS, and testing. A Spring WebFlux application can use Reactor Netty to receive HTTP, and Reactor Netty in turn uses Netty to read/write sockets; however, WebFlux can also run on other servers.

## 1. The Three-Layer Model

```mermaid
flowchart TB
    A["HTTP Application: controller / router / WebClient"] --> B["Spring WebFlux<br/>Web request handling, binding, codecs, responses"]
    B -->|"Reactor Netty Adapter"| C["Reactor Netty<br/>HttpServer / HttpClient, TcpServer / TcpClient,<br/>Mono / Flux, connections and I/O resources"]
    C --> D["Netty<br/>EventLoop, Channel, ChannelPipeline,<br/>ByteBuf, codecs, TCP/UDP transport"]
    D --> E["Sockets and Operating System"]
    B -.->|"Other Server Adapters"| F["Tomcat / Jetty / Non-blocking Servlet I/O"]
```

The diagram represents **one common deployment**, not a mandatory dependency chain in every application. You can write a Netty server directly, use Reactor Netty without Spring, or run Spring WebFlux on a server not based on Netty.

- **Netty answers:** How to accept connections, receive bytes, decode frames, process channel events, and write data efficiently?
- **Reactor Netty answers:** How to express Netty-based I/O as `Mono`/`Flux` sequences and manage HTTP/TCP/UDP in a reactive model?
- **Spring WebFlux answers:** How to turn an HTTP request into controller/handler invocations, convert data, validate input, handle errors, and produce an HTTP response?

**Reactive Streams** is a contract between `Publisher` and `Subscriber`, where the subscriber requests how many items it can accept via `request(n)`. **Project Reactor** provides `Mono` (at most one item) and `Flux` (zero to many items). Reactor Netty uses these types to integrate with I/O; Spring WebFlux builds a web model at a higher layer. Netty itself does not require programming with `Mono`/`Flux`.

## 2. Comparison by Responsibility

| Criterion | Netty | Reactor Netty | Spring WebFlux |
| --- | --- | --- | --- |
| Nature | Event-driven asynchronous network framework | Reactive networking library built on Netty and Project Reactor | Reactive web framework in the Spring ecosystem |
| Main touchpoints | `EventLoopGroup`, `Channel`, `ChannelPipeline`, `ChannelHandler` | `HttpServer`, `HttpClient`, `TcpServer`, `TcpClient`, `Mono`, `Flux` | `@RestController`, `@GetMapping`, `RouterFunction`, `WebHandler`, `WebClient` |
| Data processed | Bytes, frames, messages, and channel events | Byte/message streams and HTTP requests/responses as publishers | HTTP requests/responses, DTOs, business logic, streams/SSE, WebSockets |
| Protocols | TCP, UDP, and many protocols supported via codecs | HTTP, TCP, UDP, and WebSocket via corresponding APIs | Primarily HTTP, SSE, and WebSockets at the web application layer |
| How logic is written | Handler callbacks; `ChannelFuture`/`Promise` | Composing publishers with Reactor operators; callbacks at I/O boundaries | Annotated controllers or functional routing; returns values/`Mono`/`Flux` |
| Pipeline | `ChannelPipeline` holding encoding/decoding and event-processing handlers | Reactor pipeline composing I/O streams; Netty pipeline still underneath | Chain of WebFilters, handler mappings, codecs, and reactive operators |
| Backpressure | Read/write throttling via channel, buffers, watermarks | Bridges Reactive Streams demand signals with I/O; still requires resource limits | Coordinates demand via publishers and HTTP adapters; depends on protocol, server, and codecs |
| Memory | Can directly own reference-counted `ByteBuf`s | Generally managed by integration layer; low-level APIs still expose `ByteBuf` | Mostly works with objects/`DataBuffer`; watch buffer release when manipulating manually |
| TLS | Integrates `SslHandler` into pipeline | Configures `secure(...)` on client/server | Configures TLS on the underlying server, typically via Spring Boot or reverse proxy |
| Typical testing | `EmbeddedChannel`, handler/codec tests | Integration client/server, `StepVerifier` for Reactor streams | `WebTestClient`, controller/route tests, and HTTP integration tests |
| Best suited for | Custom protocols, TCP/UDP servers, socket-level optimization | Reactive network services or clients needing a compact API without all of Spring | HTTP/WebSocket APIs needing routing, validation, security, and Spring components |

Note: the table describes the **designed abstraction level of use**. Netty has HTTP codecs and can build an HTTP server directly. Reactor Netty also provides basic HTTP routing. The main difference is how much the application must organize itself and how much control each layer offers.

## 3. Netty: Controlling Connections and Pipelines

Netty is the foundation for all three when a WebFlux application runs on Reactor Netty. An `EventLoop` monitors and processes I/O events for the `Channel`s assigned to it; `ChannelPipeline` arranges handlers to turn bytes into messages and process them. This is the natural starting point if you are building a custom TCP protocol, UDP server, binary codec, or specialized socket controls.

The example below accepts `GET /hello` over HTTP/1.1 on port `8080`. The code is condensed to illustrate API-layer differences; each response closes the connection and lacks production error handling.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.*;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;

public class NettyHello {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast(new HttpServerCodec())
                          .addLast(new HttpObjectAggregator(64 * 1024))
                          .addLast(new SimpleChannelInboundHandler<FullHttpRequest>() {
                              @Override
                              protected void channelRead0(
                                      ChannelHandlerContext ctx,
                                      FullHttpRequest request) {
                                  boolean found = request.method() == HttpMethod.GET
                                      && "/hello".equals(request.uri());
                                  byte[] body = (found
                                      ? "Hello from Netty"
                                      : "Not Found")
                                      .getBytes(StandardCharsets.UTF_8);

                                  FullHttpResponse response =
                                      new DefaultFullHttpResponse(
                                          HttpVersion.HTTP_1_1,
                                          found ? HttpResponseStatus.OK
                                                : HttpResponseStatus.NOT_FOUND,
                                          Unpooled.wrappedBuffer(body));

                                  response.headers().set(
                                      HttpHeaderNames.CONTENT_TYPE,
                                      "text/plain; charset=UTF-8");
                                  response.headers().setInt(
                                      HttpHeaderNames.CONTENT_LENGTH, body.length);
                                  ctx.writeAndFlush(response)
                                     .addListener(ChannelFutureListener.CLOSE);
                              }
                          });
                    }
                })
                .bind("127.0.0.1", 8080)
                .sync()
                .channel();

            server.closeFuture().sync();
        } finally {
            worker.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

The application must manually set up `ServerBootstrap`, EventLoops, the HTTP codec pipeline, request aggregator, handler, and resource lifecycle. `HttpObjectAggregator` combines request chunks into a `FullHttpRequest` and enforces a 64 KiB size limit in the example. `SimpleChannelInboundHandler` auto-releases the inbound `FullHttpRequest` message after processing; when using `ChannelInboundHandlerAdapter` or forwarding `ByteBuf`s asynchronously, developers must clearly understand ownership and `retain()`/`release()` rules.

**Trade-off:** Netty gives granular control in exchange for manually building many pieces that a web framework provides out of the box, such as high-level routing, DTO binding, exception handling, and application security integration.

## 4. Reactor Netty: Network I/O as Mono/Flux

Reactor Netty uses Netty for sockets, EventLoops, and transports while providing reactive APIs for HTTP clients/servers and other transports. The application can configure the server, HTTP routes, and response content without directly constructing `ChannelInitializer` or `HttpServerCodec`.

The same `GET /hello` endpoint, this time on port `8081`:

```java
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.server.HttpServer;

public class ReactorNettyHello {
    public static void main(String[] args) {
        DisposableServer server = HttpServer.create()
            .host("127.0.0.1")
            .port(8081)
            .route(routes -> routes.get("/hello",
                (request, response) -> response
                    .header("Content-Type", "text/plain; charset=UTF-8")
                    .sendString(Mono.just("Hello from Reactor Netty"))))
            .bindNow();

        server.onDispose().block();
    }
}
```

`HttpServer` sets up the server and processes HTTP at a lower level than Spring MVC/WebFlux. `sendString(Mono.just(...))` describes the outbound payload using the publisher contract. `bindNow()` waits for startup to complete, and `onDispose().block()` keeps the example program running on the `main` thread; **do not** place blocking calls like these inside request-handling callbacks on an EventLoop.

Reactor Netty still exposes Netty configuration when needed, yet normal touchpoints are APIs such as `HttpClient`, `HttpServer`, `TcpClient`, `TcpServer`, connections, and publishers. It fits compact gateways, small HTTP services, or HTTP clients handling many concurrent I/O requests without needing the full Spring feature set.

**Note on TCP boundaries:** TCP carries a **byte stream**, not application message boundaries. For instance, using `TcpServer` with `receive().asString()` does not automatically produce individual "lines" or complete messages. Custom TCP protocols still need framing via lengths, delimiters, or codecs; Reactor Netty does not eliminate protocol design requirements.

## 5. Spring WebFlux: Application-Layer HTTP Framework

Spring WebFlux sits atop reactive HTTP processing and provides annotated controllers, functional endpoints, converters/codecs, validation, filters, error handling, and integration with Spring modules like Spring Security. When using Spring Boot with `spring-boot-starter-webflux` in a typical reactive web setup, the default server is Reactor Netty.

Equivalent example on port `8082` (create a Spring Boot application with the `spring-boot-starter-webflux` dependency):

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@SpringBootApplication
public class WebFluxHelloApplication {
    public static void main(String[] args) {
        SpringApplication.run(WebFluxHelloApplication.class, args);
    }
}

@RestController
class HelloController {
    @GetMapping(value = "/hello", produces = MediaType.TEXT_PLAIN_VALUE)
    Mono<String> hello() {
        return Mono.just("Hello from Spring WebFlux");
    }
}
```

Put in `application.properties`:

```properties
server.port=8082
```

Spring receives the HTTP request via the server adapter, routes it to `HelloController`, uses the appropriate codec to write the response, and manages server lifecycle. Business logic code does not need to know about Netty's `ChannelPipeline` or buffers. A real-world API can return `Mono<Dto>` for JSON serialization, `Flux<Dto>` for streaming data, or `Flux<ServerSentEvent<?>>` for SSE.

**WebFlux does not equate to Reactor Netty:** Spring WebFlux supports adapters for Tomcat, Jetty, and non-blocking Servlet I/O. Specific runtime dependencies determine the underlying I/O engine. `WebClient` is the high-level HTTP client in Spring WebFlux and can use Reactor Netty as its connector; using `WebClient` also does not force the application server itself to run on Reactor Netty.

**WebFlux also does not equate to Spring MVC:** Both support annotation-driven controllers, yet WebFlux is designed for non-blocking, reactive processing flows. Including both `spring-boot-starter-web` and `spring-boot-starter-webflux` in a Spring Boot app usually causes Boot to select an MVC application by default unless configured otherwise.

## 6. Tracing an HTTP Request Across the Layers

When Spring WebFlux uses Reactor Netty, an HTTP request flows roughly in this order:

1. **Netty** reads bytes from the socket, fires the EventLoop, and runs transport/HTTP handlers in `ChannelPipeline`.
2. **Reactor Netty** bridges asynchronous data sources to publishers and provides the HTTP request/response context.
3. **WebFlux** uses the server adapter, `WebHandler`, handler mappings, and codecs to select the controller/route, read the body, and produce a result.
4. **Controller/handler** executes application logic and returns data or `Mono`/`Flux`. Completion/error signals travel back down the chain to generate the response.
5. **Reactor Netty and Netty** encode the outbound response, throttle writes according to I/O readiness, and send bytes out to the socket.

```text
Client
  -> TCP socket
  -> Netty EventLoop + ChannelPipeline
  -> Reactor Netty HTTP bridge
  -> Spring WebFlux adapter + routing + controller
  -> Mono/Flux response
  -> Reactor Netty outbound
  -> Netty Channel -> Client
```

Hence, a `ByteBuf` leak bug may originate in Netty/custom codecs, whereas routing or JSON serialization bugs normally require inspecting WebFlux. Picking the right layer for debugging prevents fixing the wrong place.

## 7. Backpressure, Threading, and Memory: Common Pitfalls

### 7.1. Reactive Streams Backpressure Does Not Replace Socket Limits

`request(n)` lets a subscriber regulate **how many items a publisher emits**. In Reactor Netty and WebFlux, this demand can propagate through reactive processing stages; the transport layer tries to align demand with network reads/writes. However, you cannot assume a TCP socket, remote peer, or HTTP client will stop sending instantaneously whenever a consumer requests fewer items.

- **Netty:** observe `Channel.isWritable()`, `channelWritabilityChanged()` events, write-buffer watermarks, and adjust `autoRead`/read pacing when designing protocol handlers.
- **Reactor Netty:** use publishers sensibly and configure connection limits, timeouts, pools, and decoder/buffer limits; avoid chaining unbounded `onBackpressureBuffer` operators.
- **WebFlux:** stream data when appropriate; bound how much data is buffered in memory, and properly handle large uploads, slow clients, or slow downstreams.

**Scenario:** an endpoint reads a 100 MiB request body and then calls `collectList()` or aggregates everything into a single string—it will hold massive data in memory even though the code uses `Flux`. To reduce memory pressure, streaming behavior must be preserved end-to-end with proper bounds.

### 7.2. All Three Can Run on the EventLoop: Avoid Blocking I/O Threads

Netty typically serves many Channels with a bounded number of EventLoops; Reactor Netty uses Netty's EventLoops; WebFlux controllers on Reactor Netty can execute on those threads. Inserting `Thread.sleep()`, synchronous Future waits, blocking JDBC/JPA calls, or very heavy CPU work directly on the EventLoop slows down **many** connections, not just the current request.

If a blocking API must be used inside a Reactor chain, offload that work to a suitable scheduler:

```java
Mono<Result> result = Mono.fromCallable(() -> legacyRepository.load())
    .subscribeOn(Schedulers.boundedElastic());
```

This illustrative snippet assumes `Result`, `legacyRepository`, and the required Reactor imports exist. `boundedElastic` isolates blocking work in a controlled manner; it **does not turn JDBC into non-blocking I/O** and is unsuitable for offloading unbounded CPU tasks. For workloads dominated by blocking libraries, consider Spring MVC or switching to non-blocking dependencies before migrating an entire system to WebFlux.

### 7.3. Who Owns the ByteBuf?

- In **Netty**, `ByteBuf` is commonly reference-counted. The final handler consuming a buffer must release it per the ownership contract. If forwarding to the next handler, do not release early; if holding the buffer for delayed processing, you may need balanced `retain()` and `release()`.
- In **Reactor Netty**, APIs such as `receive()` and `send()` can expose developers to `ByteBuf`/`ByteBufFlux`. When using low-level operations like `retain()` or keeping data beyond its initial lifecycle, reference counts must still be managed.
- In **WebFlux**, codecs normally handle data and resources within the framework. However, when manipulating `DataBuffer` directly (especially pooled buffers) or cancelling streams early, developers must follow ownership contracts and call `DataBufferUtils.release(...)` when responsible for releasing.

Do not call `release()` indiscriminately on a buffer owned by the framework: a **double release** is also a bug, just like a memory leak from forgetting to release.

### 7.4. Mono/Flux Does Not Automatically Make Everything Asynchronous

`Mono.just(blockingCall())` **invokes `blockingCall()` immediately when constructing the Mono**. The code still blocks the executing thread. `Mono.fromCallable(...)` defers the call until subscription, yet without an appropriate scheduler the work may still execute on the EventLoop. Reactive return types must be paired with the right libraries, schedulers, and consumption patterns.

## 8. Choosing Technology by Scenario

| Need | Starting Choice | Why |
| --- | --- | --- |
| Build a custom binary protocol over TCP with specialized framing and codecs | **Netty** | Precise control over Channel, pipeline, decoders, buffers, and transport |
| Handle UDP datagrams and configure specialized network handlers | **Netty** | API close to transport and packet lifecycle |
| Write a small non-blocking HTTP server/client without needing Spring | **Reactor Netty** | Compact HTTP API, connection management, and publishers built on Netty |
| Build REST APIs/WebSockets/SSE with Spring routing, validation, and security | **Spring WebFlux** | Provides the application model while server adapters handle HTTP I/O |
| CRUD apps mostly calling blocking JDBC/JPA with no heavy streaming needs | **Consider Spring MVC** | Thread model and libraries align better with blocking execution |
| Spring MVC app needing to call many external APIs concurrently | **WebClient can be used standalone** | No need to switch controllers/server to WebFlux just to use the reactive HTTP client |

The three layers can work together: use WebFlux for HTTP APIs, Reactor Netty for HTTP client configuration, and custom Netty handlers where transport control is needed. When dropping down to lower layers, clearly understand the impact on lifecycle, threading, and ownership.

## 9. TLS, Observability, and Testing at the Right Layer

**TLS:** with plain Netty, the application places `SslHandler`/`SslContext` into the pipeline; with Reactor Netty, use the `secure(...)` API to configure client/server TLS; with Spring WebFlux, configure HTTPS on the server runtime (for example `server.ssl.*` properties in Spring Boot) or at a reverse proxy. User authentication and application authorization belong to layers like Spring Security, not features that magically appear just by enabling TLS.

**Observability:** connection errors, timeouts, slow writes, and buffer leaks should be inspected at the Netty/Reactor Netty layer. Routing issues, HTTP status codes, serialization, and business logic should be measured at WebFlux. When enabling metrics/tracing, correlate traces from the HTTP request down to I/O connections and downstreams to diagnose root causes accurately.

**Testing:** use `EmbeddedChannel` to push events/messages into handlers and inspect outbound output in Netty; integration-test Reactor Netty using `HttpClient`/`HttpServer` on test ports alongside `StepVerifier` to assert publishers; use `WebTestClient` for WebFlux endpoints without necessarily opening real sockets, and supplement with end-to-end tests against a real server for TLS, timeouts, or backpressure.

Quick check of the three sample programs when running them in turn:

```bash
curl -i http://127.0.0.1:8080/hello   # Netty
curl -i http://127.0.0.1:8081/hello   # Reactor Netty
curl -i http://127.0.0.1:8082/hello   # Spring WebFlux
```

Functionally, all three can return `HTTP 200` and a `"Hello..."` string; the difference lies in **how much work the developer must implement manually**. The first two examples require the corresponding Netty/Reactor Netty libraries; the last requires a Spring Boot WebFlux application. Let your dependency manager align compatible versions through the ecosystem's BOM.

## 10. Practice Exercise: Distinguishing Responsibilities

Suppose you need to add an endpoint streaming sensor status to 5,000 connections. Before picking a technology, determine the data protocol:

1. If sensors emit **binary UDP packets**, sketch the Netty `ChannelPipeline`: receive datagram → validate size → decode → process. WebFlux is not a UDP server API.
2. If browsers receive **SSE over HTTP**, describe a WebFlux controller returning `Flux<ServerSentEvent<...>>`, with Reactor Netty handling transport and Netty writing to sockets. Specify how slow clients and connection counts will be handled.
3. If a Java process calls **downstream HTTP** with thousands of concurrent requests, contrast Reactor Netty's `HttpClient` with Spring's `WebClient`, set connection-pool limits, and measure latency rather than merely comparing thread counts.

When reviewing a PR, use three questions to spot layer confusion: **Who owns the socket/`ByteBuf`? Who defines the publisher stream and demand? Who decides HTTP routes and DTOs?** The answers are **Netty**, **Reactor Netty/Project Reactor**, and **Spring WebFlux** respectively (when the application uses all three layers).

## Official Documentation

- [Netty — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Reactor Netty — HTTP Server Reference](https://projectreactor.io/docs/netty/release/reference/http-server.html)
- [Reactor Netty — TCP Server Reference](https://projectreactor.io/docs/netty/release/reference/tcp-server.html)
- [Spring Framework — WebFlux Overview](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html)
- [Spring Framework — WebFlux Reactive Core](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html)
