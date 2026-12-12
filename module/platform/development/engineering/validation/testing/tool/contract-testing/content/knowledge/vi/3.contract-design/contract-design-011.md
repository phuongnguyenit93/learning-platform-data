# Nhận diện hợp đồng quá chặt hoặc quá lỏng

## 1. Vì sao phải nhận diện mức độ chặt của hợp đồng?

Trong contract testing, hợp đồng mô tả những điều kiện mà một dịch vụ phải đáp ứng để dịch vụ tiêu thụ nó (consumer) tiếp tục hoạt động. Hợp đồng quá chặt khiến thay đổi hợp lệ ở provider cũng làm kiểm thử thất bại. Hợp đồng quá lỏng lại cho phép thay đổi nguy hiểm đi qua CI, đến khi consumer chạy thật mới phát sinh lỗi.

Vì vậy, chất lượng của một hợp đồng không được đo bằng số lượng assertion hay số trường được kiểm tra. Hợp đồng tốt phải kiểm tra **đủ các cam kết mà consumer phụ thuộc**, đồng thời cho phép provider thay đổi những chi tiết mà consumer không quan tâm.

Bài học thuộc chương **Thiết kế hợp đồng** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Trong thực hành Java/Spring với Pact, Pact Broker và Spring Cloud Contract, bạn sẽ cần đánh giá độ chặt của matcher, dữ liệu ví dụ, provider state và cách chạy kiểm thử ở cả hai phía. Mục tiêu là phát hiện thay đổi phá vỡ tích hợp mà không tạo ra hàng loạt cảnh báo giả.

Ta dùng ví dụ **checkout-service** gọi **inventory-service** để lấy thông tin tồn kho:

~~~http
GET /api/stock/SKU-123
Accept: application/json
~~~

Provider trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "name": "Bàn phím cơ",
  "available": 12,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

Consumer dùng **sku** để gắn kết quả với mặt hàng đã yêu cầu, dùng **available** để quyết định có cho phép checkout, dùng **backorder** để chọn luồng xử lý, và parse **updatedAt** để hiển thị thời điểm cập nhật. **name** chỉ được hiển thị trên màn hình.

Sự phụ thuộc này là căn cứ thiết kế hợp đồng. Ví dụ response là dữ liệu minh họa; nó không tự nói lên rằng mọi trường phải luôn có đúng các giá trị trên.

## 2. Hai thái cực và dấu hiệu nhận biết

### Hợp đồng quá chặt (over-specified)

Hợp đồng quá chặt đặt ra yêu cầu vượt quá điều consumer thực sự cần. Nó có thể đóng cứng các giá trị biến thiên, thứ tự không có ý nghĩa, mọi header hoặc mọi chi tiết triển khai. Kết quả là provider thay đổi hợp lệ vẫn bị coi là không tương thích.

Ví dụ: Pact yêu cầu **available** luôn bằng 12, **updatedAt** luôn bằng một timestamp cụ thể, và **name** luôn là "Bàn phím cơ". Provider cập nhật tồn kho thành 7 hoặc đổi tên hiển thị thì provider verification thất bại, dù consumer vẫn xử lý đúng.

Các dấu hiệu thường gặp:

- Matcher equality được áp dụng cho dữ liệu động như ID phát sinh, thời gian, số lượng, số dư hoặc tên hiển thị.
- Hợp đồng sao chép toàn bộ response mẫu, kể cả field mà consumer không đọc.
- Kiểm tra chính xác thứ tự phần tử trong mảng dù consumer coi mảng là tập dữ liệu không có thứ tự.
- Đóng cứng mọi header, query parameter hoặc chi tiết định dạng mà consumer không phụ thuộc.
- Một thay đổi chỉ ở cách biểu diễn nội bộ của provider cũng khiến hàng loạt consumer contract thất bại.
- Các tương tác kiểm thử phụ thuộc vào fixture có giá trị duy nhất và không phản ánh dữ liệu hợp lệ khác trong môi trường thật.

### Hợp đồng quá lỏng (under-specified)

Hợp đồng quá lỏng không bảo vệ đủ các điều kiện mà consumer cần. Matcher có thể chỉ xác nhận field tồn tại hoặc là một kiểu rất chung, trong khi consumer phụ thuộc vào định dạng, tập giá trị hoặc quan hệ giữa các trường.

