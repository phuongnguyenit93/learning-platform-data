# Thay đổi mã trạng thái, header hoặc cấu trúc lỗi

Một API có thể giữ nguyên URL và HTTP method nhưng vẫn phá vỡ consumer chỉ bằng cách đổi **mã trạng thái**, **response header** hoặc **cấu trúc body lỗi**. Ví dụ, consumer đang coi HTTP 404 là “đơn hàng không tồn tại”, nhưng provider chuyển trường hợp đó sang 200 kèm body lỗi; hoặc provider vẫn trả 422 nhưng đổi header Content-Type từ application/json sang application/problem+json mà client không giải mã được. Đây đều là thay đổi ở contract của HTTP response, dù endpoint không đổi.

Trong **contract testing** với Pact và Spring Cloud Contract, response contract không chỉ là JSON thành công. Nó gồm status, header, body, nội dung lỗi và ngữ nghĩa mà consumer thực sự dựa vào. Một thay đổi có tương thích hay không phụ thuộc vào **hành vi consumer đã công bố**, cách matcher được định nghĩa, và thứ tự triển khai giữa consumer với provider.

Bài này tập trung vào cách đánh giá và triển khai thay đổi ba nhóm thành phần ấy trong Java/Spring: nhận diện breaking change, thiết kế error contract, viết interaction cho các trường hợp lỗi, tiến hóa bằng chiến lược expand-and-contract, và dùng Pact Broker/CI để phát hiện thay đổi trước khi triển khai. Phạm vi phù hợp với dịch vụ học cách tự động hóa kiểm thử hợp đồng bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification và tích hợp CI/CD.

## 1. Response contract gồm nhiều hơn body JSON

Một HTTP response có thể được mô tả qua các phần sau:

| Thành phần | Ví dụ | Điều consumer có thể phụ thuộc |
|---|---|---|
| Status code | 200, 201, 202, 204, 404, 409, 422, 429, 503 | Nhánh xử lý thành công, retry, lỗi nghiệp vụ |
| Headers | Content-Type, Location, ETag, Retry-After | Cách giải mã, điều hướng, cache, retry |
| Body thành công | JSON OrderDto | Tên field, kiểu dữ liệu, giá trị nghiệp vụ |
| Body lỗi | Problem Details hoặc error envelope riêng | Error code, message, field errors, correlation |
| Content negotiation | application/json, application/problem+json | Serializer/deserializer được chọn |
| Semantics | Idempotency, retry-after, conditional request | Cách consumer gọi lại hoặc xử lý kết quả |

Một ví dụ response thành công:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-42
ETag: "order-v7"

{
  "orderId": "ORD-42",
  "status": "CREATED"
}
~~~

Và response lỗi:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-confirmed",
  "title": "Order cannot be confirmed",
  "status": 409,
  "detail": "The order has already been confirmed.",
  "code": "ORDER_ALREADY_CONFIRMED"
}
~~~

Consumer có thể không quan tâm tất cả các header hay mọi field trong body. Contract nên ghi lại **những gì consumer thật sự cần để hoạt động**, thay vì khóa toàn bộ implementation một cách không cần thiết. Tuy nhiên, nếu consumer dùng status để rẽ nhánh hoặc đọc Retry-After để điều chỉnh retry, phần đó là contract quan trọng dù nó không nằm trong JSON body.

### 1.1. Phân biệt syntax và semantics

Hai response có thể cùng cấu trúc JSON nhưng khác ngữ nghĩa:

- 200 + body order: request thành công.
- 202 + body operation: request được chấp nhận xử lý bất đồng bộ, chưa có nghĩa hoàn tất.
- 204: thành công nhưng không có response body.
- 404: tài nguyên không được tìm thấy, hoặc API chủ ý che giấu sự tồn tại.
- 409: xung đột với trạng thái hiện tại của tài nguyên.
- 422: request hiểu được về cú pháp nhưng không thỏa quy tắc nghiệp vụ/validation theo quy ước API.
- 429: bị giới hạn tốc độ; Retry-After có thể hướng dẫn thời gian thử lại.
- 503: dịch vụ tạm thời không sẵn sàng; retry cần theo policy và khả năng idempotency.

Không được đổi 202 thành 200 chỉ vì “cả hai đều là 2xx”. Consumer có thể đang chờ polling operation khi nhận 202; 200 có thể khiến nó hiểu rằng công việc đã hoàn thành. Tương tự, 404 và 403 có thể có chủ ý bảo mật khác nhau. **Nhóm mã 2xx/4xx/5xx không đủ để mô tả contract.**

## 2. Khi nào thay đổi status code là breaking change?

Mã trạng thái là một phần trực tiếp của HTTP response. Nếu consumer contract yêu cầu status chính xác, provider đổi status có thể làm Pact hoặc generated provider test thất bại ngay cả khi body không đổi.

| Trước | Sau | Rủi ro với consumer |
|---|---|---|
| 200 OK | 202 Accepted | Consumer có thể hiểu nhầm tác vụ đã hoàn thành |
| 200 OK | 204 No Content | Client cố deserialize body nhưng không còn body |
| 201 Created | 200 OK | Consumer có thể cần Location hoặc semantics tài nguyên mới được tạo |
| 404 Not Found | 200 OK + error body | Consumer chỉ kiểm tra status có thể coi lỗi là thành công |
| 404 Not Found | 403 Forbidden | Thay đổi semantics quyền truy cập và nhánh xử lý |
| 400 Bad Request | 422 Unprocessable Content | Consumer có thể map status cụ thể sang lỗi validation khác |
| 409 Conflict | 400 Bad Request | Consumer mất khả năng phân biệt xung đột trạng thái với request sai |
| 429 Too Many Requests | 503 Service Unavailable | Retry policy, metrics và circuit breaker có thể khác |
| 503 Service Unavailable | 500 Internal Server Error | Consumer có thể không retry lỗi 500 hoặc phân loại sự cố khác |

