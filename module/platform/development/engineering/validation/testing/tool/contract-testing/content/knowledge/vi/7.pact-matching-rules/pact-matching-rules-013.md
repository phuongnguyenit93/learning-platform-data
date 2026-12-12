# Đọc lỗi so khớp để điều chỉnh hợp đồng có căn cứ

Trong kiểm thử hợp đồng, một dòng báo lỗi kiểu *expected string but received number* có thể dẫn tới hai cách xử lý rất khác nhau. Nếu consumer thật sự cần chuỗi, provider đã thay đổi giao diện và cần được sửa hoặc chuyển đổi theo kế hoạch. Nếu consumer chỉ cần một con số nhưng Pact đang khóa nhầm giá trị ví dụ, cách sửa hợp lý có thể là điều chỉnh **matching rule**. Không đọc được ý nghĩa của lỗi, lập trình viên rất dễ “làm xanh test” bằng cách xóa assertion, thay matcher quá rộng hoặc sửa Pact theo response mới nhất — và vô tình cho phép một **breaking change** lọt qua.

Bài thuộc chương **Quy tắc khớp Pact** của module contract testing Java/Spring. Mục tiêu là thực hành đọc thông báo mismatch ở **Pact consumer test** và **Pact provider verification**, truy vết từ log tới HTTP request/response và JSONPath, nhận diện nguyên nhân gốc, đánh giá nhu cầu consumer, rồi điều chỉnh một trong bốn nơi đúng: **consumer code, provider implementation, fixture/provider state hoặc hợp đồng**. Ví dụ sử dụng Pact JVM, JUnit 5, Spring Boot, Pact Broker và liên hệ với Spring Cloud Contract trong CI/CD.

## 1. Đầu tiên phải biết test đang thất bại ở đâu

Một quy trình Pact thường có hai phép kiểm tra chính:

1. **Consumer contract test:** Pact mở mock server dựa trên interaction do consumer mô tả; HTTP client của consumer gọi mock; framework kiểm tra request có đúng không và trả về response mẫu để consumer test đọc.
2. **Provider verification:** verifier thực hiện các interaction đã được publish lên ứng dụng provider thật, sau khi chuẩn bị provider state; nó so sánh response thực với kỳ vọng trong Pact.

Cùng cụm từ “mismatch” nhưng cách suy luận khác nhau ở hai phía.

| Nơi xuất hiện lỗi | Điều thực sự được so khớp | Nhóm nên điều tra trước |
|---|---|---|
| Consumer Pact test, mock server báo unexpected request | Request **mã consumer gửi** so với request đã khai báo | HTTP client, method/path/query/headers/body và mock URL |
| Consumer test nhận mock response nhưng assertion fail | Cách consumer **giải mã/xử lý** response đã khai báo | DTO, JSON mapper, business logic hoặc kỳ vọng của test |
| Provider verification, status/header/body mismatch | Response của **provider thật** so với Pact consumer | Provider implementation, state fixture, serializer và contract |
| Provider verification không dựng được provider state | Điều kiện `given` không được chuẩn bị đúng | `@State` handler, database test, dependency ngoài |
| Broker/CI không tìm được Pact hoặc verification | Version, selector, publish hoặc environment metadata | Pipeline/participant identity, không phải JSON matcher ngay |
| SCC generated provider test hoặc Stub Runner fail | Contract DSL/test/stub của **Spring Cloud Contract** | DSL matcher, generated assertion, version stub |

**Nguyên tắc:** log của consumer mock không chứng minh provider thật bị lỗi, còn provider verification fail không tự động chứng minh consumer test đã viết sai. Hãy xác định test stage, pact file/version và participant trước khi thay matcher.

### 1.1. Một tương tác dùng xuyên suốt bài

Giả sử `checkout-service` cần lấy đơn hàng từ `orders-api`:

```http
GET /orders/ord-42 HTTP/1.1
Accept: application/json
```

Response mà checkout sử dụng:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "total": {
    "amount": 199.50,
    "currency": "VND"
  },
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
```

Checkout dùng `id` để gắn vào trạng thái giao dịch, `status` để quyết định cho phép thanh toán hay không, `total.amount` và `total.currency` để hiển thị tiền, `items` để tính số lượng. Trong một contract có giá trị, những trường này được mô tả đúng kiểu và đúng điều kiện nghiệp vụ. Dữ liệu ví dụ `ord-42` và `SKU-1` không nhất thiết là giá trị phải cố định ở mọi môi trường.

## 2. Anatomy của một thông báo mismatch

Một báo cáo có thể được chia thành các phần sau. Định dạng chính xác tùy Pact JVM version, Pact specification, test runner và reporter; đoạn sau **minh họa**, không phải log nguyên văn của mọi phiên bản:

```text
Verification failed for interaction:
  "checkout retrieves a confirmed order"
Provider state:
  "order ord-42 is confirmed"

Request: GET /orders/ord-42
Response mismatch at: $.body.total.amount

