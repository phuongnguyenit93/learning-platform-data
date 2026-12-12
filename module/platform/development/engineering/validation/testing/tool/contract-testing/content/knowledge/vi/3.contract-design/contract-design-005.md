# Giá trị cố định, kiểu dữ liệu và ràng buộc định dạng

## 1. Mục tiêu và bối cảnh

Trong kiểm thử hợp đồng (contract testing), consumer cần diễn đạt **đặc điểm nào của thông điệp là điều kiện để tích hợp hoạt động đúng**. Ba công cụ cơ bản nhất là:

- **Giá trị cố định (equality/exact value):** giá trị thực tế phải bằng giá trị đã thỏa thuận.
- **Kiểu dữ liệu (type):** giá trị có thể thay đổi, nhưng phải giữ kiểu JSON hoặc cấu trúc mà consumer xử lý được.
- **Ràng buộc định dạng (format/pattern):** giá trị có thể thay đổi nhưng phải tuân thủ một biểu thức, cách mã hóa hoặc tiêu chuẩn biểu diễn.

Đây là một phần của **thiết kế hợp đồng** giữa các dịch vụ, không đơn thuần là cách viết assertion. Chọn quy tắc quá chặt sẽ khiến một thay đổi vô hại làm hỏng kiểm thử; chọn quy tắc quá lỏng có thể để lọt một thay đổi khiến consumer gặp lỗi khi chạy.

Xuyên suốt bài học, giả sử **checkout-service** (consumer, ứng dụng Java/Spring) gọi **inventory-service** (provider, Spring Boot) để kiểm tra tồn kho. Consumer dựa vào mã sản phẩm được trả về, số lượng tồn và thời điểm cập nhật. Ta sẽ thiết kế quy tắc, biểu diễn bằng Pact JVM và Spring Cloud Contract, rồi xét cách xác minh trong CI/CD và Pact Broker.

Sau bài học, bạn có thể giải thích và chủ động lựa chọn kiểu so khớp cho từng trường; phân biệt kiểm tra hợp đồng với xác thực nghiệp vụ; viết ví dụ kiểm thử consumer và provider; nhận diện thay đổi gây đứt gãy tích hợp.

## 2. Một payload, nhiều mức cam kết

Consumer gọi:

~~~http
GET /api/stock/SKU-123 HTTP/1.1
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

Một thiết kế hợp đồng có thể đặt kỳ vọng khác nhau trên từng phần của phản hồi:

| Thành phần | Quy tắc đề xuất | Vì sao consumer cần |
| --- | --- | --- |
| HTTP status | Cố định: 200 | Phân biệt trả kết quả thành công với luồng xử lý lỗi. |
| Content-Type | JSON | Consumer cần giải mã được phần thân. |
| sku | Cố định: "SKU-123" trong tương tác này | Đảm bảo phản hồi ứng với mã sản phẩm đã yêu cầu. |
| name | Kiểu chuỗi | Tên hiển thị có thể đổi mà không ảnh hưởng đến cách đọc dữ liệu. |
| available | Kiểu số nguyên | Consumer cần xử lý lượng tồn như số nguyên, không phải chuỗi. |
| backorder | Kiểu boolean | Consumer có nhánh xử lý theo giá trị true/false. |
| updatedAt | Chuỗi theo định dạng timestamp đã chọn | Consumer cần parse thời điểm, nhưng từng thời điểm cụ thể được phép thay đổi. |

**Giá trị ví dụ** trong file hợp đồng có thể là 12 hoặc "2026-12-10T09:00:00Z" để mock server trả dữ liệu cụ thể. Điều này **không đồng nghĩa** provider luôn phải trả đúng 12 hoặc đúng thời điểm ấy: việc so khớp phụ thuộc vào matcher khai báo cho trường đó.

### Câu hỏi trước khi chọn matcher

