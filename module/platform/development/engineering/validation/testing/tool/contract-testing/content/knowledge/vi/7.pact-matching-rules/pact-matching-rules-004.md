# So khớp object lồng nhau và thuộc tính không được kỳ vọng

Một thay đổi API tưởng như vô hại là provider bổ sung trường `customer.profile.avatarUrl` vào JSON trả về. Một thay đổi khác là provider bỏ mất `pricing.total.currency`. Nếu bài kiểm thử hợp đồng yêu cầu response phải **khớp tuyệt đối từng thuộc tính**, trường `avatarUrl` có thể làm test thất bại không cần thiết. Nếu bài kiểm thử chỉ kiểm tra “response là object”, việc thiếu `currency` có thể lọt qua dù consumer không thể tính giá chính xác.

Đó là lý do cần hiểu **matching rule của Pact theo từng cấp trong cây JSON** và phân biệt **thuộc tính consumer yêu cầu** với **thuộc tính bổ sung mà consumer không yêu cầu**.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài học thuộc chương **Quy tắc khớp Pact**, tập trung vào Pact JVM trong Java/Spring; liên hệ Pact Broker, provider verification và cách contract testing hỗ trợ nâng cấp API trong CI/CD. Nội dung đi từ ví dụ JSON đến matcher, consumer test gọi client thật, kiểm tra provider, xử lý giới hạn của matching và bài tập thực hành. Bài chỉ nói về **hợp đồng cho một interaction**, không cố biến pact thành bản sao toàn bộ API schema.

## 1. Mục tiêu: chặt với điều cần, linh hoạt với điều không cần

Giả sử `checkout-service` gọi `pricing-service` để lấy báo giá:

```http
POST /v1/quotes
Content-Type: application/json
Accept: application/json

{
  "customerId": "CUS-42",
  "sku": "SKU-42",
  "quantity": 2
}
```

Provider trả:

```json
{
  "quoteId": "Q-202",
  "customer": {
    "id": "CUS-42",
    "profile": {
      "displayName": "Minh",
      "avatarUrl": "/images/minh.png"
    }
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    },
    "discounts": [],
    "calculatedBy": "pricing-engine-v3"
  },
  "traceId": "req-789"
}
```

Mã checkout chỉ đọc:

- `quoteId` để liên kết báo giá với bước thanh toán;
- `customer.id` để kiểm tra báo giá thuộc đúng khách;
- `pricing.total.amount` để hiển thị và tính toán;
- `pricing.total.currency` để xác định đơn vị tiền.

Nó **không đọc** `customer.profile`, `pricing.discounts`, `pricing.calculatedBy` hay `traceId`.

Hợp đồng response có thể chỉ yêu cầu phần sau:

```json
{
  "quoteId": "Q-202",
  "customer": {
    "id": "CUS-42"
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    }
  }
}
```

Đây là **một ví dụ expected body**, chưa nói hết matching rules. Khi so khớp response JSON thông thường của Pact, những thuộc tính bổ sung không được consumer khai báo **thường được chấp nhận**. Nhưng các thuộc tính đã khai báo vẫn phải hiện diện và đáp ứng quy tắc kiểu, định dạng hoặc giá trị.

Nguyên tắc:

> Hợp đồng response bảo vệ **phần giao diện consumer phụ thuộc**, không buộc provider ngừng phát triển các phần không ảnh hưởng consumer.

Điều này khác với việc nới lỏng mọi thứ: nếu checkout cần `currency="VND"`, chỉ kiểm tra `currency` là một chuỗi có thể chưa đủ.

## 2. Một object JSON là cây đường dẫn, không phải một chuỗi phẳng

JSON object có thể chứa object, array hoặc giá trị nguyên thủy. Trong ví dụ trên, các đường dẫn quan trọng có dạng:

```text
$
├── quoteId                         string
├── customer                        object
│   ├── id                          string
│   └── profile                     object (consumer không dùng)
├── pricing                         object
│   ├── total                       object
│   │   ├── amount                  number
│   │   └── currency                string
│   ├── discounts                   array (consumer không dùng)
│   └── calculatedBy                string (consumer không dùng)
└── traceId                         string (consumer không dùng)
```

Khi đọc matcher, hãy đặt câu hỏi theo **đường dẫn JSON**:

| Đường dẫn | Consumer sử dụng? | Ràng buộc gợi ý |
|---|---|---|
| `$.quoteId` | Có | ID đúng quy ước/format |
| `$.customer` | Có | Phải có object |
| `$.customer.id` | Có | Giá trị hoặc định dạng consumer cần |
| `$.customer.profile` | Không | Không nên đưa vào pact chỉ để sao chép response |
| `$.pricing.total` | Có | Phải có object |
| `$.pricing.total.amount` | Có | JSON number; quy tắc tiền tệ nếu cần |
| `$.pricing.total.currency` | Có | `"VND"` theo interaction này |
| `$.pricing.discounts` | Không | Bỏ qua nếu consumer không đọc |
| `$.traceId` | Không | Bỏ qua nếu consumer không đọc |

**Không có quy tắc “đã kiểm tra object cha thì tự động kiểm tra mọi con”.** Nếu chỉ khẳng định `pricing` là object, test chưa chứng minh `total.amount` tồn tại. Tương tự, matcher ở `$.pricing.total.amount` không tự xác nhận các bất biến khác như `amount >= 0` nếu chưa khai báo hoặc kiểm tra riêng.

