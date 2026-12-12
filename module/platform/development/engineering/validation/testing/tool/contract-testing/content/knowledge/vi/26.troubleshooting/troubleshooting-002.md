# JSON nhìn giống nhau nhưng khác kiểu, null hoặc cấu trúc

Hai response JSON có thể trông gần như giống hệt khi xem bằng mắt nhưng vẫn không tương thích với consumer. Ví dụ, `125000` và `"125000"` chỉ khác dấu ngoặc kép; `null` và một field không xuất hiện có thể cùng được hiển thị như “không có giá trị” trong log rút gọn; `[]` và `{}` đều rỗng nhưng biểu diễn hai kiểu dữ liệu khác nhau. Với Java/Spring, những khác biệt này ảnh hưởng trực tiếp tới Jackson deserialization, DTO, validation và logic nghiệp vụ.

Trong **contract testing**, Pact hoặc Spring Cloud Contract so sánh response thực tế với kỳ vọng đã được mô tả. Nếu contract yêu cầu một số nguyên nhưng provider trả chuỗi, hoặc consumer mong object lồng nhau nhưng provider trả array, verification có thể fail dù payload nhìn qua vẫn hợp lý. Ngược lại, matcher quá rộng có thể làm test pass trong khi client thực tế không đọc được dữ liệu.

Bài này hướng dẫn chẩn đoán các mismatch JSON về **kiểu dữ liệu, null, field bị thiếu, object/array và cấu trúc lồng nhau**. Nội dung đi từ JSON token và Java type, cách Jackson ánh xạ dữ liệu, cách thiết kế Pact matcher và Spring Cloud Contract DSL, đến quy trình đọc mismatch report, tái hiện bằng payload tối thiểu và sửa đúng lớp gây lỗi. Mục tiêu là phân biệt được ba câu hỏi: **JSON có hợp lệ không, JSON có đúng contract không, và consumer có deserialize/xử lý được không**.

## 1. JSON hợp lệ chưa chắc đúng contract

JSON syntax cho phép nhiều kiểu giá trị:

| JSON token | Ví dụ | Kiểu dữ liệu |
|---|---|---|
| String | `"125000"` | Chuỗi |
| Number | `125000`, `12.5` | Số |
| Boolean | `true`, `false` | Boolean |
| Null | `null` | Giá trị null |
| Object | `{"currency":"VND"}` | Đối tượng |
| Array | `["VND","USD"]` | Mảng |

Một response có thể parse thành JSON hợp lệ nhưng không đáp ứng contract. Ví dụ:

**Contract mong đợi:**

~~~json
{
  "orderId": "ORD-42",
  "totalCents": 125000,
  "paid": true
}
~~~

**Provider thực tế trả:**

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "125000",
  "paid": "true"
}
~~~

Cả hai đều là JSON hợp lệ. Nhưng kiểu của `totalCents` và `paid` đã đổi từ number/boolean thành string. Consumer có DTO chứa `Integer` và `Boolean` có thể deserialize thất bại, bị coercion tùy cấu hình, hoặc nhận hành vi khác với contract đã công bố.

**Đừng dùng “parse được JSON” làm tiêu chí tương thích.** Contract còn ràng buộc kiểu, cấu trúc, giá trị nghiệp vụ và những field consumer sử dụng.

## 2. Đọc mismatch ở cấp JSON token

Khi hai payload khác nhau, hãy so sánh cây JSON hoặc token, không chỉ so sánh văn bản đã format.

| Khác biệt | Expected | Actual | Phân loại |
|---|---|---|---|
| Number/string | `125000` | `"125000"` | Sai kiểu |
| Boolean/string | `true` | `"true"` | Sai kiểu |
| Null/missing | `"currency": null` | Không có currency | Khác trạng thái field |
| Empty string/null | `""` | `null` | Khác giá trị và semantics |
| Object/array | `{"id":"I1"}` | `[{"id":"I1"}]` | Sai cấu trúc |
| Array/object | `[]` | `{}` | Sai kiểu container |
| Nested path | `{"error":{"code":"NOT_FOUND"}}` | `{"code":"NOT_FOUND"}` | Field ở sai đường dẫn |
| Number representation | `1` | `1.0` | Cùng JSON number category nhưng có thể khác mapping/precision |
| Case-sensitive key | `"orderId"` | `"orderID"` | Khác tên field |

JSON object key có phân biệt chữ hoa/chữ thường. `orderId` và `orderID` là hai key khác nhau. Ngược lại, HTTP header names không phân biệt hoa/thường, nhưng quy tắc đó **không áp dụng cho JSON field names**.

