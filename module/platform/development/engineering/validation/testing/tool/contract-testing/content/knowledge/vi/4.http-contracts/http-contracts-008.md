# Mã trạng thái và cấu trúc phản hồi thành công

## 1. Mục tiêu bài học

Một HTTP API có thể trả về JSON với đúng tên field và đúng kiểu dữ liệu nhưng vẫn làm consumer gặp lỗi nếu **mã trạng thái không phù hợp**. Ngược lại, trả về 200 OK chưa đủ chứng minh tích hợp hoạt động: consumer có thể còn cần header xác định kiểu nội dung, mã định danh, cấu trúc JSON hoặc địa chỉ của tài nguyên vừa tạo.

Trong **Hợp đồng HTTP**, “phản hồi thành công” vì vậy phải được mô tả như một tổ hợp:

1. **HTTP status** phản ánh đúng kết quả của hành động.
2. **Header** truyền các thông tin mà consumer dựa vào, chẳng hạn Content-Type hoặc Location.
3. **Response body** có hoặc không có tùy ngữ nghĩa status; nếu có, cấu trúc và dữ liệu phải đáp ứng cách consumer xử lý.
4. **Ngữ cảnh request và trạng thái provider** xác định khi nào phải xuất hiện phản hồi này.

Chủ đề được đặt trong module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**: thực hành kiểm thử hợp đồng của các dịch vụ Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, kiểm chứng cả consumer lẫn provider, tạo stub và nối quy trình với CI/CD. Qua bài này, bạn sẽ biết cách chọn status thành công cho từng thao tác, định nghĩa body và header đủ chính xác, nhận ra các thay đổi phá vỡ tích hợp, và viết ví dụ contract test có thể áp dụng cho Spring Boot.

Ta dùng một hệ thống đặt hàng gồm:

- **checkout-service**: consumer cần đọc tồn kho và tạo yêu cầu giữ hàng.
- **inventory-service**: provider phục vụ API tồn kho và các yêu cầu giữ hàng.

Các ví dụ dùng dữ liệu giả, phù hợp cho môi trường test độc lập.

## 2. Mã 2xx nói điều gì?

HTTP status thuộc nhóm **2xx** thể hiện request đã được xử lý thành công theo ngữ nghĩa riêng của từng mã. Không nên xem các mã 2xx là những cách viết thay thế nhau.

| Status | Ý nghĩa chủ yếu | Ví dụ tích hợp | Điều cần kiểm tra trong hợp đồng |
| --- | --- | --- | --- |
| **200 OK** | Thao tác thành công; response có thể mang biểu diễn kết quả. | GET /api/stocks/SKU-123 trả thông tin tồn kho. | Đúng status, media type và các field consumer cần trong body. |
| **201 Created** | Tài nguyên mới đã được tạo. | POST /api/reservations tạo một yêu cầu giữ hàng. | Status 201, định danh hoặc Location nếu consumer sử dụng, body nếu API cam kết trả về. |
| **202 Accepted** | Request đã được tiếp nhận để xử lý nhưng xử lý chưa hoàn tất. | POST yêu cầu xuất báo cáo tồn kho bất đồng bộ. | Status 202; nếu có, token/jobId và đường dẫn theo dõi kết quả. Không giả định nghiệp vụ đã xong. |
| **204 No Content** | Thao tác thành công và không có phần nội dung response. | DELETE một reservation đã tồn tại. | Status 204 và không có body; client không được đợi JSON. |
| **206 Partial Content** | Trả một phần biểu diễn theo range request hợp lệ. | GET tải một đoạn file báo cáo lớn. | Status, header mô tả vùng dữ liệu và nội dung phần trả về theo contract cho range. |

Mã **205 Reset Content** và các mã 2xx khác có ngữ nghĩa chuyên biệt; chỉ đưa vào hợp đồng khi API thực sự dùng đến. Đặc biệt, **304 Not Modified** có thể xuất hiện khi dùng cache có điều kiện nhưng thuộc nhóm 3xx, không phải 2xx.

### Không chọn status chỉ vì body trông giống nhau

Ba response dưới đây có ý nghĩa khác nhau:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"RSV-701","status":"CONFIRMED"}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{"id":"RSV-701","status":"CONFIRMED"}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"JOB-901","status":"QUEUED"}
~~~

Body của 200 và 201 có thể gần như giống nhau, nhưng 201 báo rằng tài nguyên mới đã được tạo. 202 chỉ cho biết request đã được **chấp nhận để xử lý**, chưa chứng minh việc giữ hàng hoàn tất. Nếu checkout-service chuyển sang màn hình thanh toán ngay khi gặp 202, đó có thể là lỗi trong hành vi consumer.

## 3. Thiết kế hợp đồng 200 OK cho thao tác đọc

Consumer gọi:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Provider trả thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

