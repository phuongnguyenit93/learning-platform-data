# Protobuf, gRPC và vai trò của plugin hợp đồng phù hợp

Khi hai service Java/Spring giao tiếp qua gRPC, hợp đồng tích hợp không còn là một HTTP request/response JSON thông thường. Consumer gọi một RPC được định danh bằng service và method; request/response được mã hóa theo Protocol Buffers; transport sử dụng HTTP/2; metadata, status, deadline và kiểu streaming cũng ảnh hưởng đến behavior. Vì vậy, chọn công cụ kiểm thử theo đúng giao thức là điều quan trọng: một contract test HTTP chạy xanh không tự chứng minh gRPC method tương thích.

**Protobuf định nghĩa cấu trúc dữ liệu và số hiệu field; gRPC định nghĩa cách gọi service/method qua transport; plugin hợp đồng bổ sung khả năng mô tả và xác minh tương tác mà framework gốc chưa hiểu.** Trong thực tế, có thể kết hợp ba lớp công cụ:

- **protoc và plugin code generation** sinh Java message classes, gRPC client stubs và server base classes từ file .proto.
- **Buf** lint schema, kiểm tra breaking changes giữa phiên bản Protobuf và quản lý schema baseline.
- **Pact Protobuf/gRPC plugin** mở rộng Pact để mô tả và verify Protobuf messages hoặc gRPC service interactions.
- **Spring Cloud Contract (SCC)** phù hợp với các HTTP contracts và messaging contracts mà hệ sinh thái của nó hỗ trợ; không nên giả định HTTP DSL tiêu chuẩn tự kiểm tra native gRPC RPC.
- **gRPC test utilities và integration tests** kiểm tra behavior của service thực, lifecycle, interceptor, deadline, streaming và broker/network khi cần.

Bài học thuộc chương **Đặc tả và lược đồ**, trong phạm vi tự động hóa contract testing bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là phân biệt schema compatibility với service interaction compatibility, xác định plugin phù hợp và thiết kế pipeline để kiểm tra cả consumer lẫn provider.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Protobuf schema, gRPC service contract và contract test.
2. Giải thích vì sao .proto không chỉ là một Java DTO.
3. Nhận diện các thành phần của gRPC RPC: package, service, method, request, response, metadata, status và streaming mode.
4. Hiểu vai trò khác nhau giữa protoc code generation, Buf breaking checks và Pact plugin.
5. Chọn công cụ phù hợp giữa Spring Cloud Contract, Pact Protobuf/gRPC plugin và gRPC integration tests.
6. Nhận diện các thay đổi Protobuf có thể phá vỡ wire format, generated source hoặc JSON representation.
7. Thiết kế consumer và provider tests cho gRPC unary calls.
8. Phân biệt message contract một chiều với gRPC request/response.
9. Đánh giá giới hạn của plugin đối với client/server/bidirectional streaming.
10. Tổ chức versioning, schema registry/baseline và CI/CD compatibility gates.
11. Kết hợp schema checks với behavior verification mà không coi một lớp là bằng chứng thay thế lớp còn lại.

## 2. Protobuf và gRPC giải quyết hai phần khác nhau

**Protocol Buffers (Protobuf)** là định dạng mô tả cấu trúc dữ liệu và serialization. File .proto định nghĩa message types, field names, field numbers, scalar types, enums, nested messages, oneof và service definitions.

**gRPC** là framework RPC sử dụng service definitions và transport. Một service khai báo các RPC methods; mỗi method có request type, response type và kiểu trao đổi: unary hoặc streaming.

Ví dụ:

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

Từ một định nghĩa này, toolchain có thể sinh:
- Java classes cho GetProductRequest và Product.
- Serialization/deserialization code.
- gRPC client stub.
- Server base class/interface để provider implement.
- Descriptor metadata phục vụ reflection hoặc tooling khi được cấu hình.

Nhưng file .proto **không tự kiểm tra**:
- Consumer gọi method nào trong thực tế.
- Provider có trả status đúng trong mọi trường hợp không.
- Deadline/cancellation được xử lý ra sao.
- Metadata có được truyền đúng không.
- Provider có gọi database hoặc business logic đúng không.
- Client có xử lý error/status và response fields đúng không.

Đó là lý do cần schema lint/breaking checks và contract/integration tests bổ sung.

## 3. Anatomy của một gRPC interaction

Một unary RPC có thể hình dung:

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

Các thành phần quan trọng:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Package | catalog.v1 | Namespace cho service và message |
| Service | CatalogService | Nhóm RPC methods |
| Method | GetProduct | Operation consumer gọi |
| Request type | GetProductRequest | Schema của input message |
| Response type | Product | Schema của output message |
| RPC path | /catalog.v1.CatalogService/GetProduct | Định danh method trên gRPC transport |
| Metadata | authorization, trace-id | Thông tin đi kèm call |
| gRPC status | OK, NOT_FOUND, INVALID_ARGUMENT | Kết quả RPC |
| Deadline | 500 ms | Giới hạn thời gian call |
| Streaming mode | unary, client/server/bidi | Cách trao đổi message |

Một HTTP response status 200 ở transport layer không đồng nghĩa RPC thành công. gRPC status được truyền trong gRPC protocol metadata/trailers. Consumer phải xử lý đúng status code và chi tiết lỗi của gRPC.

## 4. Ba lớp cần được kiểm tra

Không có một plugin duy nhất tự động chứng minh toàn bộ gRPC contract. Nên phân biệt:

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

| Lớp | Công cụ tiêu biểu | Câu hỏi được trả lời |
|---|---|---|
| Schema/code generation | protoc, protobuf Gradle/Maven plugin | Có thể sinh code từ schema không? |
| Schema compatibility | Buf lint/breaking, schema registry policy | Thay đổi schema có phá generated clients, wire data hoặc JSON mapping không? |
| RPC interaction contract | Pact Protobuf/gRPC plugin | Consumer gọi method nào, gửi request gì và cần response nào? |
| Runtime/integration | grpc-java test utilities, Spring test, Testcontainers | Service thực có bind, authorize, xử lý deadline, status và business behavior đúng không? |

**Code generation không phải contract verification.** Việc compiler sinh được CatalogServiceBlockingStub chỉ cho thấy schema hợp lệ ở mức compile; không chứng minh server triển khai RPC đúng.

## 5. Vì sao plugin HTTP contract thông thường chưa đủ?

