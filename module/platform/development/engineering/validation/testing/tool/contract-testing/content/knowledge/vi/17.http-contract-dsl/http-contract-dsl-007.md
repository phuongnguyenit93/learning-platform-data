# Body matcher và điều kiện kiểm tra JSON

Một HTTP contract thường kiểm tra **status code**, **header** và **body**. Với body JSON, chỉ so sánh nguyên chuỗi JSON hoặc chép nguyên một response mẫu vào assertion là chưa đủ: có trường cần chính xác từng giá trị, có trường chỉ cần đúng kiểu, có trường động như ID/timestamp, và có mảng cần quy tắc số lượng phần tử. **Body matcher** giúp diễn đạt những điều consumer thực sự dựa vào, thay vì làm test dễ vỡ vì các giá trị không quan trọng hoặc quá lỏng đến mức bỏ lọt thay đổi phá vỡ tích hợp.

Trong module kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, bài này thuộc chương **DSL hợp đồng HTTP**. Ta sẽ viết JSON body expectation cho cả request và response, chọn exact/type/regex matcher, diễn đạt cấu trúc mảng và JSONPath, xử lý null/field vắng mặt, cùng những giới hạn của matcher khi xác minh provider và thiết kế CI/CD.

## 1. Bài toán: một JSON có nhiều mức ràng buộc

Giả sử `checkout-app` gọi `order-service`:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

Provider trả:

```json
{
  "orderId": "O-700",
  "status": "PAID",
  "createdAt": "2026-12-12T10:15:30Z",
  "total": {
    "amountMinor": 125000,
    "currency": "VND"
  },
  "items": [
    { "sku": "SKU-42", "quantity": 2 }
  ]
}
```

Các trường không nhất thiết có cùng điều kiện:

| JSON field | Consumer cần gì? | Matcher/kiểm tra nên cân nhắc |
|---|---|---|
| `orderId` | Đúng ID của đơn đang truy vấn hoặc đúng định dạng ID | Exact nếu liên quan path; regex/type nếu ID có thể thay đổi theo state |
| `status` | Bật chức năng chỉ khi `PAID` | Exact `PAID` trong interaction này |
| `createdAt` | Đọc được timestamp chuẩn ISO-8601 có offset | Date-time/regex matcher tương thích công cụ |
| `total.amountMinor` | Số nguyên, không phải chuỗi | Integer type; kiểm tra giá trị/giới hạn riêng nếu thuộc nghiệp vụ |
| `total.currency` | Consumer tính/hiển thị bằng VND | Exact `VND` |
| `items` | Có ít nhất một item | Array matcher và min size |
| `items[*].sku` | SKU theo định dạng của domain | String/regex phù hợp |
| `items[*].quantity` | Số nguyên hợp lệ | Integer type + quy tắc dương nếu cần |

Một matcher tốt phải phản ánh **hợp đồng sử dụng dữ liệu**. Nếu consumer cần đúng trạng thái `PAID` để tiếp tục giao dịch, thay bằng “bất kỳ string” có thể làm mất một bảo đảm quan trọng. Ngược lại, nếu consumer chỉ hiển thị `createdAt` và không quan tâm giây hiện tại, khóa cứng timestamp khiến provider test dễ thất bại giả.

## 2. Phân biệt example, matching rule và assertion

Ba khái niệm thường xuất hiện cùng nhau:

1. **Example value**: một giá trị cụ thể trong body mẫu, ví dụ `"O-700"`. Pact mock server dùng example này khi trả response cho consumer test.
2. **Matching rule (matcher)**: điều kiện áp lên giá trị provider thực trả, ví dụ “là string”, “khớp regex”, “là số nguyên”, “mảng có ít nhất một phần tử”.
3. **Assertion/verification**: kết quả thực thi của công cụ khi đối chiếu request/response thực với các kỳ vọng đã khai báo.

Ví dụ một body matcher có thể được diễn đạt:

```text
Example:
  "orderId": "O-700"

Rule:
  $.orderId matches ^O-[0-9]+$

Actual provider response:
  "orderId": "O-928"

Verification:
  PASS theo regex, dù actual không bằng example
```

Lưu ý: nếu consumer gọi đường dẫn `/orders/O-700` và cần response trả về đúng ID đó, matcher regex cho phép `O-928` có thể **quá lỏng về ngữ nghĩa**. Phải kiểm tra sự liên hệ request–response bằng điều kiện thích hợp, provider state hoặc test nghiệp vụ bổ sung. Matcher không tự biết một số ở body phải bằng ID trong path.

## 3. Các kiểu so khớp JSON thường gặp

| Matcher | Câu hỏi được trả lời | Ví dụ PASS | Ví dụ FAIL |
|---|---|---|---|
| **Equality / exact** | Giá trị có bằng kỳ vọng? | `"PAID"` = `"PAID"` | `"CREATED"` |
| **String type** | Giá trị có là string? | `"abc"` | `42` |
| **Integer type** | Giá trị có là số nguyên? | `2` | `"2"` |
| **Decimal/number type** | Giá trị có là số JSON hợp lệ theo rule? | `125.50` | `"125.50"` |
| **Regex** | Chuỗi có tuân định dạng? | `"SKU-42"` với `^SKU-[0-9]+$` | `"abc"` |
| **Datetime format** | Chuỗi có là timestamp theo định dạng? | `"2026-12-12T10:15:30Z"` | `"yesterday"` |
| **Array size/type** | Có đủ phần tử? Mỗi item có hình dạng đúng? | Mảng có 1 item hợp lệ | Mảng rỗng nếu min=1 |
| **Null / presence** | Field phải null, phải có, hay được vắng mặt? | Theo schema đã thống nhất | Field thiếu khi required |

