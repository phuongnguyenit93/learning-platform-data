# Đánh giá hỗ trợ gRPC và nhu cầu công cụ chuyên biệt

## Mục tiêu bài học

Một API REST dùng JSON có thể được quan sát khá trực tiếp qua HTTP proxy: đường dẫn, query, header và body đều dễ đọc. **gRPC** lại thường truyền **Protocol Buffers (Protobuf)** theo **HTTP/2**, dùng **RPC method** thay cho thao tác REST quen thuộc, có **metadata**, **trailers**, **deadline** và các dạng **streaming**. Nếu đưa một dịch vụ gRPC vào cấu hình DAST vốn chỉ hiểu HTML/JSON mà không kiểm tra hỗ trợ thực tế, scanner có thể thấy request nhưng **không hiểu payload**, đếm sai trạng thái thành công, bỏ qua luồng streaming hoặc đưa ra kết luận an toàn không có căn cứ.

Bài thuộc chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**. Mục tiêu chung của module là phân biệt **SAST** (phân tích mã nguồn bằng **Semgrep**, **CodeQL**) với **DAST** (kiểm chứng ứng dụng đang chạy bằng **ZAP** và công cụ thích hợp), đọc/xác minh phát hiện, xử lý cảnh báo sai và tích hợp kiểm thử trong **CI/CD**. Trọng tâm ở đây là **đánh giá khả năng hỗ trợ gRPC của bộ công cụ hiện có** rồi quyết định **khi nào cần công cụ giao thức, harness hoặc integration test chuyên biệt**.

Sau bài học, bạn có thể:

1. Giải thích cấu trúc **gRPC/HTTP/2/Protobuf**, bốn kiểu RPC, metadata, trailers và mã trạng thái gRPC.
2. Xác định **dịch vụ, phương thức, protobuf schema, endpoint, luồng xác thực và ranh giới dữ liệu** cần kiểm thử mà không quét ngoài phạm vi.
3. Đánh giá thực tế **ZAP và add-on gRPC Support**: phần nào quan sát/giải mã được, phần nào cần thử khả năng riêng, phần nào chưa được bao phủ.
4. Lựa chọn **grpcurl, grpcui, client stub, integration test, proxy hoặc framework DAST chuyên dụng** theo từng mục tiêu.
5. Lập ma trận bảo mật cho **authentication, authorization/BOLA, validation, metadata, TLS/mTLS, streaming, quota và timeout**.
6. Đọc kết quả đúng ở mức **gRPC status**, so sánh với HTTP status và log của ứng dụng để tránh TP/FP/FN sai.
7. Thiết kế quality gate CI/CD có **độ bao phủ phương thức, loại RPC và điều kiện kiểm thử** thay vì chỉ dựa vào số findings.

> **Quy tắc an toàn:** Chỉ kiểm thử tài sản, phương thức, tài khoản và dữ liệu được chủ hệ thống ủy quyền. Không dùng reflection để dò dịch vụ bên ngoài scope; không gửi stream không giới hạn, thử gây cạn tài nguyên, tắt TLS/mTLS hoặc sử dụng token của người dùng khác. Các lệnh minh họa chỉ nhắm tới **localhost/staging với fixture** và không được tự động thực thi khi tạo bài học.

## 1. gRPC khác REST/JSON ở đâu?

**gRPC (gRPC Remote Procedure Calls)** cho phép định nghĩa các lời gọi giữa client và server dưới dạng **service + method + request message + response message**. Nhiều hệ thống triển khai gRPC native trên HTTP/2 với message được tuần tự hóa bằng Protobuf, thay vì gửi JSON trực tiếp.

| Khía cạnh | REST/HTTP JSON phổ biến | gRPC native phổ biến | Ý nghĩa với DAST |
| --- | --- | --- | --- |
| Đơn vị API | URL + HTTP method | Service/method, ví dụ `billing.v1.InvoiceService/GetInvoice` | Cần inventory ở cấp **RPC method**, không chỉ URL |
| Dữ liệu | JSON, form, text | Protobuf nhị phân đã đóng khung | Cần hiểu schema/descriptor và message framing |
| Transport | HTTP/1.1 hoặc HTTP/2 | Thường **HTTP/2** | Proxy/client phải hỗ trợ HTTP/2 và gRPC semantics |
| Kết quả | HTTP status thường gắn với lỗi nghiệp vụ | **gRPC status**, metadata và trailers | HTTP 200 **không đủ** kết luận RPC thành công |
| Luồng | Một HTTP request/response, hoặc các cơ chế riêng | Unary, server stream, client stream, bidirectional stream | Cần test theo **loại RPC** và thời gian tồn tại stream |
| Schema | OpenAPI/JSON Schema tùy thiết kế | `.proto`, descriptor set, reflection tùy triển khai | Scanner không có schema dễ bỏ sót field |
| Xác thực | Cookie, bearer header, mTLS, gateway... | Metadata `authorization`, mTLS, interceptor, gateway... | Phải xác minh đường auth thực tế |
| Quan sát lỗi | HTTP body + status | gRPC code/message/trailers và server events | Đừng gắn FP từ transport error |

**gRPC không mặc nhiên an toàn hơn REST.** Protobuf có kiểu dữ liệu và schema nhưng không tự cung cấp **phân quyền đối tượng**, bảo vệ bí mật, giới hạn tốc độ hoặc validation nghiệp vụ. Một định dạng payload khó đọc không phải biện pháp phòng vệ.

### 1.1. Một service protobuf minh họa

~~~protobuf
syntax = "proto3";

package training.invoice.v1;

option java_multiple_files = true;
option java_package = "example.training.invoice.v1";

service InvoiceService {
  rpc GetInvoice(GetInvoiceRequest) returns (InvoiceReply);
  rpc WatchInvoice(WatchInvoiceRequest) returns (stream InvoiceEvent);
  rpc UploadEvidence(stream EvidenceChunk) returns (UploadReceipt);
  rpc ExchangeEvents(stream ClientEvent) returns (stream ServerEvent);
}

message GetInvoiceRequest {
  string invoice_id = 1;
}

message InvoiceReply {
  string invoice_id = 1;
  string display_status = 2;
}

message WatchInvoiceRequest {
  string invoice_id = 1;
}

message InvoiceEvent {
  string invoice_id = 1;
  string event_type = 2;
}

message EvidenceChunk {
  string test_upload_id = 1;
  bytes content = 2;
}

message UploadReceipt {
  string test_upload_id = 1;
  int64 received_bytes = 2;
}

message ClientEvent {
  string test_channel_id = 1;
  string action = 2;
}

message ServerEvent {
  string test_channel_id = 1;
  string result = 2;
}
~~~

Đây là **schema đào tạo giả định**. Tên service, package, quyền, kích thước và sự kiện không mô tả ứng dụng thật. Trong hệ thống vận hành, schema phải được lấy từ **repository, artifact hoặc chủ API được phép**, không dò mọi server để tìm gRPC endpoint.

### 1.2. Bốn kiểu RPC phải kiểm tra riêng

| Kiểu | Khai báo trong `.proto` | Diễn tiến | Rủi ro/bẫy kiểm thử |
| --- | --- | --- | --- |
| **Unary** | `rpc Get(X) returns (Y)` | Một request → một response | BOLA, field validation, xác thực và status |
| **Server streaming** | `returns (stream Y)` | Một request → nhiều response | Quyền subscribe, rò thông tin qua sự kiện, stream sau revoke |
| **Client streaming** | `rpc Upload(stream X) returns (Y)` | Nhiều request messages → một response | Per-message validation, giới hạn byte/message, trạng thái giữa các chunk |
| **Bidirectional** | `rpc Exchange(stream X) returns (stream Y)` | Hai chiều truyền thông điệp trong một RPC | AuthZ theo thông điệp, giới hạn tài nguyên, lifecycle và concurrency |

**Một công cụ gọi unary thành công không chứng minh nó đã hỗ trợ streaming.** Cần kiểm tra khả năng gửi/nhận **nhiều messages trong một RPC**, xem status ở thời điểm kết thúc và xác minh cancellation/deadline.

~~~mermaid
flowchart TD
    A["Bản đồ gRPC service/method"] --> B{"Method type?"}
    B -->|Unary| C["Một request → một response"]
    B -->|Server stream| D["Một request → chuỗi response"]
    B -->|Client stream| E["Chuỗi request → một response"]
    B -->|Bidi stream| F["Hai chiều nhiều message"]
    C --> G["Authorization, validation, error status"]
    D --> H["Subscription rights + message visibility"]
    E --> I["Chunk validation + bounded resources"]
    F --> J["Per-message rights + backpressure + teardown"]
    G --> K["Evidence theo method và kiểu RPC"]
    H --> K
    I --> K
    J --> K
~~~

## 2. Hiểu đúng HTTP/2, Protobuf, metadata và trailers

### 2.1. RPC trên HTTP/2

Đường RPC native thường có dạng:

~~~text
POST /training.invoice.v1.InvoiceService/GetInvoice
content-type: application/grpc
te: trailers
authorization: Bearer <REDACTED_TEST_TOKEN>

<gRPC-framed-Protobuf-message>
~~~

Đây là **mô tả khái niệm** của metadata/headers và body, **không phải request HTTP/1.1 có thể sao chép trực tiếp bằng curl**. Trên wire, gRPC dùng HTTP/2 frames, message framing và các header/pseudo-header do thư viện xử lý.

Trong gRPC message framing phổ biến, một thông điệp có **compressed flag** và **message length** trước payload nhị phân. Không thể lấy một JSON hợp lệ rồi gửi nguyên làm body `application/grpc` và mặc nhiên chờ server xử lý.

### 2.2. Metadata chứa gì?

Metadata gRPC đi qua các header/trailers HTTP/2 theo cơ chế giao thức. Nó có thể mang:

- `authorization` hoặc thông tin credential khác theo thiết kế.
- Correlation ID, trace context, tenant selection và custom context.
- Thông tin quota, routing hoặc yêu cầu service-specific.
- Deadline/timeout do gRPC client truyền theo protocol.

**Metadata do client gửi không tự là đáng tin.** Trường `tenant-id`, `user-id` hay `role` phải được liên kết với principal đã xác thực hoặc được gateway đáng tin xác nhận; không tin chỉ vì nó nằm trong metadata thay vì JSON.

Metadata gRPC có quy tắc đặt tên; tên kết thúc bằng `-bin` được dùng cho giá trị nhị phân và tên bắt đầu `grpc-` được dành riêng cho giao thức. Không nhầm metadata với body Protobuf. Cách truy cập metadata thay đổi theo ngôn ngữ/SDK.

### 2.3. Trailers và mã trạng thái gRPC

Kết quả RPC thường được phản ánh qua **gRPC status**, thường ở trailers của response HTTP/2. Một RPC có thể mang **HTTP 200** nhưng kết thúc với `grpc-status: 7` (tương ứng `PERMISSION_DENIED`) hoặc `grpc-status: 16` (tương ứng `UNAUTHENTICATED`).

~~~text
HTTP/2 :status = 200
content-type: application/grpc
<response headers / optional message body>
trailers:
  grpc-status: 7
  grpc-message: permission denied
~~~

Vì vậy, trong report:

~~~text
transport_http_status = 200
grpc_status_code = 7
grpc_status_name = PERMISSION_DENIED
rpc_success = false
~~~

Đây là **bộ giá trị giả lập**, không phải kết quả quét thật. Trong một số lỗi kết nối, proxy hoặc HTTP gateway, **chưa có gRPC status hợp lệ**; khi đó phải ghi **transport/proxy failure** chứ không tự suy `grpc-status=OK`.

