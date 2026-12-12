# Quy tắc khớp (matcher) và giá trị ví dụ trong Pact

Trong **consumer-driven contract testing**, một phản hồi JSON mẫu có thể đủ để mock server trả dữ liệu cho mã client, nhưng chưa đủ để diễn tả **những phản hồi nào của provider được chấp nhận**. Ví dụ, consumer có thể đọc mọi mã đơn hàng dạng `ORD-<số>` và mọi số tiền nguyên không âm. Nếu hợp đồng vô tình yêu cầu mã luôn là `ORD-42` và tiền luôn bằng `125000`, provider verification sẽ báo lỗi khi provider trả giá trị mới hoàn toàn hợp lệ. Ngược lại, nếu kiểm tra mọi trường chỉ bằng kiểu `string`, một thay đổi `status` từ `PAID` sang `CANCELLED` có thể lọt qua dù consumer không xử lý được trạng thái này.

Pact giải quyết bài toán bằng cách lưu **giá trị ví dụ (example value)** cùng **quy tắc khớp (matching rule/matcher)**. Bài thuộc chương **Quy tắc khớp Pact**, trong mô-đun kiểm thử hợp đồng Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Trọng tâm là hiểu hai thành phần này hoạt động khác nhau trong consumer test, provider verification và CI/CD; chọn đúng matcher cho các kiểu dữ liệu; đọc kết quả so khớp; và tránh những hợp đồng quá chặt hoặc quá lỏng.

> **Mục tiêu:** Sau bài này, bạn có thể giải thích vì sao mock server trả `ORD-42` nhưng provider trả `ORD-73` vẫn có thể pass; viết Pact JVM DSL khai báo exact/type/regex/array matcher; nhận biết giới hạn của matcher đối với nghiệp vụ; và review tác động của thay đổi matcher khi publish hợp đồng.

## 1. Một response mẫu, nhiều hợp đồng có thể khác nhau

Giả sử `checkout-web` gọi Spring Boot service `order-service`:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response minh họa:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": 125000,
  "customerName": "Lan"
}
```

Một nhóm có thể muốn:

- `orderId` là mã bắt đầu bằng `ORD-`, sau đó là chữ số.
- `status` phải **chính xác** bằng `PAID` trong kịch bản đơn đã thanh toán.
- `currency` phải **chính xác** bằng `VND` vì màn hình chỉ hỗ trợ VND.
- `totalAmount` phải là **số nguyên**; giá trị thay đổi giữa các đơn.
- `customerName` phải là **chuỗi**; không bắt buộc đúng tên `Lan`.

Một nhóm khác có thể cần `orderId` trả đúng mã trên URL, hoặc `totalAmount` không âm. JSON ví dụ giống nhau nhưng **hợp đồng khác nhau**, vì phụ thuộc thực tế của consumer khác nhau.

Đó là lý do người viết Pact không nên hỏi “body mẫu trông như thế nào?” rồi dừng lại, mà phải hỏi tiếp **“provider trả những giá trị nào thì client vẫn hoạt động đúng?”**.

## 2. Định nghĩa tách bạch: example và matcher

**Giá trị ví dụ** là dữ liệu cụ thể dùng để tạo request/response mẫu, sinh stub, giúp client deserialize và quan sát hành vi. Mock server phải trả một body cụ thể, không thể gửi khái niệm trừu tượng “một chuỗi bất kỳ”.

**Matcher** là điều kiện dùng để đánh giá một giá trị thực tế có phù hợp với phần hợp đồng tương ứng hay không: bằng đúng giá trị, đúng kiểu, thỏa biểu thức chính quy, đúng cấu trúc một mảng, v.v.

| Thành phần | Giá trị ví dụ | Matcher |
|---|---|---|
| Mục đích | Tạo một dữ liệu mẫu có thể gửi/nhận | Xác định tập giá trị được chấp nhận |
| Ví dụ | `"ORD-42"` | Regex `^ORD-[0-9]+$` |
| Khi consumer chạy với Pact mock server | Có thể xuất hiện trong response mock | Có thể dùng để so request gửi đến mock server |
| Khi provider verification chạy | Có thể dùng trong request gửi provider hoặc ngữ cảnh mẫu | Dùng để đối chiếu response thật theo các quy tắc đã khai báo |
| Nếu thay đổi | Có thể chỉ thay dữ liệu mô phỏng | Có thể thay điều kiện tương thích của hợp đồng |
| Sai lầm phổ biến | Tưởng mọi giá trị mẫu đều là giá trị cố định bắt buộc | Dùng matcher quá rộng khiến test không bảo vệ phụ thuộc consumer |

Trong nhiều trường hợp, **nếu không khai báo matcher riêng**, Pact so giá trị thực tế với giá trị ví dụ theo kiểu **exact/equality** tại vị trí đó. Điều này quan trọng: `"ORD-42"` trong Pact file không tự động có nghĩa “mọi mã bắt đầu bằng ORD đều hợp lệ”.

### Ví dụ bằng một trường duy nhất

Giả sử Pact DSL khai báo:

```java
// Chỉ là ví dụ cụ thể; kỳ vọng mặc định có thể là exact.
.stringValue("orderId", "ORD-42")

// Có matcher: mã khác vẫn có thể hợp lệ nếu khớp regex.
.stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
```

Cả hai khai báo có thể tạo response mẫu với `"orderId": "ORD-42"`. Nhưng trong provider verification, chúng không chấp nhận cùng tập dữ liệu.

## 3. Matcher ở hai chiều của một HTTP interaction

Một Pact HTTP interaction thường có:

```text
Provider state: "order ORD-42 is paid"

Request:
    GET /orders/ORD-42
    Accept: application/json

Response:
    200 OK
    Content-Type: application/json
    JSON body + matching rules