### 2.1. Số nguyên và số thập phân

JSON có một loại token number; cú pháp có thể viết `1` hoặc `1.0`. Tuy nhiên, consumer có thể ánh xạ chúng vào Java `Integer`, `Long`, `BigDecimal` hoặc `Double` theo kiểu DTO và cấu hình mapper. Nếu contract yêu cầu số tiền theo đơn vị cent là số nguyên, hãy thể hiện rõ ví dụ và matcher phù hợp, rồi kiểm tra consumer nhận đúng kiểu.

Đối với tiền tệ, không dùng `double` nếu phép tính cần độ chính xác thập phân. Thường dùng số nguyên đơn vị nhỏ nhất (ví dụ cents) hoặc `BigDecimal` với quy tắc scale được xác định. Một payload `12.50` không tương đương chuỗi `"12.50"`; việc đổi number thành string có thể làm hỏng arithmetic hoặc validation.

### 2.2. Giá trị lớn vượt giới hạn kiểu

Một ID dạng số dài hoặc số tiền lớn có thể vượt giới hạn `Integer` hoặc độ chính xác mà `Double` biểu diễn. Nếu giá trị thực chất là định danh, cân nhắc contract nó dưới dạng string. Nếu là số lượng/tổng tiền, chọn `Long` hoặc `BigDecimal` và giới hạn miền giá trị rõ ràng.

Không đổi number thành string chỉ để tránh overflow mà không xem consumer contract. Đây là thay đổi schema có chủ đích, cần versioning và cập nhật client.

## 3. Phân biệt field bị thiếu, null và giá trị mặc định

Ba response sau không đồng nghĩa:

~~~json
{ "currency": "VND" }
~~~

~~~json
{ "currency": null }
~~~

~~~json
{}
~~~

- **Present with value:** field tồn tại và có giá trị.
- **Present with null:** field tồn tại, giá trị JSON là null.
- **Absent:** field không có trong object.

Consumer có thể xử lý ba trường hợp khác nhau. Ví dụ, field currency bị thiếu có thể có nghĩa provider chưa hỗ trợ currency; null có thể có nghĩa đơn hàng chưa xác định currency; VND là giá trị đã xác định.

### 3.1. Java DTO có thể làm mất khác biệt

Ví dụ:

~~~java
public record OrderResponse(
    String orderId,
    String currency
) {}
~~~

Sau deserialization, nếu `currency` bị thiếu hoặc là null, record có thể nhận giá trị null trong cả hai trường hợp. DTO đơn giản không giữ lại thông tin field có xuất hiện trong JSON hay không.

Nếu nghiệp vụ cần phân biệt missing với explicit null, cần biểu diễn presence riêng, dùng JSON tree/JsonNode, custom deserializer hoặc một kiểu wrapper có trạng thái rõ ràng. Không giả định `String` hoặc `Optional<String>` tự động giữ được cả ba trạng thái qua mọi Jackson configuration.

### 3.2. Primitive và wrapper

| Java field | Khi JSON field null/thiếu | Lưu ý |
|---|---|---|
| `int` | Không thể chứa null; có thể thành giá trị mặc định hoặc gây lỗi tùy đường deserialize/config | Dễ che mất khác biệt |
| `Integer` | Có thể là null | Phân biệt được null trong object, nhưng không tự phân biệt missing |
| `boolean` | Không thể chứa null | Cần cẩn thận với mặc định false |
| `Boolean` | Có thể là null | Vẫn cần logic presence nếu missing khác null |
| `String` | Có thể là null | Không phân biệt absent và explicit null sau mapping mặc định |
| `List<T>` | Có thể null hoặc empty | Null và [] là khác nhau |
| `Optional<T>` | Cách ánh xạ phụ thuộc module/configuration | Không nên coi là presence wrapper tổng quát |

Nếu `paid` bị thiếu và DTO primitive `boolean` trở thành false, consumer có thể hiểu nhầm đơn hàng chưa thanh toán. Một default kỹ thuật không nên âm thầm trở thành quyết định nghiệp vụ.

### 3.3. Default value không phải hợp đồng

Giả sử provider bỏ field `retryable`. Consumer DTO có default false và test vẫn pass. Nhưng provider có thể đã vô tình bỏ một field bắt buộc. Nếu contract nói consumer cần field này, Pact/SCC phải kiểm tra sự hiện diện và kiểu của nó; không dựa vào default trong DTO để che lỗi.

## 4. Null, empty và absent trong collection

Collection thường tạo ra mismatch khó nhận biết:

