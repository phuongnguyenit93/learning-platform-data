# Chọn điểm quan sát đủ để phân biệt lỗi transport với lỗi nghiệp vụ

> **Chương:** Giao thức dịch vụ  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài thực hành với JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và dữ liệu cô lập để xây dựng integration test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại tín hiệu theo **transport**, **protocol**, **codec/schema**, **quyết định nghiệp vụ** và **side effect đã commit**, thay vì gom tất cả trường hợp thất bại vào một exception.
2. Xác định **điểm quan sát tối thiểu nhưng đủ** để phân biệt lỗi khi thiết lập kết nối, HTTP/gRPC error status, thông điệp sai hợp đồng và một quyết định từ chối nghiệp vụ hợp lệ.
3. Viết assertion cho cả **input được gửi**, **output/tín hiệu nhận**, **business outcome** và **trạng thái bền vững** khi tình huống đòi hỏi.
4. Dùng JUnit, Spring TestContext, WebClient/MockWebServer và PostgreSQL Testcontainers để kiểm chứng luồng API → dependency bên ngoài → service → database/outbox.
5. Hiểu mối quan hệ giữa broker ack, consumer xử lý message, idempotency, transaction và DLQ trong kiểm thử tích hợp messaging.
6. Thiết kế fault injection, timeout, retry, correlation ID và diagnostics sao cho một test FAIL chỉ ra **lớp bị lỗi** mà không tạo kết luận sai về hệ thống.

## 2. Vấn đề: cùng là HTTP lỗi nhưng nguyên nhân và hậu quả khác nhau

Giả sử ứng dụng nhận yêu cầu tạo đơn hàng, trước khi ghi vào PostgreSQL phải kiểm tra khả năng đáp ứng qua một dịch vụ `Fulfillment Provider`:

~~~http
GET /eligibility/BOOK-73?quantity=2
X-Correlation-Id: it-req-73
Accept: application/json
~~~

Provider có thể trả một **quyết định nghiệp vụ hợp lệ**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-73","eligible":false,"reason":"OUT_OF_STOCK"}
~~~

Hoặc một **response HTTP báo dịch vụ tạm không sẵn sàng**:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{"title":"Service unavailable","status":503}
~~~

Hoặc kết nối TCP không thiết lập được, response bị cắt giữa body, hay JSON sai cấu trúc. Với một endpoint tạo đơn, tất cả những tình huống đó đều có thể dẫn đến **không tạo đơn**, nhưng **không cùng một nguyên nhân**:

- `eligible=false`: Provider hoạt động, hiểu yêu cầu và đưa ra **quyết định nghiệp vụ từ chối**.
- `HTTP 503`: Client đã nhận một response HTTP hợp lệ thông báo dependency không sẵn sàng; đây là **tín hiệu lỗi ở tầng HTTP/protocol hoặc hệ thống phụ thuộc**, không phải TCP connect timeout.
- TCP connect timeout/refused: Không có HTTP status để đọc; client chưa hoàn tất trao đổi HTTP với endpoint đó.
- `HTTP 200` nhưng JSON hỏng/thiếu field: HTTP có thể hoạt động, nhưng **message không đáp ứng hợp đồng**.
- `HTTP 200` body hợp lệ, sau đó ghi DB lỗi: Dependency đã được gọi thành công; **lỗi ở persistence/transaction** của ứng dụng.

Nếu test chỉ assert `POST /orders trả 4xx/5xx`, nó không phân biệt được năm trường hợp này. Nếu service chuyển tất cả thành `"OUT_OF_STOCK"`, test có thể PASS về mặt status nhưng hệ thống đang **nói sai sự thật nghiệp vụ**.

~~~mermaid
flowchart TD
    U[Client gọi Order API] --> A[Order Controller]
    A --> G[Fulfillment Gateway]
    G --> N[DNS / TCP / TLS / HTTP]
    N --> P[Fulfillment Provider]
    P -->|eligible=true| W[OrderWriter @Transactional]
    W --> DB[(PostgreSQL orders + outbox)]
    P -->|eligible=false| B[Business rejection]
    N -->|Kết nối hoặc protocol lỗi| T[Dependency failure]
    P -->|Payload sai| C[Contract violation]
    B --> R1[HTTP 422 theo hợp đồng]
    T --> R2[HTTP 503 theo hợp đồng]
    C --> R3[HTTP 502 theo hợp đồng]
~~~

Các mã HTTP `422/503/502` trong sơ đồ là **hợp đồng minh họa của ứng dụng**, không phải quy tắc tự động của Spring hay bắt buộc cho mọi sản phẩm. Phần quan trọng là mỗi kết quả có ý nghĩa khác nhau và được kiểm tra ở ranh giới phù hợp.

## 3. Mô hình nhiều lớp của một lần gọi dịch vụ

Một lời gọi không chỉ là `client.call()` và `response`. Nó đi qua những lớp có thể lỗi độc lập:

~~~mermaid
flowchart LR
    REQ[Request đã dựng] --> POOL[Pool acquisition]
    POOL --> DNS[DNS]
    DNS --> TCP[TCP connect]
    TCP --> TLS[TLS nếu HTTPS]
    TLS --> HTTP[HTTP status + framing]
    HTTP --> CODEC[Deserialize + schema]
    CODEC --> RULE[Business decision]
    RULE --> TX[Local transaction]
    TX --> SIDE[DB / outbox / broker effect]
~~~

| Lớp | Tín hiệu quan sát | Ví dụ lỗi | Điều **không** được suy ra |
|---|---|---|---|
| **Pool / resolution** | Acquire latency, DNS result | Pool cạn, DNS failure | Chưa chứng minh TCP connect đã được thử |
| **Transport** | TCP/TLS/connect/read event | Connect refused, TLS error, socket reset | Không có HTTP status tương ứng nếu chưa nhận response |
| **Protocol** | HTTP status/headers, gRPC status/metadata | HTTP 503, gRPC UNAVAILABLE | Không mặc nhiên là lỗi kết nối TCP |
| **Framing / codec** | Body completion, JSON/Protobuf decode | Truncated body, JSON sai, gRPC framing lỗi | Không có object nghiệp vụ hợp lệ dù header có thể là 200 |
| **Contract / semantic** | Field bắt buộc, enum, version, unit | Thiếu currency, unknown decision | Parser thành công không chứng minh dữ liệu có nghĩa đúng |
| **Business** | `eligible=false`, reason/decision | Hết hàng, hạn mức vượt ngưỡng | Không phải dependency outage |
| **Persistence** | Commit/rollback/SQLSTATE | Unique violation, FK error | Remote transport có thể hoàn toàn khỏe |
| **Messaging** | Broker ack, consumer result, DLQ | Message deserialize fail, handler reject | Broker nhận chưa chứng minh consumer đã commit |

### 3.1. Một kết quả cần được mô tả bằng hai trục

Đừng phân loại chỉ bằng `success/failure`. Hãy trả lời độc lập:

1. **Giao tiếp có hoàn chỉnh không?** Connection, protocol response, body framing, decode.
2. **Nghiệp vụ quyết định gì?** Chấp nhận, từ chối có chủ đích, chưa xác định do thiếu tín hiệu, hoặc sai hợp đồng.

| Giao tiếp | Quyết định | Nhãn nên dùng | Ví dụ |
|---|---|---|---|
| Hoàn chỉnh và payload hợp lệ | Chấp nhận | `APPROVED` | `eligible=true` |
| Hoàn chỉnh và payload hợp lệ | Từ chối | `BUSINESS_REJECTED` | `eligible=false, OUT_OF_STOCK` |
| Hoàn chỉnh HTTP nhưng 503 | **Chưa có** quyết định nghiệp vụ hợp lệ | `DEPENDENCY_UNAVAILABLE` | HTTP 503 |
| Không có response hoàn chỉnh | **Chưa biết** quyết định provider | `TRANSPORT_UNCERTAIN` | Timeout, reset |
| HTTP 200 nhưng payload sai | **Không xác định** vì sai contract | `UPSTREAM_BAD_RESPONSE` | JSON thiếu field |
| Provider đã chấp nhận | Ghi DB bị lỗi | `PERSISTENCE_FAILED` | SQL constraint / commit fail |

Điều quan trọng: `eligible=false` không được chuyển thành `DEPENDENCY_UNAVAILABLE`; còn một TCP timeout **không được chuyển thành** `OUT_OF_STOCK` khi không có bằng chứng provider đã đưa ra quyết định ấy.

### 3.2. “Đủ điểm quan sát” nghĩa là gì?

Một tập điểm quan sát là **đủ đối với một yêu cầu kiểm thử** khi nó:

- Phân biệt được các tình huống test dự kiến có kết quả nghiệp vụ khác nhau.
- Kiểm tra được boundary **thực** có liên quan, không chỉ một mock nội bộ.
- Đủ bằng chứng để biết side effect thuộc quyền ứng dụng đã commit hay chưa.
- Không thêm hạ tầng không cần thiết: test HTTP client không bắt buộc khởi động Kafka; test consumer mới cần broker.

Không có bộ điểm quan sát cố định cho mọi hệ thống. Một HTTP client test có thể chỉ cần recorded request + signal/status + parsed contract. Một API–DB test cần thêm SQL probe **sau transaction boundary**. Một messaging integration test cần thêm consumer/downstream state.

## 4. Chọn oracle theo từng phát biểu mà test muốn chứng minh

| Kết luận muốn đưa ra | Điểm quan sát tối thiểu | Bằng chứng **chưa đủ** |
|---|---|---|
| Client đã gửi đúng outbound HTTP request | HTTP stub server ghi nhận method, path, header và body | Mockito `verify(webClient.get())` nếu không đi qua socket |
| Provider từ chối có chủ đích | Response hoàn chỉnh + schema hợp lệ + reason nghiệp vụ + mapping API | HTTP `4xx` chung không có contract |
| Provider hiện không sẵn sàng | HTTP `503` hoàn chỉnh hoặc sự cố transport được xác thực theo phase | Chỉ có `Exception.class` không đọc status/cause |
| TCP connect timeout | New connection + fault ở TCP SYN + nguyên nhân connect timeout | Mock server trả HTTP 504 |
| JSON bị cắt phải bị từ chối | HTTP socket fault + publisher terminal error + không phát domain value | Nhận header `200 OK` |
| API không tạo order khi provider không đủ điều kiện | API response + SQL query theo requestKey sau call | Mock writer không được gọi nhưng DB có thể đã ghi ngoài đường khác |
| API tạo order sau khi provider chấp nhận | API response + orders/outbox committed + đúng requestKey | Có Java object `OrderReceipt` trong memory |
| Kafka consumer xử lý sự kiện | Broker delivery + consumer correlation + downstream committed state | Producer `send()` thành công |
| Retry không tạo side effect trùng | Idempotency key ổn định + đếm kết quả remote đã commit | Đếm số HTTP attempts |

### 4.1. Một điểm quan sát sai có thể khiến test PASS giả

~~~java
// Assertion yếu: 503 có thể đến từ nhiều nguồn khác nhau.
assertThat(response.statusCode()).isEqualTo(503);
~~~

Nếu mục tiêu là **phân biệt business rejection với transport failure**, cần kiểm tra cả:

- Stub nhận request nào và trả kịch bản nào.
- Gateway phát **business result** hay **error signal**.
- Controller ánh xạ đúng mã phản hồi/hợp đồng lỗi.
- Order/outbox không bị ghi trong cả hai trường hợp, nhưng **reason khác nhau**.

Việc cả hai tình huống đều có `order count = 0` không chứng minh service đã phân loại đúng.

### 4.2. Không lấy exception message làm giao thức

Chuỗi như `"Connection timed out"` hoặc `"upstream failed"` có thể thay đổi theo OS, driver, codec, ngôn ngữ hoặc wrapper. Assertion tốt hơn nên dựa vào:

- HTTP/gRPC status có cấu trúc.
- Domain exception/typed failure **có ý nghĩa công bố**.
- Root cause type hoặc phase khi bài test thật sự kiểm chứng transport.
- SQLSTATE/constraint khi kiểm chứng database.
- Correlation ID và loại event/consumer outcome khi kiểm chứng messaging.

Log message hỗ trợ chẩn đoán nhưng **không nên là oracle duy nhất** của hành vi nghiệp vụ.