Bảng là đánh giá rủi ro, không khẳng định mọi consumer đều bị phá vỡ. Một consumer có thể chấp nhận một tập status bằng matcher hoặc code xử lý tổng quát; consumer khác có thể phụ thuộc chính xác một status. **Contract test phải phản ánh điều consumer cần**, không chỉ đánh dấu tất cả status thay đổi là luôn breaking hoặc luôn safe.

### 2.1. Ví dụ consumer phụ thuộc status

Giả sử checkout-service gọi order-service:

~~~java
Mono<OrderView> getOrder(String id) {
    return webClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .bodyToMono(OrderView.class);
}
~~~

Đoạn code này xử lý 2xx theo cấu hình mặc định của WebClient và chuyển các status 4xx/5xx thành lỗi; nó chưa phân biệt chi tiết 404 với 409. Nếu consumer cần hành vi khác nhau theo status, phải xử lý tường minh, ví dụ:

~~~java
Mono<OrderView> getOrder(String id) {
    return webClient.get()
        .uri("/v1/orders/{id}", id)
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(OrderView.class);
            }
            if (response.statusCode().value() == 404) {
                return Mono.error(new OrderNotFoundException(id));
            }
            if (response.statusCode().value() == 409) {
                return response.bodyToMono(ApiProblem.class)
                    .flatMap(problem -> Mono.error(
                        new OrderConflictException(problem.code())));
            }
            return response.createException().flatMap(Mono::error);
        });
}
~~~

Ví dụ rút gọn; các exception và DTO là code của ứng dụng. Khi consumer phân nhánh như vậy, status 404 và 409 là **đầu vào logic**, do đó thay đổi chúng cần được xem xét như thay đổi contract.

### 2.2. Status code exact matcher hay tập status?

Với Pact, một response interaction thông thường khai báo status cụ thể, ví dụ 200 hoặc 404. Nếu consumer chấp nhận nhiều status và có logic cho từng status, nên mô tả các interaction riêng biệt cho những tình huống có ý nghĩa. Không nên nới kiểm tra status một cách mơ hồ chỉ để một provider response bất kỳ được pass.

Một interaction cho đơn tồn tại và một interaction cho đơn không tồn tại:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact existingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-42 exists")
        .uponReceiving("a request for an existing order")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("orderId", "ORD-42")
            .stringValue("status", "PAID"))
        .toPact();
}
~~~

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("a request for a missing order")
        .path("/v1/orders/ORD-404")
        .method("GET")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringType("title", "Order not found")
            .integerType("status", 404)
            .stringValue("code", "ORDER_NOT_FOUND"))
        .toPact();
}
~~~

Ví dụ dùng Pact JVM DSL minh họa; imports và cách khai báo nhiều @Pact methods tùy JUnit integration/version. Mục tiêu là làm rõ rằng **404 là một response contract độc lập**, không phải chỉ là body lỗi phụ của interaction 200.

## 3. Header là một phần contract, dù thường bị bỏ quên

Header có thể điều khiển cách consumer giải mã, xác thực, cache, retry hoặc theo dõi request. Thay đổi header cần được đánh giá theo ý nghĩa, không chỉ theo tên.

| Header | Vai trò | Ví dụ thay đổi có thể gây breaking |
|---|---|---|
| Content-Type | Chọn định dạng body | application/json → application/problem+json mà client chỉ có JSON DTO decoder |
| Location | Định vị resource mới hoặc operation | Bỏ header sau 201 khiến consumer không biết URI vừa tạo |
| Retry-After | Hướng dẫn thời điểm retry | Bỏ header trong 429/503 khiến consumer mất policy server chỉ định |
| ETag | Validator cho conditional request | Đổi semantics hoặc format mà consumer dùng If-Match/If-None-Match |
| Cache-Control | Chính sách cache | Thay đổi public/private hoặc max-age có thể làm dữ liệu stale/leak |
| WWW-Authenticate | Thử thách xác thực | Bỏ challenge hoặc đổi scheme làm client không thể xác thực lại |
| Deprecation / Sunset | Thông báo vòng đời API | Thay đổi cách consumer đọc cảnh báo ngừng hỗ trợ |
| X-Correlation-ID hoặc traceparent | Liên kết log/trace | Bỏ correlation ID có thể phá khả năng truy vết nếu consumer yêu cầu |

### 3.1. Header names và header values

Tên HTTP header không phân biệt chữ hoa/chữ thường theo HTTP semantics. `Content-Type` và `content-type` là cùng tên header. Nhưng **giá trị header** có quy tắc riêng; không phải giá trị nào cũng được coi như nhau.

Ví dụ:

~~~http
Content-Type: application/json
~~~

và

~~~http
Content-Type: application/problem+json
~~~

không phải hai cách viết khác nhau của cùng một media type. Consumer có thể chọn decoder theo Content-Type, nên đổi media type là thay đổi đáng kể.

Đối với Pact, cần kiểm tra matcher được khai báo cho header và cách verifier so khớp giá trị. Không nên dựa vào khác biệt chữ hoa/chữ thường của header name để tạo contract mới; hãy tập trung vào **giá trị và semantics**. Với các header chứa token, timestamp hoặc ID động, có thể cần matcher theo kiểu/format thay vì exact value.

### 3.2. Content-Type: thay đổi nhỏ về header, thay đổi lớn về cách đọc body

