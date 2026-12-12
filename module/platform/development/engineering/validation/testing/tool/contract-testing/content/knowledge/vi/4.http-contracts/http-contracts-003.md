# Header, Content-Type và thương lượng nội dung

Một API có thể trả đúng mã trạng thái và body JSON, nhưng consumer vẫn không đọc được kết quả nếu thiếu hoặc sai header. Ví dụ, Order Service gửi JSON tới Inventory Service nhưng provider chỉ chấp nhận `text/plain`; hoặc client yêu cầu `application/json` trong khi provider trả XML. Đó là những lỗi **hợp đồng HTTP** ở phần metadata của thông điệp.

Trong contract testing với Java/Spring, cần kiểm tra cả cách consumer tạo request lẫn cách provider chọn representation và trả response. Pact cho phép mô tả kỳ vọng header tại từng interaction rồi xác minh trên provider; Pact Broker lưu contract và kết quả theo phiên bản; Spring Cloud Contract có thể sinh test provider và stub dựa trên contract có header. Bài học này tập trung vào ý nghĩa của `Content-Type`, `Accept`, thương lượng nội dung và cách kiểm thử các hành vi liên quan mà không ràng buộc vào những chi tiết truyền tải không cần thiết.

## 1. Header là một phần của hợp đồng HTTP

HTTP header là các trường metadata đi kèm request hoặc response. Một header có thể quyết định **provider hiểu body như thế nào**, **consumer được nhận định dạng gì**, hoặc **hành vi giao tiếp** như xác thực, idempotency, caching và correlation.

Ví dụ một request giữ hàng:

```http
POST /api/reservations HTTP/1.1
Host: inventory.internal
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-451-reserve
Authorization: Bearer <test-token>

{
  "sku": "SKU-451",
  "quantity": 2
}
```

Một response thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-451
Vary: Accept

{
  "reservationId": "res-451",
  "status": "RESERVED"
}
```

Trong ví dụ này:

- `Content-Type` trong **request** thông báo body được gửi theo media type `application/json`.
- `Accept` trong **request** biểu thị representation mà consumer chấp nhận ở **response**.
- `Idempotency-Key` giúp provider nhận diện request được gửi lại theo quy ước của API.
- `Authorization` mang thông tin xác thực; phải kiểm tra chính sách sử dụng nhưng không lưu token thật vào contract.
- `Content-Type` trong **response** mô tả representation của body trả về.
- `Location` chỉ đến tài nguyên vừa tạo nếu API cam kết cung cấp đường dẫn này.
- `Vary: Accept` thông báo rằng những response dùng chung một URL có thể khác nhau tùy header `Accept`, quan trọng với cache trung gian.

Không phải mọi header xuất hiện trên mạng đều cần kiểm tra chính xác. `Date`, `Server`, `Content-Length` hoặc trace ID do hạ tầng sinh thường thay đổi theo runtime. Contract nên giữ những header mà consumer thực sự phụ thuộc và những header quyết định việc giao tiếp có đúng hay không.

### Những quy tắc cú pháp đáng nhớ

Tên HTTP field là **không phân biệt chữ hoa/chữ thường**: `Content-Type`, `content-type` và `CONTENT-TYPE` cùng biểu thị một field. Tuy nhiên, **giá trị header không có một quy tắc so sánh chung**; mỗi field có cú pháp và ngữ nghĩa riêng. Chẳng hạn media type có quy tắc riêng, còn token xác thực hoặc khóa idempotency có thể phân biệt chữ hoa/chữ thường.

Một số field có thể biểu diễn nhiều giá trị qua danh sách, nhưng không được tùy ý nối hay tách các header khác nhau. Đặc biệt, `Set-Cookie` có quy tắc riêng. Khi test, nên dùng bộ phân tích header của HTTP client/framework thay vì tự tách chuỗi bằng dấu phẩy nếu chưa biết ngữ pháp của field.

## 2. Phân biệt Content-Type và Accept

Đây là khác biệt quan trọng nhất khi kiểm thử nội dung HTTP.

| Header | Bên thường gửi | Trả lời câu hỏi | Ví dụ |
|---|---|---|---|
| `Content-Type` của request | Consumer | **Body tôi đang gửi có định dạng gì?** | `application/json` |
| `Accept` của request | Consumer | **Tôi có thể nhận những định dạng response nào?** | `application/json, application/xml;q=0.5` |
| `Content-Type` của response | Provider | **Body tôi trả về thực tế có định dạng gì?** | `application/json` |
| `Content-Language` của response | Provider | **Nội dung dành cho ngôn ngữ nào?** | `vi` |
| `Content-Encoding` của response | Provider | **Body được mã hóa/nén như thế nào?** | `gzip` |

`Content-Type` mô tả **representation đang có**; `Accept` diễn đạt **sở thích và giới hạn của representation mong muốn**. Hai header này không thay thế nhau. Consumer gửi `Content-Type: application/json` không có nghĩa provider chắc chắn phải trả JSON nếu consumer không yêu cầu hoặc API không cam kết điều đó.

Với request có body JSON, quy ước thực tế là gửi `Content-Type: application/json`. Với response JSON có body, provider phải công bố media type tương ứng. Request GET không có body thường không cần `Content-Type`; đặt header này cho mọi request không tạo thêm giá trị và đôi khi khiến kiểm thử bị ràng buộc vô ích.

### Media type và tham số

Một media type có dạng:

```text
type/subtype[; parameter=value]