## 5. Timeline HTTP: mốc nào đã quan sát được?

~~~mermaid
sequenceDiagram
    participant A as Application
    participant N as HTTP client/network
    participant P as Provider
    A->>N: Build & subscribe request
    N->>P: TCP/TLS connect và gửi HTTP request
    P-->>N: Status + headers
    P-->>N: Body chunks
    N-->>A: Decode hoàn tất và validate contract
    A-->>A: Phát business outcome hoặc lỗi
~~~

Các mốc riêng:

1. **Publisher được xây:** với WebClient reactive, điều này chưa chứng minh request đã được gửi.
2. **Server nhận request:** stub có `RecordedRequest`; chứng minh server nhìn thấy request, không chứng minh handler đã commit nghiệp vụ.
3. **Client nhận headers/status:** có HTTP response ở tầng protocol; body có thể chưa hoàn tất.
4. **Body đọc đủ theo framing:** có thể vẫn chưa giải mã được JSON/Protobuf.
5. **Schema được kiểm tra:** body có object hợp lệ, nhưng có thể chứa quyết định nghiệp vụ từ chối.
6. **Service transaction đã hoàn tất:** mới có thể kết luận dữ liệu local commit/rollback sau khi query độc lập.
7. **Broker/consumer hoàn tất:** một boundary mới, không được suy từ HTTP `200/201`.

### 5.1. HTTP status là một tín hiệu protocol, không phải TCP error

~~~text
HTTP 503 Service Unavailable
HTTP 429 Too Many Requests
HTTP 504 Gateway Timeout
~~~

Đều là **HTTP response** nếu client nhận được status line/headers hợp lệ. `504 Gateway Timeout` từ reverse proxy khác với Netty TCP connect timeout hoặc client read timeout. Một stub trả `HTTP 504` **không** kiểm chứng đường connect timeout.

### 5.2. Status `200` không đủ cho quyết định nghiệp vụ

~~~json
{"sku":"BOOK-73","eligible":false,"reason":"OUT_OF_STOCK"}
~~~

HTTP `200` có thể là **một lần trao đổi thành công** chứa **kết quả nghiệp vụ không được chấp nhận**. Không viết `if (status == 200) saveOrder()` mà bỏ qua `eligible` và reason. Với API khác, business rejection có thể là HTTP `409/422` và structured error body; phân loại phải theo **hợp đồng provider**, không theo quy tắc ngầm “4xx là lỗi transport”.

### 5.3. Response hoàn chỉnh khác response đã có header

Giả sử server gửi:

~~~text
HTTP/1.1 200 OK
Content-Length: 100
...
{"sku":"BOOK-73","eligible":false
[đóng socket trước khi đủ 100 byte]
~~~

Đây là **body/framing failure** khi Content-Length không khớp dữ liệu thực. Không được suy reason nghiệp vụ từ fragment chưa hoàn tất. Nếu HTTP/1.1 response kết thúc bằng connection close *theo đúng framing được phép*, close có thể hợp lệ; một test partial response phải kiểm soát **Content-Length/chunked framing** hoặc body decoder, không chỉ thấy socket close là kết luận.

### 5.4. Một request POST có thể đã được server xử lý khi response mất

Nếu gọi `POST /payments`:

~~~text
Client gửi POST hoàn chỉnh.
Provider commit charge.
Response trả về bị mất do reset/timeout.
~~~

Client không có business outcome chắc chắn dù provider đã commit. **Thiếu response không đồng nghĩa provider từ chối** và cũng **không đồng nghĩa chưa có side effect**. Chỉ retry với contract idempotency/reconciliation, như phần sau.

## 6. Phân biệt các loại lỗi HTTP theo pha

| Test setup | Điểm lỗi | Bằng chứng quan sát cần có | Không được gọi nhầm |
|---|---|---|---|
| DNS không resolve | Name resolution | Resolver/root cause phù hợp, không có HTTP status | Business rejection |
| Localhost port không có listener | TCP connection refused | Connection refused xảy ra nhanh | TCP connect timeout |
| SYN bị DROP có kiểm soát | TCP connection timeout | New connection và connect deadline thực sự hết | HTTP 504 |
| TLS certificate không hợp lệ | TLS handshake/validation | SSL exception, không có HTTP response | API trả 403 |
| Server nhận request nhưng không trả headers | Response wait/read timeout | Server thấy request, client không thấy HTTP status | TCP connect timeout |
| Server gửi HTTP 503 | HTTP protocol/error status | Có status 503 và body/headers nếu có | Socket timeout |
| Server gửi 200 rồi ngắt body | HTTP framing/transport | Terminal error từ body decoder, không phát domain value | Business rejected |
| HTTP 200 + JSON hỏng | Codec | JSON deserialization error | TCP failure |
| HTTP 200 + `eligible=null` | Contract | Parse được nhưng validate fail | Out of stock |
| HTTP 200 + `eligible=false` hợp lệ | Business decision | Có DTO đầy đủ và reason hợp lệ | Dependency outage |
| HTTP 200 + `eligible=true` rồi DB fail | Persistence | SQL/transaction error, dữ liệu rollback theo contract | Provider unavailable |

Để phân biệt **connection refused** với **connect timeout**, không thể chỉ mở một cổng localhost trống rồi mong hết `CONNECT_TIMEOUT_MILLIS`: hệ điều hành thường trả RST ngay. Test connect timeout đúng nghĩa cần controlled network fault ở TCP connect phase, ví dụ DROP SYN trên network namespace riêng. Nếu hạ tầng CI không hỗ trợ fault injection ổn định, hãy tách kiểm tra timeout option và bài test transport khác; không tạo một test flaky dùng địa chỉ public bất định.

### 6.1. Read timeout khác total deadline

HTTP client có thể:

- Chờ pool acquire.
- Resolve DNS.
- Kết nối TCP/TLS.
- Đợi status/headers.
- Đọc body theo nhiều chunk.
- Deserialize body.

`CONNECT_TIMEOUT_MILLIS` bảo vệ **TCP connect**, không phải toàn bộ các bước trên. Reactor Netty `HttpClient.responseTimeout` bảo vệ timeout đọc response theo semantics của phiên bản sử dụng, không tự thay thế deadline tuyệt đối cho cả transaction. Với một response được gửi từng byte đều đặn, read-idle timeout có thể không hết dù toàn bộ body mất rất lâu. Một deadline bao toàn operation ở đúng vị trí (ví dụ Reactor `timeout` hoặc request deadline từ caller) vẫn cần thiết.

### 6.2. HTTP streaming cần điểm kết thúc rõ

Nếu WebClient trả `Flux<DataBuffer>`, việc nhận chunk đầu chưa phải response hoàn chỉnh. Với JSON object hữu hạn, nên dùng decoder tiêu thụ đủ body và kiểm tra completion. Với SSE/long-lived stream, không có “body hoàn chỉnh” theo nghĩa request thường; test phải nêu **cửa sổ quan sát**, số event, tiêu chí cancel và trạng thái consumer. Không viết `take(1)` rồi tuyên bố tất cả event đã được xử lý.

### 6.3. HTTP application error đôi khi được trả bằng 200

Một số legacy API dùng:

~~~json
{"status":"FAILED","errorCode":"LIMIT_EXCEEDED"}
~~~

với HTTP `200`. Dù không phải thiết kế API lý tưởng trong mọi hệ thống, test phải đánh giá **contract đang được công bố**. Lưu ý lỗi business phải có typed code, không chỉ suy từ một free-form string như `"not allowed"`.

## 7. gRPC: transport/status và business result cũng là hai tầng

Với gRPC, phép kiểm nên nhìn:

1. Kết nối HTTP/2/TLS và việc mở stream đến server.
2. gRPC status, trailers, metadata và deadline.
3. Protobuf message đã decode và presence/schema.
4. Business result field/oneof theo hợp đồng.
5. Side effect local/downstream nếu request có ghi.

### 7.1. Một quyết định từ chối có thể là message thành công ở gRPC

Protobuf minh họa:

~~~proto
syntax = "proto3";

service Eligibility {
  rpc Check(CheckRequest) returns (CheckReply);
}

message CheckRequest {
  string sku = 1;
  int32 quantity = 2;
}

message CheckReply {
  bool eligible = 1;
  string reason = 2;
}
~~~

Nếu server trả `gRPC Status.OK` với `eligible=false, reason="OUT_OF_STOCK"`, đó là **một nghiệp vụ từ chối được truyền thành công**, không phải UNAVAILABLE. Một API khác có thể dùng `FAILED_PRECONDITION` cho từ chối nghiệp vụ; cách nào đúng phải theo contract của service. Protobuf scalar bool mặc định `false` khi field vắng mặt trong proto3 thông thường, nên consumer **cần validation/presence policy** nếu khác biệt “không gửi eligible” và “eligible=false” mang ý nghĩa; chỉ assert bool false là chưa đủ.

### 7.2. Một số gRPC status và cách đặt oracle

| gRPC status | Ý nghĩa ở tầng giao tiếp/API | Điều cần thận trọng |
|---|---|---|
| `OK` | RPC hoàn tất thành công về mặt gRPC | Business reply vẫn có thể từ chối |
| `UNAVAILABLE` | Dịch vụ/đường liên lạc tạm không sẵn sàng | Không tự chắc chắn remote không xử lý request |
| `DEADLINE_EXCEEDED` | Deadline hết | Side effect ở server có thể đã xảy ra |
| `CANCELLED` | Operation bị hủy từ client/server context | Không tự bảo đảm rollback remote |
| `INVALID_ARGUMENT` | Input không hợp lệ theo API contract | Thường là client/validation, không phải TCP failure |
| `FAILED_PRECONDITION` | Điều kiện hiện tại không cho phép operation | Có thể là business rule, tùy hợp đồng |
| `ALREADY_EXISTS` | Resource đã tồn tại | Có thể hợp lệ với idempotency; cần kiểm tra theo contract |
| `INTERNAL`/`UNKNOWN` | Lỗi xử lý hoặc unknown failure | Cần trailers/root cause để phân loại, không suy thành business reject |

gRPC status codes có cách diễn giải chuẩn nhưng **không thay thế** đặc tả nghiệp vụ. Ví dụ `ALREADY_EXISTS` có thể phản ánh một request trùng hợp lệ hoặc conflict thật, tùy cách server định nghĩa idempotency.

### 7.3. Điểm quan sát của test gRPC

~~~java
// Pseudocode Java gRPC, phụ thuộc vào generated stub thực tế.
StatusRuntimeException error =
    assertThrows(StatusRuntimeException.class,
        () -> blockingStub
            .withDeadlineAfter(500, TimeUnit.MILLISECONDS)
            .check(request));

assertThat(error.getStatus().getCode())
    .isEqualTo(Status.Code.UNAVAILABLE);
~~~

Ví dụ trên chỉ phù hợp khi test **thật sự fault-inject UNAVAILABLE**; nếu tạo deadline ngắn trong lúc server cố ý chậm, kết quả có thể là `DEADLINE_EXCEEDED`. Không đặt kỳ vọng UNAVAILABLE cho mọi deadline. Trong một bài test có server thật/in-process gRPC server, hãy kiểm tra cả metadata/trailers hoặc business reply theo contract, rồi ghi rõ **có hay không có transport TCP thật**: gRPC in-process test không xác minh network.

### 7.4. HTTP/2 status 200 không đủ kết luận gRPC thành công

gRPC thường dùng HTTP/2, payload có framing riêng và `grpc-status` trong trailers (hoặc trường hợp trailers-only). Nếu client/chặn mạng chỉ thấy HTTP/2 `:status 200` mà không đọc gRPC status, có thể bỏ lọt lỗi RPC. Oracle đúng cho gRPC phải bao gồm **gRPC terminal status** và business message, không suy `OK` từ HTTP status bên ngoài.

## 8. Messaging: broker ack, consumer decode và business processing

Trong asynchronous messaging, ranh giới truyền dữ liệu phân thành nhiều mốc:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant B as Kafka Broker
    participant CON as Consumer
    participant P as Payment DB
    API->>DB: COMMIT order + outbox
    PUB->>DB: Đọc outbox đã commit
    PUB->>B: Publish event E
    B-->>PUB: Producer acknowledgement
    B->>CON: Deliver message E
    CON->>CON: Deserialize, validate, apply business rule
    CON->>P: COMMIT effect cho E
    CON-->>B: Commit offset / acknowledgement theo policy
~~~

| Quan sát | Kết luận được hỗ trợ | Không chứng minh |
|---|---|---|
| Outbox row đã commit | Event đã sẵn sàng cho publisher theo thiết kế | Broker đã nhận |
| Producer future/callback thành công | Broker đã acknowledge theo `acks`/client config | Consumer đã xử lý |
| Consumer poll nhận message | Broker giao message cho consumer | Payload parse hợp lệ |
| Deserializer tạo DTO | Message có cấu trúc đọc được | Business rule đã chấp nhận |
| Handler trả thành công | Logic handler đến một mốc hoàn tất | DB downstream đã commit, nếu transaction/callback ngoài luồng |
| DB downstream có row đúng theo eventId | Side effect bền vững tương ứng | Đúng một message vật lý đã được giao |
| DLQ nhận message với reason | Message đã được xử lý theo đường lỗi theo policy | Producer/transport chính bị lỗi từ đầu |

### 8.1. Transport/broker failure khác nghiệp vụ từ chối

- Broker connection unavailable, authentication/TLS failure, leader unavailable hoặc publish timeout: lỗi **transport/broker infrastructure**.
- Broker nhận message, consumer deserializer thất bại vì schema sai: lỗi **message contract/codec**.
- Consumer đọc event hợp lệ nhưng thấy `creditLimitExceeded` và không thực hiện payment: **business rejection**.
- Consumer business logic thành công nhưng PostgreSQL commit thất bại: lỗi **persistence/transaction**.
- Event trùng được idempotency guard bỏ qua: không nhất thiết là lỗi; đó có thể là **duplicate delivery được xử lý đúng**.

Đừng suy rằng consumer “từ chối nghiệp vụ” chỉ vì message vào DLQ; DLQ có thể chứa lỗi deserialize, retry vượt ngưỡng, dependency outage hoặc poison message. Test phải kiểm tra **reason code/header/DLQ metadata** cùng downstream state.

### 8.2. Thử nghiệm một nghiệp vụ từ chối hợp lệ

~~~text
Given broker và consumer thật đang chạy
  And event E có eventId độc nhất, schema hợp lệ
  And business state không đủ điều kiện xử lý
When publish E và chờ consumer hoàn tất theo correlation ID
Then event được parse thành công
  And business outcome = REJECTED với reason có cấu trúc
  And không có payment ngoài ý muốn
  And event được ack/retry/DLQ theo chính sách công bố
~~~

Sự kiện `REJECTED` không được nhầm với Kafka timeout. Nếu test chỉ thấy “không có payment sau 100 ms”, đó là **negative assertion chưa có mốc kết thúc**, không đủ chứng minh consumer đã từ chối: có thể consumer đang chậm hoặc chưa nhận message.

### 8.3. Timeout của consumer không đồng nghĩa business thất bại

Khi test hết hạn chờ payment row:

- Có thể producer chưa publish vì outbox bị kẹt.
- Broker có message nhưng consumer chưa poll.
- Consumer poll rồi nhưng bị deserialize error.
- Consumer đang retry dependency.
- Consumer đã commit ở database khác nhưng probe sai key.
- Hoặc business rule thực sự từ chối.

Hãy dùng event ID và trace/correlation để xác định **mốc cuối đã quan sát**, không tự sinh `BUSINESS_REJECTED` từ một timeout của test runner.

## 9. Database/transaction: bằng chứng cuối không phải Java return value

Một coordinator có thể:

~~~text
1. Nhận HTTP reply eligible=true từ provider.
2. Tạo OrderReceipt trong memory.
3. Ghi orders.
4. Ghi outbox.
5. COMMIT transaction.
~~~

Nếu test chỉ nhận `OrderReceipt` ở bước 2, nó chưa chứng minh bước 5. Với Spring `@Transactional` qua proxy, commit có thể ném lỗi sau khi method body return; với WebFlux/R2DBC, subscription và transaction completion còn phụ thuộc Reactor Context.

### 9.1. Oracle trạng thái bền vững

~~~sql
select count(*)
from orders
where request_key = :requestKey;

select count(*)
from outbox_events
where request_key = :requestKey;
~~~

Các query trên phải chạy **sau** boundary quyết định commit/rollback, qua một database connection/transaction quan sát phù hợp. Nếu JUnit test được bọc `@Transactional` và cùng persistence context, kết quả có thể là row **chưa commit** mà test đọc được trước khi rollback cuối method. Vì vậy, khi mục tiêu là chứng minh commit, tránh test-managed transaction bao toàn scenario nếu nó làm thay đổi chính hành vi cần kiểm tra.

### 9.2. Cùng row count = 0 nhưng nguyên nhân khác nhau

| Kịch bản | API mapping | DB result | Kết luận |
|---|---|---|---|
| Provider trả hợp lệ `eligible=false` | `422 OUT_OF_STOCK` | 0 order/outbox | Từ chối nghiệp vụ đúng |
| TCP/response transport lỗi | `503 DEPENDENCY_UNAVAILABLE` | 0 order/outbox | Không có quyết định provider đáng tin |
| HTTP 503 hoàn chỉnh | `503 DEPENDENCY_UNAVAILABLE` | 0 order/outbox | Upstream trả unavailable qua HTTP |
| HTTP 200 JSON sai | `502 UPSTREAM_BAD_RESPONSE` | 0 order/outbox | Contract không hợp lệ |
| Provider `eligible=true`, writer SQL lỗi | `500/409` theo contract | 0 order/outbox nếu rollback | Lỗi local persistence |
| Provider `eligible=true`, writer commit thành công | `201` | 1 order + 1 outbox | Business success và local durability |

**Không thể phân biệt các kịch bản chỉ bằng row count.** Cần API error code hoặc typed result, HTTP/protocol observation và SQL probe kết hợp.

### 9.3. Remote side effect không thuộc PostgreSQL transaction

Trong kịch bản `POST /payments`, provider có thể commit payment trước khi client timeout. Rollback `orders` tại application không tự rollback payment remote. Để biết trạng thái, cần **provider query theo idempotency key, callback/webhook hoặc reconciliation**. Không có một assertion trong PostgreSQL local nào đủ chứng minh remote payment chưa xảy ra.

## 10. Thiết kế bảng chọn điểm quan sát trước khi viết test

Trước mỗi scenario, điền vào một bảng ngắn:

| Câu hỏi | Ví dụ cần quyết định |
|---|---|
| **Ranh giới nào bị lỗi?** | TCP connect, HTTP status, JSON schema, business decision, DB commit |
| **Điểm fault injection là đâu?** | HTTP stub socket, structured response, SQL constraint |
| **Điểm bắt tín hiệu trực tiếp?** | RecordedRequest, status/body, exception/cause, SQL probe |
| **Điểm kết thúc có thể quan sát?** | Publisher terminal signal, HTTP exchange, transaction commit, consumer ack |
| **Business outcome cần phân biệt?** | OUT_OF_STOCK vs DEPENDENCY_UNAVAILABLE vs BAD_RESPONSE |
| **Có side effect xuyên hệ thống?** | Order/outbox local hoặc payment remote |
| **Làm sao cô lập?** | requestKey, sku, eventId, schema/container riêng |
| **Timeout nào do hệ thống, timeout nào do test?** | HTTP read deadline so với StepVerifier/JUnit timeout |

Nguyên tắc: **điểm quan sát nào không thể bác bỏ một implementation sai thì chưa đủ**. Ví dụ chỉ assert HTTP `503` không bác bỏ được implementation sai luôn trả `503` cho cả `OUT_OF_STOCK`.

## 11. Chuẩn bị integration test HTTP và database thật

Các ví dụ tiếp theo dùng ứng dụng **Spring MVC** gọi một HTTP provider qua `WebClient`, rồi ghi PostgreSQL bằng Spring JDBC. Chúng minh họa **cách thiết kế**, không khẳng định application code/migration đã tồn tại trong một repository cụ thể. Muốn chạy các snippet, phải tạo application Spring Boot, các package scan, migration, bean và dependency tương ứng.

### 11.1. Phạm vi môi trường

- Java 17+, Spring Boot 3.1+ nếu dùng `@ServiceConnection`.
- Spring Boot Web MVC, WebClient/Reactor Netty, Spring JDBC, JUnit Jupiter, AssertJ, Jackson.
- MockWebServer cho provider HTTP stub chạy **socket TCP thật**, không cần Docker cho phần client test.
- PostgreSQL Testcontainers cho trạng thái orders/outbox thật, cần Docker API từ process chạy JUnit.
- Không dùng Kafka trong bài API–DB này; Kafka/consumer có suite riêng.
- Không gắn `@Transactional` lên class/method JUnit khi muốn đọc dữ liệu sau commit của service.

Gradle Groovy DSL minh họa:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Ví dụ MockWebServer dùng API 4.x (`okhttp3.mockwebserver`). Với major version khác, package, constructor hoặc fault API có thể thay đổi. Dependency versions phải theo BOM/dependency management phù hợp của project; không dùng ví dụ để tự trộn các major versions không tương thích.

### 11.2. Schema với key cô lập

~~~sql
create table test_orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null,
    quantity integer not null check (quantity > 0)
);