Một response JSON có thể được gửi dưới application/json hoặc application/problem+json. Cả hai có thể chứa JSON syntax, nhưng consumer framework không nhất thiết map chúng vào cùng DTO hoặc cùng nhánh xử lý.

Ví dụ:

~~~java
webClient.get()
    .uri("/v1/orders/{id}", id)
    .retrieve()
    .bodyToMono(OrderView.class);
~~~

Nếu provider trả error body theo Problem Details nhưng consumer chỉ có DTO OrderView, việc decode có thể lỗi hoặc mất thông tin. Consumer nên có handler tương ứng với status và media type của lỗi.

### 3.3. Location và 201 Created

Khi tạo resource:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-42
Content-Type: application/json
~~~

Consumer có thể dùng Location để truy xuất resource mới. Nếu provider đổi 201 thành 200 và bỏ Location, dù body vẫn chứa orderId, consumer đang dựa vào header sẽ bị phá vỡ. Nếu consumer không dùng Location và contract không yêu cầu nó, việc thêm một Location header thường là thay đổi bổ sung an toàn hơn.

### 3.4. Retry-After và status 429/503

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
~~~

Consumer có thể chờ trước khi thử lại. Nếu provider bỏ Retry-After hoặc đổi định dạng giá trị mà client parser không hỗ trợ, hành vi retry có thể trở nên quá sớm hoặc không giới hạn. Cần quyết định rõ API hỗ trợ dạng delay-seconds, HTTP-date hay cả hai theo chuẩn và khả năng client.

### 3.5. Không contract hóa mọi header hạ tầng

Một số header do proxy, gateway, load balancer hoặc server tự sinh: Server, Date, Via, một số trace headers. Nếu consumer không phụ thuộc vào chúng, không nên khóa exact value trong Pact. Điều đó khiến contract dễ fail do môi trường dù API vẫn tương thích.

Hãy đưa vào contract các header mà consumer **đọc, gửi lại hoặc dựa vào để ra quyết định**. Nếu header chỉ dùng nội bộ cho observability, test riêng ở lớp observability hoặc integration phù hợp.

## 4. Cấu trúc lỗi là public API, không phải chi tiết nội bộ

Nhiều hệ thống chỉ viết Pact cho response thành công. Nhưng consumer thường cần xử lý lỗi có kiểm soát: đơn không tồn tại, xung đột trạng thái, dữ liệu không hợp lệ, không đủ quyền, bị giới hạn tốc độ hoặc provider tạm ngừng.

Một error contract nên xác định:

- Status code.
- Content-Type.
- Error code ổn định để consumer phân nhánh.
- Cấu trúc body và kiểu của các field.
- Những field có thể vắng mặt hoặc có giá trị null.
- Cách biểu diễn lỗi validation theo field.
- Correlation/trace identifier nếu consumer cần.
- Quy tắc không lộ thông tin nhạy cảm.

Không nên buộc consumer phân tích chuỗi message tự do để nhận diện lỗi. Message có thể thay đổi theo ngôn ngữ, nội dung hoặc cách diễn đạt; **error code ổn định** thích hợp hơn cho logic máy.

### 4.1. Dùng Problem Details

RFC 9457 định nghĩa Problem Details cho HTTP APIs, kế thừa và thay thế RFC 7807. Một response ví dụ:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/v1/orders",
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

Các thuộc tính chuẩn thường gồm type, title, status, detail và instance; các extension như code và errors do API định nghĩa. Consumer chỉ nên phụ thuộc vào những extension đã được công bố là contract. Không nên giả định mọi provider Problem Details đều có cùng field errors hoặc cùng error code.

Trong Spring Framework 6 trở lên, kiểu `ProblemDetail` hỗ trợ mô hình Problem Details; các phiên bản Spring cũ hơn có thể cần DTO/exception handler riêng. Không được ghép class hoặc API Spring 6 vào dự án Spring 5 mà không nâng cấp tương ứng.

### 4.2. Error envelope riêng

Một số API đã có envelope:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order was not found",
    "correlationId": "trace-91"
  }
}
~~~

Đây cũng là một contract hợp lệ nếu được quản lý ổn định. Nhưng cần tránh đổi cấu trúc từ:

~~~json
{ "error": { "code": "ORDER_NOT_FOUND" } }
~~~

sang:

~~~json
{ "code": "ORDER_NOT_FOUND" }
~~~

mà không có kế hoạch tương thích. Consumer đang deserialize vào `ErrorResponse.error.code` sẽ không còn đọc được dữ liệu.

### 4.3. Error code ổn định, message có thể thay đổi

Thiết kế khuyến nghị:

| Field | Tính ổn định mong muốn | Consumer có nên phân nhánh? |
|---|---|---|
| status | Theo semantics HTTP | Có, khi API quy định |
| code | Ổn định, machine-readable | Có |
| title | Ngắn, có thể thay đổi có kiểm soát | Thường không |
| detail/message | Dành cho con người, có thể bản địa hóa | Không nên |
| field | Tên field public trong validation | Có thể, nếu client hiển thị lỗi theo field |
| correlationId | Động theo request | Chỉ dùng để truy vết, không phân nhánh nghiệp vụ |
| type | URI định danh loại problem | Có thể dùng nếu được quy định ổn định |

Không dùng message như `"Order not found"` làm khóa logic nếu đã có `ORDER_NOT_FOUND`. Thay câu chữ không nên trở thành breaking change nếu consumer chỉ cần code; ngược lại, đổi error code có thể phá vỡ consumer dù message giữ nguyên.

## 5. Tiến hóa error contract theo chiến lược expand-and-contract

