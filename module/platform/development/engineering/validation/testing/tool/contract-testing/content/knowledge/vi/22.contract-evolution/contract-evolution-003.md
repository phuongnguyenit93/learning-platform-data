# Xóa, đổi tên hoặc đổi kiểu một trường

## 1. Mục tiêu và bối cảnh

Một API hoặc event có thể hoạt động ổn định trong nhiều tháng rồi cần thay đổi: bỏ một field không còn dùng, đổi tên field cho rõ nghĩa hoặc đổi kiểu dữ liệu để biểu diễn chính xác hơn. Những thay đổi này thường nhỏ trong mã nguồn nhưng có thể phá vỡ tích hợp giữa các dịch vụ triển khai độc lập. Consumer cũ có thể vẫn đang chạy trong production, đối tác có thể chưa nâng cấp, và nhiều phiên bản message có thể cùng tồn tại trong một hàng đợi.

Trong **contract testing**, câu hỏi không chỉ là code mới có compile hay JSON có hợp lệ hay không. Cần xác định:

- Consumer nào đang đọc hoặc gửi field đó?
- Field nằm trong request, response hay message event?
- Consumer có phụ thuộc tên, kiểu, giá trị hoặc tính bắt buộc của field không?
- Provider có thể hỗ trợ đồng thời cách cũ và cách mới trong giai đoạn chuyển tiếp không?
- Những pact versions nào phải được xác minh trước khi bỏ contract cũ?

Bài thuộc chương **Tiến hóa hợp đồng** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification và sinh stub; đồng thời quản lý dữ liệu, phiên bản hợp đồng, breaking changes và CI/CD. Bài này tập trung vào ba thao tác có rủi ro cao: **xóa field, đổi tên field và đổi kiểu field**.

Sau bài học, bạn có thể:

1. Phân tích tác động của một thay đổi field theo chiều request, response và message.
2. Phân biệt thay đổi tương thích với breaking change dựa trên nhu cầu consumer.
3. Dùng Pact để mô tả field, kiểu dữ liệu, giá trị và matcher mà consumer phụ thuộc.
4. Thiết kế quy trình expand-migrate-contract để chuyển đổi field an toàn.
5. Xử lý đổi tên field bằng alias, dual-read/dual-write và quy tắc ưu tiên.
6. Xử lý đổi kiểu bằng field mới, adapter hoặc phiên bản schema/API mới.
7. Dùng provider verification, consumer version selectors và Pact Broker để kiểm tra các consumer versions còn được hỗ trợ.
8. Biết khi nào cần thay đổi contract trong Spring Cloud Contract và cập nhật stub/generated tests.

## 2. Một field có thể là một phần của nhiều hợp đồng khác nhau

Ví dụ inventory-service trả tồn kho:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

Response hiện tại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

Checkout-service chỉ cần sku và available; warehouse-ui vẫn hiển thị legacyStockLabel. Đội inventory muốn bỏ field cũ và đổi available từ integer sang string để thống nhất với một hệ thống legacy.

Một thay đổi có thể ảnh hưởng theo các cách khác nhau:

| Thay đổi | Consumer có thể gặp rủi ro |
| --- | --- |
| Xóa legacyStockLabel | Warehouse UI lỗi nếu field được coi là bắt buộc hoặc được dùng để hiển thị. |
| Đổi available thành quantityAvailable | Consumer cũ không tìm thấy JSON path available. |
| Đổi available từ integer sang string | DTO Java có thể không deserialize hoặc logic số học thay đổi. |
| Đổi field optional thành luôn null | Consumer phân biệt null với field vắng mặt có thể đổi hành vi. |
| Đổi field nullable thành không bao giờ null | Có thể an toàn với một số consumer nhưng không tự động an toàn với tất cả. |

**Một thay đổi field chỉ có thể được đánh giá khi biết contract và behavior consumer.** Không thể kết luận “thêm field luôn an toàn” hoặc “đổi tên chỉ là refactor” cho mọi hệ thống.

## 3. Phân tích theo chiều request và response

Trước khi sửa field, phải xác định ai là bên phát và ai là bên tiêu thụ dữ liệu.

### Provider response

~~~text
Consumer -- request --> Provider
Consumer <-- response -- Provider
~~~

Provider tạo response. Nếu provider xóa hoặc đổi tên field mà consumer đang đọc, consumer có thể lỗi. Đây là tình huống điển hình khi nâng cấp DTO response.

### Consumer request

Consumer tạo request body. Nếu consumer đổi tên hoặc bỏ field mà provider đang cần, provider có thể không xử lý được request. Ngược lại, nếu consumer thêm một field mới mà provider cũ không biết, khả năng tương thích phụ thuộc cách provider xử lý field lạ và schema validation.

### Asynchronous message

Với event OrderPlaced:

~~~text
order-service (producer/provider)
       |
       v
OrderPlaced message
       |
       v
fulfillment-service (consumer)
~~~

Producer xóa hoặc đổi kiểu field có thể phá subscriber cũ. Nếu có nhiều subscriber, mỗi subscriber có thể phụ thuộc field khác nhau.

| Vị trí field | Bên cần kiểm tra | Câu hỏi |
| --- | --- | --- |
| HTTP response | Consumer/provider pair | Consumer có đọc field hoặc giả định kiểu cụ thể không? |
| HTTP request | Consumer/provider pair | Provider có yêu cầu field đó hoặc deserialize theo kiểu cũ không? |
| Event payload | Message provider/consumer | Subscriber nào còn cần field và schema version nào? |
| Message metadata | Producer/consumer adapter | Consumer có dùng header/content type/discriminator không? |

