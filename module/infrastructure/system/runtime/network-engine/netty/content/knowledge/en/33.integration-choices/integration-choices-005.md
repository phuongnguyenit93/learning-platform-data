# RPC Libraries Using Netty and What the Application Should Not Replace

In Java systems, an RPC library may use Netty to send and receive data over the network. That does not mean the application should manually manage `EventLoopGroup`, `ChannelPipeline`, `ByteBuf`, or rewrite the RPC protocol itself. Netty is typically the underlying transport layer; the RPC library builds remote invocation rules on top; and the application uses the service APIs and configuration exposed by the library.

This lesson helps distinguish those three layers, choose an appropriate RPC library, integrate a Netty-backed library, and recognize when writing Netty directly is warranted. The focus is on preserving the boundary between application business logic and transport managed by the library.

After this lesson, you will be able to:

- Explain which part of an RPC call Netty handles.
- Identify Netty integration points in gRPC Java and Apache Dubbo.
- Choose an RPC framework or direct Netty based on protocol and operational requirements.
- Configure clients/servers, TLS, deadlines, and connection lifecycles through framework APIs.
- Avoid arbitrarily replacing internal framework pipelines, event loops, or Netty dependencies.
- Test at the right layer: business tests, RPC tests, and custom Netty handler tests.

## 1. Where Does Netty Sit in an RPC Architecture?

RPC (Remote Procedure Call) allows one component to invoke an operation on another component over the network as a service call. To achieve this, the system must agree on a contract, message format, response correlation, error handling, timeouts, request cancellation, and connection management.

Netty provides the asynchronous I/O foundation for reading and writing bytes over sockets. It provides `Channel`, `EventLoop`, handler pipelines, codecs, and buffer management. Netty does not decide how a business method named `getOrder` is represented as an RPC request, what status codes remote errors carry, or how the client handles deadlines. Those rules belong to the RPC library or the protocol it implements.

```mermaid
flowchart TB
    A[Application: use cases and business logic] --> B[RPC API: stub, service, interceptor]
    B --> C[RPC framework: contract, serialization, deadline, errors, flow control]
    C --> D[Netty transport: Channel, EventLoop, pipeline, ByteBuf]
    D --> E[TCP/IP and network]
    E --> F[Server-side Netty transport]
    F --> G[Server-side RPC framework]
    G --> H[Service implementation and business logic]
```

| Layer | Primary Responsibility | Example Components |
|---|---|---|
| Application | Business rules, service-level authorization, timeout policies, and result handling | `OrderUseCase`, client configuration, request-handling code |
| RPC framework | Remote call contract, message encoding/decoding, request/response matching, RPC state, streaming, and extension APIs | gRPC stub/service, Dubbo proxy/filter |
| Netty transport | Asynchronous socket I/O, channel management, event loops, pipelines, and buffers | `Channel`, `EventLoop`, `ChannelHandler`, `ByteBuf` |
| OS and network | Byte transfer between processes and machines | TCP/IP, network interface cards, routing |

An RPC library may use Netty, another transport, or allow choosing a transport. Therefore, when saying "the application uses gRPC" or "the application uses Dubbo," we are choosing an RPC API and how the framework operates. We only select and configure Netty directly when the framework exposes it as an intended configuration point.

## 2. RPC Libraries That Commonly Integrate Netty

### 2.1. gRPC Java with Netty Transport

gRPC defines an RPC model based on a service contract. In Java, service and client code is typically generated from Protocol Buffers (`.proto`) files. gRPC supports unary RPCs and streaming patterns; HTTP/2 transport handles multiplexing many RPCs over a single TCP connection.

gRPC Java provides a Netty transport. Two commonly encountered artifacts are `grpc-netty` and `grpc-netty-shaded`. The shaded variant packages Netty classes under a relocated namespace to reduce the risk of conflicts with another Netty version on the classpath. Artifact selection depends on how the application manages dependencies and whether it integrates other Netty libraries.

