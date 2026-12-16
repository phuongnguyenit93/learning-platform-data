# Protobuf, gRPC, and the Role of Appropriate Contract Plugins

When two Java/Spring services communicate over gRPC, the integration contract is no longer an ordinary JSON-over-HTTP request/response. The consumer invokes an RPC identified by service and method; requests and responses are encoded in Protocol Buffers; transport runs over HTTP/2; and metadata, statuses, deadlines, and streaming modes also shape behavior. Choosing testing tools aligned with the actual protocol is crucial: a green HTTP contract test does not by itself prove gRPC methods are compatible.

**Protobuf defines data structures and field numbers; gRPC defines service/method invocations over transport; contract plugins add the ability to describe and verify interactions that core frameworks do not natively understand.** In practice, three tool layers can work together:

- **`protoc` and code generation plugins** generate Java message classes, gRPC client stubs, and server base classes from `.proto` files.
- **Buf** lints schemas, detects breaking changes between Protobuf versions, and manages schema baselines.
- **The Pact Protobuf/gRPC plugin** extends Pact to describe and verify Protobuf messages or gRPC service interactions.
- **Spring Cloud Contract (SCC)** fits HTTP contracts and messaging contracts supported by its ecosystem; do not assume its standard HTTP DSL automatically verifies native gRPC RPCs.
- **gRPC test utilities and integration tests** verify real service behavior, lifecycle, interceptors, deadlines, streaming, and broker/network concerns when needed.

This lesson belongs to the **Specs and Schemas** chapter within contract testing automation using Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. It focuses on separating schema compatibility from service interaction compatibility, selecting appropriate plugins, and designing pipelines that test both consumers and providers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Protobuf schemas, gRPC service contracts, and contract tests.
2. Explain why a `.proto` file is more than a Java DTO.
3. Identify the components of a gRPC RPC: package, service, method, request, response, metadata, status, and streaming mode.
4. Understand the distinct roles of `protoc` code generation, Buf breaking checks, and Pact plugins.
5. Choose the right tools among Spring Cloud Contract, the Pact Protobuf/gRPC plugin, and gRPC integration tests.
6. Identify Protobuf changes capable of breaking wire format, generated source, or JSON representations.
7. Design consumer and provider tests for unary gRPC calls.
8. Distinguish one-way message contracts from gRPC request/response interactions.
9. Assess plugin limits for client, server, and bidirectional streaming.
10. Organize versioning, schema registries/baselines, and CI/CD compatibility gates.
11. Combine schema checks with behavior verification without mistaking one layer for proof of another.

## 2. Protobuf and gRPC Solve Two Different Problems

**Protocol Buffers (Protobuf)** is a format for describing data structure and serialization. A `.proto` file defines message types, field names, field numbers, scalar types, enums, nested messages, `oneof`, and service definitions.

**gRPC** is an RPC framework built on service definitions and transport. A service declares RPC methods; each method defines a request type, response type, and exchange pattern: unary or streaming.

Example:

~~~proto
syntax = "proto3";

package catalog.v1;

option java_multiple_files = true;
option java_package = "com.example.catalog.v1";

message GetProductRequest {
  string product_id = 1;
}

message Product {
  string id = 1;
  string name = 2;
  bool available = 3;
}

service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
}
~~~

From this single definition, the toolchain can generate:
- Java classes for `GetProductRequest` and `Product`.
- Serialization/deserialization code.
- gRPC client stubs.
- Server base classes/interfaces for the provider to implement.
- Descriptor metadata for reflection or tooling when configured.

However, a `.proto` file **does not automatically verify**:
- Which methods consumers actually invoke in practice.
- Whether the provider returns the right status in every scenario.
- How deadlines and cancellations are handled.
- Whether metadata is passed accurately.
- Whether the provider queries the database or applies business logic properly.
- Whether the client handles errors/statuses and response fields correctly.

That is why schema lint/breaking checks and supplemental contract/integration tests are necessary.

## 3. Anatomy of a gRPC Interaction

A unary RPC can be visualized as:

~~~text
Consumer
  |
  | HTTP/2 request
  | :path = /catalog.v1.CatalogService/GetProduct
  | metadata = authorization, trace-id, ...
  | Protobuf payload = GetProductRequest
  v
Provider: CatalogService.GetProduct
  |
  | HTTP/2 response
  | gRPC status = OK / NOT_FOUND / ...
  | Protobuf payload = Product
  v
Consumer
~~~

Key components:

| Component | Example | Role |
|---|---|---|
| Package | `catalog.v1` | Namespace for services and messages |
| Service | `CatalogService` | Group of RPC methods |
| Method | `GetProduct` | Operation invoked by consumers |
| Request type | `GetProductRequest` | Schema of the input message |
| Response type | `Product` | Schema of the output message |
| RPC path | `/catalog.v1.CatalogService/GetProduct` | Method identifier on gRPC transport |
| Metadata | `authorization`, `trace-id` | Accompanying call metadata |
| gRPC status | `OK`, `NOT_FOUND`, `INVALID_ARGUMENT` | Outcome of the RPC |
| Deadline | `500 ms` | Time budget for the call |
| Streaming mode | unary, client/server/bidi | Message exchange pattern |

An HTTP status `200` at the transport layer does not mean the RPC succeeded. The gRPC status travels in gRPC protocol metadata/trailers. Consumers must handle gRPC status codes and error details properly.

## 4. Three Layers Requiring Verification

No single plugin proves the entire gRPC contract automatically. Separate:

~~~mermaid
flowchart TD
    P[".proto schema"]
    G["Code generation: protoc + gRPC plugin"]
    B["Schema lint and breaking checks: Buf"]
    I["RPC interaction contract: Pact Protobuf/gRPC plugin"]
    T["Runtime behavior: gRPC integration tests"]
    C["Generated Java types and stubs"]
    R["Consumer/provider verification evidence"]

    P --> G --> C
    P --> B
    P --> I
    C --> T
    I --> R
    T --> R
~~~