**So khớp kiểu không kiểm tra mọi giới hạn nghiệp vụ.** Integer matcher có thể chấp nhận `-100` dù `quantity` phải dương; string matcher có thể chấp nhận một trạng thái enum mới dù consumer không xử lý được. Ngược lại, regex chỉ kiểm tra chuỗi, không thể tự đảm bảo dữ liệu được lưu, truy vấn hoặc liên kết đúng giữa các service.

### Ví dụ exact so với type

Với response:

```json
{
  "status": "PAID",
  "quantity": 2
}
```

Nếu cả hai field được so exact, `"status": "CREATED"` và `"quantity": 3` đều fail. Nếu quy tắc chỉ yêu cầu `status` là string và `quantity` là integer, cả hai thay đổi có thể pass dù consumer phân nhánh sai. Do đó hãy ưu tiên ràng buộc chính xác các hằng nghiệp vụ **khi giá trị cụ thể quyết định hành vi consumer**.

## 4. Pact JVM: khai báo body JSON và matcher theo field

Ở consumer test Pact JVM (cú pháp DSL minh họa, kiểm tra API theo version Pact JVM của dự án), ta có thể mô tả response:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringValue("orderId", "O-700")
        .stringValue("status", "PAID")
        .stringMatcher(
            "createdAt",
            "^\\d{4}-\\d{2}-\\d{2}T.*(?:Z|[+-]\\d{2}:\\d{2})$",
            "2026-12-12T10:15:30Z")
        .object("total")
            .integerType("amountMinor", 125000)
            .stringValue("currency", "VND")
        .closeObject();

    return pact
        .given("order O-700 is paid")
        .uponReceiving("read a paid order")
            .method("GET")
            .path("/orders/O-700")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(response)
        .toPact();
}
```

Trong đoạn này:

- `stringValue` mô tả giá trị string phải so khớp chính xác.
- `integerType` yêu cầu JSON number mang tính số nguyên; sample number giúp mock trả một giá trị có nghĩa.
- `stringMatcher` tạo regex matcher kèm example.
- `object(...)` và `closeObject()` xây cấu trúc JSON lồng nhau.
- `given(...)` đặt tên provider state để provider verification chuẩn bị đơn hàng.

Ví dụ tập trung vào body matcher; cần các import/dependency và các phương thức DSL tương ứng phiên bản Pact JVM. Với timestamp, matcher datetime của thư viện (nếu có và phù hợp) thường dễ bảo trì hơn regex tự viết. Regex ở đây minh họa hình thức cơ bản, **không phải bộ xác thực ISO-8601 đầy đủ**, vì một regex đơn giản có thể chấp nhận ngày không tồn tại hoặc precision không như ý.

### Vì sao Pact consumer test vẫn cần gọi client thật?

Việc chỉ tạo `PactDslJsonBody` chưa xác minh code consumer. Consumer test phải gửi request qua HTTP client production vào Pact mock server, rồi assert cách client deserialize và sử dụng response:

```text
OrderHttpClient (production code)
      |
      v
Pact Mock Server -> example response
      |
      v
