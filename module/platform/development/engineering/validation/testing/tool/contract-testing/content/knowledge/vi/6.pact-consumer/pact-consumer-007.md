# Khẳng định dữ liệu client đã đọc từ phản hồi

## 1. Mục tiêu: không chỉ nhận được HTTP 200, mà phải đọc đúng dữ liệu

Trong kiểm thử hợp đồng hướng consumer (*consumer-driven contract testing*), một test có thể cấu hình Pact Mock Server trả JSON hoàn toàn hợp lệ nhưng vẫn chưa chứng minh được ứng dụng sử dụng JSON đó đúng cách. HTTP client có thể gửi đúng request, nhận `200 OK`, nhưng:

- Không ánh xạ được `available` vào DTO do tên trường Java bị đổi.
- Đọc `quantity` thành `0` vì trường bị thiếu mà code dùng kiểu nguyên thủy có giá trị mặc định.
- Bỏ qua `currency` và xử lý sai số tiền.
- Nhầm `200` với danh sách rỗng thành không tìm thấy tài nguyên.
- Nuốt lỗi parse rồi trả một đối tượng có giá trị mặc định, khiến nghiệp vụ quyết định sai.

Do đó, bài consumer Pact không nên dừng ở “mock trả response như đã khai báo” hay “test không ném exception”. Nó phải **gọi đúng HTTP client mà ứng dụng dùng**, nhận kết quả đã được giải mã hoặc chuyển đổi và **khẳng định (*assert*) những trường và hành vi mà consumer thật sự phụ thuộc**.

Bài thuộc phần **Pact consumer** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Bối cảnh thực hành là Java/Spring với Pact JVM, Pact Broker và Spring Cloud Contract; trọng tâm ở đây là cách viết assertion hiệu quả trong consumer test, còn xác minh provider thật và quản lý hợp đồng theo phiên bản là những mắt xích tiếp theo của cùng quy trình.

### Phân biệt ba câu hỏi khi một consumer test chạy

| Câu hỏi | Ai/điều gì chứng minh? | Ví dụ |
|---|---|---|
| Consumer có gửi request đúng giao ước không? | Pact Mock Server và cơ chế đối chiếu interaction | Client thực sự gửi `GET /v1/inventory/SKU-42` |
| Consumer có đọc/giải mã response không? | Mã HTTP client/JSON mapper được test gọi thực tế | JSON `quantity: 5` trở thành thuộc tính Java `quantity=5` |
| Consumer có sử dụng dữ liệu đúng ý nghĩa không? | Assertion trên kết quả client hoặc hành vi tầng sử dụng client | `available=true`, `quantity=5` dẫn đến `canOrder=true` |

Ba câu hỏi bổ sung cho nhau. Pact kiểm tra request/response ở ranh giới, còn assertion của JUnit buộc code consumer phải **thực sự sử dụng** kết quả từ ranh giới đó.

## 2. Một ví dụ nhất quán: order-service đọc tồn kho

Giả sử `order-service` cần quyết định một SKU có thể được thêm vào đơn hàng không. `inventory-service` là provider, công bố endpoint:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Hai bên thống nhất sơ bộ:

- `sku` là mã SKU được truy vấn.
- `available` là boolean do provider trả về.
- `quantity` là JSON number với ngữ nghĩa số nguyên không âm.
- Consumer chỉ cho phép đặt hàng khi provider báo `available=true` và `quantity > 0`.

Để kiểm tra **dữ liệu đã được client đọc**, test nên assert kết quả có thật sau lời gọi HTTP, không tạo trước DTO bằng `new InventoryDto(...)` rồi assert đối tượng do chính test dựng.

### Đường đi của dữ liệu

~~~mermaid
flowchart TD
    A["Pact DSL định nghĩa response mẫu"] --> B["Pact Mock Server"]
    C["JUnit gọi InventoryClient thật"] --> D["HTTP GET từ mã consumer"]
    D --> B
    B --> E["JSON response"]
    E --> F["Spring RestClient + JSON deserializer"]
    F --> G["InventoryDto: sku, available, quantity"]
    G --> H["Logic ánh xạ thành InventoryView"]
    H --> I["JUnit assertEquals / assertTrue / assertFalse"]
    D --> J["Pact kiểm tra request có khớp interaction"]
~~~

Điểm quan trọng nằm ở mũi tên **JSON → DTO → kết quả nghiệp vụ**. Một assertion viết trực tiếp trên JSON mẫu trong test không đi qua hai bước đó, nên không bảo vệ được quá trình ánh xạ và xử lý của consumer.

## 3. Chuẩn bị client Java/Spring đủ đơn giản để kiểm thử

Ví dụ sau sử dụng Java record và Spring `RestClient` (Spring Framework 6.1 trở lên). Nếu dự án dùng `WebClient`, `RestTemplate` hoặc Feign, nguyên tắc tương tự: test phải gọi code client thật và chỉ thay địa chỉ provider bằng địa chỉ Pact Mock Server.

