# Chọn mức chi tiết đủ để bảo vệ nhu cầu tích hợp

Trong **thiết kế hợp đồng** (contract design), một quyết định quan trọng là *hợp đồng nên kiểm tra chi tiết đến đâu*. Nếu chỉ kiểm tra rằng API trả về HTTP 200, hợp đồng rất dễ bỏ sót thay đổi làm consumer lỗi. Nếu so sánh chính xác toàn bộ JSON, kể cả trường consumer không sử dụng, hợp đồng sẽ thất bại mỗi khi provider bổ sung hoặc thay đổi dữ liệu không liên quan.

Mục tiêu của bài này là chọn **tập ràng buộc nhỏ nhất nhưng đủ bảo vệ những giả định mà consumer thực sự dựa vào**. Đây là nguyên tắc đặc biệt hữu ích khi thực hành contract testing cho Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract: các nhóm có thể phát triển, xác minh và triển khai dịch vụ độc lập mà vẫn có bằng chứng về tính tương thích tại ranh giới giao tiếp.

Sau bài này, người học cần có thể xác định phần nào của request/response phải được kiểm tra, chọn cách đối sánh phù hợp với từng trường dữ liệu, quyết định khi nào cần thêm interaction và giải thích vì sao hợp đồng quá chặt hoặc quá lỏng đều tạo rủi ro.

## 1. “Đủ chi tiết” nghĩa là gì?

Hợp đồng là tập những kỳ vọng quan sát được khi hai thành phần giao tiếp với nhau. Với HTTP, kỳ vọng có thể liên quan đến method, path, query, header, mã trạng thái và response body. Với message bất đồng bộ, đó có thể là payload, metadata và loại sự kiện.

Trong **consumer-driven contract testing**, consumer ghi lại đúng những điều nó cần để hoạt động. Provider verification sau đó chứng minh một phiên bản provider đáp ứng các kỳ vọng được mô tả. Hợp đồng không nhất thiết phản ánh mọi trường của API hay mọi quy tắc nội bộ của provider.

Có thể xem mỗi ràng buộc là một lời tuyên bố:

> Nếu provider vi phạm điều này, consumer có thể xử lý sai hoặc không thể hoàn thành chức năng đã thiết kế.

Nếu không giải thích được consumer phụ thuộc vào ràng buộc đó như thế nào, nên xem xét liệu ràng buộc có đang chặt quá mức. Ngược lại, nếu bỏ một ràng buộc mà thay đổi của provider có thể khiến consumer lỗi nhưng contract test vẫn xanh, hợp đồng đang thiếu chi tiết.

Hai dạng sai lầm cần phân biệt:

| Dạng | Ví dụ | Hệ quả |
|---|---|---|
| **Thiếu ràng buộc (under-specification)** | Consumer tính toán số tiền nhưng hợp đồng chỉ kiểm tra trường `totalCents` tồn tại | Provider đổi sang chuỗi; verification có thể không phát hiện nếu chưa kiểm tra kiểu |
| **Thừa ràng buộc (over-specification)** | Consumer chỉ cần `status` nhưng hợp đồng bắt mọi trường và giá trị trong response phải giống một snapshot | Provider thêm `updatedAt` hoặc thay metadata nội bộ; test báo lỗi dù consumer không bị ảnh hưởng |

Không có một mức chi tiết áp dụng cho mọi trường. Cần chọn theo cách consumer sử dụng từng phần dữ liệu và theo hậu quả nếu phần đó thay đổi.

## 2. Bắt đầu từ hành vi của consumer, không từ toàn bộ schema của provider

Giả sử `checkout-web` gọi `order-service` qua endpoint:

```http
GET /v1/orders/ORD-42
Accept: application/json
```