```

Tùy matcher được đặt ở đâu, trách nhiệm kiểm tra khác nhau:

**Chiều request (consumer → Pact MockServer):** Consumer test gọi mã HTTP client thật. Pact mock server kiểm tra method, path, query, header và body thực tế mà client gửi có phù hợp với tương tác đã khai báo không. Nếu request body có matcher, mock server áp dụng quy tắc phù hợp cho request.

**Chiều response (provider → consumer):** Consumer test nhận **response ví dụ** do mock server trả và kiểm tra mã client xử lý nó. Sau đó, trong **provider verification**, Pact gọi ứng dụng provider thật và so response thực tế với response expectation/matching rules của hợp đồng.

Sơ đồ:

```mermaid
sequenceDiagram
    participant T as Consumer Pact test
    participant C as HTTP client thật
    participant M as Pact MockServer
    participant P as Provider thật
    T->>M: Khởi động với ví dụ + matcher
    T->>C: Gọi nghiệp vụ
    C->>M: HTTP request thực
    M->>M: So request theo contract
    M-->>C: HTTP response ví dụ
    C-->>T: DTO đã giải mã
    Note over T,M: Xuất Pact file sau consumer test
    Note over M,P: Ở pipeline provider riêng
    M->>P: Verification dùng request trong Pact
    P-->>M: HTTP response thực
    M->>M: So response bằng matching rules
```

Trong sơ đồ, mũi tên ở giai đoạn provider mang ý nghĩa minh họa **quy trình verifier dùng hợp đồng**; mock server consumer không phải thành phần trực tiếp thực hiện provider verification trong cùng phiên chạy. Hai bài test có vai trò và môi trường riêng.

## 4. Các mức độ so khớp cần nhận diện

| Loại | Kỳ vọng tiêu biểu | Giá trị pass | Giá trị fail |
|---|---|---|---|
| Exact | `status = "PAID"` | `"PAID"` | `"CANCELLED"` |
| String type | `customerName` là chuỗi | `"Minh"` | `17`, `null` |
| Integer type | `totalAmount` là số nguyên | `150000` | `"150000"`, `12.5` |
| Decimal/number type | `discountRate` thuộc kiểu số thập phân theo matcher được chọn | `0.1` | `"0.1"` |
| Boolean type | `giftWrapped` là boolean | `false` | `"false"` |
| Regex | `orderId` khớp `^ORD-[0-9]+$` | `"ORD-73"` | `"ORDER-73"` |
| Mảng lặp cấu trúc | `items` có phần tử đúng cấu trúc | Mảng một hay nhiều phần tử hợp lệ theo cardinality | Phần tử sai kiểu |
| Ngày/giờ theo format | `createdAt` là thời gian đúng định dạng | Chuỗi đúng pattern đã chọn | Chuỗi không đúng format |

Cột “pass/fail” minh họa **quy tắc đang xét**, không khẳng định toàn bộ response đã pass. Một trường `orderId` hợp lệ vẫn có thể thuộc sai người dùng hoặc không tương ứng đơn được yêu cầu. Matcher chỉ chứng minh những ràng buộc nó thể hiện.

Cú pháp và độ chính xác của từng matcher có thể khác nhau theo **phiên bản Pact JVM, phiên bản Pact specification và DSL**. Khi áp dụng, nên đọc matching rules được sinh và chạy provider verification để xác minh ý định.

## 5. Pact JVM DSL: khai báo response vừa có mẫu vừa có matcher

Ví dụ sau minh họa consumer interaction trong Pact JVM. `PactDslJsonBody` cho phép đặt các matcher JSON. Phần test JUnit đầy đủ xuất hiện ở mục sau.

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
        .stringValue("status", "PAID")
        .stringValue("currency", "VND")
        .integerType("totalAmount", 125000L)
        .stringType("customerName", "Lan")
        .booleanType("giftWrapped", false);

    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads a paid order")
        .path("/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(body)
        .toPact();
}
```

Phân tích từng dòng:

| DSL | Dữ liệu ví dụ mock server trả | Quy tắc khi xác minh provider |
|---|---|---|
| `stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")` | `"ORD-42"` | Chuỗi khớp mẫu `^ORD-[0-9]+$` |
| `stringValue("status", "PAID")` | `"PAID"` | Khớp chính xác `PAID` |
| `stringValue("currency", "VND")` | `"VND"` | Khớp chính xác `VND` |
| `integerType("totalAmount", 125000L)` | `125000` | Giá trị JSON thuộc kiểu số nguyên |
| `stringType("customerName", "Lan")` | `"Lan"` | Giá trị JSON thuộc kiểu chuỗi |
| `booleanType("giftWrapped", false)` | `false` | Giá trị JSON thuộc kiểu boolean |

**Điểm quan trọng:** Pact mock server trả những giá trị ví dụ trong tương tác. Provider thật có thể trả `totalAmount = 150000`, `customerName = "Hà"` hoặc `giftWrapped = true` và vẫn thỏa **matcher kiểu**, miễn các trường exact/regex còn lại cũng đáp ứng.

Ví dụ này chưa yêu cầu `totalAmount >= 0`, `customerName` không rỗng hoặc `orderId` phản ánh đúng tài nguyên URL. Các ràng buộc đó phải được mô tả thêm bằng matcher thích hợp hoặc kiểm thử riêng nếu consumer phụ thuộc.

## 6. Dùng chính client production trong consumer test

Một Pact consumer test đúng nghĩa nên gọi HTTP client thật qua `MockServer`. Dưới đây là phần test minh họa cùng interaction `paidOrder` ở mục 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "order-service")
class OrderClientPactTest {

