# Xác định phần giao tiếp mà mã consumer thực sự sử dụng

Một hệ thống có thể công bố API gồm hàng chục endpoint và hàng trăm trường dữ liệu, nhưng một consumer cụ thể thường chỉ phụ thuộc vào vài tương tác. Khi thiết kế **consumer-driven contract** (CDC), câu hỏi đầu tiên không phải là “provider đang trả về những gì?”, mà là **“mã của consumer thực sự gửi gì, đọc gì và dựa vào hành vi nào để đưa ra quyết định?”**.

Trong phạm vi `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, đây là bước nền tảng trước khi viết Pact interaction, xác minh provider bằng Java/Spring hoặc tạo contract và stub với Spring Cloud Contract. Nếu xác định sai phạm vi giao tiếp, test có thể vừa bỏ sót thay đổi phá vỡ tích hợp, vừa báo lỗi vì những thay đổi không ảnh hưởng đến consumer.

Bài học thuộc chương **Thiết kế hợp đồng** và hướng dẫn truy vết từ mã gọi HTTP, DTO và logic nghiệp vụ đến một danh sách yêu cầu có thể kiểm chứng bằng contract test. Trọng tâm là *khám phá và chọn đúng kỳ vọng của consumer*; các ví dụ về Pact, provider state và CI/CD được dùng để nối kết quyết định thiết kế với cách triển khai thực tế.

## 1. “Phần giao tiếp thực sự sử dụng” là gì?

Phần giao tiếp thực sự sử dụng là tập các hành vi tại ranh giới giữa consumer và provider mà consumer đang phụ thuộc để hoạt động đúng. Đối với HTTP API, có thể chia thành bốn nhóm:

| Nhóm | Cần tìm trong mã consumer | Ví dụ |
|---|---|---|
| Yêu cầu gửi đi | HTTP method, path, query, header có ý nghĩa, request body | `GET /api/products/SKU-42`, `Accept: application/json` |
| Dữ liệu đọc về | Trường, kiểu dữ liệu, cấu trúc lồng nhau, giá trị/định dạng cần thiết | `price.amount` là số; `price.currency` bằng `VND` |
| Hành vi theo trạng thái | Status code, nhánh lỗi, retry, fallback, xử lý rỗng | `404` chuyển thành lỗi “không tìm thấy sản phẩm” |
| Điều kiện của tương tác | Trạng thái dữ liệu để hành vi xảy ra | Sản phẩm SKU-42 có giá đang hoạt động |

**Không đồng nhất “provider có cung cấp” với “consumer sử dụng”.** Một response có trường `name`, `category`, `stock`, `lastUpdatedAt` không có nghĩa mọi trường phải xuất hiện trong hợp đồng của consumer.

Mặt khác, “sử dụng” bao gồm cả phụ thuộc gián tiếp: một trường được framework deserialize vào DTO, một giá trị được kiểm tra trong validator, một status code kích hoạt nhánh lỗi, hoặc một header do interceptor thêm vào yêu cầu. Chỉ tìm các dòng `getX()` trong một phương thức là chưa đủ.

### Vì sao cần chọn đúng phạm vi?

- **Hợp đồng quá rộng:** consumer không dùng trường `displayName` nhưng hợp đồng bắt trường này có mặt. Provider đổi tên trường, verification thất bại dù consumer không bị ảnh hưởng.
- **Hợp đồng quá hẹp:** consumer yêu cầu `price.currency == "VND"` nhưng hợp đồng chỉ kiểm tra `currency` là chuỗi. Provider trả `USD`, verification vẫn xanh trong khi consumer không thể tính tiền theo nghiệp vụ hiện tại.
- **Hợp đồng tách rời mã thật:** người viết Pact thủ công cho endpoint đúng, nhưng ứng dụng thực gửi query parameter hoặc xử lý lỗi theo cách khác. File pact có thể xanh mà đường đi tích hợp của ứng dụng vẫn hỏng.

Mục tiêu là đạt **độ chặt vừa đủ**: bảo vệ những phụ thuộc đã xác định, đồng thời cho phép provider tiến hóa ở các phần không ảnh hưởng đến consumer.

## 2. Ví dụ xuyên suốt: checkout lấy giá từ catalog

Giả sử `checkout-service` là consumer và `catalog-service` là provider. Khi người dùng đặt hàng, checkout phải lấy giá hiện hành của SKU để tính tổng tiền. Provider hiện trả một JSON tương đối lớn:

```http
GET /api/products/SKU-42
Accept: application/json
```

```json
{
  "sku": "SKU-42",
  "name": "Cà phê rang",
  "category": "beverage",
  "price": {
    "amount": 129000.00,
    "currency": "VND"
  },
  "stock": {
    "available": true,
    "quantity": 41
  },
  "lastUpdatedAt": "2026-11-20T08:30:00Z"
}
```

Nếu nhìn JSON và sao chép toàn bộ vào pact, hợp đồng sẽ khóa cả những chi tiết mà checkout chưa chắc quan tâm. Ta cần đọc luồng ứng dụng.

### 2.1. Bắt đầu từ adapter HTTP của consumer

Ví dụ một adapter dùng `RestClient` của Spring Framework 6.1+/Spring Boot 3.2+:

```java
@JsonIgnoreProperties(ignoreUnknown = true)
record PriceDto(BigDecimal amount, String currency) {}

