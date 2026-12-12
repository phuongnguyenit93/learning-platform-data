# So khớp bằng giá trị cố định và theo kiểu dữ liệu

Trong chương **Quy tắc khớp Pact**, một trong những quyết định quan trọng nhất là chọn **so khớp chính xác giá trị** (*exact-value matching*) hay **so khớp theo kiểu dữ liệu** (*type matching*). Cả hai cách đều kiểm tra sự tương thích tại ranh giới consumer–provider, nhưng trả lời hai câu hỏi khác nhau:

- **Giá trị cố định:** Provider hoặc consumer có gửi/trả **đúng giá trị đã thỏa thuận** không?
- **Theo kiểu dữ liệu:** Trường dữ liệu có tồn tại ở vị trí mong đợi và có **kiểu giá trị phù hợp**, dù giá trị cụ thể có thay đổi không?

Với Java/Spring, Pact JVM cho phép viết matcher trong consumer test, sinh Pact JSON và dùng cùng mô tả đó để xác minh provider. Pact Broker lưu trữ hợp đồng và kết quả verification theo phiên bản, giúp phát hiện thay đổi phá vỡ tích hợp trong CI/CD. Việc chọn matcher đúng quyết định chất lượng bằng chứng: matcher quá chặt tạo lỗi giả khi dữ liệu động thay đổi; matcher quá lỏng có thể cho phép một thay đổi khiến consumer xử lý sai.

Mục tiêu sau bài học: phân biệt exact và type matcher, biết áp dụng cho request/response, đọc kết quả kiểm thử, chọn ví dụ dữ liệu hợp lý và giải thích những điều mỗi matcher **có thể** và **không thể** bảo đảm.

## 1. Pact so khớp điều gì?

Một HTTP interaction của Pact thường gồm:

```text
Consumer: checkout-service
Provider: order-service
Provider state: đơn hàng ORD-42 đã thanh toán

Request:
  GET /v1/orders/ORD-42
  Accept: application/json

Expected response:
  HTTP 200
  Content-Type: application/json
  {
    "orderId": "ORD-42",
    "status": "PAID",
    "totalCents": 125000,
    "currency": "VND"
  }
```

Consumer test mô tả interaction rồi gọi **HTTP client thật của consumer** đến Pact mock server. Mock server so khớp request mà client đã gửi và trả response ví dụ đã khai báo. Khi provider verification chạy, Pact gửi request tương ứng đến **provider đang chạy trong môi trường kiểm thử**, sau đó so khớp response thực tế theo các quy tắc trong pact.

Như vậy, cùng một interaction có hai chỗ cần chú ý:

| Giai đoạn | Đối tượng được so khớp | Điều có thể phát hiện |
|---|---|---|
| Consumer test | Request mà client thực gửi đến Pact mock server | Sai method, path, header, tên trường, kiểu hoặc giá trị request |
| Provider verification | Response của provider đối chiếu kỳ vọng trong pact | Sai HTTP status, body, kiểu hoặc giá trị trường mà consumer dựa vào |
| Logic client sau khi nhận mock response | Đối tượng được giải tuần tự hóa và hành vi consumer | DTO/codec, mapping enum, xử lý lỗi của consumer nếu test thực sự gọi đường code đó |

Hợp đồng cần xác định *chỗ nào phải chính xác* và *chỗ nào chỉ cần cùng kiểu*. Khi không khai báo matcher linh hoạt cho một giá trị body, Pact thông thường so sánh giá trị ví dụ theo quy tắc bằng nhau. Khi có type matcher, **giá trị ví dụ phục vụ tạo response mock và mô tả dữ liệu đại diện**; provider không nhất thiết phải trả đúng giá trị ví dụ ấy.

Một thay đổi ở mã provider không được Pact tự phát hiện nếu tương tác tương ứng chưa được consumer công bố hoặc provider chưa xác minh pact của consumer đó.

## 2. So khớp bằng giá trị cố định (exact-value matching)

### 2.1. Bản chất

Exact matching đòi hỏi dữ liệu thực tế bằng giá trị mà hợp đồng đã khai báo. Chẳng hạn:

```json
{
  "status": "PAID",
  "currency": "VND"
}
```

Nếu `status` được kiểm tra chính xác là `PAID`, provider trả `PENDING` sẽ không khớp, dù cả hai đều là chuỗi. Nếu `currency` phải là `VND`, trả `USD` cũng là không tương thích với **interaction cụ thể** này.

Pact JVM có các phương thức DSL diễn đạt ý định đó, ví dụ:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("status", "PAID")
    .stringValue("currency", "VND")
    .numberValue("totalCents", 125000);