When using gRPC, applications normally work with `ManagedChannel`, generated stubs, `Server`, service implementations, and interceptors. `NettyChannelBuilder` or `NettyServerBuilder` are the transport configuration APIs for cases where Netty must be selected explicitly. Most business code does not need to know how internal Netty channels are created.

### 2.2. Apache Dubbo

Apache Dubbo is an RPC framework providing capabilities such as service invocation proxies, protocols, serialization, filters, and service registry integration. Many Dubbo deployment configurations use a Netty-based transport. Transport, protocol, and configuration details depend on the Dubbo version and deployment setup.

With Dubbo, applications typically integrate through service interfaces, provider/consumer configuration, filters, or SPIs supported by the version in use. If you need to change serialization, protocols, or invocation behavior, look for the corresponding extension point in Dubbo. Replacing Netty underneath can violate connection-lifecycle assumptions or prove incompatible with what the framework expects.

### 2.3. Identifying the Actual Running Transport

An RPC framework's name alone is not enough to conclude its runtime transport. Inspect the documentation for your exact version, declared artifacts, runtime configuration, and dependency tree. A framework may support multiple transports; an application may also use Netty in another component unrelated to RPC.

When investigating, answer in order:

1. Which RPC framework and version are being used?
2. Which transport/protocol is configured for this endpoint?
3. Which artifact provides that transport: shaded or non-shaded, Netty or another option?
4. Which APIs does the framework expose to configure TLS, executors, message limits, and connections?
5. Is any direct Netty dependency overriding the dependency version required by the framework?

## 3. Why Should Applications Not Replace Netty Inside an RPC Framework?

An RPC framework does more than open sockets. It coordinates tightly coupled components: framing, codecs, call state, multiplexing, timeouts, cancellation, flow control, TLS, keepalive, error handling, and connection lifecycles. The framework's Netty transport is built around these assumptions.

Constructing a different `ChannelPipeline` or forcing the framework onto an incompatible Netty version can introduce subtle bugs:

- **Broken wire protocol:** framing, message ordering, encoding, or stream state no longer matches the RPC framework.
- **Broken resource lifecycle:** buffers get released early or held too long; channels and event loops close at the wrong time.
- **Loss of flow control:** producers emit faster than consumers can drain, causing queues and memory to grow continuously.
- **Broken security behavior:** TLS, certificate verification, hostname verification, or mTLS get configured out of sync with the RPC endpoint.
- **Dependency incompatibility:** `netty-*` versions get forced to a version other than what the framework was tested against.
- **Operational issues:** metrics, tracing, keepalive, graceful shutdown, and error handling bypass supported integration paths.

Keep responsibility boundaries clear:

| Task | Where It Belongs |
|---|---|
| Defining request/response and service contracts | RPC framework APIs or schemas |
| Order, payment, and user business logic | Application services/use cases |
| Adding metadata, authentication, tracing, and audit to calls | Framework-supported interceptors/filters |
| Setting TLS, message limits, keepalive, and deadlines | Official transport/RPC configuration |
| Adjusting executors for blocking tasks | Framework-exposed executor/scheduler mechanisms |
| Changing framing or writing a custom protocol | Direct Netty, in an application-owned endpoint |
| Managing `ByteBuf` inside custom handlers | Application-owned Netty handlers |

Applications can still customize RPC behavior. The key is using extension points at the right layer. For instance, gRPC has client/server interceptors; Dubbo has filters and SPIs. These APIs allow injecting logic without poking into the transport's internal pipeline.

## 4. Choosing an RPC Framework vs. Direct Netty?

Start from the contract and operational requirements, then decide on the transport layer.

| Criterion | gRPC Java | Apache Dubbo | Direct Netty |
|---|---|---|---|
| Contract | Typically uses `.proto` and generated code | Interfaces/protocols and configured serialization | Custom-designed |
| Format and framing | Defined by gRPC and HTTP/2 | Defined by chosen protocol/serialization | Custom-designed and maintained |
| Streaming | Unary and gRPC streaming modes | Depends on protocol and version | Must be built manually |
| Service discovery and governance | Integrated via corresponding ecosystem/configuration | Core part of the Dubbo ecosystem | Integrated manually |
| I/O control | Via supported transport APIs | Via Dubbo configuration and extension points | Direct control over EventLoop, Channel, and pipeline |
| Self-managed cost | Focuses on contracts, business logic, and RPC operations | Focuses on contracts, configuration, and Dubbo operations | Must build many RPC and operational behaviors yourself |