Spring Cloud Contract có DSL và plugin hỗ trợ provider verification, stub generation cho các HTTP interactions và messaging integrations mà hệ sinh thái của nó hỗ trợ. Với REST API, request có method, path, query, headers và body; generated tests có thể gọi HTTP endpoint.

Native gRPC khác ở các điểm:
- RPC method được định danh bằng service/method, không phải REST route do ứng dụng tùy ý thiết kế.
- Request/response thường là Protobuf binary, không phải JSON body mặc định.
- HTTP/2 và gRPC framing/status semantics là một phần transport.
- Unary và streaming có lifecycle khác nhau.
- Metadata và deadlines có semantics riêng.

Có thể dùng Spring Cloud Contract để kiểm tra một **HTTP gateway/facade** chuyển REST/JSON sang gRPC, hoặc một messaging boundary được adapter hỗ trợ. Nhưng nếu consumer gọi trực tiếp CatalogService/GetProduct qua gRPC, một SCC HTTP contract cho /api/products/{id} chỉ kiểm tra facade khác; nó không tự xác minh native RPC.

Quyết định thực tế:
- REST gateway: SCC HTTP contract có thể phù hợp.
- Message broker truyền Protobuf event: dùng message contract/plugin phù hợp với payload và transport.
- Native gRPC unary RPC: cân nhắc Pact Protobuf/gRPC plugin và gRPC integration tests.
- Streaming RPC: kiểm tra rõ plugin/framework có hỗ trợ đúng mode; nếu không, bổ sung test chuyên biệt trên gRPC runtime.

## 6. Vai trò của protoc và plugin code generation

protoc là compiler của Protobuf. Nó đọc .proto và gọi các code generation plugins để sinh source cho ngôn ngữ hoặc framework.

Trong Java/gRPC, thường có ít nhất:
- protoc: sinh Java message classes.
- protoc-gen-grpc-java: sinh gRPC service stubs và base classes.

Một ví dụ Gradle Kotlin DSL giản lược:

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

Đây là ví dụ minh họa cấu hình plugin Gradle; chọn version tương thích với JDK, Gradle, protobuf runtime và grpc-java. Plugin code generation có thể thay đổi DSL theo release. Trong dự án thật, quản lý các version qua version catalog hoặc dependency management để tránh compiler/runtime lệch nhau.

### Plugin code generation làm gì?

- Tìm file .proto trong source sets.
- Chạy protoc.
- Gọi plugin sinh code cho Java và gRPC.
- Đưa generated source vào compile source set.
- Có thể sinh descriptor hoặc metadata tùy cấu hình.

### Nó không làm gì?

- Không tự tạo Pact contract.
- Không tự kiểm tra consumer/provider compatibility.
- Không tự phát hiện mọi breaking schema changes so với baseline.
- Không kiểm tra server runtime trả response đúng.
- Không kiểm tra authorization, deadline hoặc retry policy.

Nếu compile thất bại vì generated source mismatch, xem toolchain. Nếu code compile nhưng interaction sai, cần behavior tests.

## 7. Buf: lint và kiểm tra breaking changes cho Protobuf

Buf là toolchain dành cho Protobuf schema. Hai khả năng thường dùng:
- **Lint:** kiểm tra quy ước và cấu trúc schema.
- **Breaking change detection:** so sánh schema hiện tại với một baseline trước đó.

Ví dụ buf.yaml:

~~~yaml
version: v2

breaking:
  use:
    - FILE
~~~

FILE là nhóm quy tắc chặt, bảo vệ cả compatibility của generated source theo file. Buf có các category như FILE, PACKAGE, WIRE_JSON và WIRE. Category càng chặt càng bao phủ thêm các lớp tương thích; lựa chọn cần phù hợp với API consumers, ngôn ngữ sinh code và việc có dùng ProtoJSON hay không.

Một lệnh kiểm tra baseline Git:

~~~bash
buf breaking --against '.git#branch=main'
~~~

Lệnh này so sánh schema trong workspace hiện tại với schema trên nhánh main theo cấu hình breaking rules. Baseline có thể là Git ref, module trên Buf Schema Registry hoặc một input mà Buf hỗ trợ.

### Các lớp tương thích không giống nhau

| Category | Điều được bảo vệ | Ví dụ rủi ro |
|---|---|---|
| FILE | Generated source theo từng file | Di chuyển message sang file khác có thể phá import |
| PACKAGE | Generated source trong phạm vi package | Đổi package/type có thể phá client source |
| WIRE_JSON | Binary wire format và JSON encoding | Đổi field name ảnh hưởng ProtoJSON clients |
| WIRE | Binary Protobuf wire format | Đổi field number hoặc type không tương thích |

Không phải mọi thay đổi bị một category chặn đều làm binary wire data không đọc được. Ví dụ đổi field name thường không đổi wire encoding nếu field number/type giữ nguyên, nhưng có thể phá generated source và JSON clients. Vì vậy, chọn WIRE duy nhất có thể quá lỏng nếu consumer dùng generated Java API hoặc JSON transcoding.

### Buf không thay thế RPC behavior tests

Buf có thể phát hiện schema thay đổi phá compatibility theo ruleset. Nó không biết provider có thực sự implement GetProduct, có trả NOT_FOUND khi thiếu sản phẩm hay có áp dụng authorization đúng không. Cần service interaction contracts hoặc integration tests cho behavior.

## 8. Những quy tắc Protobuf evolution quan trọng

Ví dụ schema ban đầu:

~~~proto
message Product {
  string id = 1;
  string name = 2;
  bool available = 3;
}
~~~

### 8.1. Không bao giờ tái sử dụng field number

Nếu xóa field available = 3, không dùng số 3 cho một field mới. Binary data cũ có thể bị diễn giải sai. Hãy reserve số và tên:

~~~proto
message Product {
  string id = 1;
  string name = 2;

  reserved 3;
  reserved "available";
}
~~~

### 8.2. Thêm field thường tương thích wire, nhưng vẫn phải xét JSON/API behavior

~~~proto
message Product {
  string id = 1;
  string name = 2;
  bool available = 3;
  string stock_label = 4;
}
~~~

Protobuf binary readers thường bỏ qua unknown fields theo quy tắc wire format, nên thêm field thường an toàn ở lớp wire. Nhưng consumer có thể cần field mới; ProtoJSON clients cũ có thể từ chối unknown JSON fields tùy parser/options. Hãy kiểm tra đúng category và parser behavior.