create table test_outbox (
    id uuid primary key,
    order_id uuid not null references test_orders(id),
    request_key varchar(120) not null,
    event_type varchar(80) not null
);

create index idx_test_outbox_request
    on test_outbox(request_key);
~~~

`request_key` riêng từng test giúp query đúng dữ liệu đang kiểm chứng. Hai bảng đủ cho minh họa atomicity order/outbox; hệ thống production có thể có inventory, customer, FK, outbox payload/version/createdAt và nhiều bảng khác. Những fixture tương ứng phải được setup đúng thay vì bỏ constraint cho test dễ PASS.

### 11.3. PostgreSQL container thuộc Spring TestContext

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgProtocolITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Khi Spring Boot/version và `spring-boot-testcontainers` hỗ trợ connection details, Spring lấy JDBC URL, mapped port và credentials từ PostgreSQL container. Với Spring Boot trước 3.1, `@ServiceConnection` chưa có: dùng `@DynamicPropertySource` với lifecycle Testcontainers thích hợp. Dù cấu hình theo cách nào, cần chạy smoke query qua **DataSource của ứng dụng**, không chỉ xác nhận container đã start.

## 12. HTTP client trả typed result, không suy business từ exception

### 12.1. DTO có khả năng phát hiện trường thiếu

~~~java
import java.util.Set;

record EligibilityReply(
    String sku,
    Boolean eligible,
    String reason
) {}

final class BadProviderContractException extends RuntimeException {
    BadProviderContractException(String message, Throwable cause) {
        super(message, cause);
    }
    BadProviderContractException(String message) {
        super(message);
    }
}

final class ProviderHttpFailure extends RuntimeException {
    private final int status;
    ProviderHttpFailure(int status, Throwable cause) {
        super("Provider returned HTTP " + status, cause);
        this.status = status;
    }
    int status() { return status; }
}