Ví dụ: **sku** chỉ được kiểm tra là string, nên provider trả "SKU-999" cho request "SKU-123" vẫn qua. **updatedAt** chỉ được kiểm tra là string, nên "yesterday" vẫn qua dù consumer parse bằng OffsetDateTime.

Các dấu hiệu thường gặp:

- Chỉ kiểm tra kiểu string/number mà bỏ qua định dạng hoặc tập giá trị consumer xử lý.
- Không kiểm tra field bắt buộc, HTTP status, content type hoặc header ảnh hưởng đến việc giải mã.
- Cho phép null, field vắng mặt hoặc mảng rỗng trong khi consumer không xử lý các trường hợp đó.
- Bỏ qua quan hệ giữa request và response, ví dụ mã định danh trả về không khớp mã đã gửi.
- Dùng regex rộng đến mức chấp nhận dữ liệu không hợp lệ.
- Chỉ chạy consumer test với mock mà không xác minh provider thật có đáp ứng hợp đồng.
- Dữ liệu provider state không đại diện cho các nhánh quan trọng như còn hàng, hết hàng hoặc không tìm thấy SKU.

### Phân biệt lỗi hợp đồng với lỗi kiểm thử

Một kiểm thử thất bại chưa chắc chứng minh provider đã phá vỡ tương thích. Nguyên nhân có thể là matcher quá chặt, fixture sai, provider state không được thiết lập, hoặc môi trường kiểm thử không cô lập.

Ngược lại, một kiểm thử xanh chưa chứng minh hợp đồng đủ mạnh. Nếu matcher bỏ qua điều kiện consumer cần, test có thể xanh trong khi ứng dụng vẫn lỗi khi nhận dữ liệu thực.

Khi điều tra, hãy hỏi hai câu:

1. **Nếu provider thực hiện thay đổi này, consumer có thể quan sát thấy và bị ảnh hưởng không?**
2. **Nếu thay đổi này được phép đi qua, hợp đồng có còn bảo vệ mọi giả định mà consumer dùng không?**

Nếu câu thứ nhất là không nhưng test thất bại, kiểm tra xem hợp đồng có quá chặt. Nếu câu thứ hai là không nhưng test vẫn xanh, hợp đồng có thể quá lỏng.

## 3. Đánh giá theo từng thành phần của tương tác

Đừng gắn nhãn toàn bộ hợp đồng là chặt hoặc lỏng chỉ từ một matcher. Một hợp đồng có thể quá chặt ở **name**, quá lỏng ở **sku**, nhưng phù hợp ở **available**. Hãy đánh giá từng phần theo hành vi consumer.

| Thành phần | Quá chặt | Quá lỏng | Cân bằng cho ví dụ tồn kho |
| --- | --- | --- | --- |
| HTTP status | Chỉ chấp nhận một status trong mọi tình huống dù consumer hỗ trợ nhiều luồng lỗi. | Chấp nhận bất kỳ status nào. | Xác định riêng tương tác thành công và từng phản hồi lỗi consumer cần xử lý. |
| Content-Type | Đóng cứng cả tham số không ảnh hưởng như charset nếu thư viện không phụ thuộc. | Không xác minh media type, để consumer nhận HTML hoặc text ngoài dự kiến. | Xác minh media type JSON theo cách consumer giải mã. |
| sku | Đóng cứng một SKU cho mọi request trong hệ thống. | Chỉ kiểm tra là string. | Trong interaction cho SKU-123, yêu cầu response trả đúng SKU-123; các interaction khác có SKU riêng. |
| name | So khớp equality với tên mẫu. | Chấp nhận mọi JSON value, kể cả object hoặc null. | String nếu consumer chỉ hiển thị tên; quy định nullable nếu consumer hỗ trợ null. |
| available | Bắt buộc luôn là 12. | Chỉ kiểm tra number trong khi consumer cần số nguyên không âm. | Kiểu số phù hợp DTO; thêm kiểm tra miền giá trị nếu đó là cam kết consumer cần. |
| backorder | Luôn false. | Chỉ kiểm tra string hoặc bỏ qua field. | Boolean; có tương tác/provider state cho cả hai nhánh nếu consumer có xử lý. |
| updatedAt | Timestamp phải đúng thời điểm fixture. | Bất kỳ string nào cũng qua. | Định dạng thời gian mà consumer parse được, có timezone theo thỏa thuận. |
| warehouses | Đóng cứng chính xác phần tử và thứ tự nếu không có ý nghĩa. | Chỉ xác minh đây là array, không kiểm tra cấu trúc phần tử. | Kiểm tra kiểu/field mỗi phần tử và số lượng tối thiểu nếu consumer yêu cầu. |

