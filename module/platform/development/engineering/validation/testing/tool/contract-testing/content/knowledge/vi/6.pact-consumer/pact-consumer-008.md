# Kiểm thử cách client gửi request body, query và header

Consumer contract test chỉ có giá trị khi nó bảo vệ **yêu cầu HTTP mà mã consumer thực sự gửi**. Một test có thể định nghĩa response của provider rất đẹp nhưng vẫn bỏ lọt lỗi nếu client trong ứng dụng đổi tên trường JSON, bỏ query parameter, không gửi tenant header hoặc vô tình mã hóa URL hai lần. Trong Pact, phần `request` của interaction không chỉ mô tả endpoint: nó là **kỳ vọng mà Pact mock server đối chiếu với request phát ra từ consumer**.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài học thuộc chương **Pact consumer**. Trọng tâm là dùng Pact JVM/JUnit 5 cùng client Java/Spring để xác minh ba bề mặt của request — **body, query, header** — trước khi publish pact lên Pact Broker và để provider thực hiện verification. Các ví dụ minh họa cách tránh test chỉ lặp lại request được viết thủ công trong code test, cách chọn matcher phù hợp, và cách cô lập endpoint nhưng vẫn giữ adapter production.

## 1. Consumer test cần trả lời câu hỏi nào?

Giả sử `checkout-service` gọi `pricing-service` để tạo báo giá. Những điều quan trọng không chỉ là “provider có trả `201` hay không” mà còn bao gồm:

- **Body:** consumer đã serialize đúng JSON với `customerId`, `sku` và `quantity` chưa?
- **Query:** consumer có gửi `market=VN` và `validateOnly=true` đúng như nghiệp vụ yêu cầu không?
- **Header:** consumer có đặt `Content-Type: application/json`, `Accept: application/json` và `X-Tenant-Id: tenant-a` không?
- **Method/path:** request có thật sự là `POST /v1/quotes` không?
- **Hành vi sau phản hồi:** client có đọc response và ánh xạ về domain object đúng cách không?

Một interaction có thể mô tả tất cả các yếu tố đó. Trong consumer test, **Pact mock server** nhận request qua HTTP, so khớp với interaction, trả response mẫu và báo test fail khi request không đáp ứng điều đã khai báo.

Phân biệt ba loại kiểm thử:

| Loại | Kiểm tra chính | Điều không nên ngộ nhận |
|---|---|---|
| Unit test serializer/URI builder | Hàm tạo JSON, URI, header có đúng không | Không chứng minh HTTP adapter thật đã gọi đúng endpoint |
| Pact consumer test | Adapter production gửi request hợp contract và xử lý mock response | Không chứng minh provider thật hiện đang tương thích |
| Pact provider verification | Provider thật trả response phù hợp khi nhận request của pact | Không thay thế toàn bộ logic nghiệp vụ/E2E |

Mục tiêu là có **một nguồn kỳ vọng giao tiếp chung**, được tạo từ consumer test rồi dùng lại để xác minh provider, thay vì hai bên tự viết mock không liên quan.

## 2. Xác định ranh giới HTTP trước khi viết Pact

Theo dõi đường đi thực tế:

```mermaid
flowchart LR
    A[Checkout business service] --> B[QuotesClient production adapter]
    B --> C[RestClient / serializer / interceptor]
    C -->|HTTP request| D[Pact mock server]
    D -->|Mock response| C
    C --> B
    B --> A
    D --> E[Pact interaction output]
```

Bảng ghi nhận một interaction trước khi code:

| Thành phần | Kỳ vọng cho kịch bản báo giá | Lý do |
|---|---|---|
| Consumer | `checkout-service` | Tên consumer công bố pact |
| Provider | `pricing-service` | Bên sẽ xác minh pact |
| Provider state | `SKU-42 is eligible for quotation` | Chuẩn bị điều kiện nghiệp vụ ở provider |
| Method/path | `POST /v1/quotes` | Địa chỉ chức năng |
| Query | `market=VN&validateOnly=true` | Thị trường và chế độ xác minh |
| Header | `Content-Type`, `Accept`, `X-Tenant-Id` | Định dạng payload và phạm vi tenant |
| JSON request | `customerId`, `sku`, `quantity` | Những trường provider cần xử lý |
| Response | `201`, JSON báo giá | Để consumer test đi qua luồng thành công |

Bảng này chưa phải pact; nó là **bản đặc tả có bằng chứng từ mã consumer**. Phần tiếp theo triển khai adapter và test từ cùng kịch bản.

## 3. Ví dụ xuyên suốt: RestClient thật trong Java/Spring

Ứng dụng consumer dùng `RestClient` (Spring Framework 6.1+/Spring Boot 3.2+). Hai record mô tả payload:

```java
record QuoteRequest(
    String customerId,
    String sku,
    int quantity
) {}

record QuoteResponse(
    String quoteId,
    BigDecimal total,
    String currency
) {}
```

Adapter production:

```java
final class QuotesClient {
    private final RestClient http;

    QuotesClient(RestClient http) {
        this.http = http;
    }

    QuoteResponse createQuote(
            QuoteRequest request,
            String market,
            boolean validateOnly,
            String tenantId) {

        return http.post()
            .uri(builder -> builder
                .path("/v1/quotes")
                .queryParam("market", market)
                .queryParam("validateOnly", validateOnly)
                .build())
            .header("X-Tenant-Id", tenantId)
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(QuoteResponse.class);
    }
}
```