### 8.3. Đổi field type là nguy hiểm

~~~proto
message Product {
  string id = 1;
  int32 name = 2; // Sai: type thay đổi ở cùng field number.
}
~~~

Đổi type có thể thay wire type, generated Java type và JSON representation. Ngay cả một số scalar type dùng cùng wire type vẫn có thể gây lỗi do range, source API hoặc semantics. Đừng dựa vào việc một số cặp type có encoding tương tự; hãy tránh đổi type của field đã công bố.

### 8.4. Đổi tên field có tác động nhiều lớp

Đổi stock_label thành availability_label nhưng giữ số field có thể giữ binary wire compatibility, song generated Java accessor và JSON property name thay đổi. Nếu consumer dùng ProtoJSON hoặc generated Java code, đây vẫn có thể là breaking change.

### 8.5. Enum cần giữ số và reserve giá trị đã xóa

~~~proto
enum ProductStatus {
  PRODUCT_STATUS_UNSPECIFIED = 0;
  PRODUCT_STATUS_ACTIVE = 1;
  PRODUCT_STATUS_DISCONTINUED = 2;
}
~~~

Giữ giá trị zero làm default rõ ràng. Khi xóa một enum value, reserve cả số và tên để tránh tái sử dụng về sau. Client cũ và mới cũng cần xử lý unknown enum values theo runtime/language behavior.

### 8.6. Oneof, optional và presence

optional, oneof, repeated fields và scalar fields có semantics về presence khác nhau. Với proto3 implicit presence, giá trị default có thể khó phân biệt với field không được gửi. Nếu consumer cần biết “không có field” khác “field được gửi với false/0/empty”, hãy dùng presence semantics phù hợp và viết tests cho cả hai trường hợp.

## 9. Service definition và RPC compatibility

Một gRPC service có thể định nghĩa nhiều methods:

~~~proto
service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc ListProducts(ListProductsRequest) returns (ListProductsResponse);
  rpc WatchStock(WatchStockRequest) returns (stream StockUpdate);
}
~~~

Thay đổi service contract không chỉ nằm ở message fields.

Các thay đổi cần review:
- Đổi package hoặc service name làm RPC fully qualified path đổi.
- Đổi method name làm client stub gọi path khác.
- Đổi request/response message type có thể phá generated source hoặc wire behavior.
- Đổi unary thành client/server/bidirectional streaming là thay đổi interaction model.
- Thêm method thường không phá binary clients cũ, nhưng code generation/API surface thay đổi.
- Đổi metadata requirements, auth scopes, deadlines hoặc status behavior có thể phá consumer dù .proto không đổi.

Buf schema breaking checks chủ yếu xét Protobuf schema compatibility theo rules; không thay thế mọi kiểm tra behavior của gRPC service. Cần service interaction contracts hoặc integration tests cho những cam kết ngoài schema.

## 10. gRPC unary và streaming khác nhau thế nào?

| RPC shape | Request/response | Ví dụ | Điều cần kiểm tra |
|---|---|---|---|
| Unary | Một request, một response | GetProduct | Input, output, status, metadata |
| Server streaming | Một request, nhiều response | WatchStock | Sequence, completion, cancellation |
| Client streaming | Nhiều request, một response | UploadEvents | Ordering, half-close, aggregation |
| Bidirectional streaming | Hai chiều nhiều messages | Chat/replication | Ordering, concurrency, cancellation, flow control |

Pact Protobuf/gRPC plugin hỗ trợ gRPC service method interactions theo dạng synchronous request/response và Protobuf message interactions. Không nên suy ra plugin có thể mô tả mọi chi tiết của client/server/bidirectional streaming chỉ vì protocol là gRPC. Trước khi chọn plugin cho streaming RPC, phải kiểm tra support matrix của đúng phiên bản và driver; nếu chưa hỗ trợ, viết integration tests dùng gRPC runtime để kiểm tra stream lifecycle.

Với streaming, một test chỉ assert “đã nhận một message” có thể bỏ sót:
- Thứ tự message.
- End-of-stream.
- Error sau một số message.
- Cancellation.
- Backpressure/flow control.
- Deadline và reconnect semantics.

## 11. Plugin Pact Protobuf/gRPC phù hợp khi nào?

Pact có plugin framework để mở rộng contract testing cho protocol và content types ngoài HTTP/plain messaging. **Pact Protobuf/gRPC plugin** là plugin được Pact plugin directory liệt kê cho Protobuf/gRPC. Nó hỗ trợ matching/verification cho Protobuf messages và gRPC service calls.

Theo mô hình plugin:
- Protobuf message một chiều có thể được mô tả bằng asynchronous message Pact interaction.
- gRPC service method call có request và response được mô tả bằng synchronous interaction.
- Plugin cung cấp content matching và transport integration cần thiết cho Protobuf/gRPC.
- Consumer và provider verification dùng Pact framework cùng plugin tương thích.

Plugin yêu cầu Pact framework hỗ trợ Pact Specification V4 và Pact plugin framework. Plugin phải được cài đặt ở môi trường chạy consumer tests và provider verification; có plugin trong một máy developer nhưng thiếu trên CI sẽ khiến test không khởi tạo được.

### Khi nào plugin có giá trị?

- Consumer gọi native gRPC service và cần mô tả request/response.
- Provider cần verify interaction mà consumer thực sự sử dụng.
- Payload là Protobuf binary thay vì JSON.
- Muốn quản lý consumer/provider versions và verification evidence trong Pact Broker.
- Muốn chia sẻ contract giữa các ngôn ngữ, ví dụ consumer Java và provider Go.

### Khi nào plugin chưa đủ?

- Cần kiểm tra toàn bộ streaming lifecycle chưa được plugin hỗ trợ.
- Cần xác minh TLS/mTLS, load balancing, retries hoặc network policy.
- Cần kiểm tra database transaction và business side effects.
- Cần kiểm tra performance, backpressure hoặc concurrency.
- Cần kiểm tra schema evolution độc lập với consumer interactions.

Những phần này cần gRPC integration tests, schema tooling hoặc test suites chuyên biệt.

## 12. Ví dụ consumer contract với Pact Protobuf plugin

Giả sử consumer cần gọi CatalogService.GetProduct. Consumer test phải mô tả:
- Service/method.
- Request message type.
- Các field consumer yêu cầu.
- Response message type và matching rules.
- Transport/configuration mà plugin cần.

