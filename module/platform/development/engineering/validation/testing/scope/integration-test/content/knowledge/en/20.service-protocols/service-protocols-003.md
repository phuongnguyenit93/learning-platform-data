# gRPC Services, Protobuf, and How to Verify Status and Metadata

An application might call a Java service directly without issue yet fail when two systems communicate over gRPC: the server returns `Status.INVALID_ARGUMENT` while the client only reads the exception message; the tenant is passed via metadata yet the interceptor never checks authorization; proto3 scalars do not distinguish "unset" from the default value; or a deadline/cancellation lets a transaction finish writing even though the client already gave up. These bugs sit at the **protocol and integration boundary**, not merely inside business algorithms.

**gRPC services, protobuf, and how to verify status and metadata** is about verifying the full contract between client and server: the schema on the wire, method names, requests/responses, status codes, response headers/trailers, error details, deadlines, and streaming. Tests must observe **what a real client receives** and, when the goal is integration, cross-check committed side effects in the database or messaging layer.

This lesson belongs to the **Service Protocols** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module targets integration testing across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to run reliably in CI.

**After this lesson**, you will be able to:

- Read and design `.proto` gRPC contracts with stable services, messages, enums, and field numbers.
- Distinguish protobuf messages, gRPC response status, initial metadata, and trailing metadata.
- Verify status via `io.grpc.Status.Code` rather than inferring from HTTP/2 status or exception text.
- Send and capture metadata through interceptors/stubs, including ASCII and binary keys.
- Use JUnit/grpc-java in-process testing for fast contract checks and real servers/channels to verify the network path.
- Deliberately test deadlines, cancellation, streaming, authentication, and version compatibility.
- Combine real gRPC services with PostgreSQL Testcontainers to verify committed state, error mapping, and CI fixtures.

## 1. gRPC Adds a Contract Layer on Top of HTTP/2

In the common grpc-java architecture, the client invokes a method on a generated stub. Code generated from `.proto` serializes the request into protobuf binary, sends it over HTTP/2 to the gRPC server, the server invokes the handler, and then returns a response or terminates with a gRPC status and metadata.

```mermaid
sequenceDiagram
    participant J as JUnit / gRPC Stub
    participant C as ManagedChannel
    participant N as HTTP/2 Transport
    participant G as Server interceptor
    participant S as CheckoutGrpcService
    participant DB as PostgreSQL
    J->>C: CreateOrder(request)
    C->>N: Serialize protobuf + metadata
    N->>G: RPC /checkout.v1.CheckoutService/CreateOrder
    G->>S: Check auth, tenant, request-id
    S->>DB: Save order in transaction
    DB-->>S: Commit succeeded
    S-->>G: CreateOrderResponse
    G-->>N: Response + gRPC status + metadata
    N-->>C: Deserialize protobuf
    C-->>J: Response or StatusRuntimeException
```

A system may expose both REST/JSON and gRPC, but the two contracts must not be treated as equivalent:

| Characteristic | Typical REST/JSON | Typical gRPC/protobuf |
|---|---|---|
| RPC endpoint | HTTP method + URL | Service/method identified in `.proto` |
| Payload | JSON bytes | Protobuf binary |
| Data types | JSON types + validation | Protobuf field types/presence + validation |
| Success/failure | Usually HTTP status | gRPC `Status.Code` in RPC outcome |
| Metadata | HTTP headers | gRPC metadata (initial/trailing) |
| Streaming | SSE/NDJSON/WebSocket or other | Unary/client-stream/server-stream/bidi-stream |
| Versioning | URL/media type/schema contract | Field numbers, enum values, service/method compatibility |

**Critical point:** gRPC commonly uses HTTP/2 with `:status 200` even when the RPC ends with a business error such as `NOT_FOUND`; the gRPC status lives inside the gRPC protocol, typically carried in trailers. Never write tests checking gRPC errors only via HTTP status 200/404/500. When using gRPC-Web, proxies, or transcoding, test the actual transport path of that setup instead of extrapolating from pure gRPC.

## 2. The Protobuf `.proto` File Is a Contract to Protect

Example contract for an order service:

```proto
syntax = "proto3";

package checkout.v1;

option java_multiple_files = true;
option java_package = "com.example.checkout.grpc";
option java_outer_classname = "CheckoutProto";

service CheckoutService {
  rpc CreateOrder(CreateOrderRequest) returns (CreateOrderResponse);
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
  rpc WatchOrderEvents(WatchOrderRequest) returns (stream OrderEvent);
}

message OrderItem {
  string product_code = 1;
  int32 quantity = 2;
}

message CreateOrderRequest {
  string tenant_id = 1;
  string client_reference = 2;
  repeated OrderItem items = 3;
  optional string idempotency_key = 4;
}

enum OrderState {
  ORDER_STATE_UNSPECIFIED = 0;
  ORDER_STATE_CREATED = 1;
  ORDER_STATE_PAID = 2;
  ORDER_STATE_CANCELLED = 3;
}

message CreateOrderResponse {
  string order_id = 1;
  OrderState state = 2;
}

message GetOrderRequest {
  string tenant_id = 1;
  string order_id = 2;
}

message GetOrderResponse {
  string order_id = 1;
  string tenant_id = 2;
  OrderState state = 3;
}

message WatchOrderRequest {
  string tenant_id = 1;
  string order_id = 2;
}

message OrderEvent {
  string order_id = 1;
  OrderState state = 2;
  string event_id = 3;
}
```

Here `service CheckoutService` defines three methods: two unary and one server-streaming. Generated Java classes and stub names depend on the plugin/codegen version/options; with this illustrative configuration, you typically get `CheckoutServiceGrpc`, `CreateOrderRequest`, `CreateOrderResponse`, and the message classes in the specified Java package.

### 2.1. Field Numbers Matter More Than Java Property Names

Protobuf binary identifies fields primarily by **field number** and wire type, not by Java variable name. For example:

```proto
string tenant_id = 1;
string client_reference = 2;
```

Swapping field numbers `1` and `2` after deployment can cause older clients to misinterpret data even when field names look sensible. Likewise, reusing a deleted number can cause old messages to be decoded with a brand-new meaning.

Practical rules:

- Never renumber or reuse published field numbers.
- Never reuse an enum numeric value that previously had another meaning.
- For removed fields, consider using `reserved` to prevent reusing numbers and names.
- Test compatibility in both directions—old client → new server and new client → old server—when rolling deployments require it.
- Never assume every "wire-compatible" change is **semantically compatible**.

Example:

```proto
message OldCustomer {
  reserved 4, 7 to 9;
  reserved "legacy_code";
  string id = 1;
  string display_name = 2;
}
```

`reserved` prevents newer schemas from reusing retired field numbers/names, avoiding corruption of historical data.

### 2.2. Proto3 Default Scalars and Presence

For standard proto3 scalars such as `string tenant_id = 1`, the generated getter may return `""` when the field did not appear on the wire. If a client explicitly sends `tenant_id: ""` versus omitting the field, reading `getTenantId()` under implicit presence cannot distinguish the two cases.

With:

```proto
optional string idempotency_key = 4;
```

the generated API can provide `hasIdempotencyKey()` to check whether the field was explicitly set.

| Field Type | When Unset | Watch Out For |
|---|---|---|
| `string` proto3 implicit presence | `""` | Getter alone cannot distinguish absent from explicit empty |
| `int32` proto3 implicit presence | `0` | Implicit presence cannot distinguish absent from explicit zero |
| `bool` proto3 implicit presence | `false` | Cannot distinguish absent from explicit false |
| `optional string` | Presence checkable via `has...()` | Ideal when API must distinguish absent vs. empty |
| Message field | Has field presence | Check `has...()` instead of inspecting default instance alone |
| `oneof` | One choice set or none | Check `get...Case()` and conflict semantics |
| `repeated` | Empty list | No null-element semantics |
| Enum | Numeric default is 0 | Define `UNSPECIFIED=0` clearly |

When `quantity = 0` is invalid, domain/protobuf validation is required; the protobuf parser **does not automatically treat zero as an error**. Use `UNSPECIFIED = 0` for enums and explicitly reject it if invalid.

### 2.3. `oneof` and Ambiguous Inputs

```proto
message PaymentTarget {
  oneof target {
    string card_token = 1;
    string wallet_id = 2;
  }
}
```

Generated APIs can tell which option is set. However, do not use `oneof` as an excuse to skip other validation such as empty tokens, no option selected, or an option forbidden by user permissions. Tests must cover empty, valid, invalid, and business-specific variants.

## 3. Binary Protobuf and JSON Mapping Are Not Identical

Protobuf binary does not transmit a JSON object with keys `tenant_id`/`client_reference`. In proto3, JSON mapping follows its own conventions (typically lowerCamel names like `tenantId`, `clientReference` unless overridden by options), whereas the binary payload relies on field numbers.

This affects how assertions are written:

- For pure gRPC, tests send generated protobuf messages through a stub.
- For REST ↔ gRPC transcoding, **dedicated tests are required** for JSON mapping, HTTP paths, and status translation.
- Never use Jackson DTO naming strategies to infer protobuf JSON mapping field names.
- Never use raw serialized byte snapshots as brittle assertions unless the contract mandates identical bytes; Protobuf encoding rules and serialization order can vary when unknown fields/options are added.
- For `string` on the wire, protobuf uses UTF-8 per protobuf encoding rules; test Vietnamese text through serialize/parse.
- Unknown fields may be preserved along many binary paths, but never assume every gateway/JSON conversion preserves them; test the specific transformation boundaries.