```

Trong ví dụ, `stringValue` đòi giá trị chuỗi được chỉ định. `numberValue` mô tả giá trị số được chỉ định. Có thể dùng các phương thức tương ứng của DSL hoặc JSON literal cho các giá trị cố định khác. Tên API cụ thể có thể khác giữa các phiên bản Pact JVM; bản chất lựa chọn là **ràng buộc giá trị**.

**Lưu ý:** exact matching không chỉ là “đúng kiểu”. `"PAID"` và `"paid"` là hai chuỗi khác nhau; số JSON `125000` và chuỗi JSON `"125000"` cũng khác nhau. Với số JSON, cần xét ngữ nghĩa matcher của phiên bản Pact đang dùng; đừng dựa vào sự khác nhau ở cách biểu diễn văn bản nếu mục tiêu là kiểm tra kiểu `integer` hay `decimal`.

### 2.2. Khi nào nên exact?

Dùng exact khi **consumer ra quyết định dựa trên giá trị cụ thể**:

- `status = "PAID"` trong interaction “đơn hàng đã thanh toán”.
- `error.code = "ORDER_NOT_FOUND"` nếu consumer dùng mã đó để hiển thị đúng thông báo.
- `currency = "VND"` khi tình huống mô tả một giao dịch bằng VND và client phải hiểu đơn vị tiền.
- Mã HTTP `201 Created` nếu client chỉ đi vào nhánh thành công khi nhận `201`.
- Giá trị request tĩnh như `action = "CONFIRM"` hoặc `channel = "WEB"` nếu consumer phải gửi chính xác giá trị ấy.
- Một query parameter được thỏa thuận như `includeArchived=false` khi hành vi của consumer phụ thuộc vào nó.

Không nên dùng exact chỉ vì dữ liệu fixture hiện có một giá trị nhất định. `orderId = "ORD-42"`, `createdAt = "2026-12-12T08:00:00Z"` hay `traceId = "trace-001"` có thể chỉ là dữ liệu mẫu. Nếu consumer chấp nhận những giá trị hợp lệ khác, khóa cứng chúng khiến verification thất bại dù tích hợp vẫn đúng.

### 2.3. Exact chỉ nói về tình huống được mô tả

Một pact có provider state “đơn ORD-42 đã thanh toán” và kỳ vọng `status = PAID` **không yêu cầu tất cả đơn hàng trên hệ thống phải có trạng thái PAID**. Nó xác minh rằng provider trả giá trị đúng khi điều kiện của interaction đó được thiết lập.

Nếu consumer cần xử lý cả `PENDING`, `CANCELLED` và `PAID`, nên viết các interaction phù hợp với những tình huống consumer sử dụng, thay vì thay matcher exact bằng “bất kỳ chuỗi nào” rồi cho rằng mọi nhánh xử lý đã được bảo vệ.

## 3. So khớp theo kiểu dữ liệu (type matching)

### 3.1. Bản chất

Type matcher đặt ràng buộc về **loại giá trị** thay vì từng byte hay từng giá trị cụ thể. Ví dụ:

```json
{
  "orderId": "ORD-42",
  "totalCents": 125000,
  "refundable": false
}
```

Consumer không cần provider luôn trả `ORD-42`; chỉ cần `orderId` là chuỗi mà client đọc được. Một trường tổng tiền ở ranh giới tích hợp cần là số nguyên; giá trị có thể khác nhau giữa các đơn hàng. `refundable` cần là boolean.

Trong Pact JVM, cách viết có thể là:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringType("orderId", "ORD-42")
    .integerType("totalCents", 125000L)
    .booleanType("refundable", false);
```

Các giá trị `"ORD-42"`, `125000L` và `false` ở đây là **ví dụ**. Nếu provider trả `orderId = "ORD-99"` (vẫn là chuỗi) và `totalCents = 200000` (vẫn là số nguyên), các type matcher tương ứng có thể khớp. Nếu provider trả `orderId = 99` hoặc `totalCents = "200000"`, chúng không khớp kiểu.

Type matcher không tự chứng minh `ORD-99` thuộc đúng người dùng, `totalCents` được tính đúng hay `refundable` phù hợp với quy tắc nghiệp vụ. Nó chỉ kiểm tra điều đã mô tả tại ranh giới.

### 3.2. Các kiểu thường dùng