Để xử lý được response, checkout-service cần:

- Nhận **200**, vì nhánh thành công của API đọc tồn kho đã được định nghĩa như vậy.
- Nhận được **JSON**; một body HTML dù có status 200 vẫn không đáp ứng contract.
- Gắn kết quả với đúng **SKU-123** từ request.
- Đọc **available** dưới dạng số nguyên, **backorder** dưới dạng boolean.
- Parse **updatedAt** theo định dạng thời gian mà hai phía đã thống nhất.

Một bản mô tả hợp đồng theo cấu trúc:

| Thành phần | Cam kết trong tương tác GET này | Lý do |
| --- | --- | --- |
| Method và path | GET /api/stocks/SKU-123 | Chỉ đúng endpoint consumer sử dụng. |
| Provider state | “SKU-123 tồn tại và có dữ liệu tồn kho” | Đảm bảo tương tác success có thể tái lập. |
| HTTP status | **200** | Consumer đi vào nhánh trả kết quả thành công. |
| Content-Type | JSON | Consumer giải mã body như JSON. |
| sku | Bằng “SKU-123” | Response phải tương ứng request. |
| available | Số nguyên | Số tồn thay đổi theo thời gian; không nên cố định bằng 7 nếu không cần. |
| backorder | Boolean | Có thể true/false tùy trạng thái. |
| updatedAt | Timestamp hợp lệ theo định dạng đã thỏa thuận | Giá trị thời gian biến đổi nhưng phải parse được. |

**Giá trị trong response mẫu khác với matcher.** Một pact có thể dùng 7 để mock server trả cho consumer test, trong khi provider verification chỉ yêu cầu kiểu integer. Nếu tình cờ khóa mọi giá trị mẫu bằng equality, hợp đồng sẽ thất bại mỗi khi lượng tồn thay đổi hợp lệ.

### 200 không đồng nghĩa luôn có JSON

Mã 200 có thể xuất hiện trong các hoàn cảnh khác nhau, ví dụ HEAD trả header mà không có response body. Vì vậy, không suy luận cấu trúc body **chỉ từ status**. Phải đọc cả **HTTP method, endpoint, nội dung giao kèo và cách consumer dùng kết quả**.

Trong bài này, GET /api/stocks/SKU-123 có contract trả về một object JSON. Một endpoint GET khác có thể trả array, text hoặc binary. Nội dung phản hồi cần được mô tả theo đúng API cụ thể.

## 4. 201 Created: kết quả tạo tài nguyên và Location

Checkout gửi yêu cầu giữ hai sản phẩm:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "sku": "SKU-123",
  "quantity": 2
}
~~~

Nếu provider **tạo xong reservation**, một contract khả thi:

~~~http
HTTP/1.1 201 Created
Location: /api/reservations/RSV-701
Content-Type: application/json

{
  "reservationId": "RSV-701",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "CONFIRMED"
}
~~~

Với API này, ý nghĩa của mỗi thành phần là:

1. **201** xác nhận tài nguyên reservation mới đã được tạo.
2. **Location** cho consumer địa chỉ tài nguyên vừa tạo, nếu giao kèo quy định consumer dùng header đó.
3. **reservationId** cho phép consumer lưu và tham chiếu reservation.
4. **sku**, **quantity** và **status** cung cấp biểu diễn trạng thái đã được tạo, nếu API hứa trả body.

Header **Location** đặc biệt hữu ích khi consumer cần lấy chi tiết tài nguyên sau đó. Tuy nhiên, không phải mọi API trả 201 đều bắt buộc có body JSON; hình thức biểu diễn cần được thỏa thuận cụ thể. Nếu API đặt ID trong path Location mà không trả ID ở body, consumer phải dựa vào Location hoặc một cách truy xuất khác đã được công bố.

### Đừng khóa cứng ID được sinh tự động

Trong test, RSV-701 là ví dụ. Ở môi trường thật, provider có thể sinh RSV-702. Hợp đồng không nên mặc định yêu cầu **mọi lần POST phải trả đúng RSV-701**. Tùy nhu cầu consumer:

- Kiểm tra reservationId đúng kiểu hoặc pattern mã được cam kết.
- Kiểm tra Location có định dạng path thích hợp nếu client dựa vào Location.
- Nếu cần đối chiếu ID trong Location và body, dùng cách kiểm tra quan hệ phù hợp với công cụ hoặc test tích hợp bổ sung; hai regex độc lập chỉ kiểm tra từng chuỗi, không chứng minh chúng bằng nhau.
- Giữ những giá trị cần chính xác trong ngữ cảnh interaction, ví dụ **sku** phải tương ứng SKU consumer vừa gửi.