### DTO đọc dữ liệu từ JSON

~~~java
// DTO mô tả dữ liệu ở ranh giới HTTP.
record InventoryDto(
    String sku,
    Boolean available,
    Integer quantity
) {}

// Kết quả mà phần đặt hàng thực sự sử dụng.
record InventoryView(
    String sku,
    boolean canOrder,
    int availableQuantity
) {}
~~~

Trong DTO, dùng `Boolean` và `Integer` thay vì `boolean` và `int` để có thể nhận biết field thiếu hoặc `null` trong phản hồi. Nếu dùng kiểu nguyên thủy, tùy cơ chế ánh xạ, trường thiếu có thể trở thành `false` hoặc `0` và che khuất một response không đúng kỳ vọng. Trường hợp field là bắt buộc, code client cần kiểm tra rõ.

### Client gọi HTTP và chuyển đổi dữ liệu

~~~java
import org.springframework.web.client.RestClient;

final class InventoryClient {
    private final RestClient http;

    InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    InventoryView lookup(String sku) {
        InventoryDto dto = http.get()
            .uri("/v1/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryDto.class);

        if (dto == null ||
            dto.sku() == null ||
            dto.available() == null ||
            dto.quantity() == null) {
            throw new IllegalStateException("Incomplete inventory response");
        }
        if (dto.quantity() < 0) {
            throw new IllegalStateException("Negative inventory quantity");
        }

        boolean canOrder = dto.available() && dto.quantity() > 0;
        return new InventoryView(dto.sku(), canOrder, dto.quantity());
    }
}
~~~

Đây là client minh họa; code dự án cần dependency Spring Web, JSON converter (thường là Jackson) và cấu hình thích hợp. Phương thức `lookup()` **không dựng kết quả cố định**. Nó thực hiện HTTP, giải mã `InventoryDto` rồi tạo `InventoryView` theo logic mà consumer sử dụng.

Vì `baseUrl` nhận từ constructor, bài test có thể trỏ client đến Mock Server mà không phải sửa mã production hoặc gọi `inventory-service` đang chạy thật. Trong Spring, cũng có thể inject base URL hoặc inject `RestClient.Builder` qua cấu hình; điều cần bảo đảm là **test vẫn đi qua cùng logic client**.

## 4. Định nghĩa Pact interaction để tạo response mẫu

Pact JVM consumer DSL mô tả request mong đợi và response mà Mock Server trả về. Ví dụ:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 is available with five units")
        .uponReceiving("a lookup for available SKU-42")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

Đoạn này mô tả response **đủ để client đọc**. `.integerType("quantity", 5)` chọn giá trị ví dụ `5` và thường thiết lập matcher kiểm tra **kiểu số nguyên**; điều đó khác yêu cầu provider phải trả **chính xác 5** ở mọi lần verification. Nếu tính chính xác của số 5 là điều kiện hợp đồng cho provider state này, hãy chọn matcher/expectation chính xác phù hợp với Pact JVM version hoặc bổ sung bài kiểm thử provider kiểm tra trạng thái nghiệp vụ. **Assertion `quantity == 5` ở consumer test xác minh client đọc đúng response mẫu; nó không tự biến matcher kiểu bên provider thành kiểm tra giá trị bằng 5.**

Các mảnh ghép trong interaction:

- `given(...)` đặt tên provider state mà phía provider phải chuẩn bị khi verification; Mock Server không cần database thật.
- `uponReceiving(...)` mô tả tình huống để người đọc báo cáo nhận ra tương tác.
- `method(...)` và `path(...)` bảo vệ request consumer thật gửi.
- `willRespondWith()` mô tả response mẫu và kỳ vọng của hợp đồng.

Pact DSL tự kiểm tra request mà Mock Server nhận; nhưng **chính test method** cần khẳng định client đã đọc và sử dụng đúng dữ liệu sau khi gọi.

## 5. Viết assertion trên dữ liệu mà client trả về

Với Pact JVM + JUnit 5, một lớp test có thể dùng extension consumer. Đoạn minh họa dưới đây sử dụng interaction `availableInventory` ở trên và client vừa định nghĩa:

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryClientPactTest {

    // Khai báo @Pact availableInventory(...) tại đây.

    @Test
    @PactTestFor(pactMethod = "availableInventory")
    void readsAndInterpretsAvailableInventory(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        // Gọi qua HTTP client thật, không tạo DTO bằng tay.
        InventoryView view = client.lookup("SKU-42");

        assertAll("Inventory fields consumed by order-service",
            () -> assertEquals("SKU-42", view.sku()),
            () -> assertEquals(5, view.availableQuantity()),
            () -> assertTrue(view.canOrder())
        );
    }
}
~~~

Đây là cấu trúc JUnit 5 minh họa; cần thêm import, dependency Pact JVM consumer/JUnit 5 và lựa chọn Pact specification tương thích với phiên bản dự án. Ở một số phiên bản, annotation/configuration cần đặt theo hướng dẫn của chính Pact JVM. Không có bước provider verification trong lớp này: test chỉ chạy consumer với mock.

**Vì sao ba assertion đều có ý nghĩa?**

1. `assertEquals("SKU-42", view.sku())` kiểm tra mã SKU không bị ánh xạ nhầm hoặc mất khi chuyển đổi.
2. `assertEquals(5, view.availableQuantity())` chứng minh giá trị số từ JSON đã đi qua deserializer và client.
3. `assertTrue(view.canOrder())` chứng minh consumer kết hợp `available` và `quantity` thành quyết định nghiệp vụ đúng.

Nếu viết chỉ:

~~~java
assertNotNull(client.lookup("SKU-42"));
~~~

test có thể xanh ngay cả khi `availableQuantity` bị map thành `0` và `canOrder=false`. Nó chứng minh đối tượng tồn tại nhưng không chứng minh **dữ liệu nào đã được đọc**.

### Khác biệt giữa assert dữ liệu và assert dữ liệu giả lập

Không có giá trị kiểm tra tích hợp nếu test viết:

~~~java
// PHẢN VÍ DỤ: không gửi HTTP request và không đi qua deserializer.
InventoryDto fake = new InventoryDto("SKU-42", true, 5);
assertEquals(5, fake.quantity());
~~~

Đoạn này chỉ xác nhận dữ liệu mà chính test vừa tạo. Nó có thể là ví dụ unit test cho một phép chuyển đổi thuần túy, nhưng không phải bằng chứng rằng `InventoryClient` đã đọc phản hồi HTTP đúng. Muốn kiểm tra contract consumer, phải thực hiện `client.lookup(...)` với Mock Server.

## 6. Assert nhánh hết hàng, không chỉ nhánh thành công có hàng

Một client có thể hoạt động đúng khi `available=true` nhưng sai khi `available=false`. Vì vậy, nếu consumer dùng hai nhánh này, hãy định nghĩa hai interaction với provider state và response khác nhau.

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact outOfStockInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-EMPTY exists with zero units")
        .uponReceiving("a lookup for SKU-EMPTY")
        .method("GET")
        .path("/v1/inventory/SKU-EMPTY")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-EMPTY")
            .booleanValue("available", false)
            .integerType("quantity", 0))
        .toPact();
}

