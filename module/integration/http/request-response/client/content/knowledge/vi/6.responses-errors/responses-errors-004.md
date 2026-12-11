# Xử lý 400, 401, 403, 404, 409, 412 và 422 theo hợp đồng

## 1. Vì sao phải xử lý lỗi theo hợp đồng HTTP?

Một HTTP client tin cậy cần hiểu ý nghĩa của response, đặc biệt khi server trả về 4xx. Các mã 400, 401, 403, 404, 409, 412 và 422 đều thuộc nhóm lỗi phía client theo phân loại HTTP, nhưng chúng mô tả những tình huống khác nhau: request không hợp lệ, chưa xác thực, không được phép, tài nguyên không tồn tại, xung đột trạng thái, điều kiện cập nhật không còn đúng hoặc nội dung không thể xử lý theo ngữ nghĩa.

Nếu client gom tất cả thành một exception “HTTP error”, ứng dụng có thể retry sai, hiển thị thông báo khó hiểu, bỏ qua bước đăng nhập, ghi đè dữ liệu mới hơn hoặc làm lộ thông tin. Nếu chỉ nhìn mã status mà bỏ qua response body và header, client sẽ thiếu dữ liệu để ánh xạ lỗi thành hành động nghiệp vụ.

Bài học này thuộc chương **Phản hồi và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng dẫn thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: xây dựng URI, header, phương thức, đọc phản hồi, xác thực, timeout, retry, quản lý kết nối; thực hành với JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.

Sau bài học, bạn có thể:

- Phân biệt ý nghĩa và cách xử lý 400, 401, 403, 404, 409, 412 và 422.
- Thiết kế response lỗi ổn định bằng HTTP status, header và Problem Details.
- Ánh xạ response lỗi thành exception hoặc kết quả miền có ý nghĩa ở phía client.
- Quyết định khi nào cần sửa request, xác thực lại, tải dữ liệu mới, giải quyết xung đột hoặc dừng xử lý.
- Kiểm thử hợp đồng lỗi và tránh retry tự động không an toàn.

## 2. Mô hình xử lý response lỗi

Khi nhận response, client nên xem xét ba lớp thông tin:

1. **HTTP status:** cho biết kết quả ở mức giao thức và nhóm tình huống.
2. **HTTP headers:** cung cấp thông tin như authentication challenge, validator, content type, request identifier và hướng dẫn liên quan.
3. **Response body:** cung cấp mã lỗi ổn định, mô tả có thể hiển thị và chi tiết lỗi theo hợp đồng.

```mermaid
flowchart TD
    A["Gửi HTTP request"] --> B["Nhận response"]
    B --> C{"Status code"}
    C -->|2xx| D["Đọc body và ánh xạ kết quả"]
    C -->|400 / 422| E["Kiểm tra request và validation"]
    C -->|401| F["Xác thực / refresh credential theo policy"]
    C -->|403| G["Kiểm tra quyền; dừng nếu không được phép"]
    C -->|404| H["Ánh xạ tài nguyên không tồn tại"]
    C -->|409| I["Giải quyết xung đột trạng thái"]
    C -->|412| J["Đọc lại representation / validator"]
    E --> K["Trả lỗi có kiểu cho tầng nghiệp vụ"]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
```

Hành động cuối cùng phải theo hợp đồng API và nghiệp vụ. Không phải mọi lỗi 4xx đều do người dùng cuối gây ra; 401 có thể do credential hết hạn, 404 có thể do dữ liệu thay đổi đồng thời, còn 409 có thể phản ánh trạng thái mà client chưa biết.

## 3. Phân biệt bảy status code

| Status | Tên chuẩn | Ý nghĩa thực tế | Hành động điển hình của client |
|---|---|---|---|
| 400 | Bad Request | Server không thể hoặc không muốn xử lý request do request không hợp lệ | Kiểm tra URI, header, tham số, body và hợp đồng; sửa request |
| 401 | Unauthorized | Request thiếu thông tin xác thực hợp lệ cho tài nguyên | Lấy hoặc làm mới credential theo cơ chế xác thực |
| 403 | Forbidden | Server hiểu request nhưng từ chối thực hiện | Kiểm tra quyền, scope, tenant hoặc policy |
| 404 | Not Found | Không tìm thấy tài nguyên/representation tại đích hoặc server che giấu sự tồn tại | Ánh xạ thành not found; kiểm tra ID/route |
| 409 | Conflict | Request xung đột với trạng thái hiện tại của tài nguyên | Đọc trạng thái mới và giải quyết xung đột |
| 412 | Precondition Failed | Điều kiện trong request header đánh giá là false | Đọc representation/validator mới và quyết định lại |
| 422 | Unprocessable Content | Cú pháp nội dung hiểu được nhưng không thể xử lý theo ngữ nghĩa | Sửa dữ liệu hoặc quy tắc nghiệp vụ |

Các định nghĩa theo ngữ nghĩa HTTP hiện hành trong RFC 9110. Tên chuẩn của 422 là **Unprocessable Content**; tên “Unprocessable Entity” xuất hiện trong tài liệu và thư viện cũ.