Một đoạn minh họa cấu trúc Pact plugin configuration:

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

Đoạn trên minh họa ý tưởng cấu hình plugin, không phải snippet copy/paste bảo đảm cho mọi Pact JVM/Plugin release. Tên interaction type, configuration keys, content type, generated DSL và cách tạo request/response phải theo README và example của plugin version được cài. Đừng tự suy ra key names từ .proto nếu plugin tài liệu hóa một schema configuration khác.

Một test thực tế cần:
1. Cài plugin đúng version.
2. Chỉ định .proto/descriptor và message/service/method mà plugin yêu cầu.
3. Khai báo matcher cho các field consumer phụ thuộc.
4. Thực thi client thật để gọi mock interaction do Pact plugin cung cấp.
5. Tạo Pact V4 artifact.
6. Publish Pact theo consumer version/branch metadata.
7. Verify ở provider với đúng plugin version.

Không chỉ khởi tạo builder rồi ghi file Pact mà không chạy client; khi đó chưa chứng minh generated gRPC client của consumer tạo đúng RPC request.

## 13. Provider verification với gRPC implementation

Provider-side verification cần gọi implementation thật của service. Ví dụ server Java:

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

Ví dụ minh họa grpc-java server implementation. Spring integration có thể đăng ký service bằng starter/annotation tương ứng; chi tiết phụ thuộc framework gRPC server được dự án sử dụng.

Provider verification cần:
- Khởi động gRPC server hoặc test server adapter.
- Chuẩn bị provider state, ví dụ product KB-42 tồn tại.
- Gọi đúng fully qualified service/method.
- Kiểm tra response Protobuf và gRPC status.
- Dọn fixture an toàn.
- Ghi provider version và Pact verification result.

Không mock chính CatalogGrpcService rồi coi test là provider verification. Có thể mock dependency ngoài boundary, nhưng method implementation đang được xác minh phải thực sự chạy.

## 14. gRPC integration test với in-process server

Ngay cả khi dùng Pact plugin, test gRPC runtime vẫn hữu ích. grpc-java có in-process server/channel utilities để kiểm tra service mà không cần mở TCP port.

Ví dụ cấu trúc JUnit:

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

Imports và lifecycle cần dependency grpc-inprocess/test utilities phù hợp grpc-java version. Trong JUnit Jupiter, có thể quản lý server/channel bằng extension hoặc test lifecycle để bảo đảm cleanup khi assertion fail. Nếu test cần TLS, HTTP/2 network behavior, load balancing hoặc interceptors ở production configuration, in-process test chưa đủ; hãy bổ sung test qua network với server/port test.

### Khi nào in-process là đủ?

- Kiểm tra generated client stub gọi đúng service method.
- Kiểm tra service implementation mapping request/response.
- Kiểm tra status mapping cơ bản.
- Kiểm tra application logic không phụ thuộc network.

### Khi nào cần network integration?

- TLS/mTLS và certificate validation.
- Metadata/interceptors gắn ở transport.
- Deadline propagation qua proxy/gateway.
- HTTP/2 connection lifecycle.
- Load balancing, DNS hoặc service discovery.
- Compression và message size limits.
- Production-like server configuration.

## 15. Metadata, deadline và gRPC status là contract behavior

.proto không mô tả hết các behavior này. Consumer có thể phụ thuộc:
- Metadata header authorization.
- x-correlation-id hoặc trace metadata.
- Deadline 500 ms.
- NOT_FOUND khi ID không tồn tại.
- INVALID_ARGUMENT khi request thiếu dữ liệu.
- PERMISSION_DENIED khi role không đủ quyền.
- UNAVAILABLE khi dependency tạm thời không sẵn sàng.
- DEADLINE_EXCEEDED khi vượt deadline.

Một RPC contract cần xác định những behavior có ý nghĩa với consumer. Ví dụ:
- Request product ID rỗng phải trả INVALID_ARGUMENT.
- Product không tồn tại phải trả NOT_FOUND.
- Token thiếu scope phải trả PERMISSION_DENIED.
- Call vượt deadline phải được hủy hoặc kết thúc theo policy.

Pact interaction có thể kiểm tra một số request/response/status behaviors mà plugin hỗ trợ. Tuy nhiên, deadline propagation, retry, cancellation và TLS có thể cần gRPC integration tests. Không dùng schema compatibility check để tuyên bố các metadata/status semantics đã được bảo vệ.

## 16. Protobuf binary và ProtoJSON không phải một hợp đồng duy nhất

Protobuf message có thể được serialize thành binary wire format hoặc chuyển sang JSON representation theo ProtoJSON rules. Hai dạng có liên quan nhưng không hoàn toàn tương đương.

Ví dụ message:

~~~proto
message Product {
  string product_id = 1;
  int64 stock_count = 2;
}
~~~

ProtoJSON thường biểu diễn field names theo lowerCamelCase và 64-bit integers dưới dạng JSON string để tránh mất chính xác ở JSON number implementations. Binary Protobuf dùng field numbers và wire types.

Do đó:
- Field rename có thể không đổi binary wire nhưng đổi JSON key.
- int64 JSON representation có thể là string.
- Enum names có thể xuất hiện trong JSON.
- Unknown JSON fields có thể bị parser từ chối tùy option.
- JSON transcoding/gateway có thể có behavior khác native gRPC.

Nếu API cung cấp cả native gRPC và HTTP/JSON transcoding, hãy kiểm tra cả hai surfaces. Một Pact gRPC interaction không tự bảo vệ HTTP gateway contract; SCC HTTP contract có thể bảo vệ gateway nhưng không thay thế native gRPC verification.

## 17. Chọn công cụ theo loại boundary

| Boundary thực tế | Công cụ phù hợp | Evidence chính |
|---|---|---|
| REST/HTTP JSON | Spring Cloud Contract hoặc Pact HTTP | Request/response interaction |
| Native gRPC unary | Pact Protobuf/gRPC plugin + grpc-java tests | RPC request/response và provider behavior |
| Protobuf message qua broker | Pact Protobuf message plugin hoặc messaging contract phù hợp | Payload schema/consumer behavior |
| Protobuf schema evolution | Buf lint/breaking | Schema compatibility theo ruleset |
| gRPC streaming | grpc-java integration tests và plugin nếu đã xác nhận hỗ trợ | Stream lifecycle/order/cancellation |
| REST gateway chuyển sang gRPC | SCC/Pact HTTP cho gateway + gRPC tests phía sau | HTTP facade và native RPC được kiểm tra riêng |

