# Biểu thức tham chiếu dữ liệu request trong response khi được hỗ trợ

## 1. Bài toán: response phản ánh dữ liệu được gửi lên

Trong một số HTTP API, response không chỉ chứa dữ liệu provider tự tính toán mà còn phản ánh một phần request. Ví dụ:

- Endpoint tạo đơn hàng trả lại `clientRequestId` mà consumer đã gửi để đối chiếu.
- Endpoint echo dùng cho kiểm thử trả lại `message` từ JSON body.
- Endpoint tra cứu trả lại `sku` lấy từ path hoặc query parameter.
- Endpoint xử lý bất đồng bộ trả lại correlation ID từ header.

Giả sử `order-service` gửi yêu cầu đến `inventory-service`:

~~~http
POST /v1/inventory/echo HTTP/1.1
Content-Type: application/json
X-Correlation-Id: corr-12345

{
  "sku": "SKU-42",
  "note": "reserve later"
}
~~~

Response dự kiến:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "receivedSku": "SKU-42",
  "receivedNote": "reserve later",
  "correlationId": "corr-12345"
}
~~~

Nếu một stub luôn trả `receivedSku = "SKU-42"`, test consumer chỉ minh họa một fixture cố định. Khi consumer gửi `SKU-99`, một stub đúng ý nghĩa echo phải phản ánh `SKU-99` thay vì tiếp tục trả `SKU-42`.

Spring Cloud Contract (SCC) có các **biểu thức động tham chiếu request từ response**, thường được sử dụng qua DSL `fromRequest()` trong những phiên bản và backend hỗ trợ. Chúng giúp diễn tả quan hệ giữa dữ liệu đầu vào và đầu ra thay vì lặp một chuỗi literal ở hai nơi.

Đây là bài trong chương **DSL hợp đồng HTTP** thuộc module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions, provider verification, tạo stub đến CI/CD. Trọng tâm ở đây là cú pháp, semantics và giới hạn **request-derived response values** trong SCC, không phải mọi dạng response templating nói chung.

Sau bài này, bạn có thể:

1. Nhận ra khi nào dùng tham chiếu động thay vì response mẫu tĩnh.
2. Mô tả dữ liệu lấy từ request body, header, query, path và các thuộc tính khác.
3. Phân biệt kết quả khi sinh provider tests và khi sinh stubs.
4. Viết contract Groovy DSL kết hợp với Spring controller thật.
5. Kiểm tra khả năng hỗ trợ của phiên bản SCC, DSL và stub backend đang dùng.
6. Phòng tránh test giả, phản chiếu dữ liệu nhạy cảm và matcher quá rộng.

## 2. Tham chiếu request trong response có nghĩa gì?

Một biểu thức tham chiếu request mô tả **quan hệ phụ thuộc dữ liệu**:

~~~text
Request:
  body.sku            = "SKU-42"
  header.X-Correlation-Id = "corr-12345"

Response:
  body.receivedSku    = request.body.sku
  body.correlationId  = request.header.X-Correlation-Id
~~~

Trong hợp đồng:

- **Nguồn** là một phần của request mà consumer gửi.
- **Đích** là một phần của response mà consumer kỳ vọng.
- **Biểu thức** giải thích dữ liệu đích phải được dẫn xuất từ nguồn như thế nào.

Điểm quan trọng: **tham chiếu không tự làm provider triển khai echo**. Nó chỉ đưa quy tắc vào contract; provider implementation phải thực sự đọc và trả dữ liệu đó. Generated provider tests cần xác minh quy tắc, còn stubs cần mô phỏng nó theo cơ chế backend được hỗ trợ.

Không phải tất cả response đều nên tham chiếu request. Nếu server có quyền tính giá, xác thực trạng thái đơn hàng hay lấy dữ liệu từ database, việc trả lại nguyên giá trị consumer gửi có thể sai nghiệp vụ.

## 3. Khi nào nên và không nên dùng?

| Tình huống | Dùng request reference? | Lý do |
|---|---|---|
| Response trả lại correlation ID từ request header | Thường phù hợp | Hợp đồng yêu cầu bảo toàn định danh |
| Endpoint echo trả lại một field JSON | Phù hợp | Quan hệ đầu vào–đầu ra là behavior chính |
| Response xác nhận SKU từ path | Có thể phù hợp | SKU được dùng như request identifier |
| Server tính tồn kho thật | Không thay giá trị tính toán bằng request echo | Quantity phải đến từ dữ liệu provider |
| Server cấp ID mới | Thường không dùng request reference cho ID server-generated | ID phải do provider sinh |
| Response trả giá trị đã chuẩn hóa | Chỉ nếu DSL/backend mô tả được đúng phép chuẩn hóa | Echo trực tiếp có thể sai |
| Response trả token hoặc password từ request | Không nên | Nguy cơ lộ thông tin nhạy cảm |
| API kiểm tra signature hoặc authorization | Không dùng echo làm bằng chứng security | Cần kiểm thử security riêng |

Ví dụ ngược: nếu consumer gửi `requestedQuantity: 5` và provider chỉ có 2 sản phẩm, response `confirmedQuantity` phải phản ánh nghiệp vụ, không được cố định bằng `fromRequest().body('$.requestedQuantity')` chỉ để làm test pass.

## 4. Cấu trúc chung của HTTP contract trong Spring Cloud Contract

Một contract Groovy DSL thông thường có dạng:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Describe one meaningful HTTP behavior"

    request {
        method POST()
        url "/v1/echo"
        headers {
            contentType(applicationJson())
        }
        body(message: "hello")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            echoedMessage: fromRequest().body('$.message')
        )
    }
}
~~~

Tệp ví dụ có thể đặt tại:

`src/test/resources/contracts/order-service/echo/post_echo_message_200.groovy`

Đây là DSL minh họa hướng tiếp cận **Groovy**. Khả năng phân giải `fromRequest()`, tên các method cụ thể, dạng path và khả năng sinh stub phụ thuộc phiên bản Spring Cloud Contract và backend được cấu hình. Một phiên bản công cụ cũ không nhất thiết hỗ trợ mọi reference; nếu parser báo không nhận biểu thức, cần kiểm tra phiên bản thay vì tự đổi syntax một cách suy đoán.