Pact phản ánh những interaction được consumer khai báo. Provider verification chạy trên code provider thật để kiểm tra các interaction đó. Vì vậy, cần publish pact từ các consumer versions liên quan, không chỉ kiểm tra một consumer mới nhất.

## 4. Quy tắc đánh giá thay đổi field

Một thay đổi cần được xem xét qua ít nhất sáu chiều:

1. **Tên:** JSON path hoặc tên thuộc tính có thay đổi không?
2. **Kiểu:** string, integer, decimal, boolean, object, array có đổi không?
3. **Tính hiện diện:** field bắt buộc, optional, nullable hay có default?
4. **Ngữ nghĩa:** giá trị có cùng đơn vị, định nghĩa và ý nghĩa nghiệp vụ không?
5. **Phạm vi consumer:** những phiên bản nào còn sử dụng field?
6. **Migration:** có giai đoạn hai cách biểu diễn cùng tồn tại được không?

Ví dụ, đổi integer VND thành string VND có thể vẫn giữ cùng con số nhưng thay JSON type:

~~~json
{"available": 7}
~~~

~~~json
{"available": "7"}
~~~

JSON parser có thể từ chối hoặc ép kiểu tùy cấu hình. Ngay cả khi parser chấp nhận, phép so sánh, tính toán và validation trong ứng dụng vẫn có thể khác. **Kiểu dữ liệu là một phần của contract**, không phải chi tiết nội bộ.

## 5. Thay đổi tương thích và breaking change

| Thay đổi | Thường tương thích? | Điều kiện |
| --- | --- | --- |
| Thêm field response tùy chọn | Thường có | Consumer bỏ qua field không biết; decoder không strict unknown fields. |
| Thêm field request tùy chọn | Phụ thuộc | Provider chấp nhận field và không yêu cầu mọi client gửi nó. |
| Xóa field response | Thường breaking | Consumer cũ có thể còn đọc field. |
| Xóa field request | Phụ thuộc | Provider có thể còn yêu cầu field hoặc validation từ chối thiếu field. |
| Đổi tên field response | Thường breaking | Consumer vẫn đọc tên cũ. |
| Đổi tên field request | Thường breaking | Provider vẫn chờ tên cũ hoặc consumer cũ gửi tên cũ. |
| Đổi string thành integer | Thường breaking | JSON type và deserialization thay đổi. |
| Đổi integer thành decimal/object | Thường breaking | Schema và ngữ nghĩa dữ liệu thay đổi. |
| Field bắt buộc thành optional | Có thể tương thích ở provider, nhưng cần kiểm tra consumer | Consumer có thể không xử lý trường hợp vắng mặt. |
| Field optional thành bắt buộc | Thường breaking | Request cũ có thể không gửi field. |
| Đổi null thành vắng mặt | Phụ thuộc | Consumer có thể phân biệt hai trạng thái. |

Các từ “thường” và “có thể” là có chủ đích. Tính tương thích phụ thuộc serializer, deserializer, validation, matching rules và các consumer versions thật. Hãy dùng pact để kiểm tra những giả định này thay vì dựa vào trực giác.

## 6. Xóa field khỏi response: vì sao dễ phá consumer?

Response cũ:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

Response mới:

~~~json
{
  "sku": "SKU-123",
  "available": 7
}
~~~

Checkout-service có thể chỉ đọc available và không bị ảnh hưởng. Warehouse-ui có thể đang đọc legacyStockLabel để hiển thị. Nếu provider chỉ verify pact của checkout, build có thể xanh dù warehouse-ui sẽ lỗi.

### Những kiểu consumer có thể bị ảnh hưởng

- DTO có field bắt buộc hoặc validation yêu cầu field.
- Mã Java gọi phương thức lấy legacyStockLabel rồi dùng giá trị.
- UI render field mà không có fallback.
- Mapper chuyển response sang domain object và yêu cầu giá trị không null.
- Consumer có logic so sánh giá trị cũ để chọn nhánh nghiệp vụ.

### Không phải field nào cũng bắt buộc trong Pact

Nếu consumer không sử dụng field, không cần đưa nó vào pact chỉ để sao chép toàn bộ response mẫu. Pact là hợp đồng về **những gì consumer cần**, không phải snapshot toàn bộ DTO provider.

Ngược lại, nếu consumer cần field, interaction phải mô tả nó bằng matcher thích hợp. Khi provider bỏ field, provider verification của pact consumer đó sẽ phát hiện thiếu field.

## 7. Xóa field khỏi request: phân tích chiều ngược lại

Giả sử consumer gửi:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{
  "sku": "SKU-123",
  "quantity": 2,
  "requestedBy": "checkout-service"
}
~~~

Provider muốn bỏ requestedBy vì không còn dùng. Nếu provider ngừng yêu cầu field này và vẫn chấp nhận request cũ, consumer cũ gửi thêm requestedBy thường không bị ảnh hưởng. Tuy nhiên, nếu consumer mới xóa field nhưng provider cũ vẫn validate nó là bắt buộc, request mới có thể bị 400.

Phải tách hai thay đổi:

- **Provider ngừng phụ thuộc field request:** thường có thể thực hiện theo hướng backward-compatible với consumer cũ, miễn provider vẫn chấp nhận field dư.
- **Consumer ngừng gửi field request:** chỉ an toàn khi provider đã chấp nhận field vắng mặt hoặc có default/logic thay thế.

Đối với request, việc provider bỏ qua field không đồng nghĩa consumer có thể tự ý đổi tên field mà không có giai đoạn chuyển tiếp.

## 8. Đổi tên field: migration hai tên

Đổi tên field thường có thể được triển khai theo chiến lược **expand-migrate-contract**:

1. **Expand:** provider bắt đầu hỗ trợ tên mới, vẫn giữ tên cũ.
2. **Migrate:** consumer chuyển dần sang tên mới, publish pact mới.
3. **Verify:** provider xác minh pact của cả consumer cũ và mới.
4. **Observe:** theo dõi versions còn deployed/released và các consumer còn gửi/đọc tên cũ.
5. **Contract:** bỏ tên cũ sau khi hết consumer còn phụ thuộc và support policy cho phép.

Ví dụ đổi response field available thành availableQuantity.

### Giai đoạn 1: provider trả cả hai tên

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "availableQuantity": 7
}
~~~

Consumer cũ tiếp tục đọc available; consumer mới có thể đọc availableQuantity. Provider phải giữ hai giá trị đồng nghĩa và không để chúng lệch nhau.

### Giai đoạn 2: consumer migrate

Consumer mới:

~~~java
int quantity = response.availableQuantity();
~~~

Consumer cũ vẫn đọc:

~~~java
int quantity = response.available();
~~~

Provider CI phải verify pact của cả hai phiên bản consumer còn được hỗ trợ. Consumer mới publish pact thể hiện field mới; pact cũ vẫn bảo vệ field cũ.

### Giai đoạn 3: bỏ field cũ

Chỉ sau khi consumer cũ đã ngừng hoạt động/hết support hoặc đã migrate:

~~~json
{
  "sku": "SKU-123",
  "availableQuantity": 7
}
~~~

Nếu consumer cũ vẫn còn trong support window, việc bỏ available là breaking change. Không được suy từ việc main branch đã chuyển sang tên mới rằng mọi bản đã release cũng đã chuyển.

## 9. Dual-read và dual-write: tránh hai nguồn dữ liệu mâu thuẫn

Trong giai đoạn chuyển tiếp, đôi khi provider hoặc consumer phải hiểu cả tên cũ lẫn tên mới. Có hai hướng:

### Dual-read ở consumer

Consumer ưu tiên field mới, fallback field cũ:

~~~java
Integer available = response.availableQuantity();
if (available == null) {
    available = response.available();
}
if (available == null) {
    throw new IllegalStateException("Missing stock quantity");
}
~~~

Đoạn mã chỉ minh họa quy tắc fallback. DTO thực tế phải cho phép deserialize cả hai field; cần xác định rõ nếu cả hai cùng xuất hiện nhưng giá trị khác nhau thì xử lý thế nào.

### Dual-write ở provider

Provider tạo một giá trị domain duy nhất rồi serialize vào cả hai tên:

~~~java
int quantity = stock.availableQuantity();
return new StockResponse(
    stock.sku(),
    quantity,
    quantity
);
~~~

Không nên duy trì hai biến độc lập rồi cập nhật riêng, vì có thể tạo response mâu thuẫn:

~~~json
{
  "available": 7,
  "availableQuantity": 5
}
~~~

Nếu cả hai tên cùng xuất hiện, quy tắc precedence phải được ghi rõ. Tốt nhất là **một nguồn domain value duy nhất**, nhiều tên chỉ là biểu diễn tương thích tạm thời.

## 10. Đổi kiểu field: không tái sử dụng cùng tên nếu ngữ nghĩa đổi

Ví dụ:

~~~json
{"totalAmount": 125000}
~~~

đổi thành:

~~~json
{"totalAmount": "125000"}
~~~

Hoặc đổi thành:

~~~json
{
  "totalAmount": {
    "value": 125000,
    "currency": "VND"
  }
}
~~~

Đây là breaking change tiềm tàng vì:

- Jackson có thể không deserialize được vào kiểu Java cũ.
- Consumer có thể dùng toán tử số học trên integer/long.
- Validation có thể yêu cầu number.
- String có thể cho phép định dạng không hợp lệ như 12O hoặc dấu phẩy.
- Object mới thay đổi cấu trúc và ngữ nghĩa đơn vị.

**Không nên đổi type tại cùng JSON path rồi kỳ vọng mọi consumer tự thích nghi.** Khi kiểu hoặc ý nghĩa thay đổi, cân nhắc field mới hoặc schema/API version mới.

### Phương án an toàn: field mới có kiểu mới

~~~json
{
  "totalAmount": 125000,
  "amount": {
    "value": 125000,
    "currency": "VND"
  }
}
~~~

Consumer mới dùng amount object; consumer cũ tiếp tục dùng totalAmount. Provider giữ cả hai trong thời gian chuyển đổi, bảo đảm cùng biểu diễn một giá trị domain.

### Khi nào cần version mới?

Nếu hai kiểu có ngữ nghĩa không thể cùng tồn tại an toàn, ví dụ:

- đơn vị thay đổi từ VND sang minor units,
- timestamp đổi từ local time sang UTC instant,
- số nguyên đổi sang decimal có scale,
- một string status đổi thành object chứa code và reason,
- enum được thay bằng cấu trúc có semantics mới,

thì field mới hoặc version API/event mới thường rõ ràng hơn việc tái sử dụng cùng tên với type mới.

## 11. Null, missing, empty và default là các trạng thái khác nhau

Đổi field cũng có thể là đổi cách biểu diễn giá trị vắng mặt:

~~~json
{"discountCode": null}
~~~

~~~json
{}
~~~

~~~json
{"discountCode": ""}
~~~

~~~json
{"discountCode": "NONE"}
~~~

Bốn trường hợp không mặc định tương đương:

| Biểu diễn | Ý nghĩa có thể có |
| --- | --- |
| null | Field tồn tại nhưng không có giá trị. |
| Không có field | Producer không cung cấp thuộc tính. |
| Chuỗi rỗng | Có chuỗi nhưng nội dung rỗng. |
| Giá trị sentinel | Một mã đặc biệt do contract quy định. |

Consumer Java có thể xử lý khác nhau giữa String, Optional, primitive, wrapper type, Jackson inclusion và deserialization settings. Không thay null bằng missing hoặc 0 mà không kiểm tra behavior.

Trong Pact, cần mô tả đúng trạng thái consumer phụ thuộc. Nếu consumer chấp nhận cả field vắng mặt và null, test cần thể hiện điều đó; nếu consumer bắt buộc field có chuỗi không rỗng, matcher phải bảo vệ yêu cầu này.

## 12. Mảng và object lồng nhau cũng có field contract

Field có thể nằm trong object lồng:

~~~json
{
  "stock": {
    "quantity": 7,
    "unit": "piece"
  }
}
~~~

Đổi stock.quantity thành stock.availableQuantity vẫn là rename, dù top-level response không đổi. Xóa stock.unit hoặc đổi stock từ object sang array cũng là thay đổi schema.

Với mảng:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

Nếu consumer cần items[].quantity, đổi tên thành count có thể phá vỡ mapping của mọi phần tử. Pact matchers nên phản ánh phần tử và field consumer thực sự sử dụng; tránh khóa cứng cả danh sách dữ liệu nếu số phần tử hoặc thứ tự không phải cam kết.

## 13. Pact consumer test bảo vệ field như thế nào?

Consumer khai báo interaction cho response cần:

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "warehouse-ui", provider = "inventory-service")
RequestResponsePact stockResponsePact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 tồn tại trong kho")
        .uponReceiving("Lấy thông tin tồn kho để hiển thị")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .stringType("legacyStockLabel", "In stock"))
        .toPact();
}
~~~

Pact DSL trên minh họa consumer cần field legacyStockLabel kiểu string. Giá trị ví dụ là In stock; matcher type cho phép provider trả nội dung string khác nếu consumer không phụ thuộc câu chữ cụ thể.

**Không đưa field vào pact nếu consumer không sử dụng và không phụ thuộc.** Nếu checkout-service chỉ cần available, pact của checkout có thể chỉ mô tả sku và available. Warehouse-ui mới là consumer cần field legacyStockLabel. Nhờ đó, provider verification cho warehouse-ui mới phát hiện việc xóa field.

### Consumer test phải dùng mapper thật

Nếu consumer có DTO và Jackson mapper strict, hãy để message/response mẫu đi qua đúng decoder hoặc adapter đang dùng. Chỉ assert JSON body theo matcher không đảm bảo mọi cài đặt deserialization của ứng dụng được bảo vệ.

Ví dụ DTO:

~~~java
public record StockView(
    String sku,
    int available,
    String legacyStockLabel
) {}
~~~

Nếu provider bỏ legacyStockLabel và consumer mapper yêu cầu field không null, test consumer/provider interaction có thể phát hiện thiếu field qua matcher hoặc qua behavior assertion tùy cách test. Hãy xác định rõ test nào đang bảo vệ **schema field** và test nào bảo vệ **logic ứng dụng**.

## 14. Provider verification phát hiện field bị xóa/đổi tên

Khi Pact Broker cung cấp pact của warehouse-ui, provider verification chạy request trên inventory-service thật:

~~~text
Pact:
  GET /api/stocks/SKU-123
  expected response includes:
    sku
    available (integer)
    legacyStockLabel (string)

Provider 7.2:
  response includes:
    sku
    available (integer)

Verification:
  FAIL - missing $.legacyStockLabel
~~~

Nếu provider đổi tên legacyStockLabel thành stockLabel mà không trả alias cũ, pact cũ sẽ fail vì JSON path cũ không còn. Đây là tín hiệu hữu ích trước deploy.

### Điều kiện để phát hiện

- Consumer đã chạy Pact test và publish pact đúng version.
- Pact chứa field consumer thật sự cần.
- Provider CI chọn pact của consumer version còn được hỗ trợ.
- Provider verification chạy trên implementation/serializer thật.
- Kết quả được publish gắn đúng provider version.

Nếu thiếu bất kỳ điều kiện nào, CI có thể không phát hiện thay đổi dù Pact được cài trong dự án.

## 15. Matching rules và field optional

Pact matching rules cho phép phân biệt giá trị ví dụ với yêu cầu thật. Ví dụ:

~~~java
.body(new PactDslJsonBody()
    .stringValue("status", "AVAILABLE")
    .integerType("available", 7)
    .stringType("sku", "SKU-123"))