Consumer assertions -> Pact interaction output
```

Nếu tự tạo một DTO với giá trị `PAID` rồi assert, test không kiểm tra HTTP method, URL, header, JSON mapping hay behavior của client. Provider verification chỉ diễn ra ở bước provider đọc Pact và chạy against implementation thực.

## 5. Request body cũng có matcher, không chỉ response

Đối với `POST /orders`, consumer gửi JSON:

```json
{
  "customerId": "C-18",
  "items": [
    { "sku": "SKU-42", "quantity": 2 }
  ],
  "paymentMethod": "CARD"
}
```

Provider cần biết request hợp lệ đến mức nào. Ví dụ:

- `customerId` phải theo định dạng ID đã thỏa thuận.
- `items` cần ít nhất một item.
- `quantity` là số nguyên dương; chỉ type matcher có thể chưa đủ.
- `paymentMethod` thuộc tập phương thức hiện được provider hỗ trợ.

Trong Pact consumer test, request body expectation được dùng để xác nhận **consumer gửi đúng request tới mock server**. Trong Spring Cloud Contract, contract request body được dùng khi generated provider test gửi request tới provider và khi stub matching nhận request từ consumer. Hai công cụ có cùng mục tiêu bảo vệ ranh giới, nhưng DSL, matching semantics và quá trình sinh test/stub không giống hệt nhau.

Không nên cho phép mọi request body chỉ vì provider hiện tại parse JSON được. Một request đổi `quantity` từ number sang string có thể là breaking change dù cùng giá trị hiển thị.

## 6. JSONPath: chọn đúng field và đúng phạm vi kiểm tra

**JSONPath** là cú pháp trỏ tới các thành phần trong JSON, thường gặp trong Spring Cloud Contract `bodyMatchers` và trong công cụ assertion JSON:

| JSONPath | Ý nghĩa minh họa | Trường hợp dùng |
|---|---|---|
| `$.orderId` | Field orderId ở root | Kiểm tra ID |
| `$.total.amountMinor` | Field lồng trong total | Kiểm tra số tiền |
| `$.items` | Toàn bộ array items | Kiểm tra số lượng phần tử |
| `$.items[0].sku` | SKU của item đầu | Khi thứ tự là một phần contract |
| `$.items[*].sku` | SKU của các phần tử trong items | Quy tắc áp cho nhiều item |
| `$.shipping.address.city` | City trong object lồng | Kiểm tra field bắt buộc |

Với JSON:

```json
{
  "items": [
    { "sku": "SKU-42", "quantity": 2 },
    { "sku": "SKU-73", "quantity": 1 }
  ]
}
```

Đường dẫn `$.items[0].sku` chọn một field cụ thể; `$.items[*].sku` chọn nhiều field. Không nhầm giữa:

- Rule cho **tất cả phần tử đã tồn tại**.
- Rule **bắt buộc tồn tại ít nhất một phần tử**.
- Rule **số phần tử bằng một con số cụ thể**.
- Rule **thứ tự các phần tử** có/không có ý nghĩa.

Một rule chỉ trỏ đến `$.items[*].sku` có thể không đủ để bắt mảng rỗng, tùy cơ chế xử lý đường dẫn không tìm thấy và matcher version. Nếu consumer bắt buộc có item, hãy mô tả min size một cách tường minh. Đồng thời, pattern JSONPath trong SCC không có nghĩa mọi wildcard sẽ xử lý giống matcher cho array của Pact; đối chiếu semantics theo công cụ và phiên bản.

## 7. Array body: hình dạng phần tử, độ dài và thứ tự

Mảng là nguồn gốc của nhiều contract test quá cứng hoặc quá lỏng:

```json
{
  "items": [
    { "sku": "SKU-42", "quantity": 2 },
    { "sku": "SKU-73", "quantity": 1 }
  ]
}
```

Nếu contract so sánh chính xác cả mảng mẫu, nó có thể fail chỉ vì provider trả thêm một item hợp lệ. Nếu chỉ kiểm tra `items` là array mà không kiểm tra phần tử, provider có thể trả sai schema bên trong.

Nên phân định:

1. **Min/max occurrence**: mảng có được rỗng không; số item có giới hạn không?
2. **Element shape**: mỗi item cần field `sku`, `quantity`, v.v.?
3. **Ordering**: danh sách có sắp xếp theo thứ tự API cam kết không?
4. **Uniqueness**: `sku` có được lặp không? Quy tắc này cần kiểm tra riêng nếu tool không hỗ trợ.
5. **Cross-element constraints**: tổng quantity hoặc tổng amount có khớp summary không? Thường cần test nghiệp vụ bổ sung.

### Pact DSL cho array tối thiểu

Một cấu trúc minh họa dùng array matcher của Pact JVM:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .minArrayLike("items", 1)
        .stringMatcher("sku", "^SKU-[0-9]+$", "SKU-42")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

`minArrayLike` biểu diễn mảng có tối thiểu một phần tử và mỗi phần tử tuân cấu trúc rule khai báo. Cách xây chuỗi DSL/overload, example count và giá trị return của `closeObject()/closeArray()` cần khớp Pact JVM đang sử dụng. Không coi code minh họa này là chứng cứ đã chạy test trong dự án.

### Mảng có thứ tự và không có thứ tự

Nếu API cam kết các giao dịch được sắp từ mới đến cũ, thứ tự là một phần contract. Nếu provider chỉ cam kết “danh sách các địa chỉ”, thứ tự có thể không quan trọng và consumer không nên dựa vào element đầu tiên. Pact array matching, list assertions và thư viện hỗ trợ unordered matching có semantics khác nhau; **không mặc định `eachLike` hoặc `minArrayLike` xác minh thứ tự nghiệp vụ**. Hãy kiểm thử sorting ở service/API hoặc assertion phù hợp nếu đó là điều consumer cần.

## 8. Field có mặt, vắng mặt, null và optional

JSON phân biệt các trường hợp:

```json
{ "discountCode": null }
```

```json
{}
```

```json
{ "discountCode": "" }
```

```json
{ "discountCode": "WELCOME" }
```

Đây là bốn cấu trúc khác nhau, không nhất thiết có cùng nghĩa. Với Java DTO, khi deserialize có thể có cả null do missing field lẫn null JSON rõ ràng; consumer cần chiến lược xác định nếu ngữ nghĩa nghiệp vụ đòi phân biệt.

### Quy tắc thiết kế

- Field **required**: cần tồn tại theo contract, đúng kiểu và phù hợp các matching rules.
- Field **optional**: có thể vắng mặt, nhưng nếu xuất hiện phải hợp lệ; khả năng biểu diễn optional phụ thuộc Pact Specification và DSL đang dùng.
- **Explicit null**: chỉ chấp nhận khi contract nói null có nghĩa; không tự giả định string matcher chấp nhận null.
- **Empty string**: vẫn là string, nhưng có thể vi phạm `non-empty` hoặc format rule.
- **Extra fields**: provider có thể trả thêm field mà consumer không sử dụng; phản ứng của matcher phụ thuộc request/response và configuration. Không mặc định mọi bộ kiểm tra đều “strict JSON schema”.

Với JSON response, consumer thường chỉ nên ràng buộc những field nó thực sự sử dụng. Với request, provider có thể yêu cầu field bổ sung hoặc từ chối field không biết tùy giao ước; test phải phản ánh behavior thực, không áp một giả định chung.

### Tránh che lỗi required field

Nếu DTO Java gán giá trị mặc định khi field bị thiếu, consumer test có thể PASS dù provider đã bỏ field bắt buộc. Hãy có contract matching rule và test consumer validation rõ khi field đó là thiết yếu.

## 9. JSON number, tiền tệ và giới hạn giá trị

JSON có kiểu number, không có kiểu “integer” hay “double” riêng ở cú pháp dữ liệu; các thư viện matching và deserialization có thể phân biệt giá trị nguyên/thập phân theo cách biểu diễn hoặc kiểu dữ liệu. `2`, `2.0` và `"2"` không được coi đồng nhất chỉ vì chúng có vẻ cùng độ lớn.

Với tiền tệ:

```json
{
  "total": {
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

Nên dùng số nguyên minor units khi giao ước chọn cách đó. Nếu API dùng decimal, hãy mô tả scale/precision và cách làm tròn nhất quán, thường dùng `BigDecimal` trong Java thay vì phụ thuộc phép toán `double` cho tài chính.

| Điều cần bảo vệ | Matcher phù hợp? | Cần test khác? |
|---|---|---|
| `amountMinor` là số nguyên | Integer type | Không nếu chỉ cần kiểu |
| `currency` đúng `VND` | Exact string | Không nếu interaction chỉ dùng VND |
| `amountMinor >= 0` | Matcher/rule giới hạn nếu công cụ hỗ trợ | Có thể cần validation test |
| `total = sum(items)` | Không được suy ra từ type matcher | Cần test logic/cross-field |
| `amountMinor` tương ứng số tiền consumer gửi | Không được suy ra từ ví dụ | Cần state/kiểm thử quan hệ request–response |

**Type matcher không tự bảo vệ tính đúng đắn của tiền.** Nếu consumer hiển thị hoặc trừ tiền dựa vào amount, cần có assertion nghiệp vụ rõ cho các interaction tương ứng.

## 10. Regex, định dạng và giới hạn cú pháp

Regex phù hợp với những chuỗi cần đúng format nhưng có giá trị động:

```text
^O-[0-9]+$        # order ID minh họa: O-700
^SKU-[0-9]+$      # SKU minh họa: SKU-42
^[A-Z]{3}$        # currency code ba chữ hoa, nhưng chưa kiểm tra mã hợp lệ
```

Regex quá rộng như `.*` hoặc `[a-zA-Z0-9]+` có thể khiến provider trả sai giá trị mà test vẫn PASS. Regex quá chặt có thể khiến test FAIL khi provider thay đổi định dạng đã được thỏa thuận mở rộng.

Các giới hạn quan trọng:

- `^[A-Z]{3}$` cho phép `ZZZ`; nó không chứng minh đó là ISO currency hợp lệ.
- Regex cho ngày có thể khớp `2026-99-99` trừ khi validator thực sự parse calendar date.
- Regex cho UUID có thể xác nhận format nhưng không chứng minh UUID tương ứng resource có thật.
- Regex cho enum mở không chứng minh consumer xử lý mọi giá trị phù hợp.
- Anchors, escaping và quy tắc match có thể khác giữa engine DSL; cần thử matcher với ví dụ pass/fail cụ thể.

Ưu tiên matcher có ý nghĩa domain hoặc thư viện datetime/UUID/enum khi công cụ cung cấp và phù hợp. Dùng regex khi thực sự cần mô tả cấu trúc văn bản, không thay cho mọi kiểm tra nghiệp vụ.

## 11. Một Pact interaction có thể kết hợp matcher chặt và lỏng

Trong cùng một response, hãy kiểm tra đúng mức:

```text
status HTTP:        200             (exact)
orderId:            "O-700"         (exact theo provider state)
status:             "PAID"          (exact cho nhánh thanh toán)
createdAt:          ISO-8601 UTC    (format)
total.currency:     "VND"           (exact)
total.amountMinor:  integer         (type; thêm test total đúng nếu cần)
items:              >= 1 item      (min occurrence)
items[*].sku:       SKU pattern     (regex)
items[*].quantity:  integer         (type và domain constraint riêng)
```

Không có quy tắc rằng toàn bộ body phải strict hoặc toàn bộ body phải type matching. Một contract hữu ích thường **kết hợp nhiều loại matcher theo field**, vì consumer phụ thuộc vào các trường ở các mức độ khác nhau.

## 12. Spring Cloud Contract Groovy DSL: `bodyMatchers`

Spring Cloud Contract (SCC) có thể mô tả HTTP contract bằng Groovy DSL rồi sinh provider tests và stub mappings. Với JSON, `bodyMatchers` thường kết hợp các rule như `byType`, `byRegex` và `byEquality`, được gắn bằng đường dẫn JSONPath.

Ví dụ contract cho thao tác tạo đơn (mang tính minh họa, cần kiểm tra API/version và cấu hình plugin SCC của dự án):

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Create an order"

    request {
        method POST()
        url("/orders")
        headers {
            contentType(applicationJson())
        }
        body([
            customerId: "C-18",
            items: [
                [sku: "SKU-42", quantity: 2]
            ],
            paymentMethod: "CARD"
        ])
        bodyMatchers {
            jsonPath('$.customerId', byRegex('^C-[0-9]+$'))
            jsonPath('$.items', byType {
                minOccurrence(1)
            })
            jsonPath('$.items[*].sku', byRegex('^SKU-[0-9]+$'))
            jsonPath('$.items[*].quantity', byType())
            jsonPath('$.paymentMethod', byEquality())
        }
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: "O-700",
            status: "CREATED",
            total: [
                amountMinor: 125000,
                currency: "VND"
            ]
        ])
        bodyMatchers {
            jsonPath('$.orderId', byRegex('^O-[0-9]+$'))
            jsonPath('$.status', byEquality())
            jsonPath('$.total.amountMinor', byType())
            jsonPath('$.total.currency', byEquality())
        }
    }
}
```

Trong ví dụ:

- `request.body` mô tả JSON mà consumer gửi.
- `request.bodyMatchers` diễn đạt rule để stub có thể matching request phù hợp và để test kiểm tra các điều kiện theo semantics của SCC.
- `response.body` là response mẫu sinh stub và là cơ sở expectation trong provider test.
- `response.bodyMatchers` mô tả cách generated provider test đánh giá giá trị thực.
- `byEquality()` giữ giá trị example như điều kiện so chính xác cho field quan trọng.
- `byType()` kiểm tra hình dạng/kiểu tương ứng, không bắt buộc bằng số mẫu.
- `byRegex(...)` kiểm tra định dạng string.
- `minOccurrence(1)` làm rõ mảng không được rỗng ở matcher có hỗ trợ occurrence.

**Lưu ý quan trọng:** semantics `byType` khi áp vào object, array hay các số JSON, vị trí xử lý response matcher và khả năng của `minOccurrence` tùy SCC version. Một số DSL khác dùng YAML contracts hoặc có API matcher khác; ví dụ trên là hướng cấu trúc, không phải cam kết mọi bản SCC đều biên dịch nguyên xi. Cần giữ plugin và generated test framework cùng bộ phiên bản tương thích với Spring Boot.

### Vì sao request và response có chiều kiểm chứng khác nhau?

Trong SCC, provider-side generated test tạo request theo contract rồi gửi vào provider thật, sau đó assert response. Stub mappings sinh từ contract cung cấp một response mô phỏng khi consumer gửi request phù hợp.

```text
                   CONTRACT DSL
                request + response
                   /       \
                  /         \
   Generated provider test   Stub mapping/artifact
      -> provider thật        -> consumer test
      -> kiểm tra response    -> trả response ví dụ