### 3.1. Protobuf Round-Trip Test

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ProtobufRoundTripTest {
    @Test
    void keepsVietnameseTextAndOptionalPresence() throws Exception {
        CreateOrderRequest original = CreateOrderRequest.newBuilder()
            .setTenantId("tenant-vi")
            .setClientReference("Đơn hàng của Ánh ☕")
            .addItems(
                OrderItem.newBuilder()
                    .setProductCode("sach-tieng-viet")
                    .setQuantity(2)
                    .build()
            )
            .setIdempotencyKey("idem-123")
            .build();

        byte[] encoded = original.toByteArray();
        CreateOrderRequest decoded =
            CreateOrderRequest.parseFrom(encoded);

        assertThat(decoded.getClientReference())
            .isEqualTo("Đơn hàng của Ánh ☕");
        assertThat(decoded.getItemsCount()).isEqualTo(1);
        assertThat(decoded.getItems(0).getQuantity()).isEqualTo(2);
        assertThat(decoded.hasIdempotencyKey()).isTrue();
        assertThat(decoded.getIdempotencyKey())
            .isEqualTo("idem-123");
    }

    @Test
    void distinguishesMissingOptionalFromExplicitEmpty() {
        CreateOrderRequest absent = CreateOrderRequest.newBuilder()
            .build();
        CreateOrderRequest empty = CreateOrderRequest.newBuilder()
            .setIdempotencyKey("")
            .build();

        assertThat(absent.hasIdempotencyKey()).isFalse();
        assertThat(empty.hasIdempotencyKey()).isTrue();
        assertThat(empty.getIdempotencyKey()).isEmpty();
    }
}
```

The test above verifies generated protobuf encoding/decoding. It **does not** start a gRPC server, verify status codes, verify transport, or prove the database stored anything.

## 4. Four RPC Types and Their Testing Implications

| RPC Type | Proto Syntax | Behavior to Verify |
|---|---|---|
| Unary | `rpc Get(Request) returns (Response);` | Single response or terminal error |
| Server streaming | `rpc Watch(Request) returns (stream Event);` | Event count/ordering, terminal status, cancellation |
| Client streaming | `rpc Upload(stream Item) returns (Summary);` | Server receives multiple inputs, aggregates, and returns result |
| Bidirectional streaming | `rpc Chat(stream Message) returns (stream Message);` | Independent send/receive streams, flow control, half-close, cancellation |

With a Java unary blocking stub, the method returns a message or throws `StatusRuntimeException`. With an async stub, requests and responses flow through `StreamObserver`.

### 4.1. Do Not Use `Thread.sleep` to "Wait for a Stream"

For streaming, tests must synchronize via `CountDownLatch`, `CompletableFuture`, bounded queues, or appropriate Reactor publisher bridges:

- Assert which items arrived, in order **within the same stream** when required by contract.
- Assert `onCompleted()` or `onError(...)` along the expected termination path.
- Set finite timeouts to prevent CI hangs.
- Explicitly cancel long-lived server streams designed to stay open.
- Shut down producers/servers after the test.
- Never assume global ordering across **two independent streams**.

### 4.2. gRPC Does Not Mean Every Java Call Is Async

A blocking stub blocks the caller thread until the unary response arrives. An async stub communicates via callbacks. A future stub returns a future for supported RPCs. A test using a blocking stub still exercises real gRPC when its channel connects to a real server; conversely, a test invoking the service implementation directly does not test HTTP/2 or protobuf transport.

## 5. gRPC Status: The Termination Contract of an RPC

An RPC completes successfully with `Status.Code.OK`. On failure, grpc-java exposes errors via `Status` or `StatusRuntimeException` on the client. Common codes:

| gRPC Status | Common Meaning | Business Example |
|---|---|---|
| `OK` | Success | Order created and response received |
| `INVALID_ARGUMENT` | Request has invalid parameters regardless of current state | `quantity <= 0` |
| `NOT_FOUND` | Resource does not exist | Order ID not found |
| `ALREADY_EXISTS` | Resource already exists | Duplicate business key during creation |
| `FAILED_PRECONDITION` | System/resource state does not allow the operation | Paying a cancelled order |
| `OUT_OF_RANGE` | Index/range outside valid contract bounds | Cursor out of bounds |
| `UNAUTHENTICATED` | Missing or invalid authentication credentials | No valid token |
| `PERMISSION_DENIED` | Identity known but action not permitted | Tenant A accessing tenant B's order |
| `RESOURCE_EXHAUSTED` | Quota/limit exceeded | Rate limit or quota enforced |
| `DEADLINE_EXCEEDED` | Client deadline not met | DB/network did not finish in time |
| `CANCELLED` | RPC cancelled | Client explicitly cancelled stream |
| `UNAVAILABLE` | Service temporarily unable to serve | Server/network dependency unavailable |
| `INTERNAL` | Unexpected internal error | Bug/exception outside the contract |
| `DATA_LOSS` | Severe data corruption/loss | Genuine integrity failure |
| `UNKNOWN` | Unmapped error | Unclassified error/cause |

Several codes have specialized semantics—for example, `ABORTED` for aborted operations often due to concurrency conflicts; `UNIMPLEMENTED` for unsupported RPCs; `UNAVAILABLE` is often a retry candidate **if** business semantics allow it. Never retry every non-OK status automatically, especially write operations without idempotency keys.

### 5.1. Avoid Arbitrary Status Mapping Based on HTTP Conventions

There is no mandatory rule saying "HTTP 409 → gRPC ABORTED" in every domain. Define the domain contract:

- Duplicate resource on create: `ALREADY_EXISTS` may fit.
- Order state forbids updates: `FAILED_PRECONDITION`.
- Transaction conflict retryable at a higher level: `ABORTED` per matching semantics.
- Missing credentials: `UNAUTHENTICATED`; authenticated without permission: `PERMISSION_DENIED`.

Tests should assert the exact `Status.Code` for the contract, not just "call threw an exception".

### 5.2. HTTP/2 `:status` Does Not Replace `grpc-status`

gRPC status usually travels in initial/trailing metadata on HTTP/2 (trailers or trailers-only). A proxy may report HTTP 200 alongside gRPC `NOT_FOUND`; or transport may fail before a reliable status arrives. In grpc-java, assert with:

```java
StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> blockingStub.getOrder(request)
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.NOT_FOUND);
```

Do not guess gRPC status from HTTP status, exception strings, or logs. An error response normally **has no** regular `GetOrderResponse` to inspect further.

## 6. Status Code, Description, Trailers, and Exception Cause

`Status` holds a code, optional description, and internal Java cause. `StatusRuntimeException` wraps `Status` and can carry trailing `Metadata`.

```java
Metadata trailers = new Metadata();

Metadata.Key<String> errorCodeKey = Metadata.Key.of(
    "x-error-code",
    Metadata.ASCII_STRING_MARSHALLER
);

trailers.put(errorCodeKey, "ORDER_NOT_FOUND");

responseObserver.onError(
    Status.NOT_FOUND
        .withDescription("Order does not exist")
        .asRuntimeException(trailers)
);
```

Client test:

```java
StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> blockingStub.getOrder(request)
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.NOT_FOUND);

Metadata trailers = error.getTrailers();
assertThat(trailers).isNotNull();
assertThat(trailers.get(errorCodeKey))
    .isEqualTo("ORDER_NOT_FOUND");
```

Assumes `blockingStub` is a generated blocking stub connected to a server implementing the behavior above.

**What should be asserted stably:**

- Exact `Status.Code`.
- Machine-readable error code in trailers or rich error details if published in the contract.
- Correlation metadata fields such as `x-request-id` when required by contract.
- No contract-violating side effects in DB/broker.

**What should not be asserted brittlely:** the entire status description as a specific English sentence, Java stack traces, JDBC driver messages, or unspecified metadata ordering.

### 6.1. Do Not Leak Internal Exceptions via Status Descriptions

The server should never use `Status.INTERNAL.withDescription(exception.toString())` and leak SQL, credentials, or PII. Public descriptions must be safe messages; diagnostic details belong in internal logs tied to a correlation ID. Tests can assert that error responses **do not** contain connection URLs, tokens, or stack traces when required by security.

## 7. Metadata: Headers, Trailers, and Key Formatting

gRPC metadata is a set of key/value pairs carried alongside an RPC, commonly used for authentication, correlation IDs, tracing, feature flags, and error details.

| Type | Timing | Example Usage |
|---|---|---|
| Request metadata | Sent by client before messages | `authorization`, `x-request-id` |
| Initial response metadata | Sent by server before response messages or before close | `x-server-version`, `x-request-id` |
| Trailing metadata | Sent by server at RPC completion | `grpc-status`, error code, quota info |
| Binary metadata | Byte values, key ending in `-bin` | Opaque binary context per contract |

gRPC metadata keys follow ASCII lowercase conventions and syntactic constraints. Application-defined keys must not use the `grpc-` prefix, which is reserved for protocol internals. Binary metadata keys must have the `-bin` suffix to use a binary marshaller.

```java
Metadata.Key<String> REQUEST_ID = Metadata.Key.of(
    "x-request-id",
    Metadata.ASCII_STRING_MARSHALLER
);

Metadata.Key<byte[]> DEBUG_CONTEXT = Metadata.Key.of(
    "x-debug-context-bin",
    Metadata.BINARY_BYTE_MARSHALLER
);
```

**Do not treat metadata as a "second request body".** It fits cross-cutting context and should not carry large business objects, sensitive secrets, or unnecessary PII; HTTP/2/gRPC header size limits can cause RPCs to fail if metadata grows too large.

### 7.1. Metadata Can Contain Multiple Values for the Same Key

A key can appear multiple times. APIs reading a single value versus all values have different semantics. If the contract forbids multiple `x-request-id` or identity metadata entries, define duplicate handling (reject/normalize) explicitly instead of arbitrarily picking the first or last entry unchecked.

### 7.2. Do Not Treat `x-tenant-id` as Proof of Authentication

Client-supplied headers/metadata are **untrusted until authenticated and authorized**. A test passing `x-tenant-id: tenant-A` does not prove the caller has permission on tenant A. The server must validate credentials and authorization policies; tests should cover missing credentials, invalid credentials, valid users on another tenant, and authorized users.

## 8. How Deadlines, Cancellation, and Retries Affect the Contract

In grpc-java, a deadline can be attached to a stub:

```java
CheckoutServiceGrpc.CheckoutServiceBlockingStub limited =
    blockingStub.withDeadlineAfter(3, TimeUnit.SECONDS);