Một thay đổi lớn như đổi error envelope cần được triển khai theo giai đoạn.

Giả sử API cũ:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order was not found"
  }
}
~~~

API mới muốn dùng Problem Details:

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "code": "ORDER_NOT_FOUND"
}
~~~

Không nên đổi ngay response cũ sang response mới nếu consumer đang chạy chỉ hiểu envelope cũ.

Một lộ trình:

1. **Inventory:** tìm consumer nào parse error.code, error.message, status và Content-Type.
2. **Expand:** provider bổ sung cơ chế mới mà vẫn duy trì response cũ hoặc cung cấp versioned endpoint/negotiation.
3. **Consumer migration:** cập nhật consumer để hiểu cả dạng cũ và mới, có test cho hai response.
4. **Publish contract:** consumer test mới sinh pact thể hiện các dạng response cần hỗ trợ.
5. **Provider verification:** verify pact của các consumer version đang triển khai và các version mới cần rollout.
6. **Deploy provider:** giữ tương thích với consumer cũ trong thời gian chuyển tiếp.
7. **Deploy consumer:** chỉ sau khi provider mới sẵn sàng và can-i-deploy có bằng chứng phù hợp.
8. **Observe:** theo dõi traffic/error handling để biết consumer cũ còn sử dụng không.
9. **Contract:** bỏ dạng cũ sau khi các consumer đã chuyển đổi và không còn version cần hỗ trợ.

~~~mermaid
flowchart LR
  A["Provider v1<br/>error envelope cũ"] --> B["Expand<br/>hỗ trợ dạng mới, giữ dạng cũ"]
  B --> C["Consumer migration<br/>đọc được hai dạng"]
  C --> D["Provider + consumer<br/>đã verify và deploy"]
  D --> E["Contract<br/>loại bỏ dạng cũ"]
~~~

Cần xác định cách provider chọn dạng lỗi trong thời gian chuyển tiếp: API version, Accept header, endpoint version hoặc rollout có kiểm soát. Đừng gửi hai cấu trúc lẫn lộn mà không có quy tắc xác định. Nếu media type đổi, content negotiation cần được thiết kế rõ.

## 6. Thay đổi status code: phân loại tương thích và cách rollout

Một thay đổi status code thường đòi hỏi consumer hiểu cả semantics mới và cũ trong một khoảng chuyển đổi, hoặc phát hành API version mới.

### 6.1. Chuyển 200 sang 202

**Trước:**

~~~http
POST /v1/reports
HTTP/1.1 200 OK

{ "reportId": "R-42", "status": "READY" }
~~~

**Sau:**

~~~http
POST /v1/reports
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-42
Retry-After: 3

{ "operationId": "OP-42", "status": "PENDING" }
~~~

Đây không chỉ là đổi mã. API chuyển từ kết quả hoàn tất sang xử lý bất đồng bộ. Consumer cần hiểu operationId, polling Location, Retry-After và trạng thái pending. Cách an toàn là thêm operation flow hoặc endpoint version mới, cập nhật consumer và rollout theo thứ tự; không thay 200 bằng 202 mà giữ nguyên body rồi mong client hiểu.

### 6.2. Chuyển 404 sang 204

Một số API dùng 404 khi không có dữ liệu; API khác dùng 204 cho collection rỗng. Hai semantics khác nhau:

- `GET /orders/ORD-404`: tài nguyên đơn lẻ không tồn tại → 404.
- `GET /orders?customer=C1`: collection hợp lệ nhưng không có phần tử → 200 với array rỗng hoặc 204 tùy contract.

Không nên thay status theo ý thích mà không phân biệt resource và collection. Consumer có thể dùng 404 để hiển thị “không tìm thấy” hoặc kích hoạt luồng tạo mới.

### 6.3. Chuyển 400 sang 422

Nếu API trước đây trả 400 cho mọi lỗi validation, sau đó tách 400 (syntax/parse) và 422 (semantic validation), consumer có thể cần cập nhật mapping. Một số client xử lý tất cả 4xx giống nhau; client khác chỉ hiển thị lỗi field khi nhận 422. Cần test từng response quan trọng, không chỉ một happy path.

### 6.4. Chuyển 409 sang 200 kèm trạng thái nghiệp vụ

Ví dụ provider đổi duplicate confirmation từ 409 thành 200 với body `alreadyConfirmed=true`. Đây có thể là thiết kế idempotent hợp lý, nhưng consumer cũ có thể đang bắt exception 409 để hiển thị xung đột. Cần định nghĩa semantics mới và triển khai theo version/consumer migration; không thể gọi là non-breaking chỉ vì 200 thuộc nhóm thành công.

## 7. Thay đổi header: thêm thường an toàn hơn xóa hoặc đổi semantics

### 7.1. Bổ sung header tùy chọn

Thêm một header mới mà consumer cũ bỏ qua thường có khả năng tương thích tốt:

~~~http
X-API-Revision: 3
~~~

Nhưng nếu consumer có HTTP intermediary hoặc policy strict chỉ chấp nhận danh sách header cố định, thêm header vẫn có thể ảnh hưởng. Contract test chỉ nên ràng buộc header consumer dùng.

### 7.2. Xóa header consumer đang dùng

Nếu consumer đọc `Location` sau 201, bỏ header là breaking. Nếu consumer đọc `Retry-After` sau 429, bỏ header thay đổi retry behavior. Nếu consumer cần `ETag` để gửi If-Match, bỏ hoặc thay semantics có thể phá vỡ optimistic concurrency.

### 7.3. Đổi Content-Type