~~~json
{ "items": [] }
~~~

~~~json
{ "items": null }
~~~

~~~json
{}
~~~

Ba dạng này có thể mang nghĩa:

- `[]`: đã truy vấn thành công, không có phần tử.
- `null`: collection chưa xác định hoặc API dùng null theo quy ước riêng.
- Absent: field không được cung cấp hoặc không thuộc representation này.

Một consumer lặp qua `items` có thể xử lý [] an toàn, nhưng ném exception khi null. Nếu field là bắt buộc, contract nên yêu cầu array, kể cả khi rỗng. Nếu field optional, cần định nghĩa rõ absent/null/empty được phép và client phải xử lý ra sao.

### 4.1. Object rỗng không phải array rỗng

~~~json
{ "items": [] }
~~~

và

~~~json
{ "items": {} }
~~~

khác kiểu container. Java `List<Item>` không deserialize từ object JSON thông thường; Jackson thường báo lỗi mapping. Nếu provider đổi collection thành object có key, đó là thay đổi schema:

~~~json
{
  "items": {
    "primary": { "sku": "SKU-1" }
  }
}
~~~

Consumer cần kiểu map hoặc DTO tương ứng. Không sửa test thành “chấp nhận mọi JSON” nếu client production chỉ xử lý array.

### 4.2. Phân biệt array có phần tử và object chứa field

~~~json
{
  "customer": {
    "id": "C-1"
  }
}
~~~

khác:

~~~json
{
  "customer": [
    { "id": "C-1" }
  ]
}
~~~

Một thay đổi từ object sang array thường là breaking change ở cả contract và DTO. Nếu API cần hỗ trợ nhiều customer, thiết kế field mới hoặc endpoint/representation version mới thay vì thay đổi âm thầm kiểu của `customer`.

## 5. Cấu trúc lồng nhau và JSON path

Khi mismatch report nói field không tìm thấy, kiểm tra toàn bộ path từ root.

**Expected:**

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order not found"
  }
}
~~~

**Actual:**

~~~json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order not found"
}
~~~

Giá trị code giống nhau nhưng path đã đổi từ `$.error.code` sang `$.code`. Consumer deserialize vào DTO có field `error` sẽ không đọc được dữ liệu như mong đợi.

Một ví dụ khác:

**Expected:**

~~~json
{
  "customer": {
    "address": {
      "city": "Da Nang"
    }
  }
}
~~~

**Actual:**

~~~json
{
  "customer": {
    "address": "Da Nang"
  }
}
~~~

`address` đã đổi từ object sang string. Một log rút gọn có thể làm thay đổi này khó thấy; JSON path và token type giúp xác định chính xác.

### 5.1. Field name và naming strategy

Spring/Jackson có thể dùng naming strategy để ánh xạ Java `orderId` thành JSON `order_id` hoặc một dạng khác. Nếu provider và consumer dùng cấu hình khác, JSON wire format có thể không khớp dù Java DTO nhìn giống nhau.

Kiểm tra:

- `@JsonProperty` có ghi đè tên field không.
- `@JsonNaming` hoặc ObjectMapper naming strategy có được bật không.
- Getter/record component có tên khác field không.
- Annotation mix-in có được áp dụng trong test profile không.
- Generated SCC test và production ObjectMapper có cùng cấu hình serialization không.

Contract phải mô tả **JSON trên wire**, không phải tên property nội bộ trong Java.

## 6. Jackson trong Spring: vì sao local DTO nhìn đúng nhưng JSON lại khác?

Spring Boot thường cấu hình Jackson thông qua auto-configuration và các customizer. Cùng một DTO có thể serialize khác nhau nếu profile, module hoặc ObjectMapper khác.

### 6.1. Null inclusion khi serialize

Ví dụ:

~~~java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record OrderResponse(
    String orderId,
    String currency
) {}
~~~

Với cấu hình này, property null có thể bị bỏ khỏi JSON khi serialize. Nếu contract yêu cầu explicit null, response có thể thành absent. Nếu consumer chấp nhận absent nhưng không chấp nhận null, điều này cũng có thể ảnh hưởng.

Cần phân biệt annotation trên class/property với cấu hình ObjectMapper toàn cục. Test contract phải chạy đúng serializer production hoặc cấu hình tương đương; không tạo một ObjectMapper thủ công khác chỉ để làm fixture.

### 6.2. Unknown properties và strict deserialization