@Test
@PactTestFor(pactMethod = "outOfStockInventory")
void readsOutOfStockStatus(MockServer mockServer) {
    InventoryClient client = new InventoryClient(mockServer.getUrl());

    InventoryView view = client.lookup("SKU-EMPTY");

    assertAll(
        () -> assertEquals("SKU-EMPTY", view.sku()),
        () -> assertEquals(0, view.availableQuantity()),
        () -> assertFalse(view.canOrder())
    );
}
~~~

Phần `@Pact` và test method trên thuộc **cùng lớp test có Pact extension** như ở mục trước. Mục đích không phải tăng số lượng interaction bằng mọi giá mà là bảo vệ **hai nhánh xử lý mà consumer thực sự sử dụng**.

Một lỗi tinh vi là viết:

~~~java
boolean canOrder = dto.quantity() >= 0; // SAI: 0 vẫn có thể đặt hàng.
~~~

Test cho SKU còn hàng (`5`) vẫn xanh, nhưng test cho SKU hết hàng (`0`) sẽ thất bại ở `assertFalse(view.canOrder())`. Đây là lợi ích của assertion trên **kết quả đã được consumer diễn giải**, không chỉ trên status `200` của response.

### Một ca cần cân nhắc: dữ liệu không nhất quán

Giả sử provider trả `{"available":true,"quantity":0}`. Consumer nên xử lý thế nào? Có thể từ chối đặt hàng như client minh họa (vì quantity không dương), báo dữ liệu không nhất quán hoặc áp dụng quy tắc khác. Quyết định thuộc hợp đồng nghiệp vụ giữa hai nhóm. Không được mặc định rằng Pact sẽ tự phát hiện mâu thuẫn này khi matcher chỉ kiểm tra kiểu dữ liệu.

Nếu hệ thống cam kết `available=true` khi và chỉ khi `quantity>0`, cần có kiểm thử nghiệp vụ phía provider để bảo vệ quan hệ đó; consumer test cũng nên xác định hành vi an toàn khi nhận tổ hợp bất ngờ.

## 7. Khẳng định dữ liệu đã parse, không chỉ status và response thô

Có ba cách test thường bị đánh đồng:

~~~java
// (A) Chỉ assert status của response HTTP.
assertEquals(200, rawResponse.statusCode());

// (B) Chỉ assert body mẫu được khai báo trong test.
assertTrue(expectedJson.contains("\"quantity\": 5"));