@JsonIgnoreProperties(ignoreUnknown = true)
record ProductDto(PriceDto price) {}

record Money(BigDecimal amount, String currency) {}

final class CatalogPriceClient {
    private final RestClient http;

    CatalogPriceClient(RestClient http) {
        this.http = http;
    }

    Money priceFor(String sku) {
        ProductDto payload = http.get()
            .uri("/api/products/{sku}", sku)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .onStatus(
                code -> code.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException(sku);
                }
            )
            .body(ProductDto.class);

        if (payload == null
                || payload.price() == null
                || payload.price().amount() == null
                || payload.price().currency() == null) {
            throw new InvalidCatalogResponseException();
        }

        return new Money(
            payload.price().amount(),
            payload.price().currency()
        );
    }
}
```

*Đây là mã minh họa; các lớp exception, import và cấu hình bean được lược bỏ. `RestClient` cần được cấu hình `baseUrl` của catalog trong ứng dụng thực.*

Từ adapter này ta rút ra các sự kiện **quan sát được từ mã**:

1. Consumer gửi `GET` đến `/api/products/{sku}`; `sku` là biến trên path.
2. Consumer gửi `Accept: application/json`.
3. Consumer đọc JSON thành `ProductDto`, nhưng DTO chỉ khai báo `price` gồm `amount` và `currency`.
4. Các trường JSON khác được cho phép bỏ qua nhờ `@JsonIgnoreProperties(ignoreUnknown = true)`.
5. Thiếu `price`, `amount` hoặc `currency` sẽ tạo lỗi ở consumer.
6. `404` là một trường hợp có xử lý riêng: chuyển thành `ProductNotFoundException`.

Tuy vậy, còn một câu hỏi: consumer **dùng** `Money` như thế nào? Cần đọc caller.

### 2.2. Lần tiếp đến logic nghiệp vụ

```java
final class CheckoutPricingService {
    private final CatalogPriceClient catalog;

    CheckoutPricingService(CatalogPriceClient catalog) {
        this.catalog = catalog;
    }