Đổi application/json sang application/problem+json hoặc một vendor media type cần đánh giá decoder của consumer. Nếu muốn nâng định dạng, có thể hỗ trợ cả hai media types trong giai đoạn chuyển đổi qua Accept negotiation.

### 7.4. Đổi header thành body field hoặc ngược lại

Chuyển correlation ID từ header sang JSON body không tự động tương thích. Consumer có thể lấy ID từ response header để gắn log hoặc truyền tiếp. Nếu cần thay, có thể tạm thời cung cấp cả hai và bỏ một dạng sau khi consumer migration hoàn tất.

### 7.5. Thay giá trị header động

Một số header có timestamp, token hoặc correlation ID. Contract không nên exact-match giá trị mẫu nếu nó phải thay đổi theo request. Dùng matcher theo kiểu/format nếu consumer chỉ cần cú pháp; nếu consumer cần một giá trị quan hệ với request, thiết kế assertion/contract cho quan hệ ấy. Tránh lưu token thật hoặc dữ liệu nhạy cảm vào Pact artifact.

## 8. Pact: viết contract cho status, headers và error body

Pact HTTP interaction có thể mô tả status, headers và body. Ví dụ consumer cần 404 Problem Details:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    PactDslJsonBody error = new PactDslJsonBody()
        .stringType("type",
            "https://api.example.com/problems/order-not-found")
        .stringType("title", "Order not found")
        .integerValue("status", 404)
        .stringValue("code", "ORDER_NOT_FOUND");

    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("a request for an order that does not exist")
        .method("GET")
        .path("/v1/orders/ORD-404")
        .willRespondWith()
        .status(404)
        .headers(Map.of(
            "Content-Type", "application/problem+json"))
        .body(error)
        .toPact();
}
~~~

Mẫu sử dụng Pact JVM DSL; tên builder/annotation và matcher có thể khác theo version. Consumer test phải gọi **HTTP client thật** tới Pact mock server và assert cách client chuyển 404/error body thành kết quả ứng dụng. Việc khai báo DSL một mình chưa chứng minh client xử lý đúng.

### 8.1. Matcher nào nên exact, matcher nào nên theo kiểu?

| Thành phần | Matcher thường phù hợp | Lý do |
|---|---|---|
| Status 404 | Exact | Consumer phân biệt missing resource |
| Content-Type application/problem+json | Exact hoặc matcher phù hợp media type | Client cần decoder đúng |
| code ORDER_NOT_FOUND | Exact | Machine-readable business error |
| title | Type/string nếu consumer không phụ thuộc câu chữ | Cho phép chỉnh sửa văn phong |
| detail | Type/string nếu chỉ hiển thị | Có thể thay đổi/lokal hóa |
| correlationId | Type/format | Giá trị mỗi request khác nhau |
| errors[].field | Type/exact tùy client | Consumer có thể dùng tên field để hiển thị |
| errors[].code | Exact nếu consumer map lỗi | Là contract machine-readable |

Không nới tất cả field thành string matcher. Nếu code lỗi là tín hiệu nghiệp vụ, matcher phải bảo vệ giá trị cụ thể. Ngược lại, exact-match timestamp hoặc correlation ID thường khiến pact không ổn định.

### 8.2. Header matching cần có chủ đích

Ví dụ:

~~~java
.headers(Map.of(
    "Content-Type", "application/problem+json",
    "Retry-After", "30"))
~~~

Chỉ đưa Retry-After vào interaction nếu consumer dựa vào nó. Nếu giá trị có thể thay đổi, dùng matcher thích hợp theo Pact version thay vì exact "30". Header name trong HTTP không phân biệt hoa/thường; không tạo interaction riêng chỉ vì Content-Type được viết khác capitalization.

### 8.3. Provider verification cần provider state riêng cho lỗi

Pact provider test phải chuẩn bị state để response lỗi thực sự được tạo từ provider:

~~~java
@State("order ORD-404 does not exist")
void orderIsAbsent() {
    fixture.ensureOrderAbsent("ORD-404");
}
~~~

Nếu test chỉ mock controller trả 404 mà không chạy error handler/serialization production thuộc phạm vi muốn kiểm tra, có thể bỏ sót lỗi cấu trúc body hoặc header. Fixture phải tạo tình huống đủ để provider đi qua đường xử lý lỗi thật.

## 9. Spring Cloud Contract: mô tả status, headers và error response

SCC có thể mô tả HTTP response trong Groovy/YAML contract và sinh provider tests/stubs. Ví dụ Groovy DSL minh họa:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Missing order returns problem details"

    request {
        method GET()
        url "/v1/orders/ORD-404"
    }

    response {
        status NOT_FOUND()
        headers {
            contentType("application/problem+json")
        }
        body(
            type: "https://api.example.com/problems/order-not-found",
            title: "Order not found",
            status: 404,
            code: "ORDER_NOT_FOUND"
        )
    }
}
~~~

Đây là contract mẫu; cú pháp status/header/body cần kiểm tra với SCC version và DSL đang dùng. Provider generated test sẽ kiểm tra implementation theo test mode/base class đã cấu hình. Stub sinh ra sẽ phản hồi 404 và Problem Details theo contract.

Một contract khác cho 429:

~~~groovy
Contract.make {
    description "Rate limited response tells consumer when to retry"

    request {
        method GET()
        url "/v1/orders"
    }

    response {
        status TOO_MANY_REQUESTS()
        headers {
            header("Retry-After", "30")
            contentType("application/problem+json")
        }
        body(
            status: 429,
            code: "RATE_LIMITED"
        )
    }
}
~~~