Một API idempotent có thể trả status khác khi lặp lại cùng một request theo quy ước của API. Nếu consumer có hành vi retry, hãy mô tả riêng các trường hợp đã thống nhất; không giả định 201 và 200 có thể thay thế tùy ý.

## 5. 202 Accepted: thành công ở bước tiếp nhận, chưa hoàn tất xử lý

Giả sử tạo báo cáo tồn kho là công việc mất thời gian:

~~~http
POST /api/stock-reports HTTP/1.1
Content-Type: application/json

{"warehouse":"HCM-01"}
~~~

Provider chỉ đưa job vào hàng đợi:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/report-jobs/JOB-901

{
  "jobId": "JOB-901",
  "status": "QUEUED"
}
~~~

Status **202** nói rằng request được chấp nhận để xử lý; tại thời điểm đó quá trình có thể **chưa bắt đầu, đang chạy hoặc về sau thất bại**. Nếu consumer cần kết quả, hợp đồng phải làm rõ cách theo dõi: jobId, URL giám sát, hoặc cơ chế sự kiện/callback. Header Location và body trên là một **thiết kế API cụ thể**, không phải các thành phần luôn tự động có ở mọi phản hồi 202.

Để kiểm thử đúng:

- Contract của **POST** bảo vệ status 202 cùng định dạng jobId và thông tin theo dõi nếu được cam kết.
- Contract của **GET /api/report-jobs/{jobId}** (nếu API có endpoint này) bảo vệ các trạng thái job mà consumer hiểu, như QUEUED, RUNNING, COMPLETED, FAILED.
- Không khẳng định báo cáo đã được tạo xong chỉ vì request POST trả về 202.
- Test quy trình nghiệp vụ hoàn thành bất đồng bộ bằng kiểm thử tích hợp thích hợp, vì một interaction contract đơn lẻ không chứng minh toàn bộ workflow đã chạy xong.

Nếu thay 202 bằng 200 kèm payload “completed”, consumer có thể xử lý khác. Do đó việc đổi status thành công vẫn có thể là **breaking change**, ngay cả khi cả hai mã đều thuộc nhóm 2xx.

## 6. 204 No Content: thành công nhưng không có body

Checkout giải phóng reservation:

~~~http
DELETE /api/reservations/RSV-701 HTTP/1.1
~~~

Provider xác nhận đã thực hiện thao tác:

~~~http
HTTP/1.1 204 No Content
~~~

**204** có ngữ nghĩa riêng: thông điệp phản hồi **không có content body**. Không nên thêm JSON như dưới đây:

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{}
~~~

Đó là phản hồi không nhất quán: một số thư viện có thể bỏ qua body, một số client có thể xử lý khó đoán hoặc server/proxy không chấp nhận cách gửi như vậy. Với 204, hãy để body trống và đừng buộc client gọi JSON deserializer.

### Phân biệt các kiểu “rỗng”

| Phản hồi | Có body? | Ý nghĩa khi thiết kế contract |
| --- | --- | --- |
| **204** và không có body | Không | Đúng cho thao tác đã thành công nhưng không có biểu diễn trả về. |
| **200** với body **{}** | Có | JSON object rỗng, không đồng nghĩa vắng content. |
| **200** với body **[]** | Có | JSON array rỗng; thích hợp cho danh sách không có phần tử nếu API cam kết cách này. |
| **200** với body **null** | Có | JSON literal null; có thể khiến DTO/object consumer xử lý khác. |
| **200** với body **{"items":[]}** | Có | Object bao danh sách rỗng; vẫn có cấu trúc dữ liệu rõ ràng. |

Nếu client gọi GET danh sách để hiển thị một bảng, nhiều API chọn 200 với array rỗng hoặc object chứa items rỗng. Đừng tự động chuyển sang 204 chỉ vì không có dòng dữ liệu: việc đó thay đổi hình dạng response và có thể phá vỡ consumer đang deserialize một danh sách.

DELETE không nhất thiết luôn dùng 204. Tùy giao kèo, nó có thể trả 200 kèm biểu diễn kết quả hoặc 202 nếu xử lý bất đồng bộ. Hãy kiểm thử status mà API **thực sự cam kết**.

## 7. Các cấu trúc JSON thành công thường gặp

### 7.1. Object đơn

~~~json
{
  "sku": "SKU-123",
  "available": 7
}
~~~

Một object đơn phù hợp khi consumer đọc một tài nguyên xác định. Hợp đồng cần bảo vệ các field consumer dùng và quy tắc kiểu dữ liệu, nullability hoặc định dạng tương ứng.

### 7.2. Danh sách trực tiếp

~~~json
[
  {"sku": "SKU-123", "available": 7},
  {"sku": "SKU-124", "available": 0}
]
~~~