Điểm đáng chú ý:

1. HTTP method và path xuất phát từ adapter, không được lặp lại thủ công trong body test để “giả làm client”.
2. `queryParam` lấy dữ liệu động `market` và `validateOnly`; consumer test phải kiểm tra **giá trị thật được truyền**.
3. Header tenant là một phần của request; bỏ header có thể khiến provider trả giá sai tenant hoặc từ chối yêu cầu.
4. `contentType` mô tả **body đang gửi**; `accept` mô tả **kiểu response mong nhận**.
5. `body(request)` sử dụng converter/serializer được cấu hình cho `RestClient`.
6. Test phải nối chính adapter này đến mock server; chỉ **base URL** thay đổi giữa môi trường production và test.

Giả sử gọi:

```java
QuoteResponse quote = client.createQuote(
    new QuoteRequest("CUS-42", "SKU-42", 2),
    "VN",
    true,
    "tenant-a"
);
```

Request HTTP kỳ vọng về mặt giao tiếp là:

```http
POST /v1/quotes?market=VN&validateOnly=true HTTP/1.1
Content-Type: application/json
Accept: application/json
X-Tenant-Id: tenant-a

{"customerId":"CUS-42","sku":"SKU-42","quantity":2}
```

Thứ tự thuộc tính JSON, khoảng trắng và một số chi tiết header do thư viện mạng thêm vào không nhất thiết là phụ thuộc nghiệp vụ. Pact request matching nên bảo vệ những phần có ý nghĩa, không vô tình khóa tất cả byte của request.

## 4. Định nghĩa Pact interaction bảo vệ request