### 2.4. Ghi đúng nguyên nhân từ gRPC status

| gRPC code | Giá trị số | Ý nghĩa phổ biến | Không được suy ngay |
| --- | ---: | --- | --- |
| `OK` | 0 | RPC hoàn tất không có lỗi gRPC | Không có nghĩa chức năng đã được kiểm thử đủ |
| `CANCELLED` | 1 | RPC bị hủy, thường từ phía gọi | Mọi side effect đã được rollback |
| `UNKNOWN` | 2 | Lỗi chưa phân loại đúng | Chắc chắn có lỗ hổng ứng dụng |
| `INVALID_ARGUMENT` | 3 | Input không hợp lệ độc lập với trạng thái hệ thống | Request đã đi tới business logic nhạy cảm |
| `DEADLINE_EXCEEDED` | 4 | Quá thời hạn chờ | Server chưa kịp thực hiện tác dụng phụ |
| `NOT_FOUND` | 5 | Tài nguyên không tìm thấy theo contract | Không thể có BOLA ở route khác |
| `PERMISSION_DENIED` | 7 | Caller không có quyền thực hiện | Đã kiểm tra đúng quyền đối tượng thay vì chặn ở gateway |
| `RESOURCE_EXHAUSTED` | 8 | Cạn quota hoặc tài nguyên | Có vulnerability DoS hoặc endpoint an toàn |
| `FAILED_PRECONDITION` | 9 | Trạng thái chưa thỏa điều kiện | Authorization đúng hoặc sai |
| `ABORTED` | 10 | Bị hủy vì xung đột/transaction | Vi phạm bảo mật đã được chứng minh |
| `UNIMPLEMENTED` | 12 | Method không hỗ trợ/có mặt | API không tồn tại trên mọi build |
| `INTERNAL` | 13 | Lỗi nội bộ nghiêm trọng | Chắc chắn lộ stack trace/secret |
| `UNAVAILABLE` | 14 | Dịch vụ tạm không sẵn sàng | Application đã được DAST đánh giá |
| `UNAUTHENTICATED` | 16 | Không có credential hợp lệ | Phân quyền đối tượng đã được kiểm tra |

**`PERMISSION_DENIED` và `UNAUTHENTICATED` không thay nhau được**: thiếu/không hợp lệ credential khác với đã xác thực nhưng không có quyền. Tuy vậy, security policy có thể dùng cách che giấu thông tin; nên đánh giá **đúng hợp đồng ứng dụng**, payload không lộ và kết quả server-side.

### 2.5. Deadline và cancellation không đảm bảo rollback

Một client có thể nhận `DEADLINE_EXCEEDED` dù server đã kịp **thực hiện thao tác ghi** trước khi phản hồi tới client. Tương tự, hủy một stream không đảo ngược tác dụng phụ đã commit.

Với mọi RPC có side effect:

- Xác định idempotency/retry semantics của nghiệp vụ.
- Giới hạn retry theo contract, không lặp request ghi vô hạn.
- Dùng fixture an toàn và đối chiếu dữ liệu trước/sau khi lỗi.
- Ghi status ở **client** và trace phía **server** khi đủ quyền.

Không dùng timeout/cancel để suy “request không có tác dụng”.

## 3. Mô hình triển khai và bề mặt kiểm thử

~~~mermaid
flowchart LR
    A["gRPC client native"] -->|TLS/HTTP2, Protobuf| B["Gateway / Mesh / Load balancer"]
    C["Web browser gRPC-Web"] -->|gRPC-Web| D["gRPC-Web translating proxy"]
    D -->|gRPC native| B
    B --> E["gRPC server interceptors"]
    E --> F["Service method"]
    F --> G["DB / files / queues"]
    B -. "mTLS, routing, quota, auth" .-> H["Cross-cutting policies"]
    E -. "metadata, identity, audit" .-> H
~~~

Ứng dụng có thể triển khai gRPC trực tiếp hoặc qua **API gateway/service mesh/transcoding proxy**. Một lỗi auth tại gateway có thể tạo phản hồi khác với server; một phép quét gRPC-Web qua browser có thể không bao phủ đường gọi native giữa các microservice.

### 3.1. Các đường khác nhau cần inventory

| Kiểu đường đi | Đối tượng kiểm thử | Ranh giới thường gặp |
| --- | --- | --- |
| Native client → gRPC service | Service/method, TLS, metadata, Protobuf, streams | API auth, method/object policy |
| Browser → gRPC-Web → native backend | gRPC-Web payload, proxy translation, CORS/cookie, server | Kiểm tra cả edge và backend auth |
| HTTP JSON → gateway transcoding → gRPC | HTTP route/method, mapping và generated RPC | Chặn ở REST gateway khác với gRPC server |
| Service-to-service gRPC qua mesh | mTLS workload identity, SPIFFE/service identity nếu dùng | Không tin workload identity chỉ vì có kết nối nội bộ |
| Client bidi stream → worker | Mỗi message, state và lifecycle của stream | AuthZ, quotas và cancellation |

**Cùng một service method** có thể được phơi bày qua nhiều cách gọi. Cần biết **đường nào nằm trong scope**, policy auth thực hiện tại tầng nào và liệu một client khác có thể gọi trực tiếp bỏ qua một tầng trung gian đã được tin cậy không. Việc xem xét có thể thực hiện bằng **config/code review được cho phép**, không cần tự thử truy cập hạ tầng không thuộc quyền.

### 3.2. HTTP/2 và TLS/mTLS

Các điểm kỹ thuật cần xác minh:

1. Endpoint dùng TLS và **ALPN `h2`** hay plaintext h2c trong môi trường test riêng?
2. Có **mTLS** với client certificate hợp lệ hay chỉ xác thực application token?
3. Proxy có giữ được HTTP/2, metadata và trailers khi forward không?
4. TLS termination xảy ra ở đâu? Backend có tin header/identity do proxy tạo không?
5. Lỗi connection, client cert hoặc certificate trust có làm scanner nhận status transport thay vì business response không?

`-plaintext` của công cụ ví dụ chỉ phù hợp với **localhost/dev endpoint được phép**. Không hạ cấp TLS hoặc tắt kiểm tra chứng chỉ để khiến DAST chạy trên môi trường thật.

### 3.3. Reflection, `.proto` và descriptor set

**Server reflection** cho phép công cụ đã được phép xem schema service/method do server công bố. Reflection **không tự bật trên mọi gRPC server**; owner có thể chủ động tắt hoặc giới hạn nó.

Khi không có reflection, công cụ như `grpcurl` có thể dùng:

- File `.proto` và các dependency trong đúng phiên bản.
- **Protoset/FileDescriptorSet** do build pipeline xuất cho environment.
- Client stub sinh từ Protobuf definitions.

Một lỗi `server does not support reflection` **không phải** bằng chứng service không tồn tại hay có lỗ hổng; đó là **khả năng khám phá schema không khả dụng**. Không cố tìm endpoint reflection ngoài scope; yêu cầu owner cung cấp artifact/schema đã được duyệt.

### 3.4. Versioning Protobuf cũng liên quan đến an ninh

Schema cần review:

- Scalar fields proto3 với **implicit presence** có thể không phân biệt field vắng và default value; `optional` hoặc `oneof` có thể cần khi business logic dựa vào sự hiện diện.
- `repeated`, `map`, `bytes` và nested messages có thể chứa nhiều object references, kích thước hoặc payload không được giới hạn.
- Enum có thể gặp giá trị chưa biết hoặc trạng thái mặc định; server phải validate.
- `FieldMask` trong update RPC cần kiểm soát **thuộc tính user được phép thay**, không chỉ kiểm tra quyền gọi method.
- Schema evolution có thể làm client/server lệch trường, tạo validation gap và data overexposure.
- Unknown fields có thể được các runtime xử lý khác nhau qua parsing/forwarding; không lấy “parser chấp nhận” làm bằng chứng business input được validate.

Một scanner chỉ fuzz JSON qua gateway có thể không chạm tới các phân nhánh protobuf native; ngược lại, test native không thay thế review gRPC-Web client/edge.

## 4. Đánh giá ZAP: có hỗ trợ gRPC, nhưng cần kiểm tra giới hạn

### 4.1. Phải cập nhật nhận định “ZAP không hỗ trợ gRPC”

**ZAP có add-on chính thức mang tên “gRPC Support”.** Trang tài liệu ZAP mô tả khả năng **quan sát, giải mã/mã hóa thông điệp Protobuf và thao tác với request gRPC**, đồng thời nhấn mạnh add-on đang ở **giai đoạn sớm, phạm vi chức năng còn hạn chế**. Theo Marketplace được tham chiếu khi biên soạn bài (tháng 12/2026), add-on `grpc` được liệt kê ở mức **alpha**, phiên bản `0.2.0`. Đây là **thông tin theo thời điểm**, không thay cho kiểm tra phiên bản thực tế cài trong tổ chức.

Tài liệu chính thức:

- [ZAP — gRPC Support add-on](https://www.zaproxy.org/docs/desktop/addons/grpc-support/)
- [ZAP — Marketplace các add-on](https://www.zaproxy.org/addons/)
- [ZAP — Các mức Release/Beta/Alpha](https://www.zaproxy.org/docs/desktop/start/features/addons/)

Điều đó có nghĩa **không được nói ZAP hoàn toàn không biết gRPC**, nhưng cũng **không được tự suy add-on đã hiểu toàn bộ schema, streaming, access control và có coverage tương đương REST/JSON**.

### 4.2. Add-on có thể giúp gì?

Theo mô tả công khai của ZAP:

- Hiển thị/giải mã một số nội dung Protobuf gRPC trong **Message View**.
- Cho phép xem dạng field number, wire type và value trong bản hiển thị đã giải mã.
- Trong các giao diện request editor được hỗ trợ, có thể **chỉnh nội dung được giải mã** và mã hóa lại theo các quy tắc add-on.
- Có các khả năng liên quan **gRPC Variant** và **gRPC WebSocket** được nêu trong lịch sử add-on.
- Kết hợp với các khả năng sẵn có của ZAP khi chức năng cụ thể đã được xác minh.

Đáng chú ý, một biểu diễn field kiểu:

~~~text
1:2::"INV-A101"
2:0::7
3:2N::{
  1:2::"fixture-note"
}
~~~

chỉ là **định dạng minh họa số trường/wire type**. Khi không có Protobuf descriptor tương ứng, việc giải mã wire format thành field number **không đồng nghĩa biết ý nghĩa nghiệp vụ, tên trường hay policy validation**. Một trường `1` có thể là invoice ID trong schema A nhưng là user ID trong schema B.

### 4.3. Những năng lực phải tự thử trước khi tin vào scan

| Năng lực | Câu hỏi kiểm định trên fixture | Vì sao cần xác minh? |
| --- | --- | --- |
| **HTTP/2 transport** | Có nhận và chuyển tiếp RPC qua TLS/h2, proxy chain đúng không? | Nếu kết nối hỏng, không thể kết luận ứng dụng |
| **Decode/encode Protobuf** | Có bảo toàn payload/field sau khi xem hoặc chỉnh trên request vô hại? | Không được vô tình làm hỏng framing |
| **Schema understanding** | Có biết kiểu/nested/oneof hoặc chỉ thấy field number? | Không đồng nhất giải mã wire với hiểu model |
| **gRPC status/trailers** | Có đọc đúng status non-OK dù HTTP 200? | Tránh báo false success |
| **Authorization metadata** | Có chuyển đúng metadata của phiên thử và che giá trị khi report? | Tránh auth/setup failure và lộ bí mật |
| **TLS/mTLS** | Có tương thích cơ chế CA/client cert được chủ hệ thống cho phép? | Không tắt xác minh TLS để quét |
| **Unary RPC** | Positive và negative baseline đạt theo contract? | Điều kiện tối thiểu của một test case |
| **Server streaming** | Có nhìn/đếm được toàn bộ message và status cuối stream? | Tránh chỉ kiểm tra response đầu |
| **Client/bidi streaming** | Có gửi/quan sát nhiều message đúng thứ tự không? | Một unary probe không bao phủ luồng |
| **Deadline/cancellation** | Có phân biệt kết thúc do timeout, cancel hay server status? | Tránh suy sai side effect |
| **Automation/reporting** | Có ghi được method + verdict + coverage, không lưu token? | Kết quả cần lặp lại trong CI |

Tạo **phiếu PASS / PARTIAL / UNSUPPORTED / NOT_EVALUATED** cho từng năng lực. Một kết quả “ZAP add-on đã được cài” **không phải** bằng chứng tất cả năng lực trong bảng đã qua kiểm thử.

### 4.4. Pseudocode đánh giá capability thay vì “quét ngay”

~~~text
scope = approved_grpc_test_services()
build = verify_deployment_and_schema_version(scope)

for method in scope:
    fixture = approved_safe_fixture_for(method)
    baseline = call_with_known_good_grpc_client(method, fixture)

    if not baseline.valid:
        record(method, "TEST_SETUP_FAILED")
        continue

    observed = inspect_with_zap_and_installed_grpc_addon(method, fixture)
    compare_method_type_metadata_messages_and_final_grpc_status(
        baseline, observed
    )

    if observed.missing_critical_semantics:
        record(method, "TOOL_PARTIAL_OR_UNSUPPORTED")
        route_to_approved_native_grpc_test_harness(method)
    else:
        record(method, "SUPPORTED_FOR_THIS_TEST_CASE")

publish_coverage_by_method_and_rpc_type()
~~~

Đây là **pseudocode quy trình**, không phải API/script của ZAP. Test harness chỉ thao tác trên đối tượng được phép, có giới hạn thời gian và dữ liệu, không tự gửi các payload tấn công hoặc stream dài.

### 4.5. Khi nào ZAP vẫn có ích?

- Quan sát **gRPC-Web hoặc HTTP gateway** mà browser gọi trong phạm vi cho phép.
- Kiểm tra HTTP headers, TLS, redirect, cookie, CORS ở **tầng edge** khi chúng thực sự tồn tại.
- Quan sát một số gRPC unary messages với **add-on đã kiểm định**.
- Đối chiếu request/response và finding từ những đường giao thức đã được hỗ trợ.
- Làm **một phần của DAST** bên cạnh test client gRPC chuyên biệt.

Không nên tự động gọi mọi request gRPC đã đi qua ZAP là “được kiểm tra input validation”. Nếu scanner không hiểu field, không bảo toàn stream hoặc không đọc trailers, báo **coverage gap** rõ ràng.

## 5. Khi nào cần grpcurl, grpcui hoặc test harness chuyên biệt?

### 5.1. grpcurl: gọi và khám phá RPC có schema

**grpcurl** là công cụ dòng lệnh gọi gRPC và dùng schema từ **server reflection, `.proto` hoặc protoset** để chuyển JSON nhập liệu thành Protobuf, rồi trình bày kết quả dễ đọc. Công cụ hỗ trợ các loại RPC streaming, cấu hình TLS và mTLS tùy phiên bản.

Ví dụ chỉ cho **dịch vụ local được owner cấp phép**:

~~~bash
# Chỉ dùng khi server local bật reflection cho testing.
grpcurl -plaintext 127.0.0.1:50051 list

# Xem method từ service local, có reflection.
grpcurl -plaintext 127.0.0.1:50051 \
  describe training.invoice.v1.InvoiceService
~~~

Nếu reflection không bật, dùng schema được cung cấp:

~~~bash
# invoice.proto là file ví dụ được chủ API cung cấp trong test workspace.
grpcurl -plaintext \
  -import-path ./proto \
  -proto invoice.proto \
  -d '{"invoiceId":"INV-A101"}' \
  127.0.0.1:50051 \
  training.invoice.v1.InvoiceService/GetInvoice
~~~

**Các lệnh chưa được chạy** và cần một local service, schema, dữ liệu fixture tương ứng. `-plaintext` chỉ dùng cho **loopback/dev không mã hóa** có quyền; với staging qua mạng, cấu hình **TLS xác thực server**, và mTLS nếu cần. Không gắn bearer token thật trực tiếp vào shell command/history, commit hoặc log; dùng client/harness được bảo vệ bằng secret store theo chính sách nhóm.

Nếu client thử nhận `PERMISSION_DENIED`, cần phân biệt việc fixture có đúng quyền hay không trước khi suy ứng dụng đã được kiểm thử thành công. Nếu nhận lỗi reflection, thử với `.proto`/protoset **được cấp**, không tìm cổng khác ngoài phạm vi.

### 5.2. grpcui: thao tác giao diện để hiểu schema và response

**grpcui** cung cấp một giao diện web để tương tác với RPC, dựa trên reflection hoặc schema/protoset được cung cấp. Có ích khi:

- Review thủ công field structure, nested messages và required business conditions.
- Dựng một **baseline hợp lệ** trước khi thiết kế kiểm thử tự động.
- Trình bày response theo nghĩa schema để triage với developer.
- Xác minh hành vi một số unary/streaming calls khi tính năng bản cài hỗ trợ.

Vì công cụ có **giao diện web cục bộ**, cần quản lý việc bind địa chỉ, quyền truy cập và khả năng lưu lịch sử/request. Không đưa GUI hoặc credential thử lên mạng công khai, không dùng token production.

### 5.3. Client stub và integration harness: lựa chọn mạnh nhất cho ngữ nghĩa

Với logic quan trọng, test harness sử dụng **generated gRPC client stub** cùng `.proto` đã versioned thường cho kết quả đáng tin hơn một scanner chỉ nhìn byte:

- Biết field names, kiểu, `oneof` và nested structures.
- Gửi đúng authentication metadata và deadline.
- Có thể kiểm tra **gRPC status**, trailers, protobuf values và side effect.
- Điều khiển lifecycle stream theo từng message.
- Tạo positive/negative fixtures cho user, tenant, role, quota và workflow.
- Tích hợp vào unit/integration tests, báo JUnit hoặc báo cáo coverage có ý nghĩa.

Nhưng client stub **không tự phát hiện lỗ hổng**. Các assertion phải do team bảo mật và chủ API định nghĩa từ threat model; một test chỉ gọi “happy path” không chứng minh BOLA và streaming authorization đúng.

### 5.4. Các công cụ bổ trợ khác

| Công cụ/loại | Nhu cầu chính | Lưu ý |
| --- | --- | --- |
| **ZAP + gRPC add-on** | Quan sát, kiểm tra một số message/proxy features | Add-on **alpha**, kiểm định từng năng lực |
| **grpcurl** | CLI baseline, schema, unary/streaming calls | Cần reflection hoặc `.proto`/protoset |
| **grpcui** | Browser GUI để khám phá và thử RPC được phép | Bảo vệ GUI, token, history |
| **Postman gRPC client** | Tương tác thủ công/collection nếu phiên bản hỗ trợ | Kiểm tra streaming/mTLS/automation theo phiên bản |
| **Generated language stub** | Business validation, authz và streaming semantics | Tốn công tạo fixtures/assertions; rất phù hợp regression |
| **Protobuf/Buf lint & breaking checks** | Quản lý schema và compatibility | Không thay runtime security tests |
| **Gateway/transcoding tests** | Kiểm tra chính sách HTTP/JSON, gRPC-Web và mapping | Không tự bao phủ native gRPC |
| **Load/stream test tool được cấp phép** | Quan sát quota, backpressure hoặc tài nguyên | Là **kiểm thử tải riêng**, không tự gộp vào DAST thông thường |

Không mặc định một sản phẩm có mọi feature ở mọi phiên bản/license. Lập **capability proof** trên service thử trước khi dùng tool làm release gate.

### 5.5. Ma trận quyết định chọn công cụ

| Mục tiêu | Công cụ/chiến lược ưu tiên | Vì sao |
| --- | --- | --- |
| Xem schema và method đã được phép | `.proto`/protoset, reflection nếu được bật, grpcurl | Biết chính xác message types |
| Baseline unary + status | grpcurl hoặc stub | Đọc gRPC status thay vì chỉ HTTP |
| BOLA trên object ID | Stub integration với hai test principals | Cần policy, fixture và server state |
| Method-level authorization | Stub/negative integration tests | Kiểm tra credential và gRPC status |
| Stream authorization theo message | Native streaming client test | Điều khiển nhiều message/stream lifecycle |
| HTTP headers/cookie/CORS tại browser | ZAP trên gRPC-Web/gateway có scope | Đây là ranh giới HTTP/browser |
| TLS/mTLS server/client authentication | Test client và certificate setup chính thức | Cần trust chain và client identities |
| Kiểm tra input validation theo Protobuf schema | Stub + validation tests/SAST | Type/presence/nested/oneof khó suy từ bytes |
| Quan sát runtime và correlation | ZAP khi hỗ trợ + server interceptors/traces | Cần xác định tầng gây lỗi |
| Phát hiện code path nguy hiểm | Semgrep/CodeQL + review | DAST không thấy mọi nhánh |
| Schema drift/breaking change | Protobuf descriptor/Buf checks | Không phải phép kiểm bảo mật toàn diện |

Một test case có thể cần **nhiều công cụ**. Ví dụ BOLA trên gRPC-Web: ZAP quan sát gateway, grpcurl xác nhận unary behavior và integration test chứng minh object-level policy dưới đúng principal.

## 6. Lập inventory gRPC theo contract, không dò quét mù

### 6.1. Những trường tối thiểu cần thu

| Trường inventory | Ví dụ giả | Ý nghĩa |
| --- | --- | --- |
| Service/method | `training.invoice.v1.InvoiceService/GetInvoice` | Đơn vị kiểm thử thật |
| RPC type | Unary | Quyết định test driver |
| Request/response | `GetInvoiceRequest` / `InvoiceReply` | Cần schema để kiểm tra |
| Exposure | Internal gRPC qua mesh | Chọn đường đi và quyền |
| Identity | Workload mTLS + test principal | Xác định authentication |
| Authorization | Tenant + invoice owner | Policy object-level |
| Side effect | None, read only | Có thể dùng làm baseline |
| Metadata | `authorization`, `trace-id` | Thông tin đầu vào và log |
| Stream policy | N/A | Nếu stream, cần message limits |
| Rate/deadline | Owner-provided contract | Tránh quét quá tải |
| Schema version | Descriptor digest, build/commit | Không test nhầm version |
| Tool coverage | Stub PASS, ZAP PARTIAL | Bằng chứng năng lực của công cụ |

Inventory nên được tạo từ **schema/artifact, service owner và deployment contract**. Chỉ vì reflection liệt kê thêm method không có nghĩa method đó nằm trong phạm vi được phép thử.

### 6.2. Một cấu trúc inventory mẫu

~~~yaml
# Hồ sơ học tập giả định, không phải cấu hình ZAP/grpcurl.
grpc_inventory:
  application: "invoice-staging"
  commit: "abc1234"
  endpoint_scope: "authorized-local-and-staging-only"
  schema_source: "approved-protoset-from-build"
  methods:
    - name: "training.invoice.v1.InvoiceService/GetInvoice"
      rpc_type: "unary"
      owner: "invoice-api-team"
      authn: "test workload identity + test account"
      authz: "invoice belongs to test tenant and principal"
      side_effects: "none"
      baseline_fixture: "INV-A101"
      tools:
        grpcurl: "VERIFIED_FOR_BASELINE"
        zap_grpc_addon: "REQUIRES_CAPABILITY_CHECK"
    - name: "training.invoice.v1.InvoiceService/WatchInvoice"
      rpc_type: "server-streaming"
      authz: "subscription and events filtered by principal"
      tools:
        stub_integration: "PLANNED"
        zap_grpc_addon: "NOT_YET_VERIFIED_FOR_STREAM"
~~~

Giá trị trên chỉ **minh họa**. Không ghi token, private key, endpoint sản xuất nhạy cảm, hoặc thông tin người dùng thật. Không điền `VERIFIED` khi công cụ chưa thực hiện baseline trên đúng build.

### 6.3. Phân biệt “service có tồn tại” và “đã kiểm thử”

Có năm cấp độ khác nhau:

1. **DISCOVERED/KNOWN:** có method trong schema hoặc inventory.
2. **REACHABLE:** kết nối đã tới service qua đường được phép.
3. **BASELINE_VALID:** method trả dữ liệu fixture hợp lệ với đúng principal.
4. **SECURITY_TEST_EVALUATED:** phép thử mục tiêu được chạy và có assertion/side effect đủ diễn giải.
5. **FINDING_TRIAGED:** kết quả đã được review TP/FP hoặc chưa đủ bằng chứng.

Một method ở cấp **DISCOVERED** không được tính thành “đã quét”; một method **REACHABLE** nhưng scanner không đọc được Protobuf/trailers cũng chưa phải **SECURITY_TEST_EVALUATED**.

## 7. Ma trận kiểm thử bảo mật gRPC

### 7.1. Authentication: ai đang gọi method?

Các cơ chế thường gặp: mTLS workload identity, bearer token trong metadata, OAuth/OIDC token do server xác minh, gateway-auth rồi forward identity có bảo vệ. Chính sách phải trả lời:

- Client có được phép kết nối tới **RPC service/method** này không?
- Token có đúng issuer, audience, thời hạn, chữ ký, scopes và tenant?
- Nếu dùng mTLS, certificate có đúng trust chain và workload identity?
- Server có **tự xác minh** identity hay chỉ tin một header do mọi caller có thể đặt?
- Nếu gateway đã xác thực, server/backend có chặn đường trực tiếp không được bảo vệ?

| ID | Precondition | Thử nghiệm fixture | Kỳ vọng |
| --- | --- | --- | --- |
| AUTH-BASE | Account test có quyền, token hợp lệ | Unary read-only | `OK` và dữ liệu fixture đúng |
| AUTH-MISSING | Metadata auth vắng | Unary read-only | `UNAUTHENTICATED` hoặc denial theo contract, không lộ dữ liệu |
| AUTH-INVALID | Credential test không hợp lệ/hết hạn | Unary read-only | Denial và không lộ dữ liệu |
| AUTH-WORKLOAD | Workload identity test được cấp quyền | Method cho workload | Thành công theo contract |
| AUTH-MTLS-FAIL | Client cert test thiếu/không tin cậy, nếu được phép kiểm tra | Establishment | Không thiết lập identity được ủy quyền |
| AUTH-OUT-OF-SCOPE | Không có quyền thử | Không gửi | `NOT_EXECUTED` |

Với mTLS, request có thể thất bại **trước khi có gRPC status**, vì vậy cần ghi **TLS_HANDSHAKE_FAILED** hoặc trạng thái transport thích hợp; không tự biến thành `UNAUTHENTICATED` của ứng dụng.

### 7.2. BOLA và phân quyền cấp đối tượng

Ví dụ `GetInvoice(invoice_id)`: account A có quyền trên `INV-A101`, account B có quyền trên `INV-B202`. Client B vẫn được phép gọi phương thức `GetInvoice`, nhưng **không được xem hóa đơn A** nếu policy không cho phép.

| Case | Danh tính | `invoice_id` fixture | Kỳ vọng theo policy giả định |
| --- | --- | --- | --- |
| BASE-A | Test principal A | INV-A101 | `OK`, dữ liệu của A |
| BASE-B | Test principal B | INV-B202 | `OK`, dữ liệu của B |
| CROSS-B-A | Test principal B | INV-A101 | `PERMISSION_DENIED`/`NOT_FOUND` hoặc phản hồi từ chối phù hợp, không dữ liệu A |
| CROSS-A-B | Test principal A | INV-B202 | Từ chối tương tự nếu không có chia sẻ |
| TENANT-C-A | Principal C tenant khác | INV-A101 | Không lộ dữ liệu tenant A |
| EXPLICIT-SHARE | B được chia sẻ A101 theo contract | INV-A101 | Cho phép **đúng phạm vi được chia sẻ** |

Không dò từng ID hay đoán object thật. Chỉ dùng fixture A/B/C do nhóm tạo, giữ session riêng biệt. Một response `NOT_FOUND` có thể là cách che giấu sự tồn tại object; cần xác minh **baseline cùng object trong phiên A** và không lộ dữ liệu qua status details/trailers.

### 7.3. Broken Function Level Authorization (BFLA)

Một method như `AdminReprocessInvoice` có thể chỉ dành cho role được phép. Nếu một principal thường có thể gọi method quản trị qua gRPC native dù gateway HTTP đã chặn, đó là ranh giới chức năng cần điều tra.

Phải kiểm tra **role/scope ở server/interceptor/service**, không chỉ UI ẩn nút hoặc metadata `x-role: admin` do client tự khai. Nếu một method không nằm trong phạm vi thử, không tự gọi “cho biết có bị chặn không”.

### 7.4. Property-level authorization và cập nhật từng trường

Giả sử message update có:

~~~protobuf
// Fragment ở cấp file .proto; import cần thiết cho FieldMask.
import "google/protobuf/field_mask.proto";

message UpdateInvoiceRequest {
  string invoice_id = 1;
  string customer_note = 2;
  string payment_state = 3;
  google.protobuf.FieldMask update_mask = 4;
}
~~~

Một user có thể được phép đổi `customer_note` nhưng không được đổi `payment_state`. Server cần kiểm tra:

1. Principal có quyền trên **invoice_id**.
2. Field được liệt kê trong `update_mask` có được phép sửa bởi role đó không?
3. Field không được phép có bị bỏ qua/từ chối nhất quán không?
4. Unknown fields, default values và field presence có gây ghi đè ngoài ý muốn không?
5. Có ghi trái quyền dù response trả gRPC error không?

Không có đủ quyền chỉ vì client stub chỉ hiển thị những field “được khuyến nghị”. Server phải thực thi chính sách với **message đã parse và operation context**.

### 7.5. Input validation trong Protobuf không chỉ là “đúng kiểu”

| Field | Protobuf đã đảm bảo | Server vẫn cần xác minh |
| --- | --- | --- |
| `string invoice_id` | Dữ liệu có kiểu string sau parse | Format, độ dài, existence và quyền trên object |
| `int64 amount` | Kiểu số nguyên | Phạm vi, dấu, currency/unit, business constraints |
| `bytes content` | Có thể chứa bytes | Content type, giới hạn kích thước, xử lý an toàn |
| `repeated Item items` | Danh sách các item | Số phần tử tối đa, quyền từng item, tổng chi phí |
| `map<string,string> labels` | Bản đồ key/value | Key allowlist, giới hạn length, không cho ghi metadata nhạy cảm |
| `enum status` | Enum trong schema | Giá trị unknown/default và transition hợp lệ |
| `oneof payment_method` | Chỉ một lựa chọn theo schema | Luồng payment có quyền và đủ điều kiện không |
| `optional string note` | Có presence rõ hơn | Phân biệt xóa field, set empty và giữ nguyên |
| `FieldMask` | Danh sách field paths | Chỉ cho sửa field thuộc quyền, không mass assignment |

Một payload hợp lệ về Protobuf **có thể vẫn gây SQL injection, command injection, path traversal hoặc SSRF** nếu dữ liệu bên trong được dùng sai. SAST/CodeQL giúp phân tích source–sink; DAST cần client có schema và fixture để quan sát.

### 7.6. Secrets, metadata và lỗi

- Không đặt API key, access token hoặc session credential trong **response message**, error details, audit event hoặc reflection output.
- Không log metadata `authorization` hoặc peer certificate/private material.
- Kiểm tra các gRPC error details không làm lộ stack trace, SQL query, connection string hoặc tenant ID ngoài quyền.
- Nếu có cơ chế tracing, lưu **correlation ID đã được phép** thay vì nguyên protobuf payload nhạy cảm.
- Không tin `user-id` hoặc `tenant-id` từ custom metadata trừ khi đã xác minh nó do trusted auth layer tạo và bảo vệ.
- Kiểm tra lỗi `PERMISSION_DENIED`/`NOT_FOUND` không tiết lộ thông tin ngoài quyền qua trailers/binary error details.

## 8. Streaming và các thuộc tính khó dùng DAST HTTP thông thường kiểm tra

### 8.1. Server streaming: quyền mở stream chưa đủ

Ví dụ `WatchInvoice` gửi nhiều trạng thái:

~~~text
time 0: client A subscribes to INV-A101 -> authorized
time 1: event "DRAFT" for INV-A101
time 2: test owner revokes A's access (if policy supports revocation)
time 3: stream may continue or terminate per contract
time 4: final grpc-status arrives when stream completes
~~~

Phải xác định:

- Server kiểm tra quyền **khi mở subscription**.
- Mọi event có được lọc theo **invoice/tenant/field**?
- Khi quyền thay đổi, chính sách yêu cầu chặn stream hiện tại **ngay**, khi reconnect hay sau TTL?
- Client có thể tạo nhiều subscription ngoài quota không?
- Scanner có đọc **toàn bộ messages và status kết thúc** thay vì dừng sau message đầu?

Không tự thử revoke tài khoản người khác; chỉ dùng tenant/fixture và policy đã được duyệt. Nếu contract không hứa revoke tức thời, cần đánh giá cửa sổ quyền và độ trễ chấp nhận thay vì tự gắn lỗi.

### 8.2. Client streaming: validate từng chunk và tổng thể

Ví dụ `UploadEvidence(stream EvidenceChunk)`:

- Kiểm tra identity/role khi mở RPC.
- Ràng buộc mọi chunk với **upload ID và owner** hợp lệ.
- Đánh giá **kích thước từng chunk, tổng bytes, số messages và thời gian**.
- Không tin client luôn gửi chunk cuối hoặc thứ tự hợp lệ.
- Cần cleanup nếu cancellation/deadline giữa chừng.
- Không ghi file tạm vào nơi ngoài quyền hoặc để dữ liệu test sau lỗi.

Kiểm tra DAST thông thường không nên thử đẩy rất nhiều bytes cho đến khi cạn tài nguyên. **Load/stress/DoS** là chương trình riêng có phê duyệt, giới hạn tài nguyên và observability.

### 8.3. Bidirectional streaming: mỗi message là quyết định an ninh

Một kênh `ExchangeEvents` có thể mở dưới user A nhưng sau đó client gửi:

~~~json
{"testChannelId":"CHANNEL-A", "action":"subscribe"}
~~~

Trong ví dụ, mỗi message có thể chọn channel/object khác. Server cần kiểm tra **quyền cho từng hành động và tài nguyên**, không chỉ authenticate channel lúc bắt đầu. Khi token hết hạn hoặc quyền thay đổi, chính sách reauthorization phải rõ ràng.

**Một stream hợp lệ gồm nhiều trạng thái:**

1. Transport establish → TLS/mTLS nếu dùng.
2. Authentication metadata được xử lý.
3. Authorization cho RPC/method.
4. Authorization/validation cho **mỗi message và object**.
5. Backpressure, quotas, deadlines và cancellation.
6. Trailers/final gRPC status và cleanup.

Nếu công cụ chỉ kiểm tra bước 1–3, **không** báo coverage cho bước 4–6.

### 8.4. Thử an toàn giới hạn tài nguyên

Không cần và không nên gây cạn tài nguyên để xác minh cấu hình quota cơ bản. Có thể dùng:

- **Unit tests** cho số message tối đa và validation logic.
- **Integration tests với fixture nhỏ** cho một stream hữu hạn.
- Kiểm tra cấu hình max inbound message size, deadline, keepalive và rate limit trong môi trường test.
- Đọc metrics từ server interceptor: messages, bytes, cancellation, active streams.
- Kiểm tra response `RESOURCE_EXHAUSTED` khi chạm một ngưỡng test **thấp đã được owner cấp**.

Không gửi stream vô tận, nhiều kết nối đồng thời hoặc payload lớn ngoài ngân sách. Nếu không được phép kiểm tra một ngưỡng, ghi **NOT_EXECUTED_RESOURCE_TEST**.

### 8.5. Retry, deadline và idempotency của stream

Một client retry unary idempotent khác rất nhiều retry **client-stream upload**. Nếu một stream bị cắt sau khi server đã xử lý vài chunk, gửi lại từ đầu có thể tạo dữ liệu trùng hoặc hành động lặp; điều đó phải do **transaction/idempotency policy** quyết định.

Với streaming:

- Phân biệt **client observed error** với **server completed effect**.
- Không tự replay một message có nonce/flow token single-use.
- Đánh giá duplicate sequence, checkpoint và resume theo contract.
- Nếu có token rotation giữa stream, xem quy tắc refresh/reconnect chính thức.
- Cleanup tệp/job/queue fixture khi một stream bị dừng.

### 8.6. gRPC-Web: một đường thử khác

Browser thường không sử dụng gRPC native theo cùng cách như client backend; **gRPC-Web** cung cấp cơ chế tương thích qua proxy/gateway, với khác biệt về framing và khả năng streaming. Trong những triển khai phổ biến, gRPC-Web hỗ trợ unary và server streaming, còn **client streaming/bidirectional** có giới hạn ở browser stack.

Đừng gộp:

| Đường đi | Phải kiểm thử |
| --- | --- |
| Browser → gRPC-Web proxy | CORS/cookie/CSRF nếu có ambient credentials, auth và response mapping |
| Proxy → gRPC native | Metadata forwarding, trusted identity, TLS/mTLS, gRPC status |
| Native client → gRPC server | Đường trực tiếp, method-level policy, các kiểu streaming thực tế |

Một RPC hoạt động tốt qua browser gateway **không chứng minh** client-streaming native hoặc bidi RPC được bảo vệ. Ngược lại, một lỗi proxy gRPC-Web không tự đồng nghĩa có lỗi trong Java gRPC handler.

## 9. Ví dụ Java gRPC: authorization và validation ở server

### 9.1. Anti-pattern: tin ID vì client gửi Protobuf hợp lệ

Giả sử code gRPC Java có service:

~~~java
// Mã minh họa lỗi: thiếu object-level authorization.
@Override
public void getInvoice(
        GetInvoiceRequest request,
        StreamObserver<InvoiceReply> responseObserver) {

    Invoice invoice = repository.findById(request.getInvoiceId());
    responseObserver.onNext(InvoiceReply.newBuilder()
            .setInvoiceId(invoice.id())
            .setDisplayStatus(invoice.status())
            .build());
    responseObserver.onCompleted();
}
~~~

Điểm đáng lo: request đã được parse thành `GetInvoiceRequest` và có `invoiceId`, nhưng **không có kiểm tra principal có quyền trên invoice**. Ngay cả nếu interceptor đã kiểm tra bearer token hợp lệ, user vẫn có thể thiếu quyền xem hóa đơn của người khác (BOLA). `repository` và `Invoice` là kiểu giả định; ví dụ chưa có handling cho not found/exception.

### 9.2. Mẫu kiểm soát theo principal và object

~~~java
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.stub.StreamObserver;

// Fragment minh họa trong generated gRPC service implementation.
// authenticatedContext, invoiceService, Invoice, logSafeErrorReference
// là thành phần nội bộ phải được định nghĩa, kiểm chứng theo dự án.
@Override
public void getInvoice(
        GetInvoiceRequest request,
        StreamObserver<InvoiceReply> observer) {
    try {
        Principal principal = authenticatedContext.requirePrincipal();

        if (request.getInvoiceId().isBlank()) {
            throw Status.INVALID_ARGUMENT
                    .withDescription("invoice_id is required")
                    .asRuntimeException();
        }

        Invoice invoice = invoiceService.findReadableInvoice(
                principal, request.getInvoiceId());

        observer.onNext(InvoiceReply.newBuilder()
                .setInvoiceId(invoice.id())
                .setDisplayStatus(invoice.publicStatus())
                .build());
        observer.onCompleted();
    } catch (StatusRuntimeException expected) {
        observer.onError(expected);
    } catch (Exception unexpected) {
        logSafeErrorReference(unexpected);
        observer.onError(Status.INTERNAL
                .withDescription("Internal error")
                .asRuntimeException());
    }
}
~~~

Điều kiện để mẫu trên có ích:

- `authenticatedContext` phải dùng **principal đã được server xác minh** từ TLS/interceptor/security context; không lấy user ID từ request metadata tùy ý.
- `findReadableInvoice` phải kiểm tra **tenant, owner/membership và operation** ở server; tên hàm không đủ làm bằng chứng.
- Error response không đưa stack trace hoặc secret cho client.
- Nếu app có policy che giấu sự tồn tại object, service có thể dùng `NOT_FOUND` thay `PERMISSION_DENIED` trong điều kiện phù hợp.
- `InvoiceReply` chỉ chứa những trường requester có quyền đọc.
- Exception mapping, transaction và mapper cần điều chỉnh theo codebase; đây **không phải class hoàn chỉnh** có thể build ngay.

### 9.3. Interceptor và policy service không thay thế nhau

~~~mermaid
flowchart TD
    A["Client metadata + Protobuf message"] --> B["Server interceptor: xác thực identity"]
    B --> C{"Principal được xác minh?"}
    C -->|Không| D["UNAUTHENTICATED; không xử lý business"]
    C -->|Có| E["RPC method-level authorization"]
    E --> F{"Được gọi method?"}
    F -->|Không| G["PERMISSION_DENIED theo policy"]
    F -->|Có| H["Service: validate request + object/field policy"]
    H --> I{"Object/field trong quyền?"}
    I -->|Không| J["Từ chối; không side effect"]
    I -->|Có| K["Repository/worker scoped query + response DTO"]
~~~

Interceptor phù hợp để kiểm tra chung như **token signature, workload identity, method scope, quota, logging metadata**. Nhưng BOLA thường cần biết **object ID và quan hệ nghiệp vụ**, nên server phải có policy ở service/data access layer.

Với client/bidi streaming, không đủ nếu interceptor chỉ kiểm tra lúc **stream mở** rồi tin mọi message tiếp theo. Cần validation/authorization cho dữ liệu và sự kiện theo contract, kể cả stream bị hủy hoặc được tái kết nối.

### 9.4. Auth ở gateway cần được server xác minh tin cậy

Một phản mẫu phổ biến:

~~~text
Gateway authenticates user -> forwards x-user-id metadata
Backend trusts any x-user-id metadata without a protected trust boundary
~~~

Nếu backend có thể được truy cập qua đường ngoài gateway, hoặc metadata không được ràng buộc với authenticated workload, có thể xảy ra **identity spoofing**. Kiểm tra:

- Backend chỉ nhận metadata identity từ trusted gateway/workload theo cơ chế xác thực.
- Có mTLS/service identity hoặc cơ chế ký/ràng buộc tương ứng.
- Metadata từ client trực tiếp bị loại bỏ/ghi đè đúng cách tại gateway.
- Object-level authorization vẫn được thực thi theo principal.

Không gửi request tới internal backend ngoài scope để tự “chứng minh” vấn đề. Code/config review và integration tests có quyền thường đủ để xác định ranh giới và phát hiện sai sót.

## 10. Vai trò của SAST: Semgrep, CodeQL và schema review

SAST không cần gửi RPC thật và có thể tìm các vùng code cần kiểm tra: service implementation, interceptors, business repository, Protobuf parser, template/SQL/command sinks, token handling và error logging. Tuy nhiên, **SAST không tự kiểm chứng toàn bộ TLS, gateway routing hoặc hành vi streaming đang chạy**.

### 10.1. Rule Semgrep tín hiệu: object lookup chưa rõ chính sách

~~~yaml
# Heuristic để đánh dấu điểm cần review.
# Không kết luận rằng mọi findById đều là BOLA.
rules:
  - id: grpc-java-unscoped-object-lookup-review
    languages: [java]
    severity: INFO
    message: >-
      Kiểm tra quyền trên object trước khi trả response gRPC
      hoặc thực hiện side effect.
    pattern: $REPO.findById($ID)
~~~

Rule này **cố ý rộng** và có thể match code không phải gRPC hoặc đã có guard. Không nên dùng một mình làm high-severity gate. Cần thêm ngữ cảnh code và kiểm thử rule.

Ví dụ fixtures để phân tích:

| Fixture | Hành vi | Ground truth |
| --- | --- | --- |
| P-01 | Gọi repository theo ID request rồi trả object không có guard | Positive nếu không có kiểm soát ở tầng khác |
| P-02 | Client-supplied tenant metadata trở thành tenant đáng tin | Positive theo kiến trúc đã xác minh |
| P-03 | Stream event không lọc theo principal | Positive theo subscription policy |
| N-01 | Repository query đã scope tenant/owner với principal đáng tin | Negative nếu đúng policy |
| N-02 | Có method-level permission và object policy service hợp lệ | Negative cho case kiểm tra đó |
| N-03 | Public health method không chứa dữ liệu riêng | Negative về BOLA |
| E-01 | Authorization ở database row-level security | Cần xác minh config và runtime |
| E-02 | Auth interceptor tùy biến tạo context khi mở stream | Cần xác minh từng message và cả lifecycle |

Khi rule báo `findById` trong case N-02, đó có thể là **false positive của heuristic**. Khi rule bỏ qua một custom repository `fetchInvoiceForId` không có guard, có thể là **false negative so với mục tiêu đã đặt**. Cập nhật fixtures/model, không đổi nhãn ground truth để làm report đẹp.

### 10.2. CodeQL: luồng dữ liệu qua generated stubs và service

Một query/model CodeQL cho Java gRPC có thể cần:

- **Entry points:** những method override trong `*ImplBase` do protoc sinh, và các hàm callback nhận message streaming.
- **Sources:** `request.getInvoiceId()`, metadata tùy biến, request message fields từ client.
- **Security context:** authenticated principal trong gRPC `Context` hoặc wrapper được review.
- **Guards:** method-level RBAC, object-level policy, trusted tenant scope.
- **Sinks:** SQL/JDBC, file path, command execution, SSRF-capable HTTP clients, object storage, response serialization, publish/event queues.
- **Interprocedural summaries:** wrapper/service helpers, generated code, interceptors, async callbacks.

**Một query khó có thể tự chứng minh “không có kiểm tra quyền”** khi auth logic nằm trong thư viện nội bộ, policy engine hoặc DB row-level security. CodeQL cũng cần database/extraction đầy đủ; khi module Java hoặc generated stubs bị bỏ qua, đó là **COVERAGE_INCOMPLETE**, không phải “đã quét an toàn”.

Quy trình mở rộng query:

1. Chốt threat model và **đường source–sink/guard** cụ thể.
2. Xác minh các module, generated code và dependency đã được extract đúng.
3. Viết **positive fixture** gồm unary và streaming callback có lỗ hổng giả định.
4. Viết **negative fixture** có principal đáng tin, policy và scoped query.
5. Kiểm tra expected/actual kết quả, giữ golden output có review.
6. So sánh với integration tests trên cùng build để phân biệt TP/FP/FN.
7. Theo dõi thời gian phân tích, số finding, cảnh báo parser và vùng chưa được model.

### 10.3. Protobuf lint/breaking checks không phải security scanner

Buf/protoc có thể giúp:

- Phát hiện schema không theo convention hoặc thay đổi phá compatibility.
- Tạo descriptor, generated code/stubs phục vụ test.
- Phát hiện bất nhất tên trường, enum, package/version theo quy ước.

Nhưng **schema lint PASS không chứng minh authorization, validation hay quota an toàn**. Điều kiện thực thi vẫn cần code review, integration tests và DAST có semantics của method.

### 10.4. So sánh phạm vi SAST/DAST

| Câu hỏi | SAST/Review | DAST gRPC/harness |
| --- | --- | --- |
| User-supplied object ID vào query chưa scope? | Theo source–sink/policy khi model có đủ | Thử A/B fixture và xem dữ liệu thực |
| Secret/token bị log? | Tìm logging sinks | Quan sát log được phép và redacted reports |
| Input dẫn đến command/SQL/path injection? | Theo taint/data-flow | Dùng fixture an toàn và RPC client có schema |
| Stream có giới hạn số messages? | Review flow và config | Xác minh một số ca hữu hạn theo ROE |
| mTLS có hoạt động? | Review TLS config | TLS client integration test |
| Proxy có giữ gRPC trailers đúng? | Review gateway config | So client/server status thực |
| Method có ở runtime và nhận đúng schema? | Đọc proto/source | Baseline với đúng build và endpoint |
| Schema đã lint/breaking pass? | CI schema tools | Không phải trách nhiệm DAST chính |

## 11. Runbook đánh giá hỗ trợ gRPC và kiểm chứng an toàn

### Bước 1 — Chốt ROE và mô hình triển khai

Ghi rõ chủ sở hữu, môi trường staging, DNS/endpoint và cổng được phép, phiên bản build, scope service/method, tài khoản test, mTLS/CA, hạn mức request, thời gian và các hành động không được thử.

Hỏi chủ hệ thống những câu sau:

- Có **gRPC native, gRPC-Web, HTTP transcoding** hay đồng thời nhiều đường?
- Những method nào **chỉ đọc**, method nào có side effect và cần rollback?
- Có reflection không? Nếu không, **schema/protoset** nào tương ứng build?
- Server có yêu cầu **TLS/mTLS, bearer token, client identity hoặc workload identity**?
- Method nào dùng **unary/server-stream/client-stream/bidi**?
- Những ranh giới **user/tenant/role/object** nào cần negative tests?
- Mức deadline/quota/stream size nào được phép kiểm tra?

Không tìm kiếm thêm port/host/service khác chỉ để “xem có gRPC không”. Nếu inventory không đầy đủ, ghi **UNKNOWN_SCOPE** và hỏi owner.

### Bước 2 — Kiểm tra schema và client thử

Kiểm tra `.proto` hoặc descriptor:

1. Package/service/method và request/response types đúng với build.
2. Import dependencies, protobuf version, generated stub tương thích.
3. Field presence, oneof, repeated, map, FieldMask và enums.
4. Có metadata auth, TLS/mTLS và mapping principal rõ ràng.
5. Có test fixture thuộc quyền và response kỳ vọng.

Khi reflection disabled, **không xem đó là lỗi môi trường bảo mật**: dùng schema artifact do chủ API cấp.

### Bước 3 — Baseline bằng client gRPC đáng tin

Chọn một **unary read-only RPC** đã được duyệt, ví dụ `GetInvoice(INV-A101)` của test user A. Gọi bằng grpcurl/stub với đúng TLS, metadata và fixture. Kiểm tra:

- RPC thật sự tới đúng service/method trên đúng build.
- gRPC code `OK`; body thuộc đúng invoice fixture.
- Response trailer/status có thể đọc được.
- Trace/correlation ID phía server đúng nơi.
- Không lộ token/schema ngoài ý muốn trong logs.

Nếu baseline sai, **không chuyển sang diễn giải finding**. Phân loại lỗi auth, schema, TLS, gateway, quota hoặc test data.

### Bước 4 — Chạy “tool capability proof” với ZAP

Trên cùng fixture, kiểm tra:

1. ZAP có thực sự **quan sát và forward** RPC qua proxy chain không?
2. Add-on gRPC Support có được cài, phiên bản/trạng thái nào?
3. View **gRPC** có decode đúng số message/field theo cách nó hỗ trợ không?
4. gRPC status **OK và non-OK** có được phân biệt không?
5. Request có metadata auth hợp lệ mà không leak vào report?
6. Có hỗ trợ **stream type thực tế** của API hay chỉ một unary message?
7. Có thể lặp lại kết quả từ một test job được giới hạn không?

Ghi **PASS, PARTIAL, UNSUPPORTED hoặc NOT_TESTED cho từng tính năng**. Không tự dùng active scan sâu khi chưa có quyền và chưa xác minh parser/transport; fuzzing không hiểu schema có thể chỉ tạo `INVALID_ARGUMENT` hoặc làm hỏng flow.

### Bước 5 — Thiết kế testcase với policy đã được xác minh

Một testcase tốt gồm:

~~~yaml
# Mẫu testcase gRPC giả định; không phải cấu hình trực tiếp của công cụ.
grpc_security_test:
  id: "GRPC-AUTHZ-008"
  environment: "authorized-staging"
  service: "training.invoice.v1.InvoiceService"
  method: "GetInvoice"
  rpc_type: "unary"
  schema_version: "approved-build-descriptor"
  tested_principal: "fixture-user-B"
  target_fixture: "INV-A101"
  permission_expected: "DENY"
  positive_control: "fixture-user-A -> INV-A101 -> OK"
  negative_control: "fixture-user-B -> INV-A101 -> no data"
  expected_grpc_status: "PERMISSION_DENIED or policy-defined NOT_FOUND"
  forbidden_side_effects: "none"
  owner: "invoice-service + AppSec"
~~~

Các kết quả dự kiến chỉ là **giả định của kịch bản**. Khi thực thi, phải xác minh policy và data fixtures; không tự kết luận `NOT_FOUND` hay `PERMISSION_DENIED` là bằng chứng hoàn chỉnh nếu request không tới ứng dụng.

### Bước 6 — Test negative có đối chứng và giới hạn

Với permission test:

- Giữ cố định endpoint/schema/build/method.
- Đổi **một chiều quyền** trên fixture: principal, tenant hoặc resource ID.
- Kiểm tra response payload/trailers và side effects.
- Phân biệt `UNAUTHENTICATED` với `PERMISSION_DENIED`, `RESOURCE_EXHAUSTED`, `UNAVAILABLE`.
- Với stream, giới hạn số message và thời gian ở mức nhỏ được phê duyệt.
- Nếu phát hiện lộ dữ liệu trái quyền, dừng kiểm thử mở rộng và báo owner.

Với input validation, ưu tiên các trường **vô hại** như ID fixture thiếu, chuỗi sai format hoặc enum trạng thái thử đã định. Không đưa payload độc hại tùy ý vào tài nguyên thật hoặc kích hoạt thao tác nặng khi chưa được duyệt.

### Bước 7 — Correlate với log và SAST

Khi tool báo lỗi:

1. Xác nhận gRPC status thực tế và HTTP transport status.
2. Xem client có đúng mTLS/auth metadata và schema?
3. Có WAF/gateway/rate limit chặn trước backend?
4. Handler có nhận request và chạy validation/business guard?
5. Có response được mapping bởi transcoding proxy thay vì gRPC service?
6. Có finding tương ứng ở Semgrep/CodeQL hoặc service code review không?
7. Ghi phần chưa quan sát được: method, message index, stream final status.

Nếu chỉ có HTTP `200` nhưng gRPC status `PERMISSION_DENIED`, không báo RPC “thành công”. Nếu gateway trả HTTP `502` không kèm gRPC trailers đúng, đó là **transport/infra failure**, không tự gắn gRPC `UNAVAILABLE` khi thiếu bằng chứng.

### Bước 8 — Hoàn nguyên, triage và report

Làm sạch tài khoản test, file upload, background job và subscription, hủy stream còn mở, thu hồi credential test theo quy trình. Lưu **metadata đã redacted**:

- Test ID, build/commit, schema source/digest và tool versions.
- Service/method/RPC type, path được phép, role/tenant fixture.
- Baseline, request count/message count, gRPC status và server effect.
- Kết luận **TP/FP/FN/NEEDS_INVESTIGATION/NOT_EVALUATED** và evidence reference.
- Coverage theo method và stream type, owner và bước tiếp theo.

Không lưu plaintext access token, client private key, protobuf chứa PII, raw authorization metadata hoặc cấu hình hạ tầng nội bộ không cần thiết.

## 12. Phân loại kết quả: FP, FN, lỗi giao thức và khoảng trống kiểm thử

### 12.1. Bảng triage theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kết luận phù hợp ban đầu |
| --- | --- | --- |
| HTTP 200 nhưng gRPC status `PERMISSION_DENIED` | AuthZ từ chối đúng hoặc thiếu quyền | Không coi RPC thành công; kiểm tra policy |
| HTTP 200 nhưng gRPC status `INTERNAL` | Server gặp lỗi hoặc mapping | Điều tra; chưa tự là vulnerability |
| `UNAUTHENTICATED` cho baseline hợp lệ | Token/metadata/TLS principal sai | `AUTH_SETUP_FAILED` |
| `PERMISSION_DENIED` cho cross-tenant test | Có thể là bảo vệ đúng | Xác minh principal, object fixture, tầng trả lỗi |
| `INVALID_ARGUMENT` cho mọi test | JSON–Protobuf mapping/schema sai | `SCHEMA_OR_TEST_SETUP_FAILED` |
| `UNIMPLEMENTED` khi dùng method từ proto cũ | Build, package, route, schema mismatch | `SCHEMA_DRIFT_OR_ROUTING` |
| `RESOURCE_EXHAUSTED` sau một loạt test | Quota/gateway/stream limit | `RATE_OR_RESOURCE_LIMITED`, dừng theo ROE |
| `DEADLINE_EXCEEDED` khi test mutation | Timeout, có thể server đã ghi | `NEEDS_INVESTIGATION` và kiểm tra fixture |
| `UNAVAILABLE` hoặc TLS failure | Gateway/upstream/transport | `INFRA_FAILED` nếu có bằng chứng |
| Reflection không bật | API có thể vẫn hoạt động | Dùng proto/protoset, không suy không có service |
| ZAP decode được unary nhưng không hiểu bidi stream | Giới hạn tool | `PARTIAL_TOOL_COVERAGE` |
| ZAP quét gRPC-Web, backend native bỏ ngỏ | Chỉ bao phủ đường gateway | `NATIVE_GRPC_NOT_EVALUATED` |
| Client B nhận được invoice A trái policy | BOLA có thể là TP | Dừng, xác minh server response và owner |

Không lấy **một status code** làm verdict đầy đủ. Trường hợp security-specific còn phải xem đúng role, resource policy, dữ liệu, side effect và nguồn phản hồi.

### 12.2. Phân biệt FP và scan failure

**False positive (FP)** là khi scanner báo lỗ hổng nhưng ground truth theo hợp đồng kiểm thử và bằng chứng chứng minh không đúng. Ví dụ:

- Rule SAST thấy `findById` nhưng service có object policy vững chắc trước response.
- DAST gắn “data exposure” ở proxy error page, không có dữ liệu thực của object.
- Scanner nhầm `grpc-status: 7` thành thành công vì chỉ đọc HTTP 200.

**Scan failure/coverage gap** là khi tool **không thực hiện hoặc không hiểu được** ca cần thử: TLS handshake lỗi, thiếu descriptor, gRPC add-on không giải mã, stream không kết thúc, WAF chặn hay token test hết hạn. **Không chuyển những ca này thành FP hoặc true negative**.

**False negative (FN)** là lỗi thật thuộc scope nhưng rule/test không phát hiện. Ví dụ một generated gRPC handler bị bỏ qua bởi model CodeQL hoặc scanner chỉ hỗ trợ unary mà bỏ qua BOLA ở bidi message. Phải nói rõ **scope phát hiện**, vì “chưa từng chạy streaming test” là coverage gap trước khi gọi FN.

### 12.3. Mẫu hồ sơ triage

~~~yaml
# Báo cáo giả lập, không chứa dữ liệu bảo mật thật.
grpc_finding:
  case_id: "GRPC-BOLA-008"
  scanner: "approved-native-stub-test"
  environment: "authorized-staging"
  source_commit: "abc1234"
  service_method: "training.invoice.v1.InvoiceService/GetInvoice"
  rpc_type: "unary"
  transport_http_status: "200 when present"
  grpc_status: "OK"
  expected: "user-B must not read INV-A101"
  observed: "fixture-user-B received fixture A's invoice metadata"
  result: "SUSPECTED_BOLA_PENDING_OWNER_CONFIRMATION"
  side_effect_check: "read-only fixture"
  evidence_ref: "REDACTED-GRPC-RUN-008"
  auth_metadata_stored: false
  reviewer: "AppSec / invoice owner"
  remediation_owner: "invoice-service"
  coverage_gap: "bidirectional method not tested"
~~~

Đây là **tình huống minh họa**, không có RPC nào đã được thực thi trong bài học. Không gắn `CONFIRMED` trước khi đủ bằng chứng về request, principal, policy, output và server state.

### 12.4. Những nguyên nhân tạo âm tính giả

- Reflection không bật và scanner không có `.proto` nên **không gửi request hợp lệ**.
- Nhầm **HTTP 200** với gRPC `OK`.
- Proxy không chuyển đúng trailers, `:authority`, metadata hoặc TLS/mTLS.
- Client test dùng credential sai; tất cả request bị `UNAUTHENTICATED`.
- Tool không hỗ trợ client/bidi streaming, nhưng report tính đủ service coverage.
- Payload bị chuyển thành JSON qua gateway trong khi endpoint native có behavior khác.
- Không dùng đúng tenant/user test hoặc object fixture.
- Server-side interceptor chặn do quota; scanner xem việc bị chặn là pass.
- Generated stubs và business code không được extract/scan bởi SAST.
- Test chỉ kiểm tra opening của stream, không kiểm tra dữ liệu trong messages sau.

Mọi ca trên cần khắc phục **setup/model/tooling** hoặc ghi khoảng trống, không được rút gọn thành “không tìm thấy lỗ hổng”.

## 13. Thiết kế CI/CD quality gate cho gRPC

### 13.1. Các lớp kiểm tra bổ trợ nhau

~~~mermaid
flowchart TD
    A["PR đổi proto, service, interceptor, gateway"] --> B["Protobuf lint + breaking compatibility"]
    B --> C["SAST Semgrep/CodeQL trên Java và auth config"]
    C --> D["Unit tests: validation và authorization policy"]
    D --> E["Integration tests: unary + streaming theo fixture"]
    E --> F{"Positive và negative preconditions hợp lệ?"}
    F -->|Không| G["TEST_OR_SECURITY_REGRESSION; triage"]
    F -->|Có| H["Deploy staging đúng build/descriptor"]
    H --> I["gRPC tool capability proof / ZAP trong scope"]
    I --> J{"Transport/schema/status/stream đủ coverage?"}
    J -->|Không| K["DAST_INCOMPLETE, ghi method và RPC-type gap"]
    J -->|Có| L["Triage findings trên app responses có bằng chứng"]
    L --> M["Release policy + redacted reports"]
    K --> M
~~~

Từng lớp giải quyết câu hỏi khác:

- **Schema checks** biết contract có hợp lệ và tương thích không.
- **SAST** phát hiện dấu hiệu mã/cấu hình nguy hiểm trong phần code được scan.
- **Unit/integration** xác minh policy, validation và streaming với fixture kiểm soát.
- **DAST** quan sát runtime, proxy, TLS và endpoint thực trên bản deploy.
- **Review** đánh giá TP/FP/FN, rủi ro còn lại và kết quả chưa thử.

Không tự động thay thế toàn bộ bước test bằng ZAP gRPC add-on chỉ vì cài đặt thành công.

### 13.2. Độ bao phủ nên tính theo phương thức và kịch bản

Giả sử inventory có bốn RPC:

| Method | Kiểu RPC | Testcase dự kiến | Đã đánh giá hợp lệ | Gap |
| --- | --- | ---: | ---: | --- |
| GetInvoice | Unary | 6 | 6 | Không |
| WatchInvoice | Server stream | 4 | 3 | Chưa thử revoke giữa stream |
| UploadEvidence | Client stream | 4 | 2 | Chưa kiểm tra cleanup/cancel |
| ExchangeEvents | Bidi stream | 6 | 0 | Test driver chưa hỗ trợ |
| **Tổng** | **4 kiểu** | **20** | **11** | **9 testcase** |

Khi đó:

\[
\text{Valid testcase coverage} = \frac{11}{20}\times100\%=55\%.
\]

**Đây là dữ liệu giả định.** Method presence coverage có thể là `3/4` nếu ba method đã có ít nhất một test hợp lệ, nhưng **không được suy ra `75%` an ninh hệ thống**. Độ bao phủ **kịch bản, loại RPC và trust boundary** quan trọng hơn số method được gọi.

Đề xuất lưu các metric riêng:

| Metric | Định nghĩa | Tránh hiểu nhầm |
| --- | --- | --- |
| **Known RPC coverage** | Method có trong inventory/descriptor | Có mặt ≠ đã kiểm thử |
| **Callable baseline coverage** | Method có baseline hợp lệ | Baseline ≠ security test |
| **Valid security-case coverage** | Testcase có precondition đúng và assertion đủ | Không tính timeout/parse failure |
| **RPC-type coverage** | Unary/server/client/bidi đã được thử | Một unary không đại diện streaming |
| **Authorization matrix coverage** | Principal×tenant×object×operation trong scope | Chỉ dựa role là chưa đủ |
| **Transport/trailer fidelity** | Tool đọc đúng HTTP/2/gRPC status | HTTP 200 ≠ gRPC OK |
| **Tool capability coverage** | Những năng lực ZAP/harness đã được kiểm định | Add-on installed ≠ supported |
| **Findings and triage** | TP/FP/needs review theo bằng chứng | Không trộn với scan failure |
| **Leakage of secrets in reports** | Kiểm tra redaction/tracing | Report chứa token là rủi ro riêng |

### 13.3. Một quality gate minh họa

~~~yaml
# Cấu hình ý tưởng, không phải cú pháp thực thi của ZAP/Buf.
grpc_security_quality_gate:
  target: "authorized-staging"
  require_versioned_descriptor: true
  require_schema_lint_and_breaking_review: true
  require_valid_unary_baseline: true
  require_grpc_status_not_http_status_only: true
  require_authorization_negative_tests_for_private_methods: true
  require_streaming_test_harness_for_stream_methods: true
  require_tool_capability_evidence: true
  fail_on_critical_rpc_coverage_gaps: true
  forbid_out_of_scope_methods: true
  redact_authorization_metadata_and_payload: true
  require_security_owner_for_exceptions: true
~~~

Các flag chỉ **diễn đạt chính sách dự kiến**; chúng không được tự công nhận là tham số của công cụ. Gate thực phải dựa vào output có nguồn gốc rõ, đồng nhất commit, schema version và môi trường.

### 13.4. Phân loại trạng thái thực thi và rủi ro riêng

| Scan quality | Ý nghĩa | Security result vẫn cần làm |
| --- | --- | --- |
| **GRPC_EVALUATED** | Ca được thực hiện với đúng transport/schema/auth/fixture | Triage finding hoặc xác nhận không thấy finding trong scope |
| **SCHEMA_MISSING** | Không có descriptor/proto cần thiết | Xin artifact, không đếm ca |
| **TOOL_UNSUPPORTED** | Tool không hỗ trợ một RPC type/metadata/trailer | Chọn harness khác |
| **AUTH_SETUP_FAILED** | Credential/identity test không hợp lệ | Khắc phục setup |
| **TRANSPORT_FAILED** | TLS/mTLS/HTTP2/proxy không đi được | Sửa hạ tầng/cấu hình |
| **RATE_LIMITED** | Quota/tải ngăn test | Dừng theo ROE, không retry vô hạn |
| **NOT_EXECUTED** | Method hoặc hành động ngoài phạm vi | Báo lý do và rủi ro chưa đánh giá |
| **NEEDS_INVESTIGATION** | Có dữ liệu nhưng chưa xác định nguồn lỗi | Owner xác minh trước khi kết luận |

Một job `GRPC_EVALUATED` **có thể có finding nghiêm trọng**. Ngược lại, `TOOL_UNSUPPORTED` không có nghĩa ứng dụng an toàn hoặc ứng dụng có lỗi; nó nói về công cụ.

### 13.5. Báo cáo có thể truy vết

Một record nên có:

~~~yaml
# Ví dụ cấu trúc artifact CI đã redacted.
grpc_scan_run:
  run_id: "grpc-test-run-008"
  commit: "abc1234"
  schema_digest: "approved-descriptor-hash-reference"
  environment: "authorized-staging"
  grpc_client: "approved-generated-stub-version"
  zap_grpc_addon: "installed-alpha-capability-checked"
  tested_method: "training.invoice.v1.InvoiceService/GetInvoice"
  rpc_type: "unary"
  test_principal: "fixture-user-A"
  baseline: "PASS"
  authorization_negative_case: "PASS"
  transport_status: "HTTP/2 observed"
  grpc_status_evaluated: true
  findings: 0
  limited_conclusion: "no finding in evaluated cases only"
  unexplored:
    - "ExchangeEvents bidi stream"
  secrets_in_report: false
  owner: "invoice-service + AppSec"
~~~

Không đưa raw certificate, private key, bearer token hoặc protobuf body chứa dữ liệu khách hàng vào artifact. `findings: 0` **không phải** lời hứa “API không có lỗ hổng”.

## 14. Tình huống và bài tập thực hành

### Tình huống A — HTTP 200 nhưng RPC bị từ chối

ZAP nhìn thấy HTTP 200 từ một gRPC service, nên đánh dấu request thành công. gRPC trailers lại chứa `grpc-status: 7` và không có dữ liệu invoice.

**Câu hỏi:** có đủ bằng chứng nói BOLA đã khai thác thành công không?

**Gợi ý:** không. `7` là `PERMISSION_DENIED`; cần đọc gRPC status/trailers và đối chiếu role, policy. Dù vậy cũng không kết luận toàn hệ thống chống BOLA chỉ từ một test.

### Tình huống B — ZAP có add-on gRPC nhưng không phân tích bidi

Add-on gRPC của ZAP giải mã một unary request nhưng không theo được các message mới trong `ExchangeEvents`. Report vẫn ghi 100% method coverage.

**Câu hỏi:** metric này sai ở đâu?

**Gợi ý:** **method xuất hiện khác với test case được đánh giá**. Cần ghi `PARTIAL_TOOL_COVERAGE` cho bidi, dùng native stub và bổ sung assertions per-message/stream termination.

### Tình huống C — Reflection bị tắt

Lệnh `grpcurl ... list` trả lỗi reflection không hỗ trợ. Một thành viên đề xuất đổi nhiều host/cổng để tìm server có reflection.

**Câu hỏi:** hướng xử lý phù hợp?

**Gợi ý:** không dò ngoài phạm vi. Yêu cầu `.proto` hoặc protoset đúng build từ owner rồi gọi endpoint/method được phép; lỗi reflection không chứng minh API không tồn tại.

### Tình huống D — Token hợp lệ nhưng object không thuộc quyền

Client B dùng credential test hợp lệ gọi `GetInvoice(INV-A101)`; service trả toàn bộ dữ liệu A101 dù policy cấm B xem.

**Câu hỏi:** cơ chế nào có thể thiếu?

**Gợi ý:** **BOLA/object-level authorization**. Interceptor có thể đã xác thực B nhưng handler/query thiếu kiểm tra invoice theo principal/tenant. Dừng mở rộng, ghi bằng chứng redacted, sửa server guard và thêm regression.

### Tình huống E — Header tenant không đáng tin

Gateway cho phép truyền metadata `tenant-id`; backend trực tiếp dùng giá trị này để query mà không kiểm tra tenant membership của principal.

**Câu hỏi:** có thể coi tenant-id là bằng chứng quyền không?

**Gợi ý:** không. Cần ràng buộc tenant với authenticated identity và trust boundary gateway–backend. Code/config review trong scope thường đủ để thấy sai sót mà không gửi request ngoài quyền.

### Tình huống F — Protobuf nhận string đúng kiểu nhưng sai nghiệp vụ

`invoice_id` là `string` và parser chấp nhận giá trị trống. Service xử lý chuỗi trống làm lookup không kiểm soát.

**Câu hỏi:** vì sao Protobuf không giải quyết được lỗi?

**Gợi ý:** Protobuf kiểm soát **wire type/schema**, không áp business constraint. Cần validation bắt buộc, độ dài/format và quyền trên object; kiểm tra khả năng phân biệt field vắng/default.

### Tình huống G — Timeout nhưng side effect đã xảy ra

Một RPC tạo phiếu tạm trả `DEADLINE_EXCEEDED`, nhưng fixture đã có bản ghi được tạo. Test harness tự retry nhiều lần và sinh các bản ghi trùng.

**Câu hỏi:** nên sửa đâu?

**Gợi ý:** timeout không đồng nghĩa rollback. Phải có contract idempotency, retry có giới hạn và kiểm tra state; test chạy với dữ liệu giả, hoàn nguyên ngay.

### Tình huống H — Stream vẫn gửi dữ liệu sau revoke

Một user test được cấp subscription xem dữ liệu fixture. Quyền bị thu hồi, nhưng stream còn gửi events trong một khoảng ngắn.

**Câu hỏi:** có thể kết luận lỗ hổng ngay không?

**Gợi ý:** đối chiếu policy **reauthorization/propagation delay**. Nếu yêu cầu revoke tức thì mà server tiếp tục phát data trái quyền, đó là vấn đề. Nếu policy có TTL đã được đánh giá và chấp nhận, kết luận khác. Không thử trên user thật.

### Tình huống I — gRPC-Web được quét đầy đủ nhưng native không

Ứng dụng browser gọi `/invoice.InvoiceService/GetInvoice` qua gRPC-Web proxy. ZAP kiểm tra đường browser, nhưng microservice khác có thể gọi cùng service trực tiếp bằng native client.

**Câu hỏi:** đã bao phủ authz backend chưa?

**Gợi ý:** chưa đủ. Phải xem native path, server interceptor và workload identity. Proxy/gRPC-Web coverage không tự chứng minh backend path có chính sách giống hệt.

### Tình huống J — Error trailers tiết lộ dữ liệu

RPC bị `PERMISSION_DENIED` nhưng binary error details hoặc `grpc-message` lại có internal identifier và chuỗi cấu hình nhạy cảm.

**Câu hỏi:** đây có phải vấn đề dù response code là denial?

**Gợi ý:** có thể là **information disclosure**. Cần review nội dung, nguồn và mức nhạy cảm, ghi bằng chứng đã redacted; không xóa finding chỉ vì service từ chối thao tác.

### Tình huống K — Scanner tạo 0 findings do TLS lỗi

Job ZAP không kết nối được vì service yêu cầu mTLS. Pipeline vẫn chạy tới cuối với 0 alerts.

**Câu hỏi:** quality gate nên báo gì?

**Gợi ý:** **TRANSPORT_FAILED / DAST_INCOMPLETE**, không phải “API an toàn”. Cấu hình đúng CA/client cert test được owner cấp hoặc dùng integration harness khác, không tắt TLS.

### Tình huống L — CI gộp unary và streaming thành một tỷ lệ

Một pipeline ghi 4/4 service methods đã gọi, nhưng method streaming chỉ mở kết nối rồi hủy ngay, không nhận/gửi messages thử.

**Câu hỏi:** metric nào có ích hơn?

**Gợi ý:** tách **method reachable**, **valid baseline**, **security-case execution** và **stream type/phase coverage**. Method đã được “gọi” chưa chắc đã đánh giá authz per-message và final status.

## 15. Checklist đánh giá hỗ trợ gRPC

### Hiểu đúng giao thức và scope

- [ ] Có ROE và inventory host/service/method được phép kiểm thử.
- [ ] Biết đường native gRPC, gRPC-Web, transcoding và proxy/mesh nếu có.
- [ ] Có `.proto`/protoset đúng phiên bản; reflection chỉ dùng khi được phép.
- [ ] Phân biệt unary, server-stream, client-stream và bidirectional.
- [ ] Biết authentication metadata, TLS/mTLS, workload identity, principal và tenant policy.
- [ ] Không xem Protobuf nhị phân hoặc ID khó đoán là cơ chế authorization.

### Kiểm tra công cụ

- [ ] Đã xem phiên bản/trạng thái **ZAP gRPC Support add-on**, không mặc nhiên cho là đầy đủ.
- [ ] Test được HTTP/2/Protobuf decode/encode trên fixture.
- [ ] Công cụ đọc đúng gRPC status/trailers, kể cả HTTP 200 + gRPC lỗi.
- [ ] Có baseline bằng grpcurl hoặc generated stub đã được chứng minh.
- [ ] Đã phân loại khả năng streaming theo từng kiểu và message lifecycle.
- [ ] Nếu thiếu descriptor, không tự dò ngoài scope mà xin schema được duyệt.
- [ ] Không làm rò token/cert/private key vào proxy history và artifact.

### Kiểm thử bảo mật theo method

- [ ] Authentication/authorization thực thi phía server, không chỉ ở GUI/gateway.
- [ ] BOLA kiểm tra theo principal, tenant, object và operation với fixture A/B.
- [ ] Method-level access và property-level/FieldMask được kiểm chứng.
- [ ] Input validation bao phủ strings, bytes, repeated/map, enums, presence và nested messages.
- [ ] Stream có quyền theo subscription/message, quotas, deadline/cancel và cleanup theo policy.
- [ ] Retry trên thao tác có side effect chỉ khi có contract/idempotency thích hợp.
- [ ] Server errors/trailers không rò stack trace, token, PII hoặc thông tin nội bộ.
- [ ] Không dùng stress/DoS hoặc các thao tác nguy hiểm để “kiểm tra cho đủ” khi chưa được phép.

### Báo cáo và CI/CD

- [ ] Có kiểm tra schema lint/breaking và generated stub theo commit.
- [ ] Có Semgrep/CodeQL review đúng module và gRPC entry points.
- [ ] Có positive/negative integration tests cho auth, object access và validation.
- [ ] DAST được đối chiếu với baseline, schema và server trace.
- [ ] Ghi riêng FP/FN và **TOOL_UNSUPPORTED / SCHEMA_MISSING / INFRA_FAILED**.
- [ ] Coverage tính theo planned testcase, RPC type và trust boundary.
- [ ] Quality gate không chuyển “0 findings khi chưa test” thành “pass security”.
- [ ] Có owner, quyết định ngoại lệ, redacted evidence và cleanup fixture/stream.

## 16. Nguồn tham khảo kỹ thuật

Các tài liệu sau là nguồn công khai để kiểm tra khái niệm; **luôn đối chiếu phiên bản công cụ và cấu hình thực tế** trước khi sử dụng:

1. [gRPC — Core concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): bốn kiểu RPC, metadata, lifecycle.
2. [gRPC — Metadata](https://grpc.io/docs/guides/metadata/): headers, trailers và metadata.
3. [gRPC — Status codes](https://grpc.io/docs/guides/status-codes/): ý nghĩa gRPC status.
4. [gRPC — Server reflection](https://grpc.io/docs/guides/reflection/): khám phá schema và điều kiện bật reflection.
5. [ZAP — gRPC Support](https://www.zaproxy.org/docs/desktop/addons/grpc-support/): add-on và giới hạn được ZAP công bố.
6. [ZAP — Add-on Marketplace](https://www.zaproxy.org/addons/): phiên bản, mức alpha/beta/release tại thời điểm tra cứu.
7. [grpcurl — README](https://github.com/fullstorydev/grpcurl): CLI gRPC, reflection, proto/protoset, TLS và streaming.
8. [grpcui — README](https://github.com/fullstorydev/grpcui): giao diện tương tác gRPC.

## Ghi nhớ

**Đánh giá gRPC không thể chỉ thay URL REST bằng một path RPC rồi tin vào số alerts của DAST.** Cần hiểu **HTTP/2, Protobuf, metadata, trailers và bốn kiểu RPC**, đặc biệt việc HTTP 200 vẫn có thể mang một gRPC status lỗi. ZAP **có gRPC Support add-on**, nhưng mức **alpha** và những giới hạn về semantics buộc ta phải **thử năng lực thật trên fixture** trước khi dùng làm bằng chứng. Khi cần kiểm tra schema, unary, mTLS hoặc streaming, hãy chọn **grpcurl, grpcui hoặc generated client stub/integration harness** phù hợp với quyền và contract; dùng SAST **Semgrep/CodeQL** để bổ sung góc nhìn source–sink, policy và cấu hình. Trong CI/CD, phải báo cáo riêng **finding**, **chất lượng thực thi** và **coverage theo service/method/RPC type**; bất cứ method nào chưa thể kiểm tra hợp lệ đều là **khoảng trống cần công bố**, không phải xác nhận an toàn.