### Ma trận phụ thuộc của consumer

Trước khi viết matcher, ghi rõ consumer thực hiện điều gì với từng trường:

| Field | Consumer làm gì? | Điều kiện quan sát được cần bảo vệ |
| --- | --- | --- |
| sku | So sánh với SKU đã gửi. | Phải bằng mã trong request của interaction. |
| name | Hiển thị văn bản. | Là string nếu UI không hỗ trợ kiểu khác. |
| available | So sánh với số lượng cần mua. | Là số có thể parse theo kiểu DTO; giá trị nằm trong miền nghiệp vụ được hỗ trợ. |
| backorder | Chọn nhánh cho phép đặt trước. | Là boolean và có giá trị đúng trong từng scenario. |
| updatedAt | Parse và hiển thị thời gian. | Tuân theo format và timezone đã thống nhất. |

Ma trận này giúp tách ba nhóm:

- **Điều kiện cấu trúc:** field bắt buộc, kiểu dữ liệu, object/array và nullable.
- **Điều kiện biểu diễn:** format ngày giờ, UUID, mã định danh, đơn vị hoặc tập ký tự.
- **Điều kiện ngữ nghĩa:** mã trả về phải tương ứng request, trạng thái thuộc tập consumer hiểu, số lượng đáp ứng nhánh nghiệp vụ.

Không phải mọi điều kiện đều phù hợp với một matcher đơn lẻ. Có điều kiện nên được thể hiện bằng một interaction riêng, provider state riêng hoặc assertion ở test nghiệp vụ. Hãy đặt mỗi điều kiện ở lớp kiểm thử có thể chứng minh nó đáng tin cậy.

## 4. Ví dụ nhận diện hợp đồng quá chặt

Giả sử consumer cần biết mã SKU và kiểu dữ liệu tồn kho. Pact được viết như sau:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 có tồn kho")
        .uponReceiving("lấy tồn kho của SKU-123")
        .path("/api/stock/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .stringValue("name", "Bàn phím cơ")
            .integerValue("available", 12)
            .booleanValue("backorder", false)
            .stringValue("updatedAt", "2026-12-10T09:00:00Z"))
        .toPact();
}
~~~

Trong ví dụ này, các method **stringValue**, **integerValue** và **booleanValue** diễn đạt giá trị cụ thể. Nếu provider verification so khớp các trường ấy theo equality, các thay đổi sau sẽ làm test thất bại:

- **available** đổi từ 12 thành 7 vì khách hàng vừa mua hàng.
- **name** đổi thành "Bàn phím cơ TKL" vì catalog cập nhật tên.
- **updatedAt** đổi sang thời điểm cập nhật mới.
- **backorder** chuyển thành true khi chính sách cung ứng thay đổi.

Nếu consumer thực sự cần đúng giá trị của **sku** trong interaction này, equality cho **sku** là hợp lý. Cùng một matcher equality áp dụng cho mọi trường lại không hợp lý.

Một phiên bản cân bằng hơn:

~~~java
.body(new PactDslJsonBody()
    .stringValue("sku", "SKU-123")
    .stringType("name", "Bàn phím cơ")
    .integerType("available", 12)
    .booleanType("backorder", false)
    .stringMatcher(
        "updatedAt",
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        "2026-12-10T09:00:00Z"))
~~~

Ở đây:

- **sku** được cố định vì phải liên hệ với request cụ thể.
- **name** chỉ cần là string.
- **available** phải là integer nhưng giá trị có thể biến thiên.
- **backorder** phải là boolean; test nhánh true và false ở những tương tác/provider state phù hợp.
- **updatedAt** phải theo mẫu timestamp UTC đã chọn; giá trị ví dụ chỉ phục vụ mock.

