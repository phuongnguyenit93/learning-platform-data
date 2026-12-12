# Cố định giá trị ví dụ để hợp đồng dễ tái tạo và review

## 1. Mục tiêu và bối cảnh

Một bài contract test cần dữ liệu ví dụ để mô tả request, response hoặc message mà consumer sử dụng. Nếu mỗi lần chạy test lại sinh một ID ngẫu nhiên, timestamp hiện tại, số tiền bất kỳ hoặc thứ tự phần tử khác nhau, pact file có thể thay đổi dù hợp đồng không đổi. Người review khó phân biệt thay đổi schema thật với nhiễu dữ liệu; provider verification cũng khó tái hiện khi thất bại chỉ xảy ra với một giá trị ngẫu nhiên.

**Cố định giá trị ví dụ** là chọn các giá trị đại diện, ổn định và có ý nghĩa để consumer test sinh ra cùng một contract artifact khi yêu cầu hợp đồng không thay đổi. Điều đó giúp:

- So sánh pact giữa các commit dễ hơn.
- Review diff tập trung vào thay đổi contract.
- Tái hiện lỗi với cùng input.
- Viết provider state và fixture có thể chạy độc lập.
- Tránh đưa dữ liệu production hoặc thông tin cá nhân vào pact.

Tuy nhiên, giá trị ví dụ cố định **không có nghĩa mọi giá trị thực tế đều phải bằng ví dụ đó**. Trong Pact, cần phân biệt **example value** (giá trị mẫu) với **matching rule** (quy tắc chấp nhận giá trị provider thực). Ví dụ eventId có thể luôn là evt-1001 trong consumer test, trong khi matcher chỉ yêu cầu provider tạo một chuỗi hợp lệ. Ngược lại, eventType có thể phải đúng bằng OrderPlaced vì consumer chọn handler theo giá trị này.

Bài thuộc chương **Dữ liệu và cô lập** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification, quản lý version, cô lập dữ liệu và CI/CD. Bài tập trung vào cách chọn dữ liệu ví dụ ổn định để hợp đồng **dễ tái tạo, dễ đọc, dễ review và có thể kiểm chứng**.

Sau bài học, bạn có thể:

1. Phân biệt example value, matcher và dữ liệu fixture.
2. Chọn giá trị ví dụ có ý nghĩa, ổn định và không chứa dữ liệu nhạy cảm.
3. Tránh để random ID, timestamp hiện tại hoặc dữ liệu môi trường làm pact diff nhiễu.
4. Dùng Pact DSL/JUnit 5 trong Java để mô tả giá trị mẫu và matching rules.
5. Tạo fixture/provider state tái lập và cô lập giữa các test.
6. Biết khi nào phải kiểm tra equality, type, regex, format hoặc collection matcher.
7. Thiết kế review process để nhận ra thay đổi contract thực sự.

## 2. Vì sao giá trị ví dụ cần ổn định?

Giả sử consumer test tạo request:

~~~json
{
  "orderId": "order-8f2c91",
  "customerId": "customer-3a81",
  "requestedAt": "2026-12-12T11:25:31.482Z",
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

Ở lần chạy sau, test sinh:

~~~json
{
  "orderId": "order-b7d102",
  "customerId": "customer-c092",
  "requestedAt": "2026-12-12T11:28:09.013Z",
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

Nếu pact DSL so sánh equality cho toàn bộ các trường, diff sẽ báo đổi orderId, customerId và requestedAt dù consumer vẫn gửi cùng cấu trúc. Reviewer phải đọc từng dòng để nhận ra schema không thay đổi. Nếu build publish pact mới sau mỗi lần test, Broker có thể lưu nhiều artifact khác nhau chỉ vì giá trị ngẫu nhiên.

Một ví dụ ổn định hơn:

~~~json
{
  "orderId": "ORD-TEST-1001",
  "customerId": "CUS-TEST-42",
  "requestedAt": "2026-12-12T10:15:30Z",
  "items": [
    {"sku": "SKU-123", "quantity": 2}
  ]
}
~~~

Với giá trị mẫu cố định, cùng một test và cùng một contract definition tạo ra artifact dễ so sánh. Nếu consumer thật sự yêu cầu orderId phải có pattern nhất định hoặc timestamp phải theo RFC 3339, matcher có thể mô tả định dạng thay vì buộc provider trả đúng giá trị mẫu.

### Những loại nhiễu phổ biến

| Nguồn dữ liệu | Biểu hiện không ổn định | Cách xử lý thường dùng |
| --- | --- | --- |
| Random UUID | ID khác mỗi lần chạy | Dùng ID ví dụ cố định; matcher kiểm tra kiểu/pattern. |
| Clock hiện tại | Timestamp đổi theo thời gian | Dùng Clock cố định hoặc timestamp mẫu. |
| Random number | Số lượng/giá trị biến thiên | Dùng fixture có chủ đích; matcher theo kiểu và miền giá trị nếu cần. |
| Database tự cấp ID | ID phụ thuộc thứ tự insert | Dùng fixture ID xác định hoặc ánh xạ kết quả. |
| Map không có thứ tự xác định | Output diff thay đổi | Dùng cấu trúc có thứ tự khi thứ tự có ý nghĩa; không dựa vào thứ tự key JSON nếu contract không yêu cầu. |
| Danh sách lấy từ môi trường | Phần tử thay đổi theo dữ liệu thật | Tạo collection fixture nhỏ và ổn định. |
| Locale/time zone máy chạy | Date, decimal hoặc text khác nhau | Khóa locale/time zone trong test. |

## 3. Example value, matching rule và fixture khác nhau thế nào?

Ba khái niệm thường bị gộp làm một:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Example value** | Giá trị mẫu đưa vào pact để minh họa interaction và cung cấp dữ liệu cho consumer test. | orderId = ORD-TEST-1001. |
| **Matching rule** | Quy định provider thực được phép khác example ở mức nào. | orderId phải là string; eventType phải equality OrderPlaced. |
| **Fixture/test data** | Dữ liệu tạo trạng thái ứng dụng để chạy consumer/provider test. | Order trong test database có ID ORD-TEST-1001. |

Example và fixture thường dùng cùng một giá trị để dễ hiểu, nhưng không bắt buộc luôn trùng nhau. Provider state có thể tạo order fixture có ID riêng, sau đó event factory sinh message; matcher cho phép ID động. Nếu consumer logic cần kiểm tra chính ID cụ thể, fixture và example nên được liên kết rõ.

### Ví dụ cùng một field nhưng matcher khác nhau

~~~text
eventType:
  example = OrderPlaced
  matcher = equality
  lý do = consumer dispatch theo loại event

eventId:
  example = evt-1001
  matcher = string type hoặc UUID pattern
  lý do = giá trị đổi theo từng event

occurredAt:
  example = 2026-12-12T10:15:30Z
  matcher = timestamp format
  lý do = thời điểm thực thay đổi
~~~

Nếu mọi field đều dùng equality, contract dễ bị quá chặt. Nếu mọi field đều dùng type matcher, contract có thể quá lỏng và không bảo vệ giá trị discriminator, enum hoặc đơn vị nghiệp vụ.

## 4. Nguyên tắc chọn giá trị mẫu

Một giá trị mẫu tốt nên đáp ứng các tiêu chí:

1. **Ổn định:** không phụ thuộc thời gian, random generator, máy chạy hay thứ tự test.
2. **Có ý nghĩa:** người review hiểu đó là order ID, SKU, currency hay event type.
3. **Đại diện:** thể hiện đúng định dạng và kiểu dữ liệu mà consumer sử dụng.
4. **An toàn:** không lấy token, email, số điện thoại, địa chỉ hoặc dữ liệu khách hàng thật.
5. **Nhỏ gọn:** chỉ cần đủ dữ liệu để mô tả interaction; tránh fixture lớn không cần thiết.
6. **Nhất quán:** cùng một kịch bản provider state có thể được tạo lại với cùng giá trị.
7. **Phân biệt rõ ví dụ và ràng buộc:** không dùng equality nếu consumer không cần giá trị cố định.

Ví dụ:

| Trường | Giá trị mẫu nên dùng | Vì sao |
| --- | --- | --- |
| orderId | ORD-TEST-1001 | Có prefix nhận diện test, dễ tìm log. |
| sku | SKU-123 | Giá trị ngắn, ổn định. |
| currency | VND | Giá trị domain cụ thể nếu consumer xử lý VND. |
| quantity | 2 | Số nguyên nhỏ, dễ đọc. |
| eventType | OrderPlaced | Phân loại event có ý nghĩa. |
| occurredAt | 2026-12-12T10:15:30Z | Timestamp cố định, có UTC rõ ràng. |
| email | buyer@example.test | Miền dành cho ví dụ/test, không dùng email thật. |

Không cần dùng UUID ngẫu nhiên để làm dữ liệu trông giống production. Mục tiêu là minh họa contract và tái tạo được test, không phải giả lập mọi chi tiết của môi trường thật.

## 5. Giá trị cố định không đồng nghĩa matcher equality

Đây là điểm quan trọng nhất của bài.

Pact cần example để tạo request/response/message mẫu. Matching rules xác định cách so khớp giá trị provider thật. Ví dụ:

~~~java
new PactDslJsonBody()
    .stringValue("eventType", "OrderPlaced")
    .stringType("eventId", "evt-1001")
    .integerType("quantity", 2);
~~~

Ý nghĩa:

- eventType phải đúng OrderPlaced.
- eventId phải là string; giá trị mẫu evt-1001 giúp consumer test có dữ liệu cụ thể.
- quantity phải là integer; provider có thể trả 1, 2 hoặc số lượng khác tùy interaction và nghiệp vụ.

Nếu thay stringType eventId bằng stringValue, provider sẽ bị buộc trả đúng evt-1001. Điều đó chỉ đúng nếu consumer thực sự phụ thuộc vào giá trị này, một trường hợp hiếm với ID được sinh cho mỗi event.

### Chọn matcher theo câu hỏi nghiệp vụ

| Câu hỏi | Matcher phù hợp |
| --- | --- |
| Consumer cần đúng event type nào? | Equality cho eventType. |
| Consumer chỉ cần một ID dạng chuỗi? | String type hoặc regex/pattern. |
| Consumer yêu cầu số nguyên? | Integer type. |
| Consumer yêu cầu số dương? | Matcher/validation bổ sung thể hiện miền giá trị; type matcher đơn thuần chưa đủ. |
| Consumer cần timestamp theo định dạng cụ thể? | Regex/format matcher phù hợp. |
| Consumer cần một trong các mã trạng thái cho phép? | Equality cho interaction cụ thể hoặc matcher/contract diễn đạt tập giá trị theo khả năng toolchain. |

**Không dùng matcher quá rộng chỉ để test dễ xanh.** Ví dụ consumer chỉ xử lý OrderPlaced nhưng matcher eventType là string sẽ cho phép PaymentCancelled lọt qua contract.

## 6. Cố định timestamp: tránh phụ thuộc đồng hồ hệ thống

Một test gọi Instant.now() có thể tạo payload khác nhau ở mỗi lần chạy. Nếu Pact example lấy trực tiếp từ clock hệ thống, pact file sẽ thay đổi theo thời gian.

### Dùng timestamp cố định

~~~java
private static final Instant ORDERED_AT =
    Instant.parse("2026-12-12T10:15:30Z");
~~~

Giá trị này có UTC offset rõ ràng và không phụ thuộc timezone của máy. Consumer test có thể dùng nó làm example; provider state cũng có thể dùng cùng fixture khi cần equality.

### Inject Clock trong ứng dụng

Nếu code ứng dụng tạo thời gian:

~~~java
public final class OrderTimestampFactory {
    private final Clock clock;

    public OrderTimestampFactory(Clock clock) {
        this.clock = clock;
    }

    public Instant now() {
        return clock.instant();
    }
}
~~~

Trong production, inject:

~~~java
Clock.systemUTC()
~~~

Trong test:

~~~java
Clock.fixed(
    Instant.parse("2026-12-12T10:15:30Z"),
    ZoneOffset.UTC
)
~~~

Điều này cho phép kiểm thử logic thời gian với một mốc xác định. Không cần thay đổi đồng hồ hệ điều hành; chỉ inject dependency thời gian vào code cần kiểm soát.

### Khi nào timestamp cần matcher thay vì equality?

Nếu consumer chỉ parse một instant hợp lệ và không phụ thuộc đúng ngày giờ, dùng example cố định cùng matcher định dạng. Nếu consumer tính toán khoảng thời gian, cần kiểm tra behavior ở consumer test với clock cố định; provider contract có thể chỉ bảo vệ format/kiểu. Nếu timestamp có ngữ nghĩa như occurredAt phải trước processedAt, type matcher không đủ; cần test logic/domain rule tương ứng.

## 7. Cố định ID và dữ liệu được sinh tự động

Random UUID hữu ích trong production để tránh va chạm, nhưng thường không cần thiết trong contract example.

Không ổn định:

~~~java
String orderId = UUID.randomUUID().toString();
~~~

Ổn định trong consumer contract test:

~~~java
private static final String ORDER_ID = "ORD-TEST-1001";
~~~

Nếu production code luôn sinh UUID và provider verification phải kiểm tra định dạng, có thể:

- Dùng một fixture/provider state cố định để gọi event factory với ID cố định.
- Dùng matcher UUID format để chấp nhận giá trị thực khác.
- Tách test về ID generator khỏi contract interaction nếu generator không phải phụ thuộc consumer.

Ví dụ regex UUID chỉ nên dùng khi định dạng UUID là cam kết:

~~~text
[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}
~~~

Không khóa equality vào một UUID chỉ vì fixture tình cờ sinh ra nó. Ngược lại, nếu orderId có prefix nghiệp vụ như ORD-, matcher có thể bảo vệ pattern đó khi consumer cần.

## 8. Cố định dữ liệu số và đơn vị

Giá trị số cần rõ:

- integer hay decimal?
- tiền tệ theo major unit hay minor unit?
- quantity có cho phép 0 hoặc số âm không?
- scale/rounding có phải contract không?

Ví dụ:

~~~json
{
  "quantity": 2,
  "unitPrice": 125000,
  "currency": "VND"
}
~~~

Nếu quantity chỉ là số nguyên dương, example 2 dễ đọc nhưng integer matcher chưa chứng minh quantity luôn lớn hơn 0. Nếu consumer logic phụ thuộc số dương, test behavior cần kiểm tra boundary 0/âm; contract có thể mô tả miền dữ liệu bằng khả năng matcher/validation mà dự án hỗ trợ.

Với tiền:

~~~json
{
  "amount": {
    "value": 125000,
    "currency": "VND"
  }
}
~~~

Không dùng số ngẫu nhiên hoặc decimal có nhiều chữ số không cần thiết. Dùng giá trị đại diện dễ kiểm tra và ghi rõ đơn vị. Nếu contract chỉ cam kết kiểu integer và currency VND, example value không phải giới hạn giá trị thực tế.

## 9. Cố định collection và thứ tự

Một response:

~~~json
{
  "items": [
    {"sku": "SKU-123", "quantity": 2},
    {"sku": "SKU-456", "quantity": 1}
  ]
}
~~~

Danh sách ví dụ nhỏ giúp reviewer nhìn rõ shape. Tránh tạo list từ database không kiểm soát hoặc random shuffle.

Tuy nhiên, **cố định example order không có nghĩa contract luôn yêu cầu thứ tự đó**. Nếu consumer dùng thứ tự để hiển thị hoặc xử lý ưu tiên, order có thể là một phần contract. Nếu consumer chỉ cần tập phần tử, hãy chọn matching strategy phù hợp với Pact Specification và toolchain; không khóa cứng thứ tự vô cớ.

### Map và thứ tự key

JSON object về mặt ngữ nghĩa không nên phụ thuộc thứ tự key. Nếu diff thay đổi chỉ vì serializer sắp xếp key khác, đó thường không phải breaking change. Nhưng array là có thứ tự; nếu consumer phụ thuộc thứ tự phần tử, phải thể hiện điều đó trong contract.

### Ví dụ dữ liệu collection có chủ đích

| Collection | Example | Mục tiêu |
| --- | --- | --- |
| items | Hai SKU khác nhau | Thể hiện mỗi phần tử có sku và quantity. |
| errors | Một lỗi validation | Làm rõ cấu trúc code/message/path. |
| tags | Hai tag xác định | Kiểm tra string element. |
| reservations | Một reservation | Giữ example nhỏ, dễ review. |

## 10. Dữ liệu ví dụ phải độc lập môi trường

Không dùng dữ liệu phụ thuộc:

- Database developer cá nhân.
- API bên ngoài đang hoạt động.
- Tài khoản hoặc token thật.
- Locale/timezone của máy.
- Ngày hiện tại.
- Dữ liệu production được copy trực tiếp.

Ví dụ, một Pact request không nên dùng customerId được truy vấn từ production. Thay vào đó dùng CUS-TEST-42 và provider state tạo fixture tương ứng trong test database.

### Dùng miền và tên dành cho ví dụ

~~~text
buyer@example.test
ORD-TEST-1001
CUS-TEST-42
SKU-123
~~~

Các giá trị này cho reviewer thấy đây là dữ liệu thử nghiệm. Không dùng email cá nhân, số điện thoại thật, địa chỉ nhà, bearer token, API key hoặc dữ liệu định danh khách hàng trong pact artifact. Pact Broker có thể được chia sẻ giữa nhiều nhóm và lưu artifact lâu dài; dữ liệu nhạy cảm trong file contract sẽ khó kiểm soát.

## 11. Dùng fixture builder để tránh dữ liệu rải rác

Trong Java, có thể gom các example vào một fixture:

~~~java
public final class ContractExamples {
    private ContractExamples() {}

    public static final String ORDER_ID = "ORD-TEST-1001";
    public static final String CUSTOMER_ID = "CUS-TEST-42";
    public static final String SKU = "SKU-123";
    public static final Instant ORDERED_AT =
        Instant.parse("2026-12-12T10:15:30Z");

    public static OrderPlacedEvent orderPlaced() {
        return new OrderPlacedEvent(
            "evt-1001",
            "OrderPlaced",
            1,
            ORDER_ID,
            CUSTOMER_ID,
            125000L,
            "VND",
            ORDERED_AT
        );
    }
}
~~~

Lợi ích:

- Giá trị ví dụ được đặt ở một nơi có tên rõ.
- Test không phải lặp literal tùy tiện.
- Khi chủ ý thay đổi example, diff dễ nhận biết.
- Provider state và consumer test có thể dùng cùng fixture nếu phù hợp.

Không biến fixture thành một thư viện khổng lồ chứa mọi dữ liệu của hệ thống. Mỗi fixture nên có mục tiêu rõ, nhỏ và không phụ thuộc thứ tự test. Nếu hai consumer có contract khác nhau, không ép chúng dùng một DTO fixture chung chỉ để giảm vài dòng mã.

## 12. Pact consumer DSL với example ổn định

Ví dụ Pact JVM cho HTTP response:

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import java.util.Map;

@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 còn hàng")
        .uponReceiving("Tra cứu số lượng tồn kho")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7)
            .stringType("warehouseId", "WH-TEST-01"))
        .toPact();
}
~~~