    // Đặt phương thức @Pact paidOrder(...) ở mục 5 trong lớp này.

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsPaidOrder(MockServer mockServer) {
        OrderClient client = new OrderClient(
            RestClient.builder(),
            mockServer.getUrl()
        );

        OrderView result = client.findById("ORD-42");

        assertEquals("ORD-42", result.orderId());
        assertEquals("PAID", result.status());
        assertEquals(125000L, result.totalAmount());
        assertEquals("Lan", result.customerName());
    }
}
```

`OrderClient` và `OrderView` là các lớp production/DTO minh họa của ứng dụng; phần này cần import, dependency và phương thức client tương ứng để biên dịch. `mockServer.getUrl()` là base URL động. Khi test chạy, Pact mock server xác minh request thực tế của client và trả **response mẫu** đã khai báo.

Nếu bạn thay toàn bộ `OrderClient` bằng Mockito mock và trả thủ công `OrderView`, test sẽ không chứng minh request HTTP đúng hợp đồng. Nếu client vô tình gọi provider thật thay vì `mockServer.getUrl()`, cũng mất giá trị xác minh tương tác consumer.

**Giới hạn của test:** Client xử lý được `totalAmount = 125000` chưa có nghĩa đã được kiểm tra với mọi số nguyên. Những unit/component test bổ sung có thể dùng giá trị biên hoặc tình huống lỗi. Pact response matcher thể hiện tiêu chí provider verification, còn JUnit assertion xác minh hành vi của client với **dữ liệu ví dụ cụ thể**.

## 7. Bảng thử nghiệm: cùng một body mẫu, kết quả xác minh khác nhau

Giả sử request và provider state đã hợp lệ, chỉ tập trung vào `orderId` và `totalAmount`:

| Response thực tế | `orderId` exact `ORD-42` | `orderId` regex `^ORD-[0-9]+$` | `totalAmount` exact `125000` | `totalAmount` integer type |
|---|---:|---:|---:|---:|
| `ORD-42` và `125000` | Pass | Pass | Pass | Pass |
| `ORD-73` và `125000` | Fail | Pass | Pass | Pass |
| `ORD-42` và `150000` | Pass | Pass | Fail | Pass |
| `X-42` và `125000` | Fail | Fail | Pass | Pass |
| `ORD-42` và `"125000"` | Pass | Pass | Fail | Fail |
| `ORD-42` và `12.5` | Pass | Pass | Fail | Fail (đối với integer matcher) |
| `ORD-42` và `null` | Pass | Pass | Fail | Fail |

Để đánh giá **cả response**, phải kết hợp các kỳ vọng trên **tất cả vị trí liên quan**. Chẳng hạn status thay từ `PAID` sang `CANCELLED` sẽ khiến interaction thất bại nếu status được khai báo exact, ngay cả khi ID và số tiền đều hợp lệ.

Một điều cần lưu ý: nếu dùng regex quá rộng `.*` cho `orderId`, provider có thể trả chuỗi rỗng hoặc giá trị không giống mã đơn hàng mà vẫn được regex chấp nhận. Matcher chính xác là cách biểu đạt yêu cầu, không phải đơn thuần “càng linh hoạt càng tốt”.

## 8. Cẩn trọng với regex: quá rộng, quá hẹp và escaping

Một matcher regex phù hợp phải phản ánh đúng định dạng mà consumer thật sự sử dụng.

Ví dụ mã `ORD-42`:

- `^ORD-[0-9]+$`: một hoặc nhiều chữ số sau `ORD-`.
- `^ORD-[0-9]{6}$`: bắt buộc **đúng sáu chữ số**.
- `ORD-[0-9]+`: không gắn đầu/cuối; có thể tạo khác biệt tùy chế độ so khớp của thư viện.
- `.*`: quá rộng, hầu như không bảo vệ định dạng.
- `^ORD-42$`: tương đương khóa chặt một mã trong ví dụ, thường không cần thiết.

Khi viết Java, biểu thức chính quy còn phải qua **cú pháp Java string literal**. Để tránh nhầm escaping, dùng `[0-9]` thường dễ đọc:

```java
.stringMatcher("orderId", "^ORD-[0-9]+$", "ORD-42")
```

Nếu dùng dạng `\d` trong regex, mã Java phải escape dấu gạch chéo ngược, ví dụ `"^ORD-\\d+$"`. Sau đó Pact serializer còn lưu chuỗi trong JSON của Pact file theo escaping JSON. **Đừng suy luận bằng cách nhìn một lớp escape duy nhất** khi kiểm tra tệp đã sinh.

### Regex không kiểm tra mọi tính chất nghiệp vụ

Regex `^ORD-[0-9]+$` không bảo đảm:

- Đơn hàng tồn tại trong cơ sở dữ liệu.
- Đơn hàng thuộc người dùng đã xác thực.
- `orderId` trong body khớp đúng ID của URL.
- `totalAmount` khớp số tiền thực tế của đơn.
- Giá trị có ý nghĩa theo trạng thái nghiệp vụ.

Những điều đó cần provider state, quy tắc ứng dụng và các kiểm thử phù hợp. Một matcher định dạng **không thay thế kiểm thử nghiệp vụ**.

## 9. Exact matcher: khi nào thực sự cần khóa giá trị?

Không phải mọi trường đều cần matcher linh hoạt. **Exact matching** rất quan trọng khi consumer phụ thuộc đúng giá trị:

- HTTP status `200` cho nhánh thành công.
- Trạng thái nghiệp vụ `PAID` khi màn hình chỉ xử lý đơn đã thanh toán.
- Mã tiền tệ `VND` khi consumer chỉ biết hiển thị/định giá VND.
- Một enum case làm thay đổi logic hiển thị.
- Trường ID phải bằng đúng fixture của kịch bản nếu yêu cầu là kiểm tra bản ghi được request.

Ví dụ:

```java
.stringValue("status", "PAID")
.stringValue("currency", "VND")
```

Nếu đổi cả hai sang `stringType`, provider có thể trả `"UNKNOWN"` hoặc `"USD"` và vẫn đạt kiểu chuỗi. Khi consumer không xử lý những giá trị ấy, hợp đồng đã bị **nới quá mức**.

Ngược lại, nếu consumer chỉ hiển thị tên khách hàng, không phụ thuộc tên chính xác, việc dùng:

```java
.stringValue("customerName", "Lan")
```

có thể khóa chặt dữ liệu ngẫu nhiên. Khi provider trả tên khác đúng kiểu, verification có thể thất bại vô lý. Sự lựa chọn phải xuất phát từ **phụ thuộc của consumer**, không phải thói quen dùng toàn bộ snapshot.

## 10. Type matcher: kiểu đúng chưa chắc giá trị hợp lệ

Với các helper dạng `stringType`, `integerType`, `decimalType` hoặc `booleanType`, cần phân biệt **kiểu JSON** và **ràng buộc nghiệp vụ**.

Ví dụ:

```json
{
  "totalAmount": -500,
  "customerName": "",
  "giftWrapped": true
}
```

Body này có thể đáp ứng các matcher kiểu tương ứng:

- `-500` vẫn là số nguyên dù không hợp lệ nếu tiền phải không âm.
- `""` vẫn là chuỗi dù UI yêu cầu tên không rỗng.
- `true` là boolean nhưng không nói lên tính đúng đắn của trạng thái quà tặng.

Nếu consumer thực sự cần `totalAmount >= 0`, cần ràng buộc khác được công cụ hỗ trợ hoặc một test bổ sung. Nếu cần chuỗi không rỗng, regex thích hợp hoặc kiểm thử domain có thể đáp ứng. Nếu provider trả số tiền ở dạng `"125000"` (chuỗi JSON), integer matcher sẽ không tự chấp nhận chỉ vì chuỗi đó có thể parse thành số.

Với giá trị số thập phân, cân nhắc representation: `0.1` là một JSON number, còn `"0.1"` là JSON string. Matcher `integer` khác matcher số thập phân/`number`. Chi tiết phân loại và so khớp số giữa các phiên bản thư viện cần kiểm chứng khi chọn API cụ thể.

## 11. Mảng và cấu trúc lặp: ví dụ một phần tử không có nghĩa luôn một phần tử

Giả sử endpoint trả danh sách mặt hàng:

```json
{
  "items": [
    { "sku": "SKU-A", "quantity": 2 }
  ]
}
```

Nếu consumer chỉ cần một array có **ít nhất một item**, trong đó mỗi item có `sku` là chuỗi và `quantity` là số nguyên, có thể dùng mẫu Pact JVM DSL:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .minArrayLike("items", 1)
        .stringType("sku", "SKU-A")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

Ý nghĩa:

1. `"SKU-A"` và `2` là **ví dụ cho một phần tử** được tạo để mock server trả response có dữ liệu.
2. `minArrayLike("items", 1)` biểu đạt yêu cầu ít nhất một phần tử.
3. Mỗi phần tử thực tế phải đáp ứng các quy tắc đã khai báo cho cấu trúc lặp.
4. Kết quả không tự bảo đảm mọi `sku` là duy nhất, `quantity > 0`, hoặc các item được sắp theo `sku`.

Nếu API cho phép mảng rỗng, ràng buộc minimum 1 sẽ quá chặt. Nếu API cam kết đúng hai phần tử với vị trí có ý nghĩa nghiệp vụ, matcher “mảng các item cùng kiểu” lại quá lỏng. Pact có các helper và matcher cho array, nhưng **cardinality, vị trí và tính duy nhất là những yêu cầu khác nhau**; cần xem phiên bản Pact JVM hỗ trợ API nào và chọn phù hợp.

### Khi thứ tự quan trọng

Hai mảng:

```json
["CREATED", "PAID"]
```

và:

```json
["PAID", "CREATED"]
```

có cùng các chuỗi nhưng khác thứ tự. Nếu consumer vẽ timeline dựa vào vị trí, cần quy tắc hoặc test thể hiện thứ tự. Matcher lặp chỉ kiểm tra kiểu không tự biết `CREATED` phải đứng trước `PAID`.

Ngược lại, với danh sách quyền mà consumer coi như tập hợp, ép exact order có thể tạo false negative khi provider đổi thứ tự mà vẫn giữ cùng quyền. Chọn matcher theo ngữ nghĩa từng endpoint.

## 12. Trường thiếu, `null`, trường tùy chọn và trường dư

Bốn body sau có ý nghĩa khác nhau:

```json
{ "customerName": "Lan" }
```

```json
{ "customerName": "" }
```

```json
{ "customerName": null }
```

```json
{}
```

- **Có chuỗi hợp lệ:** Trường hiện diện và thuộc kiểu chuỗi.
- **Chuỗi rỗng:** Vẫn có thể thỏa type matcher chuỗi, nhưng không thỏa quy tắc không rỗng nếu có.
- **`null`:** Không phải chuỗi; nếu consumer có thể nhận null, cần mô tả rõ yêu cầu đó.
- **Thiếu trường:** Khác null. Nếu code Java không có default phù hợp, DTO có thể bị thiếu dữ liệu và gây lỗi.

Matcher gắn vào đường dẫn JSON thường là ràng buộc tại **vị trí đã khai báo**, không có nghĩa Pact tự chấp nhận trường biến mất. Cách đặc tả trường tùy chọn/nullability phụ thuộc các matcher và Pact spec/version. Đừng mặc định “có `stringType` nên field có thể mất”.

### Provider thêm trường mới

Response có thêm `internalNote` thường không làm hỏng consumer bỏ qua field lạ. Pact thường dùng cách so khớp response hướng về những trường consumer yêu cầu, nhưng chi tiết xử lý thuộc tính thừa phụ thuộc **kiểu body, matcher và phiên bản**. Không nên suy luận rằng mọi trường thêm luôn tương thích: một Jackson deserializer cấu hình từ chối unknown property hoặc một schema đóng có thể khiến client lỗi. Hãy test đúng hành vi của client trong các trường hợp có rủi ro.

## 13. Matcher trên request: để MockServer kiểm tra mã client

Đừng chỉ nghĩ matcher dành cho response. Consumer gửi request thật đến Pact MockServer, và request cũng có các vị trí cần so khớp.

Ví dụ consumer gọi API tạo đơn:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "CUS-7",
  "quantity": 2
}
```