Regex trên là minh họa cho timestamp UTC chính xác đến giây, không phải validator lịch đầy đủ. Nếu API cho phép offset +07:00, phần regex phải được mở rộng và kiểm tra bằng parser phù hợp. Không nên dùng regex hẹp hơn cam kết thực tế.

**Cách xác định có nên nới matcher:** hãy chứng minh rằng consumer không phụ thuộc vào giá trị cụ thể. Nếu code consumer so sánh **available == 12** để ra quyết định thì test equality có thể phản ánh một giả định thật, nhưng giả định đó có đáng tồn tại không? Thông thường consumer phải xử lý mọi số lượng hợp lệ. Khi đó cần sửa cách viết consumer và hợp đồng cùng lúc, thay vì chỉ nới matcher để làm CI xanh.

## 5. Ví dụ nhận diện hợp đồng quá lỏng

Xét một hợp đồng chỉ xác minh kiểu:

~~~java
.body(new PactDslJsonBody()
    .stringType("sku", "SKU-123")
    .stringType("name", "Bàn phím cơ")
    .numberType("available", 12)
    .stringType("backorder", "false")
    .stringType("updatedAt", "2026-12-10T09:00:00Z"))
~~~

Hợp đồng này có thể bỏ lọt các vấn đề:

- **sku** là string nhưng không khớp SKU được yêu cầu.
- **available** có thể là một số thập phân trong khi DTO Java dùng int.
- **backorder** được mô tả là string, trong khi API và DTO mong đợi boolean.
- **updatedAt** là string nhưng có thể không parse được.
- Hợp đồng chưa nói rõ trường nào bắt buộc, nullable hay có thể vắng mặt.

Nếu consumer deserialize trực tiếp thành:

~~~java
record StockResponse(
    String sku,
    String name,
    int available,
    boolean backorder,
    OffsetDateTime updatedAt
) {}
~~~

thì response sai kiểu hoặc sai định dạng có thể gây lỗi ở runtime. Một type matcher rộng không bảo vệ được hợp đồng của DTO này.

Sửa bằng cách thiết kế matcher theo đúng kiểu và định dạng, đồng thời thêm interaction thể hiện quan hệ request/response:

~~~java
.path("/api/stock/SKU-123")
.method("GET")
.willRespondWith()
.status(200)
.body(new PactDslJsonBody()
    .stringValue("sku", "SKU-123")
    .stringType("name", "Bàn phím cơ")
    .integerType("available", 12)
    .booleanType("backorder", false)
    .stringMatcher(
        "updatedAt",
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        "2026-12-10T09:00:00Z"))
~~~

Đừng dừng ở đây nếu consumer có các điều kiện ngữ nghĩa khác. Ví dụ, integer âm vẫn có thể thỏa matcher kiểu integer. Nếu checkout không chấp nhận số lượng âm, cần test điều kiện miền giá trị ở lớp phù hợp; matcher kiểu không thay thế validation.

## 6. Kiểu so khớp và giới hạn của từng kiểu

| Loại matcher | Bảo vệ điều gì? | Có thể bỏ lọt điều gì? | Khi dùng |
| --- | --- | --- | --- |
| Equality | Giá trị cụ thể bằng giá trị mong đợi. | Các giá trị hợp lệ khác có thể bị từ chối. | ID phải khớp request, mã trạng thái trong scenario cụ thể, hằng số giao thức. |
| Type | Kiểu dữ liệu tương thích với consumer. | Giá trị sai miền, sai format, sai quan hệ. | Tên, số lượng, boolean hoặc cấu trúc mà consumer đọc theo kiểu. |
| Regex/pattern | Chuỗi phù hợp mẫu. | Ngữ nghĩa sâu, ngày không tồn tại, ID không có thật. | Mã định danh, timestamp, mã tham chiếu có format ổn định. |
| Type + format | Vừa đúng kiểu vừa đúng biểu diễn. | Quy tắc nghiệp vụ chưa được diễn đạt. | Trường string chứa timestamp hoặc UUID. |
| Tập giá trị (enum) | Giá trị nằm trong tập consumer hiểu. | Provider có thể có trạng thái khác mà consumer chưa biết cách xử lý. | Trạng thái đóng hoặc nhánh nghiệp vụ đã thỏa thuận. |
| Matcher mảng | Cấu trúc/phần tử theo mẫu và số phần tử theo matcher. | Quan hệ giữa phần tử hoặc tổng hợp nghiệp vụ. | Danh sách warehouse, line item hoặc lỗi. |