Giá trị mẫu:

- sku cố định SKU-123 vì path và interaction cùng mô tả một mặt hàng cụ thể.
- available dùng integer matcher với example 7, vì consumer cần số lượng nhưng giá trị thực có thể thay đổi.
- warehouseId dùng string matcher vì consumer cần kiểu chuỗi, không phụ thuộc ID ví dụ.

Nếu consumer phân nhánh theo warehouseId cụ thể, matcher phải được điều chỉnh để kiểm tra equality hoặc tập giá trị phù hợp. Không nên dùng stringType chỉ vì muốn pact ít fail.

### Example trong request

~~~java
.body(new PactDslJsonBody()
    .stringValue("sku", "SKU-123")
    .integerValue("quantity", 2)
    .stringValue("requestedBy", "checkout-service"))
~~~

Ở đây quantity = 2 là input cố định để consumer test gọi code thật. Nếu consumer logic có nhánh quantity 0 hoặc số âm, đó là các behavior test khác; không cần nhét mọi boundary vào một contract interaction.

## 13. Provider state dùng dữ liệu cố định và tái lập

Pact provider verification cần chuẩn bị state để provider trả đúng interaction. Ví dụ:

~~~java
@State("SKU-123 còn hàng")
void skuHasStock() {
    stockFixture.replaceStock(
        "SKU-123",
        "WH-TEST-01",
        7
    );
}
~~~