| Kiểu yêu cầu | Ví dụ trong Pact DSL | Có thể chấp nhận | Không chấp nhận |
|---|---|---|---|
| Chuỗi | `stringType("orderId", "ORD-42")` | `"ORD-99"` | `99`, `null` |
| Số nguyên | `integerType("totalCents", 125000L)` | `200000` | `"200000"`, `true` |
| Số thập phân | `decimalType("rate", 0.15)` | Giá trị dạng decimal phù hợp | Chuỗi `"0.15"` |
| Boolean | `booleanType("active", true)` | `false` hoặc `true` | `"true"`, `1` |

Số trong JSON không mang type Java `long`, `BigDecimal` hay `Double` một cách trực tiếp. Pact có những quy tắc matcher cho integer, decimal và number; độ chặt giữa cách biểu diễn số nguyên/số thập phân cần dựa theo loại matcher và phiên bản Pact. Nên chọn `integerType` cho dữ liệu như `quantity` hoặc `totalCents` nếu API cam kết giá trị nguyên, và dùng matcher số thập phân khi API thực sự cho phép phần lẻ.

**Không dùng một matcher “cùng kiểu” để kiểm tra điều kiện nghiệp vụ.** Ví dụ, kiểu integer không tự bảo đảm `quantity > 0`, không giới hạn tổng tiền và không xác nhận phép quy đổi đơn vị tiền tệ.

### 3.3. Type matcher vẫn cần field xuất hiện đúng chỗ

Giả sử pact đòi `body.order.totalCents` là số nguyên:

```json
{
  "order": {
    "totalCents": 125000
  }
}
```

Type matcher ở `order.totalCents` **không** chấp nhận provider đổi tên field thành `amount` hoặc di chuyển nó ra ngoài `order`. Đối tượng cha, đường dẫn và sự hiện diện của trường vẫn là một phần của cấu trúc được mô tả.

Nếu field có thể vắng mặt hoặc `null`, phải thiết kế trường hợp đó rõ ràng. Đừng mặc định rằng `stringType` đồng nghĩa “chuỗi hoặc không có hoặc null”; `null` không phải chuỗi. Với các biến thể tùy chọn mà consumer phân biệt, cần interaction hoặc chiến lược matching phù hợp.

### 3.4. Giá trị ví dụ vẫn có ý nghĩa trong consumer test

Đây là điểm dễ nhầm: type matcher cho phép provider trả giá trị khác ví dụ **trong provider verification**, nhưng Pact mock server thường gửi **giá trị ví dụ** cho consumer test.

Ví dụ Pact DSL:

```java
.stringType("orderId", "ORD-42")
```

Consumer test có thể nhận `ORD-42` và assert `OrderClient` đọc được ID đó. Provider có thể trả `ORD-84` khi verification chạy, miễn là đáp ứng type matcher và các ràng buộc khác.

Do đó, ví dụ không phải “dữ liệu vô nghĩa”. Nó cần hợp lệ, dễ hiểu và đi qua được logic consumer. Nếu client parse ID theo format đặc biệt, ví dụ phải theo format đó; đồng thời hãy bổ sung matcher định dạng hoặc test riêng nếu format thực sự là một cam kết tích hợp.

## 4. So sánh trực tiếp exact và type qua một response