Trong Pact, các DSL như **stringType**, **integerType**, **booleanType**, **stringMatcher** và các matcher cho object/array giúp diễn đạt các mức cam kết khác nhau. Trong Spring Cloud Contract, **bodyMatchers** với **byEquality()**, **byType()** hoặc **byRegex()** thể hiện ý tưởng tương tự. Chi tiết matcher và cú pháp cần theo phiên bản thư viện của dự án.

### Field thiếu, null và giá trị mặc định

Ba response sau không giống nhau:

~~~json
{ "name": "Bàn phím cơ" }
~~~

~~~json
{ "name": null }
~~~

~~~json
{ "name": "" }
~~~

Trường hợp thứ nhất là field vắng mặt; thứ hai có field nhưng null; thứ ba là string rỗng. Java DTO, Jackson config và logic consumer có thể xử lý chúng khác nhau. Nếu consumer cần **name** luôn là string không rỗng, chỉ dùng matcher kiểu string vẫn chưa đủ. Nếu consumer chấp nhận null hoặc vắng mặt, cần ghi rõ cách xử lý và tạo test cho đúng trạng thái đó.

Tương tự, mảng thiếu khác mảng rỗng. Nếu consumer giả định có ít nhất một warehouse, contract cần bảo vệ điều kiện đó hoặc một test nghiệp vụ cần xác minh. Chỉ kiểm tra kiểu array sẽ chưa đủ.

### Object và array mở rộng

Consumer thường có thể bỏ qua field mới trong object JSON, nên việc provider thêm field không nhất thiết phá vỡ tương thích. Nhưng điều này phụ thuộc cấu hình deserializer và cách consumer ánh xạ dữ liệu. Nếu ứng dụng bật chế độ từ chối unknown properties, field mới có thể gây lỗi dù matcher contract không quan tâm field ấy.

Với array, cần xác định consumer có phụ thuộc vào:

- kiểu của từng phần tử;
- số lượng tối thiểu hoặc tối đa;
- thứ tự phần tử;
- tính duy nhất của mã định danh;
- quan hệ giữa các phần tử.

Nếu consumer chỉ lặp qua danh sách, khóa cứng thứ tự thường quá chặt. Nếu consumer lấy phần tử đầu tiên làm warehouse ưu tiên, thứ tự có thể là một phần của hợp đồng. Hãy dựa trên code consumer và đặc tả API đã thống nhất.

## 7. Áp dụng nguyên tắc trong Spring Cloud Contract

Spring Cloud Contract (SCC) cho phép định nghĩa contract bằng DSL, sinh test phía provider và stub cho consumer. Một contract response có thể dùng ví dụ cố định nhưng áp matcher cho những field được phép biến thiên:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'get_stock_sku_123'
    request {
        method 'GET'
        url '/api/stock/SKU-123'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-123',
            name: 'Bàn phím cơ',
            available: 12,
            backorder: false,
            updatedAt: '2026-12-10T09:00:00Z'
        )
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.name', byType())
            jsonPath('$.available', byType())
            jsonPath('$.backorder', byType())
            jsonPath('$.updatedAt',
                byRegex('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'))
        }
    }
}
~~~

Đọc ví dụ theo hai phần:

- **body** chứa dữ liệu ví dụ được dùng khi sinh stub/test.
- **bodyMatchers** xác định mức so khớp cho từng JSON path khi kiểm tra response.

Nếu bỏ toàn bộ matcher và dùng equality cho mọi giá trị mẫu, contract có thể quá chặt. Nếu mọi path chỉ dùng **byType()**, contract có thể quá lỏng đối với SKU, timestamp và trạng thái. Cần kiểm tra hướng matching, quy tắc request/response và hành vi cụ thể của phiên bản SCC đang dùng.