Ví dụ Pact JVM sử dụng JUnit 5. Các import, test dependency và cấu hình build được lược bỏ; cú pháp matcher hoặc query DSL chi tiết cần đối chiếu **phiên bản Pact JVM đã ghim**.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class QuotesClientPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact quoteRequest(PactDslWithProvider pact) {
        return pact
            .given("SKU-42 is eligible for quotation")
            .uponReceiving("checkout creates a VN quotation")
            .path("/v1/quotes")
            .method("POST")
            .query("market=VN&validateOnly=true")
            .headers(Map.of(
                "Content-Type", "application/json",
                "Accept", "application/json",
                "X-Tenant-Id", "tenant-a"
            ))
            .body("""
                {
                  "customerId": "CUS-42",
                  "sku": "SKU-42",
                  "quantity": 2
                }
                """)
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body("""
                {
                  "quoteId": "Q-1001",
                  "total": 250000,
                  "currency": "VND"
                }
                """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "quoteRequest")
    void sendsProductionRequest(MockServer server) {
        RestClient http = RestClient.builder()
            .baseUrl(server.getUrl())
            .build();

        QuotesClient client = new QuotesClient(http);
        QuoteResponse response = client.createQuote(
            new QuoteRequest("CUS-42", "SKU-42", 2),
            "VN",
            true,
            "tenant-a"
        );

        assertEquals("Q-1001", response.quoteId());
        assertEquals("VND", response.currency());
        assertEquals(
            0,
            new BigDecimal("250000")
                .compareTo(response.total())
        );
    }
}
```

**Điều gì được kiểm tra?** Khi `client.createQuote(...)` chạy, mock server tiếp nhận request và đối chiếu với interaction: method, path, query, header và body. Nếu client vô tình đổi `quantity` từ `2` sang `1`, bỏ `X-Tenant-Id` hoặc chuyển `market` thành `US`, interaction có thể không được nhận là đã thỏa mãn và test sẽ thất bại.

**Điều gì không được kiểm tra?** Test này không gửi request tới `pricing-service` thật. Provider verification cần chạy sau, sử dụng pact đã sinh. Nó cũng không kiểm tra mọi trạng thái lỗi mà API có thể trả.

### 4.1. Vì sao body request dùng ví dụ chính xác?

Kịch bản báo giá đang cần xác minh **khách CUS-42 mua hai sản phẩm SKU-42**. Việc gửi `quantity=1` thay vì `2` không chỉ là khác kiểu dữ liệu; nó là sai logic. Do đó ví dụ body cố ý so khớp giá trị yêu cầu.

Nếu thay bằng matcher kiểu `integerType("quantity", 2)`, một số DSL/matching rules có thể cho phép mọi số nguyên ở vị trí đó, làm lỏng yêu cầu. Chỉ dùng type matcher khi consumer không phụ thuộc vào giá trị cụ thể của trường đó trong interaction đang mô tả.

### 4.2. Vì sao cần gọi adapter production?

Một test tạo request trực tiếp bằng `HttpClient` bên trong phương thức test:

```java
// Không nên coi đây là bằng chứng QuotesClient gửi đúng request.
httpClient.post(
    server.getUrl() + "/v1/quotes?market=VN&validateOnly=true",
    "{\"customerId\":\"CUS-42\",\"sku\":\"SKU-42\",\"quantity\":2}"
);
```

có thể tạo pact hợp lệ ngay cả khi `QuotesClient` thực tế gọi `/v2/quotes` hoặc serialize thành `qty`. Test đó chỉ bảo vệ request **do chính test tự viết**, không bảo vệ ranh giới HTTP của ứng dụng.

Thay vào đó, chỉ thay base URL bằng `server.getUrl()` và để client production tự dựng URI, header và body.

## 5. Kiểm tra request body: cấu trúc, kiểu, hiện diện và giá trị

### 5.1. Những khác biệt JSON nào đáng bảo vệ?

| Hai payload | Có thể khác về hợp đồng? | Vì sao |
|---|---|---|
| `{"quantity":2}` và `{"quantity":"2"}` | Có | Number khác string; conversion có thể thay đổi |
| `{"couponCode":null}` và `{}` | Có | Null hiện diện khác missing |
| `{"couponCode":""}` và `{"couponCode":null}` | Có | Empty string khác explicit null |
| `{"enabled":false}` và `{"enabled":0}` | Có | Boolean khác number |
| `{"tags":[]}` và `{"tags":null}` | Có | Array rỗng khác null |
| `{"sku":"SKU-42","quantity":2}` và đảo thứ tự field | Thường không | JSON object không có ngữ nghĩa thứ tự key |
| Body có thêm field không được mô tả | Tùy matching rule và phía request/response | Không mặc định mọi phần bổ sung đều được chấp nhận |

Với Pact, **phía request thường được kiểm tra chặt hơn phía response**, vì provider cần nhận đủ thông tin mà consumer gửi; còn response có thể bổ sung field không làm consumer hỏng. Tuy nhiên, quy tắc so khớp cụ thể còn tùy pact specification và matcher đã khai báo. Đừng tự suy ra tính “strict” từ việc ví dụ body chỉ có vài trường.

### 5.2. Serializer có thể gây lỗi mà DTO không cho thấy

Xem ví dụ:

```java
record QuoteRequest(String customerId, String sku, int quantity) {}
```

Nếu Jackson được cấu hình theo chiến lược `SNAKE_CASE`, request có thể trở thành:

```json
{
  "customer_id": "CUS-42",
  "sku": "SKU-42",
  "quantity": 2
}
```

Trong khi provider vẫn chờ `customerId`. Một unit test đơn thuần assert giá trị getter của DTO sẽ không phát hiện sai tên field khi serialize. Pact consumer test đi qua converter thật có khả năng phát hiện lỗi.

Tương tự:

- `@JsonInclude(Include.NON_NULL)` có thể bỏ trường null mà provider đang yêu cầu phải xuất hiện.
- `@JsonInclude(Include.NON_EMPTY)` có thể bỏ chuỗi hoặc collection rỗng.
- `@JsonProperty` có thể đổi tên field trên wire.
- Custom serializer có thể đổi ngày giờ, enum hoặc number thành string.
- `BigDecimal` có thể bị serialize theo định dạng khác tùy quy tắc; nếu API có ràng buộc số tiền, phải thống nhất kiểu và đơn vị.
- `@JsonIgnore` có thể khiến field bị thiếu dù code đã đặt giá trị.

Khi Pact body fail, hãy quan sát **JSON thực tế đã gửi**, không chỉ kiểm tra object Java trước khi truyền vào client.

### 5.3. Body có danh sách, object lồng nhau và optional field

Một request đặt hàng có thể dùng:

```json
{
  "orderRef": "ORD-42",
  "lines": [
    {"sku": "SKU-42", "quantity": 2},
    {"sku": "SKU-77", "quantity": 1}
  ],
  "couponCode": null
}
```

Để thiết kế matcher đúng, hãy trả lời:

1. `orderRef` cần giá trị chính xác hay chỉ cần định dạng?
2. `lines` được phép rỗng hay phải có ít nhất một dòng?
3. Thứ tự phần tử `lines` có ý nghĩa hay chỉ là một tập?
4. `couponCode` được phép thiếu, được phép null, hay phải là chuỗi?
5. Trường `quantity` có bất biến `> 0` hay chỉ cần là số nguyên?

Pact DSL hỗ trợ matcher theo kiểu, regex, danh sách và cấu trúc JSON. Không cần sao chép toàn bộ schema provider vào request: chỉ khai báo những field consumer thật sự gửi và provider cần để hoàn thành interaction. Nhưng cũng **không nới matcher** đến mức gửi sai giá trị nghiệp vụ vẫn pass.

### 5.4. JSON matcher không thay cho kiểm tra chữ ký raw body

Nếu API dùng HMAC ký trên **raw request bytes**, thứ tự field, khoảng trắng, charset hoặc canonical JSON có thể ảnh hưởng chữ ký. Trong trường hợp đó, kiểm tra JSON theo cấu trúc thôi chưa đủ.

Nên tách:

- Contract test kiểm tra **ngữ nghĩa HTTP và JSON**.
- Unit/integration test chuyên biệt kiểm tra **canonical serialization và chữ ký**.
- Provider verification kiểm tra sự chấp nhận của request đã được ký theo môi trường test.

Không cho token ký thật hoặc secret production vào pact.

## 6. Kiểm tra query: vắng mặt, giá trị và tham số lặp

Query string là một nguồn lỗi thường gặp vì nhiều framework xử lý những URL trông giống nhau theo cách khác nhau.

| Yêu cầu | Query trên wire | Rủi ro |
|---|---|---|
| Thị trường Việt Nam | `market=VN` | Gửi nhầm market ảnh hưởng kết quả |
| Chế độ chỉ xác minh | `validateOnly=true` | Bỏ field có thể tạo giao dịch thật |
| Không gửi bộ lọc | Không có `tag` | Khác với `tag=` |
| Hai tag | `tag=java&tag=spring` | Client gộp nhầm thành CSV |
| Từ khóa C++ | `q=C%2B%2B` | Dấu `+` bị parser kiểu form xem là dấu cách |
| Query có dấu `&` | `q=a%26b` | Không encode khiến query bị tách |
| Trang đầu | `page=0` | Bỏ số 0 do xử lý kiểu “falsy” |

### 6.1. Đừng tự nối URL bằng chuỗi

Cách dễ lỗi:

```java
String uri = "/search?q=" + keyword + "&market=" + market;
```

Nếu `keyword` chứa `&`, `+`, `#` hoặc ký tự Unicode, cấu trúc/giá trị trên wire có thể thay đổi.