Consumer có thể được cấu hình bỏ qua field lạ hoặc fail khi gặp field không biết. Nếu provider bổ sung field mới, consumer bỏ qua thường dễ tương thích hơn; nhưng consumer strict có thể fail. Kiểm tra cấu hình ObjectMapper thực tế, đừng suy luận từ default của một phiên bản Spring/Jackson khác.

### 6.3. Coercion và scalar conversion

Một số cấu hình Jackson có thể chuyển chuỗi số thành number hoặc chấp nhận biểu diễn scalar khác. Dựa vào coercion ngầm có rủi ro:

- Provider đổi schema mà consumer không phát hiện.
- Hành vi khác nhau giữa ObjectMapper trong production và test.
- Chuỗi không hợp lệ chỉ fail ở một số giá trị.
- Null/empty string được xử lý khác tùy kiểu và config.

Nếu contract yêu cầu JSON number, hãy yêu cầu provider trả JSON number. Không coi coercion là bằng chứng hai wire types tương đương.

### 6.4. Date/time và format

Một timestamp có thể là string ISO-8601, epoch number hoặc object có nhiều thành phần. Các dạng không thể thay thế nhau nếu consumer dùng parser cụ thể. Ghi rõ format, timezone và precision trong contract; dùng matcher format nếu giá trị động nhưng format là điều consumer cần.

## 7. Cách thiết kế Pact matcher cho JSON

Pact matching cần phản ánh điều consumer phụ thuộc. Chọn matcher quá exact khiến test dễ vỡ vì dữ liệu động; chọn matcher quá rộng khiến provider có thể trả sai schema mà vẫn pass.

| Nhu cầu consumer | Matcher/expectation phù hợp |
|---|---|
| Field phải là số | Type matcher cho number; nếu cần integer domain, kiểm tra giới hạn/ngữ nghĩa bổ sung |
| Field phải là boolean | Boolean type matcher |
| Error code phải đúng | Exact string matcher |
| ID thay đổi theo request | String/type hoặc regex matcher phù hợp |
| Field bắt buộc phải có | Khai báo field trong expected body và xác minh matcher |
| Array chứa các item cùng shape | Matcher theo từng phần tử/each-like phù hợp Pact version |
| Field có thể null | Nullable matcher nếu Pact implementation/spec hỗ trợ, hoặc mô tả interaction riêng |
| Field có thể vắng mặt | Mô tả đúng optionality theo matcher/spec; không đồng nhất với nullable |

### 7.1. Ví dụ Pact JVM: kiểm tra kiểu thay vì khóa giá trị động

~~~java
PactDslJsonBody body = new PactDslJsonBody()
    .stringType("orderId", "ORD-42")
    .integerType("totalCents", 125000)
    .booleanType("paid", true)
    .stringValue("currency", "VND");
~~~

Ở đây:

- orderId chỉ cần là string nếu consumer không phụ thuộc exact ID.
- totalCents phải là number/integer theo matcher được dùng.
- paid phải là boolean.
- currency phải chính xác VND nếu consumer chỉ hỗ trợ loại tiền này.

Tên matcher và semantics cụ thể cần khớp Pact JVM/Pact Specification version của dự án. Nếu cần giới hạn integer dương, type matcher đơn thuần có thể chưa biểu đạt toàn bộ business constraint; bổ sung assertion hoặc interaction phù hợp.

### 7.2. Matcher không thay thế kiểm tra deserialization

Pact consumer test cần gọi client production để response mock được deserialize qua ObjectMapper thật. Một DSL khai báo `integerType("totalCents")` mà test không gọi method client có thể chưa kiểm tra mapping/logic thực tế của ứng dụng.

### 7.3. Extra fields và strictness

Không nên giả định Pact matcher luôn yêu cầu response object chỉ có đúng các key đã khai báo. Matching object thường tập trung vào expected keys; khả năng xử lý extra keys phụ thuộc matching rules/specification và cách tích hợp. Nếu consumer dùng strict schema hoặc fail-on-unknown, cần test hành vi đó riêng.

Ngược lại, đừng xóa một expected key khỏi Pact chỉ vì provider không trả field. Nếu client cần field đó, sửa provider hoặc thay đổi client/contract có kế hoạch.

## 8. Nullability và optionality trong Pact

Nullability và optionality là hai khái niệm khác nhau:

- **Nullable:** field xuất hiện và giá trị có thể là null hoặc một giá trị thuộc kiểu.
- **Optional:** field có thể xuất hiện hoặc vắng mặt.
- **Required non-null:** field phải xuất hiện với giá trị đúng kiểu, không phải null.

Ví dụ minh họa:

~~~json
{
  "middleName": null,
  "currency": "VND"
}
~~~