Trong cả Pact và SCC, đừng sao chép matcher giữa hai DSL mà không kiểm tra ngữ nghĩa. Tên matcher có thể tương tự nhưng vị trí khai báo, cách xử lý mảng, field không có trong body hoặc giá trị mẫu có thể khác nhau.

## 8. Kiểm chứng hợp đồng bằng thay đổi có chủ đích

Một cách hữu ích để đánh giá độ chặt là lập bảng thay đổi và dự đoán kết quả trước khi chạy verification. Đây là cách kiểm tra xem matcher có phản ánh đúng phụ thuộc của consumer hay không.

Giả sử contract cân bằng ở phần 4:

| Thay đổi ở provider | Kết quả mong đợi | Giải thích |
| --- | --- | --- |
| **available**: 12 → 7 | Qua | Kiểu integer vẫn đúng; số tồn được phép thay đổi. |
| **available**: 12 → "12" | Trượt | Đổi kiểu JSON, có thể lỗi deserialize. |
| **sku**: "SKU-123" → "SKU-999" | Trượt | Response không còn tương ứng request. |
| **name**: "Bàn phím cơ" → "Bàn phím cơ TKL" | Qua | Consumer chỉ cần string. |
| **backorder**: false → true | Qua matcher kiểu | Nhưng cần test nhánh true để xác nhận consumer xử lý đúng. |
| **backorder**: false → "false" | Trượt | String không phải boolean. |
| **updatedAt**: timestamp UTC hợp lệ khác | Qua | Thời gian thay đổi theo dữ liệu. |
| **updatedAt**: "yesterday" | Trượt | Không khớp định dạng. |
| **updatedAt**: "2026-99-99T09:00:00Z" | Có thể qua regex mẫu | Regex kiểm tra hình dạng, không xác minh ngày lịch. |
| Thêm **category** | Thường qua | Nếu consumer bỏ qua field mới và công cụ không yêu cầu exact object. |
| Bỏ **backorder** | Trượt nếu field bắt buộc | Consumer cần field để chọn nhánh xử lý. |

### Quy trình kiểm chứng

1. Chọn một tương tác thực tế và ghi rõ provider state.
2. Liệt kê một thay đổi hợp lệ mà consumer phải chấp nhận và một thay đổi phá vỡ mà consumer phải từ chối.
3. Chạy consumer test với Pact mock server hoặc SCC stub để xác nhận client dùng được dữ liệu hợp đồng.
4. Chạy provider verification với provider state tương ứng để kiểm tra response thực tế.
5. Đối chiếu kết quả với dự đoán. Nếu thay đổi hợp lệ bị từ chối, xem matcher có quá chặt. Nếu thay đổi phá vỡ được chấp nhận, xem matcher có quá lỏng.
6. Chỉ điều chỉnh matcher sau khi xác nhận phụ thuộc của consumer; sau đó chạy lại các tương tác liên quan.

Đây là một bài tập kiểm tra thiết kế hợp đồng, không phải lý do để cố tình sửa response production. Thực hiện trên fixture, stub hoặc môi trường test được cô lập.

## 9. Provider state và dữ liệu kiểm thử có thể làm sai lệch đánh giá

Provider state chuẩn bị dữ liệu để một interaction có thể được xác minh độc lập. Nếu state không rõ ràng, test có thể thất bại do thiếu dữ liệu hoặc do trạng thái còn sót từ test trước. Người phát triển đôi khi nới matcher để vượt qua lỗi fixture, vô tình làm hợp đồng yếu đi.

Ví dụ state "SKU-123 có tồn kho" nên thiết lập một bản ghi xác định cho SKU-123, với số lượng và cờ backorder rõ ràng. Mỗi lần verification cần có dữ liệu đầu vào tái lập được. Tránh phụ thuộc vào database dùng chung hoặc thứ tự thực thi test.

Trong ứng dụng Spring, có thể dùng database riêng cho test, transaction có rollback, fixture reset hoặc container database dùng riêng. Chọn cách phù hợp với kiến trúc và vòng đời test. Không để test xóa dữ liệu dùng chung.

Phân biệt ba loại lỗi:

- **Lỗi thiết lập state:** endpoint trả 404 vì fixture không tạo SKU. Kiểm tra state handler và dữ liệu.
- **Lỗi hợp đồng:** provider trả string thay vì integer hoặc trả SKU khác. Sửa provider hoặc thống nhất lại contract theo nhu cầu consumer.
- **Lỗi môi trường:** provider không khởi động, cổng sai, dependency không sẵn sàng. Sửa cấu hình chạy test.

Không nới matcher để che một lỗi môi trường hoặc provider state. Cũng không giữ equality cho mọi giá trị chỉ để test fixture luôn xanh.

## 10. Kết nối đánh giá hợp đồng với CI/CD và Pact Broker

Một hợp đồng được thiết kế tốt cần được kiểm tra theo đúng phiên bản consumer và provider. Quy trình với Pact Broker thường gồm:

1. Consumer CI chạy Pact test, tạo pact artifact và publish cùng version/commit của consumer.
2. Provider CI lấy các pact phù hợp từ Broker, thiết lập provider state và chạy provider verification.
3. Provider publish kết quả verification gắn với version provider đã kiểm thử.
4. Trước triển khai, dùng **can-i-deploy** để kiểm tra các phiên bản liên quan đã có kết quả tương thích với môi trường đích hay chưa.

Ví dụ luồng:

~~~text
checkout-service vA
    | consumer test + publish pact
    v
Pact Broker <---- provider verification ---- inventory-service vB
    |
    | can-i-deploy checkout-service vA / inventory-service vB
    v
Deployment gate
~~~

Pact Broker giúp theo dõi pacticipant, phiên bản và kết quả verification. Nó không tự làm một contract quá chặt trở nên đúng, cũng không tự phát hiện một matcher quá lỏng nếu verification đã xanh. Chất lượng matcher vẫn phải được thiết kế và rà soát từ góc nhìn consumer.

Khi consumer hoặc provider thay đổi:

- Nếu đổi tên field hoặc kiểu dữ liệu, xác định consumer nào đang phụ thuộc vào field đó và verification nào cần chạy.
- Nếu thêm field tùy chọn, kiểm tra cấu hình deserialize và hành vi unknown properties của consumer.
- Nếu thay đổi enum/status, xác định consumer xử lý giá trị mới hoặc từ chối rõ ràng.
- Nếu đổi format timestamp hoặc ID, kiểm tra parser và matcher cùng thay đổi.
- Nếu cần nới matcher, yêu cầu có lý do và một test thể hiện thay đổi hợp lệ mà consumer phải chấp nhận.

Với Spring Cloud Contract, dùng contract/stub artifact có version, test provider được sinh từ contract và test consumer với đúng stub version. Dù cách quản lý khác Pact Broker, nguyên tắc vẫn là kiểm tra tương thích giữa phiên bản sẽ triển khai, không chỉ kiểm tra một bản stub bất kỳ.

Không đưa token, dữ liệu cá nhân hoặc dữ liệu khách hàng thật vào pact/stub artifact. Dùng dữ liệu giả, ID dành riêng cho test và state cô lập.

## 11. Checklist đánh giá một hợp đồng

Trước khi chấp nhận một contract mới hoặc thay đổi matcher, tự trả lời:

**Về phía consumer**

- Consumer có thực sự đọc hoặc phụ thuộc vào field này không?
- Có so sánh giá trị chính xác, parse định dạng, hoặc phân nhánh theo tập giá trị không?
- Consumer có xử lý field thiếu, null, giá trị lạ và mảng rỗng không?
- DTO, serializer/deserializer và logic ứng dụng có cùng kỳ vọng với matcher không?

**Về phía matcher**

- Equality chỉ áp dụng cho dữ liệu phải cố định trong interaction này?
- Type matcher có đủ cụ thể (integer/boolean/object/array) theo kiểu consumer cần?
- Regex có phản ánh định dạng thực tế và không quá hẹp hoặc quá rộng?
- Các field bắt buộc và quan hệ request/response đã được bảo vệ?
- Matcher mảng có kiểm tra cấu trúc phần tử và thứ tự đúng theo nhu cầu?

**Về kiểm thử và phát hành**

