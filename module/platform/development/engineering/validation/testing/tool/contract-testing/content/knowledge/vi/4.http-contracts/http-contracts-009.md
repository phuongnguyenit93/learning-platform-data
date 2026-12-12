# Cấu trúc lỗi, mã lỗi và thông tin consumer cần đọc

Khi một HTTP API trả lỗi, consumer không chỉ cần biết “request thất bại”. Nó còn phải quyết định **nên sửa dữ liệu đầu vào, yêu cầu người dùng đăng nhập, thử lại sau, xử lý xung đột hay dừng quy trình**. Hai response cùng mã `409 Conflict` có thể dẫn đến hành động khác nhau nếu một response nghĩa là hết hàng, còn response kia là khóa idempotency đã được dùng cho nội dung khác.

Trong hệ thống Java/Spring, **kiểm thử hợp đồng (contract testing)** cần kiểm tra phần lỗi với cùng mức nghiêm túc như phần thành công. Pact giúp consumer mô tả response lỗi mà mã ứng dụng thực sự phụ thuộc rồi xác minh trên provider; Pact Broker liên kết hợp đồng và kết quả xác minh theo phiên bản; Spring Cloud Contract có thể sinh test provider và stub chứa response lỗi. Mục tiêu là một giao diện lỗi đủ ổn định để consumer xử lý chính xác, đồng thời không làm rò rỉ thông tin nội bộ của provider.

## 1. Lỗi HTTP cũng là một phần hợp đồng

Giả sử Order Service gọi Inventory Service để giữ hai sản phẩm:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: order-451-reserve

{"sku":"SKU-451","quantity":2}
```

Nếu tồn kho không đủ, provider có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "The requested quantity is not available.",
  "instance": "/problem-occurrences/occ-7a1",
  "code": "INSUFFICIENT_STOCK",
  "traceId": "trace-7a1"
}
```

Trong tình huống này, consumer nên kiểm tra **HTTP status** để phân loại mức lỗi, rồi đọc **`code` ổn định** để biết chính xác “không đủ hàng” và có thể hiển thị lựa chọn giảm số lượng. `traceId` hữu ích để đối chiếu log khi hỗ trợ sự cố. Consumer không nên dựa vào chuỗi tiếng Anh trong `detail` để quyết định nhánh xử lý: thông điệp này có thể được viết lại hoặc dịch sang ngôn ngữ khác mà ý nghĩa nghiệp vụ không thay đổi.

Phân biệt ba lớp:

| Lớp | Chứa thông tin gì? | Consumer dùng để làm gì? |
|---|---|---|
| HTTP status | Kết quả ở cấp giao thức, ví dụ `400`, `401`, `409`, `429`, `503` | Phân loại lỗi và áp dụng chính sách chung |
| Mã lỗi nghiệp vụ/máy đọc | Mã ổn định như `INSUFFICIENT_STOCK`, `INVALID_QUANTITY` | Chọn nhánh xử lý nghiệp vụ cụ thể |
| Payload chi tiết | `detail`, `errors`, `traceId`, `instance`, thông tin bổ sung | Hiển thị thông tin phù hợp, đánh dấu trường lỗi, hỗ trợ chẩn đoán |

Không phải mọi API đều phải dùng tên field `code` hoặc cấu trúc giống ví dụ. Nhưng consumer và provider cần thống nhất **hình dạng, ý nghĩa và tính ổn định** của những field mà consumer sẽ đọc.

## 2. Thiết kế dựa trên nhu cầu thực tế của consumer

Trước khi chọn JSON schema, hãy liệt kê các quyết định mà consumer phải đưa ra sau khi nhận lỗi:

1. **Có thể sửa request không?** Nếu `quantity` âm hoặc thiếu `sku`, consumer cần biết trường nào sai và quy tắc nào bị vi phạm.
2. **Có cần hành động của người dùng không?** Với `INSUFFICIENT_STOCK`, ứng dụng có thể mời chọn số lượng thấp hơn thay vì retry tự động.
3. **Có nên làm mới phiên đăng nhập không?** Với `401`, client có thể khởi động luồng xác thực phù hợp; `403` thường thể hiện vấn đề quyền truy cập khác với chưa xác thực.
4. **Có thể thử lại không?** Với `429` hoặc `503`, client có thể áp dụng backoff và `Retry-After`, nhưng phải xét tính idempotent của thao tác.
5. **Có nên xử lý xung đột?** Với `409` hoặc `412`, client có thể yêu cầu tải lại tài nguyên hoặc cập nhật dữ liệu trước khi gửi lại.
6. **Có cần liên hệ hỗ trợ không?** Một `traceId` hoặc `instance` an toàn giúp tìm đúng log provider mà không công bố chi tiết nội bộ.
7. **Có thể tiếp tục nghiệp vụ không?** Đơn hàng không được đánh dấu hoàn tất chỉ vì HTTP request đã được gửi; consumer phải phân biệt kết quả thành công, thất bại chắc chắn và kết quả chưa xác định do timeout.

Từ các quyết định đó, hãy mô tả hợp đồng lỗi cụ thể cho từng tương tác. Cách làm này ngăn việc thêm quá nhiều field “cho đủ” mà không có consumer nào thực sự sử dụng.

## 3. Dùng Problem Details làm cấu trúc lỗi nền tảng