    BigDecimal subtotal(String sku, int quantity) {
        Money money = catalog.priceFor(sku);

        if (!"VND".equals(money.currency())) {
            throw new UnsupportedCurrencyException();
        }
        return money.amount().multiply(
            BigDecimal.valueOf(quantity));
    }
}
```

Nhìn thêm caller, ta phát hiện một phụ thuộc mà chỉ đọc DTO có thể bỏ sót: `currency` **phải là `VND`**, không đơn thuần là một chuỗi bất kỳ. Ngược lại, `sku`, `name`, `stock` và `lastUpdatedAt` trong response hiện tại không được code path này đọc.

Từ đó, hợp đồng thành công của checkout với catalog cần bảo vệ:

- Request `GET /api/products/SKU-42` và header `Accept: application/json`.
- Response có status `200`, body JSON chứa đối tượng `price`.
- `price.amount` là số theo định dạng mà Jackson đọc được thành `BigDecimal`.
- `price.currency` có giá trị `VND` đối với luồng checkout này.
- Trường thiếu hoặc `null` tại các vị trí bắt buộc không được chấp nhận.

Hợp đồng không cần bắt provider trả tên sản phẩm, thông tin kho, phân loại hay dấu thời gian nếu luồng checkout không phụ thuộc vào chúng.

## 3. Quy trình truy vết từ mã nguồn đến yêu cầu hợp đồng

### Bước 1 — Xác định ranh giới, tên và chiều giao tiếp

Trước hết xác định ai **gửi yêu cầu** và ai **cung cấp kết quả**. Đừng suy luận vai trò chỉ từ tên repository: một service có thể là consumer khi gọi catalog, đồng thời là provider đối với frontend.

Ghi rõ:

- Consumer: `checkout-service`.
- Provider: `catalog-service`.
- Kịch bản: tính giá cho một dòng hàng khi đặt hàng.
- Điểm gọi: `CheckoutPricingService.subtotal()` → `CatalogPriceClient.priceFor()`.
- Cơ chế: HTTP request/response.

Ở hệ thống có nhiều tầng, hãy lần chuỗi gọi từ nghiệp vụ đến client cuối cùng gửi qua mạng. Các điểm thường đáng xem gồm `RestClient`, `WebClient`, `RestTemplate`, OpenFeign (`@FeignClient`), HTTP interface (`@GetExchange`), adapter/gateway tự xây dựng và các filter/interceptor liên quan.

### Bước 2 — Đọc request được tạo **trong lúc chạy**

Xác định đầy đủ những gì client gửi, kể cả phần nằm ngoài phương thức gọi:

| Thành phần | Cách truy vết | Khi nào đưa vào hợp đồng |
|---|---|---|
| Method và path | `get()`, `post()`, `@GetMapping`, `@GetExchange`, URI builder | Gần như luôn cần vì xác định tương tác |
| Path/query parameter | Biến truyền vào template URI, tham số mặc định và điều kiện dựng query | Khi consumer thực sự gửi hoặc phụ thuộc vào chúng |
| Request body | DTO outbound và cấu hình Jackson/serializer | Các trường mà provider cần để xử lý request |
| Header nghiệp vụ | `Accept`, `Content-Type`, locale, tenant, API version, điều kiện truy cập | Khi tác động đến phản hồi hoặc tính hợp lệ của request |
| Header hạ tầng | Trace ID, correlation ID thay đổi mỗi lần gọi | Thường không khóa giá trị cố định; chỉ kiểm tra nếu có ý nghĩa giao tiếp |

Chẳng hạn URI `/api/products/{sku}` chứa một biến path nhưng khi test với SKU-42, Pact sẽ mô tả request quan sát được là `/api/products/SKU-42`. Một interaction khác có thể cần query như `?market=VN` nếu chính market làm thay đổi giá hoặc cách xử lý.

Cẩn thận với các lớp cấu hình: một `RestClient` interceptor có thể thêm `X-Tenant-Id`; một Feign configuration có thể thêm locale; `Content-Type` đôi khi do serializer đặt. Nếu chỉ đọc một phương thức, ta có thể bỏ sót header hoặc body thực tế.

### Bước 3 — Theo luồng dữ liệu response đến nơi sử dụng

Bắt đầu từ DTO phản hồi, sau đó truy vết getter, mapping, validation và quyết định nghiệp vụ.

| Trường trong response | Consumer làm gì? | Phần cần bảo vệ |
|---|---|---|
| `sku` | Không đọc từ response | Không bắt buộc trong pact của luồng này |
| `name` | Không đọc | Không bắt buộc |
| `price.amount` | `BigDecimal` nhân với số lượng | Có mặt, khác `null`, là JSON number |
| `price.currency` | So sánh bằng `"VND"` | Có mặt và khớp chính xác `VND` |
| `stock.quantity` | Không đọc | Không bắt buộc |
| `lastUpdatedAt` | Không đọc | Không bắt buộc |

Để đánh giá một trường, trả lời đồng thời ba câu hỏi:

1. **Nó có được đọc không?** Có thể là đọc trực tiếp, qua mapper, validator hoặc thư viện.
2. **Điều gì xảy ra nếu thay đổi hoặc thiếu?** Parse lỗi, exception, tính sai kết quả hay hoàn toàn không ảnh hưởng?
3. **Tính chất nào quan trọng?** Sự hiện diện, kiểu, giá trị chính xác, định dạng, số phần tử, thứ tự hay quan hệ với trường khác?

Cần kiểm tra cấu hình deserialization. Nếu DTO được cấu hình từ chối trường không biết, ngay cả `name` không được dùng trong logic vẫn có thể ảnh hưởng cách parse response. Ở ví dụ này, annotation `ignoreUnknown = true` xác nhận những trường phụ có thể được bỏ qua.

**Phân biệt dữ liệu có trong DTO với dữ liệu được nghiệp vụ sử dụng.** DTO có thể chứa nhiều trường do tái sử dụng hoặc thiết kế từ trước; một hợp đồng tốt phản ánh phụ thuộc thực tế và hành vi của parser, không sao chép mọi property của lớp.

### Bước 4 — Xác định các nhánh status và lỗi mà consumer xử lý

Luồng thành công chưa đủ nếu consumer có xử lý riêng cho thất bại.

Trong ví dụ:

- `200`: nhận dữ liệu và tính giá.
- `404`: chuyển thành `ProductNotFoundException`, để checkout báo dòng hàng không hợp lệ.
- Response thiếu `price` hoặc thiếu trường bắt buộc: ném `InvalidCatalogResponseException`.

Do vậy, ngoài interaction `200`, cần xem xét một interaction `404` để kiểm tra hành vi mà consumer thực sự dựa vào. Nếu code không phân nhánh theo nội dung body của `404`, không nên bắt provider gửi một thông điệp lỗi cố định.

Với `401`, `409`, `429`, `503` hoặc timeout, chỉ bổ sung interaction khi consumer có hành vi quan trọng cần bảo vệ, chẳng hạn retry theo `Retry-After`, phân loại lỗi nghiệp vụ hoặc fallback. Không phải mọi lỗi hạ tầng đều được biểu diễn dễ dàng bằng một HTTP Pact interaction; timeout và circuit breaker vẫn cần test riêng của consumer.

### Bước 5 — Chuyển bằng chứng thành danh sách interaction

Một bảng kiểm kê trước khi viết Pact giúp cả nhóm đối chiếu code path với hợp đồng:

| ID | Kịch bản | Request | Response tối thiểu | Hành vi consumer |
|---|---|---|---|---|
| C1 | SKU-42 có giá VND | `GET /api/products/SKU-42` | `200` + `price.amount` number + `price.currency="VND"` | Tính tổng tiền |
| C2 | SKU không tồn tại | `GET /api/products/SKU-NOPE` | `404` | Chuyển thành `ProductNotFoundException` |
| C3 *(nếu phát sinh)* | API có phiên bản theo market | Request có query `market=VN` | Body theo thị trường | Chọn cách xử lý theo market |

C3 chỉ nên được tạo nếu thực tế có client gửi query và nghiệp vụ cần tương tác đó. Đây là nguyên tắc quan trọng: **mỗi interaction phải có bằng chứng từ một hành vi thật của consumer**.

Một interaction là một cặp kỳ vọng request/response cho một kịch bản; không nhất thiết mỗi endpoint chỉ có một interaction. Cùng một endpoint có thể có nhiều trường hợp khác nhau vì status, loại dữ liệu hoặc trạng thái nghiệp vụ khác nhau.

## 4. Biến phần đã xác định thành Pact của consumer

Sau khi biết mã dùng gì, ta mới viết kỳ vọng. Ví dụ Pact JVM/JUnit 5 dưới đây minh họa tương tác `C1`; import và cấu hình dependency được lược bỏ để nhấn vào cấu trúc hợp đồng.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-service")
class CatalogPriceContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider pact) {
        return pact
            .given("SKU-42 has an active VND price")
            .uponReceiving("checkout requests SKU-42 price")
            .path("/api/products/SKU-42")
            .method("GET")
            .headers("Accept", "application/json")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(
                new PactDslJsonBody()
                    .object("price")
                        .decimalType("amount", 129000.00)
                        .stringValue("currency", "VND")
                    .closeObject()
            )
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void readsPriceThroughProductionAdapter(MockServer server) {
        RestClient http = RestClient.builder()
            .baseUrl(server.getUrl())
            .build();

        CatalogPriceClient client = new CatalogPriceClient(http);
        Money actual = client.priceFor("SKU-42");

        assertEquals(
            0,
            actual.amount().compareTo(new BigDecimal("129000"))
        );
        assertEquals("VND", actual.currency());
    }
}
```