Tùy phụ thuộc thực tế, consumer muốn xác minh request có `customerId` dạng `CUS-<số>` và `quantity` nguyên. Pact DSL minh họa:

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact createOrder(PactDslWithProvider builder) {
    PactDslJsonBody requestBody = new PactDslJsonBody()
        .stringMatcher("customerId", "^CUS-[0-9]+$", "CUS-7")
        .integerType("quantity", 2);

    return builder
        .uponReceiving("checkout creates an order")
        .path("/orders")
        .method("POST")
        .headers(Map.of("Content-Type", "application/json"))
        .body(requestBody)
        .willRespondWith()
        .status(201)
        .toPact();
}
```

Mock server áp dụng các request expectation khi consumer client gửi request. Nếu consumer tự ý đổi `customerId` từ chuỗi sang số JSON, Pact có thể phát hiện qua matcher. Nhưng nếu consumer luôn gửi chính `CUS-7` trong test, nó chưa chứng minh mã client gửi đúng tất cả ID khả dĩ; nên bổ sung test khi dữ liệu động quan trọng.

**Tránh nới matcher request quá rộng chỉ để test pass.** Nếu consumer được yêu cầu gửi một mã định dạng cụ thể, matcher `stringType` có thể bỏ lọt mã sai định dạng. Nếu giao thức bắt buộc một header hoặc status, đừng chỉ kiểm tra JSON body mà bỏ qua các thành phần khác.

## 14. Header, path và query cũng có thể cần quy tắc

Hợp đồng HTTP không chỉ có JSON. Consumer thường phụ thuộc:

- **Path:** `/orders/ORD-42`.
- **Method:** `GET`, `POST`.
- **Query:** `status=PAID`, `page=0` hoặc `sort=createdAt,desc`.
- **Header:** `Accept`, `Content-Type`, mã trace hoặc token ở định dạng xác định.
- **Status:** `200`, `201`, `404`, v.v.

Một giá trị cố định có thể đúng với method hoặc status, nhưng không phù hợp với header thay đổi mỗi request như correlation ID. Với các giá trị động, có thể cần matcher cho header/path/query theo DSL/Pact spec mà dự án dùng; matcher và API cụ thể cho vị trí ngoài JSON body có thể khác nhau theo phiên bản.

### Ví dụ review

Nếu consumer gửi:

```http
GET /orders/ORD-42?expand=items
Accept: application/json
X-Correlation-Id: 8b4e5c31-0ea4-4a4d-81f1-91c07df4eb2f
```

`X-Correlation-Id` có thể là UUID mới mỗi lần gọi. Nếu yêu cầu chỉ là “header có định dạng UUID”, việc khóa exact UUID của ví dụ có thể làm test mong manh. Nhưng nếu handler provider phụ thuộc header bắt buộc, cũng không nên bỏ kiểm tra hoàn toàn.

Tương tự, nếu `expand=items` thay đổi response và consumer cần nó, request contract phải thể hiện query đó. Matcher body dù tốt đến đâu cũng không cứu được lỗi client bỏ quên query parameter.

## 15. Giá trị ví dụ nên được chọn thế nào?

Ví dụ tốt có các đặc tính:

1. **Hợp lệ với matcher của chính nó.** Một `stringMatcher` yêu cầu `^ORD-[0-9]+$` nhưng example `"foo"` là đặc tả mâu thuẫn.
2. **Có ý nghĩa với hành vi consumer.** Nếu UI hiển thị số tiền, ví dụ `125000` giúp assert rõ ràng hơn một số mặc định 0 vô nghĩa.
3. **Ổn định trong test.** Tránh phụ thuộc thời gian hiện tại, ID ngẫu nhiên không kiểm soát, môi trường dùng chung.
4. **Không chứa dữ liệu nhạy cảm thật.** Dùng mã đơn, tên khách hàng, email, token và địa chỉ giả phục vụ kiểm thử.
5. **Không khóa điều không cần khóa.** Nếu consumer xử lý mọi tên, đưa ra một tên mẫu rồi dùng `stringType` thay vì exact.
6. **Bao phủ trường hợp có ý nghĩa.** Bên cạnh trường hợp thành công, cần interaction riêng cho lỗi như `404` hoặc `409` nếu consumer xử lý chúng.

Không có “giá trị mẫu tốt nhất” cho mọi tình huống. Chọn dữ liệu để test consumer dễ đọc, dễ tái lập, đồng thời matcher phản ánh đúng tập dữ liệu provider được phép trả.

### Mẫu không nên quá đơn giản để che giấu lỗi

Nếu ví dụ `totalAmount = 0`, một client bị lỗi khiến số tiền luôn bằng 0 vẫn có thể vượt qua assertion sơ sài. Với consumer test, dùng giá trị khác default như `125000` sẽ dễ phát hiện lỗi ánh xạ hơn. Nếu `customerName` mẫu rỗng, việc hiển thị sai có thể khó nhận ra; dùng một chuỗi phân biệt như `"Lan"` có ích hơn.

Đây là một lý do giá trị ví dụ **vẫn quan trọng** dù provider verification dùng type matcher: nó quyết định chất lượng bài test phía consumer.

## 16. Đọc matching rules trong Pact file

Pact test có thể sinh một tệp JSON chứa request, response ví dụ và những quy tắc so khớp. Với một phiên bản định dạng Pact hiện đại, bạn có thể gặp cấu trúc `matchingRules` theo category và JSONPath.

Một đoạn **minh họa đã lược bỏ metadata**, không phải tệp Pact có thể sử dụng trực tiếp:

```json
{
  "response": {
    "status": 200,
    "body": {
      "orderId": "ORD-42",
      "status": "PAID",
      "totalAmount": 125000
    },
    "matchingRules": {
      "body": {
        "$.orderId": {
          "combine": "AND",
          "matchers": [
            { "match": "regex", "regex": "^ORD-[0-9]+$" }
          ]
        },
        "$.totalAmount": {
          "combine": "AND",
          "matchers": [
            { "match": "integer" }
          ]
        }
      }
    }
  }
}
```

Cách diễn đạt chính xác của `matchingRules`, JSONPath, matchers và metadata thay đổi theo Pact specification version; ví dụ này chỉ trình bày **ý tưởng**: trong body vẫn có giá trị mẫu, còn matcher được lưu riêng và trỏ đến vị trí trong payload.

Đọc ví dụ trên:

- `orderId = "ORD-42"`: giá trị mẫu để mock server trả.
- `$.orderId` + regex: điều kiện khi xác minh provider.
- `totalAmount = 125000`: giá trị mẫu.
- `$.totalAmount` + integer matcher: điều kiện kiểu.
- `status = "PAID"` không có matcher riêng: thường được so khớp exact theo giá trị mẫu ở vị trí đó.

**Khi review hợp đồng, đừng chỉ diff phần `body`.** Hai Pact file có body giống hệt nhau nhưng matchingRules khác nhau có thể chấp nhận tập response rất khác nhau.

## 17. Matcher và generator: hai khái niệm không nên nhập làm một

Pact còn có khái niệm **generator**, dùng để tạo hoặc thay thế những giá trị tại các vị trí nhất định trong quá trình thực thi tương tác, tùy ngữ cảnh và khả năng hỗ trợ của phiên bản Pact. Generator có thể hữu ích khi một giá trị như ID hoặc thời gian cần liên quan đến provider state hoặc được sinh phù hợp cho kiểm thử.

So sánh:

| Cơ chế | Vai trò | Ví dụ |
|---|---|---|
| **Example** | Một giá trị cụ thể được lưu trong hợp đồng | `"ORD-42"` |
| **Matcher** | Điều kiện chấp nhận giá trị thực | `^ORD-[0-9]+$` |
| **Generator** | Cách tạo/thay giá trị được dùng khi thực thi trong ngữ cảnh hỗ trợ | ID lấy từ provider state hoặc giá trị động theo cơ chế được công cụ hỗ trợ |

**Matcher không tự sinh dữ liệu cho mock server chỉ vì khai báo kiểu.** Nếu dùng `integerType("totalAmount", 125000L)`, response ví dụ vẫn có thể là `125000`. Ngược lại, một generator có thể thay thế giá trị được sử dụng nhưng không tự động khẳng định điều kiện tương thích nếu thiếu matcher thích hợp.

Việc gắn generator với provider state, request path hoặc response cần dựa trên **Pact spec/version thực tế**. Khi tài liệu hướng dẫn có cách dùng chỉ đúng cho một version, cần kiểm tra output Pact file và hành vi verifier của phiên bản mà dự án đang dùng.

## 18. Provider state và ràng buộc giữa request với response

Trong ví dụ:

```http
GET /orders/ORD-42
```

Nếu response thật là:

```json
{
  "orderId": "ORD-999",
  "status": "PAID",
  "currency": "VND",
  "totalAmount": 125000,
  "customerName": "Lan",
  "giftWrapped": false
}
```

thì `ORD-999` **vẫn khớp regex `^ORD-[0-9]+$`**. Nếu consumer thật sự phụ thuộc vào việc response tương ứng đúng đơn được request, matcher regex một mình chưa đủ.

Các cách xử lý:

- **Dùng fixture xác định:** Provider state chuẩn bị `ORD-42`, request đúng URL đó, expectation `orderId` exact `ORD-42` nếu tính đồng nhất là yêu cầu của kịch bản.
- **Dùng cơ chế dynamic value/provider state:** Khi ID được tạo ở thời điểm verify, dùng cơ chế generator và state phù hợp với phiên bản công cụ.
- **Kiểm thử bổ sung ở provider:** Nếu quan hệ request-response là quy tắc nghiệp vụ phức tạp, component test có thể đối chiếu dữ liệu thật.

Provider state trong consumer Pact DSL:

```java
.given("order ORD-42 is paid")
```

chỉ đặt tên trạng thái cần thiết. **Provider** sẽ thực hiện việc chuẩn bị trạng thái đó tại provider verification. Consumer test với mock server không kết nối cơ sở dữ liệu provider để tạo đơn.

Nên cô lập fixture và dọn dữ liệu phù hợp. Một matcher linh hoạt không sửa được lỗi provider state phụ thuộc dữ liệu dùng chung, vì verification có thể lúc pass lúc fail do ID hoặc trạng thái thay đổi.

## 19. Khi matcher quá chặt: false negative

Giả sử consumer có thể hiển thị mọi tên khách hàng và mọi số tiền nguyên. Pact lại chứa:

```java
.stringValue("customerName", "Lan")
.integerValue("totalAmount", 125000L)
```

Trong nhiều phiên bản Pact DSL, những helper dùng giá trị cụ thể diễn đạt expectation exact (đối chiếu chi tiết API của phiên bản sử dụng). Khi provider trả tên `"Minh"` và tiền `150000`, verification có thể thất bại dù consumer xử lý đúng.

Cách sửa theo nhu cầu consumer:

```java
.stringType("customerName", "Lan")
.integerType("totalAmount", 125000L)
```

Thay đổi này **nới tập giá trị được chấp nhận**. Nó hợp lý chỉ khi client không phụ thuộc tên hoặc tiền chính xác. Nếu logic thực sự so sánh tổng tiền với một đơn đã được chuẩn bị, phải giữ một ràng buộc khác để tránh che giấu lỗi.

**False negative** trong trường hợp này là kiểm thử báo vi phạm hợp đồng nhưng giao diện vẫn tương thích với consumer. Quá nhiều false negative khiến nhóm ngại cập nhật provider và dễ chọn cách bỏ qua contract test.

## 20. Khi matcher quá lỏng: false positive

Ở chiều ngược lại, nếu consumer chỉ hỗ trợ hóa đơn VND đã thanh toán nhưng hợp đồng lại dùng:

```java
.stringType("status", "PAID")
.stringType("currency", "VND")
```

provider có thể trả `"CANCELLED"` và `"USD"`, vẫn đúng kiểu string. Contract test có thể xanh trong khi UI tính hoặc hiển thị sai.

Thay bằng expectation chính xác:

```java
.stringValue("status", "PAID")
.stringValue("currency", "VND")
```

**False positive** ở đây là verification báo tương thích dù thay đổi của provider có thể làm hỏng consumer. Một hợp đồng tốt phải cân bằng: bảo vệ đúng những trường hợp consumer không xử lý được, nhưng không khóa các giá trị tình cờ.

### Ma trận thiết kế nhanh

| Trường | Consumer thật sự làm gì? | Matcher gợi ý |
|---|---|---|
| `status` | Vẽ giao diện riêng cho trạng thái PAID | Exact `PAID` trong interaction đó |
| `currency` | Chỉ hỗ trợ VND | Exact `VND` |
| `customerName` | Chỉ hiển thị nội dung | String type; thêm điều kiện không rỗng nếu cần |
| `orderId` | Xây liên kết dựa trên định dạng `ORD-<số>` | Regex phù hợp |
| `totalAmount` | Hiển thị một số nguyên có thể đổi | Integer type; bổ sung ràng buộc không âm nếu cần |
| `lineItems` | Duyệt danh sách nhiều phần tử | Array matcher có cardinality/cấu trúc rõ |
| `discountCode` | Có thể không xuất hiện | Cấu hình optional/absence theo khả năng Pact và hành vi client |

Đây là gợi ý từ tình huống mẫu, không phải quy tắc bất biến cho mọi hệ thống.

## 21. Thay matcher có thể thay đổi tính tương thích dù JSON mẫu không đổi

Giả sử bản Pact v1 có:

```java
.stringValue("status", "PAID")
```

Bản Pact v2 đổi thành:

```java
.stringType("status", "PAID")
```

Body mẫu ở cả hai bản vẫn là:

```json
{ "status": "PAID" }
```

Tuy nhiên, v2 cho phép nhiều trạng thái hơn, làm yếu ràng buộc mà v1 bảo vệ. Ngược lại, đổi `stringType` thành `stringValue` sẽ **thu hẹp** tập được chấp nhận và có thể khiến provider verification thất bại.

Khi code review hoặc nâng cấp hợp đồng:

1. Xem diff của matching rules, không chỉ diff body.
2. Hỏi thay đổi có làm **tập giá trị được chấp nhận mở rộng hay thu hẹp**.
3. So sánh với khả năng xử lý thật của consumer.
4. Chạy consumer test để chắc ví dụ mới vẫn được client dùng đúng.
5. Chạy provider verification cho những consumer versions liên quan trước khi triển khai.

Matcher là một phần của **hợp đồng có phiên bản**, không chỉ là helper để viết test cho tiện.

## 22. Liên hệ Pact Broker và pipeline CI/CD

Một luồng thực hành phổ biến:

```mermaid
flowchart TD
    A["Consumer test dùng example + matcher"] --> B["Sinh Pact file"]
    B --> C["Publish Pact với consumer version"]
    C --> D["Pact Broker"]
    E["Provider build + provider state"] --> F["Provider verification"]
    D --> F
    F --> G["Publish verification với provider version"]
    G --> D
    D --> H["Kiểm tra khả năng deploy theo môi trường"]
    H --> I{"Đủ bằng chứng tương thích?"}
    I -->|Có| J["Tiếp tục release"]
    I -->|Không hoặc thiếu| K["Điều tra, sửa, verify lại"]