### 3.1. 400 Bad Request — request không hợp lệ

400 thường được dùng khi server không thể xử lý request do lỗi được xem là không hợp lệ. Ví dụ:

- URI hoặc query parameter không đúng định dạng theo hợp đồng.
- JSON bị lỗi cú pháp hoặc body không thể parse.
- Thiếu header bắt buộc ở mức request.
- Giá trị header hoặc cấu trúc request không hợp lệ.
- API định nghĩa một quy tắc đầu vào chung và quy ước trả 400 khi vi phạm.

Ví dụ, JSON thiếu dấu ngoặc hoặc tham số trang có giá trị chữ trong khi hợp đồng yêu cầu số nguyên có thể nhận 400, tùy cách API định nghĩa validation.

Client nên kiểm tra dữ liệu trước khi gửi nếu có thể, nhưng không được giả định mọi server đều trả cùng một body cho 400. Khi response có Problem Details, hãy đọc type, code hoặc extension field đã công bố để biết nguyên nhân.

**Không retry cùng request không thay đổi.** Nếu request sai cấu trúc, gửi lại nguyên vẹn chỉ lặp lại lỗi.

### 3.2. 401 Unauthorized — chưa xác thực hợp lệ

401 có nghĩa request không có thông tin xác thực hợp lệ cho tài nguyên. Ví dụ:

- Không gửi access token trong endpoint yêu cầu Bearer authentication.
- Token hết hạn hoặc chữ ký token không hợp lệ.
- Credential bị thu hồi hoặc không đáp ứng cơ chế xác thực của server.

Theo HTTP, response 401 phải có ít nhất một header **WWW-Authenticate** chứa challenge áp dụng cho tài nguyên. Với Bearer token, server có thể trả challenge theo RFC 6750, ví dụ mô tả lỗi invalid_token.

Client cần phân biệt:

- **Chưa có credential:** thực hiện luồng đăng nhập/cấp token theo ứng dụng.
- **Credential hết hạn:** làm mới token nếu refresh token còn hợp lệ và policy cho phép.
- **Credential sai/đã thu hồi:** yêu cầu xác thực lại hoặc chuyển lỗi về tầng gọi.
- **Token hợp lệ nhưng thiếu quyền:** thường là 403, không phải lý do để refresh vô hạn.

Chỉ nên tự động refresh và gửi lại một lần khi lỗi được nhận diện đúng là lỗi credential có thể khắc phục. Tránh vòng lặp 401 → refresh → 401 không giới hạn. Không ghi token hoặc header Authorization vào log.

### 3.3. 403 Forbidden — không được phép thực hiện

403 cho biết server hiểu request nhưng từ chối thực hiện. Người gọi có thể đã xác thực, nhưng principal không có quyền, scope, role hoặc quyền truy cập tenant/resource phù hợp.

Ví dụ:

- Người dùng có thể đọc hồ sơ nhưng không có quyền xóa hồ sơ.
- Service account thiếu scope inventory.write.
- Tài nguyên thuộc tenant khác và policy không cho phép truy cập.
- Tài khoản bị khóa theo chính sách nghiệp vụ.

Client không nên tự động làm mới token chỉ vì nhận 403. Refresh token không cấp thêm quyền vốn không được cấp. Cần kiểm tra quyền, scope, tenant hoặc cấu hình service account; nếu quyền không thể thay đổi ở phía client, trả lỗi phù hợp cho tầng nghiệp vụ.

**Lưu ý bảo mật:** API có thể dùng 404 thay cho 403 để không tiết lộ tài nguyên có tồn tại hay không. Client phải tuân thủ hợp đồng và không suy đoán sự tồn tại của tài nguyên từ một status đơn lẻ.

### 3.4. 404 Not Found — không tìm thấy tài nguyên

404 cho biết server không tìm thấy representation hiện tại của tài nguyên được yêu cầu hoặc không muốn tiết lộ rằng tài nguyên tồn tại.

Các nguyên nhân thường gặp:

- ID sai hoặc tài nguyên đã bị xóa.
- URI path sai, nhầm API version hoặc route.
- Tài nguyên không thuộc phạm vi tenant hiện tại.
- Server chủ động che giấu resource vì policy bảo mật.

Client nên ánh xạ 404 thành kết quả “không tìm thấy” hoặc exception miền cụ thể. Trong UI, có thể hiển thị trạng thái rỗng hoặc thông báo tài nguyên không tồn tại tùy nghiệp vụ.

Không nên tự động retry một GET 404 liên tục nếu hợp đồng không mô tả tính nhất quán eventual hoặc tài nguyên đang được tạo bất đồng bộ. Nếu API có quy trình tạo tài nguyên bất đồng bộ, hãy dùng job identifier và cơ chế polling có giới hạn được công bố.

### 3.5. 409 Conflict — xung đột với trạng thái hiện tại

409 được dùng khi request không thể hoàn tất vì xung đột với trạng thái hiện tại của tài nguyên. Server thường cung cấp đủ thông tin để client nhận biết loại xung đột và có thể giải quyết.

Ví dụ:

- Tạo tài khoản với username/email đã được sử dụng.
- Chuyển đơn hàng sang trạng thái CANCELLED trong khi đơn đã SHIPPED.
- Thực hiện thao tác nghiệp vụ mà trạng thái hiện tại không cho phép.
- Gửi thao tác tạo trùng theo khóa nghiệp vụ.

409 thường cần **quyết định nghiệp vụ**, không chỉ gửi lại request. Client có thể tải trạng thái mới, hiển thị xung đột hoặc yêu cầu người dùng chọn cách giải quyết.

Ví dụ response Problem Details:

```json
{
  "type": "https://api.example/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Order cannot be cancelled after shipment.",
  "code": "ORDER_ALREADY_SHIPPED",
  "instance": "/orders/ord-42"
}
```

Client nên dựa vào code ổn định (ORDER_ALREADY_SHIPPED) thay vì so sánh chuỗi detail, vì nội dung mô tả có thể thay đổi hoặc được bản địa hóa.

### 3.6. 412 Precondition Failed — điều kiện request không còn đúng

412 phản ánh **một precondition được truyền trong request header đã không được thỏa mãn**. Tình huống phổ biến là cập nhật có điều kiện bằng ETag và If-Match.

Giả sử client đọc một sản phẩm và nhận:

```http
HTTP/1.1 200 OK
ETag: "product-v7"
Content-Type: application/json

{"id":"p-42","name":"Keyboard","price":120}
```

Client sửa giá rồi gửi:

```http
PUT /products/p-42
If-Match: "product-v7"
Content-Type: application/json

{"id":"p-42","name":"Keyboard","price":135}
```

Trong lúc đó, client khác đã cập nhật sản phẩm thành phiên bản product-v8. Điều kiện If-Match product-v7 không còn đúng; server trả 412 và không áp dụng thay đổi có điều kiện.

Client cần đọc representation/ETag mới, so sánh thay đổi và quyết định có thể áp dụng lại thao tác hay phải yêu cầu người dùng giải quyết. Không nên tự động thay If-Match bằng ETag mới rồi gửi lại body cũ, vì điều đó có thể ghi đè thay đổi của người khác.

If-Match dùng strong comparison. Weak ETag dạng W/"..." không đáp ứng strong comparison của If-Match. Hợp đồng API phải định nghĩa cách phát hành ETag và cách client gửi validator.

### 3.7. 422 Unprocessable Content — nội dung hiểu được nhưng không hợp lệ về ngữ nghĩa

422 phù hợp khi server hiểu media type và cú pháp nội dung request, nhưng không thể xử lý nội dung theo ngữ nghĩa. Ví dụ:

- JSON hợp lệ, nhưng ngày kết thúc nhỏ hơn ngày bắt đầu.
- Số lượng đúng kiểu số, nhưng vượt giới hạn nghiệp vụ.
- Một trường bắt buộc theo quy tắc nghiệp vụ bị thiếu.
- Mã sản phẩm hợp lệ về định dạng nhưng không được phép dùng trong loại đơn hàng đó.

Ví dụ:

```json
{
  "type": "https://api.example/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "One or more fields violate business rules.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "field": "endDate",
      "code": "END_BEFORE_START",
      "message": "End date must be after start date."
    },
    {
      "field": "quantity",
      "code": "QUANTITY_LIMIT_EXCEEDED",
      "message": "Quantity exceeds the allowed limit."
    }
  ]
}
```

Client có thể ánh xạ errors thành lỗi từng trường trong biểu mẫu. Không nên giả định mọi API dùng cùng tên field; các extension field phải được mô tả trong hợp đồng.

### 3.8. Phân biệt 400 và 422

| Câu hỏi | 400 | 422 |
|---|---|---|
| Server có hiểu cú pháp/định dạng request không? | Không, hoặc request không hợp lệ theo quy tắc chung của API | Có |
| Vấn đề nằm ở đâu? | Cấu trúc, cú pháp, tham số/header hoặc request-level rule | Ngữ nghĩa nội dung và validation |
| Ví dụ | JSON hỏng, query parameter sai định dạng | JSON hợp lệ nhưng ngày kết thúc trước ngày bắt đầu |
| Hành động client | Sửa cách tạo request hoặc định dạng | Sửa giá trị/nội dung theo quy tắc nghiệp vụ |

Đây là cách tổ chức hợp đồng dễ hiểu, không phải quy tắc bắt buộc rằng mọi lỗi validation đều phải là 422. Một số API trả 400 cho toàn bộ validation errors. Client phải tuân theo hợp đồng thực tế của API.

## 4. Chuẩn hóa body lỗi bằng Problem Details

RFC 9457 định nghĩa **Problem Details for HTTP APIs**, một định dạng chung để mô tả lỗi HTTP. Media type thường dùng là application/problem+json hoặc application/problem+xml.

Các thành viên chuẩn:

| Field | Ý nghĩa | Ghi chú |
|---|---|---|
| type | URI định danh loại vấn đề | Định danh máy có thể dùng để phân loại; nên ổn định |
| title | Tóm tắt ngắn loại vấn đề | Có thể bản địa hóa, không dùng làm mã máy |
| status | HTTP status liên quan đến vấn đề | Server tạo body nên đồng bộ với status HTTP thực tế |
| detail | Giải thích cụ thể cho lần xảy ra này | Không chứa stack trace hoặc secret |
| instance | URI tham chiếu đến lần xảy ra vấn đề | Có thể là URI nội bộ hoặc mã sự kiện theo hợp đồng |

API có thể thêm extension members như code, errors, traceId hoặc retryAfterSeconds. Cần định nghĩa schema và semantics rõ ràng, không tùy tiện đổi kiểu dữ liệu giữa các endpoint.

Ví dụ response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8f21

{
  "type": "https://api.example/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "detail": "The submitted order violates validation rules.",
  "instance": "/orders",
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
```

Quy tắc thiết kế nên thống nhất:

- HTTP status là nguồn chính cho kết quả giao thức. Field status trong body nên khớp với status thực tế; client cần xử lý sai lệch theo policy và ghi nhận contract violation.
- type và code phải ổn định qua các lần triển khai; không dùng câu mô tả làm khóa logic.
- detail phục vụ người đọc, có thể thay đổi hoặc bản địa hóa.
- errors nên có cấu trúc nhất quán, ví dụ field path, error code và tham số an toàn để UI tạo thông báo.
- Không trả stack trace, SQL, tên bảng, nội dung token, secret, đường dẫn file nội bộ hoặc dữ liệu nhạy cảm.
- Nếu response lỗi không có body hoặc body không đúng content type, client vẫn phải xử lý status một cách an toàn.

Không phải mọi endpoint đều cần Problem Details cho mọi phản hồi. Tuy nhiên, API tích hợp nhiều client nên công bố định dạng lỗi nhất quán và schema có thể tiến hóa tương thích.

## 5. Header quan trọng trong hợp đồng lỗi

| Header | Liên quan đến | Cách client sử dụng |
|---|---|---|
| WWW-Authenticate | 401 | Xác định authentication challenge/scheme và thông tin lỗi theo scheme |
| ETag | Validator representation | Lưu validator để dùng trong If-Match/If-None-Match |
| If-Match | Điều kiện cập nhật | Gửi validator đã nhận để tránh lost update |
| Content-Type | Định dạng body lỗi | Decode Problem Details khi media type phù hợp hoặc theo policy |
| X-Request-Id hoặc trace context | Theo dõi request | Liên kết log/tracing, không dùng làm mã lỗi |
| Retry-After | Hướng dẫn chờ khi hợp đồng định nghĩa | Tôn trọng theo deadline; không giả định mọi 4xx đều retry được |

If-Match là request header; ETag thường xuất hiện trong response. Client không được tự tạo ETag tùy ý. Validator phải đến từ representation mà client đã đọc và phải được giữ nguyên đúng giá trị.

## 6. Ánh xạ lỗi HTTP thành lỗi miền ở phía client

Tầng nghiệp vụ không nên phải phụ thuộc vào mọi chi tiết của HTTP transport. Nên tạo một lớp adapter chịu trách nhiệm:

1. Đọc status, headers và Problem Details.
2. Chuẩn hóa mã lỗi và request/trace identifier.
3. Chuyển lỗi transport/protocol thành exception hoặc kết quả có kiểu.
4. Giữ lại status và metadata cần thiết cho tầng gọi.
5. Che dữ liệu nhạy cảm khỏi log và thông báo người dùng.

Ví dụ mô hình lỗi miền:

```java
public sealed class CatalogApiException extends RuntimeException
    permits ValidationException, AuthenticationException,
            AccessDeniedException, ResourceNotFoundException,
            StateConflictException, PreconditionFailedException,
            RemoteRequestException {

    private final int status;
    private final String code;
    private final String requestId;

    protected CatalogApiException(
            String message, int status, String code, String requestId) {
        super(message);
        this.status = status;
        this.code = code;
        this.requestId = requestId;
    }

    public int status() { return status; }
    public String code() { return code; }
    public String requestId() { return requestId; }
}
```

Các lớp con bổ sung dữ liệu chuyên biệt, ví dụ danh sách field violations hoặc loại xung đột. Mã minh họa lược bỏ constructor và phần khai báo lớp con để tập trung vào mô hình.

### 6.1. Bảng ánh xạ đề xuất

| HTTP status | Exception/kết quả miền gợi ý | Thông tin nên giữ |
|---|---|---|
| 400 | InvalidRemoteRequestException | code, field/query/header liên quan nếu an toàn |
| 401 | AuthenticationException | authentication scheme, code; không giữ token |
| 403 | AccessDeniedException | resource/action/scope theo mức được phép ghi log |
| 404 | ResourceNotFoundException hoặc Optional.empty() theo API | resource type, ID không nhạy cảm, request ID |
| 409 | StateConflictException | conflict code và trạng thái/đề xuất giải quyết |
| 412 | PreconditionFailedException | ETag/validator hiện tại nếu server cung cấp |
| 422 | ValidationException | danh sách lỗi trường, error code và tham số |

Không phải mọi 404 đều nên trả Optional.empty(). Nếu endpoint bắt buộc có resource để thực hiện lệnh, exception có thể phù hợp hơn. Chọn kiểu kết quả theo ý nghĩa nghiệp vụ và giữ nhất quán.

### 6.2. Xử lý lỗi với Spring RestClient

retrieve() cho phép cấu hình status handler qua onStatus. Ví dụ dưới đây minh họa ánh xạ 404 và 422; ứng dụng nên đưa phần parse Problem Details và tạo exception vào helper dùng chung.

```java
BookDto book = restClient.get()
    .uri("/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new ResourceNotFoundException(
                "Book not found",
                response.getStatusCode().value(),
                response.getHeaders().getFirst("X-Request-Id")
            );
        }
    )
    .onStatus(
        status -> status.value() == 422,
        (request, response) -> {
            ProblemDetail problem = objectMapper.readValue(
                response.getBody(),
                ProblemDetail.class
            );
            throw ValidationException.from(problem);
        }
    )
    .body(BookDto.class);