final class ProviderTransportFailure extends RuntimeException {
    ProviderTransportFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

final class OrderBusinessRejected extends RuntimeException {
    private final String code;
    OrderBusinessRejected(String code) {
        super("Business decision rejected: " + code);
        this.code = code;
    }
    String code() { return code; }
}
~~~

`Boolean` thay cho primitive `boolean` cho phép `eligible` thiếu trong JSON trở thành `null` và bị validate từ chối. Nhưng vẫn cần xác minh Jackson configuration của ứng dụng có cho phép coercion/unknown fields không; với các field có presence đặc biệt, cần test riêng trường vắng mặt và explicit null.

### 12.2. Gateway gắn lỗi với đúng tầng

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.concurrent.TimeoutException;

import org.springframework.core.codec.DecodingException;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class FulfillmentGateway {
    private static final Set<String> DENIALS =
        Set.of("OUT_OF_STOCK", "REGION_NOT_SUPPORTED");

    private final WebClient client;

    public FulfillmentGateway(WebClient client) {
        this.client = client;
    }

    public Mono<EligibilityReply> check(
            String sku, int quantity, String correlationId) {
        return client.get()
            .uri(uri -> uri.path("/eligibility/{sku}")
                .queryParam("quantity", quantity)
                .build(sku))
            .header("X-Correlation-Id", correlationId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(EligibilityReply.class)
            .switchIfEmpty(Mono.error(
                new BadProviderContractException("Empty body")))
            .map(reply -> validate(sku, reply))
            // Deadline tổng của outbound operation minh họa.
            .timeout(Duration.ofSeconds(2))
            .onErrorMap(
                WebClientResponseException.class,
                e -> new ProviderHttpFailure(
                    e.getStatusCode().value(), e))
            .onErrorMap(
                WebClientRequestException.class,
                e -> new ProviderTransportFailure(
                    "HTTP transport exchange failed", e))
            .onErrorMap(
                TimeoutException.class,
                e -> new ProviderTransportFailure(
                    "Provider response deadline expired", e))
            .onErrorMap(
                DecodingException.class,
                e -> new BadProviderContractException(
                    "Provider payload cannot be decoded", e));
    }

    private static EligibilityReply validate(
            String expectedSku, EligibilityReply value) {
        if (value == null ||
            !expectedSku.equals(value.sku()) ||
            value.eligible() == null) {
            throw new BadProviderContractException(
                "Missing or mismatched eligibility fields");
        }

        if (!value.eligible() &&
            (value.reason() == null ||
             !DENIALS.contains(value.reason()))) {
            throw new BadProviderContractException(
                "Unrecognized business denial code");
        }
        return value;
    }
}
~~~

**Điểm thiết kế:** chỉ khi `bodyToMono` đọc/decode được phản hồi và `validate` trả về đầy đủ, service mới có **quyết định business**. `eligible=false` không ném exception transport; `HTTP 503` được bọc thành `ProviderHttpFailure`; lỗi TCP/read được bọc thành `ProviderTransportFailure`; lỗi JSON/semantic field thành `BadProviderContractException`.

Đây là **chính sách đơn giản để dạy phân tầng**, không phải classifier tuyệt đối cho mọi client/version. Một số lỗi response bị cắt có thể xuất hiện dưới dạng request/transport exception hoặc codec error tùy framing; cần quan sát underlying cause khi test riêng. `ProviderHttpFailure` giữ status để mapping `404/429/5xx` đúng hợp đồng; không nên tự động biến **mọi** HTTP 4xx của provider thành `503` trong hệ thống thật.

### 12.3. Phân biệt lỗi codec với dữ liệu business bị từ chối

~~~json
{"sku":"BOOK-73","eligible":false,"reason":"OUT_OF_STOCK"}
~~~

Là JSON hợp lệ, schema hợp lệ, business result `DENIED`.

~~~json
{"sku":"BOOK-73","eligible":null,"reason":"OUT_OF_STOCK"}
~~~

Parse có thể thành công nhưng **contract validation** thất bại. Không được coi `null` là `false`.

~~~json
{"sku":"BOOK-73","eligible":false,"reason":"???"}
~~~

Lỗi **unknown business code/contract version** trong mô hình ví dụ, không phải hết hàng. Một hệ thống versioned event/protocol có thể cho phép unknown code theo chính sách riêng; test phải phản ánh contract đó.

### 12.4. Cấu hình WebClient với transport timeouts

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

static WebClient eligibilityClient(String baseUrl) {
    HttpClient http = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofMillis(800));

    return WebClient.builder()
        .baseUrl(baseUrl)
        .clientConnector(new ReactorClientHttpConnector(http))
        .build();
}
~~~

Đặt method mẫu `eligibilityClient` trong một class cấu hình/factory thích hợp. `500 ms` connect, `800 ms` response và `2 s` total timeout ở gateway **là các con số minh họa**, không phải SLA production. Nếu muốn kiểm tra connect timeout thực, client phải mở connection mới và fault injection phải xảy ra ở TCP connect phase; một MockWebServer nhận socket rồi delay body không phải connect timeout.

### 12.5. Reactor publisher cần subscriber

~~~java
Mono<EligibilityReply> result =
    gateway.check("BOOK-73", 2, "it-corr");

// Chưa đủ để khẳng định request đã gửi:
assertThat(result).isNotNull();

// StepVerifier mới subscribe và quan sát terminal signal:
StepVerifier.create(result)
    .assertNext(reply -> {
        assertThat(reply.eligible()).isFalse();
        assertThat(reply.reason()).isEqualTo("OUT_OF_STOCK");
    })
    .verifyComplete();
~~~

Mã kiểm thử cần có JUnit/AssertJ/Reactor Test imports tương ứng. `StepVerifier` thấy business reply nhưng **chưa chứng minh** local order transaction đã diễn ra — đó là oracle của bài API–DB sau.

## 13. MockWebServer: quan sát HTTP request qua socket thật

MockWebServer (API 4.x, `okhttp3.mockwebserver`) cho phép tạo HTTP server socket thực, ghi nhận request và phát response hoặc lỗi theo kịch bản. Nó kiểm chứng giao tiếp HTTP client với một **stub provider**, không tự chứng minh provider production tương thích hay toàn bộ HTTPS/TLS path.

~~~java
import java.io.IOException;

import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class FulfillmentGatewayHttpIT {
    private MockWebServer server;
    private FulfillmentGateway gateway;

    @BeforeEach
    void setup() throws IOException {
        server = new MockWebServer();
        server.start(); // Port động do OS chọn.
        gateway = new FulfillmentGateway(
            eligibilityClient(server.url("/").toString()));
    }

    @AfterEach
    void teardown() throws IOException {
        server.shutdown();
    }

    // Các @Test dùng server, gateway ở phần tiếp theo.
}
~~~

`eligibilityClient` là factory method từ phần 12.4, cần đặt trong class có thể gọi được từ test; với Spring wiring sản xuất, có thể tạo một configuration bean cùng logic. Dùng `@BeforeEach`/`@AfterEach` bảo đảm mỗi test HTTP gateway riêng có response queue sạch; không cần Docker cho lớp test này.

### 13.1. Case A: từ chối nghiệp vụ hợp lệ

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

@Test
void businessRejectedIsValidProtocolReply() throws Exception {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","eligible":false,
             "reason":"OUT_OF_STOCK"}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-business"))
        .assertNext(reply -> {
            assertThat(reply.eligible()).isFalse();
            assertThat(reply.reason()).isEqualTo("OUT_OF_STOCK");
        })
        .verifyComplete();

    RecordedRequest sent =
        server.takeRequest(2, TimeUnit.SECONDS);
    assertThat(sent).isNotNull();
    assertThat(sent.getMethod()).isEqualTo("GET");
    assertThat(sent.getPath())
        .isEqualTo("/eligibility/BOOK-73?quantity=2");
    assertThat(sent.getHeader("X-Correlation-Id"))
        .isEqualTo("it-business");
}
~~~

**Bằng chứng:** stub thực sự nhận GET đúng path/header, trả HTTP `200` body hợp lệ; gateway hoàn tất với typed reply `eligible=false`. Không có HTTP transport exception. Đây là **business rejection**, không phải dependency outage.

### 13.2. Case B: HTTP 503 — có response nhưng chưa có business decision

~~~java
@Test
void provider503IsHttpFailureNotBusinessDenial() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "application/problem+json")
        .setBody("""
            {"title":"Service unavailable","status":503}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-http503"))
        .expectErrorSatisfies(error -> {
            assertThat(error)
                .isInstanceOf(ProviderHttpFailure.class);
            assertThat(((ProviderHttpFailure) error).status())
                .isEqualTo(503);
        })
        .verify(Duration.ofSeconds(4));
}
~~~

HTTP `503` ở đây là **remote/protocol error status**, không phải TCP timeout; client có status để phân loại. Nếu application muốn retry, policy nên dùng status và deadline, không dò chữ `"timeout"` trong exception message.

### 13.3. Case C: JSON đầy đủ nhưng business field không hợp lệ

~~~java
@Test
void unknownDenialCodeIsContractViolation() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","eligible":false,
             "reason":"UNRECOGNIZED"}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-bad-code"))
        .expectError(BadProviderContractException.class)
        .verify(Duration.ofSeconds(4));
}
~~~

Test này cố ý dùng JSON **parse được** nhưng không hợp lệ theo business vocabulary. Không gán nhãn `OUT_OF_STOCK` và không báo transport timeout.

## 14. Fault injection: chỉ gây lỗi ở đúng lớp cần kiểm chứng

### 14.1. Delay headers: server đã nhận request nhưng client hết response deadline

~~~java
@Test
void responseDelayFailsBeforeBusinessDecision() throws Exception {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(4, TimeUnit.SECONDS)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","eligible":false,
             "reason":"OUT_OF_STOCK"}
            """));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-delayed"))
        .expectError(ProviderTransportFailure.class)
        .verify(Duration.ofSeconds(5));

    assertThat(server.takeRequest(2, TimeUnit.SECONDS))
        .isNotNull();
}
~~~

Server **đã thấy request**; test chậm status/headers, không phải kết nối TCP. Vì gateway có response read timeout và deadline tổng, nguyên nhân có thể từ socket read timeout hoặc `Mono.timeout` tùy timing/configuration. Nếu bài test yêu cầu chứng minh riêng **Netty responseTimeout** thay vì tổng deadline, cần giữ các timeout cách nhau, xem root cause/metrics và kiểm soát event loop scheduling. Ở đây oracle chỉ yêu cầu: chưa có decision hợp lệ, không báo `OUT_OF_STOCK`.

### 14.2. Disconnect trong body: HTTP `200` không đồng nghĩa body đầy đủ

~~~java
import okhttp3.mockwebserver.SocketPolicy;

@Test
void partialBodyNeverBecomesBusinessDecision() {
    String body =
        "{\"sku\":\"BOOK-73\",\"eligible\":false," +
        "\"reason\":\"OUT_OF_STOCK\",\"padding\":\"" +
        "x".repeat(1000) + "\"}";

    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(body)
        .setSocketPolicy(
            SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-partial"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            assertThat(error)
                .isNotInstanceOf(OrderBusinessRejected.class);
            // Tùy codec/version: network premature-close
            // hoặc decoding error, nhưng không là business result.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Đoạn code dùng MockWebServer 4.x; body dài và disconnect khi đang gửi nhằm tạo phản hồi **chưa hoàn tất theo framing**. Nếu HTTP client/server framework buffer hoặc xử lý framing khác, cần điều chỉnh fault setup để bảo đảm server **thực gửi chưa đủ byte**, rồi xác minh trên socket/root cause. Không khẳng định mọi `socket close` đều là lỗi vì HTTP/1.1 có cách kết thúc body bằng close hợp lệ khi framing cho phép.

### 14.3. JSON malformed: lỗi codec khác transport

~~~java
@Test
void malformedJsonDoesNotBecomeBusinessRejection() {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            "{\"sku\":\"BOOK-73\",\"eligible\":"));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-malformed"))
        .expectError(BadProviderContractException.class)
        .verify(Duration.ofSeconds(5));
}
~~~

Ở đây HTTP body kết thúc bình thường nhưng JSON không thể parse. Gateway báo **bad provider contract**, không báo provider đã quyết định hết hàng.

### 14.4. HTTP `503` khác connection refused và timeout