### Hai chiều sử dụng cùng contract

Spring Cloud Contract thường lấy DSL làm nguồn để tạo:

1. **Generated provider test:** kiểm tra implementation có đáp ứng request/response contract.
2. **Generated stub:** mô phỏng provider cho consumer tests khi dùng Stub Runner hoặc WireMock stub.

Khi có request-derived response, hai đầu ra phải giữ đúng ý nghĩa quan hệ động. Nhưng cách thể hiện kỹ thuật có thể khác giữa test generator và stub generator.

## 5. Những phần request có thể tham chiếu

Trong các phiên bản SCC hỗ trợ `fromRequest()`, những đường dẫn lấy dữ liệu thường gặp gồm:

| Biểu thức Groovy DSL (mang tính minh họa) | Ý nghĩa | Cần chú ý |
|---|---|---|
| `fromRequest().body('$.sku')` | Lấy field `sku` trong JSON request body | Request body cần có dạng JSON phù hợp |
| `fromRequest().header('X-Correlation-Id')` | Lấy giá trị một request header | Kiểm tra thiếu header và header nhiều giá trị |
| `fromRequest().query('region')` | Lấy query parameter `region` | Có thể là một giá trị hoặc nhiều giá trị tùy API/tool |
| `fromRequest().path(1)` | Lấy segment của path theo chỉ số mà DSL hỗ trợ | Chỉ số/định nghĩa segment phải kiểm chứng |
| `fromRequest().method()` | Lấy HTTP method | Cần phân biệt method name và text formatting |
| `fromRequest().url()` | Lấy URL request | Có thể chứa path/query, encoding cần chú ý |

Không xem bảng là cam kết mọi method có cùng kết quả trên mọi version. Tên method, path indexing và serialization phải kiểm tra trong tài liệu hoặc test nhỏ của phiên bản đang dùng. Đặc biệt, **không tự giả định chỉ số path bắt đầu từ 0 hay 1** nếu chưa kiểm tra.

Một request source có thể được tham chiếu ở nhiều vị trí response tùy khả năng DSL. Nhưng không thể suy ra rằng mọi loại HTTP response (headers, cookies, binary body, streaming) đều hỗ trợ cùng loại biểu thức.

## 6. Ví dụ chính: phản chiếu JSON body và correlation header

Giả sử contract tên:

`post_inventory_echo_200.groovy`

### 6.1. Groovy DSL

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Echoes SKU and correlation ID from the request"

    request {
        method POST()
        url "/v1/inventory/echo"

        headers {
            contentType(applicationJson())
            header("X-Correlation-Id", "corr-12345")
        }

        body(
            sku: "SKU-42",
            note: "reserve later"
        )
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }

        body(
            receivedSku: fromRequest().body('$.sku'),
            receivedNote: fromRequest().body('$.note'),
            correlationId: fromRequest().header("X-Correlation-Id")
        )
    }
}
~~~

Biểu thức mô tả:

| Nơi lấy dữ liệu | Đích response | Giá trị của request ví dụ |
|---|---|---|
| JSONPath `$.sku` trong request body | `receivedSku` | `SKU-42` |
| JSONPath `$.note` trong request body | `receivedNote` | `reserve later` |
| Request header `X-Correlation-Id` | `correlationId` | `corr-12345` |

Nếu backend sinh stub hỗ trợ response templating đúng cách và request matcher cho phép giá trị khác, stub có thể phản ánh input mới. Nhưng **request matcher trong ví dụ đang dùng giá trị literal**, nên không được kết luận stub sẽ nhận mọi SKU. Muốn thử nhiều SKU, cần thiết kế request matching rule phù hợp (xem phần tiếp theo).

### 6.2. Provider Spring Boot thực tế

~~~java
record EchoRequest(String sku, String note) {}

record EchoResponse(
    String receivedSku,
    String receivedNote,
    String correlationId
) {}

@RestController
@RequestMapping("/v1/inventory")
class InventoryEchoController {

    @PostMapping("/echo")
    EchoResponse echo(
            @RequestBody EchoRequest request,
            @RequestHeader("X-Correlation-Id") String correlationId
    ) {
        return new EchoResponse(
            request.sku(),
            request.note(),
            correlationId
        );
    }
}
~~~

Trong ứng dụng thật, cần imports, validation, error handling và authentication nếu API yêu cầu. Mục tiêu của controller minh họa là thể hiện provider **tự thực hiện quan hệ echo**; contract expression không tạo controller.

### 6.3. Luồng dữ liệu

~~~mermaid
flowchart TD
    A["HTTP request /v1/inventory/echo"] --> B["JSON body: sku, note"]
    A --> C["Header: X-Correlation-Id"]
    B --> D["Spring controller"]
    C --> D
    D --> E["EchoResponse: receivedSku, receivedNote, correlationId"]
    F["SCC Groovy contract"] --> G["Generated provider verification"]
    F --> H["Generated WireMock stub khi được hỗ trợ"]
    G --> D
    H --> I["Consumer HTTP client test"]
~~~

Provider verification gửi request đến ứng dụng đang chạy và so response theo contract. Consumer test dùng stub mô phỏng provider; hai bước bổ sung cho nhau, không thay thế nhau.

## 7. Biểu thức động không tự mở rộng phạm vi request matcher

Một lỗi hiểu nhầm:

> “Response dùng fromRequest nên stub nhận được mọi request.”

Không đúng. **Request matching** và **response templating** là hai phần khác nhau.

Với contract request:

~~~groovy
body(sku: "SKU-42")
~~~

Stub có thể chỉ match `SKU-42` (tùy cách converter tạo stub). Consumer gửi `SKU-99` có thể nhận 404 từ stub vì request không match, dù response DSL có dùng `fromRequest()`.

Để cho phép một tập SKU, cần matching rule cho request và một example value để generated provider test sử dụng.

### 7.1. Phân biệt giá trị consumer và producer

Spring Cloud Contract có biểu thức động phân biệt giá trị dùng phía consumer và giá trị/matcher dùng phía producer. Cặp tên DSL thường gặp:

- `consumer(...)`: giá trị nhìn từ consumer side.
- `producer(...)`: giá trị hoặc matcher nhìn từ producer/provider side.