Expected: a number
Actual:   "199.50" (string)
Rule:     match by type (number)
```

Đọc theo thứ tự:

1. **Interaction description** — tên kịch bản nghiệp vụ nào đang thất bại?
2. **Provider state** — provider đã chuẩn bị đúng dữ liệu cho tình huống đó chưa?
3. **Direction** — request hay response đang được so khớp, ở consumer mock hay provider verifier?
4. **Location** — status, header, query, body, hay một JSONPath cụ thể như `$.body.total.amount`?
5. **Expected** — matcher yêu cầu gì: giá trị chính xác, kiểu dữ liệu, regex, số phần tử, hoặc presence?
6. **Actual** — ứng dụng thật đã gửi/trả điều gì?
7. **Rule** — luật so khớp nào đã áp dụng; có đang dùng luật mặc định thay vì matcher chuyên biệt không?

Với ví dụ trên, provider trả `"199.50"` **có dấu nháy**, tức là JSON string; matcher yêu cầu JSON number. Đây là **type mismatch**, không chỉ là chênh lệch nội dung. Không nên thay `decimalType` thành `stringType` trước khi biết consumer có parse chuỗi thành tiền hay không và API thực tế cam kết kiểu nào.

### 2.1. JSONPath và tên vị trí trong log

Ví dụ vị trí thường gặp:

| Vị trí minh họa | Ý nghĩa |
|---|---|
| `$.body.id` | Thuộc tính `id` của JSON response/request body |
| `$.body.total.amount` | Trường lồng trong object `total` |
| `$.body.items[0].sku` | Trường của phần tử array đầu tiên |
| `$.headers.Content-Type` | Header liên quan response/request; cú pháp thực tế có thể khác |
| `$.status` | HTTP status code, ví dụ 200 so với 404 |
| `$.query.page` | Tham số truy vấn, nếu reporter dùng biểu diễn path này |
| `$.body` | Toàn bộ body không được parse hoặc so khớp như kỳ vọng |

`$` là root trong cách diễn đạt path theo phong cách JSONPath. Một số reporter chỉ in `$.total.amount` hoặc `body: $.total.amount` thay vì `$.body.total.amount`. Cách hiển thị không làm thay đổi bước điều tra: tìm **vị trí dữ liệu** đang chịu matching rule nào, rồi xem giá trị thực tế tại vị trí đó.

## 3. Sáu loại mismatch cốt lõi phải phân biệt

| Loại | Ví dụ | Bản chất | Câu hỏi cần trả lời |
|---|---|---|---|
| **Presence / missing key** | Thiếu `total.currency` | Field hoặc object bắt buộc không hiện diện | Field có thật sự bắt buộc với consumer không? |
| **Type mismatch** | Number `199.50` thành string `"199.50"` | Sai JSON type | API và DTO đã cam kết kiểu gì? |
| **Value mismatch** | `status` từ `CONFIRMED` thành `CANCELLED` | Sai giá trị chính xác hoặc business enum | Giá trị cố định có ý nghĩa nghiệp vụ không? |
| **Pattern mismatch** | `id` không khớp regex | Sai định dạng | Regex đang bảo vệ format thực tế hay khóa dữ liệu mẫu? |
| **Collection mismatch** | `items` là object thay vì array, hoặc khác độ dài | Sai cấu trúc/số phần tử | Consumer cần array có quy tắc kích thước nào? |
| **Protocol mismatch** | 200 vs 404, sai `Content-Type`, sai method/path/query | Sai hợp đồng HTTP | Request đúng chưa? State test phù hợp chưa? |

Ngoài ra còn có **matcher configuration mismatch**: luật được định nghĩa sai đường dẫn, bị override hoặc không áp dụng như người viết tưởng. Ví dụ team dùng `stringValue("id", "ord-42")` rồi ngạc nhiên khi provider trả `ord-43` bị fail. Ở đây matcher đang yêu cầu **equality**, không phải “bất kỳ string”.

### 3.1. Missing, null, rỗng và extra key không giống nhau

Các JSON sau có nghĩa khác biệt:

```json
{}
```

```json
{"total": null}
```

```json
{"total": {}}
```

```json
{"total": {"currency": ""}}
```

```json
{"total": {"currency": "VND", "description": "Vietnamese dong"}}
```

Nếu contract yêu cầu `total.currency` là string, thì trường mất hoàn toàn, `total=null` và `total={}` không đáp ứng được cùng một đường dẫn. Chuỗi rỗng đúng kiểu string nhưng có thể không đúng quy tắc nghiệp vụ. Field `description` là một **trường bổ sung**: với Pact response matching thông thường, key bổ sung không có trong expectation thường được chấp nhận nếu các key bắt buộc vẫn khớp; song client deserializer vẫn có thể bị cấu hình từ chối unknown property.

Đừng chữa mismatch “missing field” bằng cách bỏ field đó khỏi Pact, trừ khi xác nhận consumer có thể hoạt động đúng khi field thiếu và đã có test cho hành vi đó.

## 4. Một quy trình chẩn đoán có căn cứ

Khi test fail, làm theo chuỗi điều tra trước khi thay code:

```mermaid
flowchart TD
    A["Nhận mismatch và xác định CI run"] --> B{"Fail ở đâu?"}
    B -->|Consumer mock| C["So request của client với Pact; kiểm tra client decode"]
    B -->|Provider verification| D["Kiểm tra state, request mà verifier gửi và response provider"]
    B -->|Broker/CI| E["Kiểm tra participant/version/selector/publish"]
    C --> F["Xác định path, rule, expected, actual"]
    D --> F
    F --> G{"Contract đang phản ánh nhu cầu consumer?"}
    G -->|Không| H["Điều chỉnh Pact và consumer test, mô tả lại nhu cầu thật"]
    G -->|Có| I{"Provider state có xác định?"}
    I -->|Không| J["Sửa dữ liệu fixture/handler và rerun"]
    I -->|Có| K["Sửa provider hoặc chuẩn bị chuyển đổi tương thích"]
    H --> L["Chạy consumer test rồi provider verification"]
    J --> L
    K --> L
    L --> M["Publish bằng chứng mới theo version đúng"]