Consumer phải mong đợi **JSON array**. Nếu provider chuyển sang object chứa items, dù vẫn trả 200, consumer cũ có thể deserialize thất bại. Matcher mảng cũng cần xét cấu trúc **từng phần tử**, không chỉ xác nhận array tồn tại.

### 7.3. Response envelope

~~~json
{
  "data": {
    "sku": "SKU-123",
    "available": 7
  },
  "meta": {
    "requestId": "req-901"
  }
}
~~~

Envelope có lợi khi muốn nhóm dữ liệu và metadata. Nhưng nếu consumer hiện đang đọc sku ở mức gốc, chuyển sang data.sku là thay đổi cấu trúc **không tương thích** dù tất cả field vẫn còn. Hợp đồng cần ghi rõ JSON path, không chỉ tên field.

### 7.4. Danh sách phân trang

~~~json
{
  "items": [
    {"sku": "SKU-123", "available": 7}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 135,
  "hasNext": true
}
~~~

Nếu consumer dựa vào hasNext để tải trang kế, bỏ hoặc đổi kiểu hasNext có thể phá vỡ luồng điều hướng. Nếu consumer chỉ render items và không dùng tổng số, không nên đóng cứng totalElements bằng giá trị mẫu 135.

Khi danh sách rỗng, một phản hồi phù hợp với cùng schema là:

~~~json
{
  "items": [],
  "page": 0,
  "size": 20,
  "totalElements": 0,
  "hasNext": false
}
~~~

Hợp đồng nên bảo vệ việc items vẫn là array ngay cả khi rỗng. Chỉ tạo fixture có một phần tử có thể bỏ sót lỗi xử lý danh sách rỗng ở consumer; nên có thêm tương tác cho trường hợp không có dữ liệu nếu consumer sử dụng nó.

### 7.5. Quy tắc về field bắt buộc, nullable và phần tử mảng

Ba phản hồi sau mang ý nghĩa khác nhau:

~~~json
{"warehouse": "HCM-01"}
~~~

~~~json
{"warehouse": null}
~~~

~~~json
{}
~~~

Field warehouse lần lượt là string, null và **vắng mặt**. Một DTO Java dùng field primitive, wrapper, Optional hoặc validation annotation có thể xử lý các trạng thái khác nhau. Hợp đồng chỉ nên cho phép null/field thiếu khi consumer thực sự hỗ trợ.

Tương tự, number và string có nội dung giống nhau không phải cùng một kiểu JSON:

~~~json
{"available": 7, "backorder": false}
~~~

~~~json
{"available": "7", "backorder": "false"}
~~~

Consumer Java/Spring có thể được cấu hình ép kiểu trong một số trường hợp, nhưng không nên dựa vào ép kiểu ngầm khi hợp đồng đã yêu cầu số nguyên và boolean. Nếu mã nguồn cần số tiền, hãy chọn cách biểu diễn tiền được thống nhất (đơn vị nhỏ nhất dưới dạng integer hoặc decimal chính xác), tránh tự do đổi sang chuỗi.

## 8. Hợp đồng thành công gồm status, header và body

Xem xét từng lớp trong response:

| Lớp | Phải quyết định gì? | Ví dụ thay đổi gây rủi ro |
| --- | --- | --- |
| **Status** | 200/201/202/204 xuất hiện khi nào? | POST đang tạo xong đổi từ 201 sang 202, consumer tưởng đã hoàn tất. |
| **Header** | Media type hoặc Location nào consumer thực sự dùng? | Bỏ Location khi consumer chỉ lấy URL tài nguyên từ header. |
| **Hình dạng body** | Object, array, envelope hay không có body? | 200 object đổi thành 200 array, hoặc 204 kèm JSON. |
| **Field bắt buộc** | Tên field, kiểu, nullable, định dạng? | available đổi từ integer sang string. |
| **Giá trị/quan hệ** | Điều gì phải cố định, điều gì được biến đổi? | sku trả về khác SKU trong path request. |
| **Ngữ cảnh** | Provider state nào tạo response này? | Tương tác 200 được verify khi fixture không có SKU, provider trả 404. |

**Content-Type** diễn tả media type của phần nội dung. Nếu có JSON body, test nên kiểm tra media type mà consumer hỗ trợ. Header có thể mang tham số như charset; việc so khớp toàn chuỗi có thể quá chặt nếu client chỉ cần application/json. Trường hợp **204 không có body**, không nên đặt yêu cầu phải có Content-Type JSON.

**Location** là thông tin URL, có thể là absolute URI hoặc relative reference theo quy ước API. Hợp đồng nên bảo vệ điều consumer cần: có thể là sự hiện diện của Location, dạng đường dẫn đúng hoặc khả năng client truy xuất tài nguyên sau khi tạo.

Các header khác như ETag, Cache-Control, Retry-After hoặc correlation ID chỉ nên là điều kiện bắt buộc nếu consumer dựa vào chúng. Sao chép tất cả header mẫu vào pact có thể khiến contract quá chặt.

## 9. Biểu diễn một tương tác 200 bằng Pact JVM

Pact mô tả tương tác từ góc nhìn consumer: request mà checkout-service gửi và response mà nó cần nhận. Ví dụ dưới đây dùng Pact JVM DSL với JUnit 5 trong môi trường Java/Spring. Các import và cấu hình build cần chọn theo phiên bản Pact của dự án.

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockSuccessPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 có thông tin tồn kho")
        .uponReceiving("GET trả tồn kho của SKU-123")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .booleanType("backorder", false)
            .stringMatcher(
                "updatedAt",
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                "2026-12-10T09:00:00Z"))
        .toPact();
}
~~~