CreateOrderResponse response = limited.createOrder(request);
```

A deadline is the time budget for the RPC. If the RPC does not finish before the deadline, the client may observe `DEADLINE_EXCEEDED`. This **does not automatically prove** the server rolled back every change: the server may have committed to the DB before the response reached the client, or downstream I/O may already have caused side effects.

### 8.1. Do Not Unconditionally Retry Creates After a Timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC Service
    participant DB as PostgreSQL
    C->>S: CreateOrder(idem-123)
    S->>DB: INSERT + COMMIT order
    DB-->>S: Success
    Note over C: Deadline expires before response arrives
    C-->>C: DEADLINE_EXCEEDED
    C->>S: Retry CreateOrder(idem-123)
    S->>DB: Lookup by idempotency key
    DB-->>S: Return already-created order
    S-->>C: Same logical result
```

Retry tests must use the **same** logical idempotency key within a scenario, and **distinct** keys across tests/workers. The expected result depends on the contract: the server may return the same response or a code indicating the request was already executed; what matters is avoiding duplicate side effects.

### 8.2. Cancellation Is Not Transaction Rollback

When a client cancels a call or a deadline elapses, `Context.current().isCancelled()` on the server may update. Yet code that already committed to the DB will not roll back automatically upon cancellation. When testing cancellation:

1. Trigger cancellation in the client in a controlled way.
2. Wait for protocol cancellation callbacks/state.
3. Assert appropriate stream/resource cleanup.
4. Query committed DB/outbox state if required by business rules.
5. Never infer from a `CANCELLED` exception that all side effects were undone.

## 9. Choosing the Test Layer Matching Your Goal

| Layer | Tools | What It Proves | What It Does Not Prove |
|---|---|---|---|
| Proto round-trip | Generated protobuf classes/JUnit | Binary encode/decode, presence | RPC/status/transport |
| Service logic unit | Call domain service with mocks | Business validation and mapping | gRPC interceptors, HTTP/2 |
| gRPC in-process | `InProcessServerBuilder` and in-process channel | Generated stub → gRPC service, status, metadata | Real socket, TLS, proxy, network |
| Local network gRPC | `ServerBuilder`/Netty + `ManagedChannel` | Local HTTP/2 transport, protobuf, status | Deployment ingress/TLS if plaintext |
| Application integration | Spring Boot + gRPC server + PostgreSQL Testcontainers | RPC → real service → DB/commit | Broker if not wired |
| Messaging integration | PostgreSQL outbox + broker/consumer | Event publication, retry/idempotency | External deployment config if untested |
| Deployment smoke | Running environment + client | Real credentials, proxy/LB, TLS/ALPN | All business edge cases |

There is no need to start PostgreSQL just to verify every `Status.INVALID_ARGUMENT` caused by a missing protobuf request field when validation happens purely at the gRPC layer. Conversely, an in-process test with a fake service cannot claim database transactions were tested.

## 10. Preparing grpc-java, Code Generation, and Test Dependencies

In Java projects, protobuf/gRPC classes are typically generated from `.proto` files using the Protobuf compiler (`protoc`) and gRPC Java plugin. The Gradle/Maven plugin must generate sources **before** compiling classes that reference `CheckoutServiceGrpc`.

Example dependencies in Gradle Kotlin DSL with compatible BOM/version management:

```kotlin
dependencies {
    implementation("io.grpc:grpc-protobuf")
    implementation("io.grpc:grpc-stub")

    // Transport running HTTP/2 server/client via Netty:
    runtimeOnly("io.grpc:grpc-netty-shaded")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.grpc:grpc-testing")
    testImplementation("io.grpc:grpc-inprocess")

    // Only needed for real-database tests:
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

This is a **dependency skeleton**; it does not replace the project's Protobuf Gradle plugin configuration (`protoc` and `protoc-gen-grpc-java`), gRPC BOM, plugin versions, or Java/Netty runtime. Never mix grpc-core, grpc-stub, grpc-protobuf, codegen plugins, and transports from incompatible versions. With Spring Boot, align dependency management and Testcontainers/Google protobuf runtime versions together.

### 10.1. Minimal Useful Imports

```java
import io.grpc.ManagedChannel;
import io.grpc.Server;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.Metadata;

import io.grpc.inprocess.InProcessChannelBuilder;
import io.grpc.inprocess.InProcessServerBuilder;
import io.grpc.stub.StreamObserver;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
```

The code examples below assume the `.proto` file from Section 2 was generated into the proper Java package. Service classes, DTOs, annotations, and repositories are examples for learners to integrate into a real project structure, **not** a single standalone compilable file without generated sources and configuration.

## 11. Testing Unary RPCs with In-Process gRPC

`InProcessServerBuilder` and `InProcessChannelBuilder` use an in-process transport, letting tests run generated stubs and server handlers through the gRPC runtime without opening TCP sockets. This gives fast feedback for verifying method dispatch, protobuf messages, status/metadata, and interceptor logic.

Example test service extending the generated base class directly:

```java
import io.grpc.Metadata;
import io.grpc.Status;
import io.grpc.stub.StreamObserver;

final class FakeCheckoutGrpcService
        extends CheckoutServiceGrpc.CheckoutServiceImplBase {

    private static final Metadata.Key<String> ERROR_CODE =
        Metadata.Key.of(
            "x-error-code",
            Metadata.ASCII_STRING_MARSHALLER
        );

    @Override
    public void createOrder(
            CreateOrderRequest request,
            StreamObserver<CreateOrderResponse> observer) {

        if (!request.hasIdempotencyKey()
                || request.getIdempotencyKey().isBlank()) {
            Metadata trailers = new Metadata();
            trailers.put(ERROR_CODE, "MISSING_IDEMPOTENCY_KEY");

            observer.onError(
                Status.INVALID_ARGUMENT
                    .withDescription("Idempotency key required")
                    .asRuntimeException(trailers)
            );
            return;
        }

        if (request.getItemsCount() == 0
                || request.getItemsList().stream()
                    .anyMatch(item -> item.getQuantity() <= 0)) {
            Metadata trailers = new Metadata();
            trailers.put(ERROR_CODE, "INVALID_ORDER_ITEMS");

            observer.onError(
                Status.INVALID_ARGUMENT
                    .withDescription("Invalid items")
                    .asRuntimeException(trailers)
            );
            return;
        }

        observer.onNext(
            CreateOrderResponse.newBuilder()
                .setOrderId("order-created-in-test")
                .setState(OrderState.ORDER_STATE_CREATED)
                .build()
        );
        observer.onCompleted();
    }

    @Override
    public void getOrder(
            GetOrderRequest request,
            StreamObserver<GetOrderResponse> observer) {

        if (!request.getOrderId().equals("order-1")) {
            Metadata trailers = new Metadata();
            trailers.put(ERROR_CODE, "ORDER_NOT_FOUND");

            observer.onError(
                Status.NOT_FOUND
                    .withDescription("Order does not exist")
                    .asRuntimeException(trailers)
            );
            return;
        }

        observer.onNext(
            GetOrderResponse.newBuilder()
                .setOrderId("order-1")
                .setTenantId(request.getTenantId())
                .setState(OrderState.ORDER_STATE_CREATED)
                .build()
        );
        observer.onCompleted();
    }
}
```

This is a fake gRPC service honoring the **real gRPC contract** without connecting to a DB, intentionally keeping simple in-memory behavior. It suits testing status/metadata/serialization at the protocol layer, not proving persistence.

### 11.1. JUnit Jupiter Lifecycle for an In-Process Server

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

import io.grpc.ManagedChannel;
import io.grpc.Metadata;
import io.grpc.Server;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.inprocess.InProcessChannelBuilder;
import io.grpc.inprocess.InProcessServerBuilder;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutGrpcInProcessTest {

    private Server server;
    private ManagedChannel channel;
    private CheckoutServiceGrpc.CheckoutServiceBlockingStub stub;

    @BeforeEach
    void start() throws IOException {
        String name = InProcessServerBuilder.generateName();

        server = InProcessServerBuilder.forName(name)
            .directExecutor()
            .addService(new FakeCheckoutGrpcService())
            .build()
            .start();

        channel = InProcessChannelBuilder.forName(name)
            .directExecutor()
            .build();

        stub = CheckoutServiceGrpc.newBlockingStub(channel)
            .withDeadlineAfter(3, TimeUnit.SECONDS);
    }

    @AfterEach
    void stop() throws InterruptedException {
        if (channel != null) {
            channel.shutdownNow();
            channel.awaitTermination(3, TimeUnit.SECONDS);
        }
        if (server != null) {
            server.shutdownNow();
            server.awaitTermination(3, TimeUnit.SECONDS);
        }
    }

    @Test
    void validRequestReturnsCreatedStatusAndResponse() {
        CreateOrderRequest request = CreateOrderRequest.newBuilder()
            .setTenantId("tenant-A")
            .setClientReference("ref-100")
            .setIdempotencyKey("idem-100")
            .addItems(
                OrderItem.newBuilder()
                    .setProductCode("book-1")
                    .setQuantity(2)
                    .build()
            )
            .build();

        CreateOrderResponse response = stub.createOrder(request);

        assertThat(response.getOrderId())
            .isEqualTo("order-created-in-test");
        assertThat(response.getState())
            .isEqualTo(OrderState.ORDER_STATE_CREATED);
    }

    @Test
    void missingIdempotencyKeyUsesInvalidArgumentAndErrorTrailer() {
        CreateOrderRequest request = CreateOrderRequest.newBuilder()
            .setTenantId("tenant-A")
            .addItems(
                OrderItem.newBuilder()
                    .setProductCode("book-1")
                    .setQuantity(1)
                    .build()
            )
            .build();

        StatusRuntimeException error = assertThrows(
            StatusRuntimeException.class,
            () -> stub.createOrder(request)
        );

        assertThat(error.getStatus().getCode())
            .isEqualTo(Status.Code.INVALID_ARGUMENT);

        Metadata.Key<String> codeKey = Metadata.Key.of(
            "x-error-code",
            Metadata.ASCII_STRING_MARSHALLER
        );

        assertThat(error.getTrailers()).isNotNull();
        assertThat(error.getTrailers().get(codeKey))
            .isEqualTo("MISSING_IDEMPOTENCY_KEY");
    }

    @Test
    void missingOrderReturnsNotFound() {
        GetOrderRequest request = GetOrderRequest.newBuilder()
            .setTenantId("tenant-A")
            .setOrderId("no-such-order")
            .build();

        StatusRuntimeException error = assertThrows(
            StatusRuntimeException.class,
            () -> stub.getOrder(request)
        );

        assertThat(error.getStatus().getCode())
            .isEqualTo(Status.Code.NOT_FOUND);
    }
}
```