Trong **request**, consumer cần một ví dụ cụ thể để gửi, còn phía provider/stub có thể cần matcher rộng hơn. Trong **response**, vai trò của ví dụ và matcher có thể ngược lại. Để tránh nhầm, hãy luôn kiểm tra hướng consumer/producer của từng block thay vì nhớ máy móc một công thức cho cả request lẫn response.

Ví dụ ý định cho request body:

~~~groovy
body(
    sku: value(
        consumer("SKU-42"),
        producer(regex("SKU-[0-9]+"))
    )
)
~~~

Đoạn này minh họa ý nghĩa của matcher; cú pháp chính xác của `value`/`regex` và cách nó được chuyển thành WireMock request matcher phải được xác nhận với phiên bản SCC của dự án. Không trộn `consumer/producer` với `client/server` tùy tiện nếu DSL version đang dùng chỉ chấp nhận một kiểu gọi.

### 7.2. Giá trị mẫu và matching rule là hai phần khác nhau

| Thành phần | Mục đích |
|---|---|
| Example value `SKU-42` | Giúp generated test có đầu vào cụ thể |
| Regex matcher `SKU-[0-9]+` | Cho phép một tập input hợp lệ ở phía matching |
| `fromRequest().body('$.sku')` | Liên kết giá trị response với request đã match |

Đừng dùng `.*` cho mọi SKU chỉ để stub trả dữ liệu linh hoạt. Matcher quá rộng có thể cho phép client gửi input sai format mà consumer test vẫn xanh.

## 8. Điều gì xảy ra trong generated provider test?

Khi build chạy SCC test generation, công cụ diễn giải contract và sinh provider-side test theo khả năng DSL.

Với request-derived response, generated test có thể cần:

1. Chọn hoặc xây dựng request body/headers/URL cụ thể theo contract.
2. Gửi request tới provider implementation.
3. Tính/kiểm tra expected response dựa trên request sample và semantics của expression.
4. Báo mismatch nếu controller không phản ánh dữ liệu như contract yêu cầu.

Ví dụ request test gửi `sku=SKU-42` và correlation `corr-12345`. Provider implementation trả `receivedSku=SKU-99` sẽ sai quan hệ, ngay cả khi response có kiểu string đúng.

Không mặc định mọi generator hiện tại tạo assertion động trực tiếp ở runtime. Một số expression có thể được giải quyết thành example values khi sinh test; cơ chế và phạm vi hỗ trợ khác nhau theo version. **Bằng chứng cuối cùng là generated test thực sự chạy và fail đúng khi cố ý thay đổi provider behavior.**

### Provider test không phải consumer stub

Generated provider test xác minh code thật. Nếu chỉ bật stubs nhưng không chạy generated tests, consumer có thể kiểm tra với response động mà provider implementation chưa hỗ trợ.

## 9. Điều gì xảy ra trong generated stub?

SCC có thể sinh stub mappings cho WireMock theo cấu hình. Với một số biểu thức request-derived, stub backend dùng **response templating** để tạo response từ request hiện tại.

Khái niệm:

~~~text
Consumer gửi:
  {"sku":"SKU-42"}
Stub trả:
  {"receivedSku":"SKU-42"}

Consumer gửi:
  {"sku":"SKU-99"}
Stub trả:
  {"receivedSku":"SKU-99"}
~~~

Điều kiện gồm:

- Request matcher phải match được cả hai request (không chỉ một sample).
- Stub backend phải có khả năng tham chiếu request đã match.
- Response templating cần được bật/được sinh phù hợp với version và workflow.
- JSON escaping, missing fields và content type phải được xử lý đúng.

Nếu backend chỉ sinh response body tĩnh, `fromRequest` có thể không tạo được behavior echo như mong đợi. Điều này phải được phát hiện trong consumer stub test, không bỏ qua.

### Minh họa WireMock templating — không phải cú pháp SCC DSL

Một số backend WireMock hỗ trợ template dạng Handlebars cho dữ liệu request, ví dụ:

~~~text
{{request.headers.X-Correlation-Id}}
{{jsonPath request.body '$.sku'}}
~~~

Đây chỉ là ví dụ **ý niệm WireMock response templating**. Tên helper, cách truy xuất header, cú pháp escape và khả năng được SCC converter sinh ra phụ thuộc WireMock/SCC version. Không paste trực tiếp biểu thức WireMock vào SCC Groovy DSL rồi giả định plugin sẽ hiểu. Ưu tiên viết contract DSL theo khả năng được hỗ trợ và kiểm tra stub mapping được sinh.

## 10. Tham chiếu JSON request body bằng JSONPath

Một trường hợp phổ biến là lấy một property từ request JSON:

~~~json
{
  "order": {
    "id": "ORD-1042",
    "items": [
      { "sku": "SKU-42", "quantity": 2 }
    ]
  },
  "clientRequestId": "req-849"
}
~~~

Các đường dẫn JSONPath có ý nghĩa:

| JSONPath | Dữ liệu |
|---|---|
| `$.clientRequestId` | `req-849` |
| `$.order.id` | `ORD-1042` |
| `$.order.items[0].sku` | `SKU-42` |
| `$.order.items[0].quantity` | Number 2 |

Nếu DSL version hỗ trợ:

~~~groovy
response {
    status OK()
    body(
        acceptedRequestId: fromRequest().body('$.clientRequestId'),
        acceptedOrderId: fromRequest().body('$.order.id')
    )
}
~~~

### Những giới hạn cần nhớ

1. JSONPath chỉ có ý nghĩa khi request body được diễn giải như JSON.
2. Field có thể không tồn tại, tồn tại với null hoặc chứa kiểu khác.
3. JSONPath trả mảng, object hay scalar có thể cần cách serialize khác nhau.
4. Không phải mọi hàm/extension JSONPath đều được tất cả backend hỗ trợ.
5. Với body binary, XML hoặc plain text, không mặc định cú pháp `$.field` hoạt động.

Khi request shape phức tạp, hãy dùng một ví dụ tối thiểu rồi bổ sung dần. Nếu không có bằng chứng generator hỗ trợ JSONPath mong muốn, dùng literal response và test nghiệp vụ độc lập sẽ an toàn hơn việc ngụy tạo dynamic reference.