Nếu `middleName` nullable, consumer có thể chấp nhận null. Nếu `currency` required, việc bỏ currency là mismatch. Không được suy rằng field nullable cũng tự động optional, hoặc optional cũng có nghĩa explicit null được phép.

### 8.1. Khi thư viện không hỗ trợ đúng matcher cần dùng

Các tính năng nullable/optional có thể khác theo Pact Specification và Pact JVM version. Nếu DSL hiện tại không biểu đạt đúng yêu cầu, lựa chọn an toàn có thể là:

1. Dùng các interaction riêng cho trường hợp field có giá trị và null/absent.
2. Nâng Pact JVM/specification lên version hỗ trợ matcher cần thiết sau khi kiểm tra tương thích.
3. Dùng plugin/schema validation nếu workflow đã có và được quản lý.
4. Thiết kế contract sao cho optionality không mơ hồ.

Không tự viết matcher giả hoặc sửa Pact JSON thủ công rồi coi đó là contract được test sinh ra.

## 9. Spring Cloud Contract: kiểm tra type và cấu trúc bằng DSL

Spring Cloud Contract mô tả response trong Groovy hoặc YAML contract, rồi plugin sinh provider test và stub. Ví dụ response JSON:

~~~groovy
Contract.make {
    description "Paid order returns numeric total"

    request {
        method GET()
        url "/v1/orders/ORD-42"
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ORD-42",
            totalCents: 125000,
            paid: true,
            currency: "VND"
        )
    }
}
~~~

Body ở đây thể hiện số và boolean bằng JSON native values, không đặt trong dấu nháy. Nếu provider trả `"125000"` hoặc `"true"`, generated provider test cần phát hiện khác biệt theo contract và test mode.

### 9.1. Matcher theo kiểu dữ liệu

SCC DSL hỗ trợ matcher theo consumer/producer side tùy loại contract và version. Ví dụ ý tưởng:

~~~groovy
body(
    orderId: $(consumer(regex('[A-Z0-9-]+')), producer('ORD-42')),
    totalCents: $(consumer(regex(number())), producer(125000)),
    paid: true
)
~~~

Đây là ví dụ minh họa cú pháp matcher; xác nhận API DSL của SCC release đang dùng, đặc biệt regex và JSON number matcher. Mục tiêu là cho phép ID thay đổi nhưng giữ kiểu và quy tắc mà consumer yêu cầu.

### 9.2. Explicit null và absent

Nếu contract yêu cầu field có giá trị null, phải mô tả explicit null theo cú pháp DSL/JSON phù hợp. Nếu field optional, không đơn giản thêm null vào body rồi gọi đó là optional. Một contract body với field absent và body có field null biểu đạt hai response khác nhau.

Với các cấu trúc quan trọng, nên có contract riêng cho mỗi trường hợp mà consumer xử lý khác nhau. Điều này giúp generated provider test và stub thể hiện chính xác semantics.

## 10. Kiểm tra Java DTO và ObjectMapper độc lập

Khi Pact/SCC báo mismatch, kiểm tra response JSON trước, rồi kiểm tra consumer DTO. Một unit test nhỏ với ObjectMapper có thể phân biệt lỗi wire schema và lỗi mapping.

Ví dụ:

~~~java
ObjectMapper mapper = applicationObjectMapper;

OrderResponse response = mapper.readValue(
    """
    {
      "orderId": "ORD-42",
      "totalCents": 125000,
      "paid": true
    }
    """,
    OrderResponse.class
);

assertThat(response.totalCents()).isEqualTo(125000);
assertThat(response.paid()).isTrue();
~~~

Dùng ObjectMapper được cấu hình bởi Spring application, không khởi tạo mapper mặc định khác nếu mục tiêu là tái hiện production mapping.

Nếu payload thực tế có `"totalCents": "125000"`, test sẽ cho thấy liệu mapper coercion có chấp nhận nó hay không. Dù parse thành công, cần quyết định theo contract: nếu wire type phải number, provider vẫn cần trả number.

### 10.1. JsonNode để kiểm tra presence và token type

Khi cần phân biệt absent với null:

~~~java
JsonNode root = mapper.readTree(payload);

boolean hasField = root.has("currency");
boolean explicitlyNull = hasField && root.get("currency").isNull();
boolean isText = hasField && root.get("currency").isTextual();
boolean isNumber = hasField && root.get("currency").isNumber();
~~~

Lưu ý `has` và `hasNonNull` có semantics khác nhau trong Jackson tree model. Dùng node API phù hợp để kiểm tra presence; đừng dùng một biểu thức boolean không phân biệt null và absent nếu đó là điều đang điều tra.