1. Consumer có so sánh **đúng giá trị** này để ra quyết định không?
2. Consumer chỉ cần dữ liệu đúng **kiểu** để deserialize và sử dụng không?
3. Consumer có thực sự **parse một định dạng** cụ thể (UUID, mã sản phẩm, timestamp, v.v.) không?
4. Có giá trị hợp lệ nào khác mà provider có thể trả về trong tương lai không?
5. Quy tắc định viết nhằm bảo vệ tương thích tích hợp hay chỉ đang lặp lại ví dụ test?

Hãy trả lời theo **hành vi consumer thực tế**. Hợp đồng hướng consumer khác với bản sao toàn bộ schema hoặc bộ kiểm tra mọi quy tắc nghiệp vụ của provider.

## 3. Giá trị cố định: khi đúng giá trị mới là đúng hợp đồng

Quy tắc equality yêu cầu giá trị thực nhận bằng giá trị mong đợi. Trong ví dụ trên:

~~~json
{
  "sku": "SKU-123"
}
~~~

Nếu consumer yêu cầu SKU-123 mà provider trả SKU-999, consumer có thể gắn lượng tồn cho sai mặt hàng; đây là lỗi tích hợp cần phát hiện. Ngược lại, nếu tên sản phẩm đổi từ "Bàn phím cơ" sang "Bàn phím cơ TKL", dùng equality cho trường name dễ tạo báo động giả.

Các trường hợp đáng cân nhắc equality:

- **Mã định danh có liên hệ với request:** mã đơn hàng, mã SKU hoặc tenant ID trả về phải khớp điều consumer gửi, trong một trạng thái kiểm thử xác định.
- **Giá trị phân nhánh có ý nghĩa hợp đồng:** ví dụ mã trạng thái "OUT_OF_STOCK" trong tương tác mô tả nhánh hết hàng.
- **HTTP method, mã trạng thái, đường dẫn cụ thể hoặc header quan trọng:** khi đó chính xác các giá trị ấy là điều kiện cho tương tác.
- **Hằng số nghiệp vụ được cam kết:** ví dụ chỉ hỗ trợ đơn vị "VND" trong endpoint dành riêng cho tiền Việt Nam.

Không nên đóng cứng ngẫu nhiên một UUID, timestamp, tồn kho hoặc tên hiển thị chỉ vì chúng xuất hiện trong dữ liệu mẫu. Trong thực tế, giá trị cố định đi cùng **provider state** hoặc dữ liệu fixture có kiểm soát: cùng một trạng thái kiểm thử tạo ra kết quả xác định cho đúng tương tác.

**Lưu ý về enum:** Nếu consumer hiểu đúng hai giá trị "AVAILABLE" và "UNAVAILABLE", quy tắc chỉ kiểm tra kiểu string là chưa đủ. Có thể dùng các tương tác riêng để xác nhận từng nhánh, hoặc một ràng buộc tập giá trị/regex khi công cụ hỗ trợ. Nhưng một enum đóng sẽ coi giá trị mới là thay đổi có nguy cơ phá vỡ consumer; cần xác định consumer xử lý giá trị lạ như thế nào.

## 4. Kiểu dữ liệu: cho phép dữ liệu biến thiên mà vẫn giữ cấu trúc

Với JSON, các nhóm cần phân biệt gồm **string, number, boolean, null, object và array**. Công cụ contract testing còn có các matcher chuyên biệt như integer hoặc decimal. Khi chọn type matcher, cần biết chính xác **kiểu mà thư viện matcher chấp nhận**, đặc biệt đối với number.

Ví dụ consumer đọc:

~~~java
record StockResponse(
    String sku,
    String name,
    int available,
    boolean backorder,
    java.time.OffsetDateTime updatedAt
) {}
~~~

Các thay đổi sau cần được xét riêng:

| Provider trả | Type matcher có thể bắt lỗi gì? | Điều kiện bổ sung |
| --- | --- | --- |
| available: 8 | Vẫn là số nguyên, thường hợp lệ. | Kiểm tra số không âm nếu đó là yêu cầu nghiệp vụ. |
| available: "8" | Chuyển số thành chuỗi, không còn đúng kiểu đã thỏa thuận. | Consumer có thể lỗi khi deserialize. |
| backorder: "false" | Chuyển boolean thành chuỗi. | Không được coi hai dạng này tương đương. |
| name: null | Null khác chuỗi; trường bắt buộc có thể bị lỗi. | Phải chỉ rõ tính nullable hoặc trường hợp vắng mặt. |
| name bị bỏ hẳn | Thiếu trường đã được consumer kỳ vọng. | Cần chính sách optional/default rõ ràng. |
| available: -8 | Vẫn có thể qua matcher kiểu số nguyên. | Muốn cấm số âm cần ràng buộc riêng hoặc validation nghiệp vụ. |

### Dữ liệu lồng nhau và mảng

Đối với danh sách, kiểu của chính array chưa đủ. Consumer thường còn cần **kiểu từng phần tử** và số lượng tối thiểu nếu thuật toán dựa vào việc danh sách không rỗng.

~~~json
{
  "warehouses": [
    { "code": "HCM-01", "available": 7 },
    { "code": "HN-02", "available": 5 }
  ]
}
~~~

Nếu consumer cộng tổng lượng tồn, hợp đồng nên bảo vệ cấu trúc phần tử: code là string, available là integer. Tùy nhu cầu, có thể yêu cầu ít nhất một phần tử bằng matcher mảng tương ứng; **đừng** mặc định đóng cứng đúng hai kho hoặc thứ tự kho nếu consumer không phụ thuộc vào chúng.

Phân biệt ba trạng thái **không có field**, **field là null** và **field có giá trị khác null**. Một DTO Java dùng wrapper Integer có thể nhận null, còn primitive int có thể có hành vi khác khi deserialize; lựa chọn của hợp đồng cần phản ánh cách consumer xử lý. Tương tự, mảng rỗng khác mảng thiếu. Không suy ra tính optional chỉ từ một ví dụ mà chưa xét rõ các trường hợp.

Trong một số chuẩn matching, JSON response có thể được thêm field mà không làm sai hợp đồng consumer; việc thêm field thường là thay đổi tương thích khi consumer bỏ qua dữ liệu lạ. Tuy nhiên, phải kiểm tra cấu hình deserializer, chính sách unknown properties và các quy tắc cụ thể của công cụ đang dùng trước khi kết luận an toàn.

## 5. Ràng buộc định dạng: chặt hơn kiểu, mềm hơn một hằng số

Một timestamp như "2026-12-10T09:00:00Z" là chuỗi JSON. Type matcher chỉ biết nó là string; nó không phân biệt được với "hôm qua". Nếu consumer dùng OffsetDateTime.parse, hợp đồng cần bảo vệ dạng có thể parse.

Ví dụ regex minh họa cho timestamp UTC với độ chính xác đến giây:

~~~regex
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
~~~

Regex này kiểm tra **hình dạng**; nó vẫn có thể chấp nhận tháng 99 hoặc ngày không tồn tại. Nếu giao diện thật cam kết RFC 3339 với offset bất kỳ, biểu thức chỉ cho phép hậu tố Z là **quá hẹp**. Hãy xác định rõ chuẩn thời gian, độ chính xác phần giây và offset; cần validation/parser phù hợp để kiểm tra tính hợp lệ theo lịch.

Những tình huống tương tự:

| Trường | Cam kết định dạng có thể cần | Điều không tự được bảo đảm |
| --- | --- | --- |
| traceId | UUID theo dạng chuẩn (hoặc UUID parser) | ID phải tồn tại trong hệ thống trace. |
| updatedAt | ISO 8601/RFC 3339, gồm timezone đã thỏa thuận | Thời điểm phải nằm trong quá khứ. |
| sku | Mẫu mã như SKU-[0-9]{3} | SKU có thật trong kho. |
| email | Quy tắc email được đội thống nhất | Địa chỉ có mailbox nhận thư. |
| currency | Tập mã tiền được consumer hỗ trợ | Tỷ giá/quy đổi là đúng. |