```

Một response stub đúng định dạng không tự chứng minh provider thật trả response như vậy. Chỉ khi generated provider tests chạy và PASS trên implementation thích hợp mới có evidence ở phía provider. Ngược lại, provider test PASS chưa chứng minh consumer mới deserialize và xử lý đúng mọi trường hợp cần thiết.

## 13. Phân biệt `byEquality`, `byType` và `byRegex` trong SCC

Giả sử response mẫu:

```json
{
  "status": "CREATED",
  "orderId": "O-700",
  "quantity": 2
}
```

Có ba lựa chọn khác nhau:

```groovy
bodyMatchers {
    jsonPath('$.status', byEquality())
    jsonPath('$.orderId', byRegex('^O-[0-9]+$'))
    jsonPath('$.quantity', byType())
}
```

- `status`: chỉ `CREATED` là đúng ở interaction này; nếu response thành `CANCELLED` thì fail.
- `orderId`: có thể là `O-700` hoặc `O-701` nếu phù hợp regex; **không xác minh nó bằng ID trong URL**.
- `quantity`: phải phù hợp kiểu số của example; **không chứng minh số dương hoặc bằng số lượng trong request**.

Nếu consumer cần đúng `quantity=2` để đối chiếu với request, hãy dùng ràng buộc phù hợp hoặc bổ sung test cho quan hệ này, không tự cho rằng `byType` bảo đảm.

### Matcher của response có thể che lỗi nghiệp vụ

Ví dụ provider response trả `total.amountMinor=1` thay vì `125000`. Nếu contract chỉ `byType()`, verification có thể PASS. Điều này không hẳn sai: contract có thể chỉ cam kết type còn tính tiền được kiểm tra bằng test logic riêng. Nhưng nếu consumer dựa vào amount chính xác của đơn đã tạo, contract nên có expectation chặt hơn cho scenario đã biết.

Mức độ ràng buộc cần được xác định từ **nhu cầu consumer thực sự**, không phải số lượng matcher có sẵn trong DSL.

## 14. Những quan hệ matcher đơn giản không tự biểu diễn được

Một JSON contract đôi khi có ràng buộc liên trường:

```json
{
  "requestedQuantity": 2,
  "reservedQuantity": 2,
  "items": [
    { "quantity": 1, "unitPriceMinor": 50000 },
    { "quantity": 1, "unitPriceMinor": 75000 }
  ],
  "totalMinor": 125000
}
```

Ta có thể kiểm tra từng field là integer, mảng có phần tử và đơn vị tiền tệ đúng. Nhưng các điều kiện sau cần suy nghĩ riêng:

- `reservedQuantity` bằng `requestedQuantity`.
- `totalMinor` bằng tổng `quantity * unitPriceMinor` của từng item.
- `orderId` của response tương ứng với request hoặc provider state.
- `expiresAt` lớn hơn `createdAt` đúng 15 phút.
- `status` thay đổi hợp lệ theo state machine của order.

Không nên khẳng định type/regex matcher có thể kiểm chứng tất cả điều kiện này. Có thể:

1. Dùng **exact examples** cho scenario có fixture cố định nếu điều kiện cần kiểm tra được mô tả chính xác.
2. Dùng **unit/integration tests** cho tính toán và invariant của service.
3. Dùng **consumer orchestration tests** khi quan hệ trải qua nhiều API.
4. Dùng **provider state** để setup dữ liệu tái lập.
5. Dùng khả năng matcher/generator nâng cao của công cụ nếu thật sự cần và được version hỗ trợ.

Contract tests và business tests bổ sung cho nhau. Một Pact interaction không nên biến thành bài kiểm tra toàn bộ thuật toán tính tiền, nhưng cũng không được nới mọi trường chỉ để tránh fail khi thuật toán sai.

## 15. Provider state ảnh hưởng trực tiếp đến JSON matcher

Trong Pact provider verification, interaction có thể khai báo:

```java
.given("order O-700 is paid")
```

Provider-side test chuẩn bị fixture sao cho:

- Đơn `O-700` tồn tại.
- Trạng thái là `PAID`.
- Tổng tiền và currency nhất quán theo scenario.
- Các field cần có như `createdAt` được điền hợp lệ.
- Các dependency bên ngoài được cô lập nếu không thuộc contract boundary.

Ví dụ state handler minh họa (Pact JVM với Spring/JUnit, wiring tùy phiên bản):

```java
@State("order O-700 is paid")
void paidOrderExists() {
    fixture.removeOrder("O-700");
    fixture.insertOrder(
        "O-700",
        OrderStatus.PAID,
        125000L,
        "VND",
        Instant.parse("2026-12-12T10:15:30Z")
    );
}
```

Nếu matcher `status` exact `PAID` mà fixture tạo `CREATED`, verification fail do sai state setup, không nhất thiết do implementation phá contract. Nếu timestamp là dynamic và matcher kiểm tra ISO date-time, test cần đảm bảo serialization có offset đúng; nếu cần exact timestamp, nên inject `Clock` cố định thay vì gọi `Instant.now()` trực tiếp.

Không để provider state của một interaction phụ thuộc test khác đã chạy; không dùng cùng row mutable giữa test song song nếu không cô lập database/schema. Matcher càng chính xác thì fixture càng phải phản ánh đúng scenario.

## 16. Các trường hợp lỗi HTTP cũng cần body matcher

Contract không chỉ dành cho response 2xx. Consumer có thể phân nhánh theo error code và message:

```json
{
  "code": "ORDER_NOT_FOUND",
  "message": "Order was not found",
  "traceId": "a35e8f"
}
```

Với HTTP 404, consumer có thể cần:

- `code` phải chính xác là `ORDER_NOT_FOUND` để phân biệt với lỗi permission.
- `message` là string dùng để hiển thị hoặc ghi log, không nhất thiết exact nếu nội dung không phải API guarantee.
- `traceId` có đúng format để hỗ trợ truy vết, nhưng không cần khớp một giá trị cố định.

Ví dụ Pact body:

```java
PactDslJsonBody errorBody = new PactDslJsonBody()
    .stringValue("code", "ORDER_NOT_FOUND")
    .stringType("message", "Order was not found")
    .stringMatcher("traceId", "^[0-9a-f]{6,32}$", "a35e8f");