### 2.1. Đường dẫn mô tả vị trí, matcher mô tả điều kiện

Hai phần thường phối hợp:

1. **Expected body:** cho biết cấu trúc ví dụ và các trường cần có.
2. **Matching rules:** cho phép một đường dẫn nhận những giá trị khác ví dụ, chẳng hạn UUID, số, chuỗi hoặc regex.

Ví dụ `quoteId` có thể là `Q-202` trong mock nhưng `Q-937` ở provider thật. Nếu hợp đồng chỉ khóa đúng `Q-202`, provider tạo báo giá mới sẽ thất bại vô lý; nếu consumer chỉ yêu cầu định dạng `Q-<số>`, một regex tương ứng phù hợp hơn.

Trong Pact JVM, DSL có thể hỗ trợ `stringType`, `stringMatcher`, `numberType`/`decimalType` và các API cho object/array. Cách lưu quy tắc trong pact file cũng tùy Pact specification đang dùng. **Đừng nhầm giá trị ví dụ với quy tắc mà provider verification áp dụng.**

## 3. Quy tắc căn bản: request và response không đối xứng

Một trong những điểm dễ nhầm nhất khi học Pact là điều gì xảy ra với **thuộc tính ngoài expected body**.

### 3.1. Đối với response JSON

Giả sử expected response:

```json
{
  "customer": {
    "id": "CUS-42"
  }
}
```

Provider trả:

```json
{
  "customer": {
    "id": "CUS-42",
    "vipLevel": "GOLD"
  },
  "serverVersion": "3.1"
}
```

Trong matching response JSON thông thường của Pact, response có thể được chấp nhận bởi vì:

- `customer.id` vẫn có mặt và thỏa ràng buộc;
- `customer.vipLevel` là trường **bổ sung trong object lồng nhau**;
- `serverVersion` là trường **bổ sung ở object gốc**;
- consumer không yêu cầu hai trường bổ sung ấy.

Đây là một cơ chế giúp provider thêm trường mà không buộc mọi consumer phát hành pact mới.

### 3.2. Đối với request JSON

Cùng một expected body nếu được dùng ở **request** thì ý nghĩa khác. Consumer nói: “Đây là dữ liệu tôi sẽ gửi cho provider”. Trong cơ chế so khớp request JSON thông thường, Pact kiểm tra chặt các trường trong request, và **thuộc tính không mong đợi có thể khiến request không khớp**.

Ví dụ consumer test kỳ vọng:

```json
{"customerId":"CUS-42"}
```

nhưng mã HTTP client thực sự gửi:

```json
{"customerId":"CUS-42","legacyMode":true}
```

Request có thể bị coi là khác interaction đã khai báo. Nếu `legacyMode` thực sự được consumer gửi, nhóm phải xác định nó có thuộc giao tiếp hợp đồng không, thay vì xóa nó khỏi expected request cho đẹp.

**Lưu ý:** chi tiết so khớp phụ thuộc phiên bản Pact specification, nội dung body, matcher và loại transport. Phần này mô tả mặc định quan trọng của **HTTP JSON request/response matching**; không áp dụng máy móc cho mọi matcher hoặc content type.

### 3.3. Bảng so sánh

| Tình huống | Response JSON của provider | Request JSON của consumer |
|---|---|---|
| Thêm field ở object gốc | Thường vẫn khớp nếu không ràng buộc field đó | Có thể không khớp với expected request |
| Thêm field trong object lồng nhau | Thường vẫn khớp | Có thể không khớp |
| Thiếu field đã khai báo | Không khớp | Không khớp |
| Field đã khai báo đổi kiểu | Không khớp nếu rule yêu cầu kiểu cũ | Không khớp nếu rule yêu cầu kiểu cũ |
| Field không khai báo vắng mặt | Không thành vấn đề | Tùy expected request và rule |
| Field extra làm thay đổi logic ứng dụng | Pact không tự biết | Pact không tự biết; cần kiểm tra hành vi |

**Quy tắc về extra keys không thay thế quy tắc nghiệp vụ.** Nếu một response chứa thêm `secretToken`, Pact response matching có thể vẫn qua, nhưng việc tiết lộ dữ liệu nhạy cảm có thể là lỗi nghiêm trọng cần test bảo mật/provider riêng.

## 4. Bốn câu hỏi ở mỗi cấp object

Khi thiết kế response contract lồng nhau, nên hỏi lần lượt:

1. **Object cha có bắt buộc xuất hiện không?** Ví dụ `pricing` có thể thiếu không?
2. **Object cha có được là `null` không?** `{"pricing":null}` có hợp lệ không?
3. **Thuộc tính con nào bắt buộc?** Ví dụ `total.currency` có cần thiết không?
4. **Các thuộc tính con không khai báo có được bỏ qua không?** Nếu có, đừng vô tình biến chúng thành ràng buộc.

Bảng ví dụ cho expected response có `pricing.total.currency = "VND"`:

| Provider trả | Kết quả dự kiến | Lý do |
|---|---|---|
| `{"pricing":{"total":{"currency":"VND"}}}` | Khớp phần đã khai báo | Có đúng đường dẫn và giá trị |
| `{"pricing":{"total":{"currency":"VND","scale":2}}}` | Thường khớp | `scale` là field bổ sung trong `total` |
| `{"pricing":{"total":{"currency":"USD"}}}` | Không khớp nếu kỳ vọng exact `VND` | Giá trị phụ thuộc nghiệp vụ thay đổi |
| `{"pricing":{"total":{}}}` | Không khớp | Thiếu `currency` |
| `{"pricing":{}}` | Không khớp | Thiếu `total` |
| `{"pricing":null}` | Không khớp | Object cha thành null |
| `{}` | Không khớp | Thiếu toàn bộ `pricing` |
| `{"pricing":{"total":{"currency":null}}}` | Không khớp | `null` không phải string `"VND"` |
| `{"pricing":{"total":{"currency":"VND"}},"debug":true}` | Thường khớp | `debug` là field bổ sung ở root |

Bảng giả định body expected chỉ yêu cầu `pricing.total.currency` như mô tả, không có matching rule đặc biệt làm thay đổi ngữ nghĩa. Nếu hợp đồng còn yêu cầu `amount`, provider cũng phải thỏa điều kiện cho `amount`.

## 5. Định nghĩa object lồng nhau bằng Pact JVM DSL

Pact JVM cung cấp DSL để mô tả JSON body như một cây. Đoạn dưới đây minh họa các API `PactDslJsonBody` thông dụng; khi áp dụng vào dự án phải dùng dependency và cú pháp tương ứng với phiên bản Pact JVM đang ghim.

```java
PactDslJsonBody expectedBody = new PactDslJsonBody()
    .stringMatcher(
        "quoteId",
        "^Q-[0-9]+$",
        "Q-202"
    )
    .object("customer")
        .stringValue("id", "CUS-42")
    .closeObject()
    .object("pricing")
        .object("total")
            .decimalType("amount", 125000.50)
            .stringValue("currency", "VND")
        .closeObject()
    .closeObject();
```

Cấu trúc này dự kiến mô tả:

```json
{
  "quoteId": "Q-202",
  "customer": {
    "id": "CUS-42"
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    }
  }
}
```

Giải thích:

- `.object("customer")` đi vào một object lồng nhau; `.closeObject()` trở lại object cha.
- `customer.id` được khóa với giá trị `CUS-42` bởi `stringValue`.
- `pricing.total.amount` được mô tả bằng decimal matcher: provider có thể trả giá trị decimal khác nhưng vẫn thỏa **kiểu phù hợp**. Nếu consumer cần đúng `125000.50` trong kịch bản này, phải dùng ràng buộc giá trị chính xác.
- `pricing.total.currency` được khóa `"VND"`, vì giá tiền không thể diễn giải đúng nếu đơn vị thay đổi ngoài kỳ vọng.
- `customer.profile`, `pricing.discounts` và `traceId` **không được đưa vào expected response** vì consumer không dùng.

Điều quan trọng là **không khai báo một trường trong expected response không có nghĩa yêu cầu provider không được gửi trường đó**.

### 5.1. Không quá lỏng khi chọn matcher cho object con

Nếu thay toàn bộ `pricing.total` bằng một matcher chỉ yêu cầu kiểu object (nếu DSL/phiên bản hỗ trợ), hợp đồng có thể không còn bảo vệ `amount` và `currency`. Nếu consumer phụ thuộc vào cả hai, matcher chỉ ở cha là chưa đủ.

Tương tự, matcher `stringType("currency", "VND")` có thể cho phép `"USD"` vì vẫn là chuỗi. Nếu chỉ phục vụ thị trường VN, quy tắc đúng phải phản ánh phạm vi tiền tệ được consumer hỗ trợ.

### 5.2. Trường cha là object nhưng field con có thể thay đổi

Giả sử `customer.id` là định danh bất kỳ và consumer chỉ yêu cầu nó là chuỗi không rỗng. Nhóm có thể dùng matcher regex hoặc matcher format thay vì exact `CUS-42`. Nhưng **điều kiện không rỗng** cũng cần được thể hiện nếu đó là yêu cầu: matcher chỉ kiểm tra JSON string không nhất thiết cấm `""`.

Một ví dụ regex định danh có ý nghĩa:

```java
.stringMatcher("id", "^CUS-[0-9]+$", "CUS-42")
```

Đừng dùng regex quá rộng như `.*` nếu mục tiêu là phát hiện ID rỗng hoặc sai cấu trúc.

## 6. Consumer Pact test phải gọi HTTP client production

Một pact chỉ mô tả JSON expected không đủ. Consumer test phải đi qua chính bộ deserialize và adapter đang dùng khi chạy thật.

### 6.1. DTO cho các trường consumer thực sự đọc

Với Jackson và Java record:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
record QuoteResponse(
    String quoteId,
    CustomerView customer,
    PricingView pricing
) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record CustomerView(String id) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record PricingView(MoneyView total) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record MoneyView(
    BigDecimal amount,
    String currency
) {}
```

Annotation `@JsonIgnoreProperties(ignoreUnknown = true)` được đặt ở **từng DTO lồng nhau** mà consumer cần linh hoạt trước field bổ sung.

Ví dụ nếu provider thêm `pricing.calculatedBy`, Jackson cần biết có thể bỏ qua thuộc tính không được khai báo trong `PricingView`. Nếu chỉ đặt `ignoreUnknown` trên `QuoteResponse` nhưng không trên object con, hành vi còn phụ thuộc cấu hình `ObjectMapper`, và một nested DTO có thể từ chối field lạ.

Đừng dùng `ignoreUnknown = true` một cách vô điều kiện nếu ứng dụng có lý do chính đáng để từ chối dữ liệu ngoài schema. Nhưng với mô hình consumer-driven HTTP response, **bỏ qua field không sử dụng** thường giúp tránh phụ thuộc vào sự mở rộng không phá vỡ của provider.

### 6.2. HTTP adapter production

```java
record CreateQuoteRequest(
    String customerId,
    String sku,
    int quantity
) {}