```

Đây là mã minh họa về luồng xử lý; constructor exception, đọc stream từ response và deserialization cần được hoàn thiện theo kiểu dữ liệu/phiên bản Spring đang dùng. Trong production, tránh đọc body nhiều lần và cần fallback khi body lỗi trống hoặc không phải application/problem+json.

Có thể cấu hình default status handler trên builder để các client cùng áp dụng policy. Hãy để endpoint-specific handler chỉ xử lý khác biệt thực sự cần thiết.

### 6.3. Xử lý lỗi với Spring WebClient

Với WebClient, retrieve() hỗ trợ onStatus trả về publisher exception. Ví dụ:

```java
Mono<BookDto> bookMono = webClient.get()
    .uri("/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        response -> response.bodyToMono(ProblemDetail.class)
            .defaultIfEmpty(ProblemDetail.forStatus(404))
            .map(problem -> new ResourceNotFoundException(
                problem.getDetail(),
                404,
                response.headers().header("X-Request-Id").stream()
                    .findFirst().orElse(null)
            ))
    )
    .onStatus(
        status -> status.value() == 422,
        response -> response.bodyToMono(ProblemDetail.class)
            .map(ValidationException::from)
    )
    .bodyToMono(BookDto.class);
```

Ví dụ rút gọn, cần bảo đảm ValidationException.from trả về exception phù hợp với chữ ký mapper của phiên bản Spring/Reactor đang dùng. Nếu body lỗi có thể trống, hãy thêm defaultIfEmpty và fallback exception. Không gọi block() bên trong reactive pipeline chỉ để lấy body lỗi.

Khi cần kiểm soát toàn bộ status, có thể dùng exchangeToMono và chuyển từng status thành một nhánh có kiểu. Phải tiêu thụ hoặc giải phóng response body để không giữ tài nguyên kết nối.

### 6.4. JDK HttpClient

JDK HttpClient không tự chuyển mọi status 4xx thành exception. send() có thể trả HttpResponse với status 400, 401, 403, 404, 409, 412 hoặc 422; client phải tự kiểm tra status và decode body.

```java
HttpResponse<String> response =
    httpClient.send(request, HttpResponse.BodyHandlers.ofString());

int status = response.statusCode();

if (status >= 200 && status < 300) {
    return objectMapper.readValue(response.body(), BookDto.class);
}

ProblemDetailDto problem = tryReadProblem(response);