application/json
application/json; charset=UTF-8
application/problem+json
application/vnd.example.reservation.v2+json
multipart/form-data; boundary=abc123
```

`application/json` là JSON thông thường. `application/problem+json` dành cho representation kiểu Problem Details. `application/vnd.example.reservation.v2+json` là ví dụ media type riêng của nhà cung cấp, có thể dùng để công bố một representation có phiên bản.

Với JSON, `charset` không nên được dùng làm cơ chế thay đổi ngầm cách mã hóa: JSON trao đổi qua mạng được mã hóa UTF-8 theo đặc tả hiện hành. Một số hệ thống vẫn thêm `charset=UTF-8` vào `Content-Type`; khi kiểm thử cần quyết định thật sự có phụ thuộc vào cách viết header đó hay chỉ cần media type JSON tương thích.

`boundary` trong `multipart/form-data` có vai trò khác: nó quyết định cách tách các phần body. Không nên cố định một boundary ngẫu nhiên trong hợp đồng nếu giá trị có thể thay đổi theo HTTP client. Test nên kiểm tra media type multipart và nội dung từng phần theo cách tương thích với cơ chế mã hóa thực tế.

## 3. Cơ chế thương lượng nội dung (content negotiation)

Thương lượng nội dung là quá trình chọn representation phù hợp với khả năng của provider và yêu cầu từ consumer. Trong HTTP, `Accept` là tín hiệu chính để client thông báo các media type response chấp nhận được.

Ví dụ:

```http
GET /api/products/SKU-451 HTTP/1.1
Accept: application/json, application/xml;q=0.4
```

Consumer ưu tiên JSON với chất lượng mặc định `q=1`, và chấp nhận XML với `q=0.4` nếu provider có hỗ trợ. Tham số `q` là mức độ ưu tiên tương đối trong khoảng từ `0` tới `1`; `q=0` nghĩa là representation đó không được chấp nhận, có xét các quy tắc về độ cụ thể và ưu tiên áp dụng.

Một số ví dụ:

| Giá trị `Accept` | Ý nghĩa cho consumer |
|---|---|
| `application/json` | Chấp nhận JSON |
| `application/json, application/xml;q=0.5` | Ưu tiên JSON; cũng chấp nhận XML với mức ưu tiên thấp hơn |
| `application/*` | Chấp nhận các subtype trong nhóm `application` theo quy tắc wildcard |
| `*/*` | Chấp nhận bất kỳ media type nào |
| `application/json;q=0` | Không chấp nhận JSON theo chính lựa chọn đó |
| Không gửi `Accept` | Không giới hạn media type được chấp nhận bằng header này; provider áp dụng chính sách mặc định |

Không nên viết một thuật toán tự chọn representation bằng cách lấy phần tử đứng đầu chuỗi `Accept`. Việc lựa chọn còn phụ thuộc `q`, wildcard, độ cụ thể và tập định dạng provider thực sự hỗ trợ.

### Luồng thương lượng

```mermaid
sequenceDiagram
    participant C as Consumer / HTTP client
    participant P as Provider / Spring MVC
    C->>P: POST /api/reservations
    Note over C,P: Content-Type: application/json
    Note over C,P: Accept: application/json
    P->>P: Kiểm tra Content-Type request
    P->>P: Chọn representation response theo Accept
    alt Hỗ trợ cả hai
        P-->>C: 201 + Content-Type: application/json
    else Không hỗ trợ media type request
        P-->>C: 415 Unsupported Media Type
    else Không có response representation phù hợp
        P-->>C: 406 Not Acceptable theo chính sách API
    end