```

Một contract error tốt mô tả cả HTTP status phù hợp và các field consumer cần. Không thay `code` exact bằng string type chỉ vì test provider đang trả một mã lỗi mới; đó có thể là breaking change làm consumer xử lý nhầm.

### Kiểm thử request không hợp lệ

Với POST request bị thiếu field `customerId`, hợp đồng có thể mô tả HTTP 400 với mã lỗi `VALIDATION_ERROR` và cấu trúc `details`. Nhưng cần phân biệt:

- **Contract interaction**: consumer thực sự phải xử lý dạng lỗi này.
- **Provider validation tests**: provider phải từ chối mọi biến thể sai schema/giới hạn (rất nhiều trường hợp).

Không cần tạo một Pact cho mọi tổ hợp dữ liệu sai nếu consumer không phụ thuộc vào từng biến thể. Dùng test validation chuyên biệt cho provider và Pact cho giao ước mà consumer có sử dụng.

## 17. Những thay đổi JSON nào có thể là breaking change?

Hãy so sánh contract cũ với body provider mới:

| Thay đổi của provider | Tác động tiềm tàng | Matcher cần xem lại |
|---|---|---|
| `quantity: 2` thành `quantity: "2"` | Consumer Java đang đọc số có thể deserialize sai | Integer type |
| `status: "PAID"` thành `status: "SETTLED"` | Consumer phân nhánh theo trạng thái khác | Exact hoặc enum policy |
| Bỏ `total.currency` | Consumer không biết đơn vị tiền | Field presence / required |
| `items` chuyển từ array sang object | Consumer không thể duyệt danh sách | Array/element shape |
| `items` trở thành mảng rỗng | Vi phạm nếu đơn luôn phải có ít nhất một item | Min occurrence |
| Bổ sung field `promotionName` | Có thể tương thích nếu consumer bỏ qua field lạ | Extra-field policy |
| Timestamp mất timezone | Consumer parse sai hoặc diễn giải khác | Datetime format matcher |
| `amountMinor` thay bằng floating decimal | Có thể sai precision hoặc serialization | Type và money contract |
| Trả `null` thay cho giá trị bắt buộc | Consumer có thể NPE hoặc lỗi parse | Null vs required |
| Đổi field `orderId` thành `id` | Client không tìm được field cũ | Presence/exact name |

Không có kết luận cố định rằng “thêm field luôn an toàn” hoặc “đổi giá trị ví dụ luôn phá hợp đồng”. Kết luận phụ thuộc consumer có thật sự dùng field, matching rules, ngữ nghĩa nghiệp vụ và cách deserializer được cấu hình. Ví dụ, thêm enum value mới có thể làm consumer dùng Java enum đóng thất bại dù `status` vẫn là string.

### Chọn matcher theo chiến lược evolution

Nếu `status` là enum đóng, contract thường cần explicit values cho từng interaction quan trọng. Nếu API công bố enum mở, consumer cần fallback unknown và test xử lý fallback riêng; Pact string-type matcher chỉ chứng minh body value là string chứ không chứng minh consumer biết xử lý enum tương lai.

Nếu provider trả thêm field response không được consumer dùng, không nên buộc consumer cập nhật test trừ khi contract định nghĩa object phải chính xác mọi key. Với request body, provider có thể có chính sách từ chối extra field; cần test theo giao ước cụ thể.

## 18. So sánh Pact, Spring Cloud Contract và schema validation

| Khía cạnh | Pact HTTP body matching | Spring Cloud Contract `bodyMatchers` | JSON Schema/validation |
|---|---|---|---|
| Mục tiêu chính | Giao ước mà consumer kỳ vọng ở một provider | Hợp đồng sinh provider tests và stubs | Mô tả/kiểm tra hình dạng dữ liệu |
| Nguồn cấu hình | Consumer Pact DSL và Pact file | Groovy/YAML contract DSL | JSON Schema/OpenAPI schema |
| Ví dụ response | Mock server trả giá trị mẫu | Stub artifacts chứa response mẫu | Schema không nhất thiết chứa example runtime |
| Matcher | Exact/type/regex/array/date... theo spec/DSL | `byEquality`, `byType`, `byRegex`, JSONPath... | `type`, `required`, `enum`, `pattern`, `minItems`... |
| Kiểm tra provider thật | Pact provider verification | Generated provider tests | Cần gắn validator vào test/runtime |
| Kiểm tra logic liên trường | Không tự bảo đảm mọi invariant | Không tự bảo đảm mọi invariant | Một số ràng buộc cấu trúc, không thay thế logic |
| Version của hợp đồng | Consumer/provider versions qua Pact Broker | Artifact/version qua build/repository | Cần tổ chức versioning riêng |

Chọn công cụ theo workflow đã thống nhất. Không mang `jsonPath(..., byType())` của SCC vào Pact DSL và mong cùng cú pháp; cũng không coi Pact `stringType` là JSON Schema `type: string` ở mọi ngữ cảnh.

Pact thường ưu tiên hợp đồng theo nhu cầu consumer, trong khi SCC thường tổ chức contract nguồn và sinh provider test/stub trong build. Cả hai đều cần consumer tests và provider tests thực thi trên code thật để tạo bằng chứng đáng tin.

## 19. Đọc lỗi body matcher khi provider verification FAIL

Khi một test FAIL, đừng lập tức nới matcher cho qua. Hãy phân loại:

| Thông báo/triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Expected string, got number | Provider đổi JSON type | So actual body và API contract; kiểm tra serializer |
| Regex không match | Giá trị sai định dạng, thiếu offset hoặc regex quá chặt | So raw value, pattern, escaping, version DSL |
| Missing key | Provider bỏ field, rename field hoặc state khác | So provider response và fixture |
| Expected array, got object | Provider đổi cấu trúc | Kiểm tra endpoint/serialization |
| Array size mismatch | Test thiếu dữ liệu hoặc provider trả thiếu item | Kiểm tra state, min occurrence, pagination |
| Exact value mismatch | Provider behavior đổi hoặc fixture không đúng | Kiểm tra state handler và logic branch |
| Null mismatch | Field null trong khi contract required | Kiểm tra mapping, dữ liệu và optional semantics |
| Test PASS dù amount sai | Matcher quá rộng | Xem lại nhu cầu consumer và invariant |
| Test PASS nhưng consumer lỗi parse | Matcher không bảo vệ deserializer, response khác example | Chạy consumer test với field mới/unknown value |

Ví dụ:

```text
JSON path: $.total.amountMinor
Expected: integer
Actual:   "125000"
Reason:   JSON string is not an integer value
```

Nếu lỗi thực sự là đổi kiểu từ number sang string, sửa provider hoặc thỏa thuận thay đổi contract. Không đổi `byType` sang `stringType` chỉ để làm test xanh nếu consumer vẫn parse số.

### Phân biệt lỗi fixture và lỗi contract

Một interaction “order is paid” cần provider state đặt `PAID`. Nếu test nhận `CREATED`, có thể provider implementation vẫn đúng với dữ liệu nhận nhưng state setup sai. Hãy xác minh:

1. Provider state handler có được gọi không?
2. Fixture có tạo đúng record/status/ID không?
3. Transaction có commit để request test nhìn thấy không?
4. Test có gọi đúng endpoint và provider target không?
5. Sau khi setup đúng, actual JSON vẫn vi phạm rule nào?

Chỉ khi xác định rõ mới sửa implementation, contract hoặc fixture. Việc nới matcher quá sớm làm giảm khả năng phát hiện breaking change.

## 20. Body matcher và quy trình CI/CD

Trong consumer-driven contract testing với Pact:

```mermaid
flowchart TD
    A[Consumer test thiết kế JSON body matcher]
    B[Mock server trả example response]
    C[Consumer client test PASS]
    D[Publish Pact với consumer version]
    E[Provider verification đọc Pact]
    F[Provider state thiết lập fixture]
    G[So actual JSON với matching rules]
    H[Publish verification result với provider version]
    I[can-i-deploy đánh giá evidence]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