**What was verified:** the generated stub sends requests to the gRPC service, the server emits responses or errors, the client observes the right status/trailers, and protobuf messages traverse the in-process transport accurately.

**What was not verified:** HTTP/2 sockets, TLS, proxies/load balancers, database transactions, and messaging. `directExecutor()` keeps tests simple, yet does not simulate real thread pools, scheduling, or network behavior; when testing timing/streaming/concurrency, use an appropriate executor and lifecycle.

### 11.2. Avoiding Artificial `Status.OK` Checks on Error-Free Unary Responses

With a blocking stub, receiving a valid response from a unary RPC means the client observed a successful RPC under normal grpc-java behavior; do not construct a fake status object just to assert `Status.OK` in a unit test. When you want to observe status/trailers **directly**, capture trailing metadata via a client interceptor or use the low-level async client call API if required by contract.

## 12. Testing Request Metadata Flowing Through Stubs and Server Interceptors

Initial request metadata should not be hardcoded inside proto messages when it represents correlation or authentication context. In grpc-java, metadata can be attached to a stub via a client interceptor.

### 12.1. Sending ASCII Metadata

```java
import io.grpc.Metadata;
import io.grpc.stub.MetadataUtils;

Metadata.Key<String> REQUEST_ID = Metadata.Key.of(
    "x-request-id",
    Metadata.ASCII_STRING_MARSHALLER
);

Metadata outgoing = new Metadata();
outgoing.put(REQUEST_ID, "it-request-123");

CheckoutServiceGrpc.CheckoutServiceBlockingStub withHeaders =
    stub.withInterceptors(
        MetadataUtils.newAttachHeadersInterceptor(outgoing)
    );

CreateOrderResponse response = withHeaders.createOrder(request);
```

`request` must satisfy the validation in `CreateOrderRequest` from the earlier example. `newAttachHeadersInterceptor` is a handy test helper, while production code typically attaches tracing/auth using a `ClientInterceptor`, `CallCredentials`, or framework integration.

**Note:** this is self-declared client metadata. Sending `x-request-id` only enables correlation; it does not prove the server used it. Assertions belong in the server interceptor or response metadata.

### 12.2. Server Interceptor Reading Request ID

```java
import io.grpc.ForwardingServerCall;
import io.grpc.Metadata;
import io.grpc.ServerCall;
import io.grpc.ServerCallHandler;
import io.grpc.ServerInterceptor;
import io.grpc.Status;

final class RequestIdInterceptor implements ServerInterceptor {

    static final Metadata.Key<String> REQUEST_ID =
        Metadata.Key.of(
            "x-request-id",
            Metadata.ASCII_STRING_MARSHALLER
        );

    @Override
    public <ReqT, RespT> ServerCall.Listener<ReqT> interceptCall(
            ServerCall<ReqT, RespT> call,
            Metadata headers,
            ServerCallHandler<ReqT, RespT> next) {

        String requestId = headers.get(REQUEST_ID);

        if (requestId == null || requestId.isBlank()) {
            call.close(
                Status.INVALID_ARGUMENT.withDescription(
                    "Missing x-request-id"
                ),
                new Metadata()
            );
            return new ServerCall.Listener<ReqT>() {};
        }

        ServerCall<ReqT, RespT> wrapped =
            new ForwardingServerCall.SimpleForwardingServerCall<>(call) {

                @Override
                public void sendHeaders(Metadata responseHeaders) {
                    responseHeaders.put(REQUEST_ID, requestId);
                    super.sendHeaders(responseHeaders);
                }

                @Override
                public void close(Status status, Metadata trailers) {
                    trailers.put(REQUEST_ID, requestId);
                    super.close(status, trailers);
                }
            };

        return next.startCall(wrapped, headers);
    }
}
```

This is a correlation ID illustrative interceptor, **not an authentication interceptor**. It checks that the header is present and echoes it back. In production, do not unconditionally echo sensitive metadata from clients; echo only designed keys after safe validation.

Attaching the interceptor to the service in tests:

```java
server = InProcessServerBuilder.forName(name)
    .directExecutor()
    .addService(
        ServerInterceptors.intercept(
            new FakeCheckoutGrpcService(),
            new RequestIdInterceptor()
        )
    )
    .build()
    .start();
```

`ServerInterceptors.intercept(...)` builds an intercepted service definition. When stacking multiple interceptors for auth, tracing, and exception translation, application order can affect outcomes; verify the actual ordering in tests.

### 12.3. Capturing Initial Headers and Trailers on the Client

```java
import java.util.concurrent.atomic.AtomicReference;

import io.grpc.Channel;
import io.grpc.ClientInterceptors;
import io.grpc.Metadata;
import io.grpc.stub.MetadataUtils;

AtomicReference<Metadata> responseHeaders =
    new AtomicReference<>();
AtomicReference<Metadata> responseTrailers =
    new AtomicReference<>();

Metadata outgoing = new Metadata();
outgoing.put(RequestIdInterceptor.REQUEST_ID, "it-123");

Channel decoratedChannel = ClientInterceptors.intercept(
    channel,
    MetadataUtils.newAttachHeadersInterceptor(outgoing),
    MetadataUtils.newCaptureMetadataInterceptor(
        responseHeaders,
        responseTrailers
    )
);

CheckoutServiceGrpc.CheckoutServiceBlockingStub decoratedStub =
    CheckoutServiceGrpc.newBlockingStub(decoratedChannel)
        .withDeadlineAfter(3, TimeUnit.SECONDS);

CreateOrderResponse result = decoratedStub.createOrder(
    validRequest
);

assertThat(result.getOrderId()).isNotBlank();

assertThat(responseHeaders.get()).isNotNull();
assertThat(responseHeaders.get().get(
    RequestIdInterceptor.REQUEST_ID
)).isEqualTo("it-123");

assertThat(responseTrailers.get()).isNotNull();
assertThat(responseTrailers.get().get(
    RequestIdInterceptor.REQUEST_ID
)).isEqualTo("it-123");
```

This snippet assumes the server has `RequestIdInterceptor` registered as above and `validRequest` satisfies `FakeCheckoutGrpcService`. `MetadataUtils.newCaptureMetadataInterceptor` is available in compatible grpc-java versions; capturing both metadata objects via `AtomicReference` within the same test applies only to the single observed call. If the same interceptor is reused across **concurrent calls**, shared references can be overwritten; capture per call or use a correlation-aware client interceptor.

### 12.4. Metadata Returned on Errors

When the server invokes `onError(Status.NOT_FOUND.asRuntimeException(trailers))`, the client catches `StatusRuntimeException` and calls `getTrailers()`. You can capture metadata with an interceptor, though for simple error trailers `getTrailers()` is usually sufficient.

Do not assert that initial response metadata is always present: errors from interceptors/auth can close the call before the server sends initial headers, or transport can fail before headers arrive. Contracts should distinguish fields **mandatory even on errors** from those sent only on success.

## 13. Testing Binary Metadata and Size/Encoding

ASCII gRPC metadata differs from protobuf strings; binary metadata uses `-bin`:

```java
Metadata.Key<byte[]> CONTEXT_KEY = Metadata.Key.of(
    "x-context-bin",
    Metadata.BINARY_BYTE_MARSHALLER
);

byte[] bytes = new byte[] { 1, 2, 3, 4 };

Metadata requestMetadata = new Metadata();
requestMetadata.put(CONTEXT_KEY, bytes);

assertThat(requestMetadata.get(CONTEXT_KEY))
    .containsExactly(1, 2, 3, 4);
```

The snippet above only tests a local `Metadata` object; to test real transport, attach it to a stub and assert the server receives the exact bytes in an interceptor. Do not manually base64-encode a second time when the library already handles gRPC binary metadata wire representation; likewise, do not treat ASCII metadata as safe for arbitrary Unicode or binary data.

### 13.1. Metadata Has Size Limits

HTTP/2/gRPC servers typically enforce header metadata size limits; specifics depend on transport/proxy/configuration. Sending a large JSON payload inside `x-debug-context` can cause the RPC to fail before reaching business logic. Tests should check limits and error reporting at the appropriate layer when required by policy, without printing huge payloads into CI logs.

### 13.2. Request IDs Should Not Carry Sensitive Data

A correlation ID should be a short token free of PII with a controlled format. Avoid using email addresses, account numbers, or session tokens as metadata keys/values solely for logging convenience. When sending `authorization`, use TLS/appropriate transport and apply log redaction.