## 11. Tham chiếu request headers

Request header thường được dùng cho correlation ID hoặc request metadata:

~~~http
POST /v1/orders/validate HTTP/1.1
Content-Type: application/json
X-Correlation-Id: corr-1009

{"sku":"SKU-42"}
~~~

Response có thể phản ánh:

~~~json
{
  "correlationId": "corr-1009",
  "valid": true
}
~~~

DSL minh họa:

~~~groovy
response {
    status OK()
    body(
        correlationId: fromRequest().header("X-Correlation-Id"),
        valid: true
    )
}
~~~

### Header case-insensitivity và multi-value

Theo HTTP, tên header không phân biệt chữ hoa/chữ thường. Nhưng DSL/converter/template helper có thể có quy tắc tra cứu và serialization riêng. Hãy kiểm tra:

- Consumer gửi `X-Correlation-Id` hay `x-correlation-id` thì stub có cùng kết quả không?
- Header có thể vắng mặt không?
- Nếu có nhiều giá trị, expression chọn giá trị đầu, danh sách hay format khác?
- Có khoảng trắng thừa cần chuẩn hóa không?
- Framework có gộp hoặc thêm header không?

Nếu API yêu cầu correlation ID bắt buộc, tạo contract cho request thiếu header (thường là lỗi) thay vì coi việc thiếu source như một chuỗi rỗng hợp lệ.

## 12. Tham chiếu query parameter

Một số API muốn response thể hiện tiêu chí truy vấn mà client đã sử dụng:

~~~http
GET /v1/search?region=ap-southeast&limit=20 HTTP/1.1
Accept: application/json
~~~

Response:

~~~json
{
  "appliedRegion": "ap-southeast",
  "appliedLimit": 20,
  "items": []
}
~~~

DSL có thể tham chiếu `fromRequest().query('region')` cho giá trị được gửi lên khi version tương ứng hỗ trợ. Tuy nhiên, **query parameter từ HTTP ban đầu là text**. Nếu response schema yêu cầu number 20 mà query source là string `"20"`, không nên mặc định converter tự đổi type thành integer.

Nếu provider có logic parse, default, clamp hoặc normalize query parameters, hãy kiểm tra behavior đó bằng test riêng hoặc mô tả expected value tĩnh theo từng case:

- `limit=20` → response `appliedLimit=20` dạng number.
- Thiếu `limit` → response default theo policy, ví dụ 10.
- `limit=bad` → validation error theo API.

Tham chiếu trực tiếp chỉ chính xác nếu output thực sự giữ cùng giá trị và cùng semantics mà API cam kết.

### Query parameters lặp

~~~http
GET /v1/search?tag=new&tag=featured HTTP/1.1
~~~

Một expression lấy `tag` có thể có ambiguity: trả một giá trị hay danh sách? Hãy xác nhận converter/backend hỗ trợ multi-value query theo cách nào. Không viết contract response scalar nếu API thực tế trả array.

## 13. Tham chiếu path segment

Ví dụ endpoint:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
~~~

Response:

~~~json
{
  "requestedSku": "SKU-42",
  "quantity": 5
}
~~~

Một DSL có hỗ trợ path extraction có thể dùng một biểu thức như:

~~~groovy
response {
    status OK()
    body(
        requestedSku: fromRequest().path(1),
        quantity: 5
    )
}
~~~

**Lưu ý quan trọng:** `path(1)` ở đây chỉ minh họa dạng API. Không khẳng định nó chọn `SKU-42` trong mọi version. Cách đánh số path index và sự hiện diện của leading slash, context path hay path normalization phải được kiểm tra bằng generated output và request thực tế.

Khi path có nhiều segment:

~~~text
/v1/tenants/T-9/inventory/SKU-42
~~~

Hãy tránh hard-code chỉ số thiếu kiểm soát. Nếu router hoặc API version prefix thay đổi, index có thể không còn đại diện cho cùng business identifier. Có thể chọn một contract với URL concrete, kiểm tra path param bằng controller integration tests và chỉ dùng dynamic extraction khi index semantics đã được xác minh.

## 14. Tham chiếu method hoặc URL: khi nào có ích?

Một endpoint diagnostics có thể trả method và URL đã nhận:

~~~json
{
  "method": "POST",
  "uri": "/v1/echo"
}
~~~

Trong DSL hỗ trợ, các dạng `fromRequest().method()` và `fromRequest().url()` có thể được dùng để diễn đạt nguồn từ request.

Tuy nhiên:

- Một URL phía proxy có thể khác URL ứng dụng nhận.
- Scheme/host có thể được xác định bởi gateway hoặc Forwarded headers.
- Query string và percent-encoding có thể được chuẩn hóa.
- Context path có thể khác giữa test server và production deployment.

Nếu response chỉ cần canonical path, không tham chiếu toàn bộ raw URL một cách mơ hồ. Xác định API contract muốn trả raw client URL, forwarded URL hay path do ứng dụng nhận.

## 15. Tính động ở request và response có thể độc lập

SCC DSL có thể dùng giá trị động/matcher ở nhiều vị trí. Cần phân biệt:

| Cơ chế | Điều nó giải quyết |
|---|---|
| Request matcher | Những requests nào phù hợp contract/stub |
| Request example | Request cụ thể để generated provider test sử dụng |
| Response matcher | Những responses nào được coi là hợp lệ |
| Response example | Giá trị sample trả cho consumer stub nếu phù hợp |
| Request-derived response expression | Dữ liệu response lấy từ request nào |

Ví dụ contract có thể yêu cầu request `sku` khớp regex và response `receivedSku` phản ánh chính request đó. Nhưng muốn chứng minh điều này cho **mọi SKU hợp lệ** thì một generated provider test với một sample là chưa đủ; cần thêm test cases hoặc property-based/integration tests nếu invariant quan trọng.

Một contract test thường kiểm tra **một số interaction đại diện**, không phải chứng minh toàn bộ hàm echo đúng trên mọi input.

## 16. Provider-side code: triển khai quan hệ, không mô phỏng matcher

Provider controller nên xử lý dữ liệu business:

~~~java
@RestController
class RequestCorrelationController {