Provider có thể trả:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPriceCents": 62500
    }
  ],
  "updatedAt": "2026-12-12T08:00:00Z",
  "internalRiskScore": 0.18
}
```

Giả sử màn hình checkout chỉ làm ba việc: xác định đơn hàng, hiển thị trạng thái thanh toán và hiển thị tổng tiền theo đơn vị tiền tệ. Nó không đọc `items`, `updatedAt` hoặc `internalRiskScore`.

Một bản phác thảo hợp đồng hợp lý là:

| Phần giao tiếp | Nhu cầu thực tế của consumer | Mức ràng buộc đề xuất |
|---|---|---|
| `GET /v1/orders/{id}` | Client phải gọi đúng endpoint | Method và đường dẫn theo interaction |
| HTTP `200` với đơn tồn tại | Client đi vào nhánh xử lý thành công | Kiểm tra mã trạng thái |
| `Content-Type` JSON | Client parse response như JSON | Kiểm tra kiểu media phù hợp; tránh khóa chi tiết charset không cần thiết |
| `orderId` | Client đối chiếu đơn đang hiển thị | Có mặt, đúng kiểu; đối chiếu giá trị nếu chức năng thật sự cần |
| `status` | Client quyết định hiển thị “Đã thanh toán” hay chờ xử lý | Có mặt và thuộc những giá trị consumer xử lý; tạo tình huống riêng cho nhánh quan trọng |
| `totalCents` | Client tính/hiển thị số tiền | Kiểu số nguyên và sự hiện diện của trường |
| `currency` | Client quyết định đơn vị hiển thị | Giá trị hoặc tập giá trị consumer hỗ trợ |
| `items`, `updatedAt`, `internalRiskScore` | Client không sử dụng | Không ràng buộc trong pact của consumer này |

Hợp đồng vẫn có thể kiểm tra thêm các điều kiện có lý do rõ ràng, ví dụ consumer cần biết response trả đúng đơn hàng đã yêu cầu. Nhưng việc provider *có* một trường không đồng nghĩa consumer *cần* kiểm tra trường đó.

Nếu sau này checkout bắt đầu hiển thị số lượng sản phẩm, hợp đồng phải mở rộng để bảo vệ phần `items` mà consumer mới sử dụng. **Độ chi tiết nên thay đổi khi nhu cầu tích hợp thay đổi**, không phải mỗi lần schema của provider thay đổi.

## 3. Chọn cách đối sánh cho từng loại dữ liệu

Một field trong JSON có thể được đối sánh bằng nhiều cách. Câu hỏi nên đặt là: *Consumer phụ thuộc vào giá trị chính xác, loại giá trị, một định dạng, hay một tập giá trị?*

### 3.1. Giá trị chính xác (exact value)

Dùng so sánh chính xác khi **bản thân giá trị** quyết định hành vi consumer. Ví dụ:

- Mã HTTP `201` sau khi tạo tài nguyên và `409` khi xung đột.
- `status: "PAID"` trong interaction “đơn đã thanh toán”, nếu consumer chạy nhánh riêng cho trạng thái này.
- `currency: "VND"` khi interaction mô tả đơn VND và consumer cần bảo đảm đơn vị tiền.
- `error.code: "ORDER_NOT_FOUND"` nếu consumer dùng mã lỗi đó để quyết định giao diện.

Không cần dùng exact value cho timestamp sinh động, token, correlation ID hoặc tổng tiền thay đổi theo dữ liệu, trừ khi consumer thực sự phụ thuộc vào giá trị cụ thể trong tình huống đang kiểm tra.

Một ví dụ mang tính minh họa:

```text
Interaction: đơn hàng đã thanh toán
Response:
  status HTTP = 200              # exact
  body.status = "PAID"           # exact cho tình huống này
  body.currency = "VND"          # exact nếu đây là đơn VND