Đọc kỹ các cam kết:

- **200** là giá trị cố định của status; nếu provider trả 201 hoặc 204 cho interaction này, verification phải báo khác biệt.
- **sku** phải đúng SKU-123, vì interaction gắn với path này.
- **available** phải là số nguyên; giá trị 7 được dùng làm ví dụ để mock server trả cho client test.
- **backorder** phải là boolean; giá trị false là ví dụ, không có nghĩa mọi SKU đều false.
- **updatedAt** phải đúng định dạng đã chọn. Regex minh họa kiểm tra hình dạng UTC đến giây, chưa xác minh ngày lịch tồn tại; nếu API hỗ trợ offset khác, phải mô tả format rộng đúng cam kết.

### Consumer test sử dụng response mô phỏng

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryClientPactTest {

    // Đặt phương thức @Pact stockSuccessPact(...) ở cùng lớp.

    @Test
    @PactTestFor(pactMethod = "stockSuccessPact")
    void docDuocTonKho(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockResponse response = client.getStock("SKU-123");

        assertEquals("SKU-123", response.sku());
        assertEquals(7, response.available());
        assertFalse(response.backorder());
        assertNotNull(response.updatedAt());
    }
}
~~~

InventoryClient và StockResponse trong ví dụ là lớp ứng dụng, cần hiện thực để client gọi HTTP thật qua mock server. Test kiểm tra logic client đọc dữ liệu mẫu; Pact mock server đồng thời kiểm tra request có khớp interaction. Assertion available == 7 ở consumer test **không buộc provider production luôn trả 7**: giá trị ví dụ trong pact giúp mock server tạo dữ liệu, còn matcher **integerType** là điều kiện provider verification áp dụng.

Đừng chỉ tạo pact file rồi không gọi client thật. Khi đó hợp đồng có thể tồn tại nhưng consumer chưa được chứng minh rằng nó deserialize, kiểm tra status và đọc body đúng.

### Tương tác 204 trong Pact

Một interaction DELETE thành công không có body:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact cancelReservationPact(PactDslWithProvider builder) {
    return builder
        .given("reservation RSV-701 tồn tại và có thể hủy")
        .uponReceiving("DELETE hủy reservation RSV-701")
        .path("/api/reservations/RSV-701")
        .method("DELETE")
        .willRespondWith()
        .status(204)
        .toPact();
}
~~~

Đối với 204, không định nghĩa một JSON body giả như {}. Consumer test nên xác nhận client thực hiện thao tác thành công mà không cố parse JSON. Provider verification cần chạy khi state tương ứng đã được chuẩn bị.

### Đưa 201 vào Pact như thế nào?

Với POST tạo reservation, contract cần diễn đạt method, path, request body, **status(201)**, cùng header Location và body nếu consumer cần. Khi Location/ID được sinh động, dùng matcher cho định dạng và test bổ sung nếu consumer cần đảm bảo Location và reservationId tham chiếu cùng một tài nguyên. Nếu fixture sinh cố định RSV-701, equality với RSV-701 chỉ đúng trong provider state được kiểm soát; đừng biến một ID thử nghiệm thành cam kết chung của API.

## 10. Biểu diễn bằng Spring Cloud Contract

Spring Cloud Contract (SCC) có thể sinh test phía provider và stub cho consumer từ DSL. Ví dụ sau mô tả GET thành công 200:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'get_stock_success'
    request {
        method 'GET'
        url '/api/stocks/SKU-123'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-123',
            available: 7,
            backorder: false,
            updatedAt: '2026-12-10T09:00:00Z'
        )
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.available', byType())
            jsonPath('$.backorder', byType())
            jsonPath('$.updatedAt',
                byRegex('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'))
        }
    }
}
~~~

Body là dữ liệu mẫu dùng để dựng stub/test; bodyMatchers chỉ rõ trường nào phải equality, trường nào theo type hoặc pattern. Nếu provider trả 204, điều kiện status 200 sẽ thất bại, dù provider vẫn trả mã 2xx.