## 14. Testing Auth and Tenant Metadata via Server Interceptors

Some systems pass tokens in `authorization`; an interceptor verifies the token, extracts the principal, and attaches the identity to the gRPC `Context` for handlers.

Rules:

- Never assume `x-tenant-id` proves the user belongs to that tenant.
- Distinguish `UNAUTHENTICATED` (missing/invalid identity) from `PERMISSION_DENIED` (valid identity without authorization).
- In-process tests can attach a fake authentication verifier to test policy; real integration tests should use a realistic verifier/credential chain.
- Never log raw Bearer tokens or secrets in metadata dumps.
- If authentication occurs at a gateway, run a test **through the real gateway** to guard that path rather than calling only the in-process server.

### 14.1. Attaching the Principal to Context

Conceptual interceptor example:

```java
static final Context.Key<String> PRINCIPAL =
    Context.key("authenticated-principal");

@Override
public <ReqT, RespT> ServerCall.Listener<ReqT> interceptCall(
        ServerCall<ReqT, RespT> call,
        Metadata headers,
        ServerCallHandler<ReqT, RespT> next) {

    String token = headers.get(AUTHORIZATION_KEY);

    String principal = authVerifier.verifyAndExtractPrincipal(token);

    if (principal == null) {
        call.close(
            Status.UNAUTHENTICATED.withDescription(
                "Invalid credentials"
            ),
            new Metadata()
        );
        return new ServerCall.Listener<ReqT>() {};
    }

    Context context = Context.current()
        .withValue(PRINCIPAL, principal);

    return Contexts.interceptCall(
        context, call, headers, next
    );
}
```

This is **illustrative pseudocode**: `AUTHORIZATION_KEY` and `authVerifier` must be declared/injected safely, verification exceptions must be caught/mapped to `UNAUTHENTICATED` without leaking stack traces, and token validation must verify expiration/signature/issuer/audience/permissions per system requirements.

Tests should assert that the identity reaches the handler, tenant permissions are enforced at the real boundary, and rejected clients receive no sensitive information.

### 14.2. Minimum Auth/Status Matrix

| Input | Server Behavior | Expected Status |
|---|---|---|
| No credentials | Business operation not executed | `UNAUTHENTICATED` |
| Invalid signature / expired token | Sensitive data not read | `UNAUTHENTICATED` |
| Valid token, no tenant permission | Other tenant resources not leaked | `PERMISSION_DENIED` or matching policy |
| Valid token, order belongs to tenant | Returns response and audits per contract | `OK` |
| Valid token, order does not exist | No extra information leaked | `NOT_FOUND` |
| Missing request ID when required by policy | Clear error returned | `INVALID_ARGUMENT` or contract equivalent |

Do not turn an auth test into a network/TLS claim when the verifier is mocked, and do not claim JWT signatures were tested if a mock verifier unconditionally returns a principal.

## 15. Mapping Service and Database Exceptions to gRPC Status

A well-designed gRPC adapter never lets internal exceptions leak as arbitrary statuses. For example:

| Internal Failure | Expected Contract Status | Extra Checks |
|---|---|---|
| Validation failure | `INVALID_ARGUMENT` | Public error details/trailers |
| Order not found | `NOT_FOUND` | Do not leak cross-tenant existence |
| Business key already exists | `ALREADY_EXISTS` | Idempotent behavior per policy |
| Cancelled order cannot be paid | `FAILED_PRECONDITION` | Committed state unchanged |
| Optimistic concurrency conflict | `ABORTED` or `FAILED_PRECONDITION` per semantics | Retry policy uses idempotency |
| PostgreSQL temporarily unavailable | `UNAVAILABLE` or specified status | No lost/duplicate transactions |
| Unexpected bug | `INTERNAL` | No SQL/stack trace leaked |

Example adapter handling domain errors:

```java
try {
    Order order = orderService.create(request);

    observer.onNext(toResponse(order));
    observer.onCompleted();
} catch (InvalidOrderException ex) {
    observer.onError(
        Status.INVALID_ARGUMENT
            .withDescription("Invalid order request")
            .asRuntimeException()
    );
} catch (OrderConflictException ex) {
    observer.onError(
        Status.ALREADY_EXISTS
            .withDescription("Order reference already exists")
            .asRuntimeException()
    );
} catch (Exception ex) {
    log.error("CreateOrder failed; requestId={}", requestId, ex);
    observer.onError(
        Status.INTERNAL
            .withDescription("Internal service error")
            .asRuntimeException()
    );
}
```

This is an illustrative skeleton; real code should centralize error mapping at a designated boundary, keep domain exception types and gRPC statuses stable, and never call both `onError` and `onCompleted` on the same call. Never catch a database failure and return `OK`/an empty response unless fallback behavior is an explicit contract.

### 15.1. Verifying No Side Effects on Invalid Requests

A gRPC test:

```java
StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> stub.createOrder(
        CreateOrderRequest.newBuilder()
            .setTenantId(tenantId)
            .setClientReference(ref)
            .build()
    )
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.INVALID_ARGUMENT);
```

When the goal is RPC-to-DB integration, also check:

```java
Long committedRows = jdbc.queryForObject(
    "SELECT COUNT(*) FROM purchase_orders "
        + "WHERE tenant_id = ? AND external_ref = ?",
    Long.class,
    tenantId,
    ref
);

assertThat(committedRows).isZero();
```

Never assert only the client error; the server might have written partial data before mapping the exception. Querying committed state outside the failing transaction verifies side effects per contract.

## 16. Testing Server Streaming: onNext, Terminal Signals, and Cancellation

Suppose `WatchOrderEvents` emits `OrderEvent` items either continuously or finitely. With an async stub and `StreamObserver`, tests can collect items and wait with a bounded timeout for the terminal signal.

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

List<OrderEvent> events = new CopyOnWriteArrayList<>();
AtomicReference<Throwable> terminalError =
    new AtomicReference<>();
CountDownLatch terminal = new CountDownLatch(1);

CheckoutServiceGrpc.CheckoutServiceStub async =
    CheckoutServiceGrpc.newStub(channel)
        .withDeadlineAfter(3, TimeUnit.SECONDS);

async.watchOrderEvents(
    WatchOrderRequest.newBuilder()
        .setTenantId("tenant-A")
        .setOrderId("order-1")
        .build(),
    new StreamObserver<OrderEvent>() {
        @Override
        public void onNext(OrderEvent event) {
            events.add(event);
        }

        @Override
        public void onError(Throwable error) {
            terminalError.set(error);
            terminal.countDown();
        }

        @Override
        public void onCompleted() {
            terminal.countDown();
        }
    }
);

assertThat(terminal.await(3, TimeUnit.SECONDS)).isTrue();
assertThat(terminalError.get()).isNull();
assertThat(events).hasSize(2);
assertThat(events.get(0).getState())
    .isEqualTo(OrderState.ORDER_STATE_CREATED);
assertThat(events.get(1).getState())
    .isEqualTo(OrderState.ORDER_STATE_PAID);
```

This example assumes a **finite** server stream emitting exactly two events. If the API stream is infinite, never wait for `onCompleted`; receive the required `n` items and cancel the call using a cancellation-capable API (`ClientResponseObserver`/`ClientCallStreamObserver` or `Context.CancellableContext` depending on client design), then verify cleanup.

### 16.1. Flow Control and Backpressure

gRPC streaming has transport/runtime flow control; calling `observer.onNext` does not automatically mean bytes reached the client or the downstream consumer processed them. When testing that a producer respects demand/buffers, use grpc-java's readiness/manual flow-control APIs with explicit memory bounds and timeouts.

Merely collecting a list of events cannot measure backpressure, throughput, or memory pressure on large streams. Performance and network-fault tests require dedicated setups.

### 16.2. One Stream Has One Terminal Signal

In a valid RPC, the stream ends with either `onCompleted()` or `onError(...)` per observer contract. Never call both, never send `onNext` after termination, and never omit termination on a stream defined as finite. Tests must cover different termination paths, not just the item list.

## 17. Rich Error Details and Contract Versioning

When `Status.Code` and a short description are insufficient, some systems use `google.rpc.Status` with `Any` details and standard detail types like `BadRequest`, `ErrorInfo`, and `RetryInfo`, depending on the client/server ecosystem.

Distinguish:

- `io.grpc.Status`: grpc-java representation of code/description/cause.
- `google.rpc.Status`: rich protobuf message containing `details`.
- `io.grpc.protobuf.StatusProto`: helper converting between rich status protobufs and gRPC status exceptions when matching dependencies/versions are present.

When publishing a rich error contract, tests should verify **type URLs, field violations, domain reasons, retry delays**, and backward compatibility rather than parsing `grpc-message` sentences. Because details are protobuf schemas, they must also obey field-number/versioning rules and exclude sensitive information.

### 17.1. Do Not Rely on `grpc-message` as a Machine-Readable Error Code

`grpc-message` has transport encoding semantics and human-readable text. Never branch business logic on `"Order does not exist"`. Use `Status.Code` and published machine-readable error details/trailers.

### 17.2. Error Details May Change Across Proxies

Not every gateway or transcoder preserves binary trailers or rich error details unchanged. If real clients traverse Envoy or an API gateway, test that path to verify `grpc-status`, custom metadata, auth, and retry behavior are forwarded accurately. In-process tests do not protect proxy configuration.

## 18. Testing gRPC Over Real Sockets with Spring Boot and PostgreSQL Testcontainers

To verify the boundary **generated client stub → HTTP/2 transport → real gRPC handler → real service → PostgreSQL**, open a real server port and connect a real channel instead of using only `InProcessServerBuilder`. The project must include a gRPC transport implementation (such as `grpc-netty-shaded`), Spring-managed services, and a real PostgreSQL datasource.

### 18.1. Integration Test Architecture

```mermaid
flowchart LR
    TEST["JUnit Jupiter"] --> STUB["Generated blocking stub"]
    STUB --> NET["ManagedChannel + HTTP/2 localhost"]
    NET --> SERVER["gRPC Server port 0"]
    SERVER --> ADAPTER["Spring CheckoutGrpcService bean"]
    ADAPTER --> BUSINESS["OrderService @Transactional"]
    BUSINESS --> REPO["JPA / JdbcTemplate"]
    REPO --> PG[("PostgreSQL Testcontainers")]
    BUSINESS --> OUT["OutboxWriter"]
    OUT --> PG