// (C) Assert giá trị do mã client thực sự trả về.
InventoryView view = client.lookup("SKU-42");
assertEquals(5, view.availableQuantity());
assertTrue(view.canOrder());
~~~

Trường hợp (A) không đảm bảo JSON đã được giải mã; (B) không cần chạy client và có thể chỉ kiểm tra literal do test tự viết. Trường hợp (C) đi qua đường xử lý thực tế và cho tín hiệu đúng mục tiêu của bài.

Điều đó **không có nghĩa** luôn phải assert mọi field của DTO. Chỉ cần khẳng định những trường consumer dùng hoặc cần để giữ một quy tắc ở ranh giới.

| Field trong response | Consumer có dùng không? | Assertion phù hợp |
|---|---|---|
| `sku` | Có, để biết kết quả tương ứng SKU nào | Kiểm tra SKU đúng hoặc định dạng cần thiết |
| `quantity` | Có, để quyết định số lượng đặt được | Kiểm tra giá trị đọc được và nhánh xử lý |
| `available` | Có, điều khiển trạng thái đặt hàng | Kiểm tra hành vi `canOrder` tương ứng |
| `requestId` | Chỉ chuyển tiếp vào log | Có thể kiểm tra không rỗng/đúng định dạng nếu thực sự được dùng |
| `internalWarehouseRowId` | Không | Không cần đưa vào hợp đồng hoặc assert |

**Tối thiểu nhưng đúng chỗ:** một assertion mạnh về hành vi tiêu dùng có giá trị hơn nhiều assertion trên các trường không ảnh hưởng ứng dụng.

## 8. Lỗi ánh xạ dữ liệu: những sai sót assertion phải phát hiện

### 8.1. Đổi tên field trong JSON nhưng client vẫn đọc tên cũ

Giả sử provider có response:

~~~json
{
  "sku": "SKU-42",
  "inStock": true,
  "quantity": 5
}
~~~

Trong khi DTO vẫn khai báo `available`. Nếu client không có mapping cho `inStock`, trường `available` có thể thành `null`; client minh họa sẽ báo lỗi thiếu dữ liệu. Nếu dùng boolean nguyên thủy, field này có thể bị hiểu thành `false`, khiến consumer từ chối đặt hàng dù provider cho biết còn hàng.

Test khẳng định `canOrder=true` trên response có field `available` giúp bảo vệ code client khi **client tự refactor DTO**. Provider verification dựa trên hợp đồng có trường `available` sẽ giúp phát hiện khi **provider đổi schema**. Hai phía có vai trò khác nhau, không thể thay thế cho nhau.

### 8.2. Giá trị JSON number bị đọc thành string

~~~json
{"quantity": "5"}
~~~

Đây là khác biệt kiểu so với `{"quantity": 5}`. Một số mapper có thể ép chuỗi số thành integer theo cấu hình; không nên lấy việc parse thành công làm bằng chứng kiểu hợp đồng vẫn đúng. Pact matcher phía provider cần bảo vệ kiểu dữ liệu như đã thống nhất. Consumer assertion cần bảo vệ **giá trị mà code sử dụng**, và test validation/serialization có thể bảo vệ quy tắc strict parsing nếu ứng dụng yêu cầu.

### 8.3. `null`, field bị thiếu và giá trị 0

~~~json
{"sku": "SKU-42", "available": true, "quantity": 0}
~~~

~~~json
{"sku": "SKU-42", "available": true, "quantity": null}
~~~

~~~json
{"sku": "SKU-42", "available": true}
~~~

Ba response không có cùng ý nghĩa. Một quantity bằng `0` có thể là tồn kho trống hợp lệ; `null` và field thiếu có thể là lỗi dữ liệu nếu hợp đồng yêu cầu trường bắt buộc. Dùng DTO wrapper và validation explicit giúp consumer không âm thầm chuyển tình huống sai thành `quantity=0`.

Những bài test bổ sung cho client có thể đưa response thiếu/null vào mock/component test để xác nhận hành vi an toàn, nhưng không nên tùy tiện tạo các Pact interaction không đại diện cho giao ước mà provider đã cam kết.

## 9. Assert trường hợp danh sách rỗng và cấu trúc lồng nhau

Không chỉ DTO đơn mới cần được đọc đúng. Với API trả tập hợp, consumer cần phân biệt mảng rỗng với danh sách không được parse:

~~~http
GET /v1/inventory?warehouse=WH-EMPTY HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "total": 0
}
~~~

Giả sử client trả:

~~~java
record InventoryList(List<InventoryView> items, int total) {}
~~~

Test cần khẳng định **đối tượng thực tế đã được client đọc**:

~~~java
InventoryList list = client.listByWarehouse("WH-EMPTY");

assertAll(
    () -> assertNotNull(list.items()),
    () -> assertTrue(list.items().isEmpty()),
    () -> assertEquals(0, list.total())
);
~~~