Một dự án có thể dùng nhiều công cụ:
- Buf kiểm tra .proto changes.
- protoc plugin sinh Java/gRPC types.
- Pact plugin kiểm tra consumer/provider interactions.
- grpc-java tests kiểm tra runtime behaviors.
- SCC kiểm tra REST gateway hoặc event messaging khác.

Điều cần tránh là chọn plugin chỉ vì nhóm đã dùng nó cho HTTP. Plugin phải hiểu **content type, transport và interaction shape** thực tế.

## 18. Không nhầm Pact plugin với protoc plugin

Cả hai đều có chữ “plugin” nhưng vai trò hoàn toàn khác.

| Tiêu chí | protoc plugin | Pact plugin |
|---|---|---|
| Được gọi bởi | Protobuf compiler | Pact framework/driver |
| Đầu vào | .proto definitions | Pact interaction configuration/content |
| Đầu ra | Generated Java/client/server code | Matching/transport capabilities cho contract tests |
| Mục đích | Tạo code để compile và chạy | Mô tả, mock và verify interactions |
| Ví dụ | protoc-gen-grpc-java | pact-protobuf-plugin |
| Không chứng minh | Provider runtime behavior | Tất cả behavior ngoài interaction đã mô tả |

Buf cũng có remote plugins/code generation integrations, nhưng buf generate và buf breaking là hai thao tác khác nhau: một bên sinh code, một bên so sánh schema với baseline.

## 19. Plugin compatibility và runtime prerequisites

Một plugin hợp đồng chỉ hữu ích khi tất cả môi trường liên quan có thể tải và chạy đúng plugin version.

Với Pact Protobuf/gRPC plugin, cần kiểm tra:
- Pact implementation/driver hỗ trợ Pact V4 và plugin framework.
- Plugin binary được cài trong môi trường consumer test.
- Plugin binary được cài trong môi trường provider verification.
- Plugin version và manifest tương thích.
- .proto/descriptor được cung cấp theo cách plugin yêu cầu.
- Transport endpoint/server config đúng.
- CI có quyền tải plugin/artifact.
- Version plugin được pin để test tái lập.

Nếu consumer test dùng plugin version A nhưng provider verifier dùng version B có matching behavior khác, cùng Pact artifact có thể cho kết quả không như dự kiến. Ghi plugin version trong build metadata.

### Plugin lifecycle

Pact plugin có thể chạy như một process riêng do Pact driver quản lý. Vì vậy test environment cần:
- Binary/manifest đúng platform.
- Permission thực thi.
- Plugin cache/install path.
- Process lifecycle cleanup.
- Network/port access nội bộ nếu plugin sử dụng transport server.
- Logging đủ để chẩn đoán nhưng không lộ secrets.

Không giả định plugin chỉ là một JAR dependency. Một số Pact plugins là binary được cài đặt riêng.

## 20. Versioning schema, generated code và contract artifact

Có ít nhất bốn version cần phân biệt:

1. **Schema version:** phiên bản package/API trong .proto, ví dụ catalog.v1.
2. **Generated code/toolchain version:** protoc, grpc-java plugin và runtime libraries.
3. **Pact participant version:** version của consumer/provider build đã publish Pact hoặc verification result.
4. **Application deployment version:** artifact đang chạy ở môi trường.

Không nhất thiết bốn version có cùng số. Nhưng phải có mapping để biết provider build nào được verify từ schema/contract nào và version nào đã deploy.

Một release pipeline nên lưu:
- Git commit của .proto.
- Buf baseline/ruleset.
- protoc và grpc-java plugin versions.
- Generated code artifact/build identity.
- Pact consumer/provider version và plugin version.
- Provider verification result.
- Application artifact digest và deployment record.

Nếu chỉ lưu catalog.v1 mà không biết commit schema, không thể tái tạo chính xác contract đã được verify.

## 21. CI/CD pipeline cho Protobuf và gRPC

Một pipeline có thể tổ chức:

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

Thứ tự thực tế có thể thay đổi theo monorepo/independent repositories. Một số test có thể chạy song song sau khi schema/codegen hoàn tất.

### Pull request gate

- Buf lint không có lỗi theo policy.
- Breaking check so với baseline đúng.
- Code generation thành công.
- Consumer/provider compile thành công.
- Consumer Pact interaction tests chạy.
- Provider verification chạy trên implementation thật.
- Runtime tests cần thiết chạy, gồm status/deadline/metadata.
- Report ghi versions và artifacts.

### Release gate

- Schema compatibility đã được xét theo đúng consumer surfaces (binary, JSON, generated source).
- Provider verification result gắn đúng build candidate.
- Consumer versions đang deployed được xét trong compatibility policy.
- Artifact immutable và provenance rõ.
- Deployment order không tạo khoảng thời gian consumer gọi method chưa tồn tại.
- Rollback/migration strategy được định nghĩa khi schema/service evolution cần overlap.

## 22. Case study: đổi field number

Schema cũ:

~~~proto
message Product {
  string id = 1;
  string name = 2;
}
~~~

Schema mới:

~~~proto
message Product {
  string id = 2;
  string name = 1;
}
~~~

Tên field không đổi nhưng field numbers bị tráo. Một serialized message cũ có tag 1 cho id và tag 2 cho name; client mới diễn giải tag 1 thành name và tag 2 thành id. Đây là wire-breaking change nghiêm trọng.

**Cách xử lý:**
- Không đổi field numbers đã publish.
- Nếu muốn sắp xếp source cho đẹp, không cần đổi tags.
- Nếu xóa field, reserve số và tên.
- Chạy Buf breaking so với baseline.
- Tạo version package mới chỉ khi migration policy thực sự yêu cầu.
- Verify consumer/provider với schema version được support.

Không thể chữa bằng cách chỉ regenerate Java classes; regeneration chỉ phản ánh schema mới và có thể làm mọi code compile nhưng dữ liệu wire cũ vẫn bị diễn giải sai.

## 23. Case study: đổi field name nhưng giữ field number

Schema cũ:

~~~proto
message Product {
  string product_id = 1;
}
~~~

Schema mới:

~~~proto
message Product {
  string sku = 1;
}
~~~

