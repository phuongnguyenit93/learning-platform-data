# Truyền tham số cho trạng thái

## 1. Bài toán: một provider state, nhiều bộ dữ liệu cụ thể

Trong kiểm thử hợp đồng với Pact, consumer mô tả request mình gửi và response cần đọc. Khi provider verification chạy, provider phải có **dữ liệu phù hợp trước khi request được thực thi**. Pact gọi phần tiền điều kiện này là *provider state*.

Ví dụ, `order-service` gọi `inventory-service` để xem tồn kho:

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

Một trạng thái có thể được đặt tên `"inventory record exists"`. Nhưng tên này chưa nói rõ **SKU nào**, **số lượng bao nhiêu** hoặc **trường hợp nghiệp vụ nào**. Nếu mỗi bộ dữ liệu cần một tên mới như `"SKU-42 exists with five items"`, `"SKU-91 exists with seven items"`, nhóm provider sẽ nhanh chóng tích lũy nhiều handler gần như giống nhau.

Pact cho phép kèm **tham số cho provider state**. Một state có thể được mô tả bằng tên ổn định cùng một bản đồ tham số:

~~~json
{
  "name": "inventory record exists",
  "params": {
    "sku": "SKU-42",
    "quantity": 5
  }
}
~~~

Phía provider nhận các tham số này để tạo đúng fixture. Với interaction khác, consumer có thể dùng cùng tên state và truyền `{"sku":"SKU-91","quantity":7}` mà không phải tạo một handler mới chỉ khác giá trị.

Trong chương **Trạng thái provider** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, mục tiêu của bài là hiểu cách truyền tham số từ Pact JVM consumer DSL qua pact file đến provider-state handler trong Java/Spring; kiểm soát kiểu dữ liệu; giữ trạng thái độc lập, tái lập được; và đảm bảo provider verification/Pact Broker/CI/CD phản ánh đúng bản dựng đang kiểm thử. Đây là **tham số của điều kiện test**, không phải một phương thức giao tiếp mới giữa hai service.

Sau bài này, người học có thể:

1. Phân biệt provider state name, provider-state parameters, HTTP path/query/body và giá trị response mẫu.
2. Khai báo một state có tham số trong Pact consumer interaction.
3. Đọc cấu trúc `providerStates[].params` và cài handler `@State` nhận `Map<String, Object>`.
4. Kiểm tra kiểu/giới hạn tham số trước khi dựng fixture, không ép kiểu nguy hiểm.
5. Đảm bảo state và request/response ví dụ nhất quán, test có thể chạy lại hoặc đổi thứ tự.
6. Chẩn đoán lỗi sai tham số, sai fixture, sai request hay sai matching rule khi verifier thực thi.

## 2. Tham số provider state đi qua những đâu?

Điểm xuất phát là **consumer test**. Consumer định nghĩa interaction và truyền tham số cho state bằng Pact DSL. Khi consumer test thành công, Pact file lưu tên state và các tham số. Trong **provider verification**, Pact JVM tìm handler có tên tương ứng, truyền tham số cho handler, rồi gửi HTTP request mẫu đến provider thực.

~~~mermaid
flowchart TD
    A["Consumer Pact DSL: given(state, params)"] --> B["Consumer test với Pact Mock Server"]
    B --> C["Pact file: providerStates + params"]
    C --> D["Provider verifier đọc pact file/Broker"]
    D --> E["Chọn interaction và provider state"]
    E --> F["@State handler nhận Map params"]
    F --> G["Validate params, chuẩn bị fixture"]
    G --> H["Gửi request mẫu vào Spring provider"]
    H --> I["Đối chiếu response với pact"]
    I --> J["Ghi kết quả verification"]
~~~

Một số đặc điểm cốt lõi:

- Consumer **khai báo dữ liệu cần có**, nhưng không thực hiện truy cập trực tiếp database của provider.
- Pact Mock Server chỉ giả lập response trong consumer test; nó **không gọi `@State` handler của provider**.
- `params` được lưu như metadata của interaction, không tự động trở thành HTTP header, query string hoặc request body.
- Provider verification cần chạy đúng **provider version**, đúng **provider-state handler** và đúng **test database**.
- Khi dùng Pact Broker, pact file và kết quả verification gắn với version; Broker không tự tạo fixture từ `params`.

Nói ngắn gọn: **state name nói cần loại tình huống nào; state params nói dữ liệu cụ thể cho tình huống đó**.

## 3. Phân biệt bốn loại giá trị thường bị nhầm

Giả sử request mẫu là `GET /v1/inventory/SKU-42`:

| Giá trị | Xuất hiện ở đâu? | Ai sử dụng? | Mục đích |
|---|---|---|---|
| `"inventory record exists"` | `providerStates[].name` | Pact provider verifier | Tìm handler chuẩn bị trạng thái |
| `sku="SKU-42"`, `quantity=5` | `providerStates[].params` | Provider-state handler | Dựng fixture test |
| `/v1/inventory/SKU-42` | `request.path` | HTTP client và provider controller | Mô tả request thực tế |
| `sku="SKU-42"`, `quantity=5` | `response.body` | Consumer client và provider verifier | Dữ liệu trả về và expectation |

Hai nơi cùng có `SKU-42` **không có nghĩa Pact tự động đồng bộ chúng**. Nếu consumer khai báo state param `sku=SKU-91` nhưng request path vẫn là `SKU-42`, handler có thể tạo SKU-91 trong database, còn request tới SKU-42 sẽ trả `404`. Test thất bại vì dữ liệu chuẩn bị và request không nhất quán, chứ không nhất thiết do controller bị đổi schema.