~~~java
@Test
void server503IsNotTcpConnectionTimeout() {
    server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("Service unavailable"));

    StepVerifier.create(
            gateway.check("BOOK-73", 2, "it-503"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isInstanceOf(
                ProviderHttpFailure.class);
            assertThat(((ProviderHttpFailure) error).status())
                .isEqualTo(503);
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Một server trả `HTTP 503` nghĩa là client đã nhận thông tin từ một HTTP endpoint/proxy. Nếu một port trống trả `Connection refused`, sẽ không có `ProviderHttpFailure(503)`. Với API contract, cả hai có thể dẫn đến **client-facing 503**, nhưng **diagnostic category** phải phân biệt status-based unavailable với transport unavailable.

### 14.5. Một bảng map fault injection → oracle

| Fault injection | Được chứng minh khi | Không thể tuyên bố |
|---|---|---|
| Stub trả `200/eligible=false` | Reply typed hợp lệ, no error signal | Provider outage |
| Stub trả `503` | Nhận status HTTP, typed HTTP failure | TCP connect timeout |
| `setHeadersDelay` dài | Stub nhận request, client hết response/deadline | DNS/TCP error |
| `DISCONNECT_DURING_RESPONSE_BODY` | Decoder/transport báo error, không phát DTO | Business rejection |
| JSON sai cú pháp | Codec fail sau response HTTP | Network outage |
| Field bắt buộc thiếu | Contract validation fail | Provider đã quyết định từ chối |
| Port localhost đóng | TCP refused | Connect timeout elapsed |
| Controlled SYN blackhole | Connect phase timed out trên new connection | HTTP 504 |
| DB constraint violation | Transaction rollback/SQL error | Provider transport lỗi |

**Nguyên tắc fault injection:** thay đổi **một lớp tại một thời điểm**, giữ các lớp khác đủ ổn định để biết test đang kiểm chứng gì. Một bài test tạo cùng lúc JSON sai, server chậm và DB không kết nối được có thể FAIL ở bất kỳ nơi nào; không cho biết oracle nào chưa đúng.

## 15. Đưa kết quả HTTP qua service và transaction PostgreSQL

Để kiểm tra business mapping và side effect, ứng dụng minh họa có ba bean:

1. `FulfillmentGateway` liên lạc với HTTP stub thật, trả `Mono<EligibilityReply>` hoặc typed error.
2. `OrderCoordinator` trong Spring MVC request thread chờ gateway; business rejection không đi vào writer.
3. `OrderWriter`, một Spring bean riêng có `@Transactional`, ghi order và outbox trong **cùng database transaction**.

### 15.1. Bean writer thực sự commit order và outbox

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWriter {
    private final JdbcTemplate jdbc;

    public OrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID create(
            String requestKey, String sku, int quantity) {
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            "insert into test_orders(" +
            "id, request_key, sku, quantity) " +
            "values (?, ?, ?, ?)",
            orderId, requestKey, sku, quantity);

        jdbc.update(
            "insert into test_outbox(" +
            "id, order_id, request_key, event_type) " +
            "values (?, ?, ?, ?)",
            UUID.randomUUID(), orderId,
            requestKey, "OrderCreated");

        return orderId;
    }
}
~~~

Đây là mã minh họa gắn với schema phần 11.2. `OrderWriter` phải được Spring inject **qua proxy**, không gọi bằng `new OrderWriter(...)`. Nếu outbox insert fail, transaction cần rollback order insert. Không gắn `REQUIRES_NEW` cho outbox chỉ để “luôn ghi được event”: outbox có thể commit dù order chưa commit, tạo event mô tả đơn chưa tồn tại.

### 15.2. Coordinator phân biệt business decision với dependency error

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.stereotype.Service;

record CreateOrderCommand(
    String requestKey, String sku, int quantity
) {}

@Service
public class OrderCoordinator {
    private final FulfillmentGateway gateway;
    private final OrderWriter writer;

    public OrderCoordinator(
            FulfillmentGateway gateway, OrderWriter writer) {
        this.gateway = gateway;
        this.writer = writer;
    }

    public UUID place(CreateOrderCommand request) {
        if (request.requestKey() == null ||
            request.requestKey().isBlank() ||
            request.sku() == null ||
            request.sku().isBlank() ||
            request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid create-order request");
        }

        // Chạy trong thread xử lý Spring MVC (blocking stack).
        // KHÔNG sao chép block() vào Netty event-loop WebFlux.
        EligibilityReply reply =
            gateway.check(
                request.sku(),
                request.quantity(),
                request.requestKey()
            ).block(Duration.ofSeconds(3));

        if (reply == null) {
            throw new BadProviderContractException(
                "No eligibility reply");
        }
        if (!reply.eligible()) {
            throw new OrderBusinessRejected(reply.reason());
        }
        return writer.create(
            request.requestKey(),
            request.sku(),
            request.quantity());
    }
}
~~~

Điểm cần để ý:

- `OrderBusinessRejected` chỉ được ném **sau khi** nhận đủ response hợp lệ có `eligible=false`.
- `ProviderTransportFailure`, `ProviderHttpFailure`, `BadProviderContractException` truyền qua coordinator với identity riêng; không bị chuyển thành `OUT_OF_STOCK`.
- `writer.create` chỉ được gọi khi provider cho phép.
- Outbound HTTP hoàn tất **trước khi mở transaction writer**, tránh giữ JDBC connection/lock trong lúc chờ provider.
- `block(Duration)` chỉ phù hợp với ví dụ Spring MVC blocking thread; trong WebFlux cần compose `Mono` và dùng reactive transaction/R2DBC nếu luồng non-blocking end-to-end.

### 15.3. Controller và structured error mapping

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record OrderCreated(UUID orderId) {}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderCoordinator coordinator;

    OrderController(OrderCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @PostMapping
    ResponseEntity<OrderCreated> create(
            @RequestBody CreateOrderCommand body) {
        UUID id = coordinator.place(body);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new OrderCreated(id));
    }
}

@RestControllerAdvice
class OrderErrorMapping {
    @ExceptionHandler(OrderBusinessRejected.class)
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    Map<String, String> rejected(OrderBusinessRejected error) {
        return Map.of(
            "category", "BUSINESS_REJECTED",
            "code", error.code());
    }

    @ExceptionHandler({
        ProviderTransportFailure.class,
        ProviderHttpFailure.class
    })
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    Map<String, String> unavailable(RuntimeException error) {
        return Map.of(
            "category", "DEPENDENCY_FAILURE",
            "code", "FULFILLMENT_UNAVAILABLE");
    }

    @ExceptionHandler(BadProviderContractException.class)
    @ResponseStatus(HttpStatus.BAD_GATEWAY)
    Map<String, String> badProviderContract(
            BadProviderContractException error) {
        return Map.of(
            "category", "CONTRACT_FAILURE",
            "code", "BAD_FULFILLMENT_RESPONSE");
    }
}
~~~

Ứng dụng thực nên có `@Valid`/Bean Validation hoặc mapper input error theo contract của API; ví dụ tập trung vào phân tầng lỗi outbound. Đặc biệt, `ProviderHttpFailure` còn chứa HTTP status, nên production mapping có thể phân biệt provider 404/409/429/5xx thay vì gộp tất cả thành client-facing `503`. Bảng status ở đây được chọn **để việc phân loại rõ trong bài học**.

### 15.4. Vì sao không gộp hết về `503`?

Nếu business denial `OUT_OF_STOCK` cũng thành `503`, client có thể retry một request chắc chắn chưa đủ hàng, tăng tải hệ thống. Nếu transport timeout thành `422 OUT_OF_STOCK`, người dùng được thông báo sai rằng sản phẩm hết hàng. Nếu JSON contract lỗi thành `200 eligible=false`, đội vận hành mất dấu một sự cố tích hợp có thể ảnh hưởng nhiều giao dịch.

Một error response công bố **category** và **code** ổn định giúp consumer/client quyết định retry, hiển thị thông báo và alert. Vẫn cần log root cause riêng để phân biệt HTTP 503 với TCP timeout, nhưng không phải expose nội bộ socket stack trace ra response cho người dùng.

## 16. Spring TestContext: gắn HTTP stub với application thật

Để tạo một test đi qua controller/service/transaction, giữ Fulfillment Gateway là bean được Spring inject. Chỉ thay **remote provider** bằng HTTP stub; không thay gateway bằng Mockito mock trả thẳng `EligibilityReply`.

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import okhttp3.mockwebserver.MockWebServer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

@TestConfiguration(proxyBeanMethods = false)
class FulfillmentStubITConfig {

    @Bean(initMethod = "start", destroyMethod = "shutdown")
    MockWebServer fulfillmentStub() {
        return new MockWebServer();
    }

    @Bean
    FulfillmentGateway fulfillmentGateway(MockWebServer stub) {
        HttpClient netty = HttpClient.create()
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
            .responseTimeout(Duration.ofMillis(800));

        WebClient client = WebClient.builder()
            .baseUrl(stub.url("/").toString())
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();

        return new FulfillmentGateway(client);
    }
}
~~~

Vì `MockWebServer` là Spring bean với init/destroy theo `ApplicationContext`, server được start trước khi bean gateway cần `stub.url(...)` và được dừng khi context đóng. Nếu ứng dụng production đã khai báo một bean `FulfillmentGateway` riêng, test cần thay **base URL** bằng test property hoặc chỉ định `@Primary`/qualifier/conditional config theo cách chủ đích để tránh hai bean cạnh tranh; đừng phụ thuộc ngẫu nhiên vào order của component scan.

**Không dùng cùng response queue cho nhiều test đang chạy song song.** Ví dụ sau chạy tuần tự trong class để mỗi scenario enqueue một response, gửi một request và xác minh nó đã được tiêu thụ. Nếu nhiều class cùng tái sử dụng Spring context/server, phải thiết kế stub isolation tương ứng thay vì chỉ tin vào `@Execution(SAME_THREAD)` trong một class.

## 17. JUnit: một suite chứng minh cả đường lỗi và side effect

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@Execution(ExecutionMode.SAME_THREAD)
@SpringBootTest
@AutoConfigureMockMvc
@Import({PgProtocolITConfig.class, FulfillmentStubITConfig.class})
class OrderProtocolBoundaryIT {

    @Autowired MockMvc mvc;
    @Autowired MockWebServer provider;
    @Autowired JdbcTemplate jdbc;

    private String requestKey;

    @BeforeEach
    void newOwnerKey() {
        requestKey = "it-proto-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanupOwnRows() {
        if (requestKey == null) return;
        jdbc.update(
            "delete from test_outbox where request_key = ?",
            requestKey);
        jdbc.update(
            "delete from test_orders where request_key = ?",
            requestKey);
    }

    private long orders() {
        return jdbc.queryForObject(
            "select count(*) from test_orders where request_key = ?",
            Long.class, requestKey);
    }

    private long outbox() {
        return jdbc.queryForObject(
            "select count(*) from test_outbox where request_key = ?",
            Long.class, requestKey);
    }

    private void sendAndAssert(int statusCode, String category,
            String code) throws Exception {
        String body = """
            {"requestKey":"%s","sku":"BOOK-73","quantity":2}
            """.formatted(requestKey);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().is(statusCode))
            .andExpect(jsonPath("$.category").value(category))
            .andExpect(jsonPath("$.code").value(code));
    }

    private void assertProviderSawExpectedRequest()
            throws Exception {
        RecordedRequest req =
            provider.takeRequest(2, TimeUnit.SECONDS);
        assertThat(req).isNotNull();
        assertThat(req.getMethod()).isEqualTo("GET");
        assertThat(req.getPath())
            .isEqualTo("/eligibility/BOOK-73?quantity=2");
        assertThat(req.getHeader("X-Correlation-Id"))
            .isEqualTo(requestKey);
    }

    @Test
    void businessDenialMapsTo422NotInfrastructure503()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"BOOK-73","eligible":false,
                 "reason":"OUT_OF_STOCK"}
                """));

        sendAndAssert(
            422, "BUSINESS_REJECTED", "OUT_OF_STOCK");

        assertProviderSawExpectedRequest();
        assertThat(orders()).isZero();
        assertThat(outbox()).isZero();
    }

    @Test
    void provider503MapsToDependencyFailureNotOutOfStock()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Content-Type", "application/problem+json")
            .setBody("""
                {"title":"Service unavailable","status":503}
                """));

        sendAndAssert(
            503, "DEPENDENCY_FAILURE", "FULFILLMENT_UNAVAILABLE");

        assertProviderSawExpectedRequest();
        assertThat(orders()).isZero();
        assertThat(outbox()).isZero();
    }

    @Test
    void invalidPayloadMapsTo502NotBusinessRejection()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"BOOK-73","eligible":null,
                 "reason":"OUT_OF_STOCK"}
                """));

        sendAndAssert(
            502, "CONTRACT_FAILURE", "BAD_FULFILLMENT_RESPONSE");

        assertProviderSawExpectedRequest();
        assertThat(orders()).isZero();
        assertThat(outbox()).isZero();
    }

    @Test
    void approvedRequestCommitsExactlyOneOrderAndOutbox()
            throws Exception {
        provider.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("""
                {"sku":"BOOK-73","eligible":true,"reason":"OK"}
                """));

        String body = """
            {"requestKey":"%s","sku":"BOOK-73","quantity":2}
            """.formatted(requestKey);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").isNotEmpty());

        assertProviderSawExpectedRequest();
        assertThat(orders()).isEqualTo(1);
        assertThat(outbox()).isEqualTo(1);
    }
}
~~~