Fixture cần có các thuộc tính:

1. **Deterministic:** cùng state name tạo cùng dữ liệu đầu vào.
2. **Isolated:** không phụ thuộc test trước đã chạy hay chưa.
3. **Idempotent:** chạy lặp không tạo nhiều bản ghi trùng gây sai kết quả.
4. **Bounded:** chỉ tạo dữ liệu cần cho interaction.
5. **Safe:** không chạm dữ liệu production hoặc external shared accounts.

Nếu provider state chỉ insert row mà không dọn dữ liệu cũ, lần chạy thứ hai có thể nhận hai bản ghi cùng SKU. Kết quả truy vấn có thể khác nhau tùy thứ tự database. Một fixture ổn định phải **reset hoặc upsert theo khóa xác định** và bảo đảm trạng thái cuối cùng như nhau.

### Không dùng timestamp hiện tại trong provider state

Nếu provider trả occurredAt từ clock hệ thống, provider verification có thể khác mỗi lần. Inject Clock hoặc dùng fixture có thời gian cố định khi interaction yêu cầu equality. Nếu contract chỉ cần timestamp đúng định dạng, dùng matcher format và test consumer parse độc lập.

## 14. Cô lập ID cố định giữa các test

Giá trị cố định giúp tái tạo nhưng có thể gây xung đột nếu nhiều test cùng ghi vào database hoặc chạy song song.