| Layer | Representative tools | Question answered |
|---|---|---|
| Schema/code generation | `protoc`, protobuf Gradle/Maven plugin | Can code be generated from the schema? |
| Schema compatibility | Buf lint/breaking, schema registry policies | Do schema changes break generated clients, wire data, or JSON mappings? |
| RPC interaction contract | Pact Protobuf/gRPC plugin | Which method does the consumer call, what request does it send, and what response does it need? |
| Runtime/integration | `grpc-java` test utilities, Spring tests, Testcontainers | Does the real service bind, authorize, handle deadlines, statuses, and business behavior properly? |

**Code generation is not contract verification.** Compiling a generated `CatalogServiceBlockingStub` only shows the schema is valid at compile time; it does not prove the server implements the RPC properly.

## 5. Why Standard HTTP Contract Plugins Are Not Enough

Spring Cloud Contract provides a DSL and plugins for provider verification and stub generation across supported HTTP interactions and messaging integrations. In REST APIs, requests have methods, paths, queries, headers, and bodies; generated tests call HTTP endpoints.

Native gRPC differs in several ways:
- RPC methods are identified by service/method rather than arbitrary REST routes.
- Requests/responses are normally binary Protobuf, not JSON bodies by default.
- HTTP/2 and gRPC framing/status semantics are integral to the transport.
- Unary and streaming calls have different lifecycles.
- Metadata and deadlines carry distinct semantics.

Spring Cloud Contract can test an **HTTP gateway/facade** translating REST/JSON into gRPC, or a messaging boundary supported by an adapter. However, if a consumer calls `CatalogService/GetProduct` directly over gRPC, an SCC HTTP contract for `/api/products/{id}` tests a different facade; it does not automatically verify native RPCs.

Practical choices:
- REST gateway: an SCC HTTP contract may fit well.
- Message broker carrying Protobuf events: use a message contract/plugin suited to payload and transport.
- Native gRPC unary RPC: consider the Pact Protobuf/gRPC plugin and gRPC integration tests.
- Streaming RPC: explicitly check plugin/framework support for that mode; if unsupported, add dedicated tests on the gRPC runtime.

## 6. Role of `protoc` and Code Generation Plugins

`protoc` is the Protobuf compiler. It reads `.proto` files and invokes code generation plugins to produce language- or framework-specific source code.

In Java/gRPC, you usually have at least:
- `protoc`: generates Java message classes.
- `protoc-gen-grpc-java`: generates gRPC service stubs and base classes.

Simplified Gradle Kotlin DSL example:

~~~kotlin
plugins {
    java
    id("com.google.protobuf") version "0.9.4"
}

dependencies {
    implementation("com.google.protobuf:protobuf-java:<protobuf-version>")
    implementation("io.grpc:grpc-protobuf:<grpc-version>")
    implementation("io.grpc:grpc-stub:<grpc-version>")
}

protobuf {
    protoc {
        artifact = "com.google.protobuf:protoc:<protobuf-version>"
    }
    plugins {
        create("grpc") {
            artifact = "io.grpc:protoc-gen-grpc-java:<grpc-version>"
        }
    }
    generateProtoTasks {
        all().configureEach {
            plugins {
                create("grpc")
            }
        }
    }
}
~~~

This is an illustrative Gradle plugin configuration; select versions compatible with your JDK, Gradle, protobuf runtime, and `grpc-java`. Codegen plugins may change DSL across releases. In real projects, manage versions via a version catalog or dependency management to prevent compiler/runtime mismatches.

### What Do Code Generation Plugins Do?

- Locate `.proto` files in source sets.
- Invoke `protoc`.
- Run Java and gRPC codegen plugins.
- Add generated sources to compile source sets.
- Optionally produce descriptors or metadata per configuration.

### What Do They Not Do?

- Automatically create Pact contracts.
- Automatically check consumer/provider compatibility.
- Automatically detect every breaking schema change against a baseline.
- Verify that the runtime server returns right responses.
- Verify authorization, deadlines, or retry policies.

If compilation fails due to generated source mismatches, inspect the toolchain. If code compiles yet interactions fail, behavioral tests are required.

## 7. Buf: Linting and Breaking-Change Detection for Protobuf

Buf is a toolchain for Protobuf schemas. Two common capabilities:
- **Lint:** checks schema conventions and structure.
- **Breaking change detection:** compares current schemas against a prior baseline.

Example `buf.yaml`:

~~~yaml
version: v2

breaking:
  use:
    - FILE
~~~

`FILE` is a strict rule group protecting compatibility of generated source per file. Buf offers categories such as `FILE`, `PACKAGE`, `WIRE_JSON`, and `WIRE`. Stricter categories cover more compatibility layers; choose according to API consumers, generated languages, and whether ProtoJSON is used.

Command checking against a Git baseline:

~~~bash
buf breaking --against '.git#branch=main'
~~~

This command compares schemas in the current workspace against schemas on branch `main` per the breaking rules config. The baseline can be a Git ref, a module on Buf Schema Registry, or another input supported by Buf.

### Compatibility Layers Are Not Identical

| Category | What is protected | Example risk |
|---|---|---|
| `FILE` | Generated source per file | Moving a message to another file can break imports |
| `PACKAGE` | Generated source within package scope | Renaming package/type can break client source |
| `WIRE_JSON` | Binary wire format and JSON encoding | Renaming a field affects ProtoJSON clients |
| `WIRE` | Binary Protobuf wire format | Changing field number or incompatible type |

Not every change blocked by a category renders binary wire data unreadable. For instance, renaming a field usually leaves binary wire encoding intact if field number and type stay unchanged, yet it can break generated source and JSON clients. Thus, choosing `WIRE` alone can be too permissive when consumers use generated Java APIs or JSON transcoding.

### Buf Does Not Replace RPC Behavior Tests

Buf detects schema changes violating rulesets. It does not know whether the provider actually implements `GetProduct`, returns `NOT_FOUND` when a product is missing, or enforces authorization properly. Service interaction contracts or integration tests are required for behavior.

## 8. Key Protobuf Evolution Rules

Initial schema example:

~~~proto
message Product {
  string id = 1;
  string name = 2;
  bool available = 3;
}
~~~

### 8.1. Never Reuse Field Numbers

If field `available = 3` is removed, never assign number `3` to a new field. Old binary data could be misinterpreted. Reserve both the number and name:

~~~proto
message Product {
  string id = 1;
  string name = 2;

  reserved 3;
  reserved "available";
}
~~~

### 8.2. Adding Fields Is Usually Wire-Compatible, Yet Check JSON/API Behavior

~~~proto
message Product {
  string id = 1;
  string name = 2;
  bool available = 3;
  string stock_label = 4;
}
~~~

Protobuf binary readers normally skip unknown fields per wire rules, so adding a field is usually safe at the wire layer. However, consumers may require the new field, and older ProtoJSON clients may reject unknown JSON fields depending on parser options. Check the appropriate category and parser behavior.

### 8.3. Changing Field Types Is Dangerous

~~~proto
message Product {
  string id = 1;
  int32 name = 2; // Wrong: type changed on the same field number.
}
~~~

Changing types can change wire types, generated Java types, and JSON representations. Even scalar types sharing a wire type can fail due to range, source API, or semantics. Do not rely on certain type pairs having similar encoding; avoid changing the type of published fields.

### 8.4. Renaming Fields Has Multi-Layer Effects

Renaming `stock_label` to `availability_label` while keeping the field number can preserve binary wire compatibility, yet generated Java accessors and JSON property names change. If consumers use ProtoJSON or generated Java code, this can still be a breaking change.

### 8.5. Enums Must Preserve Numbers and Reserve Removed Values

~~~proto
enum ProductStatus {
  PRODUCT_STATUS_UNSPECIFIED = 0;
  PRODUCT_STATUS_ACTIVE = 1;
  PRODUCT_STATUS_DISCONTINUED = 2;
}
~~~

Keep zero as an explicit default value. When removing an enum value, reserve both number and name to prevent future reuse. Both old and new clients must handle unknown enum values per runtime/language behavior.

### 8.6. `oneof`, `optional`, and Presence

`optional`, `oneof`, `repeated` fields, and scalar fields have different presence semantics. With `proto3` implicit presence, default values can be hard to tell apart from omitted fields. If consumers must distinguish "field absent" from "field sent as `false`/`0`/empty", use explicit presence semantics and test both cases.

## 9. Service Definitions and RPC Compatibility

A gRPC service can define multiple methods:

~~~proto
service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc ListProducts(ListProductsRequest) returns (ListProductsResponse);
  rpc WatchStock(WatchStockRequest) returns (stream StockUpdate);
}
~~~

Service contract changes extend beyond message fields.

Changes requiring review:
- Changing package or service name alters the RPC's fully qualified path.
- Changing method name causes client stubs to call a different path.
- Changing request/response message types can break generated source or wire behavior.
- Changing unary to client/server/bidirectional streaming changes the interaction model.
- Adding a method usually does not break old binary clients, yet changes codegen and API surface.
- Changing metadata requirements, auth scopes, deadlines, or status behavior can break consumers even when `.proto` stays identical.

Buf schema breaking checks focus primarily on Protobuf schema compatibility rules; they do not replace all gRPC service behavior checks. Service interaction contracts or integration tests are needed for commitments outside the schema.

## 10. How Do gRPC Unary and Streaming Differ?

| RPC shape | Request/response | Example | What to verify |
|---|---|---|---|
| Unary | One request, one response | `GetProduct` | Input, output, status, metadata |
| Server streaming | One request, multiple responses | `WatchStock` | Ordering, completion, cancellation |
| Client streaming | Multiple requests, one response | `UploadEvents` | Ordering, half-close, aggregation |
| Bidirectional streaming | Multiple messages both ways | Chat/replication | Ordering, concurrency, cancellation, flow control |

The Pact Protobuf/gRPC plugin supports synchronous request/response gRPC service method interactions and Protobuf message interactions. Never assume a plugin handles every nuance of client, server, or bidirectional streaming solely because the protocol is gRPC. Before adopting a plugin for streaming RPCs, verify the support matrix of your exact plugin and driver versions; if unsupported, write integration tests on the gRPC runtime to test stream lifecycles.

For streaming, a test asserting only "received one message" can miss:
- Message ordering.
- End-of-stream.
- Errors mid-stream after several messages.
- Cancellation.
- Backpressure/flow control.
- Deadlines and reconnect semantics.

## 11. When Does the Pact Protobuf/gRPC Plugin Fit?

Pact provides a plugin framework to extend contract testing to protocols and content types beyond HTTP/plain messaging. The **Pact Protobuf/gRPC plugin** is listed in the Pact plugin directory for Protobuf/gRPC. It supports matching and verification for Protobuf messages and gRPC service calls.

Under the plugin model:
- One-way Protobuf messages can be described using asynchronous message Pact interactions.
- gRPC service method calls with requests and responses are described using synchronous interactions.
- The plugin supplies content matching and transport integration needed for Protobuf/gRPC.
- Consumer and provider verification run Pact with a compatible plugin.

The plugin requires a Pact implementation supporting Pact Specification V4 and the Pact plugin framework. The plugin must be installed in both consumer test and provider verification environments; having it on one developer's machine yet missing in CI prevents tests from initializing.

### When Does the Plugin Add Value?

- Consumers call native gRPC services and need to describe requests/responses.
- Providers need to verify interactions consumers actually use.
- Payloads are binary Protobuf rather than JSON.
- Teams want to track consumer/provider versions and verification evidence in Pact Broker.
- Teams want cross-language contracts, such as a Java consumer and a Go provider.

### When Is the Plugin Not Enough?

- Full streaming lifecycles not yet supported by the plugin need testing.
- TLS/mTLS, load balancing, retries, or network policies need verification.
- Database transactions and business side effects need testing.
- Performance, backpressure, or concurrency need verification.
- Schema evolution needs checking independently of consumer interactions.

These areas require gRPC integration tests, schema tooling, or specialized test suites.

## 12. Example Consumer Contract with the Pact Protobuf Plugin

Suppose a consumer needs to call `CatalogService.GetProduct`. The consumer test must describe:
- Service and method.
- Request message type.
- Fields the consumer requires.
- Response message type and matching rules.
- Transport/configuration required by the plugin.

Illustrative Pact plugin configuration snippet:

~~~java
builder
    .usingPlugin("protobuf")
    .expectsToReceive("get product request", "core/interaction/synchronous-message")
    .with(Map.of(
        "pact:proto", "src/test/proto/catalog.proto",
        "pact:proto-service", "catalog.v1.CatalogService",
        "pact:proto-method", "GetProduct",
        "pact:content-type", "application/grpc",
        "request.product_id", "KB-42",
        "response.id", "KB-42"
    ));
~~~

This snippet illustrates the plugin configuration concept, not a guaranteed copy-paste snippet for every Pact JVM/plugin release. Exact interaction types, configuration keys, content types, DSL builders, and request/response creation must follow the README and examples of the installed plugin version. Never guess configuration key names from `.proto` if the plugin documents a different configuration schema.

A real test should:
1. Install the exact plugin version.
2. Point to `.proto`/descriptors and messages/services/methods as required by the plugin.
3. Declare matchers for fields the consumer depends on.
4. Execute the real client against the mock interaction provided by the Pact plugin.
5. Produce a Pact V4 artifact.
6. Publish the Pact with consumer version and branch metadata.
7. Verify on the provider using the matching plugin version.

Never simply populate a builder and write a Pact file without executing the client; doing so fails to prove the consumer's generated gRPC client constructs the right RPC request.

## 13. Provider Verification with the gRPC Implementation

Provider-side verification must invoke the real service implementation. Example Java server:

~~~java
public final class CatalogGrpcService
        extends CatalogServiceGrpc.CatalogServiceImplBase {

    private final CatalogApplicationService catalog;

    public CatalogGrpcService(CatalogApplicationService catalog) {
        this.catalog = catalog;
    }

    @Override
    public void getProduct(
            GetProductRequest request,
            StreamObserver<Product> responseObserver) {

        catalog.findById(request.getProductId())
            .ifPresentOrElse(product -> {
                Product response = Product.newBuilder()
                    .setId(product.id())
                    .setName(product.name())
                    .setAvailable(product.available())
                    .build();

                responseObserver.onNext(response);
                responseObserver.onCompleted();
            }, () -> responseObserver.onError(
                Status.NOT_FOUND
                    .withDescription("Product not found")
                    .asRuntimeException()
            ));
    }
}
~~~

This illustrates a `grpc-java` server implementation. Spring integrations may register services using a starter or annotation; exact wiring depends on the gRPC server framework used by the project.

Provider verification must:
- Start the gRPC server or test server adapter.
- Prepare provider state, such as ensuring product `KB-42` exists.
- Invoke the exact fully qualified service/method.
- Verify the Protobuf response and gRPC status.
- Clean up fixtures safely.
- Record the provider version and Pact verification result.

Never mock `CatalogGrpcService` itself and treat the test as provider verification. Outbound dependencies beyond the boundary may be mocked, yet the method implementation being verified must actually run.

## 14. gRPC Integration Tests with an In-Process Server

Even when using a Pact plugin, testing the gRPC runtime directly remains valuable. `grpc-java` provides in-process server/channel utilities to test services without opening TCP ports.

Example JUnit structure:

~~~java
@Test
void returnsProductFromGrpcService() throws Exception {
    String serverName = InProcessServerBuilder.generateName();

    Server server = InProcessServerBuilder
        .forName(serverName)
        .directExecutor()
        .addService(new CatalogGrpcService(catalogApplicationService))
        .build()
        .start();

    ManagedChannel channel = InProcessChannelBuilder
        .forName(serverName)
        .directExecutor()
        .build();

    try {
        CatalogServiceGrpc.CatalogServiceBlockingStub stub =
            CatalogServiceGrpc.newBlockingStub(channel);

        Product response = stub.getProduct(
            GetProductRequest.newBuilder()
                .setProductId("KB-42")
                .build()
        );

        assertEquals("KB-42", response.getId());
        assertTrue(response.getAvailable());
    } finally {
        channel.shutdownNow();
        server.shutdownNow();
    }
}
~~~

Imports and lifecycle require `grpc-inprocess`/test utilities matching your `grpc-java` version. In JUnit Jupiter, server/channel lifecycle can be managed with an extension or test lifecycle callbacks to ensure cleanup on assertion failures. When tests must cover TLS, HTTP/2 network behavior, load balancing, or production interceptors, in-process tests are insufficient; supplement with network tests using a test server and port.

### When Is In-Process Sufficient?

- Verifying the generated client stub calls the right service method.
- Verifying service implementation request/response mapping.
- Verifying basic status mapping.
- Testing application logic independent of networking.

### When Is Network Integration Needed?

- TLS/mTLS and certificate validation.
- Transport-attached metadata/interceptors.
- Deadline propagation through proxies/gateways.
- HTTP/2 connection lifecycles.
- Load balancing, DNS, or service discovery.
- Compression and message size limits.
- Production-like server configuration.

## 15. Metadata, Deadlines, and gRPC Status Are Contract Behavior

`.proto` does not describe all of these behaviors. Consumers may depend on:
- `authorization` metadata headers.
- `x-correlation-id` or trace metadata.
- A `500 ms` deadline.
- `NOT_FOUND` when an ID does not exist.
- `INVALID_ARGUMENT` when a request lacks required data.
- `PERMISSION_DENIED` when roles lack permission.
- `UNAVAILABLE` when a dependency is temporarily down.
- `DEADLINE_EXCEEDED` when exceeding the deadline.

An RPC contract should identify behaviors meaningful to consumers. For example:
- Empty product ID must return `INVALID_ARGUMENT`.
- Missing product must return `NOT_FOUND`.
- Token lacking scope must return `PERMISSION_DENIED`.
- Calls exceeding deadlines must cancel or terminate per policy.

Pact interactions can verify certain request/response/status behaviors supported by the plugin. However, deadline propagation, retries, cancellation, and TLS may require gRPC integration tests. Never rely on schema compatibility checks to claim metadata or status semantics are protected.

## 16. Binary Protobuf and ProtoJSON Are Not a Single Contract

Protobuf messages can serialize to binary wire format or convert to JSON representation under ProtoJSON rules. The two forms are related yet not wholly equivalent.

Example message:

~~~proto
message Product {
  string product_id = 1;
  int64 stock_count = 2;
}
~~~