```

Choose `ServerBuilder.forPort(0)` so the OS assigns an ephemeral port, preventing two CI workers from colliding on port 9090. After `server.start()`, read `server.getPort()` to construct the channel. Clients use `usePlaintext()` **only for local HTTP/2 in tests**; production must enforce TLS/credentials per security architecture.

### 18.2. Test with Spring TestContext and Dynamic PostgreSQL Connection

Assume:

- `CheckoutApplication` is the Spring Boot root.
- `CheckoutGrpcService` is a Spring bean extending `CheckoutServiceGrpc.CheckoutServiceImplBase`.
- The service delegates to a Spring-managed business `OrderService`.
- The application uses Flyway/Liquibase to create the `purchase_orders` table and includes the PostgreSQL JDBC driver.
- A valid request creates an order with UUID `id`, UUID `tenant_id`, and text `external_ref`.
- Other external dependencies (payment/broker) are configured per test boundary and never send production requests.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.Server;
import io.grpc.ServerBuilder;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class CheckoutGrpcPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired
    CheckoutServiceGrpc.CheckoutServiceImplBase grpcService;

    @Autowired
    JdbcTemplate jdbc;

    private Server grpcServer;
    private ManagedChannel channel;

    @BeforeEach
    void startGrpcServer() throws IOException {
        grpcServer = ServerBuilder.forPort(0)
            .addService(grpcService)
            .build()
            .start();

        channel = ManagedChannelBuilder
            .forAddress("127.0.0.1", grpcServer.getPort())
            .usePlaintext() // Localhost integration test only.
            .build();
    }

    @AfterEach
    void stopGrpcServer() throws InterruptedException {
        if (channel != null) {
            channel.shutdownNow();
            channel.awaitTermination(5, TimeUnit.SECONDS);
        }
        if (grpcServer != null) {
            grpcServer.shutdownNow();
            grpcServer.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    @Test
    void grpcCreateOrderCommitsRealPostgresRow() {
        UUID tenantId = UUID.randomUUID();
        String ref = "it-" + UUID.randomUUID();
        String idempotencyKey = "idem-" + UUID.randomUUID();

        CreateOrderRequest request =
            CreateOrderRequest.newBuilder()
                .setTenantId(tenantId.toString())
                .setClientReference(ref)
                .setIdempotencyKey(idempotencyKey)
                .addItems(
                    OrderItem.newBuilder()
                        .setProductCode("book-1")
                        .setQuantity(2)
                        .build()
                )
                .build();

        CreateOrderResponse response =
            CheckoutServiceGrpc.newBlockingStub(channel)
                .withDeadlineAfter(10, TimeUnit.SECONDS)
                .createOrder(request);

        UUID orderId = UUID.fromString(response.getOrderId());

        assertThat(response.getState())
            .isEqualTo(OrderState.ORDER_STATE_CREATED);

        Long committed = jdbc.queryForObject(
            "SELECT COUNT(*) FROM purchase_orders "
                + "WHERE id = ? AND tenant_id = ? "
                + "AND external_ref = ?",
            Long.class,
            orderId,
            tenantId,
            ref
        );

        assertThat(committed).isEqualTo(1L);
    }
}
```

**This is an assumption-based integration skeleton**, not a standalone Java file without generated protobuf sources, domain entities, migrations, beans, drivers, and gRPC service configuration. SQL, table names, and Spring Boot properties must match the real schema.

**Proven when configured properly:**

- The client uses generated stubs, serialization, and real local TCP/HTTP/2 transport.
- The real Spring-managed gRPC handler bean is registered on the server.
- Business service/repository connects to the PostgreSQL container.
- The unary RPC finishes and an independent JDBC query sees the committed order per contract.

**Not yet proven:**

- Production TLS/ALPN, ingress, mTLS, and auth when running plaintext locally.
- Whether a broker received events if the test does not check the broker.
- Whether async/consumer events processed the order.
- Atomic multi-statement rollback from a single success test alone.
- Isolation from other workers if shared DB/Redis resources outside containers are still used.

### 18.3. Committed State Differs from an Open Persistence Context

`@Transactional` on a **JUnit test method** can cause assertions to read uncommitted data or create boundaries different from production. When proving that a create actually committed, do not wrap the whole test in a default-rollback transaction. Call the service through the Spring bean/proxy, wait for the RPC to finish, and read on an independent connection/transaction.

If the server handler spawns threads/async continuations or invokes services bypassing Spring proxies, transaction boundaries may differ from expectations; verify actual configuration. JPA `save()` does not mean `COMMIT`, and `flush()` is still not proof the transaction committed cleanly.

### 18.4. Testing gRPC Errors Alongside Absence of Committed Side Effects

Important negative test:

```java
String ref = "it-" + UUID.randomUUID();
UUID tenantId = UUID.randomUUID();

CreateOrderRequest invalid = CreateOrderRequest.newBuilder()
    .setTenantId(tenantId.toString())
    .setClientReference(ref)
    .setIdempotencyKey("idem-" + UUID.randomUUID())
    .addItems(
        OrderItem.newBuilder()
            .setProductCode("book-1")
            .setQuantity(0)
            .build()
    )
    .build();

StatusRuntimeException error = assertThrows(
    StatusRuntimeException.class,
    () -> blockingStub.createOrder(invalid)
);

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.INVALID_ARGUMENT);

Long rows = jdbc.queryForObject(
    "SELECT COUNT(*) FROM purchase_orders "
        + "WHERE tenant_id = ? AND external_ref = ?",
    Long.class,
    tenantId,
    ref
);

assertThat(rows).isZero();
```

This example assumes `blockingStub` is built from the test network channel and `jdbc` points to the PostgreSQL container. It checks **both terminal status and database side effects**. Do not mark a test green merely because the client received the expected error: the application could have persisted part of the order before returning the error.

## 19. Deadlines, Uncertain Commit Outcomes, and Idempotency

A common situation: the client gets `DEADLINE_EXCEEDED` while PostgreSQL already committed. Idempotency must be tested by logical request and by querying committed state.

```text
T0 Client CreateOrder(tenant-A, idem-123)
T1 Server INSERT order + outbox
T2 PostgreSQL COMMIT
T3 Client deadline expires before response arrives
T4 Client retries CreateOrder(tenant-A, idem-123)
T5 Server finds existing result by idempotency key
T6 No second order is created
```

### 19.1. Scenario Steps to Verify

1. Use fixture tenant/externalRef/idempotencyKey unique to the test invocation.
2. Execute a call whose response is delayed or disconnected **after commit** via a controlled test hook/transport fault.
3. Observe the client receiving the expected status, such as `DEADLINE_EXCEEDED` or `UNAVAILABLE` depending on failure mode.
4. Call again with the **same idempotency key**.
5. Query committed database state: exactly one logical order, no duplicate outbox per contract.
6. Check whether the retry response returns the original ID/state as specified.
7. Clean up by ownership; do not delete another worker's data.

Avoid forcing conditions with `Thread.sleep(100)` in real services because CI scheduling is non-deterministic. Use barriers/latches/test hooks so the transaction commits before intervening on transport/response, if the test setup supports it. Set timeouts and log correlation IDs.

### 19.2. Retry Policy Must Match RPC Semantics

A read-only unary `GetOrder` can retry on certain transient errors if enough deadline remains. A create/payment operation can produce side effects, so retries are only safe when the server implements contract-defined idempotency and duplicate handling. `UNAVAILABLE` does not automatically mean "the server definitely never ran the request".

### 19.3. How Should Deadlines Propagate to Dependencies?

Client deadlines should be budgeted/propagated into downstream calls by design. When a server calls a payment service or another gRPC service without propagating the deadline, the upstream client may already have cancelled while downstream keeps working or committing side effects.

Integration tests should distinguish:

- Whether the client deadline expired and what status was received.
- Whether the server handler observed cancellation.
- Whether downstream calls stopped or stayed bounded.
- Whether the PostgreSQL transaction committed or rolled back.
- Whether idempotency/reconciliation preserved invariants after retry.

## 20. Testing Protobuf Compatibility Between Two Application Versions

A schema change can compile cleanly yet still break older clients by altering **field meanings**, required-by-business validation, or status mapping.

### 20.1. Types of Changes to Test

| Protobuf Change | Risk | Recommended Test |
|---|---|---|
| Add new field number | Old client ignores unknown field | Old client parses new server response |
| Delete field then reuse number | Wire bytes misinterpreted | Schema compatibility gate, reserved numbers |
| Change field type | Wire compatibility depends on type; risk of data loss | Golden messages and compatibility tooling |
| Add enum numeric value | Old client does not recognize variant | Unknown enum handling |
| Change enum numeric value | Old client misinterprets semantics | Block breaking change |
| Add `optional` / change presence | Default/absent semantics differ | Test `has...()` and request validation |
| Rename service/method | RPC path changes | Old stub calls new server |
| Add mandatory validation on new field | Old clients omitting field get rejected | Cross-version request tests |
| Change status/error detail contract | Client retry/error mapping diverges | Golden error/status tests |
| Change auth/tenant metadata policy | Old clients get rejected | Client compatibility matrix |

### 20.2. When Are Golden Wire Fixtures Useful?