### 17.1. Những điều test này thực sự kiểm chứng

| Case | Outbound HTTP thật | Controller outcome | Committed orders | Committed outbox |
|---|---|---|---:|---:|
| `eligible=false` | `200` và JSON hợp lệ | `422 BUSINESS_REJECTED / OUT_OF_STOCK` | 0 | 0 |
| Provider `503` | `503` có status HTTP | `503 DEPENDENCY_FAILURE` | 0 | 0 |
| `eligible=null` | `200` JSON parse được nhưng vi phạm contract | `502 CONTRACT_FAILURE` | 0 | 0 |
| `eligible=true` | `200` JSON hợp lệ | `201` | 1 | 1 |

Chỉ nhìn cột orders/outbox, ba case lỗi đều giống nhau. **Phân loại lỗi** đến từ cùng lúc quan sát outbound request, provider response, gateway type và API category/code. Phép query SQL bổ sung bằng chứng rằng đường lỗi **không commit sai** dữ liệu local.

### 17.2. Hạn chế của suite minh họa

- Schema và Spring Boot application cần tồn tại thật; code snippets không tự tạo migration hoặc main application.
- Ví dụ chưa test TLS, DNS hay SYN blackhole; HTTP stub localhost không chứng minh các phase đó.
- `@AutoConfigureMockMvc` dùng Spring MVC in-process, **không** mở HTTP socket inbound thật; outbound WebClient vẫn dùng socket thật đến MockWebServer. Nếu cần xác minh inbound HTTP network, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client.
- Ví dụ chưa xác nhận Spring transaction rollback khi **SQL lỗi sau một insert**: cần case fault riêng đặt lỗi ở outbox/constraint và query sau rollback.
- Ví dụ chưa đưa Kafka broker/consumer vào scope; outbox row đã commit không chứng minh event đã được publish.
- Một `@Execution(SAME_THREAD)` trên class không khóa tất cả test class cùng context hoặc mọi tác vụ bất đồng bộ; khi chia sẻ stub phải quản lý queue/ownership và Spring TestContext cache.

### 17.3. Cần thêm case HTTP response timeout ở tầng API

Một bài test mở rộng có thể enqueue `MockResponse.setHeadersDelay(4, SECONDS)`; sau khi API trả `503 DEPENDENCY_FAILURE`, assert không có order/outbox. Điều này chứng minh **client/provider không có decision hợp lệ** và local writer không chạy. Nhưng riêng việc API trả `503` vẫn **không đủ** để biết lỗi do response timeout hay status 503; cần đọc gateway exception category, stub timing/recorded request và root cause từ đúng phase.

### 17.4. Cần thêm case SQL rollback sau approval

Đặt lỗi có kiểm soát trong outbox write sau khi insert `test_orders`, ví dụ inject fault/vi phạm constraint trong **transaction thật**, rồi assert `orders() == 0 && outbox() == 0` trước cleanup. Case đó kiểm chứng **transactional atomicity**, khác với ba case writer chưa được gọi.

Nếu JUnit tự mở một transaction ngoài, query trong cùng persistence context có thể nhìn thấy row chưa commit; tránh kết luận dữ liệu bền vững từ assertion trước mốc commit hoặc từ dữ liệu đã bị cleanup.

## 18. Chọn mức integration test: ít thành phần nhưng đủ bằng chứng

Một suite tốt không đưa mọi test vào một `@SpringBootTest` khởi động toàn hệ thống. Chọn theo **câu hỏi cần trả lời**:

| Mức | Thành phần thật | Stub/giả lập hợp lệ | Oracle chính |
|---|---|---|---|
| Mapping unit | Hàm chuyển exception → typed error | Không cần HTTP | Error category và code |
| HTTP socket IT | WebClient, Reactor Netty, MockWebServer | Provider logic | RecordedRequest, HTTP status, error signal/DTO |
| HTTP contract IT | Serializer/deserializer + contract fixtures | Provider sandbox hoặc contract stub | Field presence, schema, business decision |
| API–DB IT | MVC/WebFlux, service, JDBC/R2DBC, PostgreSQL Testcontainers | Provider HTTP stub | API category/code + committed rows |
| gRPC integration | Generated stub, gRPC server, status/trailers | Server handler theo mục tiêu | gRPC status + typed business reply |
| Messaging IT | Broker Testcontainers, consumer, downstream DB | Upstream producer nếu không cần kiểm | EventId + decode result + committed effect |
| End-to-end | Hệ thống nhiều dịch vụ thực | Ít stub theo môi trường | Business state xuyên dịch vụ |

**Cảnh báo:** một `MockWebServer` có socket thật vẫn chỉ là **consumer-side HTTP integration**: provider business implementation là giả. Một `gRPC in-process server` kiểm tra dispatch/serialization API gRPC nhưng không chứng minh TLS/TCP thật. Một test Kafka producer với mock consumer không chứng minh downstream commit.

### 18.1. Bộ oracle tối thiểu theo scenario

**Scenario A — business denial qua HTTP:** RecordedRequest + response HTTP đầy đủ + `eligible=false`/reason + mapping API `422`. Thêm DB probe nếu mục tiêu bao gồm bảo đảm không tạo đơn.

**Scenario B — transport timeout:** fault injection ở phase đúng + typed transport failure/root cause + không có business decision. Thêm DB/remote state probe nếu cần chứng minh không có side effect.

**Scenario C — contract violation:** HTTP payload parse/validate fail + typed contract failure + API mapping `502`. Không cần tự kiểm chứng TCP SYN nếu test không cố tạo lỗi transport.

**Scenario D — order commit:** provider trả allowed + API `201` + PostgreSQL order/outbox đã commit. Nếu muốn chứng minh Kafka delivery, cần bài riêng.

**Scenario E — Kafka business rejection:** broker/consumer đọc được event + handler nhận code nghiệp vụ hợp lệ + side effect/DLQ theo contract; không kết luận từ việc consumer không ghi row sau vài mili-giây.

### 18.2. Làm sao biết điểm quan sát “đủ” mà không thừa?

Thử tưởng tượng một implementation sai:

- Nếu bỏ hoàn toàn Redis/DB probe mà test vẫn PASS khi handler ghi order ngoài ý muốn → thiếu oracle về persistence.
- Nếu thay status `422` thành `503` mà test vẫn PASS → thiếu oracle phân loại nghiệp vụ.
- Nếu đổi JSON `eligible=null` thành `false` mà test vẫn PASS → thiếu validation presence.
- Nếu gọi cùng payment hai lần rồi test vẫn PASS → thiếu remote idempotency probe.
- Nếu đưa Kafka producer fake trả success mà test vẫn PASS → bài đó không kiểm chứng broker thật.

Đối với từng mục tiêu, chỉ thêm **điểm quan sát nhỏ nhất đủ làm implementation sai bị FAIL**. Đây là nguyên tắc tránh brittle test và tránh phải quản lý quá nhiều container không liên quan.

## 19. Retry, idempotency và kết quả chưa xác định

### 19.1. Phân biệt retryable failure với business refusal

| Outcome | Có nên retry ngay? | Vì sao |
|---|---|---|
| `eligible=false, OUT_OF_STOCK` hợp lệ | Thường **không** | Provider đã có quyết định nghiệp vụ; thử lại không sửa stock tức thì |
| HTTP 503 | Có thể, bounded | Lỗi availability; áp deadline và circuit breaker |
| HTTP 429 | Theo `Retry-After`/policy | Không retry dồn dập vượt giới hạn |
| Connect timeout | Có thể, nếu operation idempotent | Chưa có HTTP response; request side effect chưa chắc bằng 0 |
| Response timeout sau gửi POST | **Không retry mù** | Remote có thể đã commit trước khi mất response |
| JSON không đúng schema | Thường không tự động retry | Lỗi contract có thể lặp lại, cần cảnh báo provider |
| Business validation 422 | Không | Cần sửa input/state, không chỉ đợi mạng |
| DB serialization/deadlock | Có thể retry transaction thích hợp | Giới hạn lần thử, side effect ngoài transaction phải idempotent |

Không dùng rule đơn giản `retryWhen(Throwable.class)` bao quanh cả flow. Nếu retry toàn bộ **API → HTTP provider → local DB → Kafka** mà không có idempotency, một lỗi cuối flow có thể làm các bước đầu lặp lại.

### 19.2. Timeline một POST đã commit từ xa nhưng client không thấy response

~~~mermaid
sequenceDiagram
    participant A as Application
    participant P as Remote Payment Service
    participant R as Remote DB
    A->>P: POST /charges; Idempotency-Key=K
    P->>R: COMMIT charge K
    R-->>P: Commit OK
    P--xA: Response mất do socket reset
    Note over A: Outcome UNKNOWN, không phải DECLINED
    A->>P: GET /charges/by-key/K hoặc retry cùng K
    P-->>A: Existing charge result
~~~

Một local PostgreSQL rollback ở Order Service **không** xóa payment trong Remote DB. Vì vậy điểm quan sát để kiểm chứng kết quả cuối phải bao gồm remote state theo idempotency key/operation ID hoặc reconciliation event. Mọi thiết kế không có cách truy vấn/reconcile outcome khi timeout sau POST đều cần được đánh giá rủi ro nghiệp vụ.

### 19.3. Kịch bản integration cho idempotency

~~~gherkin
Scenario: Response payment bị mất nhưng thao tác đã commit
  Given remote provider chưa có charge cho key K
  When client gửi POST payment với Idempotency-Key K
    And provider tạo đúng một charge và commit
    And response bị cắt trước khi client decode
    And client reconcile hoặc retry theo hợp đồng với cùng K
  Then remote chỉ có một charge logic cho K
    And request payload của các attempts cùng ý nghĩa
    And local order/payment state được đối chiếu với kết quả remote
~~~

MockWebServer trả hai response giống nhau không chứng minh remote idempotency. Muốn kiểm tra side effect cần **stateful fake provider có datastore** hoặc sandbox/provider integration đủ khả năng quan sát charge. HTTP request count chỉ bổ sung bằng chứng về attempts.

### 19.4. Bounded retries và total deadline

Ví dụ với WebClient/Reactor:

~~~java
// Pseudocode policy: isTransientFailure phải tự triển khai.
Mono<EligibilityReply> result =
    gateway.check(sku, quantity, correlationId)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(150))
                .filter(this::isTransientFailure)
        )
        .timeout(Duration.ofSeconds(3));
~~~

`Retry.backoff(2, ...)` tối đa hai retry **sau lần đầu**. Deadline bên ngoài retry giới hạn tổng operation. Nhưng `gateway.check` ở phần 12 đã có `timeout(2s)` bên trong; đó là attempt-level timeout tùy cách subscription được retry. Không thể cộng đại ba attempts × hai giây rồi bỏ qua backoff. Test cần đếm số request được stub nhận và xác minh deadline/exception category sau khi hết budget.

**Quan trọng:** example `isTransientFailure` chỉ là policy minh họa, cần định nghĩa cho từng provider. Không retry `OrderBusinessRejected`, `BadProviderContractException` hoặc invalid input chỉ vì chúng đều là unchecked exception. Với POST có side effect, idempotency contract là điều kiện trước khi dùng retry.

## 20. Observability: từ một request tới bằng chứng đa ranh giới

Một trace minh họa:

~~~text
traceId=... correlationId=it-proto-...
OrderController POST /orders
  FulfillmentGateway GET /eligibility/BOOK-73
    poolAcquire=OK
    tcpConnect=OK
    httpStatus=200
    bodyDecode=OK
    businessDecision=REJECTED
    reason=OUT_OF_STOCK
  OrderWriter invoked=false
OrderController responseStatus=422
db.ordersCommitted=0
db.outboxCommitted=0
~~~

Một trace lỗi infrastructure:

~~~text
traceId=... correlationId=it-proto-...
OrderController POST /orders
  FulfillmentGateway GET /eligibility/BOOK-73
    httpStatus=none
    terminalError=ProviderTransportFailure
    rootCause=ReadTimeoutException
  OrderWriter invoked=false
OrderController responseStatus=503
db.ordersCommitted=0
db.outboxCommitted=0
~~~