Cần bảo đảm provider thực sự phát header theo đúng policy và consumer hiểu semantics. Stub chỉ mô phỏng response; generated provider test mới kiểm tra provider implementation.

## 10. Chuẩn hóa error handling trong Spring

Một ứng dụng Spring MVC có thể dùng `@RestControllerAdvice` để ánh xạ exception thành response nhất quán. Ví dụ minh họa với Spring Framework 6+:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order does not exist.");

        problem.setType(URI.create(
            "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity
            .status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
~~~

Đoạn này minh họa cách dùng ProblemDetail của Spring Framework 6+; import, serialization và cách thêm extension property cần theo phiên bản. Với Spring 5, có thể dùng DTO error envelope riêng và trả ResponseEntity tương ứng.

Điều contract cần bảo vệ là **response quan sát được qua HTTP**:

- Status 404.
- Content-Type application/problem+json.
- type/title/status/code theo semantics đã công bố.

Không nên contract hóa tên exception Java như OrderNotFoundException; đó là implementation. Consumer không cần biết provider dùng exception class nào.

### 10.1. Không để error response rò rỉ nội bộ

Không trả stack trace, SQL, tên bảng, connection string, secret, nội dung token hoặc exception message nội bộ. Error contract nên dùng mã lỗi công khai và detail an toàn. Nếu correlation ID cần để hỗ trợ điều tra, dùng một identifier không chứa bí mật và tránh đưa trace data nhạy cảm vào Pact fixtures.

### 10.2. Giữ một nguồn mapping status/error code

Nếu nhiều controller tự map exception, có thể xảy ra cùng lỗi nghiệp vụ nhưng endpoint trả status hoặc code khác nhau. Một exception handler hoặc error mapper tập trung giúp giảm drift. Tuy nhiên, không nên ép tất cả lỗi về một status 400/500 chung nếu consumer cần phân biệt loại lỗi.

## 11. Thêm field lỗi mà không phá consumer cũ

Bổ sung field thường có khả năng tương thích cao hơn xóa/đổi field, nhưng không phải luôn luôn. Cần xem consumer deserializer và matcher:

- Jackson mặc định có thể bỏ qua unknown fields trong một số cấu hình, nhưng ứng dụng có thể bật fail-on-unknown.
- Consumer dùng record/constructor hoặc schema strict có thể phản ứng khác.
- Pact matching thường kiểm tra những field expected và matcher liên quan; extra fields trong object không nhất thiết làm mismatch theo mặc định, nhưng đừng dựa vào giả định nếu có strict matching/plugin.
- Field mới có thể được gửi dưới dạng null/empty và thay đổi semantics.

Ví dụ envelope cũ:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found"
}
~~~

Bổ sung correlationId:

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found",
  "correlationId": "trace-91"
}
~~~

Nếu consumer không strict và không phụ thuộc schema đóng, thêm field thường là additive. Nhưng trước khi rollout, kiểm tra consumer Pact và deserializer thật. Nếu consumer cũ strict, có thể cần API version hoặc content negotiation.

## 12. Xóa hoặc đổi tên field lỗi là breaking change điển hình

Ví dụ:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND"
  }
}
~~~

đổi thành:

~~~json
{
  "problem": {
    "code": "ORDER_NOT_FOUND"
  }
}
~~~

Consumer đọc `error.code` sẽ không còn dữ liệu. Cùng giá trị code không cứu được contract vì đường dẫn field đã đổi.

Một kế hoạch an toàn:

1. Bổ sung field mới `problem` trong khi vẫn giữ `error`.
2. Cập nhật consumer để ưu tiên `problem` và fallback `error`.
3. Publish pact mới thể hiện consumer hỗ trợ cấu trúc mới.
4. Provider verify các consumer versions đang deployed và version mới.
5. Deploy provider duy trì cả hai cấu trúc trong giai đoạn chuyển đổi.
6. Deploy consumer mới, theo dõi traffic và version cũ.
7. Khi không còn consumer cần `error`, bỏ field cũ trong một thay đổi có kế hoạch.

Nếu không thể trả cả hai cấu trúc cùng lúc, cân nhắc API versioning hoặc media type versioning. Không thay đổi âm thầm rồi chỉ cập nhật stub; provider production phải thật sự theo contract mới.

## 13. Versioning và content negotiation

Có một số chiến lược để tiến hóa response:

| Chiến lược | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Additive response | Thêm field/header mới, giữ semantics cũ | Thay đổi tương thích và consumer cũ bỏ qua phần mới |
| API version path | /v1 và /v2 có contract riêng | Thay đổi status/body semantics lớn |
| Media type versioning | Accept chọn representation | Consumer có thể thương lượng định dạng |
| Feature/compatibility flag | Bật response mới cho nhóm consumer cụ thể | Rollout kiểm soát, cần governance rõ |
| Expand-and-contract | Cung cấp hai dạng trong giai đoạn chuyển tiếp rồi bỏ dạng cũ | Migration nhiều consumer |
| Consumer-specific endpoint | Phân biệt contract theo use case | Chỉ khi khác biệt có lý do nghiệp vụ rõ |

Không dùng feature flag như cách che giấu response không ổn định. Nếu cùng một application version trả hai contract khác nhau theo cấu hình, test và deployment phải ghi nhận điều kiện flag. Nếu không, Pact verification có thể pass ở cấu hình test nhưng production trả response khác.

### 13.1. Đổi status code thường cần version hoặc dual behavior

Khác với việc thêm một field tùy chọn, đổi 200 thành 202 làm thay đổi semantics của thao tác. Có thể giữ endpoint cũ và tạo endpoint/representation mới, hoặc consumer gửi Accept header/feature flag được quản lý. Tránh trả status khác nhau ngẫu nhiên theo node hoặc thời điểm rollout mà không có cơ chế định tuyến/version rõ.