Giả sử pact mô tả response khi lấy đơn hàng:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND"
}
```

Chọn matcher cho từng trường như sau:

| Trường | Matcher | Vì sao |
|---|---|---|
| `orderId` | Type: string | ID thay đổi giữa các đơn; consumer cần đọc một ID |
| `status` | Exact: `PAID` | Provider state đang là “đã thanh toán”; client cần nhận đúng nhánh |
| `totalCents` | Type: integer | Tổng tiền thay đổi; client cần kiểu số nguyên |
| `currency` | Exact: `VND` | Interaction mô tả đơn VND; client dùng đơn vị này để hiển thị đúng |

Một số provider response thử nghiệm:

| Response thay đổi | Kết quả kỳ vọng | Giải thích |
|---|---|---|
| `orderId: "ORD-99"` | Pass | Vẫn là chuỗi |
| `orderId: 99` | Fail | Sai kiểu |
| `status: "PENDING"` | Fail | Không đúng giá trị exact |
| `totalCents: 200000` | Pass | Vẫn là số nguyên |
| `totalCents: "200000"` | Fail | String thay cho integer |
| `currency: "USD"` | Fail | Sai giá trị exact của interaction |
| Thiếu `totalCents` | Fail | Field bắt buộc trong cấu trúc kỳ vọng bị mất |
| Thêm `deliveryEta` | Thường pass ở response | Consumer không yêu cầu field đó; Pact theo nguyên tắc kiểm tra response linh hoạt với field bổ sung |

Pact theo mặc định có xu hướng **nghiêm hơn với request** do consumer gửi và **linh hoạt với những field bổ sung trong response** từ provider. Khi có matcher hoặc cấu hình đặc biệt, hành vi cụ thể phụ thuộc loại interaction và phiên bản Pact; không nên suy ra rằng mọi trường bổ sung hoặc mọi phần của body đều được bỏ qua.

## 5. Ví dụ Pact JVM đầy đủ: kết hợp exact và type

Đây là một consumer contract test minh họa với Pact JVM/JUnit 5. Giả sử trong ứng dụng đã có `OrderClient` sử dụng HTTP client và JSON decoder thật, có hàm `getOrder(String id)` trả `OrderSummary`.

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.net.URI;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    @Pact(consumer = "checkout-service", provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        PactDslJsonBody responseBody = new PactDslJsonBody()
            // Khác giá trị ví dụ vẫn hợp lệ nếu là string:
            .stringType("orderId", "ORD-42")
            // Trạng thái cố định cho interaction đã thanh toán:
            .stringValue("status", "PAID")
            // Tổng tiền thay đổi theo đơn, nhưng phải là integer:
            .integerType("totalCents", 125000L)
            // Đơn đang mô tả dùng đơn vị VND:
            .stringValue("currency", "VND");

        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("checkout reads a paid order")
            .path("/v1/orders/ORD-42")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void readsOrderUsingRealClient(MockServer mockServer) {
        OrderClient client = new OrderClient(
            URI.create(mockServer.getUrl())
        );

        OrderSummary result = client.getOrder("ORD-42");

        assertThat(result.orderId()).isEqualTo("ORD-42");
        assertThat(result.status()).isEqualTo("PAID");
        assertThat(result.totalCents()).isEqualTo(125000L);
        assertThat(result.currency()).isEqualTo("VND");
    }
}
```

*Giả định của ví dụ:* `OrderClient` và `OrderSummary` là mã ứng dụng đã tồn tại, không phải API của Pact. Import `@Pact`, dependency Jackson/Spring và phần tạo client cần bổ sung theo dự án. Cấu trúc annotation và matcher thể hiện ý tưởng Pact JVM, còn cấu hình cụ thể phụ thuộc phiên bản thư viện.

Điều quan trọng của ví dụ:

1. **Pact DSL khai báo yêu cầu** tại ranh giới HTTP: đường dẫn, phương thức, header, status và body matcher.
2. **Client thật phát request** đến Pact mock server, giúp phát hiện sai đường dẫn hoặc header mà consumer tạo ra.
3. **Response mock mang giá trị ví dụ** để thử code deserializer và xử lý dữ liệu của client.
4. **Pact JSON lưu quy tắc matching** để provider verification sau này chấp nhận một `orderId` hoặc tổng tiền khác, nhưng từ chối `status` khác `PAID` trong provider state này.

Một số người viết test cố tình chuyển tất cả field thành `stringValue` và `numberValue` vì nhìn code đơn giản hơn. Điều đó làm hợp đồng giòn với dữ liệu động. Chiều ngược lại, đổi mọi field thành `stringType` hoặc `integerType` có thể làm mất những bảo đảm về giá trị mà consumer thật sự dùng.

## 6. Request matching: vì sao cần cân nhắc kỹ hơn?

Phía consumer, Pact kiểm tra **request thực** mà ứng dụng phát đến mock server. Chọn matcher quá lỏng trên request có thể che lỗi của chính consumer.

Giả sử client tạo thanh toán:

```http
POST /v1/payments
Content-Type: application/json

{
  "orderId": "ORD-42",
  "amountCents": 125000,
  "currency": "VND"
}
```

Nếu test muốn chứng minh user checkout cho **đơn ORD-42**, `orderId` trong request có thể cần exact `ORD-42`, vì client gửi `ORD-99` là một lỗi thật dù cùng kiểu string. Nếu chỉ dùng `stringType("orderId", "ORD-42")`, Pact có thể cho request `ORD-99` đi qua.

Đối với `amountCents`, cũng phải hỏi consumer đang cần chứng minh điều gì:

- Nếu test đang xác minh một đơn mẫu có tổng **125000 cent**, dùng exact để phát hiện việc client tính/gửi sai số tiền.
- Nếu amount được sinh động và phạm vi test chỉ bảo vệ schema, có thể dùng integer type; đồng thời cần một unit/integration test khác kiểm tra phép tính số tiền.
- Nếu API yêu cầu một mức giới hạn hoặc giá trị không âm, type matcher đơn thuần chưa đủ. Cần ràng buộc phù hợp hoặc kiểm thử nghiệp vụ ở lớp thích hợp.

Một request body minh họa:

```java
PactDslJsonBody requestBody = new PactDslJsonBody()
    .stringValue("orderId", "ORD-42")  // phải đúng đơn đang trả tiền
    .numberValue("amountCents", 125000) // số tiền test đang kiểm tra
    .stringValue("currency", "VND");
```

Trường nào có thể chỉ kiểm tra kiểu cần được quyết định dựa trên logic consumer; không phải dựa trên thói quen “request dùng exact, response dùng type”. Cả request và response đều có thể kết hợp hai loại matching, nhưng **ràng buộc phải gắn với hậu quả khi thay đổi**.

Đối với URL, `/v1/payments` là đường dẫn cố định nên có thể exact. Một path chứa ID biến thiên có thể dùng cơ chế matcher đường dẫn nếu thật sự cần; khi làm vậy vẫn phải đảm bảo consumer đặt đúng ID vào đúng vị trí. Type matcher cho một field JSON không tự kiểm tra sự nhất quán giữa field đó và path hoặc field khác.

## 7. Response matching: ràng buộc nhu cầu, cho phép provider tiến hóa

Một provider có thể bổ sung field, thay ID, tăng tổng tiền hoặc đổi timestamp. Những thay đổi này không nhất thiết phá vỡ consumer. Pact nên bảo vệ các trường consumer đọc và đưa ra quyết định.