Ưu tiên URI builder với **giá trị nghiệp vụ chưa percent-encode**. Khi cần bảo vệ literal `+`, hãy dùng một URI template variable và cấu hình cách encode phù hợp.

Ví dụ định hướng dùng Spring `DefaultUriBuilderFactory`:

```java
DefaultUriBuilderFactory factory =
    new DefaultUriBuilderFactory(baseUrl);

factory.setEncodingMode(
    DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES
);

RestClient client = RestClient.builder()
    .uriBuilderFactory(factory)
    .build();

String query = "C++";

String url = factory.builder()
    .path("/search")
    .queryParam("q", "{query}")
    .build(Map.of("query", query))
    .toString();
```

Đầu ra kỳ vọng mang nghĩa `q=C%2B%2B`. Encoding mode, URI variables và cách tạo URI cần thống nhất theo Spring Framework version của dự án. **Không percent-encode trước rồi để builder encode lần hai**, tránh biến `%2B` thành `%252B`.

### 6.2. Repeated query parameter

Một consumer cần gửi nhiều tag:

```http
GET /search?tag=java&tag=spring
```

Đây là **hai giá trị của cùng tên** `tag`, khác với:

```http
GET /search?tag=java,spring
GET /search?tag[]=java&tag[]=spring
```

Spring URI builder thường cho phép:

```java
List<String> tags = List.of("java", "spring");

URI uri = UriComponentsBuilder
    .fromPath("/search")
    .queryParam("tag", tags.toArray())
    .build()
    .toUri();
```

Kết quả dạng query lặp phù hợp với ví dụ trên. Với Pact JVM, có thể khai báo một query interaction theo chuỗi:

```java
.query("tag=java&tag=spring")
```

Định dạng lưu trữ query và quy tắc match multi-value có thể khác theo Pact specification/Pact JVM version. **Không giả định** hai giá trị tự trở thành CSV, hay thứ tự luôn được bỏ qua. Nếu thứ tự có ý nghĩa, cần bảo vệ bằng matcher và test riêng phù hợp.

### 6.3. Vắng mặt, rỗng và mặc định

Các request:

```http
GET /search
GET /search?q
GET /search?q=
GET /search?q=null
```

không có nghĩa giống nhau trong mọi API. Query `q=null` chứa **chuỗi "null"**, không phải JSON null. Framework có thể gộp `?q` và `?q=`, nên nếu consumer phụ thuộc vào sự khác nhau đó, cần xác định chính xác server parsing behavior.

Trong ví dụ báo giá, `validateOnly=true` là giá trị quan trọng. Nếu thiếu query khiến provider mặc định thành `false`, request có thể thay đổi hành vi giao dịch. Bởi vậy, interaction phải kiểm tra **cả presence lẫn giá trị**, không chỉ rằng URL có path `/v1/quotes`.

### 6.4. Thứ tự key query và thứ tự phần tử

Nhiều server coi `a=1&b=2` tương đương `b=2&a=1`. Nhưng nếu có các giá trị lặp và hệ thống quy định thứ tự có ý nghĩa, `tag=java&tag=spring` có thể khác `tag=spring&tag=java`. Ngoài ra, một cơ chế ký request dựa trên canonical query có thể rất nhạy với thứ tự và encoding.

Chọn matcher theo **ngữ nghĩa giao tiếp đã thống nhất**; không khóa thứ tự chỉ vì một URI builder ngẫu nhiên sinh ra như vậy, cũng không bỏ qua thứ tự khi nghiệp vụ đang dựa vào nó.

## 7. Kiểm tra header: tên, giá trị và ý nghĩa giao thức

Header không chỉ là các chuỗi tùy ý; chúng quyết định format, xác thực, tenant, phiên bản API và nhiều hành vi khác.

### 7.1. Những header thường cần xem xét