```

**Lưu ý:** Exact value của interaction dùng để chứng minh một trường hợp được chọn. Nó không chứng minh provider chỉ có một trạng thái thanh toán. Nếu consumer xử lý `PENDING` và `FAILED`, cần mô tả, kiểm tra những trạng thái đó theo nhu cầu của consumer.

### 3.2. Kiểu dữ liệu (type matcher)

Dùng type matcher khi consumer cần một kiểu ổn định nhưng giá trị có thể thay đổi:

```text
orderId:    string
totalCents: integer
quantity:   integer
active:     boolean
```

Type matcher giúp tránh khóa cứng `orderId = "ORD-42"` trong mọi response. Nó cũng có thể phát hiện provider đổi `totalCents` từ JSON number sang `"125000"`, một thay đổi có thể phá vỡ xử lý số học của consumer.

Tuy nhiên, một kiểm tra “là số nguyên” **không tự bảo đảm** số tiền không âm, số tiền đúng với giao dịch hoặc nằm trong giới hạn nghiệp vụ. Quy tắc đó phải có kiểm thử bổ sung nếu cần, hoặc được mô tả thành điều kiện có thể quan sát tại ranh giới.

### 3.3. Định dạng và miền giá trị (regex, enum, range)

Khi consumer yêu cầu một quy ước rõ ràng, type matcher có thể chưa đủ:

| Dữ liệu | Kiểm tra quá lỏng | Kiểm tra có cơ sở hơn |
|---|---|---|
| `status` | Bất kỳ chuỗi nào | Các giá trị consumer xử lý, ví dụ `PAID`, `PENDING`, `FAILED` |
| `orderId` | Bất kỳ chuỗi nào | Pattern `ORD-[0-9]+` **nếu** consumer thực sự parse hoặc kiểm tra định dạng |
| `occurredAt` | Bất kỳ chuỗi nào | Định dạng thời gian mà parser consumer hỗ trợ |
| `pageSize` | Bất kỳ số nào | Kiểu số nguyên; thêm phạm vi nếu consumer phụ thuộc vào giới hạn đó |

Regex giúp diễn tả quy tắc về cú pháp. Không nên thêm regex chỉ vì một ID tình cờ có dạng `ORD-42`. Nếu consumer coi ID là chuỗi opaque, regex có thể ràng buộc không cần thiết với quy ước nội bộ của provider.

Với enum, cần phân biệt **giá trị client có thể xử lý** với **giá trị đang xuất hiện trong một interaction**. Một interaction trả `PAID` chứng minh trường hợp PAID; để chứng minh logic consumer xử lý `PENDING` cần test tương ứng. Nếu client nhận enum mới nhưng không có nhánh fallback, rủi ro phải được phản ánh trong thiết kế hợp đồng và test của consumer.

### 3.4. Trường bắt buộc, tùy chọn và giá trị null

Consumer truy cập `body.customer.name` trực tiếp thì `customer` và `name` cần hiện diện và có kiểu dữ liệu phù hợp trong những interaction sử dụng chúng. Nếu consumer có fallback khi không có `promotionCode`, không nên buộc provider luôn trả `promotionCode`.

Ba tình huống sau có thể khác nhau đối với client:

```json
{}
```

```json
{"promotionCode": null}
```

```json
{"promotionCode": ""}
```

Nếu client phân biệt *field không tồn tại*, *null* và *chuỗi rỗng*, hãy mô tả các interaction có liên quan. Nếu client xử lý cả ba tương đương và đó không phải giả định thiết yếu, tránh viết matcher quá chặt để bắt một cách biểu diễn duy nhất.

### 3.5. Danh sách và đối tượng lồng nhau

Với danh sách, quyết định riêng ít nhất bốn điều:

1. Consumer có yêu cầu field danh sách hiện diện không?
2. Có chấp nhận danh sách rỗng không, hay phải có ít nhất một phần tử?
3. Consumer đọc thuộc tính nào của từng phần tử?
4. Consumer có thực sự phụ thuộc vào thứ tự phần tử không?

Ví dụ, một màn hình hiển thị danh sách sản phẩm không nên khóa cứng ID và giá của từng phần tử chỉ vì fixture đang có hai sản phẩm. Nếu màn hình cho phép kết quả rỗng, ràng buộc “ít nhất một phần tử” sẽ sai với nhu cầu thực tế.

Ngược lại, nếu consumer luôn truy cập `items[0]` mà không kiểm tra độ dài, có rủi ro cần được bảo vệ hoặc cần sửa consumer để xử lý danh sách rỗng. Nếu consumer hiển thị danh sách theo thứ tự tăng dần do provider bảo đảm, thứ tự cũng là một phần hợp đồng; nếu client tự sắp xếp thì không cần khóa thứ tự trong contract.

Các matcher dạng “mỗi phần tử có cấu trúc X” thường phù hợp hơn việc so sánh nguyên mảng dữ liệu cố định.

## 4. Không chỉ response body: chọn ràng buộc ở toàn bộ ranh giới

Nhiều hợp đồng bị thiếu thông tin vì nhóm chỉ chú ý JSON response.

### Request

Kiểm tra method, đường dẫn, query và những header mà provider cần để định tuyến hoặc diễn giải request. Ví dụ, consumer gửi `POST /v1/orders` với `Content-Type: application/json` và payload gồm `productId` cùng `quantity`. Hợp đồng nên phản ánh chính xác các phần mà consumer gửi và provider chấp nhận.

Với query parameter, chú ý ý nghĩa tên và giá trị, không nên phụ thuộc thứ tự các parameter khi thứ tự không có ý nghĩa. Với path chứa ID động, bảo vệ mẫu đường dẫn mà client xây dựng; đừng ràng buộc mọi test vào một ID cố định nếu ID chỉ là fixture.

### Response status và lỗi

Mã thành công chưa đủ nếu consumer cần xử lý lỗi có chủ đích. Ví dụ:

```json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order does not exist",
    "traceId": "7f4b..."
  }
}
```

Consumer có thể quyết định hiển thị “Không tìm thấy đơn” bằng `error.code`. Khi đó cần interaction nhận HTTP 404 với `error.code = ORDER_NOT_FOUND`. Nếu consumer không sử dụng `message` hoặc `traceId`, không nên khóa cứng nội dung lỗi và ID truy vết.

### Header và xác thực

Những header thể hiện giao thức tích hợp có thể quan trọng: `Content-Type`, `Accept`, header phiên bản API, mã tương quan hoặc header tenant khi consumer/provider dựa vào chúng. Nhưng không nên so sánh chính xác một access token tạm thời hay request ID động.

Contract test có thể kiểm tra một số hành vi như thiếu quyền nhận 403 nếu consumer dựa vào chúng. Nó không thay thế kiểm thử bảo mật đầy đủ. Cũng nên tránh giả định rằng một response JSON giống mong đợi chứng minh đã có xác thực và phân quyền đúng.

### Message bất đồng bộ

Với sự kiện `OrderPaid`, consumer thường phụ thuộc tên/loại message, `orderId`, `paymentId`, `amountCents`, `currency` và có thể cả `eventVersion`. Hợp đồng nên bảo vệ những field và metadata đó theo nhu cầu thực tế. Không cần khóa toàn bộ payload của producer nếu consumer chỉ đọc một phần.

Việc hợp đồng message khớp không chứng minh broker giao đúng thứ tự, không gửi trùng hoặc giao thành công dưới tải cao; đó là mục tiêu của các kiểm thử tích hợp và độ bền khác.

## 5. Ví dụ thực hành với Pact trong Java/Spring

Giả sử consumer `checkout-web` chỉ sử dụng bốn trường `orderId`, `status`, `totalCents` và `currency`. Khi kiểm thử interaction “đơn đã thanh toán”, ta muốn giữ **status là PAID**, giữ **currency là VND**, nhưng cho phép `orderId` và `totalCents` thay đổi trong cùng kiểu dữ liệu.

Ví dụ rút gọn sử dụng Pact JVM:

```java
@Pact(provider = "order-service", consumer = "checkout-web")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L)
        .stringValue("currency", "VND");

    return builder
        .given("đơn ORD-42 đã thanh toán")
        .uponReceiving("checkout đọc đơn đã thanh toán")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(response)
        .toPact();
}
```

Đây là ví dụ về **ý đồ chọn matcher**; các import, dependency và cấu hình chạy test phụ thuộc vào phiên bản Pact JVM đang dùng.

Điều quan trọng trong mã trên:

- `stringType("orderId", "ORD-42")`: ví dụ phục vụ mock response là `ORD-42`, nhưng phép kiểm tra tập trung vào kiểu chuỗi. Nếu client thật sự yêu cầu ID trong response phải bằng ID của request, cần bổ sung cách xác minh quan hệ đó.
- `stringValue("status", "PAID")`: giá trị chính xác trong interaction đã thanh toán.
- `integerType("totalCents", 125000L)`: yêu cầu số nguyên, không buộc mọi đơn có cùng tổng tiền.
- `stringValue("currency", "VND")`: giá trị chính xác có ý nghĩa nếu interaction mô tả đơn VND.
- Không có matcher cho `internalRiskScore`, `items` hoặc `updatedAt` vì consumer trong ví dụ không sử dụng chúng.

Một test phía consumer phải thực sự gọi `OrderClient` vào mock server do Pact cung cấp và kiểm tra hành vi sau khi đọc response. Việc chỉ khai báo pact mà không chạy client thật sẽ không đủ chứng minh request consumer tạo ra khớp interaction. Sau khi consumer test tạo pact, provider verification phải chạy trên `order-service` thật trong môi trường test với provider state tương ứng.

Ví dụ provider bổ sung trường `deliveryEta`: consumer này vẫn hoạt động vì không đọc trường đó. Nhưng nếu provider đổi `totalCents` thành chuỗi hoặc xóa `status`, xác minh interaction tương ứng cần thất bại.

### Nếu consumer dùng các trạng thái khác nhau

Không nên dùng một matcher “bất kỳ string” cho `status` rồi kết luận mọi trạng thái đều tương thích. Nên bổ sung interaction phù hợp với cách client xử lý:

| Provider state | Response chính | Hành vi của consumer cần bảo vệ |
|---|---|---|
| Đơn đã thanh toán | 200, `status = PAID` | Hiển thị xác nhận thanh toán |
| Đơn đang xử lý | 200, `status = PENDING` | Hiển thị trạng thái chờ |
| Đơn không tồn tại | 404, mã lỗi `ORDER_NOT_FOUND` | Hiển thị thông báo không tìm thấy |
| Đơn không thuộc người dùng | 403, mã lỗi được thỏa thuận | Chuyển sang xử lý từ chối truy cập |

Các interaction cần được chọn theo đường đi mà consumer thực sự có, không phải tạo vô hạn trường hợp cho mọi giá trị provider có thể sinh.

## 6. Áp dụng tư duy tương tự với Spring Cloud Contract

Spring Cloud Contract hỗ trợ viết contract dạng DSL rồi sinh kiểm thử phía provider và stub mà consumer có thể sử dụng. Nguyên tắc chọn mức chi tiết vẫn tương tự Pact: **bảo vệ ranh giới tích hợp bằng các điều kiện đủ rõ, nhưng không biến dữ liệu mẫu thành yêu cầu bất biến**.

Một ví dụ contract Groovy đơn giản để minh họa response mong đợi:

```groovy
Contract.make {
    description "Đọc đơn đã thanh toán"

    request {
        method GET()
        urlPath("/v1/orders/ORD-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-42",
            status: "PAID",
            totalCents: 125000,
            currency: "VND"
        )
    }
}
```

Ví dụ trên dùng giá trị cụ thể để dễ nhìn thấy cấu trúc hợp đồng; khi đưa vào dự án thật, cần xem trường nào nên dùng cơ chế matcher của Spring Cloud Contract thay vì so sánh cố định. Chẳng hạn, `orderId` sinh động có thể phù hợp với một matcher kiểm tra kiểu hoặc định dạng, còn `status = PAID` vẫn nên chính xác ở interaction đã thanh toán. Cần cấu hình dữ liệu kiểm thử để provider trả response đúng theo provider state của tình huống.

Trong Spring Cloud Contract, phía được dùng để sinh stub và phía được dùng để sinh assertion của provider test có thể cần ví dụ cụ thể và matcher theo hướng tiêu thụ/sản xuất. Vì vậy, khi thay một giá trị cố định bằng matcher, phải nắm rõ matcher áp dụng cho request hay response và chiều consumer/producer của DSL. Đừng thêm matcher chỉ để làm bài test qua.

Điểm chung của hai công cụ là: stub cho consumer giúp phát triển độc lập, còn kiểm thử/xác minh phía provider xác nhận provider đáp ứng hợp đồng. **Stub chạy được không đồng nghĩa provider đã tương thích**.

## 7. Chọn phạm vi bằng câu hỏi “Nếu trường này thay đổi, consumer có hỏng không?”

Một quy trình thiết kế hợp đồng thực tế có thể triển khai như sau:

1. **Quan sát luồng gọi thật.** Đọc cách `OrderClient` tạo request và cách mã consumer phân nhánh theo response. Ghi những trường có đọc, những status có xử lý, các header hoặc query thiết yếu.
2. **Xác định hậu quả của thay đổi.** Với mỗi trường/điều kiện, trả lời điều gì xảy ra nếu trường mất, đổi tên, đổi kiểu, đổi giá trị hoặc vắng mặt.
3. **Chọn matcher thấp nhất đủ sức phát hiện hỏng tích hợp.** Dùng exact cho giá trị quyết định nhánh xử lý, type cho dữ liệu động, pattern khi định dạng là yêu cầu thật, và cấu trúc tối thiểu cho đối tượng lồng nhau.
4. **Tách những trạng thái nghiệp vụ có hành vi khác nhau.** Thay vì cố nhét mọi tình huống vào một JSON mẫu, dùng các interaction và provider state riêng cho thành công, lỗi hoặc trạng thái chính.
5. **Cố tình thử các thay đổi giả định.** Tự hỏi: nếu đổi `totalCents` thành string, xóa `status`, thêm một trường không dùng, đổi timestamp hoặc thêm phần tử danh sách, contract nên pass hay fail? Điều chỉnh ràng buộc tương ứng.
6. **Gắn với vòng phát triển và triển khai.** Consumer xuất bản pact/contract với phiên bản; provider chạy xác minh; Pact Broker có thể dùng kết quả verification và thông tin phiên bản/triển khai để hỗ trợ quyết định `can-i-deploy`.

Bước 5 có thể được làm bằng xem xét thiết kế hoặc thay đổi giả định trên giấy, không nhất thiết phải sửa source thật. Mục đích là làm rõ ranh giới giữa **thay đổi tương thích** và **thay đổi phá vỡ nhu cầu consumer**.

### Bảng quyết định nhanh

| Giả định của consumer | Cách thể hiện trong contract | Không nên làm |
|---|---|---|
| Đọc số tiền để tính toán | Bắt buộc trường và kiểu số nguyên | Chỉ kiểm tra field tồn tại |
| Cần trạng thái `PAID` để hiển thị xác nhận | Interaction có state tương ứng và giá trị chính xác | Bất kỳ chuỗi nào cũng pass |
| Chỉ hiển thị một ID opaque | Bắt buộc chuỗi | Regex ràng buộc prefix nội bộ không được thỏa thuận |
| Parse timestamp theo một định dạng | Matcher cho định dạng consumer đọc được | Bắt timestamp đúng từng giây |
| Không đọc một trường mới của provider | Không thêm trường đó vào kỳ vọng consumer | So khớp toàn bộ JSON snapshot |
| Hiển thị mảng có thể rỗng | Cho phép mảng rỗng, kiểm tra kiểu phần tử khi cần | Bắt mảng luôn có hai phần tử |
| Xử lý lỗi bằng `error.code` | Tách interaction lỗi với status và mã lỗi đúng | Khóa cứng `traceId` hoặc thông báo tự do |
| Có phân biệt thứ tự kết quả | Ràng buộc thứ tự nếu đó là cam kết API | Ràng buộc thứ tự chỉ do dữ liệu fixture tình cờ tạo ra |

## 8. Thiết kế đủ chi tiết còn phụ thuộc vào dữ liệu và phiên bản

### Provider state phải rõ ràng và cô lập

Interaction chỉ có giá trị khi provider được kiểm tra ở trạng thái phù hợp. Ví dụ, để xác minh `status = PAID`, provider cần có dữ liệu đơn hàng đã thanh toán. Nếu chỉ dùng dữ liệu ngẫu nhiên trong database chia sẻ, một test có thể thất bại vì sai trạng thái dù API không có thay đổi phá vỡ.

Mỗi interaction quan trọng nên có provider state dễ tái tạo, không lệ thuộc thứ tự test; có thể dùng fixture hoặc thiết lập dữ liệu riêng cho test. Hợp đồng không cần mô tả toàn bộ cách database lưu trữ dữ liệu. Nó chỉ mô tả những điều kiện đầu vào và hành vi quan sát được mà consumer dựa vào.

### Kết quả verification phải gắn đúng phiên bản

Một pact đúng nội dung nhưng không được provider xác minh hoặc không gắn với phiên bản triển khai sẽ bảo vệ rất ít trong CI/CD. Với Pact Broker, cần công bố pact theo phiên bản consumer, xác minh các pact cần thiết trên provider và công bố kết quả ứng với phiên bản provider. Pipeline có thể dùng `can-i-deploy` để kiểm tra bằng chứng tương thích trước khi triển khai, nếu dữ liệu phiên bản và thông tin môi trường đã được ghi nhận đầy đủ.

Mức chi tiết của contract và kỷ luật phiên bản bổ sung cho nhau: hợp đồng quá lỏng cho kết quả xanh sai; hợp đồng chính xác nhưng thiếu verification hoặc thông tin version cũng không cung cấp được kết luận triển khai đáng tin cậy.

### Không mở rộng hợp đồng sang các bảo đảm khác tầng

Contract test chủ yếu chứng minh những interaction được mô tả tương thích trong điều kiện kiểm thử. Nó không tự chứng minh số tiền được tính đúng theo mọi quy tắc nghiệp vụ, hệ thống chịu tải tốt, broker giao message đúng thứ tự, API an toàn trước tấn công hay toàn bộ luồng checkout hoạt động đúng với hạ tầng production.

Hãy kiểm tra những điều đó bằng unit test, integration test, end-to-end test, security test và load test phù hợp. Việc nhồi mọi quy tắc vào một contract duy nhất có thể tăng độ giòn mà vẫn không kiểm chứng được hệ thống ở tầng thích hợp.

## 9. Tình huống so sánh: hai hợp đồng cho cùng API

Giả sử consumer chỉ cần xác định đơn `ORD-42` đã thanh toán và hiển thị số tiền. Hai cách biểu diễn ý đồ:

**Cách A — snapshot quá chi tiết**

```text
HTTP 200
JSON phải bằng chính xác toàn bộ response mẫu:
  orderId = "ORD-42"
  status = "PAID"
  totalCents = 125000
  currency = "VND"
  updatedAt = "2026-12-12T08:00:00Z"
  internalRiskScore = 0.18
  items = [ ... đúng một sản phẩm với mọi giá trị ... ]