`client.listByWarehouse(...)` là **phương thức bổ sung giả định** cần được triển khai và gọi qua Pact interaction tương ứng; đoạn trên minh họa assertion, không phải mã hoàn chỉnh chạy với `InventoryClient` chỉ có `lookup()` ở mục 3.

Với danh sách có dữ liệu, nên khẳng định phần tử consumer cần:

~~~java
InventoryList list = client.listByWarehouse("WH-HN");

assertEquals(1, list.items().size());
InventoryView first = list.items().get(0);
assertEquals("SKU-42", first.sku());
assertEquals(5, first.availableQuantity());
~~~

Nếu thứ tự phần tử **không** được API bảo đảm và consumer cũng không phụ thuộc vào thứ tự, tránh viết assertion “phần tử đầu tiên bắt buộc là SKU-42”. Thay bằng phép tìm theo SKU hoặc so sánh tập giá trị. Nếu thứ tự là giao ước nghiệp vụ, hãy mô tả và kiểm tra rõ.

### Với object lồng nhau

Giả sử response chứa `warehouse.id` và `inventory.quantity`. Assertion nên đi qua DTO lồng nhau hoặc domain model đã được client chuyển đổi. Chỉ kiểm tra chuỗi JSON thô có `"quantity"` không chứng minh client đọc đúng quan hệ giữa warehouse và quantity; trường có thể nằm ở một nhánh khác hoặc sai kiểu.

## 10. Kiểm tra lỗi có ý nghĩa với consumer

Client không chỉ đọc phản hồi `2xx`. Nếu hệ thống cần phân biệt `SKU_NOT_FOUND`, `INSUFFICIENT_STOCK` hoặc một lỗi khác, bài test phải kiểm tra **cách client chuyển response lỗi thành kết quả mà tầng gọi hiểu được**.

Ví dụ thỏa thuận cho SKU không tồn tại:

~~~http
GET /v1/inventory/UNKNOWN HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "SKU does not exist"
}
~~~

Với Spring `RestClient.retrieve()`, nếu không cấu hình cách xử lý riêng, status `4xx/5xx` thường làm phát sinh exception. Consumer có thể chọn:

- Chuyển `404 + SKU_NOT_FOUND` thành kết quả domain `NotFound`.
- Ném exception chuyên biệt chứa error code để tầng nghiệp vụ xử lý.
- Dùng một kiểu kết quả tổng quát có nhánh success/error.

Lựa chọn nào cũng phải có assertion tương ứng. Một mẫu assertion theo **API client giả định** `lookupOutcome()`:

~~~java
// Giả sử lookupOutcome() trả một sealed/domain result thay vì ném exception.
InventoryOutcome outcome = client.lookupOutcome("UNKNOWN");

assertInstanceOf(InventoryOutcome.NotFound.class, outcome);
InventoryOutcome.NotFound missing =
    (InventoryOutcome.NotFound) outcome;
assertEquals("SKU_NOT_FOUND", missing.errorCode());
~~~

Đoạn này **không dùng trực tiếp `InventoryClient.lookup()` ở mục 3**; đó là phương án thiết kế client khi muốn đọc error body. Muốn chạy, cần hiện thực `InventoryOutcome`, `lookupOutcome()` và Pact interaction `404` tương ứng. Mục đích là minh họa đúng loại assertion: kiểm tra **kết quả diễn giải bởi consumer**, không chỉ kiểm tra rằng Mock Server đã được cấu hình trả `404`.

Nếu ứng dụng thật chọn cách ném exception, hãy assert đúng loại exception và thông tin nghiệp vụ mà ứng dụng cung cấp. `assertThrows(Exception.class, ...)` quá rộng: nó có thể xanh cả khi client ném lỗi parse hoặc lỗi URL thay vì lỗi không tìm thấy mà người dùng cần xử lý.

## 11. Tiền tệ và độ chính xác: assertion cần tương ứng kiểu dữ liệu

Giả sử provider giá trả:

~~~json
{
  "currency": "USD",
  "unitPrice": "19.99",
  "quantity": 3,
  "subtotal": "59.97"
}
~~~

Consumer Java nên xử lý số tiền chính xác bằng `BigDecimal` hoặc biểu diễn minor units phù hợp; không nên dùng `double` cho tính toán tiền khi cần tính chính xác thập phân.

Nếu API client trả `PriceView` gồm `currency()` và `subtotal()` là `BigDecimal`, có thể assert:

~~~java
PriceView price = pricingClient.fetchPrice("Q-42");

assertEquals("USD", price.currency());
assertEquals(0, price.subtotal().compareTo(new BigDecimal("59.97")));
~~~

`compareTo() == 0` kiểm tra giá trị toán học; nếu consumer cần giữ đúng biểu diễn hai chữ số `"59.97"`, có thể assert thêm định dạng chuỗi ở lớp xử lý thích hợp. Ngược lại, `BigDecimal.equals()` phân biệt scale của `19.9` và `19.90`, nên cần lựa chọn phép so sánh theo yêu cầu thật.