throw switch (status) {
    case 401 -> new AuthenticationException(problem);
    case 403 -> new AccessDeniedException(problem);
    case 404 -> new ResourceNotFoundException(problem);
    case 409 -> new StateConflictException(problem);
    case 412 -> new PreconditionFailedException(problem);
    case 422 -> new ValidationException(problem);
    default -> new RemoteRequestException(status, problem);
};
```

ProblemDetailDto và các exception là kiểu do ứng dụng định nghĩa. tryReadProblem cần xử lý body trống, media type không đúng, JSON sai định dạng và giữ lại status HTTP thực tế ngay cả khi decode lỗi.

## 7. Quyết định retry và hành động sau lỗi

Không nên coi mọi 4xx là transient. Bảng dưới đây là chính sách khởi đầu; API contract và nghiệp vụ có thể yêu cầu khác.

| Status | Retry nguyên request? | Hành động ưu tiên |
|---|---|---|
| 400 | Không | Sửa URI, header, tham số hoặc cấu trúc request |
| 401 | Không lặp mù; có thể gửi lại một lần sau khi refresh thành công | Thực hiện authentication flow đúng scheme |
| 403 | Không | Kiểm tra quyền/scope/policy hoặc dừng |
| 404 | Thường không | Xác minh route/resource; polling chỉ khi hợp đồng hỗ trợ |
| 409 | Không lặp nguyên trạng | Tải trạng thái mới, giải quyết xung đột, tạo request mới nếu nghiệp vụ cho phép |
| 412 | Không lặp với validator cũ | Đọc representation/ETag mới, merge hoặc yêu cầu quyết định |
| 422 | Không | Sửa dữ liệu/validation; không retry payload giống hệt |

### 7.1. 401 và refresh token

Nếu API dùng OAuth 2.0 Bearer token, client có thể refresh khi nhận được lỗi invalid_token theo hợp đồng và refresh credential còn hiệu lực. Luồng an toàn cần:

- Chỉ refresh khi status/challenge/error code cho biết credential có thể được làm mới.
- Đồng bộ refresh để nhiều request cùng hết hạn không tạo hàng loạt refresh request.
- Gửi lại request tối đa theo policy, thường một lần.
- Bảo đảm request body có thể replay nếu cần gửi lại.
- Nếu refresh thất bại, kết thúc authentication flow và yêu cầu đăng nhập lại.
- Không log access token, refresh token hoặc header Authorization.

### 7.2. 409 và giải quyết xung đột

409 thường đòi hỏi tải trạng thái mới hoặc thực hiện hành động nghiệp vụ khác. Ví dụ, khi username đã tồn tại, client có thể yêu cầu người dùng chọn username khác. Khi đơn hàng đã được giao, client phải dừng thao tác hủy và hiển thị trạng thái hiện tại.

Nếu server trả mã xung đột ổn định, client có thể ánh xạ từng trường hợp sang UI hoặc workflow phù hợp. Không nên tự động retry chỉ vì một xung đột có thể sẽ biến mất sau vài mili giây.

### 7.3. 412 và optimistic concurrency

Khi cập nhật bằng ETag/If-Match:

1. GET representation và lưu ETag.
2. Người dùng sửa dữ liệu.
3. PUT/PATCH kèm If-Match bằng ETag đã đọc.
4. Nếu server trả 412, tải representation/ETag mới.
5. So sánh thay đổi, merge an toàn hoặc yêu cầu người dùng xử lý.
6. Chỉ gửi request mới sau khi đã quyết định nội dung mới và dùng validator mới.

Cơ chế này ngăn **lost update**: client cũ không âm thầm ghi đè thay đổi của client khác. Không bỏ If-Match để “làm cho request chạy qua”.

## 8. Thiết kế API server trả lỗi nhất quán

Một API tốt cần thống nhất cách chọn status, mã lỗi, response schema và header.

### 8.1. Ma trận hợp đồng ví dụ

| Tình huống | Status | code ví dụ | Hành vi server |
|---|---:|---|---|
| JSON hỏng cú pháp | 400 | MALFORMED_REQUEST | Không chạy nghiệp vụ |
| Thiếu token hoặc token hết hạn | 401 | INVALID_CREDENTIAL | Trả WWW-Authenticate phù hợp |
| Token hợp lệ nhưng thiếu quyền | 403 | INSUFFICIENT_PERMISSION | Từ chối; không tiết lộ dữ liệu nhạy cảm |
| ID không tồn tại | 404 | RESOURCE_NOT_FOUND | Không trả representation của resource |
| Trạng thái không cho phép thao tác | 409 | STATE_CONFLICT | Cung cấp conflict code an toàn |
| ETag không khớp If-Match | 412 | PRECONDITION_FAILED | Không áp dụng cập nhật có điều kiện |
| Body hợp lệ về cú pháp nhưng sai quy tắc | 422 | VALIDATION_FAILED | Trả lỗi trường theo schema |

Bảng là một hợp đồng mẫu. Nếu API hiện có dùng 400 cho validation hoặc 404 để che giấu quyền truy cập, client phải tuân theo quy ước đã công bố.

### 8.2. Ví dụ tạo ProblemDetail trong Spring

```java
@ExceptionHandler(OrderValidationException.class)
ResponseEntity<ProblemDetail> handleValidation(
        OrderValidationException ex) {

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.UNPROCESSABLE_ENTITY,
        "The submitted order violates validation rules."
    );

    problem.setType(URI.create(
        "https://api.example/problems/order-validation"
    ));
    problem.setTitle("Order validation failed");
    problem.setProperty("code", "ORDER_VALIDATION_FAILED");
    problem.setProperty("errors", ex.violations());

    return ResponseEntity
        .status(HttpStatus.UNPROCESSABLE_ENTITY)
        .contentType(MediaType.APPLICATION_PROBLEM_JSON)
        .body(problem);
}
```

Spring Framework hỗ trợ ProblemDetail và extension properties trong các phiên bản hiện đại. Cần xác nhận cấu hình Jackson và Spring Boot đang dùng để serialize extension members đúng định dạng. Ví dụ lược bỏ phần xử lý các exception khác.

### 8.3. Trả 401 đúng challenge

Ví dụ response Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="catalog", error="invalid_token"
Content-Type: application/problem+json

{
  "type": "https://api.example/problems/invalid-credential",
  "title": "Authentication required",
  "status": 401,
  "code": "INVALID_CREDENTIAL"
}
```

Challenge phải phản ánh scheme thực tế và hướng dẫn xác thực theo chuẩn. Không đưa token, thông tin đăng nhập hoặc lý do nội bộ nhạy cảm vào response.

### 8.4. Không để body lỗi tiết lộ nội bộ

Một response lỗi có thể được chuyển tới người dùng cuối, log tập trung hoặc hệ thống tích hợp khác. Chỉ đưa thông tin cần thiết để client hành động:

- Mã lỗi công khai và ổn định.
- Mô tả an toàn, không chứa secret.
- Field path và validation code phù hợp.
- Request ID/trace ID để hỗ trợ tra cứu.
- Thông tin retry/validator khi có hợp đồng rõ.

Không đưa stack trace, SQL query, hostname nội bộ, tên class Java, đường dẫn máy chủ, token hoặc dữ liệu của tenant khác vào body lỗi.

## 9. Xử lý body lỗi không chuẩn hoặc không đầy đủ

Client cần chuẩn bị cho các tình huống response không theo hợp đồng lý tưởng:

- Status 4xx không có body.
- Body trống nhưng Content-Length bằng 0.
- Content-Type là text/plain hoặc HTML từ proxy/gateway.
- application/problem+json nhưng JSON bị hỏng.
- Field status trong body khác HTTP status thực tế.
- Extension field mới xuất hiện hoặc có kiểu không mong đợi.
- Server trả thông báo có thể bản địa hóa hoặc chứa dữ liệu không an toàn.

Một chiến lược fallback an toàn:

1. Lấy status HTTP thực tế và headers trước.
2. Nếu content type là Problem Details và body parse được, dùng type, code và extension đã biết.
3. Nếu body không parse được, tạo lỗi generic dựa trên status và request ID.
4. Không để lỗi parse body che mất status ban đầu.
5. Không hiển thị nguyên văn body không tin cậy cho người dùng mà chưa lọc/kiểm soát.

Không nên yêu cầu mọi client phải hiểu mọi extension field. Client nên bỏ qua field không biết và chỉ phụ thuộc vào trường hợp đồng cam kết.

## 10. Quan sát và ghi log lỗi

Để phân tích lỗi tích hợp, nên ghi nhận có chọn lọc:

| Trường | Mục đích |
|---|---|
| Upstream/service name | Xác định hệ thống phụ thuộc |
| HTTP method và route template | Xác định thao tác, tránh lưu URL chứa ID |
| HTTP status | Phân loại kết quả giao thức |
| Problem type hoặc code | Phân loại nguyên nhân theo hợp đồng |
| Exception category | Phân biệt HTTP response error với transport failure |
| Request ID / trace ID | Tra cứu log và trace tương ứng |
| Attempt number | Phân biệt lần thử và tổng call |
| Duration | Đo độ trễ và phát hiện timeout |
| Retry decision | Giải thích vì sao client có hoặc không gửi lại |

Không ghi Authorization, cookie, password, refresh token, payload cá nhân hoặc toàn bộ body mặc định. Khi cần điều tra payload, dùng dữ liệu đã che và cơ chế truy cập có kiểm soát.

Metrics nên có tập nhãn hữu hạn như upstream, method, route template, status class và error category. Không dùng request ID, user ID hoặc URL đầy đủ làm metric label vì cardinality sẽ tăng rất nhanh.

## 11. Kiểm thử hợp đồng cho bảy status

Unit test cho hàm ánh xạ exception hữu ích, nhưng chưa đủ. Cần kiểm thử HTTP client thực sự nhận và xử lý response.

| Test case | Response giả lập | Điều cần xác minh |
|---|---|---|
| Request sai cú pháp | 400 + Problem Details | Ánh xạ lỗi request; không retry |
| Token hết hạn | 401 + WWW-Authenticate | Refresh theo policy tối đa một lần; không log token |
| Thiếu quyền | 403 | Không refresh/retry mù; lỗi quyền được giữ đúng |
| Resource không tồn tại | 404 | Ánh xạ not found; không biến thành null tùy tiện |
| Trạng thái xung đột | 409 + code | Chuyển sang workflow giải quyết xung đột |
| ETag cũ | 412 | Không gửi lại body cũ với validator mới |
| Validation nghiệp vụ | 422 + errors | Parse field violations và hiển thị đúng |
| Body lỗi trống | 4xx không body | Vẫn có exception chứa status |
| Body JSON lỗi | 4xx + malformed Problem Details | Fallback không che status gốc |
| Content type khác | 4xx + text/html | Không parse sai kiểu hoặc làm lộ HTML |
| status body lệch HTTP | HTTP 422, body status 400 | Ghi nhận contract violation, dùng status HTTP thực tế |
| Extension field mới | 422 + field lạ | Bỏ qua field chưa biết, vẫn xử lý field chuẩn |

Công cụ có thể dùng:

- MockRestServiceServer cho kiểm thử request/response của RestTemplate và RestClient theo API Spring tương ứng.
- WireMock hoặc MockWebServer cho HTTP stub server thực, đặc biệt khi cần kiểm thử header, content type, body lỗi, redirect hoặc kết nối.
- WebTestClient để kiểm thử endpoint server; outbound WebClient thường phù hợp hơn với HTTP stub server khi cần kiểm tra client behavior.
- Test helper riêng để xác minh số lần gửi request, đặc biệt cho refresh token và retry.

Một test tốt cần assert cả status, exception type, error code, header liên quan và số attempt. Đừng chỉ assert “có exception”.