## 11. Đọc mismatch report theo JSON path

Pact verifier hoặc generated SCC test thường cho biết expected/actual mismatch. Hãy đọc theo thứ tự:

1. **Interaction:** request/response nào đang được kiểm tra?
2. **Provider state:** fixture nào đã được chuẩn bị?
3. **Path:** field ở root hay nested path?
4. **Expected token/type:** contract mong string, number, boolean, null, object hay array?
5. **Actual token/type:** provider thực trả gì?
6. **Presence:** field vắng mặt hay explicit null?
7. **Consumer mapping:** client DTO/mapper có chấp nhận và xử lý thế nào?
8. **Source:** lỗi nằm ở contract, provider serializer, fixture hay consumer expectation?

Ví dụ:

~~~text
Mismatch:
  path: $.items[0].quantity
  expected: integer
  actual: string

Interaction:
  a request for an order with items

Provider state:
  order TEST-ORD-42 contains one item
~~~

Cách đọc: object root và array items có thể đúng, nhưng phần tử đầu tiên có quantity dạng string thay vì number. Tập trung vào mapper/DTO của item; không cần viết lại toàn bộ contract.

### 11.1. Đừng chỉ nhìn formatted JSON

Pretty printer có thể làm payload trông giống nhau hoặc giấu token distinction trong log bị rút gọn. Lấy raw response body hoặc parsed JSON tree từ test harness, giữ đúng content-type và encoding. So sánh token type và path trước khi xem khoảng trắng/formatting.

JSON object member order thường không phải yếu tố contract; whitespace cũng không phải. Đừng điều tra thứ tự key trước khi kiểm tra kiểu, field presence và cấu trúc.

## 12. Quy trình chẩn đoán từ nhỏ đến lớn

Khi thấy “JSON nhìn giống nhau nhưng Pact fail”, làm theo trình tự:

**Bước 1 — Lấy đúng artifact.** Xác nhận Pact revision hoặc SCC contract source được dùng trong lần fail, consumer/provider application version và build ID.

**Bước 2 — Tìm interaction.** Xác định request, provider state và response cụ thể. Không dùng Pact mới nhất nếu đang điều tra một lần chạy cũ.

**Bước 3 — Trích expected và actual.** Lấy response body đã redacted từ verifier log/test report. Không dùng dữ liệu production.

**Bước 4 — So sánh JSON token.** Kiểm tra type, null, missing, array/object, nested path, key spelling và number range.

**Bước 5 — Kiểm tra serializer provider.** Xem DTO, Jackson annotations, custom serializer, ObjectMapper config, profile và content negotiation.

**Bước 6 — Kiểm tra deserializer consumer.** Dùng ObjectMapper production để parse payload; kiểm tra wrapper/primitive, unknown properties, null handling và custom modules.

**Bước 7 — Chọn nơi sửa.** Contract sai thì sửa consumer test/contract source; provider sai thì sửa DTO/mapper/handler; consumer mapping sai thì sửa client/DTO. Không sửa matcher để che một schema regression.

**Bước 8 — Chạy lại đúng test.** Dùng cùng commit, toolchain, profile, fixture và contract revision; publish verification mới với application version mới nếu source đã đổi.

## 13. Bảng lỗi thường gặp và hướng sửa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Expected integer, actual string | Provider serialize số thành chuỗi hoặc DTO khai báo String | Sửa provider DTO/serializer; giữ numeric contract |
| Expected boolean, actual string | Giá trị boolean được format thành text | Sửa mapper/DTO, không coercion âm thầm |
| Field expected nhưng missing | Null inclusion, naming strategy hoặc mapper bỏ field | Kiểm tra serialized response và annotation |
| Expected null, actual absent | NON_NULL inclusion hoặc custom serializer | Xác định contract muốn null hay absent |
| Expected absent, actual null | Provider luôn serialize null | Kiểm tra Include policy và optionality |
| Expected array, actual object | DTO/map shape thay đổi | Sửa schema/provider hoặc version API |
| Expected object, actual array | Collection hóa field đơn | Đánh giá breaking change và migration |
| Nested field không tìm thấy | Field chuyển path hoặc đổi tên | Đọc JSON path, @JsonProperty và naming strategy |
| Local pass, CI fail | ObjectMapper/profile/dependency khác | So sánh effective config/toolchain |
| Consumer parse pass nhưng Pact fail | Coercion che wire-type mismatch | Giữ contract đúng wire type và sửa provider |
| Pact pass nhưng client runtime fail | Interaction chưa gọi client thật hoặc mapper khác | Dùng production client/ObjectMapper trong consumer test |
| SCC generated test pass bất ngờ | Matcher quá rộng hoặc test không chạy | Kiểm tra generated source và test count |
| Number bị mất precision | Dùng Double cho số lớn/tiền | Dùng Long/BigDecimal hoặc biểu diễn string có contract |
| Null làm primitive thành default | DTO dùng primitive hoặc config coercion | Dùng wrapper/presence model và validation |