Đối với HTTP API, **Problem Details for HTTP APIs** là một cách chuẩn hóa response lỗi. Định dạng JSON sử dụng media type `application/problem+json` (được mô tả trong RFC 9457). Nó có các thành viên quen thuộc:

| Thành viên | Ý nghĩa | Điểm cần lưu ý |
|---|---|---|
| `type` | URI xác định **loại vấn đề** | Nên ổn định; có thể dẫn tới tài liệu. Giá trị mặc định `about:blank` dùng khi không có loại cụ thể |
| `title` | Tóm tắt ngắn, dễ đọc về loại vấn đề | Không dùng làm khóa điều khiển luồng; có thể được bản địa hóa |
| `status` | HTTP status tương ứng với vấn đề | Là bản sao mang tính thông tin trong body; HTTP status thực tế vẫn phải nhất quán |
| `detail` | Mô tả cụ thể lần xảy ra vấn đề | Có thể thay đổi theo tình huống, ngôn ngữ và chính sách bảo mật |
| `instance` | URI xác định lần xảy ra vấn đề cụ thể | Có thể dùng liên hệ với một bản ghi sự cố nếu hệ thống hỗ trợ |

Ứng dụng có thể bổ sung **extension members** như `code`, `errors`, `traceId` hoặc `retryable`. Những field mở rộng không tự có ý nghĩa tiêu chuẩn chung; khi công bố, provider phải định nghĩa ngữ nghĩa và cách consumer sử dụng chúng.

Ví dụ một lỗi validation:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-reservation",
  "title": "Invalid reservation",
  "status": 422,
  "detail": "One or more reservation fields are invalid.",
  "code": "INVALID_RESERVATION",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Quantity must be greater than zero."
    }
  ],
  "traceId": "trace-402"
}
```

`errors` là một extension do API ví dụ định nghĩa, **không phải field bắt buộc của RFC 9457**. `pointer` trong ví dụ trỏ đến vị trí trong JSON request theo dạng JSON Pointer; thông điệp trong `message` chỉ dành cho hiển thị hoặc chẩn đoán. Nếu một nhóm dùng `field` thay vì `pointer`, điều đó cũng hợp lệ nếu đã được hai phía thống nhất.

### 3.1. Nên chọn “type” hay “code” làm định danh chính?

Có hai cách thiết kế phổ biến:

- **`type` là định danh chính:** consumer phân nhánh bằng URI loại vấn đề, ví dụ `https://api.example.test/problems/insufficient-stock`; `code` là tiện ích mở rộng nếu cần.
- **`code` là định danh chính trong hệ thống:** consumer phân nhánh bằng mã máy đọc ổn định như `INSUFFICIENT_STOCK`, trong khi `type` cung cấp mô tả và tài liệu cho cùng loại lỗi.

Cả hai đều có thể hoạt động. Điều quan trọng là chọn **một quy ước nhất quán**. Không nên biến `type` thành một URI khác cho từng request, bởi như vậy consumer không còn nhận diện được *loại lỗi*. URI đặc trưng cho từng lần phát sinh, nếu cần, đặt trong `instance`.

### 3.2. Không đồng nhất JSON thông thường với Problem Details

`application/json` và `application/problem+json` là hai media type khác nhau dù payload đều có cú pháp JSON. Nếu API công bố response lỗi dưới dạng Problem Details, consumer cần hỗ trợ representation đó; khi dùng header `Accept`, nên cân nhắc cả hai loại:

```http
Accept: application/json, application/problem+json
```

Không nên mặc định mọi client gửi `Accept: application/json` cũng tuyên bố chấp nhận chính xác `application/problem+json`. Trong Spring, cần kiểm tra cấu hình message converter, exception handler và chính sách thương lượng nội dung để các lỗi vẫn có representation đã cam kết.

## 4. Chọn HTTP status theo bản chất lỗi

Mã HTTP nói về loại kết quả, không thay thế mã nghiệp vụ. Với API nhận JSON, có thể tham khảo bảng thiết kế sau:

| HTTP status | Tình huống tiêu biểu | Thông tin consumer thường cần |
|---|---|---|
| `400 Bad Request` | JSON sai cú pháp, tham số request không thể diễn giải | `code` tổng quát; có thể có vị trí lỗi an toàn |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực | Chính sách xác thực; `WWW-Authenticate` khi áp dụng |
| `403 Forbidden` | Đã nhận diện nhưng không được phép thực hiện | Mã lỗi quyền truy cập; tránh tiết lộ dữ liệu bị bảo vệ |
| `404 Not Found` | Tài nguyên không tồn tại, hoặc bị cố ý che giấu theo chính sách | Mã lỗi phù hợp; consumer tránh đoán thông tin ẩn |
| `409 Conflict` | Trạng thái tài nguyên hiện tại xung đột thao tác | Mã lỗi phân biệt hết hàng, xung đột phiên bản hay idempotency |
| `412 Precondition Failed` | Điều kiện `If-Match` hoặc precondition khác không đáp ứng | Thông tin về xung đột phiên bản và cách tải lại |
| `415 Unsupported Media Type` | Request có media type không được hỗ trợ | Cách gửi lại với `Content-Type` phù hợp |
| `422 Unprocessable Content` | Nội dung đã đọc được nhưng vi phạm quy tắc xử lý | Danh sách trường lỗi hoặc mã nghiệp vụ |
| `429 Too Many Requests` | Vượt giới hạn tần suất | Chính sách retry; `Retry-After` nếu được gửi |
| `500 Internal Server Error` | Lỗi ngoài dự kiến của provider | Mã lỗi tổng quát, trace ID; không lộ stack trace |
| `502 Bad Gateway` / `504 Gateway Timeout` | Gateway nhận lỗi từ upstream hoặc không nhận response kịp | Trạng thái chưa chắc chắn của thao tác và chính sách retry |
| `503 Service Unavailable` | Provider tạm thời không thể phục vụ | `Retry-After` nếu có, backoff và phương án dự phòng |