`pricingClient.fetchPrice(...)` là phương thức minh họa cần một Pact interaction và client implementation riêng. Không dùng giá trị tiền của response mẫu rồi tính lại trong chính test mà **không gọi client**, vì điều đó không kiểm tra đường JSON → Java → domain.

## 12. Assertion và matcher có trách nhiệm khác nhau

Một trong những nhầm lẫn phổ biến là nghĩ `assertEquals(5, view.availableQuantity())` sẽ khiến provider verification kiểm tra `quantity` phải bằng 5. Thực tế hai cơ chế độc lập:

| Cơ chế | Chạy ở đâu? | Mục tiêu |
|---|---|---|
| Pact request matching | Consumer test với Mock Server | Client gửi request đúng giao ước |
| JUnit assertion | Consumer test sau khi client nhận response mẫu | Client đọc và xử lý dữ liệu mẫu đúng |
| Pact response matching rules | Provider verification với provider thật | Response thật đáp ứng các quy tắc trong pact |
| Provider/unit/component test nghiệp vụ | Provider test suite | Công thức và invariant nghiệp vụ đúng trong nhiều điều kiện |

Ví dụ Pact khai báo `integerType("quantity", 5)`. Consumer nhận `5` từ mock và JUnit assert bằng `5`; provider thật có thể trả `4`, và verifier có thể vẫn chấp nhận vì matcher chỉ kiểm tra kiểu nguyên. Nếu `quantity=5` là điều provider **phải** đáp ứng ở trạng thái xác minh, cần khai báo ràng buộc giá trị chính xác bằng cơ chế phù hợp với phiên bản Pact DSL đang dùng hoặc test invariant đó ở provider. Đừng lầm tưởng assertion consumer tự động được lưu thành response matching rule trong pact file.

Tương tự, Pact có thể mô tả rằng `available` là boolean; assertion consumer `canOrder=true` từ ví dụ với `available=true` chỉ chứng minh nhánh logic đó của client. Nó không tự chứng minh provider luôn tính `available` đúng với quantity trong mọi tình huống.

## 13. Những lỗi consumer test có thể bỏ sót nếu assertion yếu

| Test đang viết | Lỗi có thể lọt qua | Assertion/kiểm tra mạnh hơn |
|---|---|---|
| `assertNotNull(view)` | Đã map sai `quantity` thành 0 | Assert `availableQuantity==5` |
| `assertEquals(200, status)` | Client không parse JSON hoặc map sai field | Gọi client thật và assert domain fields |
| `assertTrue(responseBody.contains("SKU-42"))` | Field nằm sai vị trí hoặc code không sử dụng nó | Assert `view.sku()` đã đọc đúng |
| `assertNotNull(dto)` với primitive DTO | Field thiếu biến thành giá trị mặc định | Dùng wrapper/null check và assert dữ liệu |
| Chỉ test `available=true` | Logic xử lý hết hàng sai | Bổ sung `available=false`, `quantity=0` |
| `assertThrows(Exception.class)` khi `404` | Lỗi parse hoặc timeout cũng làm test xanh | Assert loại lỗi/domain status/error code cụ thể |
| Assert đối tượng được dựng bằng `new` trong test | Không exercise HTTP client | Gọi client qua Pact Mock Server |
| Gọi provider thật từ consumer test | Test chậm, khó cô lập, không rõ lỗi nào thuộc bên nào | Thay base URL bằng Pact Mock Server; provider được xác minh riêng |
| Assert mọi field response | Test giòn khi provider thêm/đổi field không dùng | Chỉ bảo vệ những field consumer phụ thuộc |
| Chỉ assert giá trị mock, không xác minh provider | Provider có thể không đáp ứng pact | Thêm provider verification và kết quả theo version |

### Cẩn thận với dữ liệu mẫu quá thuận lợi

Nếu response luôn dùng `quantity=1`, lỗi code nhân nhầm hoặc bỏ qua quantity có thể khó phát hiện. Hãy dùng mẫu có khả năng phân biệt hành vi, ví dụ `quantity=5`, `SKU-42` rõ ràng và một trường hợp hết hàng `quantity=0`. Với nhiều field tương tự nhau, chọn giá trị mẫu khác nhau để phát hiện client ánh xạ nhầm.

Tuy nhiên, **giá trị mẫu không phải mục tiêu cuối cùng**. Mục tiêu là xác minh nhánh xử lý mà consumer cần. Không cần thêm hàng chục ví dụ chỉ để tăng số dòng test nếu chúng đi qua cùng một quy tắc và không phát hiện lớp lỗi mới.

## 14. Thiết kế test để sai thì thấy ngay đúng nguyên nhân

Một test có assertion tốt nên cho biết **giá trị nào sai và sai ở tầng nào**. Có thể dùng `assertAll` với nhiều assertion độc lập, tên test nêu rõ tình huống và dữ liệu có nhãn rõ ràng.