Ví dụ contract riêng cho DELETE thành công:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'cancel_reservation_success'
    request {
        method 'DELETE'
        url '/api/reservations/RSV-701'
    }
    response {
        status 204
    }
}
~~~

Không khai báo body JSON cho 204. Với các contract 201/202 cần body hoặc Location, hãy thêm chúng theo nhu cầu consumer. Đường dẫn dùng dữ liệu cố định trong hai ví dụ chỉ là interaction phục vụ kiểm thử; nếu API chấp nhận nhiều ID, hãy sử dụng cơ chế request matcher/biến phù hợp với DSL và phiên bản SCC.

**Pact và SCC có vai trò, quy trình sinh artifact và cú pháp khác nhau.** Pact thường xuất phát từ tương tác consumer, provider xác minh pact; SCC có thể quản lý contract ở provider hoặc repo hợp đồng chung để sinh test/stub. Điểm chung là **status, header và body đều phải được mô tả theo ngữ nghĩa của một interaction cụ thể**.

## 11. Triển khai phản hồi đúng nghĩa trong Spring Boot

Một controller có thể trả các status phù hợp qua ResponseEntity:

~~~java
@RestController
@RequestMapping("/api")
class InventoryController {
    private final InventoryService service;

    InventoryController(InventoryService service) {
        this.service = service;
    }

    @GetMapping("/stocks/{sku}")
    ResponseEntity<StockResponse> getStock(@PathVariable String sku) {
        return ResponseEntity.ok(service.getStock(sku));
    }

    @PostMapping("/reservations")
    ResponseEntity<ReservationResponse> reserve(
            @RequestBody CreateReservation request) {
        ReservationResponse created = service.reserve(request);
        URI location = URI.create(
            "/api/reservations/" + created.reservationId());
        return ResponseEntity.created(location).body(created);
    }