Ví dụ response:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "updatedAt": "2026-12-12T08:00:00Z",
  "internalRiskScore": 0.18
}
```

Nếu checkout chỉ đọc `orderId`, `status`, `totalCents`, `currency`, đừng đưa `updatedAt` và `internalRiskScore` vào pact chỉ vì provider trả chúng. Một response contract được chọn đúng thường cho phép provider bổ sung field mà consumer bỏ qua.

Tuy nhiên, nếu consumer parse JSON bằng deserializer cấu hình không chấp nhận unknown properties, một field mới có thể khiến client lỗi dù pact chỉ mô tả bốn field. Vì thế, bên cạnh việc chọn matcher linh hoạt, consumer vẫn cần chạy **mã giải tuần tự hóa thật** trong test và cân nhắc trường hợp response có field bổ sung nếu yêu cầu tương thích tương lai đòi hỏi.

Giữ sự phân biệt:

- **Type matcher:** “`orderId` là string” — không nói gì về quan hệ của nó với request ID.
- **Exact matcher:** “`status` bằng PAID trong state này” — không xác minh tất cả state khác.
- **Assertion của consumer:** “DTO giải mã được, logic hiển thị đúng” — không chứng minh provider đang chạy thật.
- **Provider verification:** “Provider đáp ứng pact được chọn” — không chứng minh toàn bộ nghiệp vụ hoặc hạ tầng.

## 8. Trường hợp đặc biệt: null, mảng và đối tượng lồng nhau

### 8.1. Null và field tùy chọn

So sánh ba phản hồi:

```json
{}
```

```json
{"couponCode": null}
```

```json
{"couponCode": "SAVE10"}
```

`stringType("couponCode", "SAVE10")` phù hợp cho interaction mà field là chuỗi bắt buộc. Nó không mặc định cho phép field vắng mặt hoặc `null`. Nếu ứng dụng hỗ trợ các tình huống này, hãy mô tả những interaction hoặc quy tắc tùy chọn phù hợp và kiểm thử hành vi thật của client.

Không nên làm matcher rộng quá mức chỉ để cho mọi response qua. Nếu consumer gọi `couponCode.length()` khi field không tồn tại, lỗi cần được phát hiện bằng đường deserialization và xử lý của consumer.

### 8.2. Mảng và phần tử

Với:

```json
{
  "items": [
    {"sku": "BOOK-01", "quantity": 2}
  ]
}
```

Chỉ đặt type matcher cho `quantity` của một phần tử ví dụ **không tự chứng minh** danh sách có số lượng tối thiểu, luôn đúng thứ tự hoặc mọi phần tử đều tuân thủ cấu trúc nếu matcher không được khai báo ở phạm vi danh sách. Pact có matcher cho collection như `eachLike`, `minArrayLike` (tùy DSL/phiên bản), dùng khi consumer phụ thuộc vào kiểu cấu trúc lặp.

Quyết định nên được đưa ra theo nhu cầu:

- Consumer có chấp nhận mảng rỗng không?
- Có cần ít nhất một phần tử không?
- Có đọc mọi phần tử hay chỉ một phần?
- Có phụ thuộc thứ tự phần tử không?
- `sku` cần cùng kiểu string hay phải đúng mã cụ thể?

Nếu mảng rỗng là tình huống hợp lệ, đừng đặt ràng buộc “ít nhất một” chỉ vì fixture đang có một sản phẩm. Nếu consumer dùng `items[0]` không kiểm tra độ dài, cần test được lỗi này hoặc sửa code xử lý danh sách rỗng.

### 8.3. Kiểu của cha và đường dẫn JSON

Kiểu của field con không thay thế được cấu trúc cha. Nếu consumer cần `customer.address.city`, một pact chỉ kiểm tra `city` là chuỗi nhưng lại bỏ ràng buộc đường dẫn lồng nhau sẽ không bảo vệ nhu cầu thật. Matcher nên được đặt đúng đường dẫn trong JSON.

Ở mức tài nguyên hợp đồng, Pact lưu matching rules kèm đường dẫn đến phần cần kiểm tra. Vì vậy, một lỗi gắn matcher vào sai path có thể khiến trường mong muốn vẫn bị so khớp theo giá trị cố định hoặc không được kiểm tra như dự định.

## 9. Khi exact hay type vẫn chưa đủ

Có những yêu cầu nằm giữa “đúng giá trị” và “đúng kiểu”:

| Yêu cầu của consumer | Exact có phù hợp? | Type có đủ? | Cách thiết kế |
|---|---|---|---|
| ID luôn là chuỗi nhưng nội dung thay đổi | Thường quá chặt | Có, nếu ID opaque | `stringType` |
| Mã đơn phải có định dạng mà client parse | Quá chặt nếu ID động | Không | Matcher định dạng/regex nếu đây là cam kết thật |
| Trạng thái phải là `PAID` trong provider state đã thanh toán | Có | Không | Exact `PAID` |
| `quantity` là số nguyên dương | Một ví dụ quá chặt | Integer chưa đủ kiểm tra dương | Matcher phù hợp hoặc kiểm thử validation bổ sung |
| Ngày là chuỗi ISO 8601 | Timestamp cụ thể quá chặt | Chuỗi bất kỳ quá lỏng | Matcher định dạng và test parser thực |
| Số tiền phải được tính đúng | Có thể kiểm tra một kịch bản cụ thể | Không | Exact cho tình huống mẫu + unit/domain test |
| `status` phải thuộc tập enum đã hỗ trợ | Một giá trị không bao phủ hết | String chưa đủ | Các interaction giá trị quan trọng, matcher tập giá trị và test client |
| ID trong response phải trùng ID trong request | Exact trong một ví dụ có thể phát hiện một số lỗi | Không | Assertion quan hệ giá trị ở test thích hợp |

Pact hỗ trợ những loại matcher khác như regex, bao phủ số lượng phần tử, ví dụ dữ liệu và cách sinh giá trị tùy theo đặc tả/DSL. Bài này tập trung vào **exact** và **type** vì đây là nền tảng lựa chọn; matcher phức tạp chỉ nên dùng khi yêu cầu tích hợp thật sự cần.

Đặc biệt, nếu một trường phải **khớp với trường khác**, hai type matcher độc lập không thể chứng minh quan hệ đó. Hãy kiểm tra mối quan hệ ở lớp thích hợp và tránh tưởng rằng schema compatibility tự động đồng nghĩa đúng dữ liệu nghiệp vụ.

## 10. Chọn matcher theo chiều producer/consumer và trạng thái kiểm thử

### Ví dụ về provider state

Một interaction cần được xác minh trong trạng thái tương ứng:

```java
@State("order ORD-42 is paid")
void orderIsPaid() {
    orderTestData.savePaidOrder("ORD-42", 125000L, "VND");
}
```

Đoạn minh họa cho phía provider, nơi `orderTestData` là helper test do provider sở hữu. Trong provider verification, Pact gọi state handler trước khi thực hiện interaction. Nếu provider state thiết lập đơn hàng `PAID` nhưng provider trả `PENDING`, exact matcher có ý nghĩa và sẽ phát hiện sai lệch.

Nếu fixture sinh số tiền ngẫu nhiên, việc đặt exact `totalCents = 125000` có thể làm test chập chờn mà không bảo vệ thêm yêu cầu của consumer. Với những trường hợp đó, type matcher và state cô lập là lựa chọn phù hợp hơn. Nếu số tiền phải đúng giá trị theo dữ liệu đầu vào, nên tạo fixture xác định rồi kiểm tra giá trị chính xác trong interaction tương ứng.

### Provider verification và Pact Broker

Luồng triển khai điển hình:

1. Consumer chạy Pact test với client thật và công bố pact kèm phiên bản consumer lên **Pact Broker**.
2. Provider lấy các pact liên quan, thiết lập provider state độc lập, chạy verification trên một phiên bản provider cụ thể.
3. Provider công bố kết quả verification theo đúng phiên bản đã kiểm tra.
4. Trước khi triển khai, CI/CD có thể dùng `can-i-deploy` và dữ liệu phiên bản/triển khai đã ghi nhận để đánh giá tương thích.

**Kết quả có nghĩa gì?** Nếu provider đổi `status` từ `PAID` sang `PENDING`, exact matcher của interaction này giúp phát hiện breaking change. Nếu provider đổi `orderId` từ `ORD-42` sang `ORD-99` nhưng vẫn là chuỗi, type matcher không báo lỗi; đó là chủ ý khi consumer không phụ thuộc vào ID cố định.

Broker không tự đánh giá rằng matcher hiện tại có “đủ chặt” về nghiệp vụ hay không. Một pact quá lỏng có thể được xác minh thành công dù consumer sau đó xử lý sai. Chất lượng contract vẫn phụ thuộc người viết hiểu rõ nhu cầu consumer, và test phải chạy trên những phiên bản thực sự dự định triển khai.

## 11. Cách đọc lỗi khi matcher không khớp

Khi consumer Pact test hoặc provider verification fail, cần xem **phần tử đang được so khớp**, **matcher đã khai báo** và **giá trị thực tế**. Ví dụ:

```text
Expected (type matcher): $.body.totalCents is integer
Actual:                 "125000"
Reason:                  actual value is a string
```

Một ví dụ khác:

```text
Expected (exact): $.body.status == "PAID"
Actual:           "PENDING"
Reason:            value mismatch
```

Tên path và thông báo trên là mô tả minh họa; định dạng output chi tiết phụ thuộc Pact JVM/phiên bản và công cụ báo cáo. Cách xử lý nên theo thứ tự:

1. Xem test đang kiểm tra **request của consumer** hay **response của provider**.
2. Xác nhận provider state và dữ liệu test đã được thiết lập đúng.
3. Xác nhận field thực tế tồn tại ở đúng đường dẫn, có đúng kiểu và/hoặc giá trị mong muốn.
4. Đọc matcher đã khai báo, phân biệt giá trị ví dụ với ràng buộc exact.
5. Xác định thay đổi là lỗi tích hợp thật, thay đổi tương thích hay fixture/test thiết lập sai.
6. Chỉ sửa matcher khi nhu cầu consumer cho phép; tránh đổi hàng loạt sang type matcher chỉ để làm pipeline xanh.

Nếu verification fail vì tổng tiền từ `125000` đổi thành `200000`, phải hỏi consumer có phụ thuộc vào đúng `125000` không. Nếu không, exact đang quá chặt. Nhưng nếu `status` từ `PAID` sang `PENDING` trong state “đã thanh toán”, việc chuyển sang `stringType` để hết lỗi có thể che một bug nghiêm trọng.

## 12. Những sai lầm thường gặp khi chọn matcher

**Sai lầm 1 — Khóa cứng mọi giá trị response.** Ví dụ, ép `orderId`, `createdAt`, `traceId` và toàn bộ `items` bằng fixture cố định. Hậu quả: provider verification fail khi dữ liệu động thay đổi nhưng API vẫn tương thích. Cách cải thiện: type matcher hoặc matcher định dạng cho dữ liệu động, chỉ exact những giá trị consumer cần.

**Sai lầm 2 — Chuyển mọi field sang type để giảm lỗi.** `status` từ `PAID` thành `CANCELLED` vẫn là string; nếu consumer đi vào nhánh sai, test đã bỏ lọt thay đổi. Cách cải thiện: dùng exact cho mã trạng thái và enum quan trọng ở interaction cụ thể.

**Sai lầm 3 — Nhầm giá trị ví dụ với quy tắc matching.** `stringType("orderId", "ORD-42")` không buộc provider luôn trả `ORD-42`. Giá trị `ORD-42` chủ yếu là ví dụ cho mock response. Cần đọc matcher, không chỉ nhìn body JSON được sinh.

**Sai lầm 4 — Dùng type matcher cho request có ý nghĩa chính xác.** Client gửi sai `orderId` hoặc sai amount mà vẫn cùng kiểu có thể qua matcher quá lỏng. Cách cải thiện: exact khi test cần chứng minh client thực sự gửi đúng giá trị nghiệp vụ.

**Sai lầm 5 — Nghĩ type matcher bảo đảm mọi invariant.** `integerType("quantity", 1)` không tự bảo đảm quantity lớn hơn 0, giới hạn tối đa hoặc tổng tiền đúng. Cần matcher/validation/test nghiệp vụ phù hợp.

**Sai lầm 6 — Bỏ qua trường hợp null, optional và collection.** Type string không đồng nghĩa nullable; một phần tử mẫu không chứng minh mảng luôn có đúng một phần tử. Hãy khai báo các tình huống và cấu trúc mà consumer thực sự dựa vào.

**Sai lầm 7 — Chỉ viết Pact DSL rồi gọi request bằng code khác.** Khi consumer test không dùng HTTP client và serializer thật, Pact có thể xác nhận một request do test tự tạo trong khi production code vẫn sai. Test nên gọi đúng client đã triển khai và assert giá trị DTO sau giải tuần tự hóa.

**Sai lầm 8 — Trộn kết quả consumer và provider.** Consumer test xanh chứng minh code client phù hợp với mock interaction. Provider verification xanh chứng minh provider phù hợp với pact trong điều kiện test. Muốn đánh giá phiên bản triển khai cần cả hai phía cùng version/artifact đúng.

## 13. Bài tập tình huống: chọn matcher cho endpoint đặt hàng

Provider trả response khi tạo đơn:

```json
{
  "orderId": "ORD-2026-001",
  "status": "CREATED",
  "amountCents": 490000,
  "currency": "VND",
  "createdAt": "2026-12-12T09:15:00Z",
  "trackingCode": "TRK-A9"
}
```

Consumer sử dụng:

- `orderId` để điều hướng sang trang chi tiết, coi là ID opaque.
- `status` để xác nhận đơn được tạo.
- `amountCents` để hiển thị một số nguyên.
- `currency` để hiển thị VND.
- `createdAt` để hiển thị thời gian theo ISO 8601.
- Không đọc `trackingCode`.

Một thiết kế gợi ý:

| Field | Lựa chọn | Lý do |
|---|---|---|
| `orderId` | Type string | ID có thể thay đổi, consumer không parse cấu trúc |
| `status` | Exact `CREATED` | Quyết định nhánh xử lý của tình huống tạo thành công |
| `amountCents` | Type integer, kèm test tính tiền khác nếu cần | Cần kiểu số đúng, giá trị có thể thay đổi |
| `currency` | Exact `VND` | Interaction dành cho đơn VND |
| `createdAt` | Định dạng thời gian (mở rộng ngoài exact/type cơ bản) | String đơn thuần chưa bảo vệ parser |
| `trackingCode` | Không đưa vào pact này | Consumer không phụ thuộc |

Tự đặt hai câu hỏi: nếu provider trả `status = "PENDING"`, contract có nên fail không? Nếu provider chỉ đổi `trackingCode`, contract có nên fail không? Câu trả lời phản ánh đúng bản chất: **bảo vệ nhu cầu consumer, cho phép dữ liệu provider được tiến hóa khi không làm hỏng tích hợp**.

## 14. Checklist trước khi công bố pact

- Phân biệt rõ trường nào consumer cần **giá trị chính xác**, trường nào chỉ cần **kiểu dữ liệu**.
- Dùng `stringValue`/giá trị literal cho code và trạng thái có ý nghĩa; dùng `stringType`, `integerType`, `booleanType` cho dữ liệu động phù hợp.
- Xác định request cần so khớp chính xác giá trị nghiệp vụ hay chỉ cấu trúc; tránh type matcher làm lộ lọt lỗi ID hoặc số tiền.
- Tự xem xét phản hồi thiếu field, đổi kiểu, đổi tên, null hoặc thêm field có ảnh hưởng client không.
- Chọn ví dụ dữ liệu hợp lệ để mock response đi qua bộ giải tuần tự hóa của consumer.
- Dùng HTTP client, DTO và mapper thực trong consumer test để request/response được kiểm chứng từ đúng mã ứng dụng.
- Đặt matcher đúng JSON path; tạo provider state cô lập, có thể tái tạo.
- Đảm bảo Pact Broker nhận pact và verification result với phiên bản phù hợp; dùng dữ liệu triển khai khi đánh giá `can-i-deploy`.
- Tách kiểm thử schema/contract khỏi kiểm thử quy tắc nghiệp vụ, hiệu năng, bảo mật và luồng end-to-end.

**Ghi nhớ:** exact matching trả lời *“giá trị này có đúng không?”*; type matching trả lời *“dữ liệu này có đúng kiểu không?”*. Hai loại matcher bổ sung cho nhau. Một contract tốt dùng loại ràng buộc **vừa đủ để phát hiện thay đổi phá vỡ những gì consumer thực sự sử dụng**, đồng thời không trói provider vào những giá trị mẫu không có ý nghĩa tích hợp.