## 14. Thiết kế contract để vừa chặt vừa chịu được dữ liệu động

Một contract tốt phân biệt:

- **Kiểu bắt buộc:** string, number, boolean, object, array.
- **Giá trị nghiệp vụ cố định:** status code, enum, currency nếu consumer phụ thuộc.
- **Giá trị động:** ID, timestamp, correlation ID.
- **Optionality:** required, nullable hoặc optional.
- **Shape:** field path, object/array, collection element structure.
- **Giới hạn:** miền giá trị, độ dài, format, precision khi consumer cần.

Ví dụ response order:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND",
  "paid": true,
  "items": [
    {
      "sku": "SKU-1",
      "quantity": 2
    }
  ],
  "note": null
}
~~~

Có thể mô tả:

- orderId: string matcher.
- status: exact PAID nếu consumer rẽ nhánh theo trạng thái.
- totalCents: number/integer và miền không âm.
- currency: exact VND nếu consumer chỉ hỗ trợ VND.
- paid: boolean.
- items: array of objects với sku string và quantity integer.
- note: nullable nếu API cam kết explicit null; optional nếu field có thể vắng mặt; không nhập nhằng hai dạng.

Không exact-match ID hoặc timestamp chỉ để test ổn định. Cũng không dùng matcher type cho error code hoặc enum mà consumer cần chính xác.

## 15. Ví dụ end-to-end: sửa mismatch number/string

Consumer contract yêu cầu:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": 125000
}
~~~

Provider thực trả:

~~~json
{
  "orderId": "ORD-42",
  "totalCents": "125000"
}
~~~

DTO provider:

~~~java
public record OrderResponse(
    String orderId,
    String totalCents
) {}
~~~

DTO consumer:

~~~java
public record OrderView(
    String orderId,
    Integer totalCents
) {}
~~~

Các bước:

1. Verifier chỉ ra `$.totalCents` expected number, actual string.
2. Kiểm tra provider DTO: totalCents đang là String.
3. Xác nhận miền nghiệp vụ là số cent nguyên và nằm trong giới hạn phù hợp.
4. Đổi provider DTO/property sang kiểu số phù hợp, ví dụ `Long`.
5. Kiểm tra serializer phát JSON number, không phải chuỗi.
6. Chạy provider verification lại trên đúng fixture.
7. Publish verification result với provider version mới.
8. Chạy can-i-deploy theo môi trường trước khi rollout.

Không sửa Pact matcher thành string nếu consumer cần thực hiện phép tính trên totalCents. Nếu API chủ đích muốn truyền số dưới dạng string để giữ độ chính xác hoặc tương thích client, phải thay đổi contract và consumer DTO có kế hoạch; không coi đó là một bản sửa kỹ thuật vô hại.

## 16. Ví dụ end-to-end: null và missing

Contract consumer mong response có:

~~~json
{
  "orderId": "ORD-42",
  "currency": null
}
~~~

Provider trả:

~~~json
{
  "orderId": "ORD-42"
}
~~~

Verifier báo thiếu `currency`. Kiểm tra:

- DTO provider có field currency null không?
- Jackson có cấu hình bỏ null khi serialize không?
- Contract có thật sự yêu cầu explicit null hay field chỉ optional?
- Consumer có phân biệt “chưa xác định currency” với “provider không gửi field” không?

Nếu semantics là nullable và field phải luôn xuất hiện, sửa serializer/config để emit null hoặc sửa provider response model. Nếu semantics là optional, cập nhật contract và consumer logic để cho phép absent. Không tự thay matcher chỉ để qua test; phải quyết định semantics trước.

Một cách kiểm tra payload trước mapping:

~~~java
JsonNode node = objectMapper.readTree(responseBody);

if (!node.has("currency")) {
    throw new AssertionError("currency field is absent");
}
if (!node.get("currency").isNull()) {
    throw new AssertionError("currency must be explicit null");
}
~~~

Assertion này phù hợp khi API yêu cầu explicit null. Nếu contract cho phép cả absent và null, test cần mô tả cả hai trạng thái thay vì áp đặt một trạng thái.