## 14. Pact Broker và CI: phát hiện breaking response changes

Một quy trình consumer-driven:

~~~mermaid
flowchart TD
  A["Consumer thay đổi client/error handling"] --> B["Pact consumer tests<br/>status + headers + body"]
  B --> C["Publish pact<br/>consumer version"]
  C --> D["Pact Broker"]
  D --> E["Provider verification<br/>provider version"]
  E --> F{"Matching pass?"}
  F -->|"No"| G["Publish failure<br/>và phân tích breaking change"]
  F -->|"Yes"| H["Publish success"]
  G --> I["Không promote bản chưa tương thích"]
  H --> J["can-i-deploy theo environment"]
  J --> K["Deploy đúng artifact đã verify"]
~~~

Ví dụ thay đổi provider bỏ Content-Type hoặc đổi 404 thành 200 có thể làm provider verification fail nếu consumer pact yêu cầu status/header cũ. Broker lưu kết quả theo participant/version; CI dùng can-i-deploy để xét các consumer/provider versions liên quan trong environment đích.

Cần phân biệt:

- **Pact publish:** consumer đã công bố kỳ vọng; không có nghĩa provider đã hỗ trợ.
- **Provider verification:** implementation của provider được chạy với pact và kết quả được công bố.
- **Deployment record:** version thực sự đã được đưa vào environment.
- **Can-I-Deploy:** quyết định dựa trên bằng chứng tương thích được ghi nhận, không tự kiểm tra runtime.

Pending pact có thể ảnh hưởng cách mismatch mới tác động đến provider build, nhưng **verification failure vẫn là failure**. Không dùng pending để biến một status/header/error contract sai thành success. Consumer mới vẫn cần bằng chứng provider hỗ trợ trước khi deploy.

## 15. Trình tự triển khai thay đổi status/header/error an toàn

Giả sử order-service muốn chuyển error envelope cũ sang Problem Details và đồng thời bổ sung Retry-After cho 429.

### Giai đoạn A — khám phá consumer

- Liệt kê consumer versions đang deployed/released.
- Tìm client nào đọc error.code, error.message, status, Content-Type hoặc Retry-After.
- Xem Pact artifacts hiện tại và provider verification history.
- Xác định consumer nào có thể bỏ qua field mới, consumer nào strict.

### Giai đoạn B — mở rộng provider

- Thêm error mapper mới hoặc hỗ trợ response version mới.
- Giữ response cũ cho consumer cũ trong thời gian migration.
- Thêm Retry-After với semantics được quy định.
- Viết SCC generated provider contracts hoặc Pact provider verification cho từng dạng response.
- Test Spring error handler, content negotiation và security behavior.

### Giai đoạn C — chuyển consumer

- Cập nhật deserializer/client để đọc Problem Details.
- Duy trì fallback cho envelope cũ nếu cần.
- Thêm Pact consumer interactions cho status, header và body mới.
- Publish pact với application version/branch bất biến.

### Giai đoạn D — xác minh và triển khai

- Provider verification với pact của consumer đang deployed và pact mới.
- Xem mismatch nào là regression, mismatch nào là nhu cầu mới.
- Dùng can-i-deploy cho environment đích.
- Deploy provider tương thích trước, sau đó deploy consumer mới.
- Record deployment và theo dõi lỗi thực tế.

### Giai đoạn E — thu hẹp contract cũ

- Xác nhận không còn consumer version cần response cũ.
- Kiểm tra metrics/logs và deployment inventory.
- Bỏ response cũ trong release có kiểm soát.
- Xóa pact/stub cũ theo chính sách retention, không xóa bằng chứng đang cần.
- Tiếp tục giữ contract tests cho response mới.

## 16. Chẩn đoán khi Pact/SCC báo mismatch

| Dấu hiệu | Nguyên nhân thường gặp | Hướng điều tra |
|---|---|---|
| Expected 404, actual 200 | Provider đổi status hoặc exception mapping | Kiểm tra controller/advice và state fixture |
| Expected 201, actual 200 | Semantics tạo resource bị đổi | Kiểm tra Location và response contract |
| Content-Type mismatch | Converter hoặc media type đổi | Kiểm tra consumes/produces, message converter |
| Missing Location | Provider bỏ header hoặc test target không đi qua đúng handler | Kiểm tra response thực |
| Retry-After mismatch | Giá trị dynamic/format khác hoặc header không được set | Chốt format, dùng matcher phù hợp |
| Expected application/json, actual problem+json | Error handler chuyển sang Problem Details | Cập nhật consumer có kế hoạch hoặc giữ dạng cũ |
| Body field error.code missing | Envelope/Problem Details mapping đổi | Kiểm tra DTO, serializer, exception advice |
| Field mới làm consumer parse lỗi | Deserializer strict hoặc schema đóng | Test client thật và cấu hình Jackson |
| Consumer nhận 2xx nhưng không có body | Provider chuyển sang 204 | Kiểm tra consumer có gọi bodyToMono/expect body |
| Local pass, CI fail | Profile, version, dependency hoặc error handler khác | Đối chiếu Spring config và artifact |
| Pact pass nhưng consumer production vẫn lỗi | Contract thiếu header/status/error path mà client dùng | Bổ sung interaction phản ánh client behavior |
| SCC generated test không chạy | Plugin lifecycle hoặc test mode sai | Kiểm tra generated source và test count |