Binary wire field number/type giữ nguyên, nên binary payload có thể đọc được. Tuy nhiên:
- Generated Java accessor đổi từ getProductId() sang getSku().
- ProtoJSON field name đổi sang sku nếu không giữ json_name.
- Consumer code có thể không compile.
- HTTP gateway/JSON client có thể không deserialize như cũ.

Đây là ví dụ vì sao category WIRE không đủ cho mọi tổ chức. Nếu consumer dùng generated source hoặc JSON transcoding, chọn ruleset phù hợp như PACKAGE/FILE/WIRE_JSON theo chính sách. Có thể dùng json_name để duy trì JSON property trong một số migration, nhưng cần test thực tế và không xem đó là giải pháp cho mọi generated source break.

## 24. Case study: thêm RPC method

Provider thêm:

~~~proto
service CatalogService {
  rpc GetProduct(GetProductRequest) returns (Product);
  rpc ListProducts(ListProductsRequest) returns (ListProductsResponse);
}
~~~

Việc thêm method thường không phá consumer cũ ở wire/service method level nếu service/package và methods cũ vẫn giữ nguyên. Nhưng cần:
- Generate server/client code mới.
- Provider implementation thực sự đăng ký method.
- Consumer mới dùng ListProducts chỉ deploy sau khi provider hỗ trợ.
- Provider verification test cho interaction mới.
- Compatibility gate kiểm tra deployment order.

Buf có thể không xem thêm method là breaking theo ruleset. Nhưng Pact/provider behavior test vẫn cần chứng minh method mới thực sự hoạt động. Schema-compatible không đồng nghĩa feature-ready.

## 25. Case study: unary đổi thành streaming

Trước:

~~~proto
rpc GetProduct(GetProductRequest) returns (Product);
~~~

Sau:

~~~proto
rpc GetProduct(GetProductRequest) returns (stream Product);
~~~

Đây là thay đổi RPC shape. Client blocking stub, async stub và server handler đều có contract/lifecycle khác. Một client cũ chờ một response sẽ không tự thích nghi thành stream subscriber.

Cần thiết kế method mới hoặc version service/package phù hợp:
- Giữ unary method trong thời gian consumer migration.
- Thêm streaming method có tên/semantics rõ.
- Test cancellation, completion, ordering và backpressure.
- Kiểm tra support của Pact plugin cho streaming; nếu không, dùng grpc-java runtime tests.
- Chỉ retire unary method khi consumer versions cũ không còn được hỗ trợ.

Không chỉ đổi returns trong .proto rồi regenerate code và tuyên bố tương thích.

## 26. Spring Boot integration và test service

Trong Java/Spring, gRPC service có thể được đăng ký vào server thông qua framework/starter. Cách đánh dấu service, inject bean, cấu hình port và lifecycle phụ thuộc thư viện tích hợp mà dự án chọn.

Một lớp service có thể dùng generated base:

~~~java
public class CatalogGrpcService
        extends CatalogServiceGrpc.CatalogServiceImplBase {
    // Implement RPC methods.
}
~~~

Provider test cần xác nhận:
- Spring context thực sự tạo service bean.
- gRPC server đăng ký service.
- Interceptors/security config được áp dụng.
- Generated client gọi đúng method.
- Provider state và fixture được chuẩn bị.
- Channel/server được shutdown sau test.

Nếu dùng SpringBootTest với port ngẫu nhiên, lấy port từ server test configuration thay vì hard-code. Nếu test dùng in-process server, nó có thể bỏ qua TLS, network interceptors hoặc load balancer. Chọn test topology theo behavior cần bảo vệ.

## 27. Error contract: gRPC status và error details

Consumer thường phụ thuộc status codes:
- INVALID_ARGUMENT: request không hợp lệ.
- NOT_FOUND: resource không tồn tại.
- ALREADY_EXISTS: resource trùng.
- PERMISSION_DENIED: đã xác thực nhưng không đủ quyền.
- UNAUTHENTICATED: thiếu/không hợp lệ credentials.
- RESOURCE_EXHAUSTED: vượt quota/limit.
- UNAVAILABLE: service/dependency tạm thời không sẵn sàng.
- DEADLINE_EXCEEDED: vượt deadline.

Không nên chỉ test happy-path response. Nếu consumer có retry policy, cần phân biệt status retryable và non-retryable. Ví dụ retry UNAVAILABLE có thể hợp lý, còn retry INVALID_ARGUMENT thường không sửa được request.

Nếu dùng richer error model hoặc protobuf error details, contract có thể cần kiểm tra error detail type/fields. Một test chỉ assert status code có thể bỏ sót thay đổi trong error metadata mà consumer cần để hiển thị hoặc quyết định retry.

## 28. Metadata, authentication và tenant isolation

gRPC metadata không nằm trong .proto message body. Consumer có thể gửi authorization token, correlation ID, tenant ID hoặc tracing headers thông qua metadata.

Test cần xác minh:
- Metadata key đúng.
- Required metadata có mặt.
- Provider trả status đúng khi metadata thiếu/sai.
- Tenant metadata không bị lẫn giữa requests.
- Interceptors không bỏ metadata khi forwarding.
- Secret dùng trong test là fixture giả lập.

Một Pact plugin hoặc interaction matcher có thể bảo vệ metadata nếu plugin/driver expose cấu hình phù hợp. Nếu không, gRPC integration tests cần xác minh metadata/interceptor behavior. Không giả định Protobuf schema lint đã bao phủ metadata.

## 29. Deadline, cancellation và retry

Deadline là một phần quan trọng của RPC behavior. Consumer đặt deadline quá ngắn có thể nhận DEADLINE_EXCEEDED; provider nên hủy công việc không còn cần thiết nếu framework/application hỗ trợ propagation.

Những test hữu ích:
- Provider trả kết quả trong SLA giả lập.
- Consumer deadline được truyền/áp dụng đúng.
- Call bị cancel khi caller hủy.
- Retry không lặp side effect không an toàn.
- Idempotency key hoặc request identity bảo vệ thao tác ghi.
- UNAVAILABLE và RESOURCE_EXHAUSTED được xử lý theo policy.

Contract interaction đơn lẻ có thể kiểm tra một số status/response, nhưng không tự chứng minh retry timing, cancellation propagation hoặc concurrency behavior. Dùng integration/performance tests chuyên biệt cho những claim này.

## 30. Quản lý descriptor và schema artifact