Không áp dụng regex quá phức tạp chỉ để thay thế một bộ parser đã có. Một quy tắc định dạng nên diễn đạt **cam kết liên dịch vụ**; các bất biến sâu như "available phải nhỏ hơn tổng hàng nhập" phù hợp với test nghiệp vụ ở provider hơn.

## 6. Minh họa bằng Pact JVM trên Java/Spring

Pact là hướng **consumer-driven**: consumer mô tả request sẽ gửi, response tối thiểu cần nhận và matcher áp dụng; Pact mock server kiểm tra client gọi đúng tương tác; provider verification phát lại các tương tác với dịch vụ thật để xác nhận đáp ứng hợp đồng.

Với Pact JVM, các lệnh DSL điển hình gồm:

| Pact DSL cho JSON response | Ý nghĩa |
| --- | --- |
| stringValue("sku", "SKU-123") | Giá trị string cố định, so khớp equality. |
| stringType("name", "Bàn phím cơ") | Phải là string; nội dung có thể khác ví dụ. |
| integerType("available", 12) | Phải thỏa matcher kiểu integer; 12 là ví dụ. |
| booleanType("backorder", false) | Phải là boolean; false là ví dụ. |
| stringMatcher("updatedAt", regex, example) | String phải khớp biểu thức, ví dụ dùng cho mock. |

Đoạn sau minh họa định nghĩa tương tác Pact bằng **Pact JVM DSL** (nhập các lớp Pact phù hợp với phiên bản dependencies của dự án):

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
            .stringType("name", "Bàn phím cơ")
            .integerType("available", 12)
            .booleanType("backorder", false)
            .stringMatcher(
                "updatedAt",
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                "2026-12-10T09:00:00Z"))
        .toPact();
}
~~~

Điều Pact này **cam kết**:

- Khi consumer gửi GET /api/stock/SKU-123 và provider ở trạng thái "SKU-123 có tồn kho", HTTP status phải là 200 và response phải mang JSON như hợp đồng mô tả.
- sku phải đúng "SKU-123"; name có thể khác "Bàn phím cơ"; available có thể khác 12 nhưng vẫn phải có kiểu số nguyên; backorder có thể true hoặc false.
- updatedAt phải thỏa regex nêu trên; response body cụ thể mà mock server gửi lại cho test consumer sử dụng các **giá trị ví dụ**.

Một test consumer nên **gọi client thật của ứng dụng** qua Pact mock server và khẳng định client diễn giải đúng phản hồi:

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class CheckoutInventoryPactTest {
    // Đặt phương thức @Pact stockPact(...) ở đây.

    @Test
    @PactTestFor(pactMethod = "stockPact")
    void checkoutDocDuocTonKho(MockServer mockServer) {
        // InventoryClient là client HTTP thực của checkout-service.
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockResponse stock = client.getStock("SKU-123");

        assertEquals("SKU-123", stock.sku());
        assertEquals(12, stock.available());
        assertNotNull(stock.updatedAt());
    }
}
~~~

Ở đây, kiểm tra available == 12 xác nhận **consumer xử lý đúng dữ liệu mẫu của mock**. Nó **không tạo thêm** yêu cầu rằng provider thật lúc nào cũng trả 12. Tương tác Pact của test cần được sinh/publish cùng phiên bản consumer để provider có thể verify.

### Xác minh ở provider

Đối với provider Spring Boot, một test Pact JUnit 5 có thể nạp hợp đồng từ Pact Broker, khởi tạo trạng thái dữ liệu rồi xác minh các tương tác:

~~~java
@Provider("inventory-service")
@PactBroker(url = "https://pact-broker.example.internal")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    @LocalServerPort
    int port;

    @Autowired
    StockRepository stockRepository;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-123 có tồn kho")
    void sku123CoTonKho() {
        stockRepository.deleteAll();
        stockRepository.save(
            new StockEntity("SKU-123", "Bàn phím cơ", 12, false,
                Instant.parse("2026-12-10T09:00:00Z")));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là **khung tích hợp**: StockRepository, StockEntity, cấu hình database và import do ứng dụng cung cấp. Chọn Pact JVM/Spring Boot/JUnit tương thích trong dự án. Nếu provider dùng DB thật của môi trường test, hãy cô lập fixture, tránh xóa dữ liệu dùng chung và tránh để trạng thái của interaction này ảnh hưởng interaction khác. Có thể dùng transaction, database dành riêng cho test hoặc phương pháp reset dữ liệu xác định.

Provider state bảo đảm dữ liệu để kiểm tra được thiết lập rõ; verification đánh giá **response của provider theo các matcher trong pact**. Đừng nhầm bước này với consumer test chạy trên mock server: cả hai đều cần thiết để chứng minh hai phía đáp ứng cùng tương tác.

## 7. Cùng ý tưởng với Spring Cloud Contract

**Spring Cloud Contract (SCC)** cũng biểu diễn request/response và sinh test phía provider, đồng thời có thể sinh stub cho consumer hoặc test tích hợp phụ thuộc. DSL Groovy hỗ trợ matcher trên các đường dẫn JSON.

Ví dụ contract đặt trong vị trí contracts mà dự án cấu hình:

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

Trong SCC, **body** đưa ra ví dụ cụ thể để sinh test/stub; **bodyMatchers** diễn đạt những giá trị nào được phép biến thiên khi xác minh provider. Các matcher của request và response có thể khác nhau: cần khai báo theo đúng hướng xác minh và đúng DSL/phiên bản SCC đang sử dụng.

| Câu hỏi | Pact JVM | Spring Cloud Contract |
| --- | --- | --- |
| Ai thường tạo contract? | Consumer mô tả tương tác từ nhu cầu tích hợp. | Thường quản lý contract trong quy trình provider hoặc kho hợp đồng dùng chung. |
| Diễn đạt equality/type/regex ở đâu? | Matcher trong Pact DSL và matching rules của pact. | Body matchers, request matchers trong Groovy DSL. |
| Consumer kiểm thử bằng gì? | Pact mock server. | Stub được sinh, thường chạy với WireMock/Stub Runner. |
| Provider xác minh bằng gì? | Pact provider verification với provider states. | Test được sinh từ contract rồi chạy trên provider. |
| Quản lý tương thích triển khai? | Pact Broker lưu hợp đồng và kết quả verification. | Dùng version của contract/stub và quy trình kiểm thử, phát hành tương ứng. |

Hai hệ sinh thái có quy trình và cú pháp khác nhau; **không** giả định có thể dán nguyên Matcher Pact vào SCC hay ngược lại. Về tư duy, cả hai đều đòi hỏi trả lời rõ: trường nào cố định, trường nào đúng kiểu, trường nào cần đúng định dạng.

## 8. Tránh chặt quá hoặc lỏng quá

Một lỗi phổ biến là dùng dữ liệu ví dụ làm toàn bộ điều kiện hợp đồng:

~~~json
{
  "name": "Bàn phím cơ",
  "available": 12,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

Nếu cả ba trường đều so khớp equality, việc đổi tên hiển thị, bán một sản phẩm hoặc thay timestamp có thể làm provider verification thất bại dù consumer vẫn hoạt động bình thường. Ngược lại, đặt matcher stringType cho tất cả (kể cả sku và updatedAt) sẽ bỏ qua phản hồi sai SKU và timestamp không thể parse.

### Ma trận thay đổi

Giả sử contract sử dụng matcher ở phần 2:

| Thay đổi provider | Dự kiến | Lý do |
| --- | --- | --- |
| name đổi thành "Bàn phím cơ TKL" | Qua matcher | Vẫn là string, consumer không phụ thuộc nội dung tên. |
| available từ 12 thành 7 | Qua matcher | Vẫn là integer; dữ liệu tồn kho được phép biến thiên. |
| available thành "7" | Trượt matcher | Đổi kiểu JSON gây rủi ro deserialize. |
| sku thành "SKU-999" | Trượt matcher | Không còn đúng sản phẩm được yêu cầu. |
| updatedAt thành "10/12/2026" | Trượt matcher | Không phù hợp định dạng đã cam kết. |
| updatedAt thành "2026-99-99T09:00:00Z" | Có thể qua regex minh họa | Regex kiểm tra mẫu chữ, không xác thực ngày lịch. |
| Thêm field category vào response | Thường vẫn tương thích | Nếu matcher cho response không cấm và consumer chấp nhận unknown fields. |
| Bỏ field backorder | Trượt matcher nếu field bắt buộc | Consumer đang mong đợi field này. |

Đặc biệt, **type matcher không thay thế kiểm tra miền giá trị**: số nguyên không đồng nghĩa số không âm; string không đồng nghĩa giá trị enum được hỗ trợ; timestamp có format đúng không đồng nghĩa thời điểm nghiệp vụ hợp lệ.

### Kiểu và định dạng trong request

Response là thứ provider trả cho consumer, còn request là thứ provider **phải tiếp nhận** từ consumer. Một request như POST /reservations có quantity integer và idempotencyKey là UUID nên được kiểm tra theo hợp đồng; tuy nhiên:

- Nếu consumer luôn gửi quantity = 1 trong một tương tác cụ thể, đừng tự động suy ra provider phải hỗ trợ mọi integer trong mọi trạng thái.
- Nếu URL có ID thay đổi, có thể dùng path matcher hoặc tham số hóa khi DSL/phiên bản hỗ trợ, thay vì khóa mọi request vào một ID thử nghiệm.
- Nếu provider chỉ nhận một tập định dạng nhất định, contract phải phản ánh đúng tập hợp dữ liệu mà consumer thật sự gửi.

Các quy tắc request thường cần chính xác hơn để phát hiện khi consumer bắt đầu gửi request mà provider không hiểu. Cần hiểu **hướng matching và cấu hình cụ thể** của Pact/SCC trước khi nới matcher.

## 9. Quản lý phiên bản hợp đồng và CI/CD

Hợp đồng chỉ giúp tránh thay đổi phá vỡ tích hợp khi nó được chạy và truy xuất cùng phiên bản ứng dụng liên quan.

Một quy trình khả thi với Pact:

1. **Consumer CI:** chạy consumer Pact test, sinh pact artifact, publish pact cùng version/commit và branch của checkout-service lên Pact Broker.
2. **Provider CI:** lấy các pact liên quan từ broker, chuẩn bị provider states, chạy verification trên inventory-service và publish kết quả cùng version/branch provider.
3. **Deployment gate:** kiểm tra khả năng triển khai bằng Pact Broker can-i-deploy cho phiên bản ứng dụng vào môi trường đích, dựa trên ma trận verification. Khi đạt, triển khai rồi ghi nhận phiên bản đã triển khai theo quy trình của broker.
4. **Giám sát thay đổi:** khi thêm field, đổi kiểu, bỏ field hoặc đổi định dạng, cập nhật hợp đồng xuất phát từ nhu cầu consumer; xác minh trước khi phát hành thay đổi provider.

Ví dụ logic cổng triển khai:

~~~text
checkout-service vA  --publish pact-->  Pact Broker
inventory-service vB --verify pact-->  Pact Broker (verification result)
checkout-service vA  --can-i-deploy--> môi trường staging?
~~~

Lưu ý **version của pacticipant** thường là phiên bản build/commit để định danh chính xác nội dung đã kiểm thử; nó không phải tên của mỗi matcher hay schema version. Một kết quả verification của provider vB không tự động chứng minh một provider vC mới vẫn tương thích: cần xác minh theo phiên bản và cấu hình triển khai thực tế.

Với Spring Cloud Contract, thực hiện cổng chất lượng tương đương bằng test provider được sinh từ contract, version artifact chứa stub/contract và test consumer dùng đúng bản stub. Việc kiểm soát tính tương thích cần một quy trình phát hành rõ ràng, dù không dùng Pact Broker.

Không đưa dữ liệu thật, token hoặc thông tin khách hàng vào pact artifact hay fixture được publish. Sử dụng dữ liệu giả ổn định, định danh chuyên cho test và cô lập dữ liệu giữa các tương tác.

## 10. Quy trình tự thiết kế một hợp đồng

Khi gặp một endpoint mới, áp dụng trình tự:

1. **Ghi hành vi phụ thuộc của consumer.** Ví dụ: phải biết SKU được trả là SKU yêu cầu, đọc available như integer và parse updatedAt.
2. **Lập bảng theo từng trường.** Đánh dấu equality, type, format hoặc tập giá trị/điều kiện bổ sung; ghi ngắn lý do.
3. **Chọn ví dụ hợp lệ nhưng không nhầm ví dụ với matcher.** Ví dụ 12 để kiểm thử mapping, integerType để xác minh provider.
4. **Xử lý null, field thiếu, mảng rỗng và field mới.** Đừng để các tình huống này chỉ được quyết định bởi hành vi tình cờ của deserializer.
5. **Tạo provider state rõ ràng.** Thiết lập dữ liệu test sao cho tương tác lặp lại được và không phụ thuộc thứ tự chạy.
6. **Chạy hai phía trong CI.** Consumer test xác nhận client dùng được mock; provider verification xác nhận provider đáp ứng hợp đồng.
7. **Đánh giá thay đổi bằng góc nhìn tương thích.** Nếu matcher mới chặt hơn, cần xác định consumer có thực sự cần yêu cầu ấy không; nếu matcher lỏng hơn, cần đảm bảo không bỏ lọt lỗi consumer không xử lý được.

### Bài tập tình huống

Provider payment-service trả:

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

Consumer order-service chỉ công nhận thanh toán cho orderId đã gửi, xử lý hai trạng thái "PAID"/"DECLINED", hiển thị số tiền VND và parse processedAt.

Thử xác định matcher cho mỗi trường, rồi so sánh với phương án:

| Trường | Matcher gợi ý | Điều kiện |
| --- | --- | --- |
| paymentId | Format UUID | Được thay đổi theo mỗi lần thanh toán; dùng UUID parser nếu cần xác nhận cú pháp đầy đủ. |
| orderId | Equality với "ORD-508" trong tương tác này | Phản hồi phải ứng với đơn hàng được hỏi. |
| status | Tập giá trị được hỗ trợ hoặc tương tác riêng cho từng trạng thái | Không chỉ kiểm tra string; consumer không hiểu trạng thái mới. |
| amount | Kiểu số phù hợp cách biểu diễn tiền | Nếu chỉ chấp nhận số tiền không âm, thêm validation ở lớp tương ứng; tránh dùng float cho tính toán tiền. |
| currency | Equality "VND" | Consumer chỉ có luồng hiển thị VND. |
| processedAt | Format timestamp có múi giờ | Consumer parse được, nhưng thời điểm có thể biến thiên. |

Thử lần lượt đổi status thành "REFUNDED", amount thành "259000" và processedAt thành "yesterday". Mỗi thay đổi giúp kiểm chứng matcher đang bảo vệ điều consumer thật sự phụ thuộc hay chỉ đang kiểm tra dữ liệu mẫu.

## 11. Ghi nhớ

Một hợp đồng tốt cố định **đúng những gì consumer cần ổn định**, cho phép biến thiên ở những giá trị tự nhiên sẽ thay đổi, và ràng buộc định dạng ở những trường cần được parse. Equality bảo vệ ý nghĩa chính xác của một tương tác; type bảo vệ khả năng xử lý cấu trúc; format bảo vệ cú pháp mà consumer đã cam kết hiểu.

Pact và Spring Cloud Contract giúp biến các quyết định ấy thành kiểm thử chạy tự động. Giá trị mẫu phục vụ mock/stub; matcher mới là thứ diễn đạt điều kiện xác minh. Kết hợp consumer test, provider verification, dữ liệu test cô lập và kiểm tra phiên bản trước triển khai để phát hiện sự thay đổi phá vỡ tích hợp.