~~~

- **stringValue:** kiểm tra giá trị cụ thể, thích hợp với discriminator/status mà consumer cần.
- **integerType:** kiểm tra kiểu integer, cho phép giá trị thực biến thiên.
- **stringType:** kiểm tra kiểu string, không khóa câu chữ ví dụ.

Khi field optional, không nên giả định việc dùng một matcher trong body có nghĩa field có thể biến mất. Nếu consumer thực sự chấp nhận field vắng mặt, contract và consumer test cần mô tả nhánh đó theo khả năng Pact DSL/specification đang dùng.

### Object có field bổ sung

Trong nhiều trường hợp Pact matching cho JSON object kiểm tra những keys được kỳ vọng và cho phép provider thêm keys khác. Điều này hỗ trợ mở rộng response theo hướng additive. Nhưng nếu consumer dùng strict deserializer hoặc JSON schema validation từ chối unknown properties, consumer có thể vẫn lỗi khi provider thêm field.

**Pact provider verification không tự chạy tất cả consumer deserializers.** Consumer test phải xác minh mapper/decoder thực tế để kiểm tra khả năng chịu field mới.

## 16. Quy trình expand-migrate-contract đầy đủ

~~~mermaid
flowchart TD
    A["Contract cũ: field legacy"] --> B["Expand: provider hỗ trợ cả cũ và mới"]
    B --> C["Consumer mới chuyển sang field mới"]
    C --> D["Consumer publish pact mới"]
    D --> E["Provider verify pact cũ và mới"]
    E --> F["Theo dõi versions còn deployed/released"]
    F --> G{"Còn consumer được hỗ trợ dùng field cũ?"}
    G -->|Có| F
    G -->|Không| H["Thông báo deprecation và hết support"]
    H --> I["Contract: bỏ field cũ"]
    I --> J["Verify toàn bộ consumer versions liên quan"]
~~~

### Giai đoạn 1 — Expand

Provider thêm field mới hoặc alias mới, vẫn giữ field cũ. Consumer cũ tiếp tục hoạt động. Không đổi type của field cũ tại cùng path.

### Giai đoạn 2 — Migrate

Consumer mới chuyển sang field mới, cập nhật DTO, validation và business logic. Consumer test publish pact mới thể hiện field mới.

### Giai đoạn 3 — Verify và observe

Provider CI verify pact của các consumer versions đang deployed/released, main branch và các branch cần thiết. Team theo dõi migration thực tế, không chỉ nhìn một lần consumer build xanh.

### Giai đoạn 4 — Deprecate

Thông báo field cũ sẽ bị bỏ, đưa ra thời hạn và cách nâng cấp. Nếu có đối tác, cần thống nhất lịch và support window.

### Giai đoạn 5 — Contract

Chỉ bỏ field cũ khi các consumer cần nó đã migrate hoặc hết nghĩa vụ hỗ trợ. Sau thay đổi, chạy provider verification với tập pact cần hỗ trợ và can-i-deploy cho environment đích.

## 17. Cấu trúc Java/Spring hỗ trợ field migration

DTO trong giai đoạn chuyển tiếp có thể giữ cả hai field:

~~~java
public record StockResponse(
    String sku,
    Integer available,
    Integer availableQuantity
) {}
~~~

Service mapping dùng một domain value:

~~~java
int quantity = stock.getAvailableQuantity();

return new StockResponse(
    stock.getSku(),
    quantity,
    quantity
);
~~~

Không để controller và serializer tự tính hai giá trị riêng. Một domain value duy nhất làm nguồn cho cả tên cũ và mới giúp tránh drift.

Với request, có thể dùng DTO tiếp nhận hai field và chuẩn hóa ở boundary:

~~~java
public record ReserveRequest(
    String sku,
    Integer quantity,
    Integer requestedQuantity
) {
    public int normalizedQuantity() {
        if (quantity != null && requestedQuantity != null
                && !quantity.equals(requestedQuantity)) {
            throw new IllegalArgumentException(
                "Conflicting quantity fields");
        }
        Integer value = requestedQuantity != null
            ? requestedQuantity : quantity;
        if (value == null || value <= 0) {
            throw new IllegalArgumentException(
                "A positive quantity is required");
        }
        return value;
    }
}
~~~

Đây là ví dụ về quy tắc chuẩn hóa; có thể cần custom Jackson deserializer hoặc validation riêng tùy API. **Nếu cả field cũ và mới cùng được gửi nhưng khác giá trị, phải có quy tắc rõ ràng**: reject, ưu tiên field mới hoặc một chính sách tương thích khác. Im lặng chọn một giá trị có thể che lỗi client.

## 18. Đổi kiểu dữ liệu: chiến lược theo mức độ thay đổi

### Chỉ thay cách serialize, giữ cùng ngữ nghĩa

Ví dụ integer available đổi sang decimal 7.0. Dù hai giá trị có thể biểu diễn cùng số lượng, kiểu JSON và semantics scale khác. Nếu consumer dùng integer, đây vẫn có thể là breaking change. Có thể giữ integer cũ và thêm field mới hoặc version schema.

### Thay đổi đơn vị

Ví dụ duration từ giây sang milliseconds:

~~~json
{"duration": 30}
~~~

~~~json
{"duration": 30000}
~~~