ProtoJSON normally renders field names in `lowerCamelCase` and 64-bit integers as JSON strings to prevent precision loss in JSON number implementations. Binary Protobuf uses field numbers and wire types.

Consequently:
- Renaming a field can leave binary wire unchanged while changing JSON keys.
- `int64` JSON representation may be a string.
- Enum names can appear in JSON.
- Unknown JSON fields may be rejected by parsers depending on options.
- JSON transcoding/gateways can behave differently from native gRPC.

If an API exposes both native gRPC and HTTP/JSON transcoding, test both surfaces. A Pact gRPC interaction does not automatically protect an HTTP gateway contract; an SCC HTTP contract can protect the gateway without replacing native gRPC verification.

## 17. Choosing Tools by Boundary Type

| Actual boundary | Appropriate tool | Primary evidence |
|---|---|---|
| REST/HTTP JSON | Spring Cloud Contract or Pact HTTP | Request/response interactions |
| Native gRPC unary | Pact Protobuf/gRPC plugin + `grpc-java` tests | RPC request/response and provider behavior |
| Protobuf messages over broker | Pact Protobuf message plugin or suitable messaging contract | Payload schema/consumer behavior |
| Protobuf schema evolution | Buf lint/breaking | Schema compatibility per ruleset |
| gRPC streaming | `grpc-java` integration tests and plugin if verified supported | Stream lifecycle/ordering/cancellation |
| REST gateway forwarding to gRPC | SCC/Pact HTTP for gateway + gRPC tests behind it | HTTP facade and native RPC tested separately |

One project can combine multiple tools:
- Buf checks `.proto` changes.
- `protoc` plugins generate Java/gRPC types.
- Pact plugin checks consumer/provider interactions.
- `grpc-java` tests verify runtime behaviors.
- SCC checks REST gateways or other event messaging.

Avoid choosing a plugin merely because the team already uses it for HTTP. Plugins must match the actual **content type, transport, and interaction shape**.

## 18. Do Not Confuse Pact Plugins with `protoc` Plugins

Both carry the word "plugin" yet play completely different roles.

| Criterion | `protoc` plugin | Pact plugin |
|---|---|---|
| Invoked by | Protobuf compiler | Pact framework/driver |
| Input | `.proto` definitions | Pact interaction config/content |
| Output | Generated Java/client/server code | Matching/transport capabilities for contract tests |
| Purpose | Produce code to compile and run | Describe, mock, and verify interactions |
| Example | `protoc-gen-grpc-java` | `pact-protobuf-plugin` |
| Does not prove | Provider runtime behavior | Any behavior beyond described interactions |

Buf also supports remote plugins and code generation integrations, yet `buf generate` and `buf breaking` are separate operations: one generates code, while the other compares schemas against a baseline.

## 19. Plugin Compatibility and Runtime Prerequisites

A contract plugin is useful only when every relevant environment can load and run the exact plugin version.

For the Pact Protobuf/gRPC plugin, check:
- Pact implementation/driver supports Pact V4 and the plugin framework.
- Plugin binary is installed in the consumer test environment.
- Plugin binary is installed in the provider verification environment.
- Plugin version and manifest are compatible.
- `.proto`/descriptors are provided as required by the plugin.
- Transport endpoint/server configuration is correct.
- CI has permission to fetch plugin artifacts.
- Plugin version is pinned so tests are reproducible.

If consumer tests run plugin version A while provider verification runs version B with different matching behavior, the same Pact artifact can yield unexpected results. Record the plugin version in build metadata.

### Plugin Lifecycle

Pact plugins can run as separate processes managed by the Pact driver. Therefore test environments need:
- Platform-appropriate binary/manifest.
- Execute permissions.
- Plugin cache/install path.
- Process lifecycle cleanup.
- Local network/port access if the plugin starts a transport server.
- Diagnostic logging that avoids exposing secrets.

Do not assume a plugin is merely a JAR dependency. Some Pact plugins are standalone binaries installed separately.

## 20. Versioning Schemas, Generated Code, and Contract Artifacts

At least four versions must be distinguished:

1. **Schema version:** package/API version in `.proto`, such as `catalog.v1`.
2. **Generated code/toolchain version:** `protoc`, `grpc-java` plugin, and runtime libraries.
3. **Pact participant version:** consumer/provider build version publishing Pacts or verification results.
4. **Application deployment version:** artifact running in an environment.

These four versions do not need identical numbers. However, a mapping must trace which provider build was verified against which schema/contract and which version is deployed.

A release pipeline should record:
- Git commit of `.proto`.
- Buf baseline/ruleset.
- `protoc` and `grpc-java` plugin versions.
- Generated code artifact/build identity.
- Pact consumer/provider versions and plugin version.
- Provider verification results.
- Application artifact digest and deployment record.

Recording only `catalog.v1` without the schema commit makes it impossible to reproduce the exact verified contract.

## 21. CI/CD Pipeline for Protobuf and gRPC

A pipeline can be structured as:

~~~mermaid
flowchart TD
    A["Pull request: .proto + service code"]
    B["Buf lint"]
    C["Buf breaking vs baseline"]
    D["protoc + gRPC code generation"]
    E["Compile consumer/provider"]
    F["Pact Protobuf/gRPC consumer tests"]
    G["Provider verification"]
    H["gRPC integration tests"]
    I["Publish schema/contract evidence"]
    J["Compatibility and deployment gate"]

    A --> B --> C --> D --> E
    E --> F --> G --> H --> I --> J
~~~

Actual ordering may vary across monorepos or independent repositories. Several tests can run in parallel once schema checks and codegen finish.

### Pull Request Gate

- Buf lint passes with zero policy errors.
- Breaking check runs against the right baseline.
- Code generation succeeds.
- Consumer and provider compile cleanly.
- Consumer Pact interaction tests execute.
- Provider verification executes against the real implementation.
- Required runtime tests execute, including status/deadline/metadata checks.
- Reports record versions and artifacts.

### Release Gate

- Schema compatibility is checked across relevant consumer surfaces (binary, JSON, generated source).
- Provider verification results link to the exact build candidate.
- Deployed consumer versions are evaluated under the compatibility policy.
- Artifacts are immutable with clear provenance.
- Deployment ordering avoids windows where consumers call nonexistent methods.
- Rollback/migration strategies are defined when schema/service evolution requires overlap.