Bảng này là **hướng thiết kế**, không phải luật ánh xạ duy nhất cho mọi API. Ví dụ “không đủ hàng” có thể được API công bố là `409` do xung đột với trạng thái tồn kho; hệ thống khác có thể chọn một mã 4xx khác. Khi đã công bố, việc đổi mã status có thể làm consumer đang phân nhánh theo status bị hỏng.

Các trường hợp thường gây nhầm:

- `400` là lỗi cú pháp hoặc khả năng diễn giải request; `422` hữu ích khi cú pháp hợp lệ nhưng nội dung không xử lý được theo quy tắc đã công bố.
- `401` liên quan xác thực, trong khi `403` liên quan cho phép truy cập. Tên tiếng Anh “Unauthorized” của 401 dễ gây hiểu lầm.
- `409` có thể là xung đột nghiệp vụ hoặc idempotency. Hai loại này có cùng status nhưng cần mã nghiệp vụ khác nhau.
- `404` có thể được dùng để không tiết lộ sự tồn tại của tài nguyên bị bảo vệ; consumer không được dựa vào response để suy đoán quyền truy cập.
- `503` thường là vấn đề tạm thời, nhưng không có nghĩa client được phép retry vô điều kiện mọi thao tác.

## 5. Mã lỗi nghiệp vụ phải ổn định và có phạm vi rõ ràng

Khi thiết kế `code`, dùng định danh máy đọc thay vì chuỗi mô tả bằng ngôn ngữ tự nhiên. Ví dụ:

| Mã lỗi | HTTP status minh họa | Ý nghĩa và hành động consumer |
|---|---|---|
| `INVALID_QUANTITY` | 422 | Sửa số lượng; có thể đánh dấu trường quantity |
| `INSUFFICIENT_STOCK` | 409 | Không retry tức thì; hiển thị khả năng chọn lại số lượng |
| `SKU_NOT_FOUND` | 404 | Xem lại SKU hoặc danh sách sản phẩm |
| `IDEMPOTENCY_KEY_CONFLICT` | 409 | Không gửi lại khóa đó với payload khác |
| `VERSION_CONFLICT` | 412 | Tải lại resource/ETag và yêu cầu người dùng xác nhận thay đổi |
| `RATE_LIMIT_EXCEEDED` | 429 | Chờ theo chính sách, không gửi vòng lặp liên tục |
| `UPSTREAM_UNAVAILABLE` | 503 | Áp dụng backoff/circuit breaker nếu thao tác an toàn để thử lại |
| `INTERNAL_ERROR` | 500 | Trình bày lỗi chung và ghi lại correlation/trace ID |

Một mã lỗi tốt cần có:

1. **Ý nghĩa ổn định:** cùng mã đại diện cho cùng loại tình huống; không tái sử dụng sau này cho lỗi khác.
2. **Tính phân biệt hữu ích:** nếu hai lỗi khiến consumer phải hành động khác, cân nhắc hai mã khác nhau.
3. **Phạm vi được công bố:** mã nào thuộc endpoint hoặc service nào, mã nào có thể xuất hiện ở nhiều API.
4. **Kế hoạch mở rộng:** consumer cần có fallback khi nhận một mã mới chưa biết.
5. **Quan hệ với HTTP status:** tài liệu phải nêu sự kết hợp status/code mà provider thực sự trả.

Không nên thay `INSUFFICIENT_STOCK` bằng `OUT_OF_STOCK` chỉ để đổi tên cho đẹp: đó có thể là breaking change với client hiện có. Nếu muốn thêm mã mới, cần cân nhắc khả năng consumer cũ xử lý được mã không quen thuộc.

## 6. Lỗi validation: mô tả đúng trường để consumer xử lý