| Header | Vai trò | Hợp đồng cần bảo vệ gì? |
|---|---|---|
| `Content-Type` | Mô tả định dạng **request body** | `application/json` khi provider yêu cầu JSON |
| `Accept` | Cho biết media type của response chấp nhận | Giá trị theo quy ước API |
| `Authorization` | Thông tin xác thực | Có cơ chế hợp lệ; không khóa token thật |
| `X-Tenant-Id` | Lựa chọn tenant nghiệp vụ | Sự hiện diện và tenant đúng cho kịch bản |
| `Idempotency-Key` | Khử trùng lặp request có tác dụng phụ | Có và phù hợp quy tắc vòng đời/retry |
| `Accept-Language` | Ngôn ngữ/locale | Chỉ bảo vệ nếu ảnh hưởng dữ liệu consumer đọc |
| `X-Correlation-Id` | Truy vết request | Giá trị động/format nếu là phần giao tiếp |
| `If-Match` | HTTP conditional request với ETag | Validator đúng, không tự đoán token |
| `User-Agent` | Nhận diện client | Thường không khóa nếu provider không dựa vào nó |

**Tên header HTTP thường không phân biệt chữ hoa/chữ thường** theo giao thức: `X-Tenant-Id` và `x-tenant-id` biểu diễn cùng tên. Không tạo một ràng buộc case-sensitive không cần thiết. Giá trị header có thể có quy tắc riêng; ví dụ `Content-Type` có parameter `charset` và có thể cần parser media type thay vì so sánh chuỗi nguyên văn.

### 7.2. Phân biệt Content-Type với Accept

`Content-Type: application/json` nghĩa là **body request đang gửi** là JSON. `Accept: application/json` nghĩa là consumer **muốn nhận JSON**. Một client có thể gửi `Accept` nhưng thiếu `Content-Type`, khiến provider không biết phải deserialize request thế nào hoặc trả `415 Unsupported Media Type`.

Ở code Spring, hai lệnh khác nhau:

```java
.contentType(MediaType.APPLICATION_JSON)
.accept(MediaType.APPLICATION_JSON)
```

Pact interaction có thể kiểm tra cả hai nếu chúng là điều kiện để provider chấp nhận request. Không nên dùng `Accept` thay cho `Content-Type` trong body request.

### 7.3. Dynamic Authorization và idempotency header

Tránh ghi credential vào pact file:

```java
// Sai về bảo mật và khó duy trì nếu là production token.
.header("Authorization", "Bearer eyJ...real-production-token...")
```

Trong consumer test, có thể dùng **token kiểm thử không nhạy cảm**, cấu hình test interceptor hoặc matcher chỉ kiểm tra định dạng theo phạm vi cần thiết. Provider verification phải có phương án xác thực trong môi trường test, ví dụ tài khoản/tenant test riêng hoặc cấu hình auth test đã được thỏa thuận. Không “bỏ qua auth” một cách âm thầm nếu auth là hợp đồng mà consumer thực tế phải tuân theo.

`Idempotency-Key` cũng là giá trị động; có thể cần xác minh:

- Một request mới có key hợp lệ.
- Khi retry cùng thao tác, client **giữ nguyên key** nếu đó là cam kết API.
- Khi tạo thao tác mới, client tạo key mới theo quy tắc thích hợp.

Một matcher format riêng lẻ không chứng minh **hai request có cùng key khi retry**. Quy tắc quan hệ và retry có thể cần unit/integration test phía consumer.

### 7.4. Interceptor và header được tự động thêm

Header có thể không xuất hiện ngay trong phương thức `createQuote`. Chúng có thể được thêm bởi:

- `RestClient` request interceptor;
- Feign `RequestInterceptor`;
- `WebClient` filter;
- bộ cấu hình mặc định của HTTP client;
- thư viện truyền trace context hoặc tenant.

Nếu Pact test tự tạo một `RestClient.builder()` mới mà bỏ hết interceptor production, test có thể không phản ánh request thật. Với header quan trọng, nên dựng client từ **cấu hình bean production** rồi chỉ thay base URL hoặc exchange connector để trỏ vào mock server. Không tạo một đường đi HTTP hoàn toàn khác chỉ để test.

## 8. Matchers: khi nào so khớp giá trị chính xác, khi nào theo kiểu?

Pact cho phép dùng matching rules để xử lý giá trị động. Quyết định phải dựa trên **consumer thực sự phụ thuộc vào điều gì**.

| Thành phần | So khớp thích hợp | Khi chọn sai |
|---|---|---|
| `market=VN` | Giá trị chính xác | Matcher “mọi string” để lọt `market=US` |
| `quantity=2` trong kịch bản cụ thể | Giá trị chính xác | Chỉ kiểm tra kiểu số để lọt quantity khác |
| Correlation ID | Regex/format nếu cần | Khóa một ID cố định làm test dễ lỗi |
| `Content-Type` | Media type/định dạng đúng | So sánh raw string quá chặt với parameter hợp lệ |
| `X-Tenant-Id` | Giá trị tenant hoặc format theo thiết kế | Bỏ qua header khiến định tuyến dữ liệu sai |
| UUID sinh khi gửi request | UUID matcher/regex | Đòi bằng một UUID ví dụ ở mọi lần gửi |
| Danh sách tag | Đúng cấu trúc và số lượng/giá trị cần thiết | Gộp mất giá trị hoặc bỏ lọt thứ tự |
| JSON field tùy chọn | Rule về presence/null/empty đã thống nhất | Nhầm thiếu field với `null` |

### 8.1. Đối với request, matcher quá rộng nguy hiểm hơn tưởng tượng

Một test định nghĩa:

```java
// Minh họa rule quá lỏng cho use case có giá trị cố định.
new PactDslJsonBody()
    .stringType("customerId", "CUS-42")
    .integerType("quantity", 2);
```