final class QuotesClient {
    private final RestClient client;

    QuotesClient(String baseUrl) {
        this.client = RestClient.create(baseUrl);
    }

    QuoteResponse create(CreateQuoteRequest request) {
        return client.post()
            .uri("/v1/quotes")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

`RestClient` yêu cầu Spring Framework 6.1+ (thường gặp với Spring Boot 3.2+). Đoạn code bỏ qua imports và xử lý lỗi để tập trung vào contract. Ứng dụng thực tế nên dùng bean và cấu hình serializer/interceptor production, chỉ thay địa chỉ provider khi chạy với Pact mock server.

### 6.3. Pact interaction và test đầy đủ

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class QuotesClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact createQuote(PactDslWithProvider pact) {
        PactDslJsonBody responseBody = new PactDslJsonBody()
            .stringMatcher("quoteId", "^Q-[0-9]+$", "Q-202")
            .object("customer")
                .stringValue("id", "CUS-42")
            .closeObject()
            .object("pricing")
                .object("total")
                    .decimalType("amount", 125000.50)
                    .stringValue("currency", "VND")
                .closeObject()
            .closeObject();

        return pact
            .given("SKU-42 is quotable for CUS-42")
            .uponReceiving("checkout creates a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("customerId", "CUS-42")
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(responseBody)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createQuote")
    void parsesOnlyTheFieldsCheckoutNeeds(MockServer server) {
        QuotesClient client = new QuotesClient(server.getUrl());

        QuoteResponse response = client.create(
            new CreateQuoteRequest("CUS-42", "SKU-42", 2)
        );

        assertEquals("Q-202", response.quoteId());
        assertEquals("CUS-42", response.customer().id());
        assertEquals(
            0,
            new BigDecimal("125000.50")
                .compareTo(response.pricing().total().amount())
        );
        assertEquals("VND", response.pricing().total().currency());
    }
}
```

Giá trị `quantity` trong **request** ở đây dùng type matcher và giá trị ví dụ `2`. Nếu client bắt buộc phải gửi đúng số lượng 2 trong interaction này, nên đổi thành matcher giá trị chính xác thích hợp. Đây là điểm khác với chủ đề response extra fields: **cả request matching và response matching đều phải phản ánh điều consumer thật sự làm và cần**.

Test trên có thể xác minh consumer parse được response mẫu có các trường cần thiết. Nhưng vì mock response đang **không có** `customer.profile` hoặc `pricing.calculatedBy`, test này **chưa chứng minh thực nghiệm** client có thể xử lý response chứa các field bổ sung. Phần tiếp theo chỉ ra cách bảo vệ hành vi đó.

## 7. Test consumer chịu được field bổ sung ở nhiều cấp

Sự cho phép extra fields ở **Pact response matching** và khả năng **Jackson client bỏ qua unknown fields** là **hai câu hỏi khác nhau**.

- Pact có thể xác nhận provider trả các trường đã ràng buộc và chấp nhận trường bổ sung.
- Consumer Java có thể vẫn ném lỗi deserialize khi gặp trường bổ sung nếu cấu hình Jackson từ chối unknown properties.
- Vì Pact mock server thường trả **response ví dụ do consumer khai báo**, test consumer không tự được thử mọi trường provider có thể bổ sung.

### 7.1. Unit test cho decoder với unknown fields

Có thể tạo một test riêng cho deserialization thực tế của DTO:

```java
@Test
void ignoresFieldsNotUsedByCheckout() throws Exception {
    String json = """
        {
          "quoteId": "Q-202",
          "customer": {
            "id": "CUS-42",
            "profile": {
              "displayName": "Minh",
              "avatarUrl": "/images/minh.png"
            }
          },
          "pricing": {
            "total": {
              "amount": 125000.50,
              "currency": "VND",
              "internalScale": 2
            },
            "calculatedBy": "pricing-engine-v3"
          },
          "traceId": "req-789"
        }
        """;

    ObjectMapper mapper = new ObjectMapper();
    QuoteResponse result =
        mapper.readValue(json, QuoteResponse.class);

    assertEquals("CUS-42", result.customer().id());
    assertEquals("VND", result.pricing().total().currency());
}
```

Test này cho thấy unknown fields ở **gốc** (`traceId`), ở **customer** (`profile`), ở **pricing** (`calculatedBy`) và ở **total** (`internalScale`) không làm deserialization thất bại nếu annotation cấu hình đúng.

Trong dự án Spring Boot, nên ưu tiên `ObjectMapper` đang được ứng dụng sử dụng nếu có cấu hình Jackson quan trọng; khởi tạo một `new ObjectMapper()` trong ví dụ trên chỉ để trình bày cơ chế annotation.

### 7.2. Test adapter với stub trả thêm field

Nếu hệ thống cần chắc chắn client HTTP xử lý field bổ sung, có thể tạo **một bài HTTP adapter integration test** với WireMock/MockWebServer hoặc công cụ stub thích hợp, cho nó trả JSON có field lạ rồi gọi `QuotesClient` production. Test này bổ sung cho Pact consumer test; không cần ép pact response phải liệt kê những field consumer không dùng.

Một cách tiếp cận khác là thiết kế một Pact interaction khác có thêm field để test consumer chịu được sự mở rộng. Tuy nhiên, việc thêm field đó vào **pact expectation** sẽ biến nó thành ràng buộc của provider khi verification, đi ngược mục tiêu “không phụ thuộc field lạ”. Vì vậy khi mục đích chỉ là kiểm tra khả năng bỏ qua unknown fields, **unit/integration test riêng** thường phù hợp hơn.

## 8. Object không được khai báo và trường bị thiếu là hai chuyện khác

Xét expected response:

```json
{
  "customer": {
    "id": "CUS-42"
  }
}
```

So sánh hai provider response:

**Response A – bổ sung thuộc tính:**

```json
{
  "customer": {
    "id": "CUS-42",
    "tier": "GOLD"
  }
}
```

**Response B – thiếu thuộc tính đã kỳ vọng:**

```json
{
  "customer": {
    "tier": "GOLD"
  }
}
```

A thường **khớp**, vì `customer.id` vẫn có. B **không khớp**, vì `customer.id` đã biến mất.

Người học dễ rút ra kết luận sai: “Pact bỏ qua các trường không khai báo, vậy thiếu field không sao”. Thực tế, **trường consumer đã khai báo thường là bắt buộc trong response**. Mức độ bắt buộc có thể được điều chỉnh bằng matcher/khả năng optional khi công cụ và specification hỗ trợ, nhưng **không mặc định optional chỉ vì đó là JSON response**.

### 8.1. Missing, null và object rỗng

Ba giá trị khác nhau:

```json
{}
```

```json
{"customer": null}
```

```json
{"customer": {}}
```

Nếu consumer cần `customer.id`, cả ba đều không cung cấp đường dẫn đó. Nếu ứng dụng có nhánh hợp lệ cho “không có customer”, cần định nghĩa semantics và test riêng; đừng bỏ `customer` khỏi expected body rồi kết luận provider bị buộc phải không gửi trường.

Một lưu ý cụ thể trong Jackson:

```java
JsonNode root = mapper.readTree(json);

boolean present = root.has("customer");
JsonNode node = root.get("customer");
```

`root.has("customer")` phân biệt key có mặt với key vắng mặt; `root.get("customer")` trả Java `null` khi vắng mặt và `NullNode` khi JSON có explicit null. Nếu consumer phải phân biệt, hãy giữ thông tin đó thay vì deserialize thẳng vào DTO làm hai trường hợp có thể đều thành Java `null`.

## 9. Object lồng trong array: ràng buộc phải đi đến phần tử

JSON thực tế thường có mảng object:

```json
{
  "orderId": "ORD-42",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2,
      "inventory": {
        "warehouse": "HN-1",
        "reserved": true
      }
    }
  ]
}
```

Nếu consumer chỉ đọc `items[*].sku` và `items[*].quantity`, nó không nhất thiết cần `inventory`. Provider có thể bổ sung `inventory.batchId`, `promotion` hoặc `metadata` mà không làm hỏng consumer.

Tuy nhiên, cần xác định ít nhất ba vấn đề:

1. **Kiểu cấu trúc:** `items` phải là array, mỗi phần tử phải là object?
2. **Số phần tử:** consumer chấp nhận `[]` hay phải có ít nhất một phần tử?
3. **Ràng buộc từng phần tử:** mỗi object bắt buộc có `sku` và `quantity` hay chỉ phần tử mẫu đầu tiên?

Một matcher `eachLike` trong Pact JVM có thể mô tả cấu trúc **của từng phần tử** và các điều kiện số lượng tùy DSL/specification. Ví dụ định hướng:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("orderId", "ORD-42")
    .eachLike("items", 1)
        .stringType("sku", "SKU-42")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

Đoạn DSL cần kiểm tra API `eachLike`/`closeObject`/`closeArray` theo phiên bản Pact JVM được ghim. Ý nghĩa quan trọng là matcher cần áp dụng cho **mọi phần tử phù hợp**, không chỉ kiểm tra phần tử đầu tiên rồi bỏ mặc các phần tử còn lại.

### 9.1. Extra fields trong từng item

Expected item:

```json
{"sku":"SKU-42","quantity":2}
```

Actual item:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "inventory": {"warehouse":"HN-1"}
}
```

Trong quy tắc response JSON tương ứng, thuộc tính `inventory` bổ sung thường không làm hỏng matching. Nhưng nếu phần tử thứ hai thiếu `quantity`, matcher áp dụng cho từng phần tử cần phát hiện. Điều kiện số phần tử vẫn là ràng buộc **riêng** với điều kiện cấu trúc item.

### 9.2. Tránh gộp array matching với object matching

Hai mảng:

```json
{"items":[{"sku":"A"},{"sku":"B"}]}
```

và:

```json
{"items":[{"sku":"B"},{"sku":"A"}]}
```

có thể khác nhau về thứ tự. Pact matcher cho array thông thường không nên bị hiểu là “thứ tự không quan trọng” nếu chưa có quy tắc tương ứng. Nếu consumer cần danh sách sắp xếp theo ưu tiên, hãy thiết kế test bảo vệ thứ tự. Nếu nó chỉ cần tập hợp, có thể kiểm tra logic tập hợp ở tầng ứng dụng mà không khóa chi tiết không liên quan trong pact.

## 10. Object có khóa động: không phải mọi object đều là DTO cố định

Một kiểu API khác trả map có tên thuộc tính phụ thuộc dữ liệu:

```json
{
  "exchangeRates": {
    "USD": 25000.0,
    "EUR": 27000.0,
    "JPY": 170.0
  }
}
```

Ở đây `USD`, `EUR`, `JPY` là **các key dữ liệu**, không phải field cố định như `amount` hoặc `currency`. Consumer có thể:

- chỉ cần một key `USD`;
- duyệt toàn bộ map và yêu cầu mỗi value là số dương;
- yêu cầu tập key thuộc danh sách tiền tệ được hỗ trợ;
- cần ít nhất một tỷ giá.

Một expected body chỉ có `USD` không đồng nghĩa đã kiểm tra mọi value của các key khác. Nếu consumer duyệt toàn bộ map, matcher phải phản ánh **quy tắc áp dụng cho các key/value động**. Khả năng matcher kiểu `eachKey`/`eachValue` hoặc tương đương tùy Pact specification/version; không nên giả định Pact JVM cũ có mọi DSL của V4.

Nếu công cụ không mô tả trọn một quy tắc nghiệp vụ, có thể dùng provider integration test hoặc consumer unit test bổ sung. Không đưa mọi tiền tệ thực tế vào pact chỉ để giả vờ danh sách key là bất biến.

### 10.1. Map động không đồng nghĩa với mọi field đều optional

Một API có thể yêu cầu `exchangeRates.USD` bắt buộc, đồng thời cho phép các tiền tệ khác. Lúc đó định nghĩa ràng buộc riêng cho `USD`, còn các key mở rộng chỉ được phép nếu ứng dụng hỗ trợ. Ngược lại, nếu consumer bắt buộc duyệt mọi entry, chỉ kiểm tra `USD` sẽ thiếu bảo vệ đối với các entry còn lại.

## 11. Nếu cần cấm thuộc tính ngoài kỳ vọng thì làm thế nào?

Một yêu cầu nghiệp vụ hoặc bảo mật đôi khi **thật sự muốn object đóng**: không được trả password hash, email nội bộ hoặc dữ liệu của tenant khác.

Ví dụ provider không bao giờ được gửi:

```json
{
  "customer": {
    "id": "CUS-42",
    "passwordHash": "..."
  }
}
```

Nếu expected Pact response chỉ có `customer.id`, response vẫn có thể được chấp nhận theo chính sách extra fields thông thường. Do đó **không thể chứng minh field bị cấm chỉ bằng cách không viết field đó vào expected response**.

Có hai cách bổ sung tùy mục tiêu:

1. **Provider integration/security test** kiểm tra JSON HTTP thực tế không có các key bị cấm ở đúng đường dẫn, hoặc không có bất kỳ key nằm ngoài allowlist được công bố.
2. **Một cơ chế contract/schema validation có khả năng áp dụng chính sách object đóng** nếu hệ sinh thái hỗ trợ và nhóm thật sự cần quy tắc đó. Không mặc định Pact response matcher có chế độ strict object áp dụng ở mọi phiên bản.

### 11.1. Kiểm tra field cụ thể không được tồn tại

Ví dụ Jackson `JsonNode` trong provider HTTP integration test:

```java
JsonNode root = objectMapper.readTree(responseBody);

JsonNode customer = root.path("customer");

assertTrue(customer.isObject());
assertTrue(customer.has("id"));
assertFalse(customer.has("passwordHash"));
```

`responseBody` phải là JSON lấy từ **HTTP response của provider thật** trong môi trường test, không phải JSON tự viết tay. `has(...)` kiểm tra key có xuất hiện, kể cả giá trị là null. Nếu field bị cấm nhưng response trả `"passwordHash": null`, assertion vẫn phát hiện.

### 11.2. Dùng allowlist cho subtree thực sự phải đóng

Nếu chỉ cho phép `id` và `displayName` trong `customer`:

```java
Set<String> allowed = Set.of("id", "displayName");
JsonNode customer = objectMapper
    .readTree(responseBody)
    .path("customer");

assertTrue(customer.isObject());

Iterator<String> names = customer.fieldNames();

while (names.hasNext()) {
    String name = names.next();
    assertTrue(
        allowed.contains(name),
        "Unexpected customer field: " + name
    );
}
```

Test này **không yêu cầu hai field đều hiện diện**, nó chỉ cấm field ngoài danh sách. Nếu cả hai đều bắt buộc, cần assertion presence riêng. Khi chỉ cấm `passwordHash`, allowlist tuyệt đối có thể quá chặt và gây test fail khi provider thêm một field vô hại. Chọn mức kiểm tra phù hợp với chính sách.

Lưu ý thêm: cấm field ở cấp `customer` không tự cấm dữ liệu nhạy cảm trong `customer.profile`. Khi chính sách bao phủ toàn cây, cần logic kiểm tra đệ quy hoặc schema validation phù hợp, không chỉ một assertion ở gốc.

## 12. Tính tương thích khi provider thêm, bỏ hoặc đổi field

Một vài tình huống thường gặp:

| Thay đổi provider response | Với consumer chỉ cần `customer.id` và `pricing.total` | Rủi ro |
|---|---|---|
| Thêm `customer.profile.avatarUrl` | Thường tương thích ở mức Pact matching | Jackson strict unknown fields vẫn có thể lỗi |
| Thêm `pricing.total.taxIncluded` | Thường tương thích | Consumer phải bỏ qua trường mới đúng cách |
| Thêm `traceId` ở root | Thường tương thích | Không nên khóa field quan sát nội bộ |
| Bỏ `customer.id` | Breaking | Consumer thiếu ID |
| Đổi `pricing.total.amount` từ number sang string | Breaking nếu consumer cần number | Deserialization/logic số tiền có thể lỗi |
| Đổi `pricing.total.currency` từ VND sang USD | Có thể breaking về nghiệp vụ | Type matcher string không đủ để bắt |
| Đổi `customer` từ object sang array | Breaking | Cấu trúc không còn phù hợp |
| Đổi `items` từ array sang null | Breaking nếu consumer duyệt array | Cần matcher array/presence |
| Thêm `customer.passwordHash` | Có thể Pact pass nhưng vi phạm bảo mật | Cần test cấm field riêng |
| Thêm object `metadata` với key không ổn định | Thường không ảnh hưởng consumer không đọc | Không nên đưa metadata vào pact vô cớ |

Không nên gọi mọi thay đổi “thêm field” là an toàn tuyệt đối. Nếu provider thêm field nhưng điều chỉnh **đồng thời** các field cũ, thay đổi vẫn có thể breaking. Nếu client cấu hình deserialize chặt, field bổ sung cũng có thể gây lỗi runtime dù hợp đồng response thường cho qua.

### Quy tắc mở rộng an toàn

Một hướng thiết kế phổ biến:

- **Provider có thể thêm field response** mà không bắt consumer cũ phải dùng.
- **Consumer bỏ qua field response mà nó không dùng.**
- **Provider không xóa/đổi ý nghĩa field consumer còn phụ thuộc** trước khi có kế hoạch tương thích.
- **Request từ consumer được mô tả trung thực**, không thêm field ngoài ý muốn hoặc lược bỏ field bắt buộc.
- **Dữ liệu nhạy cảm được kiểm soát riêng**, không ỷ lại vào matching permissive.

## 13. Provider verification và Pact Broker kiểm tra được điều gì?

Pact consumer test tạo pact với các interaction đã được khai báo. Provider verification chạy ứng dụng Spring thực để kiểm tra response tại từng interaction, dùng provider state để thiết lập dữ liệu.

Ví dụ provider state:

```java
@State("SKU-42 is quotable for CUS-42")
void quoteState() {
    testCatalog.reset();
    testCatalog.put("SKU-42", /* dữ liệu giá hợp lệ */);
}
```

Đây là khung ý tưởng: setup state cần phù hợp với code Spring và nguồn dữ liệu thực sự được controller dùng. Một pact cho báo giá thành công không thể tự suy ra provider sẽ xử lý đúng mọi SKU hoặc trạng thái lỗi.

Provider thực tế có thể trả:

```json
{
  "quoteId": "Q-937",
  "customer": {
    "id": "CUS-42",
    "segment": "BUSINESS"
  },
  "pricing": {
    "total": {
      "amount": 125000.50,
      "currency": "VND"
    },
    "calculatedBy": "engine-v4"
  }
}
```

Nếu `quoteId` khớp regex, `customer.id` đúng, `pricing.total` đáp ứng các rule, thì các field bổ sung có thể được chấp nhận. Provider verification không tự yêu cầu provider xóa `segment` và `calculatedBy`.

### 13.1. Những gì Pact Broker biết và không biết

Pact Broker giúp:

1. Consumer publish pact gắn với version ứng dụng.
2. Provider lấy pact tương ứng và publish verification gắn với version provider.
3. Nhóm dùng compatibility matrix/`can-i-deploy` với thông tin môi trường phù hợp để đánh giá triển khai.

Nhưng Broker chỉ có thể suy ra tính tương thích trên **những kỳ vọng đã được ghi trong pact và kết quả verification có sẵn**. Nếu consumer thực sự phụ thuộc `pricing.total.currency` nhưng pact chỉ kiểm tra `pricing` là object, Broker không thể tự phát hiện thiếu ràng buộc đó.

Tương tự, Broker không phải công cụ phân tích rò rỉ dữ liệu: response thừa `passwordHash` có thể không vi phạm pact matching mà vẫn phải bị chặn bằng test bảo mật hoặc validation riêng.

## 14. So sánh với Spring Cloud Contract

Spring Cloud Contract Verifier có thể sinh provider tests từ contract Groovy/YAML, và Stub Runner phục vụ stub cho consumer. Với object lồng nhau, DSL cũng cần biểu diễn **đường dẫn quan trọng** và những matcher phù hợp.

Ví dụ ý tưởng một response contract:

```groovy
Contract.make {
    request {
        method 'POST'
        url '/v1/quotes'
        headers {
            contentType(applicationJson())
        }
        body([
            customerId: 'CUS-42',
            sku: 'SKU-42',
            quantity: 2
        ])
    }
    response {
        status 201
        headers {
            contentType(applicationJson())
        }
        body([
            customer: [id: 'CUS-42'],
            pricing: [
                total: [
                    amount: 125000.50,
                    currency: 'VND'
                ]
            ]
        ])
    }
}
```

SCC có cách sinh test và cách so khớp JSON riêng tùy phiên bản, DSL và matcher. **Không được suy rằng SCC sẽ tự áp dụng chính sách extra fields giống hệt Pact**. Cần xác định JSON comparison mode và generated assertions của đúng phiên bản dùng trong dự án.

Sự khác biệt công cụ không làm đổi nguyên tắc thiết kế: **chỉ ràng buộc phần consumer cần**, nhưng nếu hệ thống yêu cầu schema đóng hoặc cấm field, phải dùng cơ chế assert rõ điều đó.

## 15. Bài tập thực hành: API quản lý địa chỉ

`delivery-service` trả JSON:

```json
{
  "shipmentId": "SHIP-42",
  "recipient": {
    "id": "CUS-42",
    "address": {
      "city": "Đà Nẵng",
      "postalCode": "550000",
      "geo": {
        "lat": 16.0544,
        "lng": 108.2022
      }
    },
    "phoneNumber": "0900000000"
  },
  "packages": [
    {
      "weight": 1.5,
      "unit": "kg",
      "warehouseCode": "DN-1"
    }
  ],
  "internalRouting": {
    "algorithm": "v5"
  }
}
```

Consumer chỉ hiển thị `recipient.address.city` và `recipient.address.postalCode`, đồng thời đọc `packages[*].weight` và `packages[*].unit`. Nó không đọc `recipient.phoneNumber`, `recipient.address.geo`, `packages[*].warehouseCode` hay `internalRouting`.

Hãy trả lời:

1. Những đường dẫn nào bắt buộc xuất hiện trong response contract?
2. Có nên chép `recipient.phoneNumber` vào pact chỉ vì provider hiện trả về không?
3. Nếu provider thêm `recipient.address.geo.altitude`, Pact response matching thông thường có nên thất bại không?
4. Nếu `recipient.address.postalCode` bị bỏ mất, điều gì xảy ra?
5. Nếu một package khác thiếu `unit` nhưng matcher chỉ kiểm tra phần tử đầu, có thể bỏ lọt lỗi nào?
6. Nếu consumer dùng Jackson strict unknown properties, response có field mới có thể gây vấn đề gì dù provider verification Pact pass?
7. Nếu API tuyệt đối không được tiết lộ `recipient.phoneNumber` cho consumer này, bỏ field khỏi pact có đủ để chứng minh yêu cầu bảo mật không?
8. Nếu provider đổi `packages` thành `null`, nên có test nào?
9. Nếu consumer không dùng thứ tự packages, có nên khóa thứ tự tùy ý không?
10. Khi provider và consumer triển khai độc lập, Pact Broker giúp đưa kết quả nào vào quyết định deploy?

**Gợi ý:** Tạo expected response tối thiểu với `recipient.address.city`, `recipient.address.postalCode`, `packages[*].weight`, `packages[*].unit` và những trường gốc khác mà ứng dụng thật sự cần. Object cha bắt buộc tồn tại; matcher cho array nên áp dụng trên mọi phần tử. Extra fields trong response thường được cho qua, nhưng quy tắc cấm field nhạy cảm cần provider integration/security test riêng. Consumer phải có deserialization phù hợp để bỏ qua field không dùng.

## 16. Checklist trước khi chốt matcher cho object lồng nhau

- [ ] Đã truy vết các đường dẫn JSON mà mã consumer thực sự sử dụng.
- [ ] Đã xác định object cha nào bắt buộc và field con nào bắt buộc.
- [ ] Đã phân biệt field thiếu, JSON `null`, object rỗng và field bổ sung.
- [ ] Đã hiểu matching response và request có cách xử lý extra keys khác nhau.
- [ ] Đã chọn exact value hay type/regex matcher theo yêu cầu thực sự của từng đường dẫn.
- [ ] Đã tránh dùng một object-level matcher quá rộng làm mất kiểm tra các field con cần thiết.
- [ ] Đã không sao chép toàn bộ provider JSON chỉ vì nó xuất hiện trong response mẫu.
- [ ] Đã kiểm tra consumer Jackson/DTO có chịu được unknown fields ở mọi cấp lồng nhau cần thiết.
- [ ] Đã thiết kế matcher cho object trong array và điều kiện số phần tử phù hợp.
- [ ] Đã phân biệt map có key động với DTO có field cố định.
- [ ] Đã có assertion riêng khi một field bắt buộc phải **vắng mặt** vì bảo mật hoặc quy ước API.
- [ ] Đã chạy consumer Pact test qua HTTP adapter production.
- [ ] Đã xác minh provider với provider state và dữ liệu test cô lập.
- [ ] Đã gắn pact và verification result với phiên bản consumer/provider trong CI/CD.
- [ ] Đã đánh giá thay đổi thêm/bớt field theo nhu cầu consumer, không chỉ dựa vào HTTP `200`.

**So khớp object lồng nhau không có nghĩa yêu cầu toàn bộ cây JSON phải bất biến.** Pact mạnh khi ghi chính xác những đường dẫn consumer sử dụng và để các nhánh không liên quan tiếp tục phát triển. Ngược lại, **thuộc tính không được kỳ vọng** cần được hiểu đúng: bỏ qua field bổ sung trong response thường là tính linh hoạt mong muốn, còn việc **cấm** một field xuất hiện là một yêu cầu riêng phải được kiểm chứng tường minh.