    @PostMapping("/v1/requests/acknowledge")
    ResponseEntity<Map<String, Object>> acknowledge(
            @RequestBody Map<String, Object> payload,
            @RequestHeader("X-Correlation-Id") String correlationId
    ) {
        Object requestId = payload.get("clientRequestId");

        if (!(requestId instanceof String value) || value.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "clientRequestId is required"
            );
        }

        return ResponseEntity.ok(Map.of(
            "acceptedRequestId", value,
            "correlationId", correlationId,
            "accepted", true
        ));
    }
}
~~~

Đoạn này là ví dụ Java/Spring mang tính định hướng: cần imports, test configuration và validation/security phù hợp với phiên bản Java/Spring của dự án. Tên trường business `acceptedRequestId` không nhất thiết phải là tên trường request `clientRequestId`; DSL expression có thể lấy nguồn từ một path và đặt vào một key response khác.

### Tách echo với server-generated data

Nếu response còn có một ID do server cấp:

~~~json
{
  "acceptedRequestId": "req-849",
  "serverOperationId": "op-3109"
}
~~~

Trường đầu có thể tham chiếu request body. Trường thứ hai phải được provider sinh hoặc trả từ storage/service, và contract dùng matcher/expression tương ứng với behavior đó. Không gắn `fromRequest` cho `serverOperationId` nếu client không gửi nó.

## 17. Generated provider tests và test bổ sung

Một generated provider test có thể xác nhận:

- Route tồn tại.
- Request mẫu được xử lý.
- HTTP status và headers.
- Body fields có các giá trị/quan hệ được mô tả.

Những gì chưa chắc được bảo đảm bởi một contract:

- Input khác sample.
- Giá trị boundary và malformed JSON.
- Null/missing/header nhiều giá trị.
- Concurrency, idempotency và retry.
- Các invariant nghiệp vụ khác.

Hãy bổ sung Spring integration tests cho các quy tắc quan trọng. Ví dụ một test với input thứ hai:

~~~java
@Test
void echoesAnotherSkuWithoutUsingAFixedResponse() {
    RestClient client = RestClient.create(
        "http://localhost:" + port
    );

    Map<String, Object> request = Map.of(
        "sku", "SKU-99",
        "note", "check again"
    );

    Map<?, ?> response = client.post()
        .uri("/v1/inventory/echo")
        .header("X-Correlation-Id", "corr-99999")
        .contentType(MediaType.APPLICATION_JSON)
        .body(request)
        .retrieve()
        .body(Map.class);

    assertThat(response).isNotNull();
    assertThat(response.get("receivedSku")).isEqualTo("SKU-99");
    assertThat(response.get("correlationId")).isEqualTo("corr-99999");
}
~~~

Đây là test minh họa, không phải code đã biên dịch; cần imports, `port` từ random-port Spring test và cấu hình liên quan. Mục tiêu là bắt implementation vô tình luôn trả sample `SKU-42`.

## 18. Tạo stub và kiểm tra echo bằng hai input

Giả sử project đã sinh và khởi chạy WireMock stubs qua Spring Cloud Contract Stub Runner. Một kiểm tra có ích:

~~~text
Case A
  POST /v1/inventory/echo
  request sku: SKU-42
  expected receivedSku: SKU-42

Case B
  POST /v1/inventory/echo
  request sku: SKU-99
  expected receivedSku: SKU-99
~~~

Nếu A pass và B không match request, lỗi nằm ở **request matcher**. Nếu B match nhưng response vẫn trả `SKU-42`, lỗi có thể nằm ở **response templating** hoặc ở cách DSL được converter hỗ trợ. Nếu B match và response đúng, nghĩa là stub hoạt động với hai ví dụ; không tự suy ra mọi edge case sẽ pass.

### Xác định nguồn lỗi

| Quan sát | Phần cần kiểm tra |
|---|---|
| Stub trả 404 cho SKU mới | Request matcher/path/body trong stub mapping |
| Stub trả response cố định | Converter có sinh template? Backend có bật templating? |
| Stub trả chuỗi template literal | Response templating không được thực thi |
| Stub tạo JSON không hợp lệ | Escaping, quoting và content type |
| Generated provider test fail nhưng stub test pass | Provider implementation hoặc fixture không khớp contract |
| Generated provider test pass nhưng stub test fail | Stub generation, matching hoặc templating backend |

Đây là lý do bài kiểm tra đầy đủ nên bao gồm **provider generated tests và consumer stub tests**, không chỉ nhìn vào DSL source.

## 19. Chuỗi, number, boolean và JSON escaping

Khi phản chiếu request value vào JSON response, kiểu dữ liệu phải được giữ đúng.

Request:

~~~json
{
  "quantity": 5,
  "priority": true,
  "note": "A quote: \"ready\""
}
~~~

Response yêu cầu:

~~~json
{
  "receivedQuantity": 5,
  "receivedPriority": true,
  "receivedNote": "A quote: \"ready\""
}
~~~

Nếu template engine đặt mọi extracted value vào một chuỗi JSON bằng cách thêm dấu ngoặc kép, response có thể trở thành:

~~~json
{
  "receivedQuantity": "5",
  "receivedPriority": "true"
}
~~~

Đó là **mismatch kiểu dữ liệu**, dù nhìn bằng mắt các giá trị có vẻ giống nhau. Khi dùng request-derived response values:

- Kiểm tra extracted JSON number còn là number.
- Kiểm tra boolean còn là boolean.
- Kiểm tra string chứa dấu ngoặc kép/backslash được escape hợp lệ.
- Kiểm tra Unicode và newline.
- Không nối chuỗi JSON bằng tay nếu backend có cơ chế serialize an toàn.

SCC converter và WireMock templating có thể có khả năng và cách xử lý khác nhau. Nếu không thể bảo toàn type theo contract, không nên dùng một template mang tính minh họa để thay cho verification đúng nghĩa.

## 20. Missing fields và null không giống nhau

So sánh ba request:

~~~json
{"sku":"SKU-42"}
~~~

~~~json
{"sku":"SKU-42","note":null}
~~~

~~~json
{"sku":"SKU-42","note":""}
~~~

Nếu expression `fromRequest().body('$.note')` được dùng, hệ thống cần quy định behavior khi:

1. JSONPath không tìm thấy field.
2. Field có giá trị null.
3. Field có empty string.

Không mặc định cả ba trường hợp đều biến thành `""` hoặc đều biến thành `null`. Cách xử lý có thể khác giữa stub helper, converter và provider runtime.

Thiết kế contract rõ ràng:

| Request state | Expected behavior |
|---|---|
| `note` bắt buộc nhưng bị thiếu | 400 với error body có ý nghĩa |
| `note` cho phép null | Response theo policy null/omission |
| `note` là chuỗi rỗng hợp lệ | Echo chuỗi rỗng hoặc normalized value |

Nếu thiếu field là lỗi validation, viết một contract riêng cho 400; đừng kỳ vọng một reference expression giải quyết validation thay controller.

## 21. Dữ liệu không phải JSON

Request body có thể là XML, text/plain, form data hoặc binary. Một expression dùng JSONPath rõ ràng không tự thích hợp cho những format đó.

Ví dụ:

~~~http
POST /v1/files HTTP/1.1
Content-Type: text/plain

hello world
~~~

Nếu response muốn echo toàn bộ text, cần xác nhận DSL/backend hỗ trợ lấy raw body và giữ nguyên encoding/content type. Không dùng `fromRequest().body('$.message')` cho plain text vì không có JSON field.

Với multipart, binary payload hay streaming response, capability còn hạn chế hơn. Có thể cần custom stub handler hoặc test chuyên biệt. Không tạo contract “động” theo cú pháp không được backend hỗ trợ.

## 22. Phản chiếu dữ liệu nhạy cảm: giới hạn an toàn

Echo request có thể vô tình lộ bí mật:

~~~http
Authorization: Bearer <secret>
Cookie: session=<secret>
X-Api-Key: <secret>
~~~

Không dùng `fromRequest().header('Authorization')` hoặc tương đương để trả token trong response hay log/stub artifacts. Các request headers nhạy cảm có thể bị lưu trong test reports hoặc CI logs.

Nguyên tắc:

1. Chỉ echo field được API contract cho phép.
2. Dùng synthetic identifiers trong examples/test data.
3. Không đưa credentials, PII hoặc production payloads vào Pact/SCC contract files.
4. Cấu hình log masking và retention cho HTTP test reports.
5. Kiểm tra response không tiết lộ thêm request fields ngoài những gì consumer cần.

Ngay cả một correlation ID cũng có thể là dữ liệu trace cần xử lý theo policy. Không tự in toàn bộ request body ra response chỉ để debug.

## 23. Security, filter chain và các response đặc biệt

Với Spring Security, request có thể bị chặn trước khi đến controller:

~~~text
Request -> SecurityFilterChain -> Controller -> Response
                |
                +--> 401/403 khi không hợp lệ
~~~

Nếu contract mô tả echo thành công 200 nhưng test request không có credential cần thiết, generated provider test có thể nhận 401/403. Khi đó nguyên nhân là authentication/authorization state hoặc test configuration, không nhất thiết lỗi `fromRequest()`.

Không tắt toàn bộ security filters trong test chỉ để response echo xuất hiện nếu production API thực sự yêu cầu xác thực. Cấu hình test identity hợp lệ, token giả an toàn hoặc test profile phù hợp, đồng thời giữ behavior security cần xác minh.

Tách các contracts:

- `post_echo_authorized_200.groovy`: request hợp lệ, echo các fields cho phép.
- `post_echo_missing_token_401.groovy`: thiếu credential.
- `post_echo_insufficient_scope_403.groovy`: identity có nhưng thiếu quyền.

Không tham chiếu request data vào error body nếu API không cam kết phản chiếu dữ liệu đó.

## 24. Response templating không thay thế provider state

SCC trong HTTP DSL chủ yếu mô tả request/response interaction; provider test setup có thể cần fixture data và base test class để chạy đúng.

Ví dụ API đọc reservation:

~~~http
GET /v1/reservations/R-42
~~~

Response có thể trả:

~~~json
{
  "reservationId": "R-42",
  "status": "CONFIRMED"
}
~~~

Trường `reservationId` có thể trùng path parameter, nhưng `status` phải đến từ trạng thái lưu trong provider. Nếu stub chỉ echo request ID và hard-code `CONFIRMED`, test consumer không chứng minh mọi reservation luôn confirmed.

Provider generated test cần fixture tồn tại với ID R-42 và status tương ứng. Nếu muốn kiểm tra reservation không tồn tại, tạo contract riêng với 404, không sửa tham chiếu để gán một response success sai.

**Request reference mô tả quan hệ dữ liệu; fixture/state setup mô tả điều kiện hệ thống.**

## 25. Kết hợp request-derived expressions với API validation

Giả sử API chỉ cho phép SKU theo pattern `SKU-[0-9]+`.

Các trường hợp nên được xem xét:

| Request | Expected response | Mục tiêu |
|---|---|---|
| `SKU-42` | 200 và receivedSku = SKU-42 | Thành công |
| `SKU-99` | 200 và receivedSku = SKU-99 | Kiểm tra echo không hard-code |
| `BAD` | 400 | Validation pattern |
| Field `sku` thiếu | 400 | Required property |
| Field `sku` null | 400 hoặc behavior đã công bố | Null semantics |

Một request matcher trong stub có thể giới hạn input hợp lệ, nhưng provider controller vẫn cần validation thật. Nếu stub không match `BAD` và trả 404 WireMock mặc định, điều đó **không chứng minh API thực tế trả 400**. Cần explicit error contract và provider test cho nhánh validation.

## 26. So sánh với các cách tạo giá trị response khác

Spring Cloud Contract có nhiều cách mô tả giá trị:

| Kỹ thuật | Đặc điểm | Khi dùng |
|---|---|---|
| Literal value | Response cố định theo contract | Static status/enum/error code |
| Matcher/regex | Cho phép nhóm giá trị hợp lệ | Dynamic IDs, số, định dạng |
| Consumer/producer dynamic values | Example và matcher theo hai phía | Request/response cần khác mức so khớp |
| `fromRequest()` | Dẫn xuất response từ request | Echo, correlation, request metadata |
| Test-side custom command/execution | Tạo/kiểm expected value theo logic test khi công cụ hỗ trợ | Logic phức tạp khó diễn tả bằng reference |
| Provider state/fixture | Chuẩn bị dữ liệu runtime | Dữ liệu server-owned trong provider test |