Rule này có thể cho phép `customerId` là bất cứ chuỗi nào và `quantity` là bất cứ số nguyên nào, dù interaction đang muốn chứng minh request dành cho khách CUS-42 với số lượng 2. Khi test nhắm vào giá trị nghiệp vụ, nên chọn exact value thay vì chỉ type.

Ngược lại, nếu `customerId` được sinh khác nhau mỗi lần và consumer chỉ phụ thuộc vào định dạng, matcher cho phép biến đổi là hợp lý. **Sự ổn định của test không được đánh đổi bằng cách bỏ ràng buộc quan trọng**.

### 8.2. Matcher request và response phục vụ hai mục đích khác

Ở request, producer thực sự là consumer và provider là bên cần hiểu request đó. Ở response, producer là provider và consumer chỉ cần các trường nó đọc. Vì thế:

- Request nên mô tả các phần client thực sự phát đi để provider xác minh request mình phải hỗ trợ.
- Response nên mô tả các phần client thực sự cần, tránh khóa các trường không liên quan do provider bổ sung.
- Matching rules không mặc nhiên kiểm tra quan hệ giữa hai giá trị, ví dụ header `Idempotency-Key` trùng trường JSON `requestId`.

Nếu cần kiểm tra quan hệ phức tạp, thêm một test ứng dụng hoặc provider integration test phù hợp. Đừng kết luận Pact JSON matcher đã chứng minh mọi bất biến nghiệp vụ.

## 9. Một interaction chưa đủ cho mọi biến thể request

Một endpoint có thể cần nhiều interaction vì client gửi những biến thể có ý nghĩa:

| ID | Kịch bản | Khác biệt request | Kỳ vọng |
|---|---|---|---|
| R1 | Báo giá thị trường VN | `market=VN`, tenant-a, body hợp lệ | `201` |
| R2 | Số lượng không hợp lệ | `quantity=0` | `400` hoặc mã lỗi theo API |
| R3 | Khách thiếu quyền | Authorization/tenant không hợp lệ | `401` hoặc `403` theo hợp đồng |
| R4 | Coupon bị từ chối | Body chứa `couponCode` không hợp lệ | `422` hoặc lỗi nghiệp vụ đã thỏa thuận |
| R5 | Chế độ xác minh | `validateOnly=true` | Không phát sinh giao dịch thực |
| R6 | Tạo thật | `validateOnly=false` | Hành vi và response đã định nghĩa |

Chỉ thêm những interaction mà client có đường đi thực sự sử dụng hoặc cần bảo vệ. Pact không phải công cụ fuzz tất cả tổ hợp HTTP request; những trường hợp malformed JSON, body quá lớn hay thiếu header không được ứng dụng consumer tự gửi có thể phù hợp với security test hoặc provider validation test hơn.

**Lưu ý cho test mã lỗi:** Nếu `RestClient.retrieve()` nhận response 4xx/5xx, hành vi mặc định thường là ném exception. Consumer test cần kiểm tra exception hoặc mapping lỗi mà adapter production đang thực hiện. Không assert một DTO thành công trên request lỗi.

## 10. Kiểm tra request chứa body khác JSON

Không phải mọi API đều dùng JSON. Chọn cách kiểm tra đúng media type.

### 10.1. Form URL-encoded

```http
POST /oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
```

Ở đây body là các cặp key/value được form-encode; không so sánh nó như JSON. Đặc biệt, dấu `+` và dấu cách có quy tắc encoding kiểu form. Client phải tạo body theo format đã thỏa thuận.

### 10.2. Multipart file upload

```http
POST /files
Content-Type: multipart/form-data; boundary=----dynamic-boundary
```

`boundary` thường thay đổi giữa các request. Khóa nguyên raw header `Content-Type` với một boundary ví dụ có thể làm test dễ vỡ. Contract nên bảo vệ parts, tên field, loại dữ liệu, filename và nội dung/metadata thực sự cần, với matcher hoặc test thích hợp. Multipart matcher và khả năng plugin khác nhau theo phiên bản Pact JVM; cần đối chiếu API đang ghim.

### 10.3. Binary, XML và text

Với XML, có thể cần namespace, encoding và thứ tự phần tử; với binary cần content type và checksum/length nếu nghiệp vụ cần. Không áp dụng JSON body matcher cho dữ liệu khác JSON. Khi công cụ contract chưa mô tả được một chi tiết giao thức, dùng integration test bổ sung thay vì “giả JSON” cho request thật.

## 11. Cách phát hiện client gửi sai request bằng thay đổi có chủ đích

Một cách hiểu độ mạnh của test là tưởng tượng một số lỗi thường xảy ra trong code client:

1. Đổi `.queryParam("market", market)` thành `.queryParam("country", market)`.
2. Bỏ `.contentType(MediaType.APPLICATION_JSON)`.
3. Đổi `.header("X-Tenant-Id", tenantId)` thành tên header sai.
4. Đổi Jackson naming strategy khiến `customerId` thành `customer_id`.
5. Vô tình bỏ `validateOnly=true`.
6. Chuyển `quantity=2` thành `quantity=1`.
7. Thêm một request phụ tới endpoint khác khi adapter được gọi.
8. Đưa body JSON thành chuỗi đã escape sai, khiến provider không parse được.