You can store **binary payloads produced by an old client version** as test fixtures and parse them with new-version classes, or generate payloads from two schema versions in a test module configured to avoid class-name collisions. When doing so, verify:

- Field values retain their contract meaning.
- Unknown enums/fields do not break the application when policy permits them.
- Required-by-business validation remains compatible with old data.
- Assertions do not depend on byte-for-byte equality of entire serialized payloads unless required by contract.

Never change field numbers or rely on field names to interpret wire binary. Run schema-breaking-check tools in CI where the ecosystem supports them, while keeping integration tests for semantic compatibility.

### 20.3. Proto3 Unknown Enums

An old client may encounter an enum numeric value emitted by a newer server that it does not recognize. Generated Java code may represent unrecognized values via APIs such as `UNRECOGNIZED` or raw integer values. Never write application `switch` blocks assuming every enum falls within known values; define a fallback or error policy.

## 21. Testing Messaging/Outbox After gRPC

A `CreateOrder` gRPC call may commit an order and outbox record in one PostgreSQL transaction, after which a publisher sends the event to a broker.

```mermaid
sequenceDiagram
    participant C as gRPC Client
    participant S as CheckoutGrpcService
    participant DB as PostgreSQL
    participant P as Outbox Publisher
    participant MQ as Broker
    participant R as Consumer
    C->>S: CreateOrder(idem-123)
    S->>DB: BEGIN / INSERT order / INSERT outbox
    S->>DB: COMMIT
    S-->>C: Response + OK
    P->>DB: Read committed outbox
    P->>MQ: Publish OrderCreated
    MQ->>R: Deliver event
    R->>R: Apply idempotent side effect
```

Milestones to separate:

| Milestone | Meaning | Test |
|---|---|---|
| gRPC returns `OK` | Client received RPC success | Stub assertion |
| PostgreSQL commit | Order and outbox rows exist durably | Independent JDBC/repository readback |
| Broker ack | Broker accepted event per API | Producer/broker integration |
| Consumer processed | Downstream state reached final outcome | Poll state by eventId/correlationId |
| Retry/duplicate | One logical effect per contract | Reuse eventId when simulating duplicate |

**Do not infer** from a successful `CreateOrderResponse` that the consumer already processed the event. Conversely, if gRPC returns `DEADLINE_EXCEEDED`, the outbox event may still be published if the earlier transaction committed.

To wait for consumers, use bounded polling (such as Awaitility), never fixed sleeps. Seed distinct event IDs per test invocation; when intentionally testing duplicate delivery, send the **same logical event ID** twice within that scenario.

## 22. Testing TLS, Gateways, Proxies, and Network Failures at the Right Layer

In-process servers bypass HTTP/2 sockets and TLS, so they cannot detect:

- TLS certificate chain/hostname verification.
- mTLS client certificate identity and permissions.
- ALPN and HTTP/2 compatibility through load balancers.
- Request/response metadata stripped or altered by gateways.
- Deadline propagation through gateways.
- Server reflection/health checks when required by deployment.
- Max message sizes, compression, and flow-control behavior over real networks.
- gRPC-Web or HTTP/JSON transcoding status translation.
- HTTP/2 connection resets/GOAWAY and retry behavior.

### 22.1. Recommended Testing Tiers

**Local network tests**: server/channel over localhost TCP to protect generated stubs, protobuf serialization, gRPC status/trailers, and basic transport behavior. Self-signed test certificates can be used when the contract requires TLS.

**Deployment smoke**: real client connecting to deployed environment endpoints using test-issued credentials/certs, checking DNS, proxy, ALPN, auth, and deadlines.

**Fault injection**: dropping network after commit, restarting servers during long-running streams, or constraining metadata sizes; run in isolated, owned environments without disrupting shared CI.

### 22.2. Avoid Making Tests Flaky Just to Look "Realistic"

Not every business validation test needs to traverse a production-like TLS gateway; fast unit/in-process suites protect status/metadata logic better at lower cost. Maintain a few critical end-to-end tests with explicit timeouts, tracing, readiness, and fixtures, avoiding uncontrolled internet/public services.

## 23. gRPC / Status / Metadata Contract Test Matrix

| ID | Scenario | Tool / Layer | Expectation |
|---|---|---|---|
| G01 | Protobuf encode/decode Unicode | Generated message/JUnit | Preserves exact value |
| G02 | Proto3 optional absent/empty | Generated message | `has...()` distinguishes |
| G03 | Field number compatibility | Schema gate/golden wire | No semantic shift |
| G04 | Unary success | In-process stub | Accurate response, `OK` |
| G05 | Request quantity 0 | In-process/network | `INVALID_ARGUMENT`, no DB write |
| G06 | Get non-existent order | In-process/network | `NOT_FOUND` |
| G07 | Duplicate business key | PostgreSQL integration | `ALREADY_EXISTS`/contract, DB invariant |
| G08 | Order invalid state | Application integration | `FAILED_PRECONDITION` |
| G09 | Missing auth | Interceptor | `UNAUTHENTICATED` |
| G10 | Cross-tenant after auth | Auth + DB | `PERMISSION_DENIED` or policy |
| G11 | Request ID metadata | Stub → server interceptor | Value received accurately |
| G12 | Initial response metadata | Capture interceptor | Published header accurate |
| G13 | Error trailer | Client exception | Accurate `x-error-code` |
| G14 | Binary metadata | Client ↔ server | Accurate bytes/encoding |
| G15 | Metadata size over limit | Network/gateway | Error per configuration |
| G16 | Deadline expires before completion | Network/test hooks | `DEADLINE_EXCEEDED`/policy |
| G17 | Timeout after DB commit | Service + PostgreSQL | Retry same key does not duplicate |
| G18 | Client cancels server-stream | Async stub | Cancelled, resources cleaned |
| G19 | Finite server-stream | Async StreamObserver | Right items/order/terminal |
| G20 | Client-stream/bidi-stream | Async stub | Aggregate/half-close/error per contract |
| G21 | gRPC HTTP/2 dynamic local port | Network stub | No hardcoded port dependency |
| G22 | Old client ↔ new server | Compatibility | Fields/status/meta supported |
| G23 | Transaction rollback | PostgreSQL Testcontainers | No committed rows violating contract |
| G24 | Outbox/broker | DB + broker Testcontainers | Event reaches consumer with right correlation |
| G25 | Two CI workers | Fixture isolation | No tenant/ref/idempotency collision |
| G26 | Server TLS/gateway | Deployment smoke | Auth/ALPN/metadata accurate |
| G27 | Server unavailable | Fault injection | `UNAVAILABLE` and retry policy |
| G28 | Internal exception | Server error mapper | `INTERNAL` without leaking secrets |
| G29 | Unknown enum value | Schema test | Proper fallback/error policy |
| G30 | Parallel streaming | Network streaming test | No cross-call event mixing |

**Prioritize by risk:** start with G01–G14 for core contracts, pick relevant items from G17–G24 for multi-layer integration, and implement G25–G30 based on actual infrastructure and risk. Never turn every validation case into a full broker/PostgreSQL test when a narrower check suffices.

## 24. Common Mistakes That Produce False-Positive Passes

| Anti-pattern | Why It Is Wrong | How to Improve |
|---|---|---|
| Calling domain service directly yet naming it gRPC IT | Bypasses protobuf/stub/interceptors | Use generated stub + real/in-process server |
| Using HTTP status to assert gRPC error | RPC errors live in `grpc-status` | Assert `Status.Code` |
| Asserting only `assertThrows(Exception.class)` | Fails to verify error contract | Assert exact `StatusRuntimeException`/code |
| Asserting entire `grpc-message` | Wording changes easily, may leak internals | Assert machine-readable codes/error details |
| Ignoring trailers | Fails to verify error code/correlation | Inspect `getTrailers()` or interceptor |
| Treating request metadata as authenticated | Clients can spoof tenant headers | Token validation + authorization |
| Sending binary in ASCII metadata | Wrong encoding or invalid characters | `-bin` key and binary marshaller |
| Omitting deadlines | Hung RPCs stall CI indefinitely | Use appropriate `withDeadlineAfter` |
| Retrying create after timeout with new key | Can create duplicates | Keep idempotency key unchanged |
| Checking only RPC `OK` | Does not prove commit/data | Query PostgreSQL committed state |
| Wrapping DB test in `@Transactional` rollback and claiming commit check | Commit never occurred | Separate service transaction, independent read |
| Creating new `.proto` changing field numbers | Breaking wire changes | Preserve field numbers, use `reserved` |
| Testing only new server with new client | Misses mixed-version deployment issues | Cross-version compatibility tests |
| Claiming in-process test covers TLS/proxy | No socket/gateway involved | Network/deployment smoke tests |
| `Thread.sleep` waiting for streaming | Flaky and skips terminal checks | CountDownLatch/timeout/cancel |
| Not shutting down channel/server | Thread/resource leaks | `@AfterEach` with deadline |
| Hardcoding port 9090 | Collides across CI workers | `ServerBuilder.forPort(0)` |
| Reusing same tenant/ref/idempotency key across tests | Collides on committed rows/events | Per-invocation UUIDs |
| Confusing `CANCELLED` with DB rollback | Side effects may already have committed | Query state and reconcile |
| Ignoring metadata capture on concurrent calls | Shared AtomicReference overwritten | Per-call capture state |
| Mocking PostgreSQL to claim native SQL works | No real DB engine | Testcontainers with real migrations |

## 25. Diagnosing gRPC Integration Failures in CI

### 25.1. Start from Status and Correlation ID

When a test fails with `StatusRuntimeException`, identify:

1. Exact `Status.Code`, not just the exception message.
2. Full service/method name and build/proto schema version.
3. Call deadline and timestamps.
4. Loggable request/response metadata keys without exposing sensitive values.
5. Error trailers/rich details if present.
6. Server logs matching the correlation ID and auth/validation outcomes.
7. Committed database/outbox state for the test IDs.
8. Transport/TLS/proxy layers when in-process tests pass while network tests fail.