Kiểu vẫn là integer nhưng ngữ nghĩa thay đổi 1000 lần. Matcher type sẽ không phát hiện được. Cần tên field thể hiện đơn vị (durationSeconds, durationMillis) hoặc schema version và migration rõ.

### Thay string date thành epoch number

~~~json
{"occurredAt": "2026-12-12T10:15:30Z"}
~~~

~~~json
{"occurredAt": 1797070530}
~~~

Consumer cũ có thể deserialize vào Instant/OffsetDateTime từ string, nhưng không parse epoch number bằng cùng mapper. Thêm field mới như occurredAtEpochSeconds thường dễ chuyển tiếp hơn.

### Thay enum/string thành object

~~~json
{"status": "REJECTED"}
~~~

~~~json
{
  "status": {
    "code": "REJECTED",
    "reason": "INSUFFICIENT_STOCK"
  }
}
~~~

Đây là đổi cấu trúc và ngữ nghĩa. Dùng field mới như statusDetail hoặc version API/event mới; không tái sử dụng status rồi hy vọng Jackson tự hiểu.

## 19. Khi nào cần API version hoặc event schema version mới?

Không phải thay đổi nào cũng cần version mới. Một nguyên tắc thực dụng:

| Thay đổi | Có thể dùng additive migration? | Cân nhắc version mới khi |
| --- | --- | --- |
| Thêm field optional | Thường có | Consumer cũ strict schema hoặc semantics thay đổi. |
| Đổi tên field | Thường có alias/dual field | Không thể duy trì hai tên hoặc có xung đột semantics. |
| Xóa field | Có thể deprecate trước | Field phải bỏ ngay và consumer cũ không thể tương thích. |
| Đổi JSON type | Thường nên thêm field mới | Type cũ và mới không thể cùng biểu diễn an toàn. |
| Đổi đơn vị/meaning | Nên dùng field/version mới | Giá trị cùng kiểu nhưng ý nghĩa không tương thích. |
| Đổi message envelope | Thường cần schema/event version mới | Decoder cũ không thể phân biệt hoặc xử lý an toàn. |

Version mới có thể là endpoint version, media type, event schemaVersion, event type mới hoặc một contract revision theo chính sách tổ chức. Chọn cơ chế giúp consumer biết rõ cách parse và producer có thể hỗ trợ song song trong thời gian chuyển đổi.

## 20. Spring Cloud Contract: cập nhật contract khi field thay đổi

Spring Cloud Contract (SCC) cũng mô tả request/response và có thể sinh provider tests/stubs từ contract DSL. Khi đổi field, cần cập nhật **contract source** và tái tạo artifact theo pipeline SCC.

Ví dụ Groovy DSL cho response cũ:

~~~groovy
Contract.make {
    description "Lấy tồn kho với nhãn tương thích cũ"
    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7,
            legacyStockLabel: "In stock"
        )
    }
}
~~~

Trong giai đoạn expand, contract mới có thể mô tả cả hai field:

~~~groovy
Contract.make {
    description "Response tồn kho hỗ trợ tên field mới"
    request {
        method GET()
        urlPath("/api/stocks/SKU-123")
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-123",
            available: 7,
            availableQuantity: 7,
            legacyStockLabel: "In stock"
        )
    }
}
~~~

Các ví dụ là contract DSL minh họa; cú pháp matcher consumer/producer cụ thể phải theo version Spring Cloud Contract đang dùng. Với SCC, cần xem ai sở hữu contract source, cách version hóa artifact và cách provider generated tests được cập nhật. **Chỉnh một stub cục bộ mà không cập nhật contract source** sẽ khiến lần generate tiếp theo có thể ghi đè thay đổi.

### Pact và SCC có cách phân phối hợp đồng khác nhau

| Chủ đề | Pact | Spring Cloud Contract |
| --- | --- | --- |
| Hợp đồng | Consumer-generated pact theo cặp consumer/provider. | Contract DSL được quản lý trong repository/artifact. |
| Khi field đổi | Consumer cập nhật interaction và publish pact mới. | Chủ sở hữu contract cập nhật DSL và build lại generated tests/stubs. |
| Provider kiểm tra | Pact verifier tải pact của consumer versions được chọn. | Generated provider tests xác minh implementation theo DSL. |
| Phân phối stub | Pact mock server hoặc tooling tương ứng. | Stub artifact/Stub Runner theo SCC workflow. |

Không nhầm SCC-generated stubs với Pact Broker pact versions; hai cơ chế cần được quản lý theo workflow riêng nếu dự án dùng cả hai.

## 21. Pact Broker và tập consumer versions phải bảo vệ

Khi provider định bỏ field cũ, cần xác định tất cả consumer versions còn liên quan. Một policy thường dùng các selector:

- **mainBranch:** pact của consumer versions trên nhánh chính.
- **deployedOrReleased:** pact của versions được Broker ghi nhận đã deploy hoặc release.
- **matchingBranch:** pact của nhánh consumer tương ứng nhánh provider khi phối hợp phát triển.

Nhiều selectors thường tạo thành hợp các tập phiên bản được chọn. Mục tiêu là tránh tình trạng provider chỉ verify main branch trong khi consumer cũ vẫn đang chạy production.

Ví dụ:

~~~text
warehouse-ui W1: deployed production, dùng legacyStockLabel
warehouse-ui W2: main branch, đã chuyển sang stockLabel
checkout C4: deployed production, không dùng legacyStockLabel