Với kỳ vọng Pact phù hợp, các sai lệch **thuộc phạm vi interaction** nên làm consumer test thất bại. Tuy nhiên, một số sai lệch có thể không bị bắt nếu matcher quá lỏng, một request ngoài ý muốn không được quan sát trong phạm vi test, hoặc client test đi đường cấu hình khác production.

Không cần thực hiện mutation test tự động trong bước viết bài học này. Mục đích của danh sách là giúp người học **tự kiểm tra chất lượng thiết kế**: “Nếu client sai ở chỗ này, test của mình có phát hiện được không?”

## 12. Quan sát mismatch và gỡ lỗi khi Pact consumer test fail

Pact có thể thông báo interaction không được thực hiện, request không khớp hoặc request ngoài dự kiến. Khi điều tra, so sánh theo thứ tự:

| Hiện tượng | Kiểm tra trước | Nguyên nhân thường gặp |
|---|---|---|
| Không match path | Method/path thực tế | Base URL có prefix, sai route/version |
| Body field sai | JSON thật do serializer gửi | `@JsonProperty`, naming strategy, null inclusion |
| Query sai | Query được encode và parse | Bỏ tham số, CSV vs repeated, double-encoding |
| Header thiếu | Cấu hình bean/interceptor | Test không dùng interceptor production |
| `Content-Type` khác | Converter và body type | Dùng JSON string thay object, charset/media type |
| Match với giá trị động fail | Matching rule đã chọn | Khóa UUID/timestamp cố định |
| Response parse fail | DTO và ObjectMapper | Sai type, null, enum, ngày giờ |
| Test chạy nhưng pact không sinh | Cấu hình plugin/extension | Sai test name, pactMethod hoặc thư mục output |
| Kết quả khác nhau giữa local/CI | Toolchain và profile | Đổi Pact JVM version, timezone, serializer config |

### 12.1. Đừng sửa Pact theo request sai chỉ để test qua

Nếu expected `market=VN` nhưng client đang gửi `market=US`, có hai khả năng:

- **Client sai:** sửa client và giữ hợp đồng.
- **Nghiệp vụ đã đổi:** thảo luận với provider, sửa hợp đồng cùng code ứng dụng và xác minh tương thích với phiên bản còn đang chạy.

Thay interaction thành `market=US` chỉ để làm test xanh có thể hợp thức hóa lỗi.

### 12.2. Ghi log an toàn

Khi cần quan sát raw request, chỉ log trong môi trường test, che token và dữ liệu nhạy cảm. Pact file và log CI có thể được lưu lâu dài; không commit Authorization token, thông tin định danh cá nhân hoặc dữ liệu thanh toán thật.

Có thể tạo các fixture test không nhạy cảm như `CUS-42`, `SKU-42`, `tenant-a`. Khi dùng matcher cho auth/header động, vẫn phải đảm bảo test không công bố secret.

## 13. Từ consumer test đến provider verification

Consumer test tạo pact nhưng **chưa xác nhận provider thực hiện được lời hứa**. Quy trình cần bước verification:

```mermaid
flowchart TD
    A[Consumer code + Pact test] --> B[Pact mock server matches outgoing request]
    B --> C[Pact file]
    C --> D[Publish pact with consumer version]
    D --> E[Pact Broker]
    E --> F[Provider verification against running service]
    F --> G[Publish verification result with provider version]
    G --> H[Deployment compatibility check]
```

Ở provider `pricing-service`, quá trình verification phải:

1. Chuẩn bị state `SKU-42 is eligible for quotation` trong database/dependency test cô lập.
2. Chạy provider HTTP API bằng cấu hình xác minh phù hợp.
3. Gửi request tương ứng với pact: method/path/query/header/body.
4. So sánh response thực với kỳ vọng.
5. Publish kết quả gắn với đúng provider version.

Pact Broker có thể dùng kết quả và thông tin môi trường để hỗ trợ `can-i-deploy` trước triển khai. Nhưng Broker **không thể suy ra request body/query/header quan trọng mà consumer test chưa mô tả**. Bảo vệ request bắt đầu từ mã production client và Pact interaction có đủ ràng buộc.

### 13.1. Provider state không phải mock từ consumer

`given("SKU-42 is eligible for quotation")` mô tả điều kiện để provider trả response, không tự cài dữ liệu vào provider. Bên provider cần triển khai setup state để tạo dữ liệu. Consumer không nên tự gọi database nội bộ của provider hoặc phụ thuộc vào dữ liệu production.

### 13.2. Versioning và breaking changes

Ví dụ provider quyết định chỉ nhận `X-Market` header thay cho query `market=VN`. Đây có thể là breaking change cho consumer còn dùng query cũ. Nếu pact cũ còn được hỗ trợ và được provider verify, provider sẽ thấy request cũ và phải tiếp tục xử lý hoặc phối hợp chuyển đổi.

Khi consumer thay schema body từ `quantity` sang `qty`, cũng cần tạo pact mới và verify provider trước khi deploy. Không chỉ cập nhật unit test serializer rồi giả định hai hệ thống đã tương thích.

## 14. So sánh nhanh với Spring Cloud Contract