Những trường này là **schema log/trace gợi ý**; Spring/WebClient không tự phát tất cả trường `businessDecision`, `db.ordersCommitted` hay `poolAcquire` nếu bạn chưa instrument. Không ghi một phase suy đoán như được xác thực bởi driver. Khi thiếu telemetry, test dùng chính HTTP stub, typed errors và SQL probes để dựng bằng chứng.

### 20.1. Correlation ID khác idempotency ID và event ID

| ID | Mục đích | Lưu ở đâu để theo dõi |
|---|---|---|
| `traceId` | Nối spans qua hệ thống | Tracing context theo framework |
| `correlationId` | Theo dõi một business request/flow | HTTP headers, logs, outbox metadata |
| `requestKey` | Chỉ một ý định nghiệp vụ được submit | Unique constraint, API/log |
| `idempotencyKey` | Khử hiệu ứng trùng tại dependency có side effect | Remote provider records |
| `eventId` | Định danh một event logic | Broker headers/payload, consumer dedup table |
| `orderId` | Định danh aggregate trong domain | Orders DB, event, downstream projection |

Không thay thế mọi ID bằng cùng một UUID mà không cân nhắc **lifetime và cardinality**. Một order có thể sinh nhiều eventId; một business request có thể sinh nhiều outbound attempts với cùng idempotency key. Việc ghi đúng các ID hỗ trợ điều tra tình huống response bị mất mà remote side effect đã commit.

### 20.2. Không lộ dữ liệu nhạy cảm khi tăng khả năng quan sát

- Log HTTP **method, URL template, status và duration** thay vì token, query chứa PII hoặc full payment payload.
- Chỉ ghi business reason code đã kiểm soát; không log free-form provider message chưa được lọc như exception liên kết.
- Không ghi raw `Authorization`, session cookie, access token hoặc private key trong test artifact/log CI.
- Ghi correlation nhưng tránh dùng trực tiếp dữ liệu cá nhân làm cache key, request key hoặc trace label.
- Với provider request có bí mật, sử dụng allowlist metadata và redaction trước khi lưu diagnostics.

### 20.3. Không so sánh thời gian mili-giây là oracle duy nhất

“Timeout phải xảy ra đúng 500 ms” là assertion dễ flaky do scheduler, GC, TCP buffering hoặc tải CI. Phép kiểm nên bảo đảm:

1. Fault injection nằm ở đúng pha cần test.
2. Hệ thống phát loại tín hiệu/root cause phù hợp.
3. Không phát business outcome trái nghĩa.
4. Không vượt deadline test hữu hạn.
5. Không có side effect ngoài ý muốn sau mốc hoàn tất.

Chỉ đo elapsed time chi tiết trong performance/resilience suite có thiết kế thống kê và môi trường đủ ổn định, không biến unit/integration correctness test thành benchmark tùy hứng.

## 21. Tại sao một lỗi transport có thể bị nhầm thành lỗi nghiệp vụ trong mã thật?

### 21.1. Antipattern: catch tất cả exception rồi trả “hết hàng”

~~~java
try {
    return gateway.check(sku, quantity, id).block();
} catch (Exception ignored) {
    return new EligibilityReply(
        sku, false, "OUT_OF_STOCK");
}
~~~

Mã này biến DNS failure, HTTP 503, JSON sai và lỗi lập trình thành **business rejection giả**. Một test chỉ assert `orders == 0` sẽ PASS. Một test đúng phải assert API category/code khác nhau cho provider trả `eligible=false` và provider timeout; nếu application vẫn trả `OUT_OF_STOCK` trong outage, nó phải FAIL.

### 21.2. Antipattern: coi mọi HTTP 4xx là business outcome

HTTP `401/403` của provider có thể là lỗi credential/authorization của integration client; `404` có thể là SKU không tồn tại hoặc route sai; `409/422` có thể có payload structured business. Không map mọi `4xx` thành `INVALID_ORDER` nếu contract không nói vậy. Với `retrieve()`, `WebClientResponseException` chứa status, nên adapter có thể ánh xạ theo tài liệu provider.

### 21.3. Antipattern: chỉ kiểm tra enum/result nhưng không kiểm tra network

~~~java
when(fulfillmentPort.check(...))
    .thenReturn(Mono.just(
        new EligibilityReply("BOOK-73", false, "OUT_OF_STOCK")));
~~~

Đây là một **unit/slice test với mock**, hữu ích cho controller mapping logic. Nhưng nó không kiểm chứng WebClient đúng URI, timeout, codec, header hay HTTP status. Khi muốn chứng minh transport/protocol behavior, cần socket-backed stub hoặc provider integration, không gắn nhãn “HTTP integration” cho Mockito-only test.

### 21.4. Antipattern: thấy producer ack rồi đánh dấu nghiệp vụ hoàn thành

Nếu Kafka broker đã nhận `PaymentRequested` nhưng consumer deserializer lỗi, payment chưa xảy ra. Test phải chờ consumer outcome theo eventId hoặc DLQ reason; không dùng `sendResult.isSuccess` làm bằng chứng giao dịch xuyên hệ thống đã hoàn tất.

### 21.5. Antipattern: cleanup trước khi quan sát DB

~~~java
try {
    callOrderApi();
} finally {
    deleteRowsFor(requestKey);
}
assertThat(countOrdersFor(requestKey)).isZero();
~~~

Nếu ứng dụng commit sai order, cleanup đã xóa nó trước khi assertion, tạo PASS giả. Hãy assert dữ liệu bền vững **trước teardown**, sau đó dọn child outbox trước parent order theo ownership key.

## 22. Ma trận test theo từng lớp lỗi

Mỗi case nên có **một fault được điều khiển** và các điểm quan sát làm phân biệt được outcome:

| ID | Given / Fault injection | Điểm quan sát chính | Expected category | Bằng chứng bổ sung |
|---|---|---|---|---|
| PROTO-01 | `200 eligible=true` hợp lệ | Gateway typed reply + HTTP `201` | `APPROVED` | 1 order + 1 outbox commit |
| PROTO-02 | `200 eligible=false OUT_OF_STOCK` | Typed business decision + HTTP `422` | `BUSINESS_REJECTED` | Không ghi order/outbox |
| PROTO-03 | Provider HTTP `503` | HTTP status 503 qua socket | `DEPENDENCY_FAILURE` | Không kết luận TCP timeout |
| PROTO-04 | Provider delay headers đến response deadline | Request recorded, terminal network/deadline error | `TRANSPORT_UNCERTAIN` | Không emit business DTO |
| PROTO-05 | Provider trả HTTP `200` nhưng body thiếu byte | Framing/decoder terminal error | `UPSTREAM_BAD_RESPONSE` hoặc transport theo root cause | Không tạo đơn |
| PROTO-06 | Provider trả JSON cú pháp sai | Codec/deserialize failure | `CONTRACT_FAILURE` | Không nhầm OUT_OF_STOCK |
| PROTO-07 | Provider trả JSON thiếu `eligible` | Semantic/required field validation | `CONTRACT_FAILURE` | Không default thành false |
| PROTO-08 | Provider trả unknown reason | Business vocabulary validation | `CONTRACT_FAILURE` | Gắn contract version nếu cần |
| PROTO-09 | DNS lookup failure | Resolver/root cause | `DEPENDENCY_FAILURE` | Không có HTTP status |
| PROTO-10 | New connection bị DROP SYN | Connect timeout/root cause | `TRANSPORT_UNCERTAIN` | Chạy network-fault runner riêng |
| PROTO-11 | Localhost port bị từ chối | Connection refused | `DEPENDENCY_FAILURE` | Không gọi là timeout |
| PROTO-12 | Pool chờ connection hết hạn | Pending acquire exception/metrics | `DEPENDENCY_FAILURE` | Không giả định TCP đã kết nối |
| PROTO-13 | TLS certificate không hợp lệ | TLS handshake/verification | `DEPENDENCY_FAILURE` | Không đổi thành business refusal |
| PROTO-14 | Provider allowed, SQL outbox lỗi | SQLSTATE/transaction rollback | `PERSISTENCE_FAILED` | 0 order + 0 outbox sau rollback |
| PROTO-15 | Kafka producer broker unavailable | Producer error/acks | `BROKER_UNAVAILABLE` | Không coi consumer đã từ chối |
| PROTO-16 | Kafka event schema sai | Consumer decode error/DLQ reason | `MESSAGE_CONTRACT_FAILURE` | Downstream không có row sai |
| PROTO-17 | Consumer đọc hợp lệ, business rule reject | Consumer typed decision + DLQ/ack policy | `BUSINESS_REJECTED` | Có mốc xử lý xong |
| PROTO-18 | gRPC reply `OK`, `eligible=false` | gRPC status + response message | `BUSINESS_REJECTED` | Không gọi là gRPC outage |
| PROTO-19 | gRPC `UNAVAILABLE` | gRPC terminal status/trailers | `DEPENDENCY_FAILURE` | Không có business decision |
| PROTO-20 | gRPC `DEADLINE_EXCEEDED` | Client deadline + terminal status | `TRANSPORT_UNCERTAIN` | Remote side effect có thể đã xảy ra |
| PROTO-21 | Remote POST commit, response mất | Stateful remote probe/idempotency key | `OUTCOME_UNKNOWN` trước reconcile | Không nhân đôi charge |
| PROTO-22 | Consumer nhận duplicate eventId | Dedup state + downstream commit | `ALREADY_PROCESSED` theo contract | Chỉ một business side effect |

**Lưu ý PROTO-05:** nếu response bị cắt do socket, gateway có thể map thành transport error; nếu HTTP framing hợp lệ nhưng JSON thiếu đoạn, nó là codec/contract error. Test cần assert **phân loại theo root cause được triển khai** thay vì đóng đinh một type bất chấp client/protocol. Cả hai đều không có business decision hợp lệ.

### 22.1. Không gộp tất cả case vào một IntegrationTest

Nên phân chia:

- **HTTP socket suite:** PROTO-01 đến PROTO-08 ở gateway-level, không cần DB.
- **API–DB suite:** PROTO-01/02/03/06/07/14 với Spring TestContext và PostgreSQL Testcontainers.
- **Network-fault suite:** PROTO-09 đến PROTO-13 trên runner kiểm soát DNS/TCP/TLS/pool.
- **Messaging suite:** PROTO-15/16/17/22 với broker + consumer + downstream probe.
- **gRPC suite:** PROTO-18/19/20 với generated stub và gRPC server thật/in-process tùy boundary.
- **Remote idempotency suite:** PROTO-21 với stateful provider hoặc sandbox thật.

Không khởi động PostgreSQL + Kafka cho một bài chỉ nhằm phân biệt `HTTP 503` với `eligible=false`. Ngược lại, không dùng Mockito-only test để kết luận HTTP transport/TCP fault đã được kiểm tra.

## 23. CI: cô lập dữ liệu và bảo đảm test không ngụy tạo tín hiệu

### 23.1. Request ownership và response queue

Một bài test có nhiều request nên có:

~~~text
runId:      ci-<unique>
requestKey: runId + testCaseId
sku:        it-sku-<unique>
eventId:    UUID riêng nếu phát event
correlationId: gắn với requestKey hoặc trace context
~~~

Không dùng request key cố định chung trong PostgreSQL vì unique constraint/cached response từ lần chạy trước có thể làm test phụ thuộc thứ tự. Không dùng `delete from test_orders` thiếu WHERE hoặc `TRUNCATE` một schema dùng chung khi chạy parallel.

Với MockWebServer:

1. Mỗi test enqueue đủ response cho số attempts dự kiến.
2. Dùng `takeRequest(timeout)` để xác minh request **thực sự đi qua socket**.
3. Đừng để leftover responses từ test A bị test B nhận.
4. Nếu Spring TestContext cache context chứa server bean, lifecycle server phải đi cùng lifecycle context.
5. Nếu suite chạy parallel, tạo server riêng hoặc điều phối queue/correlation một cách rõ ràng; `@Execution(SAME_THREAD)` chỉ ảnh hưởng phạm vi được JUnit áp dụng.

### 23.2. Database fixture không được che lỗi transaction

Một test API–DB phải:

1. Seed dữ liệu parent/reference cần thiết **trước request**, đã commit.
2. Gọi controller/service/HTTP dependency thật theo boundary mục tiêu.
3. Chờ đến khi API/publisher transaction quyết định xong.
4. Query PostgreSQL theo `requestKey` để assert committed outcome.
5. Cleanup đúng các row thuộc request, child/outbox trước parent/order.