Một vài điều kiện kiểm soát:

- Dùng consumer và provider **application versions bất biến** khi publish.
- Chắc chắn contract tests thực sự tạo tương tác, không chỉ chạy zero tests.
- Không publish một Pact cũ từ build cache rồi gắn nhầm version mới.
- Generated provider tests hoặc Pact verification phải chạy với đúng provider implementation và fixture.
- Fail khi thiếu Pact quan trọng hoặc thiếu verification result theo chính sách release.
- Theo dõi lifecycle deployed/released để Broker chọn hợp đồng của những phiên bản đang được sử dụng.
- Không coi `can-i-deploy` PASS là bảo đảm về performance, resilience hoặc logic nghiệp vụ không được contract mô tả.

Với SCC, luồng là contract DSL → generated provider tests + stub mappings → provider verification → publish stub artifact → consumer test với stub. Matcher DSL là nguồn cho test/stub; không sửa thủ công generated stub để “chữa” một lỗi mà không cập nhật contract.

### Không để sample body chứa dữ liệu nhạy cảm

JSON examples nên dùng ID giả, tiền/địa chỉ thử nghiệm và timestamp cố định. Không đưa token thật, thẻ thanh toán, PII hoặc secret vào Pact file, stub artifact hoặc CI logs. Nếu contract cần header authentication, kiểm tra tên/scheme/cấu trúc theo nguyên tắc test data an toàn và dùng secret store cho môi trường thực.