Pact thường để **consumer test sinh pact** từ interaction. Spring Cloud Contract có thể giữ định nghĩa contract Groovy/YAML làm nguồn sinh **provider test và WireMock stub**. Dù triển khai khác nhau, mục tiêu kiểm tra request vẫn giống nhau.

| Khía cạnh | Pact consumer | Spring Cloud Contract |
|---|---|---|
| Nguồn kỳ vọng phổ biến | Interaction trong consumer test | Contract Groovy/YAML |
| Kiểm tra request từ client | Pact mock server | Stub Runner/WireMock stub |
| Xác minh provider | Pact provider verification | Generated provider test từ Contract Verifier |
| Body/query/header | DSL request và matcher | DSL request và matcher |
| Quản lý artifact | Pact file, thường dùng Pact Broker | Stub JAR, thường qua Maven repository |
| Rủi ro chung | Test không đi qua client production | Consumer test chỉ gọi stub bằng HTTP viết thủ công |

Nếu chuyển công cụ, không nên sao chép một response test mà bỏ qua request. Các ràng buộc về `Content-Type`, tenant header, query và JSON body vẫn cần được giữ, kể cả khi DSL khác nhau.

## 15. Bài thực hành: kiểm thử một API đặt lịch

Consumer gọi provider để tạo lịch giao hàng:

```http
POST /v1/deliveries?notify=true&tag=fragile&tag=priority
Content-Type: application/json
Accept: application/json
X-Tenant-Id: shop-42
Idempotency-Key: request-7

{
  "orderId": "ORD-42",
  "deliverAt": "2026-12-12T09:00:00+07:00",
  "address": {
    "city": "Hà Nội",
    "postalCode": "100000"
  }
}
```

Yêu cầu nghiệp vụ: provider cần giữ hai tag, ngày giờ có UTC offset, tenant đúng và idempotency key để tránh tạo trùng khi retry. Consumer dùng Jackson serialize DTO và HTTP client từ Spring bean.

Hãy tự trả lời:

1. Nếu chỉ assert response `201` thì những lỗi request nào sẽ lọt qua?
2. Body `deliverAt` nên khớp giá trị chính xác hay định dạng có offset? Điều này phụ thuộc vào loại kịch bản nào?
3. Vì sao `tag=fragile,priority` không tương đương mặc định với hai `tag`?
4. Nếu client gửi `Content-Type: text/plain` nhưng body trông giống JSON, provider có thể phản ứng thế nào?
5. Làm sao kiểm tra header `Idempotency-Key` mà không khóa token thật hoặc làm lộ credential?
6. Vì sao cần dùng bean HTTP client production thay vì khởi tạo một client test không có interceptor?
7. Bài test nào chứng minh hai lần retry dùng cùng idempotency key? Có đủ chỉ một Pact interaction không?
8. Provider verification cần state nào và có thể cô lập dữ liệu ra sao?

**Gợi ý:** Pact interaction phải bảo vệ method/path, hai tag theo cấu trúc multi-value, tenant header, media types và JSON cần thiết. Có thể dùng matcher timestamp nếu thời gian là giá trị động; nếu kịch bản cần đúng giờ hẹn, phải kiểm tra giá trị phù hợp. Một Pact interaction đơn lẻ không chứng minh cùng idempotency key qua hai request; cần thêm test retry ở phía consumer. Provider state tạo đơn gốc và điều kiện xử lý trong database test độc lập.

## 16. Checklist trước khi công bố Pact consumer interaction

- [ ] Đã xác định đúng consumer, provider, interaction và provider state.
- [ ] Consumer test gọi adapter production, không tự dựng request thay ứng dụng.
- [ ] Mock server chỉ thay endpoint; cấu hình serializer/interceptor quan trọng vẫn đúng.
- [ ] Method và path được khai báo phù hợp với đường đi HTTP thực tế.
- [ ] Query kiểm tra presence, giá trị và multi-value theo nghiệp vụ.
- [ ] Dữ liệu query có ký tự đặc biệt được encode đúng một lần.
- [ ] Header `Content-Type` và `Accept` không bị nhầm lẫn.
- [ ] Header tenant, version hoặc auth được kiểm tra khi ảnh hưởng tích hợp.
- [ ] Không ghi token thật hoặc dữ liệu nhạy cảm vào pact/log.
- [ ] Body dùng đúng JSON type, field name, null/empty/presence và array structure cần thiết.
- [ ] Đã chọn exact value cho các trường có ý nghĩa; matcher động chỉ dùng khi phù hợp.
- [ ] Các nhánh lỗi consumer xử lý riêng có interaction/test tương ứng.
- [ ] Đã xác minh test fail khi request bị sai ở các thành phần quan trọng.
- [ ] Pact được publish với consumer version; provider verification dùng provider state cô lập.
- [ ] CI/CD có kiểm tra tương thích với provider version trước khi deploy khi có Pact Broker.

**Một Pact consumer test đáng tin cậy không chỉ chứng minh consumer đọc được response mẫu. Nó chứng minh chính mã HTTP client đang chạy của consumer tạo ra request body, query và header phù hợp với hợp đồng.** Khi pact được xác minh ở provider và gắn với phiên bản ứng dụng trong CI/CD, những sai lệch giao tiếp được phát hiện trước khi chúng trở thành lỗi tích hợp trong môi trường triển khai.