## 12. Ví dụ tình huống tích hợp

### Tình huống A: cập nhật sản phẩm bị 412

1. Service A GET /products/p-42, nhận ETag product-v7.
2. Người dùng chỉnh sửa giá.
3. Service A gửi PUT với If-Match bằng product-v7.
4. Service B đã cập nhật sản phẩm thành product-v8 trước đó và trả 412.
5. Service A GET lại representation mới, hiển thị thay đổi hiện tại và yêu cầu merge hoặc xác nhận.
6. Sau khi có nội dung cập nhật mới, client gửi request mới với ETag product-v8.

Nếu client tự thay header thành product-v8 nhưng vẫn gửi payload cũ, dữ liệu mới của Service B có thể bị ghi đè.

### Tình huống B: tạo đơn hàng trả 422

Client gửi JSON hợp lệ nhưng số lượng sản phẩm vượt hạn mức. Server trả 422 với code QUANTITY_LIMIT_EXCEEDED và lỗi ở items[0].quantity. Adapter ánh xạ thành ValidationException; UI gắn lỗi vào đúng trường. Người dùng sửa số lượng rồi gửi lại request mới.

Không retry tự động vì cùng payload không thể trở nên hợp lệ nếu không có thay đổi dữ liệu hoặc quy tắc.

### Tình huống C: 401 rồi refresh token

Client nhận 401 với challenge cho biết token không còn hợp lệ. Token manager làm mới access token, rồi gửi lại một lần. Nếu lần hai vẫn 401, client kết thúc luồng xác thực và báo lỗi. Nếu nhận 403, client không refresh vô hạn mà kiểm tra scope/quyền được cấp.

## 13. Checklist thiết kế và vận hành

Trước khi tích hợp một HTTP API, xác nhận:

- [ ] Hợp đồng định nghĩa rõ ý nghĩa của 400, 401, 403, 404, 409, 412 và 422.
- [ ] Client dùng status HTTP thực tế để phân loại kết quả.
- [ ] API công bố Problem Details hoặc schema lỗi tương đương.
- [ ] Mã type/code ổn định; client không phụ thuộc vào chuỗi detail.
- [ ] 401 có WWW-Authenticate đúng scheme; refresh token có giới hạn.
- [ ] 403 không bị nhầm thành token hết hạn.
- [ ] 404 được xử lý theo policy tài nguyên và bảo mật.
- [ ] 409 có workflow giải quyết trạng thái.
- [ ] 412 dùng validator/ETag; client không bỏ điều kiện để ghi đè dữ liệu.
- [ ] 422 có cấu trúc validation errors nhất quán.
- [ ] Body lỗi trống, sai content type hoặc JSON hỏng đều có fallback.
- [ ] Exception miền giữ status, code và request ID cần thiết.
- [ ] Retry policy không gửi lại request 4xx một cách mù quáng.
- [ ] Logs/metrics/traces không làm lộ secret hoặc dữ liệu nhạy cảm.
- [ ] Test xác minh status, headers, body, exception và số lần gửi.

## 14. Câu hỏi tự kiểm tra

1. Một request có JSON sai cú pháp và một request có JSON hợp lệ nhưng ngày kết thúc trước ngày bắt đầu. API có thể dùng 400 và 422 như thế nào để phân biệt?
2. Vì sao client không nên refresh token vô hạn khi nhận 403?
3. Khi nhận 404, có thể kết luận tài nguyên chắc chắn không tồn tại không? Giải thích vai trò của policy bảo mật.
4. Khác biệt cốt lõi giữa 409 và 412 là gì? Nêu một ví dụ cho từng status.
5. Tại sao client không nên tự cập nhật ETag sau 412 rồi gửi lại body cũ?
6. Vì sao nên phân loại theo code hoặc type thay vì so sánh nội dung detail?
7. Nếu server trả HTTP 422 nhưng body Problem Details không parse được, client nên giữ thông tin nào?
8. Với một thao tác POST bị 401, khi nào gửi lại request sau refresh token là an toàn và cần kiểm tra khả năng nào của request body?

## 15. Tài liệu tham khảo

- **RFC 9110 — HTTP Semantics:** định nghĩa status code 400, 401, 403, 404, 409, 412, 422 và các điều kiện request. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** định dạng application/problem+json, thành viên chuẩn và extension members. https://www.rfc-editor.org/rfc/rfc9457
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer authentication, WWW-Authenticate và lỗi invalid_token. https://www.rfc-editor.org/rfc/rfc6750
- **RFC 9110 — Conditional Requests:** ETag, If-Match và các precondition trong HTTP Semantics. https://www.rfc-editor.org/rfc/rfc9110#section-13
- **Spring Framework — REST Clients:** cách xử lý status và response bằng RestClient/WebClient. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — Error Responses:** ProblemDetail, ErrorResponse và ResponseEntityExceptionHandler. https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html

Các API và kiểu exception cụ thể phụ thuộc phiên bản JDK, Spring Framework và HTTP connector của dự án. Hãy đối chiếu phiên bản dependency đang dùng và kiểm thử với response thực tế của upstream trước khi phát hành.