Choose **gRPC Java** when you need explicit Protobuf contracts, multi-language communication, HTTP/2, and gRPC-style streaming. Choose **Dubbo** when the system already uses the Dubbo ecosystem or needs the service governance features it provides. Choose **direct Netty** when you need a custom protocol, byte-level gateway/adapter, or specialized I/O requirements that existing RPC frameworks cannot satisfy.

Do not choose direct Netty just to drop a dependency or for speculative "performance optimization" without measurements. Implementing RPC over Netty requires the team to design and maintain message formats, request IDs, response correlation, timeouts, cancellation, retries, version compatibility, security, backpressure, observability, and network fault testing.

A practical rule: if the problem is invoking a service method from another process, prefer an RPC framework. If the problem is transmitting a custom byte protocol or building a specialized networking component, direct Netty may fit.

## 5. Example Integrating gRPC Java Using Netty

The following example illustrates how an application selects the Netty transport through gRPC's API. Names like `OrderServiceGrpc`, `OrderRequest`, and `OrderReply` are assumed generated from the project's `.proto` file.

### 5.1. Dependency Management

With Maven, manage gRPC artifacts with a single BOM to avoid mixing incompatible versions. Example dependencies may include:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.grpc</groupId>
      <artifactId>grpc-bom</artifactId>
      <version>${grpc.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.grpc</groupId>
    <artifactId>grpc-netty-shaded</artifactId>
  </dependency>
  <dependency>
    <groupId>io.grpc</groupId>
    <artifactId>grpc-protobuf</artifactId>
  </dependency>
  <dependency>
    <groupId>io.grpc</groupId>
    <artifactId>grpc-stub</artifactId>
  </dependency>
</dependencies>
```

`${grpc.version}` must be defined in the project's version management section. A real project also configures the appropriate Protobuf code-generation plugin. If choosing `grpc-netty` instead of the shaded artifact, inspect the entire dependency tree to verify Netty module compatibility. Avoid adding an arbitrary `netty-all` version or excluding framework transport dependencies just to paper over a classpath error.

### 5.2. Starting a Server with TLS

```java
import io.grpc.Server;
import io.grpc.netty.shaded.io.grpc.netty.GrpcSslContexts;
import io.grpc.netty.shaded.io.grpc.netty.NettyServerBuilder;
import io.grpc.netty.shaded.io.netty.handler.ssl.SslContext;

import java.io.File;
import java.util.concurrent.TimeUnit;

public final class OrderRpcServer {
    public static void main(String[] args) throws Exception {
        SslContext tlsContext = GrpcSslContexts
                .forServer(new File("server.crt"), new File("server.key"))
                .build();

        Server server = NettyServerBuilder.forPort(8443)
                .sslContext(tlsContext)
                .addService(new OrderGrpcService())
                .build()
                .start();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.shutdown();
            try {
                if (!server.awaitTermination(10, TimeUnit.SECONDS)) {
                    server.shutdownNow();
                }
            } catch (InterruptedException e) {
                server.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }));

        server.awaitTermination();
    }
}
```

`NettyServerBuilder` configures gRPC's Netty transport. The application supplies the service implementation and TLS credentials; gRPC/Netty manages sockets, channels, pipelines, and I/O. In production environments, certificate chains and private keys must be provisioned, protected, and rotated according to system procedures. If using an internal CA or mTLS, configure trust roots and client certificates via gRPC's security APIs.

### 5.3. Creating a Client and Setting a Deadline

```java
import io.grpc.ManagedChannel;
import io.grpc.netty.shaded.io.grpc.netty.NettyChannelBuilder;

import java.util.concurrent.TimeUnit;

public final class OrderRpcClient implements AutoCloseable {
    private final ManagedChannel channel;
    private final OrderServiceGrpc.OrderServiceBlockingStub baseStub;