Ngoài source .proto, có thể lưu Protobuf descriptor set để tooling và verification sử dụng. Descriptor phản ánh schema đã compile, hữu ích khi consumer/provider không dùng cùng source checkout hoặc plugin cần descriptor input.

Một pipeline có thể:
- Build descriptor set từ .proto.
- Version hóa/publish descriptor cùng schema artifact.
- Lưu commit, compiler version và import dependencies.
- Dùng descriptor đúng version trong Pact plugin hoặc tooling khác nếu được hỗ trợ.
- Không dùng descriptor stale sau khi schema thay đổi.

Nếu Pact plugin yêu cầu file .proto và import dependencies, đảm bảo chúng có mặt trong test workspace hoặc packaged artifact theo hướng dẫn plugin. Không tự giả định mọi plugin chấp nhận descriptor set theo cùng cách.

## 31. Schema registry và Buf Schema Registry

Một schema registry/module registry có thể giúp:
- Publish version schema.
- Quản lý dependency giữa proto modules.
- Lưu baseline cho breaking checks.
- Review schema changes.
- Cung cấp schema/descriptor cho các consumer/provider teams.

Buf Schema Registry là một lựa chọn trong hệ sinh thái Buf. Dù dùng registry nào, phải phân biệt:
- Schema được publish.
- Code được generate.
- Provider đã implement.
- Pact/contract interactions đã verify.
- Application đã deploy.

Một schema được publish không chứng minh provider RPC đã hoạt động. Một Pact PASS không chứng minh mọi schema evolution rule đều được tuân thủ nếu test chỉ bao phủ một interaction. Hãy giữ các evidence riêng.

## 32. Ranh giới với Spring Cloud Contract và messaging

SCC vẫn hữu ích trong một hệ thống có gRPC:
- Kiểm tra REST facade gọi gRPC.
- Kiểm tra HTTP management/admin endpoints.
- Kiểm tra message broker event contracts mà SCC adapter hỗ trợ.
- Sinh stubs cho những boundary đó.

Nhưng nếu boundary trực tiếp là native gRPC:
- Không biến RPC thành một HTTP DSL interaction giả định.
- Không chỉ kiểm tra JSON gateway nếu consumer gọi binary gRPC.
- Chọn Pact Protobuf/gRPC plugin hoặc gRPC runtime test phù hợp.
- Dùng Buf để bảo vệ .proto schema evolution.

Nếu event Protobuf được publish vào Kafka, đó là message transport chứ không nhất thiết gRPC RPC. Có thể dùng Pact asynchronous message interaction/plugin cho payload Protobuf, nhưng cần test broker integration riêng cho partition, key, ordering, retries và offsets.

## 33. Bảng quyết định chọn plugin/công cụ

| Câu hỏi | Nếu có | Công cụ/kiểm tra phù hợp |
|---|---|---|
| Consumer gọi REST/HTTP JSON? | Có | SCC HTTP DSL hoặc Pact HTTP |
| Consumer gọi native gRPC unary? | Có | Pact Protobuf/gRPC plugin + grpc-java tests |
| Payload là Protobuf event một chiều? | Có | Pact Protobuf message interaction và messaging integration tests |
| Cần chặn field number/type changes? | Có | Buf breaking với baseline |
| Cần bảo vệ generated Java API compatibility? | Có | Buf FILE/PACKAGE rules + compile consumers |
| Có ProtoJSON/transcoding? | Có | Buf WIRE_JSON + gateway contract tests |
| Có streaming RPC? | Có | Xác nhận plugin support; grpc-java streaming integration tests |
| Cần TLS/deadline/retry/metadata? | Có | Runtime integration tests, interceptor tests |
| Cần provider business state và database behavior? | Có | Provider verification/application integration tests |
| Cần biết version đang deploy có tương thích? | Có | Pact Broker/deployment metadata hoặc release policy tương đương |

Không chọn plugin chỉ dựa vào ngôn ngữ Java/Spring. Chọn dựa trên wire protocol, payload encoding và interaction pattern.

## 34. Các anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Dùng SCC HTTP DSL để tuyên bố native gRPC đã verify | Sai transport và interaction model | Dùng gRPC plugin/test harness |
| Chỉ chạy protoc rồi coi contract pass | Chỉ chứng minh codegen | Buf breaking + consumer/provider tests |
| Chỉ dùng Buf breaking | Schema tương thích nhưng method behavior có thể sai | RPC interaction verification |
| Đổi field number để sắp xếp schema | Wire data bị diễn giải sai | Giữ tags, reserve số đã xóa |
| Đổi field name mà không xét ProtoJSON | JSON clients có thể fail | WIRE_JSON checks và gateway tests |
| Giả định unary plugin test bao phủ streaming | Bỏ sót lifecycle/ordering/cancel | Streaming integration tests |
| Mock chính provider service trong verification | Không chạy implementation thật | Khởi động provider gRPC service |
| Không pin protoc/plugin/runtime versions | Generated code không tái lập | Version catalog/BOM/toolchain pinning |
| Gộp schema version với app deployment version | Mất provenance | Ghi mapping giữa schema, build và deployment |
| Chỉ test happy path | Status/auth/error behavior không được bảo vệ | Negative RPC interactions |
| Bỏ qua metadata | Auth/tracing/tenant behavior drift | Metadata/interceptor tests |
| Coi schema registry publish là provider readiness | Schema có nhưng server chưa implement | Provider verification và deployment evidence |

## 35. Checklist review Protobuf/gRPC contract

- [ ] Đã xác định boundary là native gRPC, REST gateway hay broker message.
- [ ] Package, service và method names được review.
- [ ] Request/response message types đúng.
- [ ] Field numbers đã publish không bị tái sử dụng.
- [ ] Field types/cardinality không đổi tùy tiện.
- [ ] Deleted fields reserve cả number và name.
- [ ] Enum numbers/names được quản lý an toàn.
- [ ] Optional/presence/oneof semantics rõ.
- [ ] ProtoJSON compatibility được xét nếu có JSON clients.
- [ ] Buf lint và breaking checks so với baseline đúng.
- [ ] protoc và grpc-java plugin versions được pin.
- [ ] Generated Java code compile trong consumer/provider.
- [ ] Plugin contract test hỗ trợ đúng content type/transport/mode.
- [ ] Pact plugin được cài đúng version ở consumer và provider CI.
- [ ] Unary/streaming support được xác nhận, không suy đoán.
- [ ] Consumer test gọi generated gRPC client thật.
- [ ] Provider verification chạy implementation thật.
- [ ] Metadata, status và error details quan trọng được kiểm tra.
- [ ] Deadline/cancellation/retry được test nếu consumer phụ thuộc.
- [ ] TLS/network behavior được test ở topology phù hợp.
- [ ] Provider states và fixtures cô lập.
- [ ] Schema/contract/provider/app versions có provenance.
- [ ] CI không coi codegen hoặc schema pass là RPC behavior PASS.
- [ ] Release gate xét consumer versions đang deployed và provider candidate.