Đối với form hoặc API nhận dữ liệu phức tạp, consumer thường cần biết **trường nào sai**. Ví dụ:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"","quantity":0}
```

Provider có thể trả:

```json
{
  "type": "https://api.example.test/problems/invalid-reservation",
  "title": "Invalid reservation",
  "status": 422,
  "code": "INVALID_RESERVATION",
  "errors": [
    {"pointer": "/sku", "code": "REQUIRED", "message": "SKU is required."},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE", "message": "Quantity must be positive."}
  ]
}
```

Các ràng buộc nên làm rõ:

- `errors` có bắt buộc là mảng, có thể rỗng hay không, và thứ tự có mang ý nghĩa không.
- `pointer` dùng JSON Pointer từ body request hay tên Java bean/field riêng. Với dữ liệu lồng nhau, `/items/0/quantity` rõ nghĩa hơn `items[0].quantity` nếu chọn quy ước JSON Pointer.
- `code` ở cấp field thể hiện loại vi phạm (bắt buộc, định dạng, phạm vi giá trị); mã cấp problem có thể đại diện cả nhóm lỗi.
- `message` có thể thay đổi ngôn ngữ hoặc cách viết; consumer nên dùng `code` và `pointer` để đánh dấu trường.
- Với lỗi liên trường, có thể dùng một mã ở cấp problem hoặc một vị trí được quy định rõ; đừng ép mọi quy tắc vào một field không phù hợp.
- Không trả ngược `rejectedValue` nếu nó có thể là mật khẩu, token, dữ liệu cá nhân hoặc nội dung nhạy cảm.

Một bộ field-error contract không cần đóng băng toàn bộ câu chữ thông báo. Hãy cố định ý nghĩa, tên field, kiểu dữ liệu và mã lỗi mà client sử dụng; test nội dung ngôn ngữ tự nhiên riêng nếu việc bản địa hóa là cam kết của API.

## 7. Thông tin nào consumer nên đọc, thông tin nào chỉ dành cho quan sát?

| Trường | Nên dùng trong logic consumer? | Lý do |
|---|---|---|
| HTTP status | Có, ở mức phân loại | Quyết định nhánh xác thực, xung đột, giới hạn tần suất, lỗi server |
| `type` hoặc `code` ổn định | Có, khi được công bố | Chọn xử lý nghiệp vụ chính xác |
| `errors[].pointer` và `errors[].code` | Có, với lỗi nhập liệu | Gắn lỗi với thành phần UI hoặc API adapter |
| `Retry-After` | Có, nếu client retry | Thông báo thời gian chờ theo giao thức |
| `WWW-Authenticate` | Có, nếu client hỗ trợ cơ chế xác thực đó | Diễn đạt challenge xác thực |
| `title` / `detail` / `message` | Chủ yếu để hiển thị an toàn | Câu chữ và ngôn ngữ có thể thay đổi |
| `traceId` / `instance` | Để log, hỗ trợ sự cố | Phân biệt từng lần xảy ra; không phải mã nghiệp vụ |
| Stack trace, tên SQL table, host nội bộ | Không nên có trong public response | Lộ chi tiết triển khai hoặc thông tin nhạy cảm |

Nếu cung cấp `traceId`, hợp đồng nên quy định trường đó có thể có mặt và định dạng phù hợp. **Không** ràng buộc test vào một giá trị trace cụ thể. Trong môi trường có nhiều service, correlation ID/trace ID hữu ích để lần theo lỗi nhưng không thay thế mã lỗi mà consumer có thể diễn giải.

Ngoài ra, `detail` không nên là bản ghi thô của exception. Các thông điệp như `SQL syntax error at table payment_credentials` hoặc toàn bộ stack trace vừa không ổn định vừa có thể tạo rủi ro bảo mật. Log nội bộ có thể chứa thông tin chẩn đoán chi tiết hơn theo chính sách truy cập; response public chỉ cần thông tin giúp client hành động.

## 8. Thiết kế retry và idempotency từ ý nghĩa lỗi

Consumer thường nhận được ba loại kết quả rất khác nhau:

1. **Lỗi chắc chắn của request:** `INVALID_QUANTITY`, `IDEMPOTENCY_KEY_CONFLICT`. Retry cùng dữ liệu thường không cải thiện điều gì.
2. **Lỗi phụ thuộc trạng thái có thể thay đổi:** `INSUFFICIENT_STOCK`, `VERSION_CONFLICT`. Consumer nên đánh giá lại trạng thái hoặc yêu cầu người dùng điều chỉnh.
3. **Lỗi tạm thời:** `RATE_LIMIT_EXCEEDED`, `UPSTREAM_UNAVAILABLE`. Retry có thể có ích nếu API và thao tác cho phép.

`Retry-After` trong HTTP có thể chứa số giây chờ hoặc HTTP-date. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
```

Header này không tự biến mọi request thành thao tác retry an toàn. Với `GET`, lặp lại thường không tạo tác động phụ; với `POST` tạo giao dịch, consumer cần chính sách idempotency hoặc cơ chế xác minh kết quả trước khi gửi lại.

Đặc biệt, **timeout không phải HTTP response lỗi**. Nếu client gửi request, provider đã xử lý thành công nhưng mạng đứt trước khi nhận response, consumer không biết kết quả cuối. Không thể suy ra request thất bại chỉ vì `IOException` hoặc timeout. Với thao tác ghi, cần dùng khóa idempotency, truy vấn trạng thái giao dịch hoặc quy trình hòa giải phù hợp.

Một mã `retryable: true` do API tự định nghĩa có thể giúp gợi ý, nhưng client vẫn phải áp dụng giới hạn retry, exponential backoff, jitter và chính sách an toàn của từng thao tác. Không bao giờ retry vô hạn chỉ dựa trên một flag trong body.

## 9. Triển khai lỗi nhất quán trong Spring Boot