## 22. Case Study: Swapping Field Numbers

Old schema:

~~~proto
message Product {
  string id = 1;
  string name = 2;
}
~~~

New schema:

~~~proto
message Product {
  string id = 2;
  string name = 1;
}
~~~

Field names stayed the same while field numbers were swapped. An old serialized message carries tag `1` for `id` and tag `2` for `name`; a new client decodes tag `1` as `name` and tag `2` as `id`. This is a severe wire-breaking change.

**Remediation:**
- Never change published field numbers.
- Do not renumber tags just to tidy source layout.
- When removing a field, reserve both its number and name.
- Run `buf breaking` against the baseline.
- Introduce a new package version only when migration policy truly requires it.
- Verify consumers and providers against supported schema versions.

Regenerating Java classes cannot fix this; regeneration merely reflects the new schema, allowing everything to compile while old wire data gets misdecoded.

## 23. Case Study: Renaming a Field While Keeping the Field Number

Old schema:

~~~proto
message Product {
  string product_id = 1;
}
~~~

New schema:

~~~proto
message Product {
  string sku = 1;
}
~~~

Binary wire field number and type remain unchanged, so binary payloads remain readable. However:
- Generated Java accessors change from `getProductId()` to `getSku()`.
- ProtoJSON field names change to `sku` unless `json_name` is preserved.
- Consumer code may fail to compile.
- HTTP gateway/JSON clients may fail to deserialize as before.

This demonstrates why `WIRE` alone is insufficient for many organizations. When consumers depend on generated source or JSON transcoding, select appropriate rulesets like `PACKAGE`, `FILE`, or `WIRE_JSON` per policy. `json_name` can preserve JSON property names in certain migrations, though test it thoroughly and never treat it as a fix for generated source breaks.

## 24. Case Study: Adding an RPC Method

Provider adds:

~~~proto
service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc ListProducts(ListProductsRequest) returns (ListProductsResponse);
}
~~~

Adding a method generally does not break older consumers at the wire/service-method level if packages, services, and existing methods remain intact. However, you still need:
- New generated server/client code.
- Provider implementation actually registering the method.
- New consumers calling `ListProducts` deployed only after the provider supports it.
- Provider verification tests covering the new interaction.
- Compatibility gates enforcing deployment order.

Buf may not classify adding a method as breaking under its ruleset. Still, Pact/provider behavior tests must prove the new method actually works. Schema-compatible does not mean feature-ready.

## 25. Case Study: Changing Unary to Streaming

Before:

~~~proto
rpc GetProduct(GetProductRequest) returns (Product);
~~~

After:

~~~proto
rpc GetProduct(GetProductRequest) returns (stream Product);
~~~

This alters the RPC shape. Blocking stubs, async stubs, and server handlers all have different contracts and lifecycles. An older client expecting one response will not automatically adapt into a stream subscriber.

Design a new method or version the service/package appropriately:
- Keep the unary method during consumer migration.
- Add a streaming method with clear naming and semantics.
- Test cancellation, completion, ordering, and backpressure.
- Verify Pact plugin support for streaming; if unsupported, use `grpc-java` runtime tests.
- Retire the unary method only when older consumer versions are no longer supported.

Never just add `stream` to `returns` in `.proto`, regenerate code, and declare compatibility.

## 26. Spring Boot Integration and Service Testing

In Java/Spring, gRPC services can be registered with the server via a framework or starter. How services are annotated, beans injected, ports configured, and lifecycles managed depends on the integration library selected.

A service class can extend the generated base:

~~~java
public class CatalogGrpcService
        extends CatalogServiceGrpc.CatalogServiceImplBase {
    // Implement RPC methods.
}
~~~

Provider tests should verify:
- The Spring context instantiates the service bean.
- The gRPC server registers the service.
- Interceptors and security configurations apply.
- Generated clients invoke the right methods.
- Provider states and fixtures are prepared.
- Channels and servers shut down cleanly after tests.

When using `@SpringBootTest` with a random port, read the assigned port from test configuration rather than hard-coding it. In-process tests may bypass TLS, network interceptors, or load balancers. Choose test topology according to the behavior being protected.

## 27. Error Contracts: gRPC Statuses and Error Details

Consumers frequently depend on status codes:
- `INVALID_ARGUMENT`: invalid request.
- `NOT_FOUND`: resource does not exist.
- `ALREADY_EXISTS`: duplicate resource.
- `PERMISSION_DENIED`: authenticated but lacks permission.
- `UNAUTHENTICATED`: missing or invalid credentials.
- `RESOURCE_EXHAUSTED`: quota/limit exceeded.
- `UNAVAILABLE`: service or dependency temporarily unavailable.
- `DEADLINE_EXCEEDED`: deadline exceeded.

Do not test only happy-path responses. When consumers use retry policies, distinguish retryable from non-retryable statuses. For instance, retrying `UNAVAILABLE` may make sense, whereas retrying `INVALID_ARGUMENT` generally cannot fix the request.

When using richer error models or Protobuf error details, contracts may need to verify error detail types and fields. A test asserting only the status code can miss changes in error metadata consumers rely on for display or retry decisions.

## 28. Metadata, Authentication, and Tenant Isolation

gRPC metadata lives outside the `.proto` message body. Consumers can pass authorization tokens, correlation IDs, tenant IDs, or tracing headers via metadata.

Tests should check:
- Correct metadata keys.
- Required metadata presence.
- Provider returns the right status when metadata is missing or invalid.
- Tenant metadata does not leak across requests.
- Interceptors do not strip metadata when forwarding.
- Secrets used in tests are synthetic fixtures.

A Pact plugin or interaction matcher may protect metadata if the plugin/driver exposes suitable configuration. Otherwise, gRPC integration tests must verify metadata and interceptor behavior. Never assume Protobuf schema linting covers metadata.

## 29. Deadlines, Cancellation, and Retries

Deadlines are a core part of RPC behavior. A consumer setting too tight a deadline can receive `DEADLINE_EXCEEDED`; providers should cancel unnecessary work when frameworks/applications support propagation.