- Consumer test có chạy client thật qua mock/stub không?
- Provider verification có chạy với state tái lập được không?
- Có test các nhánh nghiệp vụ quan trọng không?
- Kết quả kiểm thử gắn với version/commit và được dùng ở deployment gate không?
- Thay đổi matcher có giải thích rõ vì sao tăng hoặc giảm mức cam kết không?

Nếu câu trả lời cho một điều kiện consumer phụ thuộc là "chưa kiểm tra", hợp đồng có thể quá lỏng. Nếu hợp đồng kiểm tra chi tiết mà consumer không quan tâm, hãy xem đó có phải ràng buộc quá chặt.

## 12. Bài tập áp dụng

Giả sử **payment-service** trả:

~~~json
{
  "paymentId": "71d05e6b-2dd5-42d5-a7e5-e0c479607df3",
  "orderId": "ORD-508",
  "status": "PAID",
  "amount": 259000,
  "currency": "VND",
  "processedAt": "2026-12-10T10:15:30Z"
}
~~~

Consumer **order-service**:

- so sánh **orderId** với đơn hàng đã gửi;
- chỉ xử lý hai trạng thái **PAID** và **DECLINED**;
- dùng **amount** để hiển thị và đối chiếu tổng tiền;
- chỉ hỗ trợ **VND**;
- parse **processedAt** thành OffsetDateTime;
- không dùng **paymentId** ngoài việc ghi log.

Một thiết kế hợp lý có thể là:

| Field | Đề xuất | Lý do |
| --- | --- | --- |
| paymentId | UUID format/type | Consumer không phụ thuộc giá trị cụ thể nhưng cần định dạng ID nếu ghi log/trace. |
| orderId | Equality theo request | Không được gắn thanh toán sang đơn hàng khác. |
| status | Tập giá trị PAID/DECLINED; có interaction cho từng nhánh | Consumer chỉ hiểu hai trạng thái. |
| amount | Kiểu số phù hợp và kiểm tra miền giá trị cần thiết | Không khóa vào 259000 nếu số tiền phụ thuộc đơn hàng; không dùng floating point cho tiền. |
| currency | Equality VND trong contract này | Consumer chỉ hỗ trợ VND. |
| processedAt | Timestamp có timezone theo format đã thống nhất | Giá trị thời gian thay đổi nhưng phải parse được. |

Đánh giá các thay đổi:

1. **paymentId** đổi sang UUID khác: nên qua.
2. **orderId** đổi sang ORD-999: phải trượt với request ORD-508.
3. **status** đổi sang REFUNDED: phải được phát hiện nếu consumer chưa hỗ trợ.
4. **amount** đổi thành chuỗi "259000": phải trượt nếu contract yêu cầu JSON number.
5. **processedAt** đổi thành "10/12/2026": phải trượt vì consumer không parse được.
6. Provider thêm **processorReference**: có thể qua nếu consumer bỏ qua field mới và cấu hình deserialize cho phép.

Giải thích vì sao từng thay đổi phải qua hoặc trượt. Nếu một thay đổi hợp lệ bị trượt, xác định matcher nào đang đóng cứng dữ liệu biến thiên. Nếu một thay đổi phá vỡ được chấp nhận, bổ sung điều kiện đúng nơi và tạo interaction thể hiện hành vi consumer cần.

## 13. Kết luận

Nhận diện hợp đồng quá chặt hoặc quá lỏng bắt đầu từ việc hiểu consumer thực sự phụ thuộc vào điều gì. Hợp đồng quá chặt biến dữ liệu ví dụ thành hằng số, khiến provider khó thay đổi an toàn. Hợp đồng quá lỏng chỉ kiểm tra bề mặt, để lỗi kiểu, định dạng, giá trị và quan hệ dữ liệu lọt qua.

Trong Pact và Spring Cloud Contract, hãy chọn equality cho cam kết giá trị thật sự cố định, type cho cấu trúc được phép biến thiên, format hoặc tập giá trị cho dữ liệu cần tuân theo quy tắc biểu diễn. Kết hợp consumer test, provider verification, provider state cô lập và kiểm tra version trước triển khai để hợp đồng bảo vệ đúng ranh giới tích hợp giữa các dịch vụ Java/Spring.