```

Mỗi nhánh thể hiện một tình huống kiểm thử riêng. Thứ tự kiểm tra lỗi và mã lỗi có thể phụ thuộc routing/framework; không nên giả định request có nhiều lỗi cùng lúc phải luôn trả một mã duy nhất nếu hợp đồng chưa quy định.

## 4. 415, 406 và những lỗi dễ nhầm

Với API chỉ nhận request JSON và chỉ trả response JSON, các tình huống thường gặp là:

| `Content-Type` request | `Accept` request | Tình huống | Kết quả dự kiến theo hợp đồng ví dụ |
|---|---|---|---|
| `application/json` | `application/json` | Request hợp lệ về media type | Tiếp tục xử lý nghiệp vụ; có thể trả `201` |
| `text/plain` | `application/json` | Body gửi bằng media type không được hỗ trợ | `415 Unsupported Media Type` |
| `application/json` | `application/xml` | Consumer chỉ chấp nhận XML, provider chỉ trả JSON | `406 Not Acceptable` nếu API thực thi thương lượng nghiêm ngặt |
| `application/json` | `*/*` | Consumer chấp nhận mọi media type | Provider có thể chọn JSON |
| `application/json` | Không gửi `Accept` | Không hạn chế media type response bằng `Accept` | Provider có thể chọn JSON mặc định |
| `application/json` | `application/json;q=0` | JSON bị đánh dấu không chấp nhận | `406` trong chính sách chỉ có JSON và không chọn representation khác |
| `application/json` | `application/json` | Body khai báo JSON nhưng cú pháp JSON sai | Thường `400 Bad Request`; đây là lỗi parse body, không phải lỗi thương lượng |

**415 Unsupported Media Type** nói về định dạng **nội dung request** mà server không thể hoặc không chấp nhận xử lý. **406 Not Acceptable** nói về representation **response** theo điều kiện thương lượng từ client. Việc provider có bắt buộc trả `406` hay có thể bỏ qua lựa chọn của client phụ thuộc chuẩn và chính sách API; contract nên ghi rõ hành vi đã thống nhất. Với các endpoint Spring MVC khai báo `consumes` và `produces`, lỗi 415/406 thường được framework xử lý khi không tìm được mapping tương ứng.

**400 Bad Request** có thể xảy ra khi body JSON sai cú pháp dù `Content-Type` đúng. **422 Unprocessable Content** có thể dành cho nội dung hợp lệ về cú pháp nhưng không đáp ứng điều kiện nghiệp vụ, nếu API chọn chính sách này. Không nên dùng 415 để biểu thị “số lượng âm” nếu media type JSON vẫn được hỗ trợ.

Chú ý một HTTP response lỗi cũng có thể chứa body và `Content-Type`. Ví dụ API có thể thống nhất mọi lỗi trả `application/problem+json`. Khi đó, consumer cần biết lúc nào nhận Problem Details và cách chấp nhận representation đó. Không nên mặc định `application/problem+json` và `application/json` là cùng một media type chỉ vì cả hai có cấu trúc JSON.

## 5. Thiết kế hợp đồng header cho một API Java/Spring

Giả sử Order Service gọi Inventory Service để tạo reservation. Hai bên thống nhất:

- Endpoint: `POST /api/reservations`.
- Request body: JSON gồm `sku` và `quantity`.
- Request phải có `Content-Type: application/json` và `Accept: application/json` trong profile tích hợp này.
- Request có `Idempotency-Key` để tránh trùng tác động phụ theo chính sách đã thỏa thuận.
- Khi thành công: `201 Created`, response JSON có `reservationId` và `status`.
- Nếu request dùng media type không hỗ trợ: `415`.
- Nếu yêu cầu response chỉ là XML, provider chỉ hỗ trợ JSON và thương lượng nghiêm ngặt: `406`.
- Nếu API thêm representation khác theo phiên bản, phải kiểm tra các consumer đang sử dụng representation cũ trước khi thay đổi mặc định.

Tương tác thành công:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-451

{"sku":"SKU-451","quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-451","status":"RESERVED"}
```

Tình huống không hỗ trợ request media type:

```http
POST /api/reservations HTTP/1.1
Content-Type: text/plain
Accept: application/json

sku=SKU-451&quantity=2
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"title":"Unsupported Media Type","status":415}
```

Đây là một thỏa thuận minh họa; ứng dụng thật có thể chọn cách mã hóa lỗi khác. Nếu công bố `application/problem+json` cho lỗi, cần kiểm tra contract cho response lỗi, cấu hình handler và chính sách thương lượng đã chọn.

## 6. Khai báo consumes và produces trong Spring MVC

Trong Spring Boot, `@PostMapping` có thể khai báo media type được chấp nhận ở request và media type được cung cấp ở response:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService reservationService;

    ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<ReservationResponse> reserve(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateReservationRequest request) {

        ReservationResponse response =
            reservationService.reserve(request, key);

        return ResponseEntity.status(HttpStatus.CREATED)
            .contentType(MediaType.APPLICATION_JSON)
            .body(response);
    }
}

record CreateReservationRequest(String sku, int quantity) {}
record ReservationResponse(String reservationId, String status) {}
```

`consumes` giới hạn media type request dùng để ánh xạ tới handler. `produces` mô tả media type response mà handler có thể tạo, được Spring sử dụng khi xét `Accept`. `@RequestBody` cho phép HTTP message converter đọc body; Jackson thường xử lý `application/json` khi được cấu hình. `ResponseEntity` cho phép đặt mã trạng thái và header response.

Đoạn code mô tả đường thành công; dự án cần thêm validation, exception handling, cơ chế lưu idempotency và test state phù hợp. Kết quả thực tế phụ thuộc các mapping, converter và handler khác trong ứng dụng. Không thể kết luận mọi lỗi media type sẽ luôn có đúng response body như ví dụ nếu chưa định nghĩa handler cho chúng.

### Kiểm thử với MockMvc

Một bộ test cho hợp đồng media type có thể kiểm tra cả kết quả thành công, request sai media type và `Accept` không tương thích:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReservationHttpContractTest {

    @Autowired MockMvc mvc;

    @Test
    void acceptsJsonAndReturnsJson() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-json-451")
                .content("""
                    {"sku":"SKU-451","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.status").value("RESERVED"));
    }

    @Test
    void rejectsUnsupportedRequestMediaType() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.TEXT_PLAIN)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", "test-plain-451")
                .content("sku=SKU-451&quantity=2"))
            .andExpect(status().isUnsupportedMediaType());
    }

    @Test
    void rejectsUnacceptableResponseMediaType() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_XML)
                .header("Idempotency-Key", "test-xml-451")
                .content("""
                    {"sku":"SKU-451","quantity":2}
                    """))
            .andExpect(status().isNotAcceptable());
    }
}
```

Test thành công cần dữ liệu SKU và dịch vụ tương ứng trong môi trường test; hãy tạo fixture cô lập để test không phụ thuộc database dùng chung. Các test trên minh họa chính sách “chỉ nhận và trả JSON” của controller ví dụ; nếu ứng dụng có message converter, error handler hoặc route khác đáp ứng XML thì kết quả phải được chỉnh theo hợp đồng thật.

`contentTypeCompatibleWith(MediaType.APPLICATION_JSON)` thường phù hợp hơn việc so sánh cả chuỗi header `Content-Type` từng ký tự, vì response có thể chứa tham số được phép như `charset`. Khi contract yêu cầu media type vendor cụ thể, cần assert media type cụ thể đó và các tham số có ý nghĩa.

## 7. Pact: kiểm tra consumer thực sự gửi header và provider thực sự trả gì

Pact consumer test tạo mock server từ những interaction đã mô tả. Consumer phải sử dụng **HTTP client thật của ứng dụng** để gọi mock server, qua đó chứng minh client có gắn `Content-Type`, `Accept` và các header nghiệp vụ theo hợp đồng. Provider verification phát lại request tương ứng trên ứng dụng provider và kiểm tra response.

Ví dụ Pact JVM/JUnit 5 cho tương tác thành công, lược bỏ import và phần cài đặt `InventoryClient`:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(consumer = "Order Service", provider = "Inventory Service")
    RequestResponsePact reserveItem(PactDslWithProvider builder) {
        return builder
            .given("SKU-451 is available")
            .uponReceiving("a JSON reservation request")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "Idempotency-Key", "order-451"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-451")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveItem")
    void sendsExpectedHeadersAndReadsResponse(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        Reservation result = client.reserve(
            "SKU-451", 2, "order-451");

        assertEquals("RESERVED", result.status());
    }
}
```

Ở đây, request header là một phần expectation của Pact: nếu `InventoryClient` quên `Accept` hay gửi sai `Content-Type`, interaction có thể không được match. `Content-Type` của response là phần provider phải đáp ứng khi được xác minh. Giá trị `Idempotency-Key = order-451` được cố định **cho tình huống minh họa**, không có nghĩa production phải luôn dùng khóa này.

Trong API thực tế, lựa chọn matcher header nên phù hợp với ngữ nghĩa. Ví dụ `Content-Type: application/json; charset=UTF-8` và `Content-Type: application/json` có thể cần được xem là tương thích theo chính sách API; Pact có khả năng cấu hình matcher để tránh yêu cầu chuỗi header giống hệt không cần thiết. Ngược lại, nếu client phụ thuộc `application/vnd.example.reservation.v2+json`, matcher chỉ chấp nhận “bất kỳ chuỗi nào” sẽ bỏ lọt breaking change.

### Test các nhánh thương lượng riêng biệt

Đừng chỉ viết một Pact cho đường thành công. Nếu consumer thật có nhánh xử lý lỗi media type, hãy mô tả tương tác có ý nghĩa:

| Interaction | Request quan trọng | Response cần xác minh |
|---|---|---|
| Tạo reservation JSON | `Content-Type: application/json`, `Accept: application/json` | `201`, response JSON |
| Không hỗ trợ request | `Content-Type: text/plain` | `415` và media type lỗi được cam kết |
| Không thể thương lượng | `Accept: application/xml`, provider chỉ trả JSON | `406` nếu đây là chính sách đã thỏa thuận |
| Phiên bản representation | `Accept: application/vnd.example.reservation.v2+json` | Media type và shape v2 đúng hợp đồng |
| Đường lỗi nghiệp vụ | JSON hợp lệ nhưng quantity sai | Mã lỗi nghiệp vụ và representation lỗi đúng quy ước |

Provider state dùng cho Pact phải tái tạo được, ví dụ `given("SKU-451 is available")`. Lỗi 415/406 thông thường không cần fixture tồn kho phức tạp; tuy nhiên nếu provider security filter chặn trước, test phải kiểm soát được authentication để kết quả phản ánh chính xác nhánh muốn kiểm tra.

Trong Pact Broker, lưu từng hợp đồng cùng phiên bản consumer và kết quả provider verification cùng phiên bản provider. Trước triển khai, `can-i-deploy` giúp xác định tổ hợp phiên bản có kết quả xác minh phù hợp. Công cụ không thể đảm bảo những header hoặc nhánh thương lượng chưa được consumer mô tả sẽ tự động được kiểm tra.

## 8. Spring Cloud Contract: tạo kiểm thử provider và stub cho media type

Spring Cloud Contract (SCC) phù hợp khi provider quản lý contract, sinh kiểm thử xác minh trên ứng dụng Spring và phát hành stub artifact để consumer sử dụng. Header có thể được mô tả trong DSL cùng request, response và body.

Ví dụ contract Groovy cho request JSON:

```groovy
Contract.make {
    description "Create a reservation with JSON content negotiation"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            header("Accept", "application/json")
            header("Idempotency-Key", "scc-order-451")
        }
        body(
            sku: "SKU-451",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-451",
            status: "RESERVED"
        )
    }
}
```

Generated provider test kiểm tra response của endpoint khi nhận request theo contract. Stub sinh ra từ cùng contract giúp consumer thử gửi header và đọc response mà không cần bật toàn bộ Inventory Service. Để không làm test phụ thuộc dữ liệu cũ, provider cần cung cấp fixture hoặc base test thiết lập SKU cùng kết quả mong đợi.

Có thể tạo contract riêng cho request dùng `text/plain` và response `415`. Việc này bổ sung bằng chứng rằng provider có hành vi được công bố khi media type sai. Với header động như correlation ID, nên xác định matcher hoặc chỉ kiểm tra sự có mặt/định dạng nếu contract thật yêu cầu, tránh khóa test vào ID tình cờ.

SCC có nhiều cách tổ chức contract và stub; điều quan trọng là consumer sử dụng đúng **phiên bản stub** tương ứng với hợp đồng provider định phát hành. Nếu đổi default representation hoặc bỏ media type cũ, phải cập nhật contract và chạy lại consumer tests phù hợp trước khi triển khai.

## 9. Header thương lượng khác: ngôn ngữ và nén

### 9.1. Accept-Language và Content-Language

`Accept-Language` cho biết ngôn ngữ consumer ưu tiên; `Content-Language` mô tả ngôn ngữ dành cho nội dung trả về.

Ví dụ:

```http
GET /api/catalog/SKU-451 HTTP/1.1
Accept: application/json
Accept-Language: vi, en;q=0.7
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language, Accept

{"name":"Bàn phím cơ","sku":"SKU-451"}
```

Hợp đồng cần quyết định nếu nội dung tiếng Việt không có sẵn, provider fallback sang tiếng Anh hay trả lỗi; ngôn ngữ nào được chọn và trường nào được dịch. `Accept-Language` thể hiện ưu tiên, không mặc nhiên đảm bảo provider phải có mọi bản dịch. Nếu representation thay đổi theo ngôn ngữ hoặc media type, `Vary` cần phản ánh các request header tham gia lựa chọn khi response được cache phù hợp.

Với Pact, nếu consumer phụ thuộc vào fallback, hãy viết interaction cho từng tình huống hoặc bổ sung provider test kiểm tra kết quả. Với một ứng dụng không cung cấp nội dung đa ngôn ngữ, không nên bắt mọi response phải có `Content-Language` chỉ vì header này tồn tại trong chuẩn HTTP.

### 9.2. Accept-Encoding và Content-Encoding

`Accept-Encoding: gzip, br` báo cho server các content coding mà client có thể giải mã. `Content-Encoding: gzip` nói rằng representation đã được mã hóa theo coding đó. Đây là **thương lượng nén/nội dung mã hóa**, khác với media type do `Content-Type` công bố.

Ví dụ response JSON được nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
```

Body thực tế là byte nén, nhưng sau khi giải mã vẫn là JSON. HTTP client/framework thường xử lý nén tự động, nên contract test phía ứng dụng không nhất thiết phải cố định `gzip` trong mọi trường hợp. Nếu ứng dụng có yêu cầu rõ về compression, cần một test giao thức ở lớp thích hợp. Đừng hiểu `Content-Encoding` là encoding ký tự của JSON.

## 10. Header ảnh hưởng đến hành vi nghiệp vụ

Ngoài thương lượng nội dung, một số header có ý nghĩa hợp đồng vì chúng ảnh hưởng đến xử lý của provider hoặc cách consumer dùng kết quả.

| Header | Cam kết có thể quan trọng | Cách kiểm tra |
|---|---|---|
| `Authorization` | Request có hoặc không có quyền được xử lý thế nào | Dùng token test và kiểm thử bảo mật tương ứng; không publish secret |
| `Idempotency-Key` | Replay cùng khóa có tạo tác động phụ lần hai không | Contract cho hình dạng request + test stateful kiểm tra replay |
| `If-Match` | Chỉ cập nhật khi ETag/version khớp | Test cập nhật thành công và phản hồi khi version không khớp |
| `ETag` | Token đại diện phiên bản tài nguyên, phục vụ điều kiện cập nhật/cache | Kiểm tra có mặt/định dạng và các request điều kiện liên quan |
| `Retry-After` | Client cần chờ bao lâu sau phản hồi hạn chế hoặc tạm thời không phục vụ | Test status cùng header đúng cú pháp và logic retry của client |
| `Location` | Consumer được dẫn tới tài nguyên mới tạo | Test status `201`, URI phù hợp và khả năng truy cập nếu cần |
| `X-Correlation-ID` hoặc `traceparent` | Cho phép theo dõi giao dịch qua nhiều dịch vụ | Test truyền/ghi nhận ID theo chính sách, tránh cố định ID runtime |
| `Vary` | Cache cần phân biệt response theo request header nào | Test các representation và cache behavior khi triển khai qua cache |

Một contract chỉ kiểm tra `Idempotency-Key` có mặt chưa chứng minh provider bảo toàn idempotency. Nếu replay tạo hai reservation, header đúng kiểu vẫn không cứu được nghiệp vụ. Tương tự, việc response có `ETag` chưa chứng minh provider xử lý `If-Match` đúng khi hai request cập nhật đồng thời. Với các cam kết trạng thái, cần integration hoặc scenario test bổ sung.

## 11. Thiết kế matcher header để bền vững

Một contract tốt phải đủ chặt để bắt breaking change và đủ linh hoạt để tránh thất bại vì biểu diễn không có ý nghĩa. Khi thiết kế matcher:

1. **Phân loại header bắt buộc:** `Content-Type` trên request JSON, `Accept` khi client phụ thuộc representation, mã phiên bản media type hoặc header nghiệp vụ phải có.
2. **Chọn quy tắc so khớp theo ngữ nghĩa field:** tên field không phân biệt hoa/thường; media type nên được so sánh theo cú pháp của media type, không phải chỉ dựa vào cách viết chuỗi.
3. **Không cố định các giá trị động không cần thiết:** token thật, correlation ID, thời gian, boundary multipart và content length thường không nên thành literal expectation.
4. **Không dùng matcher quá rộng:** `Content-Type` chấp nhận mọi chuỗi có thể bỏ lọt XML khi consumer chỉ giải mã JSON; `Accept` sai có thể khiến provider chọn representation không tương thích.
5. **Đối chiếu cả consumer và provider:** consumer test xác nhận request mà mã gọi thực sự tạo; provider verification xác nhận response provider thực sự trả.
6. **Mô tả các nhánh lỗi riêng:** với những lỗi `415` và `406` đã công bố, cần tình huống test rõ ràng để tránh chỉ xác minh happy path.

Một số điểm dễ gây flaky test:

- So sánh nguyên chuỗi `application/json;charset=UTF-8` với `application/json; charset=utf-8` dù API chỉ cam kết JSON tương thích.
- Bắt thứ tự tuyệt đối các giá trị ở header dạng danh sách khi ngữ nghĩa không yêu cầu thứ tự đó.
- Đòi `Content-Length` bằng một số cụ thể, trong khi body encoding/compression hoặc truyền tải thay đổi.
- Đòi cùng một trace ID trong nhiều build.
- Ghi trực tiếp access token vào Pact file, SCC contract hoặc log CI.
- Dùng mock có cấu hình header khác với HTTP client thật của consumer.

Matcher là biểu thức của hợp đồng: có ý nghĩa gì thì kiểm tra đúng ý nghĩa đó. Nếu không chắc một header có quan trọng với consumer không, hãy xác định đường code nào đọc hoặc phụ thuộc header trước khi thêm expectation.

## 12. Phát hiện thay đổi phá vỡ tích hợp và đưa vào CI/CD

Thay đổi body JSON không phải nguyên nhân duy nhất khiến API phá vỡ consumer. Các thay đổi header và chính sách thương lượng cũng có thể là breaking change:

| Thay đổi từ provider | Rủi ro |
|---|---|
| Response từ `application/json` chuyển sang `application/xml` | Client chỉ hỗ trợ JSON có thể không deserialize được |
| Chuyển sang media type vendor mới mà không duy trì media type cũ | Client có `Accept` cố định không còn representation tương thích |
| Bắt buộc `Content-Type` mới cho request cũ | Consumer cũ có thể nhận `415` |
| Bỏ `application/json` khỏi tập representation được cung cấp | Consumer yêu cầu JSON nhận `406` theo chính sách strict |
| Đổi cấu trúc lỗi từ JSON thường sang `application/problem+json` không có giai đoạn chuyển đổi | Nhánh xử lý lỗi của client có thể thất bại |
| Đổi fallback của `Accept-Language` | Văn bản hiển thị thay đổi ngoài dự kiến |
| Bỏ `Vary: Accept` khi có cache và nhiều representation | Cache có thể trả representation dành cho consumer khác |
| Thay đổi cách hiểu `Idempotency-Key` | Retry có thể tạo giao dịch trùng |

Với **Pact**, consumer CI nên chạy test client và publish Pact gắn phiên bản/commit; provider CI lấy hợp đồng liên quan, chạy verification với dữ liệu test cô lập và publish kết quả. `can-i-deploy` dùng bằng chứng đó để đánh giá phiên bản định triển khai. Với **Spring Cloud Contract**, provider build chạy generated tests và phát hành stub có phiên bản; consumer test dùng đúng stub artifact tương ứng. Hai công cụ không tự phát hiện những expectation header chưa được ghi trong contract.

Đối với API công khai, ngoài test interaction còn nên xác minh OpenAPI, so sánh các phiên bản media type/header được công bố và duy trì chính sách deprecation. Với API bên thứ ba, adapter test bằng mock/stub kiểm tra client gửi `Content-Type` và `Accept` đúng tài liệu; sandbox smoke test và monitoring bổ sung bằng chứng về provider thật vì bạn không kiểm soát phiên bản triển khai của vendor.

Khi test fail do `406`, `415` hoặc response sai `Content-Type`, nên lưu log ở mức đủ phân tích: request method/path, media type đã gửi, `Accept` mong muốn, status nhận được, response `Content-Type`, tên interaction và phiên bản consumer/provider. Hãy loại bỏ token và dữ liệu nhạy cảm khỏi log, Pact artifact và báo cáo CI.

## 13. Checklist khi thiết kế HTTP contract

- [ ] Xác định request có body hay không; nếu có, media type request được hỗ trợ là gì.
- [ ] Phân biệt chính xác `Content-Type` request, `Accept` request và `Content-Type` response.
- [ ] Mỗi representation của response có media type và shape dữ liệu được công bố.
- [ ] Có chính sách rõ ràng khi client yêu cầu representation không được hỗ trợ.
- [ ] Có tình huống test cho `415`, `406` nếu API cam kết dùng các mã này.
- [ ] Phân biệt lỗi sai media type, sai cú pháp body và sai quy tắc nghiệp vụ.
- [ ] Header bắt buộc cho xác thực, idempotency hoặc versioning được kiểm tra đúng phạm vi.
- [ ] Media type vendor, tham số và quy tắc fallback được kiểm tra theo ngữ nghĩa, tránh so sánh nguyên chuỗi không cần thiết.
- [ ] Nếu response thay đổi theo `Accept`, `Accept-Language` hoặc `Accept-Encoding`, đã xét tác động tới cache và `Vary`.
- [ ] Consumer test dùng HTTP client/adapter thật; provider verification chạy trên ứng dụng thật.
- [ ] Fixture và provider state đủ cô lập để các test chạy độc lập.
- [ ] Pact và kết quả verification, hoặc SCC contract/stub, được gắn với phiên bản truy vết được.
- [ ] Không publish credential thật, token, dữ liệu cá nhân hoặc các header nhạy cảm vào artifact kiểm thử.
- [ ] Những thay đổi về media type và quy tắc thương lượng được review như breaking change tiềm năng.

Header là thành phần của lời hứa giao tiếp giữa consumer và provider, không chỉ là dữ liệu phụ đi kèm body. Kiểm thử `Content-Type` giúp xác nhận hai bên hiểu cùng representation; kiểm thử `Accept` giúp xác nhận provider có thể đáp ứng định dạng consumer chấp nhận; kiểm thử các header nghiệp vụ giúp ngăn lỗi tích hợp tinh vi. Khi các kỳ vọng đó được đưa vào Pact, Spring Cloud Contract và pipeline CI/CD với cách so khớp thích hợp, nhóm có thể phát hiện sớm những thay đổi làm hỏng giao tiếp dù endpoint và cấu trúc JSON không đổi.