Nếu test tự bọc toàn bộ method trong `@Transactional`, service `REQUIRED` có thể tham gia **test-managed transaction**, khiến test đọc row chưa commit rồi rollback cuối method. Điều này làm sai mục tiêu kiểm chứng commit/after-commit. Nếu mục tiêu là repository slice và rollback fixture, cách này vẫn có giá trị, nhưng phải ghi đúng phạm vi.

### 23.3. Điều kiện hạ tầng

| Hạ tầng | Kiểm tra trước CI | Phạm vi ảnh hưởng |
|---|---|---|
| MockWebServer | Bind port động, server start trước request | HTTP client integration |
| PostgreSQL Testcontainers | Docker daemon, image, JDBC, migration | API–DB/transaction integration |
| Kafka Testcontainers | Broker bootstrap servers động, topic/group isolation | Messaging integration |
| gRPC test server | Status/trailers, port, TLS nếu cần | gRPC protocol integration |
| Network fault injector | Runner cô lập, fault cleanup, quyền hợp lệ | DNS/TCP/TLS resilience |
| Test discovery | Maven/Gradle task có chạy `*IT` không | Toàn bộ kết luận của pipeline |

Không tự ý mở Docker API TCP không xác thực hoặc thay đổi firewall host chung để test TCP timeout. Docker socket cấp quyền mạnh; runner/fault injector cần được cô lập và có cleanup. Nếu CI thiếu Docker, không đánh dấu integration suite bắt buộc PASS chỉ vì tất cả test bị skip.

### 23.4. Test deadline khác application deadline

| Đồng hồ | Chủ sở hữu | Câu hỏi |
|---|---|---|
| TCP connect timeout | HTTP client transport | Connect được hay không? |
| Response/read timeout | HTTP client | Có nhận dữ liệu response kịp không? |
| Application total deadline | API/service | Toàn operation hoàn tất trong budget không? |
| Retry/backoff budget | Resilience policy | Tổng số attempts và thời gian bị giới hạn chưa? |
| JUnit/StepVerifier/test timeout | Test harness | Test có bị treo vô hạn không? |
| Consumer polling timeout | Integration probe | Consumer có hoàn thành theo correlation trong cửa sổ đã định không? |

Một JUnit timeout không chứng minh outbound HTTP `responseTimeout` đã hoạt động; có thể test đang đợi PostgreSQL lock, server shutdown hoặc Docker startup. Đặt timeout harness **cao hơn có giới hạn** so với application deadline, có diagnostics để biết bị kẹt ở đâu.

### 23.5. Khi test FAIL, in ra những gì?

Một failure report đủ dùng nên chứa:

~~~text
CASE=PROTO-04
requestKey=it-proto-...
expectedBoundary=response-headers
fault=MockWebServer headers delay 4s
serverReceivedRequest=true
observedHttpStatus=(none)
clientErrorCategory=ProviderTransportFailure
rootCause=ReadTimeoutException or TimeoutException
localOrdersCommitted=0
localOutboxCommitted=0
elapsedMs=(observed)
~~~

Không log đủ credential/token hoặc nguyên văn nội dung cá nhân chỉ để tăng chi tiết. Những trường root cause chỉ là **ví dụ phụ thuộc client/version**; hãy ghi kết quả thực được instrument thay vì hard-code một loại Netty exception vào mọi lần fail.

## 24. Bài tập thực hành

### Bài tập A — Chọn oracle đủ thay vì một status chung

Cho ba phản hồi Fulfillment Provider:

~~~text
A: HTTP 200 + {"eligible":false,"reason":"OUT_OF_STOCK"}
B: HTTP 503 + {"title":"Service unavailable"}
C: TCP connection bị reset trước HTTP status
~~~

Yêu cầu:

1. Xác định kết quả nào là **từ chối nghiệp vụ có cấu trúc**.
2. Xác định kết quả nào có **HTTP status thực** và kết quả nào không.
3. Chọn API error category/code khác nhau theo hợp đồng.
4. Thiết kế các điểm quan sát để bảo đảm không có order/outbox commit sai.
5. Giải thích vì sao `assert HTTP status == 503` đơn độc không phân biệt B và C nếu cả hai được API map ra 503.

**Hướng giải:** A là business rejection; B là HTTP-level dependency unavailable; C là transport-level failure, chưa biết provider có thực hiện side effect hay không. Test tầng gateway cần kiểm tra status/exception; test API kiểm tra structured error; test DB kiểm tra dữ liệu theo requestKey.

### Bài tập B — Nhận diện false positive

Một test:

~~~java
when(eligibilityClient.check(any()))
    .thenReturn(new EligibilityReply(
        "BOOK-73", false, "OUT_OF_STOCK"));

mockMvc.perform(post("/orders").content(validJson))
    .andExpect(status().isUnprocessableEntity());
~~~

**Câu hỏi:** Test đã chứng minh socket/TLS/HTTP parsing có hoạt động chưa? Nếu chưa, cần thêm gì?

**Hướng giải:** chưa. Nó chứng minh controller/service mapping với mock. Để kiểm chứng protocol, thay client mock bằng WebClient/MockWebServer server thật và kiểm tra RecordedRequest, HTTP status/body, full decode. Nếu cần durability, thêm PostgreSQL Testcontainers + SQL probe.

### Bài tập C — Phân loại HTTP 200 JSON không hoàn chỉnh

Một provider gửi `HTTP 200`, `Content-Length: 180` nhưng socket đóng sau 100 byte, trong đó có `eligible=false`. Một developer lấy fragment và trả `OUT_OF_STOCK`.

Hãy chỉ ra:

- Vì sao `eligible=false` chưa phải business decision đáng tin?
- Điểm quan sát nào chứng minh body chưa hoàn tất?
- Tại sao đây không phải HTTP `503`, cũng không phải contract rejection bình thường?
- Integration test gateway nên expect `onError` hay `onNext`?
- API–DB test cần kiểm tra thêm gì để không commit đơn?

**Gợi ý:** dùng response framing/error, không lấy fragment decode làm đối tượng domain. Tín hiệu có thể là premature-close hoặc codec error, nhưng không được có `EligibilityReply` hoàn tất được chấp nhận.

### Bài tập D — gRPC status khác business decision

Hai kết quả:

~~~text
1. grpc-status = OK
   CheckReply { eligible: false, reason: "OUT_OF_STOCK" }

2. grpc-status = UNAVAILABLE
   không có CheckReply hợp lệ
~~~

Hãy mô tả điểm quan sát đủ để phân biệt, bao gồm trailers/status, message decode và business rule. Nếu chỉ nhìn HTTP/2 `:status 200` thì đã đủ chưa? **Chưa**: gRPC terminal status và business reply là hai tầng khác nhau.

### Bài tập E — Kafka không có payment: lỗi gì?

Producer đã nhận broker ack, nhưng sau 5 giây downstream payment table vẫn trống. Hãy liệt kê ít nhất năm khả năng **không phải business rejection**: consumer chưa poll, deserializer lỗi, group/offset sai, listener retry, DB downstream commit fail, probe sai key. Đề xuất eventId/correlation, consumer attempt status, DLQ reason và downstream query để khẳng định một quyết định nghiệp vụ thật sự đã xảy ra.

### Bài tập F — Remote payment timeout nhưng đã charge

Ứng dụng gửi `POST /charges` với idempotency key K. Provider đã commit charge nhưng response không về. Test gọi lại bằng key **K2 khác** và thấy hai charge.

Hãy sửa thiết kế:

1. Retry cùng K và payload có cùng ý nghĩa hoặc query trạng thái theo K.
2. Giới hạn attempts/deadline, không retry mọi exception.
3. Tạo stateful provider/sandbox integration để đếm **remote committed charge**, không chỉ HTTP requests.
4. Định nghĩa trạng thái local `UNKNOWN/PENDING_RECONCILIATION` khi chưa có bằng chứng outcome cuối.
5. Kiểm tra local order/outbox và remote payment theo các transaction riêng.

### Bài tập G — Chỉ chọn hai điểm quan sát

Một repository integration test cần chứng minh rằng SQL constraint unique của `request_key` được thực thi thật. Không liên quan HTTP provider. Trong các điểm sau, chọn hai điểm có ích nhất:

~~~text
(a) Mockito verify controller method.
(b) PostgreSQL Testcontainers có migration thật.
(c) SQL insert trùng key trả constraint error.
(d) HTTP MockWebServer đã nhận request.
(e) Kafka broker ack.
~~~

**Đáp án:** (b) và (c). Các tín hiệu HTTP/messaging không giúp phân biệt lỗi unique constraint, nên đưa thêm container chỉ làm test chậm và khó chẩn đoán.

## 25. Checklist đánh giá thiết kế điểm quan sát

- [ ] Tôi có từ điển **transport / protocol / codec / contract / business / persistence / messaging** cho kịch bản.
- [ ] Tôi xác định fault injection nằm ở đúng pha, không dùng HTTP `504` giả làm TCP timeout.
- [ ] Test có kiểm tra HTTP/gRPC status và body/trailers **đầy đủ** theo contract.
- [ ] Response `200` không được coi là business success trước khi deserialize/validate xong.
- [ ] Business rejection có typed code/reason hợp lệ, không chỉ là exception message.
- [ ] DNS/TCP/TLS/pool/read timeout không bị nhầm thành từ chối nghiệp vụ.
- [ ] Trường hợp response bị cắt không phát domain object thành công.
- [ ] Với WebClient, publisher thực sự được subscribe và có terminal signal trong test.
- [ ] Gateway test dùng socket-backed provider stub khi cần xác minh HTTP protocol, không chỉ Mockito.
- [ ] API–DB test dùng đúng Spring-managed beans/proxy và PostgreSQL Testcontainers thật.
- [ ] Dữ liệu order/outbox được query **sau transaction boundary, trước cleanup**.
- [ ] Test không bị test-managed `@Transactional` làm thay đổi semantics commit cần kiểm chứng.
- [ ] Key/id của fixture riêng từng case, tránh xóa/đọc row của test khác.
- [ ] HTTP response queue không bị trộn giữa các test song song hay context tái sử dụng.
- [ ] gRPC test quan sát terminal status/trailers và typed business reply, không chỉ HTTP/2 status.
- [ ] Messaging test phân biệt broker ack, consumer decode, business handling, DLQ và downstream commit.
- [ ] Với remote POST timeout, kết quả được xem là **chưa xác định** cho tới khi reconcile/idempotency probe.
- [ ] Retry có phân loại lỗi, số attempts tối đa, backoff và deadline tổng.
- [ ] CI fault injection có cleanup, không làm hỏng Docker/network dùng chung.
- [ ] Test timeout có giới hạn và log nguyên nhân/correlation đủ chẩn đoán nhưng không lộ bí mật.
- [ ] Tôi biết **phát biểu nào test đã chứng minh** và phát biểu nào vẫn ngoài scope.

## 26. Tổng kết

**Một status hoặc một exception chưa đủ để xác định lỗi thuộc tầng nào.** Transport error xảy ra khi không thể thiết lập/duy trì trao đổi dữ liệu hoàn chỉnh; HTTP/gRPC protocol có status và framing riêng; JSON/Protobuf có quy tắc decode và schema; còn business rejection là **một quyết định nghiệp vụ hợp lệ** sau khi request được xử lý. Bốn tình huống có thể đều khiến API không tạo order, nhưng cần category, retry policy và lời giải thích khác nhau. Với messaging, broker ack và consumer đã commit cũng là hai mốc khác nhau.

Hãy chọn điểm quan sát theo **kết luận cần chứng minh**: recorded HTTP request để chứng minh request đã đi qua socket, status/root cause để phân loại protocol/transport, DTO/decision code để xác định ngữ nghĩa, và SQL/broker/consumer probe sau transaction để chứng minh side effect. Trong JUnit, Spring TestContext và PostgreSQL Testcontainers, một bộ test có fixture riêng, fault injection đúng pha, deadline hữu hạn và correlation ID sẽ phân biệt lỗi network với lỗi nghiệp vụ một cách tái lập, thay vì cho PASS giả chỉ vì nhiều failure trả cùng một HTTP status.