Provider-state parameter cũng khác với Spring `@PathVariable`:

~~~java
@GetMapping("/v1/inventory/{sku}")
InventoryResponse getInventory(@PathVariable String sku) {
    // sku đến từ HTTP request thật.
}
~~~

Trong khi đó:

~~~java
@State("inventory record exists")
void prepareInventory(Map<String, Object> params) {
    // params đến từ metadata của Pact, chỉ phục vụ test setup.
}
~~~

Hai phương thức được kích hoạt ở **hai giai đoạn khác nhau**. Client production không gửi `providerStates[].params` trên HTTP. Việc provider-state handler được gọi không đồng nghĩa controller đã thực thi; chỉ request được verifier gửi sau đó mới đi qua HTTP endpoint.

## 4. Khai báo provider state có tham số trong Pact JVM

Với những phiên bản Pact JVM hỗ trợ `given(String, Map)`, consumer DSL có thể khai báo như sau:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given(
            "inventory record exists",
            Map.of("sku", "SKU-42", "quantity", 5)
        )
        .uponReceiving("a request for available SKU-42")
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

Đây là **phần khai báo interaction minh họa**, cần đặt vào lớp consumer Pact test thực tế với JUnit extension, imports và dependency Pact JVM tương ứng. Tên API và khả năng của các phiên bản Pact JVM/Pact Specification có thể khác nhau; cần dùng bộ dependency tương thích.

Các thành phần có vai trò:

- `given("inventory record exists", ...)` xác định **điều kiện provider cần chuẩn bị**; map gắn dữ liệu cho điều kiện.
- `uponReceiving(...)` là mô tả interaction để báo cáo dễ đọc.
- `method("GET")` và `path(...)` là request **consumer thực sự cần gửi**.
- `willRespondWith()` xác định response consumer cần nhận.
- `Map.of(...)` tạo một map Java không cho phép giá trị `null`; nếu nghiệp vụ cần biểu diễn null trong Pact params, phải thiết kế và xử lý riêng theo khả năng serialization.

Pact consumer test vẫn cần **gọi HTTP client thật qua Pact Mock Server** rồi assert dữ liệu mà client đọc. Việc khai báo `given(...)` và body response mà không chạy client không đủ chứng minh consumer xử lý response đúng.

### Tương tác thứ hai dùng lại cùng state name

Giả sử `order-service` cũng gọi `SKU-91`, có `7` đơn vị trong kho. Một tương tác khác có thể sử dụng:

~~~java
.given(
    "inventory record exists",
    Map.of("sku", "SKU-91", "quantity", 7)
)
.uponReceiving("a lookup for available SKU-91")
.method("GET")
.path("/v1/inventory/SKU-91")
// ... response minh họa cho SKU-91/quantity 7 ...
~~~

Cả hai interaction yêu cầu cùng **kiểu tiền điều kiện**, nhưng có bộ tham số khác nhau. Provider có thể dùng **một handler `@State`** để chuẩn bị dữ liệu tương ứng.

Đây không phải lý do tạo hàng trăm interaction chỉ khác ID. Thêm interaction khi consumer có hành vi/nhánh cần bảo vệ. Tham số trạng thái giúp **tái sử dụng setup**, không tự tăng độ bao phủ nghiệp vụ.

## 5. Pact file thể hiện tên state và tham số ra sao?

Một phần pact file đơn giản hóa có thể như sau:

~~~json
{
  "consumer": { "name": "order-service" },
  "provider": { "name": "inventory-service" },
  "interactions": [
    {
      "description": "a request for available SKU-42",
      "providerStates": [
        {
          "name": "inventory record exists",
          "params": {
            "sku": "SKU-42",
            "quantity": 5
          }
        }
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/SKU-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "SKU-42",
          "available": true,
          "quantity": 5
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": { "version": "3.0.0" }
  }
}
~~~

Ví dụ chỉ minh họa **hình dạng khái niệm** của một Pact specification hỗ trợ provider states có tham số; artifact thực tế còn có thể chứa headers, matching rules, generators và metadata khác. Không tự sửa pact JSON để cập nhật `params`. Khi consumer thay đổi kỳ vọng, sửa consumer test rồi sinh/publish pact mới.

Đáng chú ý:

1. `providerStates` là **mảng** chứa đối tượng state; mỗi đối tượng có `name` và tùy trường hợp có `params`.
2. JSON number `5` không giống JSON string `"5"`; điều này ảnh hưởng kiểu giá trị handler nhận.
3. `request.path` vẫn là chuỗi URI riêng. `params.sku` không tự động thay thế placeholder ở path.
4. `response.body.quantity` là dữ liệu giao diện. `params.quantity` là dữ liệu để **setup**. Hai giá trị được chọn nhất quán trong ví dụ, nhưng không có ràng buộc toán học tự động giữa chúng.

### Khi nào không cần tham số?

Không phải mọi provider state đều cần map. Một tình huống ổn định có thể khai báo:

~~~java
.given("inventory service is ready")
~~~

Provider tương ứng có thể có:

~~~java
@State("inventory service is ready")
void ready() {
    // Đảm bảo điều kiện môi trường cần thiết, nếu có.
}
~~~

Chỉ bổ sung tham số khi nó thực sự giúp diễn đạt dữ liệu biến thiên; đừng biến một state đơn giản thành giao thức cấu hình dài dòng khó bảo trì.

## 6. Nhận `Map<String, Object>` trong handler `@State`

Phía provider, Pact JVM/JUnit 5 có thể truyền map tham số từ pact cho phương thức gắn `@State`. Ví dụ:

~~~java
@State("inventory record exists")
void inventoryRecordExists(Map<String, Object> params) {
    String sku = requireSku(params.get("sku"));
    int quantity = requireQuantity(params.get("quantity"));

    inventoryFixture.replaceSku(sku, quantity);
}
~~~

Ở đây `inventoryFixture` là helper do nhóm provider viết, không phải class sẵn có của Pact. Nó có nhiệm vụ đưa database test về trạng thái đã biết cho SKU đang cần kiểm tra.

Điểm cần nhớ: `@State("inventory record exists")` được **ghép theo tên state**; tên tham số Java `params` không phải một biến HTTP. Trong Pact JVM, một phương thức setup state có thể nhận map dữ liệu của state; khả năng dùng dạng tham số khác hoặc trả giá trị từ handler phụ thuộc phiên bản Pact đang dùng.

### Validate tham số ngay tại ranh giới setup

Không nên ép kiểu máy móc:

~~~java
// KHÔNG NÊN: có thể ClassCastException nếu JSON number không là Integer.
int quantity = (Integer) params.get("quantity");
~~~

Pact file là JSON; giá trị có thể được deserialize thành những kiểu số Java khác nhau tùy phiên bản/thư viện. Đặc biệt, `5` có thể được biểu diễn dưới một kiểu `Number` khác `Integer`.

Một helper an toàn hơn:

~~~java
static String requireSku(Object raw) {
    if (!(raw instanceof String sku) ||
        !sku.matches("^SKU-[0-9]{1,8}$")) {
        throw new IllegalArgumentException(
            "Provider state requires a valid sku"
        );
    }
    return sku;
}

static int requireQuantity(Object raw) {
    if (!(raw instanceof Number number)) {
        throw new IllegalArgumentException(
            "Provider state quantity must be numeric"
        );
    }

    final int quantity;
    try {
        quantity = new BigDecimal(number.toString()).intValueExact();
    } catch (NumberFormatException | ArithmeticException ex) {
        throw new IllegalArgumentException(
            "Provider state quantity must be a whole int", ex
        );
    }

    if (quantity < 0 || quantity > 1_000_000) {
        throw new IllegalArgumentException(
            "Provider state quantity out of range"
        );
    }
    return quantity;
}
~~~

Những helper này giả định Java hiện đại có pattern matching cho `instanceof`, cần imports như `BigDecimal` và một giới hạn nghiệp vụ minh họa. Chúng không phải quy tắc mặc định của Pact.

**Tại sao dùng `intValueExact()`?** Nếu người viết hợp đồng truyền `5.5`, cách gọi `number.intValue()` có thể cắt phần thập phân thành `5` mà không báo lỗi; thử nghiệm sẽ chuẩn bị dữ liệu khác với ý định. Dùng chuyển đổi exact để phát hiện số không nguyên hoặc vượt phạm vi.

**Không tự ép `"5"` thành `5`** nếu contract state đã thống nhất `quantity` là JSON number. Sai kiểu của metadata nên được báo rõ để người viết interaction chỉnh lại, thay vì bị che giấu bằng chuyển đổi tùy tiện.

### Vắng khóa, `null` và giá trị mặc định

Nếu `params` thiếu `sku`, handler cần thất bại với thông báo dễ hiểu. Tránh:

~~~java
String sku = (String) params.getOrDefault("sku", "SKU-DEFAULT");
~~~

Giá trị mặc định này có thể làm test gửi `/SKU-42` nhưng fixture tạo `SKU-DEFAULT`, khiến điều tra mismatch khó hơn. Với tham số **bắt buộc**, nguyên tắc tốt nhất là *fail fast*; với tham số tùy chọn đã được quy ước rõ, mới dùng giá trị mặc định có chủ đích.

## 7. Một ví dụ Spring Boot provider verification hoàn chỉnh về cấu trúc

Giả sử service có repository riêng và một lớp `InventoryFixture` do nhóm provider xây dựng, cung cấp:

- `replaceSku(sku, quantity)`: xóa/ghi trạng thái đúng của SKU trong test database.
- `removeSku(sku)`: bảo đảm SKU không tồn tại.
- `resetForInteraction()`: dọn những trạng thái có thể ảnh hưởng interaction.

Khung Pact JVM/JUnit 5:

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture inventoryFixture;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("inventory record exists")
    void recordExists(Map<String, Object> params) {
        String sku = requireSku(params.get("sku"));
        int quantity = requireQuantity(params.get("quantity"));

        inventoryFixture.resetForInteraction();
        inventoryFixture.replaceSku(sku, quantity);
    }

    @State("inventory record does not exist")
    void recordMissing(Map<String, Object> params) {
        String sku = requireSku(params.get("sku"));

        inventoryFixture.resetForInteraction();
        inventoryFixture.removeSku(sku);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    // requireSku(...) và requireQuantity(...)
    // là các helper minh họa ở mục trước.
}
~~~

Đây là **khung hướng dẫn**, không phải một file Java đã được build hoặc chạy. Muốn triển khai thực tế cần dependency/import Pact JVM, JUnit 5, Spring Boot, một `InventoryFixture` có thể ghi test DB, pact file phù hợp, cấu hình JSON/HTTP target và những helper đã trình bày.

Ở mức trách nhiệm:

1. `@Provider` ghép tên provider với pact.
2. `@PactFolder` chỉ nguồn pact local trong ví dụ; có thể chuyển sang nguồn Pact Broker bằng cấu hình tương ứng.
3. `@SpringBootTest(RANDOM_PORT)` chạy provider HTTP thật ở cổng ngẫu nhiên.
4. `@BeforeEach` thiết lập `HttpTestTarget` để verifier gửi request đúng địa chỉ.
5. `@State` được Pact gọi để setup theo state name; map cung cấp tham số của interaction hiện tại.
6. `@TestTemplate` và extension tạo các lượt thực thi tương ứng với interaction được chọn.
7. `verifyInteraction()` gửi request và đối chiếu response thật với pact.

Lưu ý: nếu class có những test JUnit khác không dùng Pact, việc truyền `PactVerificationContext` vào `@BeforeEach` cần được thiết kế phù hợp với lifecycle; nên tách lớp Pact verification riêng hoặc làm theo cách Pact JVM phiên bản đang dùng hướng dẫn.

## 8. Cùng một state handler nhưng nhiều interaction

Giả sử consumer có ba nhu cầu:

| Tương tác | State name | State params | Request | Expected behavior |
|---|---|---|---|---|
| SKU còn 5 đơn vị | `inventory record exists` | `sku=SKU-42, quantity=5` | `GET /v1/inventory/SKU-42` | `200`, còn hàng |
| SKU hết hàng | `inventory record exists` | `sku=SKU-EMPTY, quantity=0` | `GET /v1/inventory/SKU-EMPTY` | `200`, hết hàng |
| SKU không tồn tại | `inventory record does not exist` | `sku=UNKNOWN-SKU` | `GET /v1/inventory/UNKNOWN-SKU` | `404`, mã lỗi đã thống nhất |

Hai trạng thái đầu cùng dùng `recordExists(...)`, nhưng đối với `quantity=0`, provider trả `available=false` theo nghiệp vụ. Tình huống thứ ba **khác về loại điều kiện**, nên sử dụng state name khác, ngay cả khi cũng có `sku`.

### Không lạm dụng boolean để nhét mọi trạng thái vào một handler

Có thể cố viết:

~~~json
{
  "name": "some inventory condition",
  "params": {
    "sku": "SKU-42",
    "exists": true,
    "active": true,
    "reserved": false,
    "quantity": 5,
    "errorMode": "NONE"
  }
}
~~~

Tuy nhiên, một handler chứa nhiều cờ có thể tạo những tổ hợp mâu thuẫn và khó đặt tên theo nghiệp vụ. Nên:

- Dùng **state name riêng** cho các điều kiện có ý nghĩa khác nhau: tồn tại, không tồn tại, bị khóa, hết hạn.
- Dùng **params** cho dữ liệu biến thiên bên trong cùng loại điều kiện: ID, quantity, ngày hết hạn cụ thể.
- Giới hạn các trường thật sự cần để chuẩn bị fixture, tránh truyền nguyên một bản sao response vào state.

Nguyên tắc lựa chọn: khi đọc tên state và params, một người mới phải hình dung được **provider sẽ nằm trong tình huống nào trước request**.

## 9. Truyền nhiều loại tham số: chuỗi, số, boolean và ngày

Trong Pact file, params thường là một JSON object với những giá trị có thể serialize sang JSON. Các kiểu thường gặp:

~~~json
{
  "name": "a promotion exists",
  "params": {
    "code": "SAVE10",
    "discountPercent": 10,
    "active": true,
    "expiresOn": "2027-01-15"
  }
}
~~~

Thiết kế handler phải hiểu rõ ý nghĩa kiểu:

| Tham số | JSON type | Cách đọc phù hợp trong Java | Nguy cơ |
|---|---|---|---|
| `code` | string | Kiểm tra `String`, định dạng và độ dài | Mã sai hoặc null |
| `discountPercent` | number | `Number` → chuyển exact/decimal theo domain | Ép thành int làm mất phần thập phân |
| `active` | boolean | Kiểm tra `Boolean` rõ ràng | Nhầm `"false"` (string) với `false` |
| `expiresOn` | string | Parse `LocalDate` từ ISO date | Regex đẹp nhưng ngày không hợp lệ |
| `countryCodes` | array | Kiểm tra collection và từng phần tử | Lẫn kiểu, thứ tự, collection rỗng |

Nếu provider dùng Spring DTO, có thể tự map params qua một lớp helper **test-only**, nhưng không nên để Jackson deserialize tùy tiện rồi bỏ qua các trường bắt buộc. Một Map đơn giản cùng validation rõ ràng thường dễ điều tra hơn.

### Ví dụ ngày trong provider state

~~~java
Object raw = params.get("expiresOn");
if (!(raw instanceof String text)) {
    throw new IllegalArgumentException("expiresOn must be a string");
}
LocalDate expiresOn = LocalDate.parse(text);
~~~

`LocalDate.parse` giúp kiểm tra ngày lịch hợp lệ, điều mà regex `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` không làm được. Với thời gian có múi giờ, cần dùng kiểu phù hợp như `Instant` và thống nhất UTC/zone; tránh phụ thuộc cấu hình giờ cục bộ của máy chạy CI.

### Không dùng `toString()` cho mọi tham số

Ví dụ:

~~~java
String code = String.valueOf(params.get("code"));
~~~

Nếu không có khóa `code`, đoạn này có thể tạo chuỗi literal `"null"` rồi đưa vào database. Các lỗi kiểu dữ liệu bị biến thành fixture sai. Nên kiểm tra kiểu và điều kiện rỗng trước khi ghi.

## 10. Làm sao đảm bảo tham số khớp với request và response?

Một interaction được xây từ ba phần độc lập về cơ chế:

~~~text
Provider state: sku = SKU-42, quantity = 5
Request:        GET /v1/inventory/SKU-42
Response:       {"sku":"SKU-42","quantity":5}
~~~

Sự nhất quán của ví dụ là **trách nhiệm của người viết consumer contract và provider fixture**. Nếu trạng thái nói `quantity=5` nhưng response expectation nói `quantity=8`, lỗi có thể biểu hiện dưới dạng response mismatch mà nguyên nhân là pact example không khớp dữ liệu test.

### Một quy ước thiết kế hữu ích

Khi viết consumer Pact test:

1. Đặt giá trị dùng chung trong **biến test**: `sku`, `quantity`.
2. Dùng các biến đó để xây **provider-state parameters**, **request example** và **response example**.
3. Chỉ hard-code các constant thật sự là giao ước, ví dụ tên endpoint hoặc error code.
4. Chạy client thực tế qua Pact Mock Server rồi assert kết quả đọc được.

Ví dụ ý định:

~~~java
String sku = "SKU-42";
int quantity = 5;

// Trong phương thức @Pact, dùng sku/quantity nhất quán khi khai báo:
//  - given("inventory record exists", params)
//  - path("/v1/inventory/" + sku)
//  - response body sku/quantity
~~~

Đây là lời khuyên về **tính nhất quán của dữ liệu test**, không phải cơ chế Pact tự thay thế placeholder. Nếu trạng thái tạo ID động, cần một giải pháp khác (xem mục kế tiếp).

## 11. Trường hợp ID chỉ biết sau khi tạo dữ liệu

Không phải lúc nào consumer test cũng biết trước ID mà provider test sẽ tạo. Ví dụ database sinh `orderId`, hoặc dữ liệu phải lấy từ một hệ thống test phụ trợ. Nếu request đã cố định `/orders/ORD-42` mà provider handler tạo `ORD-783`, phép verification có thể gửi request tới ID không tồn tại.

Có hai hướng:

### Hướng A: dùng ID xác định trong test fixture

Nếu repository/test database cho phép, hãy dùng ID minh họa cố định, cô lập và có thể thay thế an toàn:

~~~text
State: "order exists", params: {"orderId":"ORD-42"}
Fixture: tạo/thay thế ORD-42 trong DB test
Request: GET /v1/orders/ORD-42
~~~

Ưu điểm là dễ đọc, tái lập, ít cấu hình. Đây thường là lựa chọn tốt nhất cho một pilot.

### Hướng B: dùng provider-state generator/injected values

Một số phiên bản Pact Specification và Pact JVM hỗ trợ cơ chế **provider state generators**: provider-state handler có thể cung cấp giá trị thực tế được tạo trong quá trình setup để verifier áp dụng vào những phần request/expectation đã cấu hình generator phù hợp.

Ví dụ ở mức ý tưởng:

~~~text
Consumer Pact:
  Provider state "order exists" có dữ liệu khởi tạo cần thiết
  Request path dùng generator tham chiếu ID do state trả về

Provider verification:
  @State handler tạo order trong database test
  Handler cung cấp orderId được tạo
  Verifier áp dụng giá trị động theo generator
  Gửi HTTP request với orderId thực
~~~

**Không đồng nhất truyền params với generator.** Params là đầu vào cho state setup; generator là cơ chế riêng để đưa giá trị từ state setup vào request hoặc nội dung mà hợp đồng cho phép. Khả năng áp dụng cho path, query, header/body và cú pháp DSL phụ thuộc phiên bản Pact JVM/Pact Specification. Chỉ dùng khi đã xác nhận version hỗ trợ và có nhu cầu dữ liệu động thật sự; nếu ID cố định đủ tốt, không cần làm workflow phức tạp.

### Khi nào không nên sinh dữ liệu ngẫu nhiên?

Đừng để mỗi lượt verification tự chọn SKU bất kỳ rồi mong pact example khớp:

~~~java
// PHẢN VÍ DỤ: khó tái lập và dễ lệch request example.
String sku = "SKU-" + UUID.randomUUID();
fixture.create(sku);
~~~

Nếu không có generator/đồng bộ rõ ràng, request vẫn có thể dùng SKU-42. Ngoài ra, UUID/timestamp ngẫu nhiên làm log khó so sánh giữa các lượt chạy. Hãy ưu tiên dữ liệu xác định và cô lập.

## 12. Provider state có tham số cần cô lập như thế nào?

Lưu ý **state có tham số** không có nghĩa trạng thái được cô lập tự động. Nếu cùng handler `recordExists(Map)` gọi một DB dùng chung, các invocation có thể ghi đè dữ liệu của nhau:

- Interaction A tạo SKU-42, quantity 5.
- Interaction B tạo SKU-42, quantity 0.
- Interaction A chạy lại hoặc chạy song song và đọc nhầm quantity 0.

### Các cấp độ cô lập

| Mức | Cách làm | Hạn chế |
|---|---|---|
| Fixture theo interaction | Setup reset/upsert đúng bản ghi trước request | Cần tránh collision khi test song song |
| Schema/database test riêng | Mỗi suite có dữ liệu tách biệt | Có thêm chi phí quản lý/migration |
| Testcontainers | DB container phục vụ test JVM theo cấu hình | Vẫn phải seed/reset dữ liệu và bảo đảm Docker chạy |
| Transaction test | Bao thay đổi trong transaction phù hợp | HTTP server thread khác có thể không thấy dữ liệu chưa commit |
| Dữ liệu định danh theo run | Prefix ID có tính xác định theo test/suite | Phải bảo đảm request example và fixture dùng cùng ID |

Không có một kỹ thuật áp dụng cho mọi hệ thống. Với `@SpringBootTest(webEnvironment=RANDOM_PORT)`, request HTTP có thể chạy ở transaction/thread khác với setup. Nếu fixture dùng transaction chưa commit, provider sẽ không nhìn thấy bản ghi mà state handler vừa tạo. Vì vậy, khi cần HTTP request thật, phải kiểm tra **ranh giới transaction và khả năng quan sát dữ liệu**.

### Idempotence của setup

Provider-state handler nên có thể chạy lại:

~~~java
@State("inventory record exists")
void setup(Map<String, Object> params) {
    String sku = requireSku(params.get("sku"));
    int quantity = requireQuantity(params.get("quantity"));

    inventoryFixture.replaceSku(sku, quantity);
}
~~~

`replaceSku(...)` nên cho ra cùng trạng thái mỗi lần gọi với cùng tham số, thay vì tăng lượng tồn kho thêm 5 vào dữ liệu có sẵn:

~~~java
// KHÔNG NÊN nếu bài test yêu cầu quantity luôn bằng 5:
inventoryFixture.increaseQuantity(sku, quantity);
~~~

Nếu test chạy lại hai lần, mã trên có thể tạo quantity 10. **Thiết lập trạng thái** khác với **thực hiện thao tác nghiệp vụ mà API đang kiểm tra**.

### Cleanup và test chạy song song

Nếu handler reset toàn bộ bảng bằng `deleteAll()`, hai test chạy song song có thể xóa dữ liệu của nhau. Cần cân nhắc:

- Chạy verifier tuần tự khi fixture chia sẻ DB.
- Tách test database/schema theo suite hoặc worker.
- Giới hạn cleanup vào những bản ghi thuộc interaction.
- Dùng tên/ID test có không gian riêng khi khả thi.
- Không phụ thuộc thứ tự invocation: interaction nào chạy trước cũng cho kết quả như nhau.

Không giả định Pact/JUnit luôn thực thi tất cả interaction tuần tự hoặc luôn theo thứ tự xuất hiện trong file. Thiết kế setup độc lập để khi cấu hình song song thay đổi, bài test không phát sinh lỗi ngẫu nhiên.

## 13. Một state có nhiều tham số, một interaction có nhiều state

Đây là hai khái niệm khác nhau:

**Một state có nhiều tham số:**

~~~json
{
  "providerStates": [
    {
      "name": "customer has an active subscription",
      "params": {
        "customerId": "C-42",
        "tier": "PREMIUM",
        "monthsRemaining": 3
      }
    }
  ]
}
~~~

Một handler `@State("customer has an active subscription")` nhận đủ dữ liệu cho cùng loại điều kiện.

**Nhiều state trong một interaction:**

~~~json
{
  "providerStates": [
    {
      "name": "customer exists",
      "params": { "customerId": "C-42" }
    },
    {
      "name": "product is available",
      "params": { "sku": "SKU-42" }
    }
  ]
}
~~~

Khả năng khai báo nhiều provider states trong một interaction phụ thuộc version Pact specification/DSL được dùng; khi hỗ trợ, verifier có thể cần thực hiện nhiều handler trước request. Không nên thiết kế các handler mà kết quả phụ thuộc vào **thứ tự không được quy định**. Nếu hai state cần tạo cùng một quan hệ dữ liệu liên kết, hãy có một quy ước setup rõ ràng hoặc gộp thành một state nghiệp vụ tự chứa khi cần.

Với các state cần cùng một `customerId`, đảm bảo tham số nhất quán; nếu state A tạo khách hàng C-42 nhưng state B gán sản phẩm cho C-91, fixture cuối cùng không phản ánh request. Đây là lỗi dữ liệu test, không tự động được Pact sửa.

## 14. Tên tham số là một giao diện giữa hai nhóm

Ngoài HTTP contract, state name và tên tham số tạo ra một **giao diện phối hợp giữa consumer test và provider test**:

~~~text
State name: inventory record exists
Required params:
  sku       : string, format SKU-[0-9]{1,8}
  quantity  : integer, 0..1000000
~~~

Nếu phía consumer đổi `quantity` thành `stockCount` trong `params` nhưng provider-state handler vẫn đọc `quantity`, verifier sẽ không thể setup đúng. Đây là **thay đổi giao ước dữ liệu test**, dù HTTP API có thể chưa đổi.

Nên thực hiện các bước khi muốn đổi schema tham số:

1. Xác định các pact/consumer hiện sử dụng state và khóa đó.
2. Thống nhất tên mới hoặc bổ sung giai đoạn tương thích trong handler khi cần.
3. Cập nhật consumer Pact DSL và provider-state handler cùng kế hoạch version.
4. Chạy verification trên các pact liên quan, không chỉ pact mới nhất.
5. Chỉ loại bỏ cách đọc khóa cũ khi không còn pact cần nó theo chính sách lựa chọn version.

Không đưa thông tin nhạy cảm như mật khẩu DB, access token thật hoặc dữ liệu cá nhân thật vào `params`. Pact file có thể được publish tới Broker và hiển thị cho nhiều thành viên. State parameters nên là **dữ liệu test không nhạy cảm**, dùng mã giả định rõ ràng.

## 15. Tình huống lỗi và cách xác định nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| Không tìm thấy handler | `@State` name không trùng `providerStates[].name` | So sánh chuỗi tên state ở pact và provider test |
| `params.get("sku")` là null | Consumer không truyền khóa hoặc sai chính tả | Xem JSON `params` trong pact |
| `ClassCastException` | JSON number đọc thành loại Number khác `Integer` | Kiểm tra kiểu thực và dùng validation thay vì cast cứng |
| Fixture tạo SKU sai | Param và path request ví dụ không khớp | So sánh `params.sku` với `request.path` |
| Response `404` dù state “exists” | Dữ liệu chưa commit, xóa nhầm, DB target sai | Kiểm tra transaction, fixture và repository đang dùng |
| Quantity khác expectation | Setup cộng dồn hoặc còn dữ liệu từ test trước | Dùng replace/upsert/cleanup xác định |
| Chạy riêng PASS, chạy cả suite FAIL | State leak, tranh chấp ID hoặc thứ tự | Cô lập data, kiểm tra parallel execution |
| Verifier báo lỗi giá trị sau setup | Response thực không khớp pact matcher hoặc state sai | Đọc diff status/header/body và xác minh fixture |
| Không có invocation | Pact source/consumer selectors sai | Xác nhận danh sách pact/interaction được chọn |
| Broker không ghi nhận verification | Chưa cấu hình publish hoặc version/provider name sai | Kiểm tra pipeline publish và version metadata |

Một log setup hữu ích chỉ nên ghi dữ liệu không nhạy cảm:

~~~text
[pact-state] inventory record exists: sku=SKU-42, quantity=5
[pact-verify] interaction=available inventory, target=http://localhost:<port>
~~~

Đây là định dạng log minh họa, không phải output bắt buộc của Pact JVM. Log cần đủ để phân biệt **tham số được truyền**, **dữ liệu thật đã setup** và **request provider nhận**. Không in token hoặc thông tin người dùng vào log.

### Đừng giải quyết mismatch bằng cách sửa state bừa

Nếu provider thật trả `{"quantity":4}` trong khi pact example là `5`, hãy xem:

- `params.quantity` có phải `5` không?
- Fixture có tạo quantity 5 thật và commit trước HTTP request không?
- Endpoint có business rule khác (reservation, expiry, tồn kho khả dụng) làm quantity giảm không?
- Pact response matcher là **exact value** hay chỉ **integer type**?

Nếu matcher chỉ kiểm tra integer, giá trị `4` có thể vẫn khớp contract về kiểu. Muốn kiểm tra chính xác quantity 5 trong state cụ thể, cần ràng buộc giá trị phù hợp hoặc thêm kiểm thử nghiệp vụ phía provider. Việc params là 5 **không tự động** khiến Pact so sánh body quantity với số 5.

## 16. Thiết kế state có tham số cho các ví dụ nghiệp vụ khác

### Đơn hàng theo trạng thái

~~~json
{
  "name": "order exists with status",
  "params": {
    "orderId": "ORD-42",
    "status": "PAID"
  }
}
~~~

Handler chuẩn bị bản ghi đơn hàng có `orderId` và trạng thái `PAID`. Nếu consumer dùng nhánh `CANCELLED`, có thể khai báo tương tác khác với `status="CANCELLED"`. Khi enum trạng thái thay đổi, cần điều chỉnh validation theo domain thay vì cho phép mọi chuỗi.

### Thanh toán có giá trị tiền

~~~json
{
  "name": "payment exists",
  "params": {
    "paymentId": "PAY-42",
    "amount": "19.99",
    "currency": "USD"
  }
}
~~~

Với tiền, dùng decimal string hoặc minor units có đơn vị rõ. Provider handler có thể chuyển `amount` bằng `BigDecimal` và xác minh currency/scale, không dùng `double` để tạo fixture rồi làm tròn âm thầm. Quy tắc này quan trọng khi provider verification cần response số tiền chính xác.

### Ngày hết hạn

~~~json
{
  "name": "promotion has expired",
  "params": {
    "code": "SAVE10",
    "expiresOn": "2026-01-15"
  }
}
~~~

Nếu provider so ngày hết hạn với **thời điểm hiện tại**, một test có thể phụ thuộc đồng hồ và môi trường CI. Nên cố định đồng hồ bằng `Clock` được inject vào application test hoặc chọn ngày/giả định ổn định theo yêu cầu nghiệp vụ. Tránh tính ngày ngẫu nhiên ở consumer pact rồi mong provider cùng dùng đồng hồ đó.

## 17. Đưa state parameters vào CI/CD và Pact Broker

Trong quy trình phát hành độc lập, consumer và provider có thể được build ở thời điểm khác nhau:

~~~mermaid
flowchart TD
    A["Consumer định nghĩa interaction có state params"] --> B["Pact Mock Server + client test"]
    B --> C["Publish pact với consumer version/branch"]
    C --> D["Provider CI chọn pact liên quan từ Broker"]
    D --> E["Pact gọi @State(name) với params"]
    E --> F["Dựng fixture trong test DB cô lập"]
    F --> G["verifyInteraction trên Spring provider thật"]
    G --> H{"Response khớp contract?"}
    H -->|Không| I["Điều tra param/fixture/request/matcher"]
    H -->|Có| J["Publish verification với provider version"]
    J --> K["Đánh giá can-i-deploy"]
~~~

Các điểm cần quan tâm:

- **Consumer version:** thể hiện bản dựng có interaction và bộ `params` tương ứng.
- **Provider version:** thể hiện bản dựng ứng dụng và handler test được dùng khi xác minh.
- **Pact Broker:** lưu pact và verification; không chạy `@State` handler hay tạo DB hộ provider.
- **Pact selection:** nếu handler đã đổi tên/khóa tham số, phải xác minh pact của những consumer vẫn còn liên quan; không chỉ lấy pact mới tạo.
- **Bằng chứng triển khai:** `can-i-deploy` dựa trên dữ liệu version/verification/deployment; nó không thay thế bước `verifyInteraction()`.
- **Dữ liệu fixture:** môi trường CI phải reset được và không dùng production. Testcontainers có thể giúp DB độc lập nhưng không tự giải quyết logic state setup.

**Một bài provider verification PASS không tự chứng minh mọi dạng tham số đều hợp lệ.** Verifier chạy các interaction được chọn với những giá trị cụ thể trong pact; nó không tự thực hiện fuzz testing với mọi `quantity` từ 0 tới một triệu. Với logic miền rộng, dùng thêm parameterized tests hoặc property-based tests phía provider.

## 18. Bài tập thực hành

`checkout-service` (consumer) gọi `promotion-service` (provider):

~~~http
GET /v1/promotions/SAVE10 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "code": "SAVE10",
  "active": true,
  "discountPercent": 10
}
~~~

Định nghĩa interaction với state name `"promotion exists"` và tham số:

~~~json
{
  "code": "SAVE10",
  "active": true,
  "discountPercent": 10
}
~~~

**Yêu cầu:**

1. Viết Pact DSL `given("promotion exists", params)` rồi mô tả request/response mà checkout thật sự dùng.
2. Viết Spring provider `@State("promotion exists")` nhận `Map<String, Object>`; kiểm tra `code` là string, `active` là boolean, `discountPercent` là số hợp lệ từ 0 đến 100.
3. Thiết kế helper `replacePromotion(...)` để chạy lại cùng tham số không tạo bản ghi trùng hoặc tăng giảm giá.
4. Tạo một interaction khác cho `code=SAVE20, discountPercent=20` và giải thích vì sao có thể dùng lại handler nếu nhánh xử lý giống nhau.
5. Tạo interaction `promotion does not exist` với param `code=UNKNOWN`; giải thích vì sao nó nên có tên state khác.
6. Cố ý làm sai `params.code=SAVE20` nhưng request vẫn dùng `/SAVE10`. Nêu dấu hiệu verification có thể quan sát và cách sửa đúng nguồn.
7. So sánh hành vi khi `discountPercent` là `10` (number), `"10"` (string), `10.5` (number). Tại sao không nên ép thẳng sang `Integer` hoặc dùng `intValue()`?
8. Đề xuất test database/transaction strategy để hai lượt `promotion exists` có thể chạy độc lập.
9. Giải thích tại sao một response matcher chỉ kiểm tra “integer type” không đủ chứng minh `discountPercent` chính xác là 10 cho state `SAVE10`.
10. Mô tả cách publish pact và provider verification kèm version trong Pact Broker trước khi quyết định triển khai.

### Gợi ý test setup có tham số

~~~java
@State("promotion exists")
void promotionExists(Map<String, Object> params) {
    String code = requirePromotionCode(params.get("code"));
    boolean active = requireBoolean(params.get("active"));
    int percent = requirePercent(params.get("discountPercent"));

    promotionFixture.replacePromotion(code, active, percent);
}
~~~

Các helper `requirePromotionCode`, `requireBoolean` và `requirePercent` là phần người học phải tự hiện thực và kiểm tra; `promotionFixture` là test fixture phía provider. Không giả định đoạn minh họa này đã là một project Pact JVM hoàn chỉnh.

## 19. Checklist trước khi coi state có tham số là đáng tin cậy

- [ ] Tên `given(...)` ở consumer khớp chính xác `@State(...)` ở provider.
- [ ] `params` chỉ chứa dữ liệu phục vụ setup, không lẫn với request HTTP.
- [ ] Mọi khóa tham số bắt buộc đều được kiểm tra tồn tại và đúng kiểu.
- [ ] Giá trị số được parse chính xác và kiểm tra giới hạn, không cắt phần thập phân.
- [ ] Giá trị `null`/thiếu khóa không bị biến thành default hợp lệ ngoài ý muốn.
- [ ] Dữ liệu `params`, request example và response example nhất quán về ý nghĩa.
- [ ] Handler setup là idempotent hoặc có cleanup làm trạng thái tái lập được.
- [ ] Mỗi interaction không phụ thuộc thứ tự hay dữ liệu của interaction trước.
- [ ] Test database/transaction cho phép request HTTP thực nhìn thấy dữ liệu đã setup.
- [ ] Nếu chạy song song, các fixture không xóa/ghi đè dữ liệu của nhau.
- [ ] Không truyền dữ liệu production, secret hoặc token thật vào pact.
- [ ] Có bài consumer test gọi client thật và assert dữ liệu đã đọc.
- [ ] Provider verifier thực sự gọi `verifyInteraction()` trên bản dựng provider hiện tại.
- [ ] Khi dùng Broker, pact và kết quả verification có version/branch đúng.
- [ ] Không nhầm tham số state với matching rules, generators hay ràng buộc nghiệp vụ tự động.

## 20. Tổng kết

**Truyền tham số cho provider state** giúp mô tả những tiền điều kiện có cấu trúc, tái sử dụng được: consumer chọn state name và các giá trị `params`; pact lưu chúng làm metadata của interaction; provider-state handler nhận map, validate rồi dựng dữ liệu trong môi trường kiểm thử; verifier mới gửi HTTP request và đối chiếu response thật.

Trong Java/Spring, điểm triển khai dễ thấy nhất là `@State("...")` với `Map<String, Object>`. Nhưng viết handler đúng không chỉ là đọc một map: phải làm rõ kiểu số/chuỗi/boolean, bảo đảm tham số phù hợp với request ví dụ, kiểm soát transaction, tạo dữ liệu cô lập và giữ thao tác setup chạy lại được. Khi đi cùng Pact JVM consumer tests, provider verification và Pact Broker có version, các tham số trạng thái tạo ra **bằng chứng kiểm thử có thể tái lập**, thay vì những bài kiểm tra “xanh” phụ thuộc dữ liệu ngẫu nhiên của môi trường.