Không thay tất cả matcher bằng request references. Nếu provider sinh ID mới, response nên có matcher cho ID server-generated và test dữ liệu business riêng. Nếu response phải tính toán từ request, cần contract/test phù hợp với phép tính, không dùng echo khi không đúng.

## 27. YAML DSL và vấn đề khả năng biểu diễn

SCC hỗ trợ Groovy DSL và YAML DSL ở nhiều version. Nhưng không phải mọi biểu thức động, helper hoặc syntax nâng cao đều giống nhau giữa hai dạng DSL.

Với interaction tĩnh, YAML có thể diễn đạt:

~~~yaml
description: Echo SKU for one fixed request
request:
  method: POST
  url: /v1/inventory/echo
  headers:
    Content-Type: application/json
  body:
    sku: SKU-42
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    receivedSku: SKU-42
~~~

Đây là **contract tĩnh**, không phải phiên bản YAML tự động tương đương `fromRequest().body('$.sku')`.

Nếu dự án muốn chuyển Groovy dynamic DSL sang YAML:

1. Kiểm tra tài liệu YAML DSL cho chính version SCC đang dùng.
2. Xác nhận nó biểu diễn được reference và matcher tương ứng.
3. Kiểm tra generated provider tests.
4. Kiểm tra generated stubs với ít nhất hai input khác nhau.
5. Nếu capability không có, giữ Groovy DSL cho interaction đó hoặc dùng giải pháp test/stub được hỗ trợ khác.

Không bịa cú pháp YAML như một chuỗi `fromRequest().body(...)` rồi mặc định converter sẽ chạy nó. Một chuỗi như vậy có thể bị xem là literal text.

## 28. Tổ chức thư mục contract cho các tình huống echo

Ví dụ:

~~~text
inventory-service/
└── src/test/resources/contracts/
    └── order-service/
        └── echo/
            ├── post_echo_sku_200.groovy
            ├── post_echo_correlation_200.groovy
            ├── post_echo_missing_sku_400.groovy
            └── post_echo_missing_token_401.groovy
~~~

Tên file nên mô tả business scenario. Không đặt tên `fromRequest_1.groovy` hoặc `dynamicResponseTest.groovy` nếu người đọc không biết endpoint/expectation nào được bảo vệ.

Nếu cùng interaction trả cả `receivedSku` và `correlationId`, có thể gộp vào một success contract thay vì tách hai file success giống hệt chỉ vì có hai expression. Tách file theo behavior, không theo số lượng trường trong response.

## 29. CI/CD: bằng chứng cần có trước khi publish stub

Trong pipeline provider:

~~~mermaid
flowchart TD
    A["Checkout provider + SCC DSL"] --> B["Generate provider tests"]
    B --> C["Chạy tests trên Spring implementation"]
    C --> D{"Provider tests PASS?"}
    D -->|Không| E["Fail build, xem mismatch hoặc fixture"]
    D -->|Có| F["Generate/package stubs"]
    F --> G["Chạy stub echo smoke test"]
    G --> H{"Nhiều input được phản chiếu đúng?"}
    H -->|Không| I["Kiểm request matcher / templating / version"]
    H -->|Có| J["Publish versioned stub artifact"]
    J --> K["Consumer CI dùng đúng stub version"]
~~~

Đối với request-derived response values, việc generated provider test pass là cần thiết nhưng không đủ để chắc stub có dynamic behavior. Smoke test stub bằng ít nhất hai input phù hợp giúp phát hiện converter sinh response tĩnh hoặc matcher quá hẹp.

### Phiên bản artifact

Consumer tải stubs qua artifact coordinates và version của provider build, ví dụ:

`com.example.platform:inventory-service:1.8.0:stubs`

Không nên đổi tên contract file theo provider build version. Hãy version hóa qua artifact/source revision và chạy đúng generated tests trước khi publish.

### Khác Pact Broker

Pact Broker lưu Pact JSON artifacts và provider verification results theo workflow Pact; nó không tự hiểu SCC Groovy `fromRequest()` để biến thành Pact matching rule. Nếu cùng tổ chức dùng Pact JVM/Pact Broker và SCC, cần phân định boundary nào dùng công cụ nào và evidence nào sẽ được release gate đọc.

## 30. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| DSL không nhận `fromRequest` | Version hoặc DSL/backend không hỗ trợ cú pháp | Kiểm tra version, documentation và loại contract |
| Generated provider test compile fail | Biểu thức không thể convert hoặc cấu hình generation sai | Xem generated source và lỗi compiler |
| Provider test trả field cố định | Implementation hard-code hoặc expression được resolve thành sample | Thử input thứ hai, kiểm generated assertions |
| Stub không match request mới | Request matcher exact/fixed | Tách example và matcher theo hướng consumer/producer |
| Stub trả literal template | Response templating chưa bật hoặc converter sinh sai | Kiểm mapping và backend runtime |
| JSON response không parse được | Quoting/escaping template sai | Kiểm kiểu dữ liệu và generated JSON |
| Number biến thành string | Templating serialize như text | Kiểm JSON typing, matcher và converter |
| Header echo rỗng | Header thiếu/sai tên hoặc lookup semantics khác | So raw request và header mapping |
| Path reference trả segment lạ | Sai index hoặc context path | Kiểm path index semantics của version |
| Query echo sai kiểu | Query là text nhưng response muốn number | Xử lý parse/validation đúng nghiệp vụ |
| JSONPath không tìm field | Body shape khác, thiếu property hoặc không phải JSON | Kiểm Content-Type và JSONPath |
| Provider test nhận 401/403 | Security filter yêu cầu identity | Tạo credential test hợp lệ |
| Echo nhạy cảm | Reflect token/cookie hoặc PII | Loại field, dùng synthetic data và masking |
| Stub pass nhưng provider fail | Stub mô phỏng khác implementation | Sửa provider hoặc contract, không che lỗi |

### Quy trình debug ngắn