## 21. Bài tập tư duy: chọn matcher đúng

Xét response:

```json
{
  "id": "R-193",
  "decision": "APPROVED",
  "authorizedAmountMinor": 125000,
  "currency": "VND",
  "authorizedAt": "2026-12-12T10:15:30Z",
  "warnings": []
}
```

Consumer chỉ hoàn tất checkout nếu `decision=APPROVED`, amount và currency đúng với yêu cầu. Nó hiển thị `authorizedAt` và không cần diễn giải chi tiết `id` ngoài việc lưu lại.

| Field | Lựa chọn gợi ý | Lý do |
|---|---|---|
| `id` | String + regex theo định dạng tham chiếu | Giá trị khác giữa các lần authorize |
| `decision` | Exact `APPROVED` | Tác động trực tiếp đến nhánh nghiệp vụ |
| `authorizedAmountMinor` | Exact `125000` trong scenario với fixture xác định | Consumer không được chấp nhận amount sai |
| `currency` | Exact `VND` | Đổi currency làm thay đổi giao dịch |
| `authorizedAt` | Date-time format | Consumer không cần giây chính xác |
| `warnings` | Array, có thể rỗng | Dùng rule tương ứng; đừng đặt min=1 nếu [] hợp lệ |

Hãy tự đánh giá ba provider responses:

1. `"decision": "DECLINED"`, mọi field khác đúng: **phải fail** ở interaction approved vì nhánh nghiệp vụ khác.
2. `"authorizedAt": "2026-12-12T10:15:31Z"`: **có thể pass** nếu rule chỉ yêu cầu timestamp hợp lệ và thời điểm không phải exact.
3. `"authorizedAmountMinor": "125000"`: **phải fail** nếu contract yêu cầu JSON number/amount exact.

Nếu hiện tại contract của bạn cho cả ba response PASS, matcher có thể đang quá lỏng. Nếu cả ba đều FAIL, có thể timestamp bị khóa exact không cần thiết. Mức ràng buộc đúng được quyết định bởi nhu cầu consumer trong interaction này.

## 22. Checklist thiết kế body matcher cho HTTP contract

- [ ] Phân biệt request JSON và response JSON; biết phía nào tạo và phía nào tiêu thụ dữ liệu.
- [ ] Ví dụ JSON có ý nghĩa nghiệp vụ, không chứa dữ liệu production nhạy cảm.
- [ ] Chỉ dùng exact equality cho giá trị consumer thực sự cần đúng.
- [ ] Type matcher giữ đúng kiểu JSON, không thay number bằng string.
- [ ] Regex/format matcher có ví dụ pass/fail và không rộng hơn giao ước.
- [ ] JSONPath trỏ đúng field, đúng mức lồng và đúng ý nghĩa wildcard.
- [ ] Array có quy tắc min/max/shape và ordering nếu consumer phụ thuộc.
- [ ] Field required, optional, missing, null và empty string được phân biệt.
- [ ] Nested object và extra-field policy được hiểu theo tool/spec version.
- [ ] Currency, amount và quy tắc số học không bị che bởi type matcher.
- [ ] Enum mới/unknown value có chính sách tương thích và consumer fallback test khi cần.
- [ ] ID/timestamp động dùng matcher phù hợp, đồng thời fixture/Clock bảo đảm tính tái lập.
- [ ] Quan hệ liên trường hoặc business invariant có test bổ sung nếu matcher không thể diễn đạt.
- [ ] Error response 4xx/5xx được mô tả nếu consumer dựa vào code/body.
- [ ] Pact consumer tests gọi client thật; provider verification chạy implementation thật.
- [ ] SCC generated tests và stub mappings xuất phát từ cùng contract revision.
- [ ] CI publish đúng Pact/verification versions; không coi zero tests là thành công.
- [ ] Khi verification FAIL, tìm đúng nguyên nhân trước khi sửa hoặc nới matcher.

**Ghi nhớ:** body matcher là cách viết rõ **JSON nào được xem là đúng hợp đồng**, không phải công cụ làm mọi JSON khác example đều PASS. Hãy dùng exact cho giá trị mang ý nghĩa, type/regex/format cho dữ liệu động, array rules cho số lượng và cấu trúc, cùng JSONPath để chỉ rõ trường cần kiểm tra. Kết hợp những quy tắc này với provider state, consumer tests, provider verification và các test nghiệp vụ thích hợp để phát hiện thay đổi phá vỡ tích hợp trong Java/Spring mà không khiến contract test trở nên dễ vỡ hoặc quá dễ dãi.