    @DeleteMapping("/reservations/{id}")
    ResponseEntity<Void> cancel(@PathVariable String id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

Trong ví dụ này:

- GET trả **200** và object StockResponse (Spring sẽ serialize thành JSON theo cấu hình phù hợp).
- POST trả **201**, Location và object ReservationResponse.
- DELETE trả **204**, không serialize body.

Các class StockResponse, ReservationResponse, CreateReservation và InventoryService là thành phần của ứng dụng, được lược bỏ để tập trung vào contract HTTP. Validation request, xử lý lỗi, transaction và quyền truy cập cần được thiết kế riêng.

### Test provider dùng MockMvc

Test controller giúp phát hiện việc Spring trả sai status hoặc content type trước khi provider verification chạy:

~~~java
@Test
void getStockTra200VaJson() throws Exception {
    mockMvc.perform(get("/api/stocks/SKU-123")
            .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andExpect(jsonPath("$.sku").value("SKU-123"))
        .andExpect(jsonPath("$.available").isNumber())
        .andExpect(jsonPath("$.backorder").isBoolean());
}

@Test
void cancelTra204KhongBody() throws Exception {
    mockMvc.perform(delete("/api/reservations/RSV-701"))
        .andExpect(status().isNoContent())
        .andExpect(content().string(""));
}
~~~

Các test này giả định fixture/mock service đã tạo trạng thái đúng. Chúng là lớp kiểm chứng của provider; **không thay thế** Pact provider verification hoặc SCC-generated test vì hợp đồng tích hợp còn phải xuất phát từ những gì consumer yêu cầu và được đối chiếu với artifact tương ứng.

## 12. Provider state: status phụ thuộc vào điều kiện request

Trong contract testing, không thể chỉ phát biểu “GET luôn trả 200”. Với SKU tồn tại thì GET có thể trả 200; với SKU không tồn tại, cùng endpoint có thể trả 404. Hợp đồng success phải gắn với điều kiện đầu vào và state thích hợp.

Ví dụ:

| Interaction | State được chuẩn bị | Kỳ vọng |
| --- | --- | --- |
| GET /api/stocks/SKU-123 | SKU-123 tồn tại | 200 + JSON object tồn kho. |
| POST /api/reservations | SKU-123 có đủ hàng và payload hợp lệ | 201 + thông tin reservation đã tạo. |
| POST /api/stock-reports | Request hợp lệ; API thiết kế xử lý async | 202 + thông tin job nếu được cam kết. |
| DELETE /api/reservations/RSV-701 | RSV-701 tồn tại, được phép hủy | 204, không có body. |

Nếu không tạo đúng state, provider có thể trả 404/409/422 thay vì response success dự kiến. Điều đó chưa đủ kết luận status contract sai; cần kiểm tra fixture. Ngược lại, không nên nới hợp đồng thành “chấp nhận mọi 2xx” chỉ để test pass.

### Cô lập dữ liệu cho verification

Với provider Spring, nên dành database/test schema riêng hoặc tạo fixture có thể reset. Từng provider state cần thiết lập điều kiện tái lập được: tồn kho của SKU, reservation đã tạo, quy tắc giữ hàng. Tránh dùng lượng tồn thay đổi bởi các test khác, tránh phụ thuộc thứ tự chạy và tránh xóa dữ liệu chung của môi trường.

Với tạo tài nguyên POST, nếu ID được sinh ngẫu nhiên, hãy cân nhắc matcher phù hợp hoặc cấu hình ID ổn định trong state/test fixture. Nếu nhiều interaction dùng cùng một reservation, phải đảm bảo mỗi interaction có trạng thái riêng theo cách verification chạy.

## 13. Thay đổi nào làm vỡ hợp đồng thành công?

Giả sử consumer đang dùng contract 200 cho GET, 201 cho POST và 204 cho DELETE như ví dụ trên.

| Thay đổi ở provider | Đánh giá | Lý do |
| --- | --- | --- |
| GET tồn kho vẫn 200, available đổi từ 7 thành 5 | Thường tương thích | Nếu matcher yêu cầu integer, giá trị có thể thay đổi. |
| GET 200 nhưng available trở thành string "5" | Phá vỡ | Consumer đọc số nguyên; đổi kiểu JSON. |
| GET 200 nhưng đổi field available thành quantity | Phá vỡ | Consumer không tìm được field cũ. |
| GET 200 nhưng JSON object được bọc trong data | Có thể phá vỡ | JSON path đổi từ $.available thành $.data.available. |
| GET 200 và thêm field warehouseName | Thường tương thích | Nếu consumer bỏ qua field lạ và cấu hình deserialize cho phép. |
| GET danh sách không có dữ liệu đổi từ {"items":[]} thành 204 | Có thể phá vỡ | Consumer đang mong đợi object chứa array. |
| POST tạo tài nguyên đổi 201 thành 200 | Có thể phá vỡ | Consumer có thể dựa vào status 201 và Location. |
| POST trả 201 nhưng bỏ Location | Phá vỡ nếu consumer dùng Location | Consumer mất đường dẫn đọc tài nguyên vừa tạo. |
| POST xử lý async đổi 202 thành 201 | Có thể phá vỡ | Ngữ nghĩa “đã hoàn tất tạo” khác “đã tiếp nhận”. |
| DELETE đổi 204 thành 200 kèm {"ok":true} | Có thể phá vỡ | Client có thể chỉ chấp nhận 204 hoặc không đọc body. |
| DELETE vẫn 204 nhưng gắn thêm {} vào body | Không phù hợp ngữ nghĩa 204 | Response 204 không có content body. |

**“Có thể phá vỡ”** nghĩa là cần đối chiếu với hành vi consumer và giao kèo API; không chỉ nhìn vào việc cả hai status đều là 2xx. Nếu consumer chủ động hỗ trợ nhiều status, hợp đồng nên có các interaction tương ứng. Tránh suy diễn rằng mọi mã thành công đều thay thế nhau được.

### Chọn matcher cho status

Status trong tương tác thường là một giá trị **cụ thể**, ví dụ 200 hoặc 201. Nới thành “bất kỳ mã 2xx” có thể quá lỏng, vì:

- 200 kèm JSON và 204 không body dẫn đến cách đọc dữ liệu khác nhau.
- 201 và 202 khác nhau về việc tài nguyên đã tạo hay request mới được chấp nhận.
- Client có thể chuyển nhánh theo status cụ thể.

Hãy khai báo từng interaction thành công có ý nghĩa riêng, thay vì xóa mất ngữ nghĩa bằng cách chỉ kiểm tra khoảng số 200–299.

## 14. Đưa hợp đồng vào quy trình CI/CD

Với **Pact**:

1. Consumer CI chạy Pact test với client Java/Spring thực để tạo pact file mô tả các interaction 200, 201, 202, 204 mà consumer sử dụng.
2. Publish pact cùng version/commit của checkout-service lên **Pact Broker**.
3. Provider CI lấy pact phù hợp, thiết lập từng provider state và chạy provider verification trên inventory-service thật; ghi lại kết quả verification gắn với version provider.
4. Trước khi deploy, dùng **can-i-deploy** để kiểm tra khả năng tương thích của các phiên bản với môi trường đích. Sau triển khai, ghi nhận phiên bản đã triển khai theo quy trình đang dùng.

Với **Spring Cloud Contract**, contract DSL sinh test phía provider và stub dành cho consumer. Quản lý version của contract/stub và chạy chúng cùng version ứng dụng tương ứng. Đừng giả định stub mới nhất luôn đại diện cho provider đang chạy ở production.

Trong cả hai hướng, chất lượng đến từ việc giữ đúng **status + header + body + state**. Pact Broker hoặc pipeline không tự phát hiện một điều kiện bị bỏ sót nếu cả consumer lẫn provider test chưa từng mô tả nó.

### Tìm nguyên nhân khi test đỏ

- **Sai status**: kiểm tra method, path, trạng thái test, mapping controller và kết quả service. Ví dụ response 404 có thể do chưa tạo SKU trong provider state.
- **Đúng status, sai body**: kiểm tra DTO, Jackson serialization, JSON path, null và matcher.
- **Đúng status/body, sai header**: kiểm tra content negotiation, Location và cách Spring cấu hình ResponseEntity.
- **Test xanh ở consumer nhưng đỏ ở provider**: mock đang phản hồi đúng pact, còn provider chưa đáp ứng pact hoặc state chưa được dựng đúng.
- **Hai test đều xanh nhưng consumer vẫn lỗi production**: xem xét status/field/nhánh chưa có trong contract, version consumer-provider triển khai lệch, hoặc dữ liệu thực nằm ngoài các trường hợp đã mô tả.

Không chữa lỗi status bằng cách chuyển mọi kỳ vọng sang “2xx bất kỳ”. Tìm xem mismatch phản ánh breaking change thật hay vấn đề fixture/cấu hình.

## 15. Thực hành: thiết kế các phản hồi thành công cho Reservation API

Hãy định nghĩa hợp đồng cho ba hành động:

**A. Đọc reservation**

~~~http
GET /api/reservations/RSV-701
~~~

Khi reservation tồn tại, consumer cần ID, SKU, quantity và status để hiển thị.

**B. Tạo reservation**

~~~http
POST /api/reservations
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Provider tạo xong reservation và consumer cần đường dẫn để truy xuất lại.

**C. Hủy reservation**

~~~http
DELETE /api/reservations/RSV-701
~~~

Khi hủy thành công, consumer không cần body.

Một phương án thiết kế:

| Hành động | Status kỳ vọng | Header quan trọng | Body theo contract |
| --- | --- | --- | --- |
| A. GET | 200 | Content-Type JSON | Object có reservationId, sku, quantity, status. |
| B. POST | 201 | Location trỏ tới reservation được tạo; Content-Type JSON nếu có body | Object xác nhận tạo thành công, ID và trạng thái; ID có thể biến thiên. |
| C. DELETE | 204 | Không yêu cầu Content-Type JSON | Không có body. |

Tiếp tục thử các tình huống:

1. Provider trả **200** cho GET nhưng quantity dưới dạng "2". Kết quả verification nên thế nào nếu DTO consumer dùng integer?
2. Provider trả **201** cho POST nhưng Location chứa ID khác với body. Hai matcher regex độc lập có đủ chứng minh tính nhất quán không?
3. Provider trả **204** cho DELETE và kèm body {}. Có đúng ngữ nghĩa HTTP không?
4. GET danh sách reservation trống nên trả 200 với items rỗng hay 204? Hãy căn cứ contract đã công bố và cách consumer deserialize.
5. Provider trả **202** cho POST thay vì 201 vì chuyển sang xử lý async. Consumer phải thay đổi luồng nào trước khi chấp nhận hợp đồng mới?

Gợi ý đối chiếu: (1) trượt nếu field bắt buộc là integer; (2) chưa đủ, cần kiểm tra quan hệ giữa hai giá trị; (3) không; (4) dùng dạng đã cam kết, thường giữ 200 với cấu trúc danh sách rỗng nếu consumer cần danh sách; (5) phải xử lý trạng thái chờ, theo dõi kết quả và tình huống xử lý cuối cùng thất bại.

## 16. Ghi nhớ

- **Status là một phần của hợp đồng**, không chỉ là nhãn “thành công”. Chọn 200, 201, 202, 204 theo hành vi thực tế của API và điều consumer cần biết.
- **201** biểu thị đã tạo tài nguyên; **202** biểu thị đã tiếp nhận để xử lý; **204** thành công nhưng không có response body.
- Khi response có body, hãy xác định rõ **JSON shape**, field, kiểu dữ liệu, định dạng, điều kiện null và giá trị quan trọng. Header như Content-Type và Location cũng phải được kiểm tra khi consumer phụ thuộc.
- Mỗi tương tác thành công cần **request và provider state** phù hợp; dữ liệu test phải cô lập và tái lập được.
- Dùng Pact hoặc Spring Cloud Contract để kiểm chứng cả **consumer** và **provider**; quản lý artifact theo version và chặn triển khai không tương thích bằng quy trình CI/CD.

Thiết kế đúng status và cấu trúc phản hồi giúp checkout-service hiểu chính xác **điều gì đã xảy ra sau request**, đồng thời cho phép inventory-service phát triển mà không vô tình phá vỡ cách consumer xử lý dữ liệu.