### 25.2. Symptom Table

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `UNIMPLEMENTED` on client call | Server did not register service/method or wrong routing | Proto package/service name, registry, proxy |
| `INVALID_ARGUMENT` on "valid" request | Presence/default/validation mismatch | Field numbers, optional, server validation |
| `UNAUTHENTICATED` only in CI | Missing auth metadata/token/cert | Interceptor, secret config, clock, TLS |
| `PERMISSION_DENIED` for certain tenants | Scoped authorization mismatch | Principal and tenant mapping |
| `NOT_FOUND` yet DB has row | Tenant/datasource/transaction visibility mismatch | DB URL, committed row, tenant |
| `DEADLINE_EXCEEDED` under high CI load | Tight budget, slow DB/threads/connections | Deadlines, metrics, resources |
| Sporadic `UNAVAILABLE` | Server lifecycle/port/gateway/network | Startup readiness, channel, proxy |
| Missing trailers | Error before interceptor or stripped by proxy | Capture initial/trailing; transport |
| Duplicate order after retry | Missing idempotency or different key | DB unique constraint, request key |
| Message parses wrongly | Schema/codegen version drift | Field numbers/types, compatibility gate |
| Corrupted Unicode | Transcoding or text conversion bug | Protobuf binary round-trip, gateway |
| Stream test hangs | Missing terminal/cancel or deadline | Observer callbacks, bounded waits |
| Passes alone, fails in suite | Context/cache/container lifecycle or fixture collision | Spring cache, ports, UUIDs, shutdown |
| RPC succeeds yet broker lacks event | Async outbox/publisher unfinished | Outbox committed, broker ack, consumer |
| Wrong error code | Ad-hoc exception mapping | Domain→Status contract table |

### 25.3. Bounded gRPC Logging

Log the gRPC full method, status code, elapsed time, correlation/request ID, deadline, safely processed tenant ID, and relevant event/order IDs. Never dump raw `authorization`, mTLS secrets, full binary metadata, or personal data. When using distributed tracing, ensure trace context and baggage propagate as configured rather than assuming gRPC copies all custom metadata automatically.

## 26. Practice: Designing a Checkout gRPC Test Suite

**Context:** Checkout exposes `CreateOrder`, `GetOrder`, and `WatchOrderEvents`. Clients are other services using generated protobuf stubs; the backend uses PostgreSQL, an outbox, and an event broker. An API gateway may sit in front of the gRPC server for TLS/auth. The team wants fast contract checks and real side-effect verification without making every test heavy.

### 26.1. Tier A — Fast Protobuf and Error Mapping

- Build a request with Vietnamese text and `optional idempotency_key`.
- Round-trip via `toByteArray()/parseFrom()`, asserting field presence.
- Test quantity 0, missing items, and missing idempotency key.
- Assert `INVALID_ARGUMENT` and the error code trailer.
- Test `UNSPECIFIED` and unknown enum values per compatibility policy.
- Do not start PostgreSQL for validation-only cases.

### 26.2. Tier B — In-Process Status and Metadata

- Build an `InProcessServerBuilder` and generated stub.
- Attach the request-id interceptor.
- Test missing request ID and echoed response metadata.
- Test `NOT_FOUND`, `ALREADY_EXISTS`, and `FAILED_PRECONDITION` against the fake adapter contract.
- Test finite server-streaming with a latch and terminal signal.
- Shut down channel and server after each test.

### 26.3. Tier C — Full gRPC → PostgreSQL Integration

- Use `@SpringBootTest` and PostgreSQL Testcontainers; run real migrations.
- Register the Spring-managed gRPC handler on an ephemeral port.
- Generate unique tenant/ref/idempotency key per invocation.
- Call `CreateOrder` via the network stub and assert the response.
- Query committed order/outbox state via independent JDBC/repository calls.
- Send duplicate create with the same key and assert no extra order is created.
- Verify error rollback leaves no committed data violating the contract.
- If testing consumers, add the broker and wait for side effects by eventId with a timeout.
- Do not use test-level `@Transactional` to fake commits.
- Clean up by ownership; never `TRUNCATE` a shared DB.

### 26.4. Tier D — Mixed-Version and Deployment

- Have older client binaries call the newer server, and vice versa if release policy requires.
- Verify auth/TLS/ALPN, gateway trailers, and deadline propagation.
- Run smoke tests against provisioned environments, never unauthorized production endpoints.
- Keep destructive/fault-injection tests separate from shared environments.

### 26.5. Sample Given–When–Then

```text
Given:
  PostgreSQL Testcontainer has run migrations.
  gRPC CheckoutService Spring bean is registered on a dynamic TCP port.
  Tenant, externalRef, and idempotencyKey are unique for this invocation.
  Client has valid auth/request-id metadata.

When:
  Client calls CreateOrder with valid protobuf.
  Server commits order + outbox in a transaction.
  Client receives CreateOrderResponse.

Then:
  RPC status OK, response order_id/state accurate.
  Initial/trailing metadata match contract.
  PostgreSQL has exactly one committed row for tenant/ref.
  Corresponding outbox row has accurate eventId.
  Retrying with the same idempotencyKey creates no duplicate.
  All resources are closed/cleaned up by ownership.
```

### 26.6. Self-Assessment Questions

1. Why does HTTP/2 `:status 200` not mean a gRPC call returned `Status.OK`?
2. What two different kinds of information do `getStatus().getCode()` and `getTrailers()` provide?
3. Why should you not assert full `grpc-message` text as a machine-readable error code?
4. Does proto3 `string tenant_id` distinguish unset from explicit empty? How does `optional string` differ?
5. What are the risks of changing field numbers or reusing deleted numbers?
6. Why is `ORDER_STATE_UNSPECIFIED=0` useful in proto3 enums?
7. Do in-process tests verify TLS, ALPN, reverse proxies, or real sockets?
8. Does a client-supplied `x-tenant-id` prove the caller has permission for that tenant?
9. Which key/marshaller type does binary metadata require?
10. Why might initial headers be absent when an RPC fails very early?
11. If a metadata-capturing interceptor shares an `AtomicReference` across two concurrent calls, what goes wrong?
12. Does `DEADLINE_EXCEEDED` prove DB rollback succeeded?
13. When retrying `CreateOrder` after a deadline, should you keep or change the idempotency key?
14. Why can `@Transactional` tests reading uncommitted rows produce false positives?
15. When streaming does not terminate, why are cancellation and bounded waits necessary?
16. What policy should an application follow when an old client encounters a new enum value?
17. Is PostgreSQL Testcontainers alone enough to test a broker consumer?
18. How do you isolate serializer errors, gRPC error mapping errors, and PostgreSQL transaction errors?
19. How does port `0` help when running multiple CI workers?
20. When is a test traversing a real gateway/TLS required?

## 27. Checklist Before Adding gRPC Integration Tests to CI

- [ ] `.proto` maintains stable field numbers, zero/`UNSPECIFIED` enums, and necessary `reserved` numbers.
- [ ] Tests separate protobuf binary contracts from JSON/transcoding contracts.
- [ ] Tests cover optional presence/defaults, Unicode, repeated fields, and `oneof` when used by the schema.
- [ ] Tests invoke generated stubs rather than only calling Java handlers directly when verifying the gRPC protocol.
- [ ] Exact `Status.Code` is asserted for success/errors instead of inferring from HTTP status.
- [ ] Error details/trailers are verified using machine-readable contract fields.
- [ ] ASCII/binary metadata keys follow proper format and avoid the reserved `grpc-` prefix.
- [ ] Server auth/authorization verifies the principal before trusting tenant metadata.
- [ ] Missing/invalid credential and cross-tenant tests prevent data leakage.
- [ ] Deadlines are finite; streaming tests enforce terminal/cancel signals and timeouts.
- [ ] Servers and channels shut down and await termination properly.
- [ ] In-process tests do not claim network/TLS/proxy coverage.
- [ ] Network tests use ephemeral ports so CI workers never collide.
- [ ] Spring-managed services/transactions and generated gRPC handlers are wired together for real.
- [ ] PostgreSQL containers run real migrations and JDBC/ORM targets the right datasource.
- [ ] Assertions inspect committed state outside uncommitted test transactions.
- [ ] Invalid RPCs leave no partial data violating business contracts.
- [ ] Timeout retries preserve the same idempotency key; independent invocations use unique keys.
- [ ] Outbox/broker/consumer assertions are included separately when within test scope.
- [ ] Cross-version client/server tests run when rolling deployments require them.
- [ ] Fault-injection/deadline tests run in isolated setups without disrupting shared services.
- [ ] Tenant/ref/order/event ID fixtures are isolated across workers and cleaned up by ownership.
- [ ] Logs include status/method/request ID for diagnosis without leaking tokens/PII.
- [ ] Fast proto/status tests and heavy DB/network tests are tiered in CI.
- [ ] Test reports state the exact verified boundary: in-process, TCP, PostgreSQL, broker, or gateway.

## Conclusion

**A gRPC contract is more than a protobuf message with the right fields.** Client and server must also agree on methods, field numbers, presence/default semantics, status codes, metadata headers/trailers, authentication context, deadlines, cancellation, and streaming lifecycles. Testing only Java services directly or catching any generic exception lets boundary defects slip through.

A reliable strategy combines **JUnit + protobuf round-trip checks**, **grpc-java in-process tests** for fast status/metadata verification, **network stub/server tests** to protect HTTP/2 transport, and **Spring TestContext + PostgreSQL Testcontainers** to verify transactions and real committed state. With per-invocation fixtures, idempotent retries, bounded timeouts, and safe cleanup, your gRPC integration suite accurately exposes protocol and side-effect risks in CI without confusing green tests with whole-system readiness.