Ví dụ hai tests đều insert:

~~~text
orderId = ORD-TEST-1001
~~~

Nếu dùng chung database và unique constraint, test thứ hai có thể fail. Có một số cách:

- Mỗi test có transaction/database schema riêng.
- Dùng Testcontainers database riêng cho job hoặc suite.
- Dùng namespace theo test run nhưng vẫn giữ example trong pact cố định.
- Reset fixture trước mỗi state handler.
- Dùng khóa composite gồm test scenario và ID cố định.

**Không cần đưa random run ID vào pact example để tránh database collision.** Có thể tách ID dùng trong artifact với ID runtime của fixture. Nếu provider state trả generated ID, matching rule cho phép giá trị khác; nếu consumer cần một ID cụ thể, dùng môi trường test cô lập để giữ equality.

## 15. Dữ liệu ví dụ trong asynchronous message Pact

Với OrderPlaced message:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ORD-TEST-1001",
  "customerId": "CUS-TEST-42",
  "totalAmount": 125000,
  "currency": "VND",
  "occurredAt": "2026-12-12T10:15:30Z"
}
~~~

Ví dụ ổn định làm message pact dễ review. Các quy tắc có thể khác nhau:

| Field | Example | Matcher/ý nghĩa |
| --- | --- | --- |
| eventType | OrderPlaced | Equality vì handler dispatch theo loại event. |
| schemaVersion | 1 | Equality nếu consumer chỉ hiểu v1. |
| eventId | evt-1001 | String hoặc UUID matcher tùy format producer cam kết. |
| orderId | ORD-TEST-1001 | Pattern nếu consumer cần cấu trúc ID, string nếu chỉ cần chuỗi. |
| totalAmount | 125000 | Integer; ngữ nghĩa đơn vị phải thống nhất. |
| currency | VND | Equality nếu consumer chỉ xử lý VND. |
| occurredAt | Timestamp cố định | Format matcher nếu thời điểm thực biến thiên. |

Pact consumer test nên lấy message mẫu và truyền payload bytes qua handler/decoder thật. Không tự tạo DTO trong test rồi bỏ qua JSON deserialization; như vậy sẽ không phát hiện lỗi do field name/type.

## 16. Review pact diff: phân biệt thay đổi contract và nhiễu dữ liệu

Một pull request có thể làm pact diff thay đổi. Reviewer cần phân loại:

### Thay đổi có thể là contract change

- Thêm/bỏ JSON path.
- Đổi string thành integer hoặc object.
- Thay equality matcher của eventType.
- Đổi status code, header hoặc path.
- Thay metadata mà consumer dùng.
- Thay provider state hoặc interaction description theo ý nghĩa mới.

### Thay đổi có thể chỉ là dữ liệu ví dụ

- orderId đổi từ ORD-TEST-1001 sang ORD-TEST-1002 nhưng matcher vẫn là string.
- Timestamp đổi vì test dùng clock hiện tại.
- Example amount đổi nhưng matcher vẫn chỉ yêu cầu integer.
- Danh sách example bị shuffle nhưng consumer không phụ thuộc thứ tự.

Không nên tự động bỏ qua mọi example diff. Giá trị mẫu có thể mang ý nghĩa khi matcher equality, enum, discriminator hoặc business constant. Hãy đọc **matching rules cùng example values**, không chỉ nhìn body.

### Quy tắc review

1. Diff nào thay đổi JSON path, type, metadata hoặc matcher phải có lý do.
2. Diff chỉ thay example nên được hỏi liệu có cần thay hay chỉ là dữ liệu động.
3. Example cố định phải dễ hiểu và không chứa dữ liệu nhạy cảm.
4. Matcher phải phù hợp với behavior consumer, không quá chặt hoặc quá lỏng.
5. Consumer version và pact artifact phải gắn đúng commit.

Mục tiêu là để reviewer có thể giải thích **mỗi dòng diff thay đổi contract gì hoặc vì sao example cần thay đổi**.

## 17. Snapshot và serialization: tránh diff do format

Pact artifact là JSON. Các serializer có thể khác nhau về:

- Thứ tự property.
- Cách ghi số nguyên/số thập phân.
- Cách biểu diễn null và field bị bỏ qua.
- Format timestamp và timezone.
- Escaping ký tự.
- Cách xử lý map và collection.