Valuable tests:
- Provider responds within simulated SLAs.
- Consumer deadlines propagate and apply properly.
- Calls cancel when the caller cancels.
- Retries do not duplicate unsafe side effects.
- Idempotency keys or request identities protect writes.
- `UNAVAILABLE` and `RESOURCE_EXHAUSTED` are handled per policy.

A single contract interaction can verify certain statuses/responses, yet cannot by itself prove retry timing, cancellation propagation, or concurrency behavior. Use dedicated integration or performance tests for those claims.

## 30. Managing Descriptors and Schema Artifacts

Beyond `.proto` sources, teams can store compiled Protobuf descriptor sets for tooling and verification. Descriptors capture compiled schemas, useful when consumers and providers do not share a source checkout or when plugins need descriptor inputs.

A pipeline can:
- Build descriptor sets from `.proto`.
- Version and publish descriptors alongside schema artifacts.
- Record commit, compiler version, and import dependencies.
- Supply versioned descriptors to Pact plugins or other tooling where supported.
- Never leave stale descriptors after schema updates.

If a Pact plugin requires `.proto` files and imported dependencies, ensure they exist in the test workspace or packaged artifacts per plugin instructions. Never assume every plugin accepts descriptor sets identically.

## 31. Schema Registries and Buf Schema Registry

A schema or module registry helps:
- Publish schema versions.
- Manage dependencies across proto modules.
- Store baselines for breaking checks.
- Review schema changes.
- Distribute schemas/descriptors to consumer and provider teams.

Buf Schema Registry is one option in the Buf ecosystem. Regardless of registry choice, distinguish:
- Schema published.
- Code generated.
- Provider implemented.
- Pact/contract interactions verified.
- Application deployed.

A published schema does not prove the provider RPC works. A passing Pact check does not prove all schema evolution rules are followed if the test covers only one interaction. Keep these pieces of evidence separate.

## 32. Boundaries with Spring Cloud Contract and Messaging

SCC remains valuable in systems containing gRPC:
- Testing REST facades calling gRPC.
- Testing HTTP management/admin endpoints.
- Testing message broker event contracts supported by SCC adapters.
- Generating stubs for those boundaries.

However, when the boundary is directly native gRPC:
- Do not force an RPC into a synthetic HTTP DSL interaction.
- Do not test only a JSON gateway when consumers invoke binary gRPC.
- Choose the Pact Protobuf/gRPC plugin or appropriate gRPC runtime tests.
- Use Buf to guard `.proto` schema evolution.

When Protobuf events are published to Kafka, that is message transport rather than gRPC RPC. You can use Pact asynchronous message interactions/plugins for Protobuf payloads, while adding dedicated broker integration tests for partitions, keys, ordering, retries, and offsets.

## 33. Decision Table for Selecting Plugins and Tools

| Question | If yes | Appropriate tool/check |
|---|---|---|
| Consumers call REST/HTTP JSON? | Yes | SCC HTTP DSL or Pact HTTP |
| Consumers call native gRPC unary? | Yes | Pact Protobuf/gRPC plugin + `grpc-java` tests |
| Payload is a one-way Protobuf event? | Yes | Pact Protobuf message interaction and messaging integration tests |
| Need to block field number/type changes? | Yes | `buf breaking` against baseline |
| Need to protect generated Java API compatibility? | Yes | Buf `FILE`/`PACKAGE` rules + compile consumers |
| Using ProtoJSON/transcoding? | Yes | Buf `WIRE_JSON` + gateway contract tests |
| Using streaming RPCs? | Yes | Verify plugin support; `grpc-java` streaming integration tests |
| Need TLS/deadlines/retries/metadata? | Yes | Runtime integration tests, interceptor tests |
| Need provider business state and database behavior? | Yes | Provider verification/application integration tests |
| Need to know whether deployed versions are compatible? | Yes | Pact Broker/deployment metadata or equivalent release policy |

Never choose a plugin solely because the stack is Java/Spring. Choose based on the actual wire protocol, payload encoding, and interaction pattern.

## 34. Common Anti-Patterns

| Anti-pattern | Consequence | Better practice |
|---|---|---|
| Using SCC HTTP DSL to claim native gRPC is verified | Wrong transport and interaction model | Use gRPC plugin/test harness |
| Running only `protoc` and calling contract passing | Proves only codegen | Buf breaking + consumer/provider tests |
| Using only Buf breaking | Schema compatible while method behavior can still fail | RPC interaction verification |
| Changing field numbers to tidy schema | Wire data gets misdecoded | Preserve tags, reserve deleted numbers |
| Renaming fields without considering ProtoJSON | JSON clients can fail | `WIRE_JSON` checks and gateway tests |
| Assuming unary plugin tests cover streaming | Misses lifecycle/ordering/cancellation | Streaming integration tests |
| Mocking the provider service itself during verification | Real implementation never runs | Start the provider gRPC service |
| Not pinning `protoc`/plugin/runtime versions | Generated code is non-reproducible | Version catalogs/BOM/toolchain pinning |
| Conflating schema version with app deployment version | Loss of provenance | Map schemas, builds, and deployments |
| Testing only the happy path | Status/auth/error behaviors go unprotected | Negative RPC interactions |
| Ignoring metadata | Auth/tracing/tenant behavior drifts | Metadata/interceptor tests |
| Treating schema registry publish as provider readiness | Schema exists while server lacks implementation | Provider verification and deployment evidence |

## 35. Protobuf/gRPC Contract Review Checklist