```

Có thể ghi nhận kết quả trong một mẫu ngắn:

```text
Interaction: checkout retrieves a confirmed order
Stage: provider verification
Expected path: $.body.total.amount
Matching rule: number type
Actual: string "199.50"
Provider state: order ord-42 is confirmed
Consumer dependency: amount được đọc vào BigDecimal
API agreement: amount là JSON number
Root cause: serializer đã chuyển sang string
Decision: sửa serialization; không nới matcher
Regression: verify cả Pact cũ và mới trên provider build
```

Mẫu ghi chép ngắn này tạo **lý do** cho quyết định điều chỉnh hợp đồng, giúp reviewer không phải đoán vì sao matcher thay đổi.

## 5. Đọc lỗi ở consumer test: request không khớp mock server

Xét Pact consumer test:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class CheckoutOrderPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact confirmedOrder(PactDslWithProvider builder) {
        return builder
            .given("order ord-42 is confirmed")
            .uponReceiving("checkout retrieves a confirmed order")
                .method("GET")
                .path("/orders/ord-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("id", "ord-42")
                    .stringValue("status", "CONFIRMED")
                    .object("total")
                        .decimalType("amount", 199.50)
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "confirmedOrder")
    void canReadConfirmedOrder(MockServer server) {
        OrdersClient client = new OrdersClient(server.getUrl());
        OrderDetails order = client.fetch("ord-42");
        assertEquals("CONFIRMED", order.status());
    }
}
```

Đây là code minh họa Pact JVM JUnit 5; import, `OrdersClient` và DTO thuộc dự án cụ thể.

### 5.1. Sai method hoặc path

Giả sử client phát ra:

```http
GET /order/ord-42 HTTP/1.1
Accept: application/json
```

Pact mock đang đợi `GET /orders/ord-42`, nên đây là **request mismatch**. Điều chỉnh đầu tiên thường là sửa client URI. Chỉ sửa `.path("/order/ord-42")` trong Pact nếu đây thực sự là API mới đã thống nhất và provider sẽ hỗ trợ. Việc đổi Pact theo request lỗi của client chỉ để test pass là làm mất vai trò bảo vệ giao diện.

### 5.2. Sai query hoặc encoding

Pact yêu cầu:

```text
GET /orders?status=CONFIRMED&page=0&size=20
```

Nhưng client gửi `page=1` hoặc bỏ `status`. Nên kiểm tra:

- Endpoint có đánh số trang từ 0 hay 1 không?
- Client đang dùng URI builder hay nối chuỗi query bằng tay?
- Có tham số optional bị gửi thành chuỗi rỗng?
- Giá trị timestamp, dấu phẩy hoặc dấu cách có được URL-encode đúng không?
- Matcher có vô tình so sánh query dưới dạng raw string thay vì các thành phần mà công cụ hỗ trợ?

Không nên giả định thứ tự in các query parameters trong log nhất thiết là ý nghĩa nghiệp vụ: trong nhiều trường hợp query được xét theo tên/giá trị, nhưng trường hợp tham số lặp hoặc sort nhiều khóa có thể phụ thuộc thứ tự và công cụ. Hãy xem request đã parse và matcher thực tế của Pact JVM version đang dùng.

### 5.3. Sai headers

Nếu Pact khai báo:

```text
Accept: application/json
```

và client không gửi header đó, mismatch có thể là hợp lệ. Ngược lại, không nên khóa những header động như `User-Agent`, `Date`, trace IDs hoặc Authorization token vào Pact trừ khi chúng là điều kiện giao diện mà consumer thật sự cần.

HTTP header names là case-insensitive theo giao thức; nếu log ghi `Content-Type` khác `content-type`, phải kiểm tra matcher/reporting trước khi kết luận provider sai. Giá trị header có thể có parameter, ví dụ `application/json;charset=UTF-8`, khiến một kỳ vọng equality `application/json` quá chặt. Chỉ nới matcher nếu contract cho phép media type có charset hoặc parameter tương ứng.

### 5.4. Body request khác body expectation

Ví dụ contract mô tả:

```json
{"sku": "SKU-1", "quantity": 2}
```

Client gửi:

```json
{"sku": "SKU-1", "quantity": "2"}
```

Đây là khác biệt **number vs string** ở **request**. Nếu provider yêu cầu số, sửa serialization client; không thay contract thành string chỉ vì client code có bug. Phân biệt rule request và response: Pact thường có chính sách so khớp key bổ sung khác nhau giữa request và response; không suy ra response extra-key tolerance có hiệu lực y hệt cho request.

## 6. Đọc lỗi provider verification: response không khớp Pact

Tại bước provider verification, Pact verifier gửi request thực đến Spring Boot provider trong state đã khai báo, ví dụ:

```text
Interaction: checkout retrieves a confirmed order
Provider state: order ord-42 is confirmed
HTTP: GET /orders/ord-42
Expected status: 200
Actual status: 404
```

Phản xạ dễ mắc là đổi Pact thành `404` vì provider đã trả 404. Nhưng với state “order ... is confirmed”, response 404 có thể do:

- Handler `@State` chưa tạo đơn.
- Test kết nối nhầm database/schema.
- Đơn được tạo nhưng `GET` chạy ở transaction khác chưa thấy dữ liệu.
- Provider route hoặc ID mapping bị lỗi.
- Request trỏ nhầm port/base URL.
- Provider thật sự đã bỏ endpoint.

Cần kiểm tra **state và target trước**, sau đó mới đánh giá contract có sai hay không.