```

**Consumer** sở hữu việc mô tả phụ thuộc thực và viết Pact test tạo interaction. **Provider** sở hữu việc chuẩn bị provider state, chạy verification với ứng dụng thật và khắc phục thay đổi vi phạm hợp đồng. **Broker** lưu Pact, liên kết version và kết quả verification; Broker không thay provider tự chạy kiểm thử.

Khi dùng `can-i-deploy`, kết quả phải gắn với **consumer version, provider version và môi trường** đúng theo cách tổ chức triển khai. Việc một matcher pass với một provider version cũ không phải bằng chứng tự động cho build provider mới.

Trong môi trường dùng **Spring Cloud Contract** cho một ranh giới khác, cũng cần tách giá trị mẫu dành cho stub với matcher được dùng trong generated provider tests. Tuy nhiên, cú pháp DSL và cách sinh stub của SCC không giống Pact JVM; đừng sao chép helper của Pact vào SCC.

## 23. Những lỗi thường gặp khi chọn matcher

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Provider đổi một tên hợp lệ, verification fail | Exact string từ ví dụ ngẫu nhiên | Dùng string type nếu consumer chỉ cần chuỗi |
| Provider đổi `PAID` sang `CANCELLED` mà vẫn pass | Matcher chỉ kiểm tra kiểu | Giữ exact/enum rule theo trạng thái consumer hỗ trợ |
| `ORD-ABC` pass dù phải là mã số | Regex quá rộng | Dùng regex có neo đầu/cuối và phần chữ số |
| `totalAmount = -1` pass | Integer type không ràng buộc miền giá trị | Thêm quy tắc/test số tiền không âm nếu cần |
| Mảng rỗng pass dù UI yêu cầu ít nhất một item | Chưa diễn tả cardinality | Dùng matcher array với giới hạn tối thiểu phù hợp |
| Thêm item hợp lệ làm verification fail | So exact toàn bộ mảng mẫu | Chuyển sang matcher cấu trúc nếu số lượng biến thiên |
| Response thiếu field nhưng test vẫn xanh | Interaction/test không bao phủ phụ thuộc hoặc rule quá rộng | Rà soát field bắt buộc và DTO consumer |
| Pact mock server trả mẫu đúng nhưng client sai với giá trị khác | Consumer test chỉ dùng một example | Bổ sung unit/component test với dữ liệu biến thiên |
| Provider trả sai ID nhưng regex vẫn pass | Matcher chỉ kiểm tra format, không kiểm tra quan hệ URL-body | Dùng exact fixture/generator/test nghiệp vụ |
| CI chỉ nhìn Pact body, bỏ matchingRules | Review nhầm tập dữ liệu chấp nhận | Review cả rules, generator và request/response |
| Provider verification fail ngẫu nhiên | Fixture/state dùng dữ liệu chung hoặc time-dependent | Cô lập state, đồng bộ dữ liệu hoặc clock |
| Stub/consumer test pass nhưng provider mới hỏng | Chưa chạy provider verification tương ứng | Verify và publish kết quả đúng version |

## 24. Bài tập thực hành: chọn matcher cho giỏ hàng

Consumer `checkout-web` cần một response:

```json
{
  "cartId": "CART-42",
  "state": "OPEN",
  "currency": "VND",
  "items": [
    { "sku": "SKU-1", "quantity": 2, "unitPrice": 80000 }
  ],
  "couponCode": null
}
```

Yêu cầu:

- `cartId` bắt đầu bằng `CART-` rồi đến chữ số.
- `state` phải là `OPEN` trong tương tác này.
- `currency` chỉ hỗ trợ VND.
- `items` có thể nhiều phần tử, nhưng trang xác nhận yêu cầu ít nhất một sản phẩm.
- `sku` là chuỗi mã sản phẩm; `quantity` và `unitPrice` là số nguyên. Số lượng và giá phải dương theo nghiệp vụ, nhưng matcher kiểu đơn giản chưa bảo vệ điều đó.
- `couponCode` có thể null hoặc có mã; consumer xử lý được cả hai.

### Phân loại

| Trường | Quy tắc nên cân nhắc | Ví dụ |
|---|---|---|
| `cartId` | Regex `^CART-[0-9]+$` | `CART-42` |
| `state` | Exact `OPEN` | `OPEN` |
| `currency` | Exact `VND` | `VND` |
| `items` | Array có tối thiểu 1 phần tử | Một item mẫu |
| `items[*].sku` | String type hoặc regex nếu có định dạng chuẩn | `SKU-1` |
| `items[*].quantity` | Integer type + kiểm tra dương khi cần | `2` |
| `items[*].unitPrice` | Integer type + kiểm tra dương khi cần | `80000` |
| `couponCode` | Quy tắc optional/null theo đặc tả và Pact version | `null` |

Có thể viết phần chính của body DSL:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringMatcher("cartId", "^CART-[0-9]+$", "CART-42")
    .stringValue("state", "OPEN")
    .stringValue("currency", "VND")
    .minArrayLike("items", 1)
        .stringType("sku", "SKU-1")
        .integerType("quantity", 2)
        .integerType("unitPrice", 80000L)
    .closeObject()
    .closeArray();
```