inventory provider 7.2:
  mainBranch + deployedOrReleased
~~~

Nếu provider xóa legacyStockLabel, pact W1 phải được chọn và verification phải fail cho đến khi consumer được migrate hoặc hết support. Pact W2 và checkout C4 có thể pass, nhưng không thể đại diện thay cho W1.

### Pending/WIP không phải cách bỏ qua consumer cũ

Pending pacts và WIP pacts hỗ trợ quản lý hợp đồng mới trong quá trình phát triển theo chính sách Broker. Chúng không biến một mismatch của consumer version đang được hỗ trợ thành PASS. Không dùng pending để né pact cũ có thể đang production.

## 22. Trình tự CI/CD khi xóa hoặc đổi field

~~~mermaid
flowchart TD
    A["Xác định field và consumers phụ thuộc"] --> B["Consumer tests/pacts hiện tại"]
    B --> C["Provider thêm field mới hoặc alias"]
    C --> D["Publish pact của consumer versions mới"]
    D --> E["Provider verify pact cũ + mới"]
    E --> F["Theo dõi deployed/released versions"]
    F --> G{"Còn consumer được hỗ trợ dùng field cũ?"}
    G -->|Có| F
    G -->|Không| H["Thông báo deprecation / hết support"]
    H --> I["Provider bỏ field cũ"]
    I --> J["Verify lại tập pact được hỗ trợ"]
    J --> K["can-i-deploy vào environment đích"]
    K --> L["Deploy và ghi nhận version"]
~~~

Các bước nên được phân công:

**Consumer team**

1. Xác định field được dùng ở đâu trong DTO, mapper và business logic.
2. Thêm test cho cả field cũ/mới nếu cần chuyển tiếp.
3. Publish pact với consumer version bất biến.
4. Release/deploy consumer mới theo quy trình.

**Provider team**

1. Giữ field cũ và thêm field mới hoặc hỗ trợ alias.
2. Chạy provider verification với pact của versions cũ và mới.
3. Publish verification results gắn provider version.
4. Theo dõi migration, support window và deployment/release records.
5. Chỉ xóa field cũ sau khi policy cho phép.

**Release/Platform pipeline**

1. Dùng selectors phản ánh các consumer versions cần bảo vệ.
2. Chạy can-i-deploy cho version/environment đích.
3. Record deployment sau khi rollout thành công.
4. Không đánh dấu một build PASS nếu không tải được pact hoặc không verify interaction nào theo phạm vi bắt buộc.

## 23. Các lỗi migration thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Consumer cũ lỗi sau provider deploy | Provider xóa field còn được sử dụng | Khôi phục alias/field cũ, kiểm tra pact của version cũ. |
| Pact mới PASS nhưng production lỗi | Chỉ verify main pact, bỏ consumer deployed | Bổ sung deployed/released selectors và lifecycle records. |
| Đổi tên nhưng field cũ và mới có giá trị khác | Hai nguồn dữ liệu được tính riêng | Tạo một domain value rồi serialize hai tên. |
| Consumer đọc sai sau type change | Jackson coercion/default khác môi trường | Dùng kiểu rõ ràng, test bằng ObjectMapper production. |
| 0 trong response bị coi như không có dữ liệu | Primitive/wrapper/null/default semantics bị nhầm | Phân biệt 0, null, missing và empty. |
| Field mới không deserialize ở consumer cũ | Strict unknown-property validation | Kiểm tra decoder thực tế; cân nhắc version/negotiation nếu cần. |
| Request mới bị 400 | Provider cũ vẫn yêu cầu field đã bỏ | Deploy provider hỗ trợ optional/alias trước khi migrate consumer. |
| SCC generated test vẫn kiểm tra schema cũ | Contract source chưa cập nhật hoặc artifact cũ | Sửa nguồn contract, build lại và publish đúng stub version. |
| Pact không phát hiện rename | Consumer pact không chứa field đó | Bảo đảm pact phản ánh field consumer thật sự sử dụng. |
| Provider CI xanh dù consumer cũ lỗi | Selector bỏ sót version hoặc pact chưa publish | Kiểm tra tập pact được chọn và Broker records. |
| Hai tên field cùng được gửi nhưng khác giá trị | Không có precedence rule | Reject xung đột hoặc xác định quy tắc chuẩn hóa. |

## 24. Bài tập tình huống

Inventory-service trả:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "legacyStockLabel": "In stock"
}
~~~

Ba consumer:

| Consumer version | Phụ thuộc |
| --- | --- |
| checkout 4.7 | Đọc available là integer. |
| warehouse-ui 2.3 | Đọc legacyStockLabel để hiển thị. |
| checkout 4.8 | Đọc available là integer và bắt đầu dùng availableQuantity nếu có. |

Provider muốn:

1. Bỏ legacyStockLabel.
2. Đổi tên available thành availableQuantity.
3. Đổi availableQuantity từ integer thành object { value, unit }.

### Nhiệm vụ A — phân loại

- Bỏ legacyStockLabel có thể phá warehouse-ui 2.3.
- Đổi tên available có thể phá checkout 4.7.
- Đổi integer thành object có thể phá cả checkout versions còn đọc integer.

Đây là các thay đổi cần migration; không nên gộp vào một deployment mà không có giai đoạn tương thích.