1. Xác nhận contract source được plugin phát hiện.
2. Xác nhận version SCC, DSL (Groovy/YAML), generator và stub backend.
3. Đọc generated provider test để biết request và assertion được tạo.
4. Chạy provider test với fixture xác định.
5. Xem stub mapping mà SCC sinh ra.
6. Gửi hai request hợp lệ khác nhau vào stub.
7. So raw HTTP request, response status, headers và body.
8. Phân loại lỗi ở matcher, reference resolution, templating hay implementation.

Không kết luận DSL đúng chỉ vì build xanh nếu generated test không được phát hiện hoặc stub không được chạy.

## 31. Bài tập thực hành: endpoint echo đa nguồn

**Bối cảnh:** `order-service` gọi `inventory-service` để kiểm tra yêu cầu dự trữ. API có hành vi:

~~~http
POST /v1/reservations/preview?channel=web HTTP/1.1
Content-Type: application/json
X-Correlation-Id: corr-777

{
  "sku": "SKU-42",
  "requestedQuantity": 2,
  "clientRequestId": "req-501"
}
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "clientRequestId": "req-501",
  "correlationId": "corr-777",
  "channel": "web",
  "allowed": true
}
~~~

Giả sử response `sku`, `clientRequestId`, `correlationId`, `channel` phản ánh input, còn `allowed` là kết quả tính từ business rules.

### Yêu cầu

1. Liệt kê request source của từng response field.
2. Viết Groovy DSL contract cho interaction thành công, dùng `fromRequest()` khi version hỗ trợ.
3. Giải thích vì sao `allowed` không nên lấy từ một request field nếu provider có business rules riêng.
4. Đề xuất request matcher cho SKU và correlation ID đủ chặt.
5. Viết skeleton Spring controller dùng request body, header và query parameter.
6. Đề xuất một provider test với SKU-42 và một test bổ sung với SKU-99.
7. Giải thích cách kiểm tra stub dynamic response bằng hai request khác nhau.
8. Nếu query `channel` vắng mặt, API nên có behavior gì và contract cần thay đổi thế nào?
9. Nếu correlation header có token nhạy cảm thay vì ID tổng hợp, response có nên echo không?
10. Nếu SCC version không hỗ trợ request reference trong YAML DSL, đề xuất cách xử lý mà không bịa syntax.

### Bảng thiết kế lời giải

| Field response | Source | Loại kỳ vọng |
|---|---|---|
| `sku` | JSONPath `$.sku` | Echo string |
| `clientRequestId` | JSONPath `$.clientRequestId` | Echo string |
| `correlationId` | Header `X-Correlation-Id` | Echo string |
| `channel` | Query parameter `channel` | Echo hoặc normalized value theo API |
| `allowed` | Provider business decision | Boolean từ implementation, không phải echo |

### Khung controller minh họa

~~~java
@PostMapping("/v1/reservations/preview")
PreviewResponse preview(
        @RequestParam String channel,
        @RequestHeader("X-Correlation-Id") String correlationId,
        @RequestBody PreviewRequest request
) {
    boolean allowed = reservationPolicy.canReserve(
        request.sku(),
        request.requestedQuantity()
    );

    return new PreviewResponse(
        request.sku(),
        request.clientRequestId(),
        correlationId,
        channel,
        allowed
    );
}
~~~

Đây là khung code, chưa phải class Java có đủ records/imports/bean. Mục đích là cho thấy phần echo được lấy từ request, còn `allowed` phải do domain service tính toán.

## 32. Checklist trước khi dùng request references

- [ ] API thực sự có behavior trả lại dữ liệu từ request.
- [ ] Đã phân biệt field echo với dữ liệu server-generated/business-computed.
- [ ] Đã khóa SCC/plugin/stub backend version.
- [ ] `fromRequest()` và method được sử dụng có hỗ trợ trong DSL/version đó.
- [ ] Request matcher đủ chặt nhưng không khóa vào sample khi cần dynamic stub.
- [ ] Provider generated tests thực sự chạy trên Spring implementation.
- [ ] Stub backend hỗ trợ hoặc được bật response templating khi cần.
- [ ] Stub test với tối thiểu hai input hợp lệ khác nhau.
- [ ] JSONPath, headers, query và path indexing được kiểm tra bằng dữ liệu thật.
- [ ] Không tự chuyển text query sang number mà thiếu kiểm thử type.
- [ ] Missing, null, empty string và multi-value semantics được mô tả.
- [ ] JSON escaping, Unicode và content type đúng.
- [ ] Không echo Authorization, Cookie, API key hay PII thật.
- [ ] Security filters/credentials test đúng chính sách API.
- [ ] Các error behaviors và validation có contracts riêng khi cần.
- [ ] Không nhầm WireMock Handlebars template với SCC Groovy/YAML syntax.
- [ ] Generated stubs được publish đúng provider artifact version sau khi tests pass.
- [ ] Nếu dùng Pact song song, không giả định Pact Broker hiểu trực tiếp SCC DSL.

## 33. Tổng kết

**Biểu thức tham chiếu dữ liệu request trong response khi được hỗ trợ** giúp Spring Cloud Contract mô tả quan hệ giữa HTTP request và response, chẳng hạn trả lại SKU từ JSON body, correlation ID từ header hoặc một tham số query. Trong các phiên bản Groovy DSL hỗ trợ, `fromRequest()` là một cách diễn đạt quan hệ đó thay vì sao chép các literal cố định.

Cần phân biệt rõ **request matcher**, **response reference**, **generated provider tests** và **generated stubs**. Một expression động không làm request matcher tự chấp nhận mọi input, không sinh business logic cho provider và không bảo đảm mọi backend đều bật response templating. Tính đúng đắn phải được xác nhận bằng provider test trên implementation thật và stub test với nhiều request hợp lệ khác nhau.

Với Java/Spring, hãy dùng request references khi chúng mô tả hành vi API thực sự, kiểm tra giới hạn phiên bản SCC/Groovy/YAML/WireMock, bảo toàn JSON types, xử lý missing/null và tránh phản chiếu dữ liệu nhạy cảm. Khi contract source, generated tests và versioned stubs được kiểm tra nhất quán trong CI/CD, consumer có thể dựa vào quan hệ dữ liệu được công bố mà không nhầm một response mẫu tĩnh với behavior động của provider.