Đoạn này **chưa khai báo `couponCode`** vì optional/null là một vấn đề riêng cần xác định theo khả năng thư viện và các tương tác cần bao phủ; không được xem việc bỏ trường khỏi mẫu là bằng chứng provider có thể tùy ý trả null mà consumer đã được kiểm thử. Có thể tạo thêm tình huống có/không coupon hoặc dùng matcher optional/null được phiên bản Pact hỗ trợ.

Ngoài ra, matcher integer **chưa bảo đảm số dương** và array matcher **chưa bảo đảm unique SKU**. Nếu đó là các phụ thuộc quan trọng, bổ sung quy tắc hoặc kiểm thử đúng tầng.

### Câu hỏi tự kiểm tra

1. MockServer trả `cartId = CART-42`, provider verification nhận `CART-77`. Với regex `^CART-[0-9]+$`, riêng trường này có pass không? **Có**.
2. Provider trả `state = CLOSED`. Có pass với `stringValue("state", "OPEN")` không? **Không**.
3. Provider trả `unitPrice = -1`. Có chắc bị integer matcher loại không? **Không**; vẫn là số nguyên.
4. Consumer cần giỏ hàng không rỗng. `eachLike` với cấu hình mặc định có luôn bảo đảm chính xác nhu cầu này trong mọi Pact version không? **Không nên mặc định**; chọn matcher có minimum rõ ràng và kiểm tra output.
5. Chỉ thay example `SKU-1` thành `SKU-2` nhưng giữ cùng matcher type có nhất thiết làm đổi tập response được provider chấp nhận không? **Không nhất thiết**; nhưng thay đổi có thể ảnh hưởng cách consumer test chạy với stub mới.
6. Tại sao không nên mặc định dùng regex `.*` cho mọi chuỗi? **Vì nó không bảo vệ những định dạng và giá trị mà consumer thực sự cần**.