Ví dụ các tên test dễ đọc:

~~~text
readsSkuQuantityAndAvailabilityFromInventoryResponse
mapsOutOfStockResponseToCannotOrder
mapsNotFoundErrorCodeToDomainNotFound
readsEmptyCollectionWithoutReturningNull
preservesDecimalAmountAndCurrency
~~~

Một số nguyên tắc thực hành:

1. **Arrange:** Pact định nghĩa response và request cho một interaction có ý nghĩa; dữ liệu mẫu thể hiện rõ điều cần kiểm tra.
2. **Act:** gọi đúng phương thức client mà ứng dụng dùng, không gọi JSON mapper trực tiếp nếu mục tiêu là integration giữa client và response.
3. **Assert:** kiểm tra DTO/domain result đã đi qua client. Ưu tiên assertion mô tả hành vi, không chỉ đối tượng khác null.
4. **Không chia sẻ state test:** mỗi interaction tự chứa; mock server có vòng đời theo test; không dựa vào thứ tự chạy các test.
5. **Không gọi mạng thật:** các bài consumer Pact test chạy với mock; môi trường provider verification là bước riêng.
6. **Không che lỗi:** tránh catch mọi exception rồi trả giá trị mặc định khiến test xanh giả.

Một test đỏ vì không khớp method/path khác test đỏ vì body giải mã thành quantity 0. Giữ thông điệp assertion rõ ràng giúp nhóm phân biệt lỗi hợp đồng request, lỗi ánh xạ client và lỗi xử lý nghiệp vụ.

## 15. Khi nào bổ sung unit test và component test ngoài Pact?

Không phải mọi nhánh client đều cần một interaction Pact:

- **Consumer Pact test:** bảo vệ các ví dụ giao diện đang dùng và kiểm tra client thật đọc được response có ý nghĩa.
- **Unit test của mapper/domain logic:** kiểm tra nhiều tổ hợp dữ liệu và invariant mà không cần HTTP; ví dụ `available=true, quantity=0` phải xử lý an toàn.
- **Client component test:** kiểm tra timeout, retry, error handling, strict JSON mapping và tình huống malformed response nếu cần; không phải mọi lỗi mạng đều có một HTTP response trong pact.
- **Provider verification:** chứng minh một phiên bản provider cụ thể trả response phù hợp với matcher/interaction đã công bố.
- **End-to-end test:** kiểm tra một số luồng nghiệp vụ thực xuyên nhiều dịch vụ, bao gồm những ràng buộc không được pact mô tả.

Nếu consumer cần xử lý một response lỗi theo giao ước (như `404 SKU_NOT_FOUND`), nên có Pact interaction tương ứng và assertion lên kết quả domain. Nếu muốn kiểm tra một body JSON không hợp lệ do sự cố mạng hoặc dữ liệu hỏng hiếm gặp, có thể dùng test của client riêng. Đừng biến Pact thành bộ kiểm thử ngẫu nhiên mọi trường hợp bất thường.

## 16. Liên hệ provider verification, Pact Broker và CI/CD

Sau khi consumer Pact test khẳng định client đọc dữ liệu đúng, công cụ tạo pact file mô tả interaction. Pact file có thể được chia sẻ trực tiếp hoặc xuất bản lên Pact Broker với consumer version/branch.

Provider chạy verification trên ứng dụng Spring thực, thiết lập provider state tương ứng, đối chiếu response với matching rules của pact và công bố kết quả nếu dùng Broker. Bằng chứng cuối cùng cho một thay đổi triển khai gồm:

~~~mermaid
flowchart TD
    A["Consumer code + Pact Mock Server"] --> B{"Request match và JUnit assertions đạt?"}
    B -->|Không| C["Sửa request/deserialize/domain handling"]
    B -->|Có| D["Sinh và publish pact kèm consumer version"]
    D --> E["Provider chuẩn bị state và chạy verification"]
    E --> F{"Response thật thỏa pact?"}
    F -->|Không| G["Báo mismatch theo interaction"]
    F -->|Có| H["Publish provider verification version/result"]
    H --> I["CI kiểm tra tương thích phiên bản liên quan"]
    I --> J["Ra quyết định phát hành theo chính sách"]
~~~

### Một ví dụ thay đổi phá vỡ

Nếu provider đổi trường `available` thành `inStock` trong response nhưng consumer vẫn dùng `available`, consumer Pact test **vẫn có thể xanh** vì Mock Server trả response cũ theo pact. Provider verification sẽ phát hiện nếu pact còn yêu cầu trường `available` đúng như thỏa thuận. Ngược lại, nếu consumer refactor client làm mất ánh xạ `quantity` mà pact/mock vẫn trả `quantity=5`, **JUnit assertion phía consumer** sẽ bắt lỗi.