### Nhiệm vụ B — đề xuất expand

Provider tạm trả:

~~~json
{
  "sku": "SKU-123",
  "available": 7,
  "availableQuantity": 7,
  "availableAmount": {
    "value": 7,
    "unit": "piece"
  },
  "legacyStockLabel": "In stock"
}
~~~

Chỉ dùng các field mới có semantics được định nghĩa rõ. Một nguồn quantity domain duy nhất tạo cả giá trị cũ và mới.

### Nhiệm vụ C — xác minh

1. checkout 4.7 pact bảo vệ available integer.
2. warehouse-ui 2.3 pact bảo vệ legacyStockLabel string.
3. checkout 4.8 pact bảo vệ availableQuantity hoặc cấu trúc mới mà nó dùng.
4. Provider CI chọn các versions còn deployed/released và main branch.
5. Provider verification phải chạy trên code thật, không mock controller response.

### Nhiệm vụ D — contract

Chỉ bỏ available và legacyStockLabel sau khi consumer liên quan đã migrate/hết support và provider verification cùng deployment gate có đủ bằng chứng. Nếu cần rollback về checkout 4.7, phải giữ field cũ trong rollback window.

### Câu hỏi tự kiểm tra

1. Thêm field response mới có luôn an toàn với consumer cũ không?
2. Đổi available từ integer sang string nhưng giữ nguyên tên có phải breaking change không?
3. Consumer xóa một field request có an toàn nếu provider vẫn validate field đó là required không?
4. Pact của checkout 4.8 PASS có chứng minh warehouse-ui 2.3 không bị ảnh hưởng không?
5. Nếu field cũ và mới cùng tồn tại, vì sao cần một nguồn domain value duy nhất?

**Đáp án:** (1) Không, strict deserializer/schema validation có thể từ chối field lạ. (2) Có thể breaking vì JSON type thay đổi. (3) Không. (4) Không, cần pact của warehouse-ui. (5) Để tránh hai giá trị mâu thuẫn.

## 25. Checklist trước khi xóa, đổi tên hoặc đổi kiểu field

- [ ] Xác định field nằm trong request, response, event payload hay metadata.
- [ ] Tìm các consumer versions đang deployed/released và còn được hỗ trợ.
- [ ] Xác định consumer thực sự đọc/ghi field, không chỉ nhìn DTO provider.
- [ ] Xác định kiểu JSON, nullability, required/optional và semantics hiện tại.
- [ ] Kiểm tra unit, integration và contract tests liên quan.
- [ ] Pact của consumer bảo vệ field/kiểu mà consumer thực sự cần.
- [ ] Provider verification chọn pact của các consumer versions còn hỗ trợ.
- [ ] Nếu rename, có giai đoạn hỗ trợ alias/tên cũ và mới.
- [ ] Nếu type change, cân nhắc field mới hoặc schema/API version mới.
- [ ] Nếu dual-read, xác định fallback và xử lý khi hai field xung đột.
- [ ] Nếu dual-write, dùng một domain value duy nhất cho hai biểu diễn.
- [ ] Phân biệt null, missing, empty, zero và default.
- [ ] Dùng mapper/serializer production trong test consumer/provider thích hợp.
- [ ] Cập nhật Spring Cloud Contract source và generated artifacts khi dự án dùng SCC.
- [ ] Publish pact versions và verification results có thể truy vết.
- [ ] Dùng mainBranch/deployedOrReleased/matchingBranch theo policy.
- [ ] Có thông báo deprecation và support window.
- [ ] Tính cả rolling/canary/rollback và partner/mobile versions.
- [ ] Chạy can-i-deploy cho provider version/environment đích.
- [ ] Chỉ xóa field cũ sau khi hết consumer cần và có bằng chứng migration.

## 26. Tổng kết

**Xóa, đổi tên hoặc đổi kiểu một field là thay đổi contract ở ranh giới giữa các dịch vụ.** Mức độ an toàn phụ thuộc ai tạo field, ai sử dụng, kiểu dữ liệu và những consumer versions còn được hỗ trợ.

Chiến lược chuyển đổi phổ biến:

~~~text
Contract cũ
    -> Expand: thêm field mới/alias, giữ field cũ
    -> Migrate: consumer cập nhật DTO và logic
    -> Publish pact mới theo consumer version
    -> Provider verify pact cũ + mới
    -> Observe deployment/release và support window
    -> Deprecate field cũ
    -> Contract: bỏ field cũ sau khi hết phụ thuộc
    -> can-i-deploy và rollout
~~~

Ba nguyên tắc cần nhớ:

1. **Không đổi tên hoặc đổi type tại cùng field path mà không có migration.** Consumer cũ có thể vẫn cần tên và kiểu ban đầu.
2. **Không coi main branch là toàn bộ consumer population.** Pact của các versions đang deployed/released và còn support phải được chọn để provider verification.
3. **Không bỏ field cũ chỉ vì consumer mới đã chuyển.** Dùng expand-migrate-contract, deprecation, provider verification và can-i-deploy để xác nhận thời điểm an toàn.

Khi quản lý field evolution bằng Pact/Pact Broker hoặc Spring Cloud Contract, các nhóm Java/Spring có thể phát hiện breaking changes trước deployment, hỗ trợ nhiều phiên bản consumer trong thời gian chuyển đổi và loại bỏ contract cũ theo một quy trình có bằng chứng.