- [ ] Identified whether boundary is native gRPC, REST gateway, or broker message.
- [ ] Package, service, and method names reviewed.
- [ ] Request/response message types are accurate.
- [ ] Published field numbers are never reused.
- [ ] Field types/cardinality are not changed arbitrarily.
- [ ] Deleted fields reserve both number and name.
- [ ] Enum numbers/names are managed safely.
- [ ] `optional`/presence/`oneof` semantics are clear.
- [ ] ProtoJSON compatibility is evaluated if JSON clients exist.
- [ ] Buf lint and breaking checks run against the right baseline.
- [ ] `protoc` and `grpc-java` plugin versions are pinned.
- [ ] Generated Java code compiles across consumers and providers.
- [ ] Contract test plugin supports exact content type/transport/mode.
- [ ] Pact plugin is installed at the right version in consumer and provider CI.
- [ ] Unary/streaming support is verified, never guessed.
- [ ] Consumer tests call the real generated gRPC client.
- [ ] Provider verification executes the real implementation.
- [ ] Critical metadata, statuses, and error details are checked.
- [ ] Deadlines/cancellations/retries are tested if consumers rely on them.
- [ ] TLS/network behavior is tested under appropriate topology.
- [ ] Provider states and fixtures are isolated.
- [ ] Schema/contract/provider/app versions have clear provenance.
- [ ] CI never treats codegen or schema passes as RPC behavior PASS.
- [ ] Release gates evaluate deployed consumer versions against provider candidates.

## 36. Scenario Exercises

### Scenario A — `protoc` Succeeds Yet RPC Returns `UNIMPLEMENTED`

The generated client compiles, yet calling `CatalogService.GetProduct` returns `UNIMPLEMENTED`.

**Analysis:** Code generation reflects only `.proto`; the provider may not have registered the service/method or may be running an older version. Provider runtime verification and deployment version checks are needed.

### Scenario B — Buf `WIRE` Passes Yet Java Consumer Compilation Fails

The team renamed a field while keeping its field number and type. Binary wire remains compatible, yet the generated Java accessor changed.

**Analysis:** The `WIRE` ruleset protects binary wire compatibility, not the full generated source API. Use `FILE`/`PACKAGE` appropriately and compile consumer sources.

### Scenario C — Buf Passes Yet ProtoJSON Gateway Fails

Provider renamed a JSON field via a Protobuf field rename. Native binary clients still parse, while REST gateway consumers fail to read the old property.

**Analysis:** `WIRE_JSON` compatibility checks and HTTP gateway contract tests are required. Native gRPC Pact interactions do not replace gateway tests.

### Scenario D — Pact Unary Interaction Passes Yet Stream Hangs

Plugin tests verify `GetProduct` succeeds; server-streaming `WatchStock` fails to complete when the consumer cancels.

**Analysis:** Unary PASS does not cover streaming lifecycles. Add `grpc-java` streaming tests for completion, cancellation, deadlines, and ordering; verify plugin support for that mode before relying on it.

### Scenario E — Consumer Sends Wrong Tenant Metadata

Protobuf request is valid, yet tenant metadata is omitted and the provider returns cross-tenant data in tests.

**Analysis:** Schemas do not capture transport metadata. Interceptor/metadata tests, authorization policies, and cross-tenant isolation tests are needed.

### Scenario F — Provider Returns HTTP/2 `200` with gRPC Status `NOT_FOUND`

Someone checks only the HTTP status and concludes the RPC succeeded.

**Analysis:** gRPC statuses travel in gRPC protocol metadata/trailers. Consumers must inspect `StatusRuntimeException`/status codes and error details per contract.

### Scenario G — Adding an Optional Field Breaks a ProtoJSON Consumer

Old binary consumers ignore the unknown field, yet an older JSON parser rejects the new field.

**Analysis:** Binary wire compatibility does not automatically guarantee JSON compatibility. Run `WIRE_JSON` checks and gateway tests; check parser unknown-field options.

### Scenario H — Using an SCC HTTP Stub Instead of a gRPC Provider

Consumer tests call an HTTP mock server and the team declares the gRPC service contract-verified.

**Analysis:** The test only verifies an HTTP facade/mock, not the native gRPC service/method. Use the Pact Protobuf/gRPC plugin or `grpc-java` integration tests for native RPCs.

### Scenario I — Provider Verification Runs on a Mock Service

The provider test injects a mock implementation instead of `CatalogGrpcService`, and Pact verification passes.

**Analysis:** The test never executes the real provider implementation. Mock only external dependencies; start the real gRPC service and verify real methods.

### Scenario J — Field Numbers Swapped While Everything Compiles

Both generated Java versions compile, yet binary payloads from old clients are misdecoded by the new server.

**Analysis:** Compilation does not prove wire compatibility. `buf breaking` must check schemas against the baseline; keep field numbers stable and reserve deleted tags.

## 37. References

- [Pact plugin directory](https://docs.pact.io/plugins/directory): plugin catalog, including the Pact Protobuf/gRPC plugin.
- [Pact Protobuf/gRPC plugin repository](https://github.com/pact-foundation/pact-protobuf-plugin): goals, Pact V4/plugin framework requirements, and Protobuf/gRPC interaction examples.
- [Pact plugin overview](https://docs.pact.io/implementation_guides/pact_plugins): driver architecture, plugin lifecycle, and capabilities.
- [Buf breaking change detection](https://buf.build/docs/breaking/): comparing current schemas against baselines and compatibility categories.
- [Buf breaking rules](https://buf.build/docs/breaking/rules/): rules for field numbers, types, names, and enum evolution.
- [Buf configuration](https://buf.build/docs/configuration/): configuring lint and breaking checks in workspaces.

Plugin versions, test DSL syntax, and streaming support levels evolve over time. Before adopting them in real builds, verify the README/release notes of your exact Pact plugin, Pact driver, `grpc-java`, `protoc`, Buf, and Spring Cloud Contract versions. Do not treat illustrative snippets in this lesson as complete build configurations for every version.

## Conclusion

Protobuf schemas, gRPC service interactions, and runtime behaviors are related yet distinct layers. `protoc` and codegen plugins generate Java classes and stubs; Buf checks schemas and breaking changes; the Pact Protobuf/gRPC plugin extends contract testing to Protobuf messages and gRPC interactions; and `grpc-java` integration tests verify runtime details such as streaming, metadata, deadlines, statuses, and TLS.

**Choose plugins according to the actual protocol and interaction shape.** For native gRPC unary calls, combine schema checks, Pact Protobuf/gRPC interactions, and provider verification; for streaming or transport behaviors unsupported by plugins, add dedicated tests on the gRPC runtime. When a REST gateway exists, protect it with separate HTTP contracts. When schema baselines, toolchain versions, consumer/provider evidence, and deployment provenance are managed together, teams catch breaking changes before they become integration failures.