Spring Framework cung cấp `ProblemDetail` để biểu diễn Problem Details. Trong Spring Boot 3/Spring Framework 6 trở lên, có thể xây dựng `@RestControllerAdvice` thống nhất response lỗi. Ví dụ minh họa sau giả định controller ném `InsufficientStockException` và dùng Bean Validation cho input:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<ReservationResponse> reserve(
            @Valid @RequestBody ReserveRequest request,
            @RequestHeader("Idempotency-Key") String key) {

        ReservationResponse result = service.reserve(request, key);
        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }
}

record ReserveRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record ReservationResponse(
    String reservationId,
    String status
) {}
```

Xử lý lỗi nghiệp vụ bằng `ProblemDetail`:

```java
@RestControllerAdvice
class ReservationErrorHandler {

    private static final MediaType PROBLEM_JSON =
        MediaType.parseMediaType("application/problem+json");

    @ExceptionHandler(InsufficientStockException.class)
    ResponseEntity<ProblemDetail> insufficientStock(
            InsufficientStockException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Requested quantity exceeds available stock."
        );
        problem.setType(URI.create(
            "https://api.example.test/problems/insufficient-stock"));
        problem.setTitle("Insufficient stock");
        problem.setProperty("code", "INSUFFICIENT_STOCK");

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(PROBLEM_JSON)
            .body(problem);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> invalidRequest(
            MethodArgumentNotValidException ex) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.UNPROCESSABLE_ENTITY,
            "One or more reservation fields are invalid."
        );
        problem.setType(URI.create(
            "https://api.example.test/problems/invalid-reservation"));
        problem.setTitle("Invalid reservation");
        problem.setProperty("code", "INVALID_RESERVATION");

        List<Map<String, String>> errors = ex.getBindingResult()
            .getFieldErrors()
            .stream()
            .map(error -> Map.of(
                "pointer", "/" + error.getField().replace(".", "/"),
                "code", "INVALID_FIELD"
            ))
            .toList();

        problem.setProperty("errors", errors);
        return ResponseEntity.status(HttpStatus.UNPROCESSABLE_ENTITY)
            .contentType(PROBLEM_JSON)
            .body(problem);
    }
}
```

Đây là **khung triển khai minh họa**; import, service, exception và cấu hình test cần được cung cấp trong dự án. Trong sản phẩm thật, lỗi validation nên ánh xạ `FieldError` tới mã chi tiết ổn định (ví dụ `MUST_BE_POSITIVE`), thay vì dùng một `INVALID_FIELD` chung như ví dụ tối giản. Với cấu trúc JSON lồng nhau, cần chuyển tên field sang JSON Pointer đúng quy tắc escape; phép `replace(".", "/")` chỉ minh họa cho trường đơn giản.

`ProblemDetail` hỗ trợ các thuộc tính chuẩn và extension thông qua `setProperty`; Spring/Jackson có thể serialize chúng ra body theo quy ước Problem Details. Cần chạy test trên chính cấu hình MVC/converter của ứng dụng để xác nhận `Content-Type` và các field thực tế, đặc biệt khi dùng custom exception handler.

### Không biến tất cả exception thành lỗi nghiệp vụ

Lỗi thiếu header, sai media type, JSON không thể parse, lỗi xác thực và lỗi domain có thể phát sinh ở các lớp khác nhau. Nếu chỉ thêm handler cho `InsufficientStockException`, không có nghĩa mọi lỗi khác sẽ theo cùng một cấu trúc. Nhóm nên xác định chính sách chung cho framework errors, security filters và gateway; nhưng vẫn giữ các thông tin cần thiết theo giao thức như `WWW-Authenticate` hoặc `Retry-After` khi áp dụng.

## 10. Consumer Java/Spring đọc lỗi như thế nào?

Một client bền vững nên tách **đọc giao thức**, **diễn giải mã lỗi** và **xử lý nghiệp vụ**. Ví dụ logic minh họa:

```text
response = POST /api/reservations

nếu HTTP 201:
    đọc ReservationResponse và tiếp tục tạo đơn hàng
nếu HTTP 409 và code == INSUFFICIENT_STOCK:
    báo cho người dùng thay đổi số lượng
nếu HTTP 409 và code == IDEMPOTENCY_KEY_CONFLICT:
    dừng replay, ghi lại vấn đề tích hợp
nếu HTTP 422 và code == INVALID_RESERVATION:
    đọc errors[] để đánh dấu trường nhập liệu
nếu HTTP 401:
    thực hiện luồng xác thực phù hợp
nếu HTTP 429 hoặc 503:
    xem Retry-After, phương thức và tính an toàn trước khi thử lại
nếu HTTP 5xx còn lại hoặc code không nhận diện được:
    trả lỗi upstream có kiểm soát và lưu traceId
nếu lỗi kết nối hoặc timeout:
    kết quả có thể chưa xác định; áp dụng quy trình idempotency/tra cứu
```

Với Spring `RestClient` hoặc `WebClient`, có thể cài đặt xử lý lỗi tập trung trong adapter thay vì lặp mã phân nhánh trong controller nghiệp vụ. Khi parse Problem Details, hãy cho phép những extension mới không ảnh hưởng các field đang sử dụng; nếu dùng DTO Java/Jackson, cần cấu hình tương thích với unknown properties theo chính sách của dự án.

Một DTO đơn giản dành cho các trường mà consumer dùng có thể là:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
record ApiProblem(
    String type,
    Integer status,
    String code,
    String traceId,
    List<ApiFieldError> errors
) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record ApiFieldError(
    String pointer,
    String code
) {}
```