## 36. Bài tập tình huống

### Tình huống A — protoc chạy thành công nhưng RPC trả UNIMPLEMENTED

Generated client compile, nhưng khi gọi CatalogService.GetProduct, provider trả UNIMPLEMENTED.

**Phân tích:** Code generation chỉ phản ánh .proto; provider có thể chưa đăng ký service/method hoặc đang chạy version cũ. Cần provider runtime verification và deployment version check.

### Tình huống B — Buf WIRE pass nhưng Java consumer compile fail

Nhóm đổi field name nhưng giữ field number/type. Binary wire tương thích, nhưng generated Java accessor đổi.

**Phân tích:** Ruleset WIRE bảo vệ binary wire layer, không bảo vệ toàn bộ generated source API. Dùng FILE/PACKAGE phù hợp và compile consumer source.

### Tình huống C — Buf pass nhưng ProtoJSON gateway fail

Provider đổi JSON field name do Protobuf field rename. Native binary clients vẫn parse, nhưng REST gateway consumer không nhận property cũ.

**Phân tích:** Cần WIRE_JSON compatibility checks và HTTP gateway contract tests. Native gRPC Pact interaction không thay thế gateway test.

### Tình huống D — Pact unary interaction pass nhưng stream bị treo

Plugin test xác minh GetProduct thành công; WatchStock server-streaming không hoàn tất khi consumer cancel.

**Phân tích:** Unary PASS không bao phủ streaming lifecycle. Bổ sung grpc-java streaming tests cho completion, cancellation, deadlines và ordering; xác nhận plugin có support mode này trước khi dùng.

### Tình huống E — Consumer gửi metadata sai tenant

Request Protobuf đúng nhưng tenant metadata bị thiếu, provider trả dữ liệu không đúng tenant trong test.

**Phân tích:** Schema không chứa metadata transport. Cần interceptor/metadata tests, authorization policy và cross-tenant isolation tests.

### Tình huống F — Provider trả 200 ở HTTP/2 nhưng gRPC status NOT_FOUND

Một người chỉ nhìn HTTP status và cho rằng RPC thành công.

**Phân tích:** gRPC status được biểu diễn theo gRPC protocol metadata/trailers. Consumer phải kiểm tra StatusRuntimeException/status code và error details theo contract.

### Tình huống G — Thêm field optional nhưng ProtoJSON consumer fail

Binary consumer cũ bỏ qua unknown field, nhưng một parser JSON cũ từ chối field mới.

**Phân tích:** Binary wire compatibility không tự bảo đảm JSON compatibility. Chạy WIRE_JSON checks và gateway tests; đánh giá parser unknown-field options.

### Tình huống H — Dùng SCC HTTP stub thay cho gRPC provider

Consumer test gọi một HTTP mock server và team tuyên bố gRPC service đã được contract verified.

**Phân tích:** Test chỉ xác minh HTTP facade/mock, không xác minh native gRPC service/method. Dùng Pact Protobuf/gRPC plugin hoặc grpc-java integration tests cho native RPC.

### Tình huống I — Provider verification chạy trên mock service

Provider test inject mock implementation thay cho CatalogGrpcService, Pact verification PASS.

**Phân tích:** Test không chạy provider implementation thật. Chỉ mock external dependencies; khởi động gRPC service và xác minh method thật.

### Tình huống J — Đổi field number nhưng mọi test compile

Hai phiên bản generated Java đều compile, nhưng binary payload từ client cũ bị server mới đọc sai.

**Phân tích:** Compile không chứng minh wire compatibility. Buf breaking phải so schema với baseline; giữ field numbers và reserve tags đã xóa.

## 37. Tài liệu tham khảo

- [Pact plugin directory](https://docs.pact.io/plugins/directory): danh mục plugin, gồm Pact Protobuf/gRPC plugin.
- [Pact Protobuf/gRPC plugin repository](https://github.com/pact-foundation/pact-protobuf-plugin): mục tiêu, yêu cầu Pact V4/plugin framework và ví dụ tương tác Protobuf/gRPC.
- [Pact plugin overview](https://docs.pact.io/implementation_guides/pact_plugins): kiến trúc driver, plugin lifecycle và capability.
- [Buf breaking change detection](https://buf.build/docs/breaking/): so sánh schema hiện tại với baseline và các category compatibility.
- [Buf breaking rules](https://buf.build/docs/breaking/rules/): các quy tắc về field number, type, name và enum evolution.
- [Buf configuration](https://buf.build/docs/configuration/): cấu hình lint và breaking checks trong workspace.

Các version plugin, cú pháp test DSL và mức hỗ trợ streaming có thể thay đổi. Trước khi đưa vào build thật, kiểm tra README/release notes của Pact plugin, Pact driver, grpc-java, protoc, Buf và Spring Cloud Contract đang dùng. Không coi các snippet minh họa trong bài là một build cấu hình hoàn chỉnh cho mọi version.

## Kết luận

Protobuf schema, gRPC service interaction và runtime behavior là các lớp liên quan nhưng khác nhau. protoc và plugin code generation sinh Java classes/stubs; Buf kiểm tra schema và breaking changes; Pact Protobuf/gRPC plugin mở rộng contract testing cho Protobuf messages và gRPC interactions; grpc-java integration tests kiểm tra runtime details như streaming, metadata, deadline, status và TLS.

**Chọn plugin theo giao thức và interaction shape thực tế.** Với native gRPC unary, kết hợp schema checks, Pact Protobuf/gRPC interactions và provider verification; với streaming hoặc transport behavior mà plugin chưa hỗ trợ, bổ sung test chuyên biệt trên gRPC runtime. Nếu có REST gateway, bảo vệ gateway bằng HTTP contracts riêng. Khi schema baseline, toolchain versions, consumer/provider evidence và deployment provenance được quản lý cùng nhau, nhóm có thể phát hiện breaking changes trước khi chúng trở thành lỗi tích hợp.