Đây là ví dụ cần điều chỉnh import, API tương ứng với phiên bản Pact JVM và cách khởi tạo bean tại dự án. Phần quan trọng về thiết kế:

- Test gọi `CatalogPriceClient.priceFor()` — chính adapter dùng trong production — để kiểm tra request thực sự được tạo và response thực sự được đọc.
- Pact mock server ghi nhận tương tác theo hợp đồng rồi trả về JSON đã khai báo.
- `decimalType("amount", ...)` mô tả yêu cầu kiểu số thập phân; không buộc provider luôn phải trả đúng giá ví dụ nếu giá có thể thay đổi.
- `stringValue("currency", "VND")` phù hợp với nhánh nghiệp vụ chỉ chấp nhận VND.
- Không có `name`, `category`, `stock` hoặc `lastUpdatedAt` trong body pact vì consumer không cần chúng.

**Không nhầm giữa dữ liệu mẫu và quy tắc so khớp.** Giá trị `129000.00` trong `decimalType` là ví dụ để tạo response cho mock, còn rule kiểm tra kiểu dữ liệu. Ngược lại, `VND` là giá trị chính xác mà nghiệp vụ hiện phụ thuộc. Nếu consumer sau này hỗ trợ nhiều đơn vị tiền, phải xét lại logic và matcher cho phù hợp.