## 25. Checklist trước khi publish Pact

- [ ] Mỗi trường được phân loại: **exact**, **type**, **regex**, **array**, **optional/null** hoặc ràng buộc khác.
- [ ] Giá trị ví dụ **hợp lệ với matcher**; dễ đọc, ổn định, không chứa dữ liệu nhạy cảm.
- [ ] Những trường consumer phụ thuộc chính xác (status, enum, currency...) không bị nới lỏng chỉ còn kiểu.
- [ ] Những trường biến thiên (ID, tên, giá trị số...) không bị khóa cứng theo fixture nếu không có lý do.
- [ ] Regex đủ chặt, có neo đầu/cuối khi cần; kiểm tra escaping trong Java và Pact file.
- [ ] Mảng có quy tắc cấu trúc, cardinality và thứ tự phù hợp; không nhầm mẫu một item với yêu cầu đúng một item.
- [ ] Trường thiếu, `null` và giá trị rỗng đã được phân biệt khi consumer nhạy cảm với chúng.
- [ ] Matcher không bị xem là bằng chứng cho tính đúng đắn nghiệp vụ mà nó chưa diễn tả.
- [ ] Request method/path/query/header/body và response status/header/body đều phản ánh giao diện thực.
- [ ] Test chạy HTTP client thật qua Pact MockServer, không mock mất adapter cần kiểm tra.
- [ ] Provider state và fixture độc lập, có thể lặp lại để provider verification đáng tin.
- [ ] Review diff của **body, matchingRules và generators**, không chỉ xem JSON ví dụ.
- [ ] Pact được publish kèm consumer version; provider verification được chạy và publish với provider version liên quan.
- [ ] CI/CD kiểm tra bằng chứng tương thích đúng tổ hợp phiên bản trước khi quyết định triển khai.

**Ghi nhớ:** Trong Pact, **giá trị ví dụ trả lời “dùng dữ liệu nào để mô phỏng tương tác?”**, còn **matcher trả lời “những dữ liệu nào được coi là phù hợp?”**. Đặt chúng cạnh nhau giúp consumer có mock response cụ thể để kiểm thử HTTP client thật, đồng thời cho provider thay đổi những giá trị vẫn tương thích. Hợp đồng hiệu quả không cố định mọi byte và cũng không cho phép mọi giá trị: nó diễn đạt chính xác phụ thuộc của consumer, được provider verification kiểm chứng và được quản lý theo phiên bản qua Pact Broker/CI/CD.