## 17. Provider state và dữ liệu phải tạo đúng JSON shape

Một provider state có thể tạo fixture sai kiểu dù database column đúng:

- JDBC projection trả numeric nhưng mapper chuyển thành String.
- Entity field là Long nhưng DTO mapping gọi `toString()`.
- Empty collection bị thay bằng Map rỗng.
- Null bị bỏ qua bởi @JsonInclude.
- Nested entity được flatten trong response mapper.
- Test fixture thiếu child record nên array/object khác kỳ vọng.

Khi mismatch xuất hiện, kiểm tra toàn chuỗi:

~~~text
Provider state
    ↓
Test fixture / repository
    ↓
Entity or projection
    ↓
DTO mapper
    ↓
Jackson ObjectMapper
    ↓
HTTP response body
    ↓
Pact/SCC matching
~~~

Đừng chỉ kiểm tra database row. Contract được đánh giá trên response/message đã serialize, vì vậy mapper và serializer là một phần đường đi cần kiểm tra.

## 18. Checklist trước khi kết luận JSON mismatch

- [ ] Đã lấy đúng Pact revision/SCC contract và provider build của lần fail.
- [ ] Đã xác định interaction và provider state cụ thể.
- [ ] Đã so sánh raw JSON token, không chỉ formatted text.
- [ ] Đã kiểm tra string/number/boolean/object/array.
- [ ] Đã phân biệt missing, explicit null, empty string và empty collection.
- [ ] Đã kiểm tra JSON path, field name và case sensitivity.
- [ ] Đã kiểm tra number range, precision và scale.
- [ ] Đã kiểm tra Jackson annotations, naming strategy và ObjectMapper thực tế.
- [ ] Đã kiểm tra primitive/wrapper và DTO null handling.
- [ ] Consumer Pact test gọi client production và dùng mapper thật.
- [ ] Pact/SCC matcher bảo vệ đúng kiểu và business values.
- [ ] Không nới matcher để che provider regression.
- [ ] Provider state fixture tạo response ổn định và độc lập.
- [ ] Sau khi sửa, verification được chạy lại và publish với version mới.
- [ ] Dữ liệu/log được redacted; không dùng production payload.

## 19. Liên hệ Pact, Pact Broker và Spring Cloud Contract

| Thành phần | Vai trò khi điều tra JSON |
|---|---|
| Pact consumer test | Tạo interaction và matcher phản ánh nhu cầu client |
| Pact mock server | Trả response mẫu để chạy HTTP client consumer thật |
| Pact artifact | Lưu expected status/header/body và matching rules |
| Pact provider verifier | So sánh response provider thật với Pact |
| Pact Broker | Lưu pact versions và verification results để các pipeline phối hợp |
| Spring Cloud Contract DSL | Mô tả request/response, type và cấu trúc để sinh provider tests/stubs |
| SCC generated test | Xác minh response của provider theo contract source |
| Jackson/ObjectMapper | Chuyển JSON wire format sang Java DTO và ngược lại |

Pact Broker không tự sửa JSON mismatch; nó lưu contract và verification evidence. Spring Cloud Contract cũng không làm cho DTO tự tương thích; generated tests chỉ có ý nghĩa khi chạy đúng provider implementation, base class, test mode và serializer.

## 20. Tài liệu tham khảo

- [Pact — Matching rules](https://docs.pact.io/getting_started/matching)
- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact JVM — Provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [Spring Boot — JSON](https://docs.spring.io/spring-boot/reference/features/json.html)
- [Jackson Databind](https://github.com/FasterXML/jackson-databind)

Tên matcher, nullability và optional-field behavior phụ thuộc Pact Specification, Pact JVM và Spring Cloud Contract version. Đối chiếu đúng release mà dự án đang pin; đừng lấy ví dụ API từ một version khác rồi mặc định nó có cùng semantics.

**Kết luận:** JSON nhìn giống nhau không có nghĩa là cùng contract. Number và string, boolean và string, explicit null và absent, array và object, hoặc field đúng giá trị nhưng sai path đều có thể làm consumer hỏng. Hãy đọc mismatch theo JSON path và token type, kiểm tra cả provider state → DTO mapper → Jackson serializer → wire response, rồi đối chiếu với Pact/SCC matcher và ObjectMapper của consumer. Sửa ở đúng lớp tạo sai khác, giữ matcher đủ chặt và chạy lại verification với đúng version sẽ tạo bằng chứng tương thích đáng tin cậy.