Consumer không cần deserialize mọi trường của Problem Details nếu chỉ dựa vào `status`, `code` và `errors`. Nhưng phải xử lý trường hợp response không phải Problem Details (ví dụ gateway trả HTML hoặc không có body), body sai JSON, `code` bị thiếu hoặc một mã mới xuất hiện. Đó là phần quan trọng của khả năng chịu lỗi khi tích hợp.

## 11. Pact: kiểm thử tương tác lỗi từ phía consumer và xác minh provider

Consumer-driven contract nên bắt đầu từ nhánh mã client sẽ chạy khi có lỗi. Ví dụ Order Service phải nhận `409/INSUFFICIENT_STOCK` khi SKU đã hết hàng.

Một Pact interaction minh họa với Pact JVM/JUnit 5 (lược bỏ import và lớp HTTP client cụ thể):

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryErrorPactTest {

    @Pact(consumer = "Order Service", provider = "Inventory Service")
    RequestResponsePact outOfStock(PactDslWithProvider builder) {
        return builder
            .given("SKU-451 has zero available stock")
            .uponReceiving("a reservation request with insufficient stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json, application/problem+json",
                "Idempotency-Key", "pact-out-of-stock-451"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-451")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(409)
            .headers(Map.of("Content-Type", "application/problem+json"))
            .body(new PactDslJsonBody()
                .stringValue(
                    "type",
                    "https://api.example.test/problems/insufficient-stock")
                .stringValue("code", "INSUFFICIENT_STOCK")
                .stringType("traceId"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "outOfStock")
    void clientMapsOutOfStockError(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        OutOfStockException error = assertThrows(
            OutOfStockException.class,
            () -> client.reserve("SKU-451", 2, "pact-out-of-stock-451")
        );

        assertEquals("INSUFFICIENT_STOCK", error.code());
    }
}
```

`stringType("traceId")` thể hiện rằng consumer chỉ cần một chuỗi phù hợp, không phải đúng trace ID cố định. `stringValue("code", "INSUFFICIENT_STOCK")` giữ yêu cầu chính xác với mã lỗi vì client dựa vào mã đó để phân nhánh. Nếu API không cam kết trường trace ID, không nên tự thêm matcher bắt buộc chỉ vì hệ thống observability có thể cung cấp nó.

Test consumer phải chạy qua **`InventoryClient` thật** để xác minh HTTP request được tạo đúng và response lỗi được xử lý đúng. Việc tự ném một exception đã mock từ lớp client không kiểm tra được mapping HTTP status, `Content-Type` hay JSON thành mã nghiệp vụ.

Provider verification lấy Pact đã công bố, thiết lập state `SKU-451 has zero available stock` rồi phát request lên ứng dụng Spring thật. Ví dụ state handler:

```java
@State("SKU-451 has zero available stock")
void sku451IsUnavailable() {
    inventoryTestFixture.replaceAvailable("SKU-451", 0);
}
```

`inventoryTestFixture` là tiện ích test do dự án tự xây dựng; state phải tái tạo được và không phụ thuộc dữ liệu dùng chung. Nếu provider đổi `code`, `status` hay `Content-Type`, tương tác này có thể phát hiện thay đổi.

**Giới hạn:** Một Pact interaction xác minh response của request được mô tả. Nó không tự chứng minh rằng provider không thay đổi tồn kho sau một request lỗi hoặc một request retry không tạo giao dịch trùng. Những bất biến liên quan nhiều lời gọi hay tác động phụ cần provider integration/scenario test riêng.

## 12. Spring Cloud Contract: sinh test và stub cho response lỗi

Khi provider quản lý hợp đồng với Spring Cloud Contract, có thể biểu diễn nhánh validation lỗi như sau:

```groovy
Contract.make {
    description "Reject a reservation with a non-positive quantity"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            header("Accept", "application/json, application/problem+json")
            header("Idempotency-Key", "scc-invalid-qty-451")
        }
        body(
            sku: "SKU-451",
            quantity: 0
        )
    }

    response {
        status 422
        headers {
            header("Content-Type", "application/problem+json")
        }
        body(
            type: "https://api.example.test/problems/invalid-reservation",
            title: "Invalid reservation",
            status: 422,
            code: "INVALID_RESERVATION",
            errors: [
                [pointer: "/quantity", code: "INVALID_FIELD"]
            ]
        )
    }
}
```

Plugin Spring Cloud Contract Verifier có thể sinh kiểm thử provider từ contract; stub artifact được sinh cho phép consumer kiểm thử xử lý lỗi cùng một cấu trúc, không cần khởi động provider. Bài test provider phải có dữ liệu và cấu hình endpoint thích hợp; không nên ngầm tin rằng stub tự chứng minh API thật luôn trả đúng.

Nếu implementation công bố mã chi tiết như `MUST_BE_POSITIVE`, hãy ghi mã đó trong contract thay vì mã chung ở ví dụ. Khi response có field động như `traceId` hoặc `instance`, dùng matcher phù hợp hoặc bỏ qua nếu client không phụ thuộc; đừng đóng băng ID của một lần chạy test.

## 13. Ma trận test lỗi cần có cho một API giữ hàng

Để contract không chỉ phủ trường hợp thành công, hãy xác định các tình huống quan trọng:

| Trạng thái/request | HTTP status đã thỏa thuận | Mã lỗi | Consumer cần chứng minh |
|---|---|---|---|
| JSON bị sai cú pháp | 400 | `MALFORMED_JSON` | Hiển thị/ghi nhận lỗi request, không cố parse như response thành công |
| `quantity=0` | 422 | `INVALID_RESERVATION` | Đọc `errors[].pointer`, đánh dấu quantity |
| SKU không tồn tại | 404 | `SKU_NOT_FOUND` | Hiển thị lựa chọn SKU khác |
| SKU còn 0, yêu cầu 2 | 409 | `INSUFFICIENT_STOCK` | Hiển thị hết hàng, không retry liên tục |
| Dùng lại key với payload khác | 409 | `IDEMPOTENCY_KEY_CONFLICT` | Dừng replay không hợp lệ |
| Thiếu/không hợp lệ xác thực | 401 | `AUTH_REQUIRED` nếu API công bố | Phân biệt lỗi đăng nhập, không phát tán credential |
| Đã xác thực nhưng không đủ quyền | 403 | `ACCESS_DENIED` nếu API công bố | Không tiết lộ dữ liệu ẩn |
| Gửi `Content-Type: text/plain` | 415 | `UNSUPPORTED_MEDIA_TYPE` nếu API công bố | Sửa media type request |
| Vượt rate limit | 429 | `RATE_LIMIT_EXCEEDED` | Backoff, đọc `Retry-After` khi có |
| Inventory tạm ngừng | 503 | `SERVICE_UNAVAILABLE` | Chính sách retry/fallback an toàn |

Không phải mọi endpoint cần mọi tình huống trong bảng. Nên chọn các tình huống consumer thực sự có nhánh xử lý, rồi bổ sung test ở provider cho lỗi có tác động phụ. Một consumer có thể xem `403` và `404` tương đương về UI theo chính sách bảo mật; hợp đồng chỉ nên mô tả chính xác điều provider đã cam kết.

### Kiểm thử response lỗi trong Spring MVC

Với Spring Boot, `MockMvc` cho phép kiểm tra handler thật của provider. Ví dụ:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReservationErrorContractTest {

    @Autowired MockMvc mvc;

    @Test
    void invalidQuantityHasStableProblemCodeAndField() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.parseMediaType(
                    "application/json, application/problem+json"))
                .header("Idempotency-Key", "invalid-qty-test-451")
                .content("""
                    {"sku":"SKU-451","quantity":0}
                    """))
            .andExpect(status().isUnprocessableEntity())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.code").value("INVALID_RESERVATION"))
            .andExpect(jsonPath("$.status").value(422))
            .andExpect(jsonPath("$.errors[0].pointer").value("/quantity"));
    }
}
```

Nếu response chứa nhiều field lỗi, thứ tự mảng có thể không được cam kết. Khi đó nên assert có phần tử với `pointer=/quantity` thay vì mặc định luôn ở `errors[0]`. Code trên giả định request chỉ có lỗi ở quantity, nên minh họa một trường hợp xác định. Cần fixture, cấu hình security và exception handler phù hợp để test đi tới đúng nhánh.

Provider còn cần test hậu điều kiện, ví dụ tồn kho giữ nguyên sau lỗi quantity, và các test idempotency nhiều lời gọi. Những phép kiểm tra này bổ sung cho contract test ở ranh giới HTTP.

## 14. Tiến hóa hợp đồng lỗi mà không làm hỏng consumer

Một API có thể không thay đổi endpoint hoặc schema của response thành công, nhưng vẫn phá vỡ tích hợp nếu đổi cách báo lỗi:

| Thay đổi của provider | Rủi ro đối với consumer |
|---|---|
| `409 + INSUFFICIENT_STOCK` thành `422 + OUT_OF_STOCK` | Nhánh xử lý theo status/code không còn khớp |
| Bỏ `code` khỏi response lỗi | Client không biết phân biệt các tình huống cùng HTTP status |
| Đổi `errors` từ mảng sang object | Form mapper hoặc deserializer thất bại |
| Đổi `pointer` từ JSON Pointer sang tên Java bean | Client đánh dấu sai trường |
| Thêm mã lỗi nghiệp vụ mới | Client có enum đóng không nhận mã lạ |
| Đổi `Content-Type` từ `application/problem+json` thành HTML | Client không parse được response |
| Thay đổi `Retry-After` hoặc thời gian chờ được cam kết | Chính sách retry và trải nghiệm người dùng thay đổi |
| Dùng `detail` để truyền mã máy thay vì thông điệp | Client dựa vào chuỗi hiển thị dễ hỏng khi localization |

Một số thay đổi mang tính bổ sung thường có thể tương thích nếu consumer được thiết kế linh hoạt, ví dụ thêm `traceId` hoặc field mở rộng mới. Tuy nhiên, “thêm field” vẫn có thể làm hỏng client deserialize quá nghiêm ngặt; cần xác minh với các consumer đang được hỗ trợ.

Quy trình thay đổi nên gồm:

1. Xác định những field và mã lỗi mà consumer thực sự đọc.
2. Sửa hoặc bổ sung Pact interaction / Spring Cloud Contract tương ứng với hành vi mới.
3. Chạy provider verification trên build provider mới, và consumer test với stub/contract phù hợp.
4. Gắn contract và kết quả xác minh với đúng phiên bản, branch và môi trường liên quan.
5. Với Pact Broker, dùng `can-i-deploy` để đánh giá bằng chứng tương thích cho các phiên bản được ghi nhận.
6. Nếu thay đổi có thể phá vỡ consumer, giữ hành vi cũ trong giai đoạn chuyển đổi hoặc phát hành phiên bản API phù hợp, kèm hướng dẫn migration.

Pact Broker chỉ đánh giá những tương tác đã được mô tả và xác minh. Nó không thể phát hiện thay đổi của một mã lỗi mà tất cả consumer đều chưa đưa vào hợp đồng.

## 15. Đưa hợp đồng lỗi vào CI/CD và vận hành

Một chu trình tự động hợp lý:

```mermaid
flowchart TD
    A[Consumer định nghĩa nhánh xử lý lỗi] --> B[Consumer test với Pact mock hoặc SCC stub]
    B --> C[Publish contract/stub theo version]
    C --> D[Provider chạy verification trên ứng dụng Spring]
    D --> E[Chạy stateful test cho hậu điều kiện và retry]
    E --> F[Kiểm tra tương thích trước triển khai]
    F --> G[Triển khai và theo dõi error rate, code, traceId]
```

Những điểm cần ghi nhận trong pipeline và logs:

- Tên interaction, request method/path, HTTP status, mã lỗi ổn định và phiên bản consumer/provider.
- Header `Content-Type` của response và các header hành vi như `Retry-After` khi có.
- Provider state hoặc fixture đã dùng, kèm thông tin đủ để tái tạo thất bại.
- Trace/correlation ID nhằm điều tra sự cố liên service.
- Dữ liệu cần **loại bỏ khỏi log và contract artifact**: Authorization token, cookie phiên, mật khẩu, thông tin cá nhân và nội dung lỗi chứa dữ liệu nhạy cảm.

Trong vận hành, theo dõi tỷ lệ lỗi theo mã nghiệp vụ giúp nhận ra các thay đổi khó thấy chỉ qua HTTP status. Chẳng hạn tỷ lệ `409` giữ nguyên nhưng `IDEMPOTENCY_KEY_CONFLICT` tăng đột biến có thể báo hiệu client đổi cách sinh khóa. Việc theo dõi này bổ sung cho contract test và giúp phát hiện những trường hợp chưa được mã hóa thành interaction.

Với API bên thứ ba, consumer có thể dùng Pact mock/stub để kiểm tra cách adapter xử lý lỗi vendor; nếu vendor không tham gia verification, cần thêm sandbox smoke test và monitoring. Không nên báo “provider tương thích đã được xác minh” chỉ vì consumer test với fixture tự tạo chạy xanh.

## 16. Checklist thiết kế và kiểm thử response lỗi

- [ ] Đã xác định consumer cần hành động gì cho từng tình huống lỗi quan trọng.
- [ ] Mỗi lỗi có HTTP status phù hợp và mã lỗi nghiệp vụ ổn định nếu client cần phân nhánh.
- [ ] Đã thống nhất cấu trúc response và `Content-Type`, bao gồm các response lỗi do framework hoặc gateway trả.
- [ ] Nếu dùng Problem Details, `type`, `title`, `status`, `detail`, `instance` và extension được định nghĩa đúng mục đích.
- [ ] `errors` có cấu trúc rõ ràng cho lỗi validation, với pointer/code mà client có thể xử lý.
- [ ] Không dựa vào văn bản `detail` hoặc `message` để quyết định nhánh nghiệp vụ.
- [ ] Có fallback an toàn cho mã lỗi mới, body thiếu/sai và lỗi mạng không có HTTP response.
- [ ] Chính sách retry, `Retry-After`, timeout và idempotency được mô tả riêng.
- [ ] Response public không chứa stack trace, SQL, credential hoặc dữ liệu cá nhân.
- [ ] Consumer test đi qua HTTP client/adapter thực tế, kiểm tra cả status, media type, code và mapping lỗi.
- [ ] Provider verification chạy với trạng thái dữ liệu test cô lập và xác minh response thật.
- [ ] Với hậu điều kiện, concurrency hoặc replay, có integration/scenario test bổ sung.
- [ ] Contract, stub và kết quả verification được gắn với phiên bản phục vụ CI/CD.
- [ ] Việc thêm, xóa, đổi mã lỗi hoặc đổi cấu trúc response được đánh giá như thay đổi hợp đồng.

Một **hợp đồng lỗi tốt** giúp consumer chuyển từ “request thất bại” sang “biết chính xác cần làm gì tiếp theo”. HTTP status phục vụ phân loại, mã lỗi ổn định phục vụ quyết định nghiệp vụ, và thông tin chi tiết phục vụ người dùng cũng như vận hành. Khi các cam kết này được thể hiện rõ trong Pact, Spring Cloud Contract, dữ liệu test cô lập và kiểm tra tương thích ở CI/CD, những thay đổi gây hỏng tích hợp có thể được phát hiện trước khi ảnh hưởng tới ứng dụng sử dụng API.