Đây là lý do cần cả hai: **consumer assertion** bảo vệ đường đọc dữ liệu của client; **provider verification** bảo vệ khả năng provider thật đáp ứng hợp đồng mà consumer đã công bố. Pact Broker giúp theo dõi quan hệ tương thích đó giữa các phiên bản và hỗ trợ đánh giá `can-i-deploy` khi dữ liệu verification/deployment được ghi nhận đầy đủ.

### Với Spring Cloud Contract

Nếu một dự án sử dụng Spring Cloud Contract thay Pact, provider có thể công bố stub từ contract DSL. Consumer vẫn cần test gọi HTTP client thật trước stub và assert dữ liệu hoặc kết quả domain mà nó nhận được; provider chạy các test sinh ra từ contract. **Bản chất của assertion không thay đổi theo công cụ mock/stub.** Không được kết luận client parse đúng chỉ vì stub artifact được build thành công.

## 17. Bài tập tự thực hành

Cho `order-service` nhận response giả định sau từ `inventory-service`:

~~~json
{
  "sku": "SKU-91",
  "available": true,
  "quantity": 7,
  "warehouse": {
    "id": "WH-HN",
    "region": "north"
  }
}
~~~

Yêu cầu nghiệp vụ: `order-service` cho phép đặt số lượng `3` khi `available=true` và `quantity>=3`, lưu lại `warehouse.id` để chọn kho giao hàng. Consumer **không dùng** `warehouse.region`.

Hãy thiết kế:

1. Một Pact interaction với request tra `SKU-91` và response mẫu phù hợp.
2. DTO Java có kiểu phù hợp cho `quantity`, `available` và object `warehouse`.
3. Phương thức client thực hiện HTTP và trả một kết quả domain chứa `canReserve`, `availableQuantity` và `warehouseId`.
4. Bốn assertion chứng minh client đã đọc `sku`, `quantity`, `warehouse.id` và đưa ra quyết định đặt hàng đúng.
5. Một interaction/thí nghiệm với `quantity=2` hoặc `available=false` và assertion `canReserve=false`.
6. Một thay đổi provider phá vỡ hợp đồng mà provider verification sẽ phát hiện, và một lỗi refactor ở client mà consumer JUnit assertion sẽ phát hiện.

**Gợi ý assertion kỳ vọng với kết quả domain:**

~~~java
ReservationDecision decision = client.checkReservation("SKU-91", 3);

assertAll(
    () -> assertEquals("SKU-91", decision.sku()),
    () -> assertEquals(7, decision.availableQuantity()),
    () -> assertEquals("WH-HN", decision.warehouseId()),
    () -> assertTrue(decision.canReserve())
);
~~~

`ReservationDecision` và `checkReservation()` là những thành phần người học cần tự thiết kế. Bài tập thành công khi test gọi client thật với Pact mock và assertion kiểm tra dữ liệu **đã đi qua** quá trình HTTP/JSON mapping, thay vì dữ liệu do test tự tạo.

## 18. Checklist và tổng kết

Trước khi coi một consumer Pact test là hoàn chỉnh, hãy rà soát:

- [ ] Pact interaction mô tả một request/response mà consumer thật sự sử dụng.
- [ ] Test thực sự gọi HTTP client của ứng dụng bằng URL Pact Mock Server.
- [ ] Mã response được đi qua cơ chế deserialize/mapper đang dùng trong ứng dụng.
- [ ] Assertion kiểm tra những trường có ý nghĩa, không chỉ `not null` hoặc `HTTP 200`.
- [ ] Assertion kiểm tra kết quả nghiệp vụ nếu client có chuyển đổi từ DTO sang domain.
- [ ] Có interaction riêng cho nhánh khác khi consumer thực sự phân biệt, ví dụ hết hàng và còn hàng.
- [ ] Field bắt buộc thiếu/null không âm thầm biến thành default hợp lệ.
- [ ] Test error response kiểm tra loại lỗi hoặc error code đúng, không bắt mọi exception.
- [ ] Không nhầm giá trị ví dụ của mock với matching rule được dùng trong provider verification.
- [ ] Test có thể chạy lặp lại không cần provider thật hay dữ liệu production.
- [ ] Pact file và kết quả provider verification được quản lý với đúng version khi tích hợp CI/CD.

**Ý chính:** một Pact consumer test có giá trị khi nó kiểm tra được cả hai việc: client **đã gửi request đúng** và client **đã đọc, chuyển đổi, sử dụng response đúng**. Mock Server cung cấp phản hồi theo hợp đồng; JUnit assertion chứng minh dữ liệu có ý nghĩa đã đi qua client; provider verification xác minh provider thật đáp ứng hợp đồng ấy. Phân biệt rõ ba trách nhiệm này giúp phát hiện sớm lỗi ánh xạ JSON, sai nhánh nghiệp vụ và thay đổi phá vỡ tích hợp, thay vì chỉ có một bài test “xanh” trên dữ liệu giả lập.