    public OrderRpcClient() {
        this.channel = NettyChannelBuilder
                .forAddress("orders.internal", 8443)
                .useTransportSecurity()
                .build();

        this.baseStub = OrderServiceGrpc.newBlockingStub(channel);
    }

    public OrderReply getOrder(String orderId) {
        OrderRequest request = OrderRequest.newBuilder()
                .setOrderId(orderId)
                .build();

        return baseStub
                .withDeadlineAfter(800, TimeUnit.MILLISECONDS)
                .getOrder(request);
    }

    @Override
    public void close() throws InterruptedException {
        channel.shutdown();
        if (!channel.awaitTermination(5, TimeUnit.SECONDS)) {
            channel.shutdownNow();
        }
    }
}
```

The example uses a blocking stub, so `getOrder` blocks the calling thread until a result or error arrives. Call it from an application request thread or an appropriate executor, never from a Netty event loop or an I/O callback that must continue processing events. For asynchronous flows, use async stubs and coordinate results via callbacks or appropriate reactive APIs.

In long-lived applications, `ManagedChannel` is typically created and reused across the client/target lifecycle rather than recreated per RPC. Stubs are lightweight objects that can be created from an existing channel; set a deadline per call based on the remaining time budget. `useTransportSecurity()` requires trust configuration matching the server's certificate; never switch to plaintext in production to bypass certificate errors.

## 6. Boundaries to Maintain in Operations

### 6.1. Do Not Block I/O Threads

Netty uses event loops to handle I/O events. If a handler running on an event loop performs synchronous database queries, blocking HTTP calls, or waits long on locks, that event loop cannot promptly process other channels assigned to it. The consequence can be elevated latency across many connections at once.

RPC frameworks typically use an executor to dispatch calls to service implementations. Dispatching behavior depends on the framework and configuration; never assume every business callback runs on the event loop, nor assume they always run on a separate pool. Check the threading contract of the API you use. In particular, avoid configuring something like a direct executor for handlers with blocking I/O if it causes handlers to execute on transport threads.

If business logic requires blocking operations, offload the work to a bounded executor capable of rejecting work when overloaded. Set queue bounds, timeouts on downstream dependencies, and return controlled errors when capacity is exhausted. Never spawn a new thread per RPC.

### 6.2. Let the Framework Manage Internal `ByteBuf`

When an application receives a request already decoded into a Protobuf object or DTO, process that object via the RPC API. Do not try to extract `ByteBuf` from internal pipelines for speculative optimization.

Only when writing a custom Netty `ChannelHandler` are you directly responsible for `ByteBuf` reference counting. When retaining a buffer beyond the current callback, follow the handler's `retain`/`release` rules and ensure every reference is released exactly once. Premature release can cause memory access errors; holding references too long leaks direct memory.

Never pass internal framework buffer objects outside the documented supported API scope. When transferring data between an RPC layer and a custom protocol, use DTOs or an abstraction with clear data ownership.

### 6.3. Respect Backpressure and Message Limits

HTTP/2 and gRPC provide transport-level flow control, yet applications must still regulate data generation rates. With streaming, do not emit unbounded data into a slow consumer. gRPC streaming APIs expose send readiness such as `isReady()` and `setOnReadyHandler()` callbacks on server-side observers; use them to emit only when the consumer can receive. Exact usage depends on the observer type and API version.

Set limits on message sizes, concurrent requests, queue lengths, and processing times. Transport-level limits do not replace business limits. A tiny request in bytes can still trigger an extremely resource-intensive query.

### 6.4. Design Deadlines, Retries, and Cancellation

A deadline is the maximum time budget for an RPC. Set deadlines on clients and factor in the remaining budget when one service calls another. If each hop sets its own long timeout without subtracting elapsed time, an overall request can linger longer than callers tolerate.

Retries are only suitable for transient failures and operations safe to repeat. For write operations, idempotency keys or duplicate-execution guards are required. Avoid configuring retries simultaneously across multiple layers, as actual invocation counts can multiply. Cancellation must propagate to server-side work where APIs/frameworks support it, freeing resources for requests clients are no longer awaiting.

### 6.5. Manage TLS and Connection Lifecycles Through the Framework

TLS must verify server identity via trust chains and hostnames; mTLS also verifies client certificates. Use the RPC framework's official credentials/TLS context APIs. Never insert an extra TLS handler into a framework-owned pipeline unless documented as supported.

RPC connections are commonly reused. Configure keepalive, connection limits, health checking, and graceful shutdown per framework capabilities. When shutting down the application, stop accepting new requests, allow in-flight requests a grace window to finish, then close channels/servers. Wait durations must be finite so the process can exit under failure conditions.

## 7. Extending Properly at the Application Layer

Customization needs can usually be addressed without replacing the transport:

- **Authentication and authorization:** validate tokens, principals, and permissions inside interceptors/filters or an appropriate service layer.
- **Tracing and correlation IDs:** read/write metadata via RPC APIs; link traces across hops.
- **Metrics:** measure call counts, latency, error codes, active requests, and pool/executor status via supported instrumentation.
- **Audit:** record business actions and authenticated identities; avoid logging tokens or sensitive payloads.
- **Data mapping:** map generated requests/responses to domain commands/queries in service adapters, keeping the domain independent of network protocols.
- **Service-call policies:** apply deadlines, retries, circuit breakers, and concurrency limits at one clearly defined layer.

A maintainable structure lets the RPC adapter receive requests, inspect required metadata, invoke use cases, and map results back to responses. The domain does not need to depend on `Channel`, `EventLoop`, `ByteBuf`, or transport builder classes.

```text
RPC client
    -> generated stub
    -> framework-managed Netty transport
    -> RPC service adapter
    -> application use case
    -> domain and repository