Không nên sửa Pact matcher để che mismatch trước khi xác định **consumer thực sự cần gì**. Nếu consumer đang dựa vào 404 để kích hoạt luồng tạo mới, đổi sang 200 sẽ là thay đổi behavior; nới matcher status không giải quyết logic.

## 17. Bài tập thực hành: đổi error envelope

API hiện tại:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json
~~~

~~~json
{
  "error": {
    "code": "CUSTOMER_NOT_FOUND",
    "message": "Customer was not found"
  }
}
~~~

API mục tiêu:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
~~~

~~~json
{
  "type": "https://api.example.com/problems/customer-not-found",
  "title": "Customer not found",
  "status": 404,
  "code": "CUSTOMER_NOT_FOUND"
}
~~~

Consumer hiện có:

~~~java
record LegacyError(
    String code,
    String message
) {}

record LegacyErrorEnvelope(
    LegacyError error
) {}
~~~

Câu hỏi:

1. Status code có đổi không? Không, vẫn 404.
2. Content-Type có đổi không? Có; consumer có thể cần decoder tương ứng.
3. Cấu trúc body có đổi không? Có; `error.code` chuyển thành `code`.
4. Consumer cũ có tiếp tục deserialize không? Không nhất thiết; nó mong một field error lồng bên trong.
5. Chỉ cập nhật stub có đủ không? Không; provider thật phải hỗ trợ và consumer code phải được cập nhật.
6. Cách rollout an toàn? Expand response hoặc version endpoint/media type, migrate consumer, verify và deploy theo thứ tự.

Bài tập tiếp theo: provider đổi 429 response từ `Retry-After: 30` sang một HTTP-date. Consumer parser chỉ hỗ trợ số giây. Đây là thay đổi ở header semantics dù status và body không đổi; contract/test phải thể hiện định dạng thực mà client hiểu.

## 18. Checklist review thay đổi response contract

- [ ] Status code mới giữ nguyên semantics nghiệp vụ hay thay đổi luồng xử lý?
- [ ] Consumer có phân nhánh theo status cụ thể không?
- [ ] 2xx mới có làm thay đổi kỳ vọng body/completion không?
- [ ] Content-Type có thay đổi media type hoặc decoder không?
- [ ] Location, ETag, Retry-After, WWW-Authenticate có bị thêm/xóa/đổi semantics không?
- [ ] Header động có matcher theo kiểu/format thay vì exact value không?
- [ ] Error code ổn định và machine-readable chưa?
- [ ] Message/title/detail có bị consumer dùng nhầm làm logic key không?
- [ ] Body lỗi có thay đổi field path, type, optionality hoặc nullability không?
- [ ] Có lộ stack trace, SQL, secret hoặc dữ liệu nhạy cảm trong lỗi không?
- [ ] Pact consumer test gọi HTTP client thật và kiểm tra cả error path chưa?
- [ ] Provider verification có chuẩn bị state để tạo đúng lỗi thật chưa?
- [ ] SCC contract/generated test có kiểm tra status, headers và error body chưa?
- [ ] Có kiểm tra các consumer versions đang deployed/released không?
- [ ] Thay đổi breaking có chiến lược expand-and-contract/API versioning không?
- [ ] Provider/consumer versions và artifact identities được công bố chính xác?
- [ ] Can-I-Deploy được chạy cho đúng environment trước khi rollout?
- [ ] Deployment records phản ánh đúng version sau rollout/rollback?
- [ ] Có test riêng cho semantics ngoài contract như retry, cache, auth và delivery khi cần?

## 19. Liên hệ với Spring Cloud Contract

Spring Cloud Contract và Pact đều có thể bảo vệ status/header/body, nhưng nguồn contract và quy trình sinh test khác nhau:

| Khía cạnh | Pact | Spring Cloud Contract |
|---|---|---|
| Nguồn kỳ vọng | Consumer Pact test | Groovy/YAML contract DSL |
| Provider test | Pact verifier đọc pact | Maven/Gradle plugin sinh provider tests |
| Status/header/error | Response interaction matcher | Response block trong DSL |
| Consumer test | Pact mock server + client thật | Stub Runner + client thật |
| Version/deployment | Pact Broker participant versions và Matrix | Contract/stub artifact version và CI governance |

Trong SCC, contract source có thể mô tả 404 và application/problem+json; plugin sinh provider test và stub. Consumer dùng Stub Runner để kiểm tra client. Generated test pass chỉ chứng minh provider đáp ứng contract được chọn, không thay thế deployment compatibility, smoke/security hoặc migration tests.

Không dùng SCC DSL để giả định Pact Broker hiểu cùng một artifact, và không coi một SCC stub artifact tự động có verification record trong Pact Broker. Nếu dùng cả hai, mỗi tích hợp cần nguồn contract và bằng chứng version riêng.

## 20. Tài liệu tham khảo chính thức

- [Pact documentation — HTTP interactions](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact documentation — Matching rules](https://docs.pact.io/getting_started/matching)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)

**Kết luận:** Status code, header và cấu trúc lỗi đều là thành phần của HTTP contract khi consumer dựa vào chúng. Đổi 200 thành 202, bỏ Location, thay Content-Type hoặc chuyển error.code sang một đường dẫn khác có thể phá vỡ tích hợp dù URL và method giữ nguyên. Hãy mô tả chính xác những gì consumer sử dụng bằng Pact hoặc Spring Cloud Contract, kiểm tra provider bằng implementation thật, triển khai thay đổi breaking theo expand-and-contract và dùng Pact Broker/CI để bảo vệ các consumer versions đang chạy. Contract test chỉ hữu ích khi status, header và error body phản ánh đúng hành vi client; một response JSON thành công đơn lẻ không đủ đại diện cho API.