### 4.1. Kiểm tra nhánh không tìm thấy sản phẩm

Interaction `C2` có thể viết riêng:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact missingProduct(PactDslWithProvider pact) {
    return pact
        .given("SKU-NOPE does not exist")
        .uponReceiving("checkout requests an unknown SKU")
        .path("/api/products/SKU-NOPE")
        .method("GET")
        .headers("Accept", "application/json")
        .willRespondWith()
        .status(404)
        .toPact();
}

@Test
@PactTestFor(pactMethod = "missingProduct")
void mapsNotFoundToDomainException(MockServer server) {
    RestClient http = RestClient.builder()
        .baseUrl(server.getUrl())
        .build();

    CatalogPriceClient client = new CatalogPriceClient(http);

    assertThrows(
        ProductNotFoundException.class,
        () -> client.priceFor("SKU-NOPE")
    );
}
```

Hai phương thức này được đặt **trong cùng lớp test minh họa** với cấu hình Pact ở phần trước. Chúng cố ý không yêu cầu body lỗi vì adapter chỉ cần status `404`. Nếu consumer về sau hiển thị `error.code` hoặc `error.message` từ provider, lúc đó mới cần mở rộng hợp đồng theo phần dữ liệu mới được dùng.

### 4.2. Vì sao không nên chỉ gọi HTTP thủ công trong Pact test?

Một test dựng request `GET` trực tiếp bằng `HttpClient` rồi assert JSON có thể tạo pact hợp lệ nhưng không chứng minh adapter của checkout thực sự tương thích. Chẳng hạn, adapter đã đổi path thành `/api/v2/products/{sku}` mà test Pact vẫn gọi `/api/products/{sku}`, consumer test sẽ tiếp tục xanh sai kỳ vọng.

Vì vậy, nên gọi **mã tích hợp thật** qua adapter, Feign client hoặc HTTP interface đang được ứng dụng dùng. Chỉ cô lập endpoint bằng cách hướng base URL của client đến Pact mock server; còn logic dựng request, parse response và mapping exception nên vẫn đi qua code production.

## 5. Chọn matcher: đủ rõ để bắt lỗi, đủ linh hoạt để không làm vỡ hợp đồng vô cớ

Không có một mức so khớp tối ưu cho mọi trường. Quyết định dựa trên tác động của thay đổi đối với consumer.

| Dạng phụ thuộc | Cách thể hiện | Ví dụ |
|---|---|---|
| Giá trị cố định có ý nghĩa | Khớp giá trị chính xác | `currency == "VND"` nếu consumer chỉ hỗ trợ VND |
| Quan trọng về kiểu dữ liệu | Type matcher | `price.amount` là number |
| Có quy ước định dạng | Regex hoặc định dạng đã thỏa thuận | Mã bưu chính, ISO date nếu parser phụ thuộc định dạng |
| Bắt buộc phải có | Trường xuất hiện trong cấu trúc contract | `price`, `price.amount`, `price.currency` |
| Tùy chọn và có nhánh xử lý | Tương tác cho cả trường hợp có/không có nếu cần | `discountCode` tùy chọn |
| Danh sách có ý nghĩa | Matcher phần tử và ràng buộc độ dài hợp lý | Ít nhất một item nếu mã consumer yêu cầu |
| Thứ tự có ý nghĩa | Kiểm tra thứ tự khi consumer phụ thuộc | Danh sách ưu tiên được consumer dùng trực tiếp |

Ví dụ, một consumer gọi `products.get(0)` để chọn sản phẩm ưu tiên sẽ phụ thuộc vào danh sách **không rỗng** và có thể phụ thuộc vào thứ tự. Một consumer chỉ duyệt từng phần tử và tính tổng có thể không cần khóa thứ tự.

Với trường ngày giờ, việc consumer chỉ hiển thị chuỗi khác với việc consumer parse bằng một formatter nghiêm ngặt. Matcher phải phản ánh hành vi đó. Với enum, nếu consumer có `switch` chỉ chấp nhận `ACTIVE` và `INACTIVE`, đừng dùng matcher cho phép tùy ý mọi chuỗi.

**Không thay mọi giá trị cố định bằng type matcher.** Làm như vậy giúp test ít thất bại nhưng có thể đánh mất khả năng phát hiện thay đổi phá vỡ nghiệp vụ.

## 6. Phân biệt request bắt buộc và những chi tiết tình cờ

Đôi khi request chứa thông tin cần thiết cho hành vi provider nhưng được điền tự động ở tầng hạ tầng. Cần xem xét từng loại:

**Header xác thực và phân quyền.** Nếu client gửi `Authorization`, contract cần ghi nhận điều kiện truy cập thực tế, nhưng không sao chép token bí mật hoặc token có hạn sử dụng vào pact. Trong provider verification, có thể dùng token kiểm thử hợp lệ hoặc cơ chế auth test được nhóm thống nhất.

**Header tenant hoặc locale.** Nếu `X-Tenant-Id` hoặc `Accept-Language` làm thay đổi dữ liệu trả về, nó là một phần của giao tiếp. Cần bảo vệ giá trị hoặc mẫu có ý nghĩa.

**Trace ID và request ID.** Nếu chỉ phục vụ observability, giá trị thường thay đổi cho mỗi request và hiếm khi cần cố định trong pact. Chỉ kiểm tra định dạng hoặc sự tồn tại khi consumer/provider thật sự dựa vào chúng.

**Query parameter mặc định.** Một client có thể luôn gửi `?includeInactive=false` thông qua builder chung. Phải ghi nhận request như client thực gửi, rồi đánh giá query có quan trọng để provider chấp nhận request không. Không suy từ tài liệu API rằng parameter “có thể bỏ qua” trong khi code đang gửi nó.

**Body tùy chọn và `null`.** Một trường vắng mặt không tự động tương đương với trường có giá trị `null`. Jackson, validation và provider có thể phân biệt hai trường hợp. Hãy đưa trường hợp thực sự gửi hoặc xử lý vào interaction phù hợp.

## 7. Đối chiếu hành vi consumer với thay đổi ở provider

Sau khi thu hẹp hợp đồng, ta có thể dự đoán chính xác hơn rủi ro thay đổi. Với `checkout-service` trong ví dụ:

| Provider thay đổi | Hợp đồng hiện tại | Kết quả mong đợi |
|---|---|---|
| Đổi `name` thành `displayName` | Không phụ thuộc tên | Hợp đồng thành công vẫn có thể qua |
| Bỏ `stock.quantity` | Không dùng thông tin kho | Hợp đồng thành công vẫn có thể qua |
| Đổi `price.amount` sang chuỗi `"129000"` | Consumer dùng `BigDecimal` từ JSON number; pact yêu cầu kiểu số | Provider verification thất bại theo matcher |
| Đổi `price` thành `pricing` | Consumer đọc `price` | Provider verification thất bại vì thiếu cấu trúc |
| Trả `USD` thay `VND` | Logic checkout từ chối tiền tệ khác | Provider verification thất bại nếu ràng buộc đúng `VND` |
| Đổi mã không tồn tại từ `404` sang `200` với body lỗi | Consumer xử lý `404` riêng | Interaction `C2` thất bại |
| Thêm trường `promotion` | Consumer bỏ qua unknown field | Không cần đổi pact của luồng này |

Bảng trên là suy luận từ mã **đã đọc** của consumer và rule pact **đã chọn**. Một consumer khác, chẳng hạn `product-page-service`, có thể đọc `name` và `stock`; nó cần hợp đồng riêng với provider dù cùng gọi endpoint.

Đây cũng là lý do hợp đồng nên được gắn với **tên và phiên bản consumer cụ thể**. Tổng hợp một response lý tưởng cho toàn bộ hệ thống không thể thay thế việc mô tả nhu cầu của từng consumer.

## 8. Hợp đồng tối thiểu không đồng nghĩa với bỏ sót hành vi quan trọng

Khi cố giảm phạm vi, người viết có thể cắt quá nhiều. Ba câu hỏi sau giúp tránh bỏ sót:

### Có điều kiện nghiệp vụ nào không thể suy từ type không?

Trong ví dụ, `currency` là chuỗi nhưng consumer chỉ chấp nhận VND. Type matcher quá rộng. Với một trường `status`, `"PAID"` và `"CANCELLED"` đều là chuỗi nhưng tạo hành vi rất khác.

### Có dữ liệu nào được dùng qua mapper hoặc validator không?

Một DTO có thể được chuyển qua MapStruct, kiểm tra `@NotNull`, tính toán bằng stream hoặc chuyển sang object khác trước khi đến nghiệp vụ. Cần lần đến nơi có quyết định cuối cùng; không kết luận một trường “không dùng” chỉ vì nó không được đọc trực tiếp trong HTTP client.

### Có nhánh tương tác nào là một phần của chức năng không?

Nếu code phân biệt `200`, `404` và `409`, một hợp đồng chỉ có `200` là chưa đại diện đầy đủ cho hành vi tích hợp. Tuy vậy, không cần tạo mọi status code mà tài liệu provider liệt kê nếu consumer không có đường đi sử dụng tương ứng.

Ngoài ra, contract test không tự kiểm tra mọi bất biến nghiệp vụ. Ví dụ, `amount` phải lớn hơn hoặc bằng 0 có thể được kiểm tra bằng validation/unit test riêng hoặc bằng một quy tắc hợp đồng phù hợp nếu đó thật sự là điều kiện của giao tiếp. Không dùng một pact HTTP đơn giản để thay cho toàn bộ kiểm thử nghiệp vụ.

## 9. Thực hiện cùng đội provider và gắn vào vòng đời thay đổi

Việc xác định phần giao tiếp bắt đầu từ consumer, nhưng phải trao đổi được với provider để đối chiếu kỳ vọng và chuẩn bị dữ liệu xác minh.

Đối với mỗi interaction, hãy thống nhất:

1. **Tên trạng thái provider:** chẳng hạn `SKU-42 has an active VND price` hoặc `SKU-NOPE does not exist`. Tên mô tả trạng thái; provider chịu trách nhiệm triển khai setup dữ liệu.
2. **Kết quả có thể xác minh:** provider test chạy ứng dụng Spring thực, gửi request từ pact và kiểm tra response theo matcher.
3. **Nguồn dữ liệu độc lập:** provider state tạo dữ liệu phù hợp cho từng interaction, không phụ thuộc thứ tự test và không dùng dữ liệu production.
4. **Quy ước phiên bản:** Pact được publish với consumer version và verification với provider version có thể truy ngược build/commit.
5. **Quyết định triển khai:** pipeline có thể dùng Pact Broker và `can-i-deploy` để xem các phiên bản sắp triển khai có bằng chứng tương thích hay không.

Nếu dùng Spring Cloud Contract thay vì Pact, các kỳ vọng đã xác định vẫn hữu ích: hợp đồng mô tả đúng request và response cần thiết, sau đó có thể sinh provider test và stub cho consumer. Khác biệt công cụ không làm thay đổi nguyên tắc cốt lõi: **mô tả giao tiếp dựa trên mã và nhu cầu thực tế**.

Khi consumer không còn đọc một trường, việc bỏ ràng buộc có thể giúp provider tự do thay đổi. Nhưng trước khi bỏ, cần xác nhận mọi code path của consumer và mọi phiên bản còn được hỗ trợ đã ngừng phụ thuộc vào trường đó. Pact Broker và thông tin môi trường triển khai có thể hỗ trợ đánh giá việc thay đổi an toàn hơn.

## 10. Những sai lầm thường gặp khi xác định phạm vi giao tiếp

**Sao chép nguyên JSON từ Swagger/OpenAPI vào pact.** API spec mô tả khả năng của provider; nó không cho biết trường nào consumer đang dùng. Hãy bắt đầu từ call site và parser của consumer.

**Chỉ đọc interface HTTP client, bỏ qua caller.** Có thể bỏ lỡ điều kiện `currency == "VND"`, enum cần xử lý, hoặc quy tắc dựa vào `404`.

**Bỏ qua cấu hình serializer và interceptor.** Test có thể không thể hiện đúng field naming, null handling, base path, header và query thực sự gửi.

**Viết test gọi mock server bằng request thủ công khác mã production.** Test Pact tạo hợp đồng trông hợp lý nhưng không bảo vệ adapter đang chạy trong sản phẩm.

**Đặt matcher quá thoáng.** Dùng `stringType` cho trường chỉ chấp nhận một số giá trị có thể để lọt thay đổi phá vỡ.

**Đặt matcher quá chặt.** Khóa tên, timestamp, ID sinh động hoặc toàn bộ array khi consumer không phụ thuộc gây lỗi giả và làm khó thay đổi tương thích.

**Dựa vào một bản build duy nhất để xác định tất cả consumer.** Các phiên bản còn chạy có thể vẫn phụ thuộc vào trường đã xóa trong bản mới. Cần biết phiên bản và môi trường còn được hỗ trợ.

**Bỏ quên các trạng thái lỗi được xử lý riêng.** Một hợp đồng chỉ có `200` không bảo vệ luồng consumer xử lý sản phẩm không tồn tại bằng `404`.

## 11. Bài thực hành: tự rút hợp đồng từ mã

Giả sử provider trả về:

```json
{
  "customerId": "CUS-123",
  "fullName": "An",
  "tier": "GOLD",
  "rewardPoints": 500,
  "avatarUrl": "/images/123.png"
}
```

Consumer gọi `GET /api/customers/CUS-123` và có đoạn mã:

```java
CustomerDto customer = customerClient.get("CUS-123");