Không được có trường khác.
```

**Cách B — hợp đồng theo nhu cầu consumer**

```text
Provider state: ORD-42 là đơn đã thanh toán
Request: GET /v1/orders/ORD-42
Response: HTTP 200, JSON
  orderId: string có mặt
  status: đúng "PAID"
  totalCents: integer có mặt
  currency: đúng "VND"
Các trường khác: consumer không phụ thuộc
```

Xét bốn thay đổi:

| Provider thay đổi | Cách A | Cách B | Đánh giá theo consumer ví dụ |
|---|---|---|---|
| Thêm `deliveryEta` | Có thể fail nếu snapshot cấm field mới | Pass | Thay đổi tương thích |
| `updatedAt` đổi theo thời gian | Fail | Pass | Dữ liệu động không liên quan |
| Đổi `totalCents` thành chuỗi | Fail | Fail | Rủi ro phá vỡ client |
| Trả `status = PENDING` cho state “đã thanh toán” | Fail | Fail | Vi phạm interaction đã thỏa thuận |

Cách B thường cung cấp tín hiệu tốt hơn: vẫn phát hiện hai thay đổi nguy hiểm đối với consumer nhưng ít bị nhiễu bởi dữ liệu provider có quyền thay đổi.

Tuy nhiên, bản B chỉ phù hợp nếu đó thật sự là toàn bộ nhu cầu của consumer. Nếu consumer cần `orderId` khớp ID trên URL để tránh hiển thị nhầm đơn, thêm một kiểm tra phù hợp cho mối quan hệ đó. Nếu consumer dùng `items` để hiển thị chi tiết, thêm matcher cho phần `items` nó đọc. **Không được dùng lập luận “giữ contract nhỏ” để xóa những bảo đảm cần thiết.**

## 10. Tiêu chí tự xem xét trước khi công bố hợp đồng

Trước khi publish pact lên Pact Broker hoặc đưa contract Spring Cloud Contract vào quy trình sinh test/stub, có thể tự kiểm tra:

- Hợp đồng mô tả request mà consumer thực sự tạo ra và response mà nó thực sự dùng chưa?
- Mỗi trường được kiểm tra có lý do rõ ràng từ hành vi consumer không?
- Trường bắt buộc, null, mảng rỗng và trường hợp lỗi có được mô tả đúng khi consumer cần phân biệt không?
- Matcher kiểu dữ liệu, pattern và exact value có phản ánh đúng giả định tích hợp không?
- Trường động như ID, timestamp hoặc trace ID có bị khóa cứng không cần thiết không?
- Một thay đổi không ảnh hưởng consumer có được phép đi qua không?
- Một thay đổi phá vỡ consumer có đủ khả năng làm verification thất bại không?
- Provider state có thể tái tạo và cô lập không?
- Contract, verification result và phiên bản dịch vụ có được quản lý nhất quán trong CI/CD không?

Mức chi tiết phù hợp là mức khiến kết quả kiểm thử có ý nghĩa với quyết định tích hợp: **thay đổi làm consumer hỏng phải được phát hiện; thay đổi provider được phép thực hiện không nên làm test thất bại vô ích**. Tư duy này giúp Pact, Pact Broker và Spring Cloud Contract trở thành công cụ bảo vệ khả năng tiến hóa độc lập của dịch vụ thay vì chỉ là một tập snapshot dễ gãy.