```

If the framework lacks an extension point for a specialized need, verify that limitation against documentation and experiments. When replacing a transport is truly required, establish a protocol compatibility design, upgrade plan, load/network-fault testing, and clear operational ownership.

## 8. Testing at the Right Layer

Not every RPC test needs to spin up real Netty. Choose test types based on the behavior under verification.

| Test Type | Goal | Tool / Approach |
|---|---|---|
| Business unit test | Verify use cases, validation, and domain rules | Invoke use cases directly with mock/fake dependencies |
| RPC adapter test | Verify request/response mapping, metadata, and errors | Call service implementation or framework test utilities |
| In-process RPC test | Verify stubs/services and RPC semantics without sockets | gRPC's in-process server/channel test utilities |
| Transport integration test | Verify Netty transport, ports, TLS, certificates, and real connections | Start server on an available port in test, invoke with real client |
| Netty handler test | Verify application-owned Netty codecs or handlers | `EmbeddedChannel` |
| Resilience test | Verify timeouts, cancellation, overload, slow consumers, and shutdown | Fault injection or controlled integration tests |

`EmbeddedChannel` suits testing application-owned Netty handlers/codecs. It does not replace testing full gRPC or Dubbo transport behavior. Conversely, in-process RPC tests verify service semantics without proving TLS, sockets, or Netty transport work correctly. Whenever transport configuration changes, run at least one integration test exercising the real transport.

Scenarios worth covering in integration tests include: invalid certificates, server closing connections mid-call, deadline expiration, oversized messages, client request cancellation, slow streaming consumers, server overload, and shutdown with in-flight requests.

## 9. Selection and Integration Workflow

Apply the following sequence when introducing an RPC library into a service:

1. **Define the contract:** list methods, data types, streaming patterns, compatibility rules, and clients to support.
2. **Choose the framework:** compare gRPC, Dubbo, or another framework suited to the organization's ecosystem and operational readiness.
3. **Verify the transport:** read documentation for the exact version, determine whether Netty transport is used, and identify which artifact supplies it.
4. **Lock dependencies consistently:** use the framework's BOM or dependency management; inspect the dependency tree before forcing any Netty version.
5. **Configure security and limits:** TLS/mTLS, trust roots, message sizes, deadlines, keepalive, concurrency, and executors.
6. **Integrate at the application layer:** use generated stubs/services, interceptors/filters, and adapters; keep the domain transport-agnostic.
7. **Test and observe:** unit tests, RPC tests, transport tests, metrics, tracing, and correlation-ID logs.
8. **Operate the lifecycle:** reuse channels, handle errors gracefully, and perform graceful shutdown.

Before releasing, review:

- [ ] The framework, version, and transport in use are explicitly documented.
- [ ] RPC artifacts use compatible versions; no unintended Netty overrides exist.
- [ ] The application uses public APIs to configure TLS, executors, deadlines, and message limits.
- [ ] No blocking I/O executes on Netty event loops or transport callbacks.
- [ ] Streaming enforces backpressure; queues and concurrent requests are bounded.
- [ ] Retries apply only to appropriate errors and operations safe to repeat.
- [ ] Channels/servers are reused and shut down gracefully.
- [ ] Real transport tests run whenever network/TLS configuration changes.
- [ ] Metrics, tracing, and audit are wired through official extension points.

## 10. Applied Scenario

An order-management system has three services: Order, Inventory, and Payment. The services need to exchange schema-defined requests, invoke some operations synchronously, and stream events in another flow. The Java team wants to use Netty because they already know `EventLoop` and `Channel`.

In this scenario, start by selecting an RPC framework satisfying the contract and streaming needs. If the system needs Protobuf, multi-language clients, and HTTP/2, gRPC Java is a fitting choice; the Netty transport handles I/O underneath. The application defines `.proto` files, implements services, and configures TLS, deadlines, and interceptors. Order/Inventory/Payment use cases do not need to instantiate `Bootstrap` or manage `ByteBuf`.

If a device later sends binary frames over a proprietary protocol unsupported by the RPC framework, build a dedicated Netty endpoint for that adapter. The adapter decodes frames, enforces limits, converts them into application commands, and invokes use cases. Having a separate Netty endpoint is no reason to alter the internal pipelines of active gRPC connections.

Evaluate the decision with these questions: Which protocols must be supported? Who owns wire-format compatibility? Who is responsible for retries and timeouts? How are load limits tested? Which team operates TLS, metrics, and dependency upgrades? If the answers fall within the RPC framework's capabilities, use the framework and leave Netty underneath its integration layer.

## 11. Common Integration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding an arbitrary `netty-all` version to fix classpath errors | Can conflict with Netty modules required by the RPC framework | Inspect the dependency tree, BOM, and shaded/non-shaded artifacts |
| Creating a new channel per RPC call | Increases connection, TLS handshake, and resource overhead | Reuse `ManagedChannel` over the client lifecycle |
| Calling a blocking stub on an event loop | Stalls I/O processing and spikes latency across many connections | Offload to an application executor or use async stubs |
| Sending unbounded streaming data | Increases memory usage and pressures consumers | Respect readiness/flow control and bound queues |
| Manually inserting handlers into internal pipelines | Can break framing, TLS, or lifecycle | Use documented interceptors/filters/SPIs |
| Retrying every error | Generates duplicate load and repeats write side effects | Classify errors, bound retries, and ensure idempotency |
| Using only `EmbeddedChannel` to conclude RPC transport works | Leaves sockets, TLS, and framework integration untested | Add RPC tests and transport integration tests |

## 12. Self-Check Questions

1. Which part of an RPC call does Netty solve, and which part belongs to the RPC framework?
2. Why can changing the Netty version beneath a framework cause failures even when business code is unchanged?
3. When should you use interceptors/filters instead of adding a `ChannelHandler` to the pipeline?
4. Why should blocking stubs not be invoked from an event loop?
5. What does `EmbeddedChannel` prove and fail to prove in gRPC testing?
6. What conditions should hold before deciding to build a custom RPC protocol on Netty?

You can self-assess by walking through a call from the generated stub down to the socket and back up to the service implementation, naming each layer's responsibilities. If your explanation includes the application manually managing `ByteBuf` or `EventLoopGroup` despite having no custom handler/protocol, check whether the integration is stepping outside the RPC framework's supported APIs.