Hãy giữ cấu hình serializer nhất quán giữa test và production. Nếu contract chỉ quan tâm nội dung JSON, không dựa vào thứ tự key object. Tuy nhiên, **type và value trong JSON vẫn có ý nghĩa**: 7, 7.0 và "7" không phải cùng một kiểu biểu diễn.

Đối với BigDecimal, xác định scale/rounding nếu consumer phụ thuộc. Ví dụ 12.50 và 12.5 có thể cùng giá trị số học nhưng representation khác; nếu scale là contract, phải mô tả rõ. Nếu không, tránh equality trên decimal string vô tình khóa format không cần thiết.

## 18. Fixed example và property-based/randomized testing bổ trợ nhau

Contract test cần artifact ổn định và review được; randomized/property-based test hữu ích để tìm edge cases. Hai mục tiêu này không loại trừ nhau.

| Loại test | Dữ liệu | Mục tiêu |
| --- | --- | --- |
| Consumer Pact test | Example cố định | Sinh pact tái tạo, mô tả phụ thuộc consumer. |
| Provider Pact verification | State/fixture xác định | Xác minh provider đáp ứng pact. |
| Property-based test | Nhiều giá trị sinh theo generator | Tìm lỗi logic với miền input rộng. |
| Fuzz test | Dữ liệu bất thường | Tìm parser/validation robustness issues. |
| Integration test | Fixture/broker thực trong môi trường test | Kiểm tra transport và tích hợp. |

Không biến Pact file thành một bộ dữ liệu random. Nếu một property-based test tìm ra lỗi, hãy lưu seed và input tối thiểu để tái hiện trong test logic; chỉ đưa vào pact nếu input đó thể hiện một yêu cầu tương tác consumer cần bảo vệ.

## 19. Tạo dữ liệu ví dụ theo builder có kiểm soát

Một test data builder có thể tạo object mặc định với giá trị ổn định:

~~~java
public final class OrderPlacedExamples {
    private OrderPlacedExamples() {}

    public static OrderPlacedEvent defaultEvent() {
        return new OrderPlacedEvent(
            "evt-1001",
            "OrderPlaced",
            1,
            "ORD-TEST-1001",
            "CUS-TEST-42",
            125000L,
            "VND",
            Instant.parse("2026-12-12T10:15:30Z")
        );
    }

    public static OrderPlacedEvent withAmount(long amount) {
        return new OrderPlacedEvent(
            "evt-1001",
            "OrderPlaced",
            1,
            "ORD-TEST-1001",
            "CUS-TEST-42",
            amount,
            "VND",
            Instant.parse("2026-12-12T10:15:30Z")
        );
    }
}
~~~

Không nên cho builder tự sinh random default. Một phương thức withAmount giúp test thay đúng một thuộc tính và giữ các field còn lại ổn định, làm rõ mục đích của interaction.

Nếu cần kiểm tra hai trạng thái nghiệp vụ khác nhau, hãy tạo hai fixture có tên rõ:

~~~java
OrderPlacedEvent normalOrder = OrderPlacedExamples.defaultEvent();
OrderPlacedEvent highValueOrder =
    OrderPlacedExamples.withAmount(5_000_000L);
~~~

Hai fixture có thể phục vụ hai test logic riêng. Không nhất thiết phải tạo hai pact interaction nếu consumer contract không khác; contract chỉ nên thêm interaction khi consumer có nhu cầu tương tác khác cần được bảo vệ.

## 20. Kiểm soát clock, locale và timezone trong Java/Spring

Dữ liệu thời gian và số thập phân có thể đổi theo môi trường:

- LocalDateTime.now() dùng clock hệ thống và không mang timezone.
- ZonedDateTime.now() phụ thuộc timezone mặc định nếu không chỉ định.
- NumberFormat có thể dùng dấu phẩy/chấm khác theo locale.
- Ngày tháng có thể serialize khác nếu cấu hình mapper không nhất quán.

Khuyến nghị:

1. Dùng **Instant** hoặc kiểu thời gian có timezone rõ cho timestamp tích hợp.
2. Inject **Clock** thay vì gọi trực tiếp clock hệ thống trong logic cần test.
3. Dùng UTC cho timestamp event nếu contract quy định UTC.
4. Khóa locale khi format nội dung thuộc contract.
5. Dùng ObjectMapper/configuration giống production.

Ví dụ Clock:

~~~java
@Test
void eventTimeIsDeterministic() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-12-12T10:15:30Z"),
        ZoneOffset.UTC
    );

    OrderTimestampFactory factory =
        new OrderTimestampFactory(clock);

    assertEquals(
        Instant.parse("2026-12-12T10:15:30Z"),
        factory.now()
    );
}
~~~

Đây là test logic về clock; Pact example vẫn nên được khai báo rõ, không lấy giá trị từ thời điểm chạy test.

## 21. Cố định dữ liệu nhưng không che giấu dữ liệu động

Một số trường bản chất phải động:

- ID do provider tạo.
- Timestamp xảy ra khi xử lý.
- Số lượng tồn kho thay đổi.
- Trạng thái tiến trình.
- Danh sách lỗi tùy input.

Đừng ép production code trả một giá trị cố định chỉ để pact pass. Thay vào đó:

- Cố định **input/fixture** của test.
- Dùng matcher cho **output động** theo type/format/semantics.
- Nếu output có equality requirement, cố định clock hoặc ID generator bằng dependency injection trong test.
- Kiểm tra riêng business rules có liên quan đến giá trị động.

Ví dụ provider tạo eventId UUID:

~~~text
Consumer example: evt-1001
Provider actual:  1e83f8c0-7e2a-4c2d-9c42-4f6d2e6c9d11
Matcher: UUID/string pattern
~~~

Nếu consumer chỉ lưu ID và không cần giá trị cụ thể, hai giá trị khác nhau vẫn có thể tương thích. Nếu consumer cần ID phải giữ nguyên qua một quy trình correlation, contract/behavior test cần mô tả mối quan hệ đó chứ không chỉ matcher UUID.

## 22. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Dùng Instant.now() làm Pact example | Pact diff thay đổi theo thời gian | Timestamp cố định/Clock.fixed. |
| UUID.randomUUID() trong contract builder | Artifact khác nhau mỗi lần chạy | ID ví dụ cố định, matcher theo format. |
| Copy JSON từ production | Rò rỉ PII/secret, example khó hiểu | Fixture synthetic và tối thiểu. |
| Dùng equality cho mọi field | Contract quá chặt, provider fail vì dữ liệu động | Chọn matcher theo consumer dependency. |
| Dùng type matcher cho mọi field | Contract quá lỏng, bỏ sót discriminator | Equality cho giá trị phân loại quan trọng. |
| Fixture chia sẻ và phụ thuộc thứ tự | Test flake khi chạy song song | Reset/upsert, database cô lập. |
| Random shuffle collection | Diff nhiễu và lỗi khó tái hiện | Collection fixture xác định. |
| Dùng timezone mặc định | Kết quả khác giữa máy local và CI | UTC và Clock/ZoneId rõ ràng. |
| Dùng giá trị ví dụ quá phức tạp | Review khó, không rõ field nào quan trọng | Example nhỏ, có ý nghĩa. |
| Cố định output production để test pass | Che giấu hành vi động thực tế | Cố định dependency/fixture trong test, không sửa semantics production. |

## 23. Quy trình review pact artifact

Khi một pull request thay đổi pact:

### Bước 1: xem interaction thay đổi

- Có request/response/message mới không?
- Path, method, status, header hoặc metadata có đổi không?
- Provider state có đổi điều kiện không?

### Bước 2: xem example values

- Giá trị có ổn định và có ý nghĩa không?
- Có timestamp hiện tại, random ID hoặc dữ liệu production không?
- Example có đại diện đúng kiểu và format không?

### Bước 3: xem matching rules

- Field nào cần equality?
- Field nào chỉ cần type?
- Có regex/format matcher quá rộng hoặc quá hẹp không?
- Collection có yêu cầu thứ tự không?

### Bước 4: xác định consumer impact

- Consumer code thực sự dùng field nào?
- Consumer version nào publish pact?
- Provider CI có chọn các consumer versions cần hỗ trợ không?

### Bước 5: kiểm tra tính tái tạo

- Chạy lại consumer test có tạo pact diff không đáng kể không?
- Provider state có tạo dữ liệu giống nhau không?
- Test có chạy độc lập và song song được không?

Mục tiêu là để reviewer có thể giải thích **mỗi dòng diff thay đổi contract gì hoặc vì sao example cần thay đổi**.

## 24. Tích hợp với Pact Broker và CI/CD

~~~mermaid
flowchart TD
    A["Consumer test dùng examples cố định"] --> B["Sinh pact với matchers rõ"]
    B --> C["Publish pact theo consumer version"]
    C --> D["Provider CI tải pact cần verify"]
    D --> E["Provider state dùng fixture tái lập"]
    E --> F["Verifier so khớp provider thật"]
    F --> G["Publish verification result theo provider version"]
    G --> H["can-i-deploy theo environment"]
    H --> I["Deploy khi có đủ bằng chứng"]
~~~

### Consumer CI

1. Dùng fixture/examples ổn định.
2. Chạy consumer test với client/handler thực.
3. Sinh pact artifact từ test hiện tại.
4. Publish pact gắn commit/build version và branch.
5. Review pact diff như một phần thay đổi API.

### Provider CI

1. Chọn pact của các consumer versions cần hỗ trợ.
2. Chuẩn bị provider states cô lập, xác định.
3. Chạy verifier trên provider implementation thật.
4. Dùng matching rules để cho phép giá trị động đúng phạm vi.
5. Publish verification result gắn provider version.
6. Chạy can-i-deploy trước khi deploy vào environment đích.

**Một pact ổn định không thay thế provider state ổn định.** Nếu example cố định nhưng state handler lấy dữ liệu từ database dùng chung, provider verification vẫn có thể flake. Cả hai đầu phải có dữ liệu có thể tái tạo.

## 25. Bài tập thực hành

Consumer fulfillment-service cần OrderPlaced:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "orderId": "ORD-TEST-1001",
  "occurredAt": "2026-12-12T10:15:30Z",
  "totalAmount": 125000,
  "currency": "VND"
}
~~~

### Nhiệm vụ A — phân loại example và matcher

Chọn matcher phù hợp:

| Field | Example | Gợi ý |
| --- | --- | --- |
| eventId | evt-1001 | String/UUID pattern tùy format được cam kết. |
| eventType | OrderPlaced | Equality. |
| orderId | ORD-TEST-1001 | String hoặc pattern ORD-. |
| occurredAt | Timestamp cố định | Format matcher nếu thời gian động. |
| totalAmount | 125000 | Integer; kiểm tra đơn vị/ngữ nghĩa riêng. |
| currency | VND | Equality nếu consumer chỉ hỗ trợ VND. |

### Nhiệm vụ B — tìm nguyên nhân pact diff

Build 1 sinh requestedAt bằng clock hiện tại; build 2 sinh timestamp khác. Schema và matcher không đổi. Hãy giải thích vì sao đây là nhiễu và cách sửa bằng Clock cố định hoặc example literal.

### Nhiệm vụ C — cô lập provider state

Provider state tạo SKU-123 với quantity 7. Khi chạy test lần hai, database báo duplicate key. Đề xuất upsert/reset fixture hoặc database/schema riêng; không đổi SKU example thành random mỗi lần chạy nếu contract không cần.

### Nhiệm vụ D — giá trị động

Provider tạo eventId UUID ngẫu nhiên. Consumer chỉ lưu eventId để trace, không so sánh giá trị cụ thể. Hãy giải thích vì sao example cố định vẫn phù hợp nếu matcher kiểm tra UUID format thay vì equality.

### Câu hỏi tự kiểm tra

1. Example value cố định có bắt provider trả đúng equality không?
2. Vì sao eventType thường cần equality nhưng eventId có thể dùng type/format matcher?
3. Tại sao dùng timestamp hiện tại trong pact builder làm diff khó review?
4. Dùng fixture ID cố định có thể gây vấn đề gì khi test chạy song song trên cùng database?
5. Vì sao pact ổn định vẫn có thể đi kèm provider verification không ổn định?

**Đáp án:** (1) Không; matching rule quyết định phạm vi chấp nhận. (2) Event type có thể quyết định handler, còn ID thường thay đổi theo event. (3) Artifact thay đổi theo clock dù contract không đổi. (4) Unique-key collision hoặc shared-state interference. (5) Provider state/fixture có thể phụ thuộc database, thời gian hoặc dữ liệu môi trường.

## 26. Checklist trước khi publish pact

- [ ] Example values ổn định giữa các lần chạy cùng contract.
- [ ] Không dùng random ID hoặc clock hệ thống làm example ngoài chủ ý.
- [ ] Timestamp có timezone rõ ràng và format được xác định.
- [ ] Số có type, scale, đơn vị và semantics rõ.
- [ ] Collection fixture nhỏ, thứ tự xác định nếu có ý nghĩa.
- [ ] Không dùng dữ liệu production, PII, token hoặc secret.
- [ ] Example dễ đọc, có tên gợi nghĩa.
- [ ] Matching rules phân biệt equality, type, pattern và format đúng nhu cầu.
- [ ] Field discriminator/status quan trọng không bị matcher quá lỏng.
- [ ] ID/timestamp động không bị khóa equality vô cớ.
- [ ] Consumer test dùng client/handler/decoder thật ở boundary cần bảo vệ.
- [ ] Provider state tạo fixture tái lập và idempotent.
- [ ] Test không phụ thuộc thứ tự chạy hoặc database dùng chung.
- [ ] Clock/locale/timezone/serializer được kiểm soát.
- [ ] Pact diff được review cùng matching rules.
- [ ] Pact artifact gắn đúng consumer version và branch.
- [ ] Provider verification dùng provider version có thể truy vết.
- [ ] Kết quả verification được publish lên Broker.
- [ ] can-i-deploy dùng đúng version/environment trước khi deploy.

## 27. Tổng kết

**Giá trị ví dụ cố định giúp pact artifact dễ tái tạo và review, nhưng matching rules mới quyết định provider được phép trả giá trị nào.** Example nên nhỏ, rõ nghĩa, an toàn và độc lập môi trường. Matcher phải phản ánh đúng những gì consumer thực sự phụ thuộc: equality cho discriminator hoặc constant quan trọng, type/format cho dữ liệu động và các quy tắc bổ sung khi có ràng buộc nghiệp vụ.

Vòng đời dữ liệu ổn định:

~~~text
Consumer examples cố định
    -> Pact DSL + matching rules
    -> Consumer test và pact artifact ổn định
    -> Publish theo consumer version
    -> Provider state/fixture tái lập
    -> Provider verification
    -> Publish result theo provider version
    -> can-i-deploy và rollout
~~~

Ba nguyên tắc cần nhớ:

1. **Không nhầm example với equality.** Giá trị mẫu có thể cố định trong pact trong khi provider thực được phép tạo giá trị khác theo matcher.
2. **Không để dữ liệu môi trường quyết định artifact.** Random, clock, locale, database và dữ liệu production làm giảm khả năng tái tạo và review.
3. **Không chỉ cố định consumer example.** Provider states và fixture cũng phải cô lập, xác định và có thể chạy lại.

Khi áp dụng nhất quán trong Java/Spring với Pact, Pact Broker hoặc Spring Cloud Contract, nhóm có thể review thay đổi hợp đồng rõ ràng, tái hiện lỗi đáng tin cậy và giảm những lần CI thất bại chỉ vì dữ liệu ví dụ thay đổi ngoài ý muốn.