### 6.1. Ví dụ provider state trong Spring

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("orders-api")
@PactBroker
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orders;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ord-42 is confirmed")
    void confirmedOrder() {
        // Chỉ thao tác với database kiểm thử cô lập.
        orders.deleteAll();
        orders.save(orderFixture(
            "ord-42", "CONFIRMED", "199.50", "VND"
        ));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton; cần định nghĩa `orderFixture`, repository/entity, broker configuration và dependencies tương ứng. Khi verifier trả 404, xem dữ liệu từ `@State` có thực sự khả dụng tại thời điểm endpoint được gọi không. Nếu dùng transaction rollback tự động ở test thread nhưng HTTP server chạy thread/transaction khác, dữ liệu có thể chưa được commit; kiểm tra chiến lược seed/cleanup và isolation.

**Kết luận quan trọng:** mismatch response có thể là lỗi **môi trường xác minh** chứ không chỉ là breaking change hoặc matcher sai.

## 7. Phân biệt equality, type, regex và các matcher khác

Nhóm rất hay nhầm **giá trị ví dụ** với **điều kiện bắt buộc**. Pact DSL có nhiều matcher, và cách chúng được lưu trong Pact JSON tùy phiên bản specification.

| Ý định | Matcher/minh họa Pact DSL | Một mismatch hợp lệ |
|---|---|---|
| Phải bằng đúng giá trị trạng thái | `stringValue("status", "CONFIRMED")` | Provider trả `CANCELLED` |
| Phải là string bất kỳ | `stringType("id", "ord-42")` | Provider trả number thay vì string |
| Phải là number thập phân | `decimalType("amount", 199.50)` | Provider trả string `"199.50"` |
| Phải là số nguyên | `integerType("quantity", 2)` | Provider trả text hoặc kiểu khác không phù hợp |
| Phải theo định dạng cụ thể | `stringMatcher("id", "ord-[0-9]+", "ord-42")` | Provider trả `order-42` |
| Phải là array có các item theo mẫu | Matcher kiểu `eachLike`/`minArrayLike` tùy DSL | Một item sai shape hoặc số phần tử không phù hợp |

Tên API và lựa chọn matcher cụ thể cần đối chiếu với phiên bản Pact JVM đã ghim. Bảng chỉ giải thích **ý định** của các kiểu so khớp.

### 7.1. Khi nào nên thay equality thành type matcher?

Giả sử consumer chỉ cần `id` là một chuỗi dùng để hiển thị/lưu tham chiếu; ID thật có thể thay đổi giữa các môi trường. Pact hiện khóa:

```java
.stringValue("id", "ord-42")
```

Provider state tạo `ord-99` và verifier báo expected `ord-42`, actual `ord-99`. Quyết định đúng tùy trường hợp:

- Nếu kịch bản **đích danh** đơn `ord-42` và client gọi `GET /orders/ord-42`, trả `ord-99` là lỗi nghiệp vụ. **Giữ equality**, sửa fixture hoặc provider.
- Nếu endpoint là `GET /orders/current` và trả ID tùy môi trường, consumer không cần đúng `ord-42` mà chỉ cần string, thì **chuyển sang `stringType`** có thể hợp lý.
- Nếu ID có cấu trúc do API cam kết, cân nhắc regex cụ thể thay vì mọi string.

**Không nới matcher chỉ vì dữ liệu test khó cố định**; trước tiên xem liệu dữ liệu có nên cố định trong provider state hay không.

### 7.2. Khi nào nên khóa đúng giá trị?

`status` quyết định quy tắc thanh toán: consumer chỉ chấp nhận `CONFIRMED`. Nếu Pact dùng `stringType("status", "CONFIRMED")`, verifier có thể chấp nhận `CANCELLED` vì vẫn là string. Một mismatch nghiệp vụ quan trọng bị bỏ qua.

Khi interaction đã đặt tên “checkout retrieves a confirmed order”, nên dùng **giá trị chính xác `CONFIRMED`**. Với enum có nhiều trạng thái, tạo interaction khác cho nhánh client cần xử lý thay vì nới một matcher tới tất cả trạng thái.

### 7.3. Regex quá rộng và quá hẹp

Giả sử ID được cam kết theo mẫu `ord-<escape><digits></escape>`. Regex khái niệm:

```text
^ord-[0-9]+$
```

- `.*` chấp nhận cả chuỗi rỗng và những giá trị không thuộc định dạng ID mong muốn; quá lỏng nếu format thực sự quan trọng.
- `^ord-[0-9]{2}$` chỉ chấp nhận đúng hai chữ số; quá chặt nếu ID có thể dài hơn.
- `^ord-[0-9]+$` thể hiện đúng yêu cầu “tiền tố ord- và ít nhất một chữ số” trong ví dụ.

Cần lưu ý regex có thể được áp dụng theo quy tắc so khớp của thư viện; không tự suy ra mọi engine đều yêu cầu/không yêu cầu dấu neo `^` và `$` như nhau. Nếu ID có thêm UUID hoặc định dạng khác, phải thống nhất schema thực tế trước khi sửa pattern.

## 8. Array mismatch: length, element shape và thứ tự

Một response dạng danh sách:

```json
{
  "items": [
    {"sku": "SKU-1", "quantity": 2},
    {"sku": "SKU-2", "quantity": 1}
  ]
}
```

Có ít nhất bốn chiều khớp khác nhau:

1. `items` phải là **array**, không phải object hoặc string.
2. Mỗi phần tử có những trường/kiểu cần thiết (ví dụ `sku` string, `quantity` integer).
3. Số phần tử có quy tắc: đúng một, ít nhất một, có thể rỗng hay không giới hạn.
4. Thứ tự có ý nghĩa nghiệp vụ hay không.

Nếu contract dùng body mẫu hai phần tử **không có matcher cho array length**, verifier có thể so sánh theo vị trí và kích thước chặt hơn mong muốn. Ngược lại, dùng matcher kiểu `eachLike` có thể cho qua số phần tử khác khi consumer thực sự cần đúng một trang gồm hai item.

### 8.1. Ví dụ thông báo minh họa

```text
Mismatch at $.body.items
Expected: array with at least 1 item
Actual: []
Rule: minimum size = 1
```

Cần xác định:

- Consumer có chịu được giỏ hàng rỗng không?
- Interaction có đang mô tả đơn hàng “có ít nhất một dòng” hay “có thể rỗng”?
- Provider state đã tạo item chưa?
- API có thay đổi lọc hoặc pagination khiến trang rỗng?

Nếu dữ liệu giả lập cần có một item để checkout tính tổng, không nên bỏ `min 1` chỉ vì fixture sai; sửa state. Nếu consumer hỗ trợ giỏ hàng rỗng, tạo kịch bản rõ ràng cho response rỗng và kiểm tra nhánh consumer tương ứng.

### 8.2. Item thêm field khác với array thêm item

Trong Pact response matching, provider thêm field vào object item có thể được chấp nhận khi contract không phụ thuộc field đó. Nhưng **thêm phần tử mới vào array** là thay đổi về cardinality và có thể gặp matcher/logic khác. Nếu consumer phụ thuộc thứ tự, phải kiểm tra mối liên hệ giữa `sort` của request và thứ tự response, không chỉ kiểu item.

Một pattern phổ biến trong API danh sách là dùng matcher cho shape của **từng item**, rồi có test riêng với fixture cố định để kiểm tra **ngữ nghĩa lọc/sắp xếp**. Không có một matcher array duy nhất thay thế được toàn bộ test nghiệp vụ.

## 9. Tìm match rule thực sự trong pact file

Khi nhận mismatch, đừng chỉ nhìn raw response ví dụ trong test code. Pact JSON có thể chứa `matchingRules` (và `generators`) ở phần metadata/interaction. Ví dụ **rút gọn mang tính minh họa**, không phải layout cố định của mọi specification:

```json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "orders-api"},
  "interactions": [
    {
      "description": "checkout retrieves a confirmed order",
      "request": {
        "method": "GET",
        "path": "/orders/ord-42"
      },
      "response": {
        "status": 200,
        "body": {
          "id": "ord-42",
          "status": "CONFIRMED",
          "total": {
            "amount": 199.50,
            "currency": "VND"
          }
        },
        "matchingRules": {
          "body": {
            "$.id": {"matchers": [{"match": "type"}]},
            "$.total.amount": {
              "matchers": [{"match": "number"}]
            }
          }
        }
      }
    }
  ]
}
```

Hãy đọc cùng nhau:

- **Expected example**: `"id": "ord-42"` hoặc `"amount": 199.50`.
- **Rule áp dụng**: `id` type matcher; `amount` number matcher.
- **Default khi không có rule**: thường so sánh equality/structure theo quy tắc Pact của context/specification đó.
- **Path**: có thể khác ở Pact V3/V4 hoặc reporter; không chỉnh raw file bằng tay chỉ để ép verifier.

Trong những phiên bản Pact, path matcher cụ thể hơn có thể chiếm ưu tiên so với matcher bao trùm; loại rule kết hợp (AND/OR) cũng có thể quan trọng. Vì vậy **luôn kiểm tra matcher thực sự được verifier áp dụng** thay vì chỉ suy từ một DSL method ở source code.

### 9.1. Mismatch do matcher đặt sai path

Ví dụ developer nghĩ rằng `stringType("currency", "VND")` áp dụng cho `$.total.currency` nhưng thực tế viết nó tại object gốc sau khi đã `closeObject()`; file Pact có matcher cho `$.currency` thay vì `$.total.currency`. Khi provider trả `total.currency` đúng, verifier vẫn có thể báo missing `currency` ở gốc hoặc mismatches kỳ lạ.

Cách xử lý là quay lại Pact DSL, kiểm tra cặp `object("total")`/`closeObject()`, rồi sinh lại pact qua consumer test. **Không sửa trực tiếp JSON output** vì lần chạy test sau sẽ ghi đè và nguồn hợp đồng vẫn sai.

## 10. Header, status, content type và body không được đánh đồng

Một lỗi `Content-Type` có thể liên quan tới contract matcher hoặc serialization, không nhất thiết do JSON sai. Ví dụ:

```text
Expected:
  status: 200
  Content-Type: application/json

Actual:
  status: 200
  Content-Type: text/plain
  body: {"id":"ord-42"}
```

Body trông giống JSON nhưng provider tuyên bố trả text/plain. Client Spring `RestClient`/`WebClient` có thể chọn decoder theo media type; sai `Content-Type` có thể làm client thất bại. Nếu giao diện yêu cầu JSON, sửa provider header hoặc cấu hình message converter.

Một ví dụ khác:

```text
Expected status: 200
Actual status: 404
Body: {"code":"ORDER_NOT_FOUND"}
```

Đừng sửa status expectation cho phù hợp 404 nếu interaction đã nói “order ord-42 is confirmed”. Đây có thể là lỗi seed dữ liệu hoặc route, cần truy vết provider state trước.

Khi provider trả 500, cần kiểm tra application logs và dependency/test setup; mismatch status chỉ là **triệu chứng** của lỗi nội bộ. Khi response trả 204, việc mong có JSON body có thể sai theo hợp đồng; phải xác định đúng nhánh nghiệp vụ được consumer sử dụng.

### 10.1. Null body và JSON null

HTTP response **không có body** khác với body là chuỗi JSON `null`, và khác `{}`. Nếu contract kỳ vọng JSON object mà provider trả body trống, nguyên nhân có thể là:

- Controller trả `ResponseEntity<Void>` hoặc 204.
- Serializer xử lý nhầm DTO null.
- Exception handler trả response không có body.
- Content negotiation chọn sai representation.
- Provider fixture không tạo dữ liệu để serialize.

Đừng gắn matcher “nullable” một cách máy móc nếu client không thể xử lý null.

## 11. Một bảng quyết định: nên sửa ở đâu?

Mỗi mismatch cần có quyết định dựa trên **hợp đồng API đã thống nhất** và **nhu cầu của consumer**.

| Quan sát | Điều tra xác nhận | Sửa ở đâu thường hợp lý? | Cần tránh |
|---|---|---|---|
| Consumer gửi sai path, mock từ chối | Path công bố và code client khác nhau | **Consumer client** | Sửa Pact theo path bug |
| Consumer không đọc được JSON có thêm field | DTO/Jackson từ chối unknown properties | **Consumer deserialization** hoặc chính sách API | Buộc provider không bao giờ thêm field nếu không cần |
| Provider trả string thay number | Contract và DTO yêu cầu number | **Provider serializer/API** | Nới `decimalType` thành string |
| Pact khóa ngẫu nhiên một UUID nhưng consumer chỉ cần string | Không có phụ thuộc vào giá trị cụ thể | **Pact matcher** | Khóa fixture production-specific |
| `status` sai enum nghiệp vụ | Consumer rẽ nhánh dựa trên trạng thái | **Provider/fixture** | Dùng `stringType` để cho qua mọi trạng thái |
| Provider state không tạo được đơn | Database test thiếu/transaction không commit | **Test fixture/`@State`** | Đổi expected 200 thành 404 |
| Array rỗng khi interaction yêu cầu có item | Fixture bị thiếu item | **Fixture/provider** | Xóa điều kiện min size |
| Array rỗng là trường hợp hợp lệ consumer xử lý | Có flow “không có kết quả” | **Thêm interaction/test nhánh rỗng** | Bỏ mọi kiểm tra cardinality |
| Header sai do charset parameter hợp lệ | Contract chỉ cần JSON media type | **Matcher header** | Ép equality byte-for-byte vô ích |
| Broker thiếu verification | Pact version/selectors/publish sai | **CI metadata/selection** | Sửa body matcher không liên quan |
| Provider đổi endpoint được thống nhất công khai | Consumer cũ còn chạy? | **Kế hoạch versioning/compatibility** | Ghi đè pact/version cũ |

**Chỉ chỉnh contract khi sự thay đổi phản ánh đúng nhu cầu của consumer hoặc một thỏa thuận API mới.** Nếu implementation sai, giữ contract và sửa implementation. Nếu test environment sai, sửa fixture. Nếu client gửi sai, sửa client.

## 12. Quy trình tái hiện và thu hẹp lỗi

Một mismatch khó debug thường có nhiều yếu tố đồng thời: CI ngẫu nhiên fail, provider seed không ổn định, một endpoint phụ thuộc service ngoài, Pact file thay đổi giữa hai job.

Lộ trình điều tra có thể lặp lại:

1. **Định danh build:** ghi consumer version, provider version, Pact hash/version nếu có, branch và environment.
2. **Chọn một interaction:** chạy lại riêng kịch bản bị fail theo khả năng của test runner, tránh nhiễu từ toàn suite.
3. **Đóng băng dữ liệu:** dùng ID, timestamp, trạng thái và giá trị cố định trong test fixture.
4. **Ghi request/response thực:** method, URI, query, headers được phép log, HTTP status, JSON body đã che dữ liệu nhạy cảm.
5. **So khớp từng lớp:** protocol → body presence → path → type/value → matcher precedence.
6. **Xác định consumer dependency:** client code có thực sự đọc field và rẽ nhánh theo giá trị đó không?
7. **Đưa ra giả thuyết sửa:** client, provider, state hoặc Pact; ghi lý do.
8. **Thay đổi một nguyên nhân tại một thời điểm**; chạy lại consumer test và provider verification có liên quan.
9. **Kiểm tra phiên bản còn hoạt động** trong Pact Broker trước khi loại bỏ hành vi cũ.

Nếu thay cả matcher, provider serializer và fixture trong cùng một commit, khó xác định tác động thật. Một bản sửa có căn cứ thường chỉ đổi đúng nơi gây lỗi và bổ sung bài test đủ mạnh để chống tái diễn.

### 12.1. Cách đọc diff có ích hơn ảnh chụp log

Thay vì gửi toàn bộ log vài nghìn dòng, hãy trích bộ dữ liệu nhỏ nhất:

```text
FAILED INTERACTION
  checkout retrieves a confirmed order

PACT VERSION
  checkout-service@c84f2a1 -> orders-api

EXPECTED (matcher)
  response.body.total.amount : JSON number

ACTUAL
  response.body.total.amount : JSON string "199.50"

PROVIDER STATE
  order ord-42 is confirmed

API AGREEMENT
  total.amount must be numeric

CHANGE UNDER TEST
  replaced BigDecimal serializer with String formatting

PROPOSED ACTION
  revert serializer change, preserve decimal matcher

REGRESSION
  provider verification for deployed checkout versions
```

Cách này đủ để reviewer nhận diện nguyên nhân và đánh giá quyết định. Nếu test fail do credential, tuyệt đối không paste token hoặc cookie thật vào report/chat/CI artifact.

## 13. Trường hợp đặc biệt: mismatch vì dữ liệu động

Một số trường thay đổi ở mỗi request:

- `traceId`, `requestId`, UUID.
- `createdAt`, `updatedAt`, timestamp server.
- Giá trị tổng tiền tính theo dữ liệu hoặc khuyến mãi thay đổi.
- ID do database sinh.
- Thứ tự bản ghi khi database không có `ORDER BY` cố định.

Không nên mặc định khóa equality cho các trường đó. Hãy hỏi:

**Consumer có phụ thuộc vào điều gì?** Nếu chỉ đọc ID để liên kết request, matcher string/UUID-format có thể đủ. Nếu màn hình dùng timestamp để sắp xếp, cần định dạng và ngữ nghĩa thời gian; có thể yêu cầu matcher thời gian hoặc test nghiệp vụ với fixture cố định.

**Provider có trách nhiệm ổn định gì?** Nếu contract yêu cầu `status=CONFIRMED` khi provider state xác định, dùng đúng value matcher, dù field là string.

**Có nguồn ngẫu nhiên không kiểm soát?** Nếu test phụ thuộc `LocalDateTime.now()`, UUID random hoặc thứ tự database, hãy cô lập hoặc cố định dữ liệu trong test thay vì biến mọi matcher thành “any”.

### 13.1. Ví dụ mismatch do timestamp

```text
Expected: "2026-10-01T10:00:00Z"
Actual:   "2026-10-01T10:00:01Z"
Rule:     equality
```

Nếu consumer chỉ cần timestamp ISO 8601 hợp lệ, equality có thể quá chặt. Nhưng chỉ đổi thành `stringType` có thể chấp nhận `"tomorrow"` — cũng không đúng. Hãy cân nhắc matcher định dạng phù hợp với Pact JVM version và quy ước API, hoặc fixture cố định nếu cần kiểm tra chính xác mốc thời gian.

Nếu consumer dùng timestamp để xác định hết hạn token, **ngữ nghĩa về thời gian** cần test riêng; regex định dạng không chứng minh phép tính TTL chính xác.

## 14. Một case thực hành: sửa sai matcher hay sửa provider?

Xét hai interaction độc lập giữa `checkout-service` và `orders-api`.

### Tình huống A — matcher quá chặt

Consumer gọi `GET /orders/latest` và chỉ cần `id` là một string không rỗng. Contract hiện tại:

```java
.stringValue("id", "ord-42")
```

Provider trả:

```json
{"id": "ord-107"}
```

Verifier báo expected `ord-42`, actual `ord-107`. Sau khi kiểm tra client code, team xác nhận consumer **không phụ thuộc ID chính xác**, chỉ cần định danh. Đây là lý do hợp lệ để:

1. Thay equality bằng matcher type/format phù hợp, ví dụ `stringType("id", "ord-42")` nếu API chỉ cam kết string.
2. Giữ test client đọc/truyền ID thực tế từ mock response.
3. Không thay đổi endpoint hoặc giả định provider phải trả `ord-42`.
4. Chạy lại consumer test, sinh Pact mới theo **consumer version mới**.
5. Provider verify Pact mới, đánh giá khả năng triển khai qua Broker.

Nếu định dạng `ord-<digits>` là quy tắc công bố, regex cụ thể có thể tốt hơn matcher kiểu string. Không nên tự bịa yêu cầu định dạng khi API không cam kết.

### Tình huống B — provider vi phạm hợp đồng

Consumer gọi `GET /orders/ord-42`, cần `total.amount` là number:

```java
.object("total")
    .decimalType("amount", 199.50)
    .stringValue("currency", "VND")
.closeObject()
```

Provider phiên bản mới trả:

```json
{
  "total": {
    "amount": "199.50",
    "currency": "VND"
  }
}
```

Điều tra thấy serializer vừa đổi `BigDecimal` thành chuỗi có format hiển thị. Consumer deserializer đang đọc `BigDecimal` từ JSON number theo API đã cam kết. Đây là breaking change về kiểu. Quyết định phù hợp:

1. **Giữ matcher số** để tiếp tục bảo vệ consumer.
2. Sửa response DTO/serializer của provider trả JSON number.
3. Thêm regression test cho `total.amount`.
4. Chạy provider verification với pact của những consumer versions đang triển khai.
5. Nếu muốn chuyển sang string vì lý do nghiệp vụ, mở API version hoặc kế hoạch chuyển đổi consumer rõ ràng; không âm thầm sửa Pact để hợp thức hóa lỗi.

### Tình huống C — fixture sai làm lộ 404

Verifier mong 200 cho `order ord-42 is confirmed` nhưng nhận 404. Kiểm tra phát hiện `@State` seed đơn `ord-41`. Thao tác đúng là sửa fixture tạo đúng `ord-42` hoặc dùng state parameterization phù hợp, không đổi `.status(200)` thành `.status(404)`. Sau khi sửa state, kiểm tra lại provider thật.

Ba tình huống cho thấy **cùng một test fail không luôn chỉ đến cùng loại sửa đổi**: có khi matcher sai, có khi implementation sai, có khi dữ liệu test sai.

## 15. Đưa kết quả điều tra vào CI/CD và Pact Broker

Sau khi sửa, bằng chứng cần phản ánh **đúng phiên bản code** được kiểm tra.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant R as Release CI
    C->>C: Chạy Pact consumer tests và sinh Pact
    C->>B: Publish Pact + consumer SHA/branch
    P->>B: Chọn Pact của consumer versions liên quan
    P->>P: Seed @State, verify response provider thật
    P->>B: Publish result + provider SHA
    R->>B: can-i-deploy theo participant/version/environment
    B-->>R: Kết quả dựa trên bằng chứng
```

Giả sử một provider update làm hỏng `total.amount`. Đừng chỉ chạy provider verification với Pact mới nhất sau khi consumer được sửa để chấp nhận string: **các consumer versions đang ở production có thể vẫn cần number**. Việc chọn Pact cần xét deployments/releases của những consumer còn hoạt động, không chỉ head của nhánh chính.

Các kết quả nên phân biệt:

- **Mismatch đã sửa ở consumer test:** pact mới cần được sinh và publish với version consumer mới.
- **Mismatch đã sửa ở provider:** provider build mới phải verify với những Pact còn liên quan và publish result mới.
- **Mismatch do fixture/CI:** sửa state/test infrastructure và rerun; tránh publish một kết quả verification thành công khi chưa thực sự chạy provider.
- **Thiếu evidence:** không suy từ việc không có mismatch rằng ứng dụng an toàn; kiểm tra đúng Pact, selectors, results và deployment records.

`can-i-deploy` chỉ đáng tin khi Broker có thông tin Pact, verification và deployment chính xác. Nó không thay thế test nghiệp vụ, bảo mật, performance hay End-to-End cho luồng xuyên dịch vụ.

## 16. Liên hệ Spring Cloud Contract: mismatch khác cách sinh artifact

Trong Spring Cloud Contract (SCC), contract DSL Groovy/YAML có thể sinh provider tests và stub mappings. Nếu generated provider test báo mismatch JSONPath `$.total.amount`, các bước chẩn đoán tương tự:

1. Xem request/response thật của provider và contract DSL.
2. Tìm xem `bodyMatchers` đang dùng `byType()`, regex hay equality.
3. Kiểm tra fixture và trạng thái Spring Boot test.
4. Xác định consumer thật sự phụ thuộc kiểu/giá trị nào.
5. Chỉ sửa DSL matcher nếu yêu cầu giao diện thực sự thay đổi.

Ví dụ Groovy DSL rút gọn:

```groovy
Contract.make {
    description "checkout reads confirmed order total"

    request {
        method GET()
        urlPath("/orders/ord-42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "ord-42",
            total: [
                amount: 199.50,
                currency: "VND"
            ]
        )
        bodyMatchers {
            jsonPath('$.id', byType())
            jsonPath('$.total.amount', byType())
        }
    }
}
```

Cần kiểm tra quy tắc assertion mà SCC version sinh ra: SCC và Pact **không nhất thiết có cùng hành vi đối với các key bổ sung, array và cách áp dụng matcher**. Đừng copy một cách sửa matcher từ Pact sang SCC mà chưa xem generated provider test và stub behavior. Stub test xanh chỉ chứng minh client làm việc với stub đã tạo; provider runtime còn cần được verify với cùng contract.

## 17. Checklist điều chỉnh hợp đồng có căn cứ

- [ ] Đã xác định lỗi ở consumer mock, consumer assertion, provider verification hay CI/Broker.
- [ ] Đã ghi chính xác interaction description, participant, Pact version và provider state.
- [ ] Đã xác định vị trí mismatch: method/path/query/header/status/body/JSONPath.
- [ ] Đã phân biệt expected example với matching rule thực sự áp dụng.
- [ ] Đã phân loại missing/null/empty, type, value, regex, array cardinality hoặc protocol mismatch.
- [ ] Đã kiểm tra request/response thực tế bằng dữ liệu log đã che thông tin nhạy cảm.
- [ ] Đã xác định field/giá trị consumer thực sự sử dụng trong client code.
- [ ] Đã đối chiếu với API agreement, không chỉ với dữ liệu trả về gần nhất.
- [ ] Đã kiểm tra fixture, `@State` handler, database isolation và test target khi provider verify.
- [ ] Đã quyết định sửa đúng nơi: consumer, provider, fixture hoặc Pact matcher, kèm lý do.
- [ ] Không thay type/value matcher quá rộng chỉ để test xanh.
- [ ] Không xóa field bắt buộc khỏi contract khi consumer còn phụ thuộc.
- [ ] Với array, đã xem số lượng, shape và thứ tự; với trường động đã chọn matcher hoặc fixture phù hợp.
- [ ] Mọi sửa đổi Pact đều được tái sinh từ consumer test, không sửa raw Pact JSON bằng tay.
- [ ] Đã rerun consumer test và provider verification liên quan; không báo thành công nếu thiếu bằng chứng.
- [ ] Pact/verification result được publish theo version bất biến và kiểm tra tác động tới consumer versions còn triển khai.
- [ ] Đã có regression test cho thay đổi từng gây mismatch.
- [ ] Nếu dùng Spring Cloud Contract, đã xem matcher DSL và assertion sinh ra theo toolchain thực tế.

## Kết luận

**Đọc lỗi so khớp để điều chỉnh hợp đồng có căn cứ** là kỹ năng kết nối log kỹ thuật với nhu cầu tích hợp. Cần nhận diện **đúng test stage**, giải mã **vị trí và rule gây mismatch**, đối chiếu **expected với actual**, rồi hỏi **consumer có thực sự phụ thuộc điều kiện này không**. Một type mismatch có thể là breaking change; một equality mismatch có thể chỉ là matcher quá chặt; một status mismatch có thể đến từ provider state sai — vì vậy không có “sửa mọi mismatch bằng nới matcher”.

Trong Java/Spring, Pact consumer test bảo vệ request và cách client xử lý response; Pact provider verification bảo vệ khả năng provider thực hiện những interaction được publish; Pact Broker gắn bằng chứng với phiên bản đang hoạt động. Khi mỗi quyết định sửa contract có lý do rõ, test được chạy lại và kết quả được publish đúng version, các nhóm mới có cơ sở phát hiện thay đổi phá vỡ tích hợp sớm mà không biến hợp đồng thành một bộ assertion vô nghĩa.