if ("GOLD".equals(customer.tier())) {
    shippingFee = BigDecimal.ZERO;
}
```

Giả sử DTO/parser chấp nhận các trường JSON không biết, hãy phân tích:

1. Method, path, header và status code nào consumer thực sự dùng?
2. Trong các trường của response, trường nào phải xuất hiện?
3. `tier` nên dùng `stringType` hay matcher theo giá trị chính xác cho kịch bản miễn phí vận chuyển?
4. Nếu provider đổi `avatarUrl` hoặc `rewardPoints`, luồng này có bị ảnh hưởng không?
5. Nếu `get()` xử lý `404` bằng cách hủy đặt hàng, cần thêm interaction nào?

**Gợi ý đáp án:** method và path đã xác định là `GET /api/customers/CUS-123`. Header và status phải kiểm tra tiếp từ HTTP client vì đoạn code gọi này chưa đủ bằng chứng. Trường `tier` là phụ thuộc trực tiếp; kịch bản khách `GOLD` cần thể hiện giá trị `GOLD` để bảo vệ nhánh miễn phí vận chuyển. Những trường như `avatarUrl`, `rewardPoints`, `fullName` chưa có bằng chứng được dùng trong đoạn mã đã cho. Nếu `404` kích hoạt hành vi nghiệp vụ cụ thể, thêm interaction tương ứng và kiểm tra consumer xử lý qua client thật.

## 12. Checklist trước khi chuyển sang viết contract test

- [ ] Đã xác định đúng consumer, provider, kịch bản nghiệp vụ và call site.
- [ ] Đã lần qua adapter HTTP, request builder, interceptor, serializer và caller.
- [ ] Đã ghi method/path/query/header/body thực sự gửi; loại bỏ giả định chỉ dựa vào API spec.
- [ ] Đã ghi các trường response được dùng, kể cả qua mapper, validation và nhánh điều kiện.
- [ ] Đã phân biệt trường bắt buộc, tùy chọn, `null`, kiểu dữ liệu và giá trị có ý nghĩa nghiệp vụ.
- [ ] Đã xác định status và nhánh lỗi mà consumer xử lý theo cách riêng.
- [ ] Đã lập danh sách interaction có tên, request, response tối thiểu và provider state.
- [ ] Đã chọn matcher theo phụ thuộc thực tế, tránh quá chặt hoặc quá thoáng.
- [ ] Đã bảo đảm consumer test sẽ gọi adapter sản xuất, không lặp lại request bằng mã test riêng.
- [ ] Đã trao đổi các tình huống cần xác minh với provider và cách cô lập dữ liệu.
- [ ] Đã xem xét các phiên bản consumer còn chạy trước khi nới lỏng hoặc loại bỏ ràng buộc.

Kết quả mong đợi của bước thiết kế này là **một danh sách ngắn, có bằng chứng từ mã nguồn, về các tương tác mà consumer thật sự cần**. Khi danh sách đó được chuyển thành Pact hoặc Spring Cloud Contract và được xác minh với provider, contract test mới phát hiện đúng thay đổi có khả năng phá vỡ tích hợp mà vẫn cho phép API phát triển độc lập.
