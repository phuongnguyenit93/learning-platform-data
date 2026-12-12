# Naming strategy, content negotiation và encoding

Một API có thể hoạt động đúng khi lập trình viên gọi trực tiếp Java service, nhưng thất bại sau khi dữ liệu đi qua HTTP: client gửi `customer_name` còn Java DTO chờ `customerName`, server trả JSON dù client chỉ chấp nhận XML, hoặc chuỗi `"Đặng Thị Ánh"` bị hỏng dấu khi chuyển giữa request, response và database. Đó là những **lỗi hợp đồng dữ liệu tại ranh giới tích hợp**, không nhất thiết là lỗi của thuật toán nghiệp vụ.

Trong chương **Dữ liệu và hợp đồng** thuộc học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, bài này kết hợp ba khía cạnh phải được thiết kế và kiểm thử cùng nhau:

1. **Naming strategy:** quy ước tên trường trong hợp đồng JSON và cách chúng ánh xạ với Java model, database column hoặc dữ liệu hệ thống khác.
2. **Content negotiation:** cách client và server thỏa thuận kiểu dữ liệu request/response bằng `Content-Type`, `Accept`, media type, wildcard và quality factor.
3. **Encoding:** cách các ký tự Unicode, JSON bytes, URL path, query và form parameters được mã hóa, giải mã và bảo toàn qua các tầng.

Học phần tập trung vào kiểm thử tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture và transaction trong CI. Vì vậy, bài viết không chỉ mô tả annotation của Jackson/Spring MVC mà còn đưa ra **các assertion ở đúng ranh giới**: HTTP request → DTO → service → database → HTTP response.

## 1. Ba lớp hợp đồng nằm trên cùng một đường đi

Xét API tạo đơn hàng với request body:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{
  "customer_name": "Nguyễn Thị Ánh",
  "product_code": "sach-tieng-viet",
  "quantity": 2
}
```

Server trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/9f15d2c3-0713-4dcf-8ce0-601f45987f0b

{
  "order_id": "9f15d2c3-0713-4dcf-8ce0-601f45987f0b",
  "customer_name": "Nguyễn Thị Ánh",
  "product_code": "sach-tieng-viet",
  "quantity": 2
}
```

Khi một request đi qua hệ thống:

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> HEADERS["Method / URI / headers"]
    HEADERS --> MVC["Spring MVC routing"]
    MVC --> CONVERTER["Jackson JSON converter"]
    CONVERTER --> DTO["Java DTO: customerName"]
    DTO --> SERVICE["OrderService"]
    SERVICE --> REPO["Repository / SQL"]
    REPO --> PG[("PostgreSQL: customer_name")]
    SERVICE --> RESPONSE["Response DTO"]
    RESPONSE --> JSON["JSON serialization + UTF-8"]
    JSON --> CLIENT
```

| Lớp | Giá trị minh họa | Contract cần bảo vệ |
|---|---|---|
| HTTP request media type | `Content-Type: application/json` | Server biết cách đọc body gửi tới |
| HTTP response preference | `Accept: application/json` | Server có representation client chấp nhận |
| JSON field name | `customer_name` | Client/server thống nhất tên public |
| Java property | `customerName` | Code ứng dụng giữ cách đặt tên nội bộ phù hợp |
| Database column | `customer_name` | ORM/SQL ánh xạ đúng cột đã migration |
| Unicode text | `Nguyễn Thị Ánh` | Giá trị ký tự được giữ nguyên theo contract |
| Resource URI | `/api/v1/orders/{uuid}` | ID/path được encode và decode đúng quy định |

**Phân biệt quan trọng:** giống nhau về mặt ký tự không làm các tầng trở thành một. Việc JSON và database cùng dùng `customer_name` là một lựa chọn; chúng có **hợp đồng riêng**, vòng đời riêng và cơ chế ánh xạ riêng.

## 2. Naming strategy: tên trường trên wire là một phần API contract

**Naming strategy** quyết định cách tên property trong ngôn ngữ lập trình được biểu diễn ở representation bên ngoài.

| Java property | camelCase JSON | snake_case JSON | kebab-case JSON |
|---|---|---|---|
| `customerName` | `customerName` | `customer_name` | `customer-name` |
| `orderId` | `orderId` | `order_id` | `order-id` |
| `createdAt` | `createdAt` | `created_at` | `created-at` |
| `productCode` | `productCode` | `product_code` | `product-code` |

Các cách này đều có thể hợp lệ nếu client và server thống nhất. Không có quy tắc rằng REST API **luôn phải** dùng snake_case, hay Java field name **phải trùng** JSON field name.

Một số nguyên tắc:

- Chọn convention nhất quán cho public API, ưu tiên theo quy ước hệ sinh thái và hợp đồng đã công bố.
- Giữ logic nghiệp vụ độc lập với tên wire-format; dùng DTO/mapper khi cần.
- Không đổi `customer_name` thành `customerName` chỉ vì refactor tên Java property.
- Kiểm cả **serialization** (Java → JSON) và **deserialization** (JSON → Java).
- Nếu hỗ trợ hai tên trong giai đoạn chuyển đổi, phải định nghĩa rõ thời hạn và hành vi khi client gửi cả hai.
- Không áp dụng cùng lúc những cấu hình naming trái nhau ở nhiều tầng mà không biết mức ưu tiên.

### 2.1. JSON field names có phân biệt chữ hoa/chữ thường

`customer_name`, `Customer_Name`, `customerName` và `CUSTOMER_NAME` là những key JSON khác nhau về mặt biểu diễn. Jackson có thể được cấu hình với các feature chấp nhận tên không phân biệt case, nhưng **không nên dựa vào cấu hình đó nếu API contract yêu cầu tên chính xác**.

Test cần xác nhận tên chính thức được phát trong response. Nếu contract chỉ cho phép `customer_name`, hãy chủ động quyết định liệu request dùng `customerName` bị từ chối, bị bỏ qua hay được chấp nhận như alias.

### 2.2. Naming strategy không giải quyết vấn đề validation

Một JSON có tên trường đúng vẫn có thể mang giá trị sai:

```json
{
  "customer_name": "",
  "product_code": "book-01",
  "quantity": 0
}
```

Naming chỉ giúp mapper tìm đúng trường. Để chặn chuỗi rỗng hoặc số lượng không hợp lệ, cần schema/Bean Validation hoặc business validation phù hợp.

Ngược lại, một field bị đặt sai tên có thể trở thành `null` trong DTO; nếu thiếu validation, request có thể đi sâu vào service và gây lỗi bất thường. Vì vậy test naming phải đi cùng test **required field**, **null** và **unknown property**.

## 3. Cấu hình Jackson theo DTO bằng `@JsonNaming`

Với Spring Boot 3.x/Spring MVC/Jackson phiên bản tương thích, có thể dùng `PropertyNamingStrategies.SnakeCaseStrategy`.

Ví dụ DTO request (đặt trong file Java riêng phù hợp):

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record CreateOrderRequest(
    @NotBlank String customerName,
    @NotBlank String productCode,
    @NotNull @Min(1) Integer quantity
) {}
```

DTO response:

```java
import java.util.UUID;

import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record OrderResponse(
    UUID orderId,
    String customerName,
    String productCode,
    int quantity
) {}
```

Tương ứng:

```text
JSON request                      Java record
-----------------------------------------------
customer_name    ------------->  customerName
product_code     ------------->  productCode
quantity         ------------->  quantity

Java response                     JSON response
-----------------------------------------------
orderId          ------------->  order_id
customerName     ------------->  customer_name
productCode      ------------->  product_code
quantity         ------------->  quantity
```

`@JsonNaming` giúp quy ước hiển thị ở từng DTO rõ ràng. Nếu chỉ một số public API cần snake_case còn các phần khác dùng camelCase, đây thường là cách cục bộ dễ kiểm soát hơn việc đổi toàn bộ `ObjectMapper`.

### 3.1. Cấu hình toàn ứng dụng qua Spring Boot

Nếu toàn bộ JSON HTTP API cùng một convention, có thể cấu hình:

```yaml
# Ví dụ application.yml của dự án Spring Boot tương thích.
spring:
  jackson:
    property-naming-strategy: SNAKE_CASE
```

Khi sử dụng convention toàn cục:

- Kiểm implementation/phiên bản Spring Boot đang dùng property trên.
- Đánh giá ảnh hưởng đến mọi DTO được serialize/deserialize bởi mapper đó, không chỉ một endpoint.
- Kiểm các client, event payload, cache serialization hoặc adapter đang sử dụng cùng `ObjectMapper`.
- Không vô tình thay tên field của external contract vốn đang dùng camelCase.
- Phân biệt field names với naming strategy của ORM/database.

**Đừng vừa đặt global SNAKE_CASE vừa thêm annotation cấu hình naming khác nhau một cách tùy tiện.** Cần một quy ước có chủ sở hữu, ngoại lệ rõ ràng và test cho ngoại lệ đó.

### 3.2. `@JsonProperty` dành cho tên field tường minh

Với một field đặc biệt không tuân thủ convention:

```java
public record ExternalOrderResponse(
    @JsonProperty("external_id") String partnerOrderId,
    @JsonProperty("created_at") String createdAt
) {}
```

`@JsonProperty` khai báo tên JSON công khai cho property đó. Điều này hữu ích khi contract của đối tác đã cố định từ trước. Nhưng nếu mọi field đều viết annotation lặp lại một naming strategy chung, code có thể khó bảo trì hơn cần thiết.

### 3.3. `@JsonAlias` để hỗ trợ input cũ có kiểm soát

Nếu API đang di chuyển từ camelCase sang snake_case:

```java
@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public record CreateOrderRequest(
    @JsonAlias("customerName")
    String customerName,
    String productCode,
    Integer quantity
) {}
```

`@JsonAlias` cho phép nhận một số tên thay thế khi **deserialization**; nó không tự khiến response phát đồng thời cả hai tên. Với ví dụ trên, tên chính thức để serialize vẫn được quyết định bởi naming strategy/annotation chính thức.

Cần định nghĩa:

- Tên nào là canonical trong response?
- Các alias được chấp nhận trong bao lâu?
- Nếu request có **cả** `customer_name` và `customerName` nhưng giá trị khác nhau, server xử lý thế nào?
- Có theo dõi việc client vẫn dùng tên cũ không?
- Khi nào gỡ hỗ trợ alias?

Không dựa vào thứ tự JSON properties để giải quyết xung đột tên theo cách tình cờ; nếu trường hợp hai tên đồng thời quan trọng, hãy có validation/decoder policy tường minh.

## 4. Test naming ở hai tầng khác nhau

Không cần dựng cả PostgreSQL để kiểm mọi chi tiết Jackson. Có thể tách:

1. **Serializer/DTO test:** dùng `ObjectMapper` hoặc `@JsonTest` để kiểm JSON field names, values, aliases và unknown field policy.
2. **HTTP integration test:** dùng `MockMvc`/`WebTestClient` để bảo đảm Spring thật sự sử dụng converter/configuration đó khi xử lý request/response.

### 4.1. Test serializer độc lập

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderJsonContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseUsesSnakeCasePropertyNames() throws Exception {
        OrderResponse response = new OrderResponse(
            UUID.fromString("9f15d2c3-0713-4dcf-8ce0-601f45987f0b"),
            "Nguyễn Thị Ánh",
            "sach-tieng-viet",
            2
        );

        JsonNode json = mapper.readTree(
            mapper.writeValueAsString(response)
        );

        assertThat(json.has("order_id")).isTrue();
        assertThat(json.has("orderId")).isFalse();
        assertThat(json.get("customer_name").asText())
            .isEqualTo("Nguyễn Thị Ánh");
        assertThat(json.get("product_code").asText())
            .isEqualTo("sach-tieng-viet");
    }
}
```

Đoạn code minh họa giả định `OrderResponse` có `@JsonNaming` như mục 3. Nếu DTO phụ thuộc Java time types hoặc module Jackson đặc biệt, `new ObjectMapper()` có thể **không tương đương** mapper do Spring Boot cấu hình. Khi cần kiểm cấu hình Boot thực tế, ưu tiên inject `ObjectMapper` từ `@JsonTest` hoặc application context, và kiểm module/date settings tương ứng.

### 4.2. Test cả chiều deserialization

```java
@Test
void requestReadsCanonicalSnakeCaseNames() throws Exception {
    String json = """
        {
          "customer_name": "Đặng Thị Ánh",
          "product_code": "ca-phe",
          "quantity": 2
        }
        """;

    CreateOrderRequest request =
        mapper.readValue(json, CreateOrderRequest.class);

    assertThat(request.customerName())
        .isEqualTo("Đặng Thị Ánh");
    assertThat(request.productCode()).isEqualTo("ca-phe");
    assertThat(request.quantity()).isEqualTo(2);
}
```

Kiểm đọc/ghi ở unit serializer giúp khoanh vùng lỗi mapper. Nhưng nó chưa chứng minh route `POST /api/v1/orders` có `consumes` đúng, header request được xử lý đúng hoặc validation thật sự chạy.

## 5. Naming ở database là một hợp đồng khác

Một entity JPA có thể dùng Java camelCase và cột SQL snake_case:

```java
@Entity
@Table(name = "purchase_orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "customer_name", nullable = false)
    private String customerName;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    // Constructor, getters, setters...
}
```

Spring Data JPA/Hibernate có khái niệm **implicit naming strategy** và **physical naming strategy** để quyết định table/column names nếu không khai báo tường minh. Cách cấu hình cụ thể phụ thuộc Spring Boot/Hibernate version.

| Thành phần | Cơ chế ảnh hưởng naming |
|---|---|
| JSON property | Jackson `@JsonNaming`, `@JsonProperty`, global `ObjectMapper` |
| Java DTO | Tên record component/field/getter |
| Java entity | Tên thuộc tính được JPA/Hibernate map |
| Database table/column | `@Table`, `@Column`, naming strategies của ORM và migrations |
| Kafka event schema | JSON/Avro/Protobuf schema, serializer và contract riêng |
| External HTTP provider | Contract của provider, không nhất thiết giống API nội bộ |

**Không coi một test Jackson là bằng chứng Hibernate đã dùng đúng cột.** Nếu mục tiêu là API → PostgreSQL, cần chạy migration/ORM thật và đọc lại row qua database engine tương ứng.

Một lỗi phổ biến: refactor `OrderEntity.customerName` thành `buyerName` rồi để physical naming tự suy ra cột `buyer_name`, trong khi database migration vẫn dùng `customer_name`. Test serializer có thể xanh, còn test persistence mới phát hiện lỗi.

### 5.1. Đừng dùng entity JPA trực tiếp làm public JSON contract nếu không có lý do

Expose entity trực tiếp dễ dẫn đến:

- Tên field API đổi theo refactor entity.
- Lazy-loading/N+1 trong response serialization.
- Vô tình lộ internal fields như audit ID, credentials hoặc relationship.
- JSON cycle giữa các entity.
- Coupling giữa schema database, transaction và versioned HTTP API.

DTO tách biệt giúp naming và versioning của public contract được bảo vệ độc lập. Test mapper/service vẫn cần bảo đảm field được chuyển từ DTO sang entity đúng.

## 6. Content negotiation: `Content-Type` và `Accept` không cùng ý nghĩa

Hai header này thường bị nhầm:

- **`Content-Type` của request:** mô tả kiểu biểu diễn **body client đang gửi** để server chọn cơ chế đọc. Ví dụ `application/json`.
- **`Accept` của request:** mô tả kiểu response **client có thể chấp nhận**. Ví dụ `application/json` hoặc `application/problem+json` theo contract.
- **`Content-Type` của response:** xác định kiểu body server **thực sự trả**.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant M as Spring MVC / Converters
    participant S as Controller
    C->>M: POST /orders \n Content-Type: application/json \n Accept: application/json
    M->>M: Chọn route có consumes JSON
    M->>M: Deserialize JSON vào DTO
    M->>S: create(CreateOrderRequest)
    S-->>M: OrderResponse
    M->>M: Chọn representation chấp nhận được
    M-->>C: 201 / Content-Type: application/json / JSON body
```

Không phải client gửi `Content-Type: application/json` thì server buộc phải trả JSON nếu `Accept` không chấp nhận JSON. Ngược lại, `Accept: application/json` không tự khiến server đọc được body có `Content-Type: text/plain`.

### 6.1. Ví dụ HTTP đúng và sai

| Request | `Content-Type` | `Accept` | Kỳ vọng với endpoint chỉ nhận/trả JSON |
|---|---|---|---|
| POST JSON hợp lệ | `application/json` | `application/json` | Controller có thể xử lý |
| POST JSON, client nhận mọi loại | `application/json` | `*/*` | JSON có thể được trả |
| POST JSON, không gửi Accept | `application/json` | Không có | Thường JSON có thể được trả |
| POST text body | `text/plain` | `application/json` | Thường 415 |
| POST JSON, chỉ nhận XML | `application/json` | `application/xml` | Thường 406 |
| POST JSON với Accept JSON + XML | `application/json` | `application/xml, application/json` | JSON có thể được trả |
| GET không có body | Không cần request body Content-Type | `application/json` | Response JSON nếu endpoint hỗ trợ |
| POST malformed JSON | `application/json` | `application/json` | Thường 400 ở bước parse |

Đây là hành vi thường gặp khi không có custom exception handlers/converters. Kết quả thực tế cần được kiểm trong application context cùng cấu hình security và media type của project.

### 6.2. `consumes` khác `produces`

Ví dụ Spring MVC:

```java
@RestController
@RequestMapping(
    path = "/api/v1/orders",
    produces = MediaType.APPLICATION_JSON_VALUE
)
class OrderController {

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse response = service.create(request);

        return ResponseEntity
            .created(URI.create(
                "/api/v1/orders/" + response.orderId()
            ))
            .body(response);
    }
}
```

Ở đây:

- `@PostMapping(consumes = application/json)` ràng buộc loại request body mà route chấp nhận.
- `@RequestMapping(produces = application/json)` ràng buộc representation của response do handler hỗ trợ.
- `@RequestBody` dùng `HttpMessageConverter` (thường Jackson JSON converter) để parse.
- `@Valid` yêu cầu Bean Validation nếu validator thích hợp có trong cấu hình.
- `ResponseEntity.created(...)` tạo HTTP 201 và `Location`.

**`consumes` không phải validation của schema JSON.** Một request JSON sai cấu trúc vẫn có thể khớp route và chỉ bị từ chối ở bước deserialization/validation.

## 7. Quality factor, wildcard và lựa chọn representation

Client có thể gửi nhiều media ranges kèm mức ưu tiên:

```http
Accept: application/xml;q=0.8, application/json;q=0.6
```

Quality factor `q` có miền từ 0 tới 1; `q=0` biểu thị media range đó không được chấp nhận. Các wildcard như `application/*` hoặc `*/*` cho phép lớp media rộng hơn.

Ví dụ:

| Accept | Ý nghĩa khái quát |
|---|---|
| `application/json` | Chấp nhận JSON |
| `application/xml, application/json` | Chấp nhận XML và JSON (không nêu q tường minh) |
| `application/xml;q=0.9, application/json;q=0.3` | Ưu tiên XML hơn JSON, nhưng JSON vẫn chấp nhận |
| `application/json;q=0` | Không chấp nhận JSON trong ngữ cảnh media range đó |
| `application/*` | Chấp nhận những kiểu con phù hợp của application |
| `*/*` | Cho phép mọi media type được server hỗ trợ |

Nếu server **chỉ hỗ trợ JSON**, request ưu tiên XML nhưng vẫn cho phép JSON với `q > 0` có thể nhận JSON thành công. Đừng viết test kỳ vọng 406 chỉ vì JSON có `q` thấp hơn XML. Ngược lại, nếu server không có representation nào đáp ứng `Accept`, tình huống thông dụng là 406.

**Cẩn trọng:** thuật toán chọn representation thực tế còn xét độ đặc hiệu media range, tham số và cấu hình framework. Nếu API hỗ trợ nhiều định dạng, hãy viết một **ma trận contract có dữ liệu và kỳ vọng rõ**, không chỉ kiểm “Accept XML chọn XML” bằng cảm tính.

### 7.1. `Vary: Accept` khi cache nhiều representation

Nếu cùng một URL có thể trả nhiều dạng theo `Accept`, HTTP cache cần biết response thay đổi theo header nào. `Vary: Accept` là một cơ chế biểu thị điều đó.

Test có thể kiểm `Vary` nếu caching/content negotiation là một phần contract quan trọng. Tuy nhiên, đừng tự thêm hoặc đòi `Vary: Accept` cho mọi endpoint chỉ trả một representation; đánh giá theo thực tế cache strategy và loại response.

### 7.2. Versioning bằng media type: khi nào cần?

Một số API dùng media type có version riêng:

```http
Accept: application/vnd.example.order-v2+json
```

Đây là chiến lược versioning có thể lựa chọn, không bắt buộc cho REST. Nếu dự án dùng version trong URL `/api/v2`, không tự tạo thêm media type custom cho cùng nhu cầu.

Khi dùng media type `+json`, đừng giả định mọi handler có `produces = application/json` tự động đáp ứng mọi vendor JSON media type. Cần cấu hình converter, mapping và test thực tế.

## 8. Phân biệt lỗi 400, 406, 415 và lỗi nghiệp vụ

| Trường hợp | Tầng thường phát hiện | Trạng thái thường gặp |
|---|---|---|
| Body JSON sai cú pháp | HttpMessageConverter/Jackson | 400 |
| JSON đúng cú pháp nhưng sai kiểu dữ liệu | Jackson/coercion/conversion | 400 hoặc theo policy |
| JSON field bắt buộc bị thiếu | Validation/application contract | 400 hoặc 422 theo contract |
| Header Content-Type không phù hợp `consumes` | Route/media type matching | 415 |
| Header Accept không phù hợp `produces` | Route/media type matching | 406 |
| URL không có handler | Routing | 404 |
| Path có handler nhưng method sai | Routing | 405 |
| Dữ liệu nghiệp vụ trùng key | Service/database và error translation | Có thể 409 nếu contract định nghĩa |
| Lỗi database/messaging thật | Infrastructure/service error path | Mã 5xx/4xx theo policy, không che lỗi |

Khi lỗi xuất hiện, đừng chỉ assert `status().is4xxClientError()`. Cần assert trạng thái cụ thể và mã lỗi công khai nếu application có error schema. Một test kỳ vọng 400 vì JSON invalid nhưng thực tế nhận 401 từ Spring Security **không chứng minh parser đã chạy**.

### 8.1. Error representation cũng cần negotiation

Spring có thể dùng `ProblemDetail` và media type `application/problem+json` trong một số cấu hình, hoặc response JSON tùy biến từ `@RestControllerAdvice`. Tên field, status và Content-Type của response lỗi phải được kiểm **theo error contract thực sự**, không mặc định chúng luôn giống response thành công.

Ví dụ một error response theo contract tự thiết kế:

```json
{
  "code": "INVALID_REQUEST",
  "message": "Required fields are missing",
  "fields": [
    {"name": "customer_name", "reason": "must not be blank"}
  ]
}
```

Ở đây `customer_name` là tên wire-format; không nên vô tình phơi bày tên Java field `customerName` nếu hợp đồng lỗi yêu cầu thống nhất JSON naming.

### 8.2. Phân biệt không hỗ trợ media type với body invalid

Request:

```http
POST /api/v1/orders HTTP/1.1
Content-Type: text/plain
Accept: application/json

{"customer_name":"An","product_code":"b1","quantity":2}
```

Body **trông như JSON** nhưng header mô tả `text/plain`. Với route `consumes = application/json`, server có thể trả 415 trước khi kiểm cấu trúc JSON. Test nên assert đúng tầng phát hiện lỗi và bảo đảm service không được gọi nếu đó là policy.

Ngược lại, request có `Content-Type: application/json` nhưng body `"{broken"` thường tới bước deserialize rồi trả 400, không phải 415.

## 9. Ví dụ JUnit và `@WebMvcTest` kiểm cả ba lớp

Để cô lập các chi tiết HTTP khỏi database, test `@WebMvcTest` dùng controller thật, Jackson converter và validation thật, đồng thời cung cấp một `OrderService` mock tại ranh giới không thuộc mục tiêu.

### 9.1. Service interface cần cho ví dụ

```java
public interface OrderService {
    OrderResponse create(CreateOrderRequest request);
}
```

Với controller, DTO request và response ở mục 3 và mục 6, viết test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
@Import(OrderContractMvcIT.TestBeans.class)
class OrderContractMvcIT {

    private static final UUID ID = UUID.fromString(
        "9f15d2c3-0713-4dcf-8ce0-601f45987f0b"
    );

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderService service;

    @BeforeEach
    void clearStubbingAndInteractions() {
        Mockito.reset(service);
    }

    @Test
    void snakeCaseAndUtf8RoundTripThroughMvc() throws Exception {
        String name = "Nguyễn Thị Ánh ☕";
        String json = """
            {
              "customer_name": "Nguyễn Thị Ánh ☕",
              "product_code": "sach-tieng-viet",
              "quantity": 2
            }
            """;

        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderResponse(
                ID, name, "sach-tieng-viet", 2
            ));

        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .characterEncoding(StandardCharsets.UTF_8.name())
                .content(json.getBytes(StandardCharsets.UTF_8)))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/api/v1/orders/" + ID
            ))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ))
            .andExpect(jsonPath("$.order_id").value(ID.toString()))
            .andExpect(jsonPath("$.customer_name").value(name))
            .andExpect(jsonPath("$.product_code")
                .value("sach-tieng-viet"))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.orderId").doesNotExist());

        ArgumentCaptor<CreateOrderRequest> captor =
            ArgumentCaptor.forClass(CreateOrderRequest.class);

        verify(service).create(captor.capture());
        assertThat(captor.getValue().customerName())
            .isEqualTo(name);
        assertThat(captor.getValue().productCode())
            .isEqualTo("sach-tieng-viet");
        assertThat(captor.getValue().quantity()).isEqualTo(2);
    }

    @Test
    void textPlainRequestDoesNotMatchJsonConsumes() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.TEXT_PLAIN)
                .accept(MediaType.APPLICATION_JSON)
                .content("not json"))
            .andExpect(status().isUnsupportedMediaType());

        verifyNoInteractions(service);
    }

    @Test
    void xmlOnlyAcceptDoesNotMatchJsonProduces() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_XML)
                .content("""
                    {"customer_name":"An",
                     "product_code":"b1","quantity":2}
                    """))
            .andExpect(status().isNotAcceptable());

        verifyNoInteractions(service);
    }

    @Test
    void jsonIsAllowedEvenWhenXmlHasHigherPreference()
            throws Exception {

        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderResponse(ID, "An", "b1", 2));

        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .header(
                    "Accept",
                    "application/xml;q=0.9, application/json;q=0.5"
                )
                .content("""
                    {"customer_name":"An",
                     "product_code":"b1","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON
            ));

        verify(service).create(any(CreateOrderRequest.class));
    }

    @Test
    void invalidJsonDoesNotCallService() throws Exception {
        mvc.perform(post("/api/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"customer_name":"An",
                     "product_code":"b1","quantity":"bad-int"}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {
        @Bean
        OrderService orderService() {
            return Mockito.mock(OrderService.class);
        }
    }
}
```

**Điều kiện để áp dụng:** ví dụ hướng tới Spring Boot 3.x/JUnit Jupiter với các dependency tương thích như Spring MVC Test, Jackson, Mockito và Jakarta Bean Validation. Cần khai báo validation provider thích hợp (ví dụ Spring Boot validation starter) nếu muốn `@NotBlank`/`@Min` hoạt động. Khi project dùng Spring Security, cấu hình authentication/CSRF phù hợp với API contract để request không bị chặn trước bước binding.

Một số lớp Java được trình bày tách thành các snippet; khi triển khai, cần đặt mỗi public top-level class/record vào file đúng tên và bổ sung imports.

### 9.2. Điều mà test đã và chưa chứng minh

**Đã kiểm:**

- Request `POST` khớp đúng route với media type phù hợp.
- Bytes UTF-8 trong request được đưa thành chuỗi Java đúng.
- JSON field `customer_name` map vào `customerName`.
- JSON response dùng `order_id` và `customer_name` theo naming strategy.
- Response có `201`, `Location` và JSON phù hợp.
- `Accept` và `Content-Type` sai được xử lý ở tầng MVC.
- Request JSON sai kiểu không đi vào service.

**Chưa kiểm:**

- Service thật đã commit database transaction.
- SQL mapping tới column `customer_name` đã đúng.
- Broker đã nhận event sau commit.
- Socket HTTP thật, reverse proxy và TLS.
- Charset/content negotiation khi request đi qua ingress thực hoặc service khác.

Các mục chưa kiểm thuộc những integration test khác, không nên cố thêm vào tất cả ca MVC hẹp.

## 10. Encoding: Java String không đồng nghĩa HTTP bytes

Trong Java, `String` biểu diễn chuỗi ký tự Unicode theo mô hình UTF-16, còn HTTP body được truyền dưới dạng **bytes**. Jackson và HTTP stack phải chuyển giữa byte sequence và ký tự, thường bằng UTF-8 đối với JSON trao đổi qua mạng.

```mermaid
flowchart LR
    S["Java String: 'Đặng Thị Ánh'"] --> J["Jackson JSON serialization"]
    J --> U["UTF-8 byte sequence"]
    U --> H["HTTP / network"]
    H --> R["JSON parser decode UTF-8"]
    R --> D["Java DTO String"]
    D --> P["Database driver / storage encoding"]
    P --> DB[("PostgreSQL text")]
```

Những khác biệt cần nhớ:

- **Unicode code point** và **UTF-8 byte** không phải cùng một đơn vị.
- Một ký tự tiếng Việt có thể chiếm nhiều byte trong UTF-8.
- Một biểu tượng như `☕` hoặc emoji có thể chiếm nhiều byte; Java UTF-16 còn có khái niệm surrogate pair với một số code point.
- Độ dài tính bằng `String.length()` không nhất thiết là số ký tự người dùng nhìn thấy.
- Dữ liệu có thể bị encode sai một lần rồi giữ nguyên lỗi qua các tầng; test phải gửi đúng bytes và kiểm giá trị đầu ra.

### 10.1. UTF-8 với JSON

JSON trao đổi giữa các hệ thống ngoài closed ecosystem nên sử dụng UTF-8 theo chuẩn tương tác hiện đại. Với `application/json`, không cần thêm `charset=UTF-8` chỉ để biểu thị rằng JSON đang ở UTF-8; quan trọng nhất là **bytes được encode đúng** và server parse đúng.

Ví dụ Java tạo bytes:

```java
String json = """
    {
      "customer_name":"Đặng Thị Ánh",
      "product_code":"sach",
      "quantity":2
    }
    """;

byte[] requestBytes =
    json.getBytes(StandardCharsets.UTF_8);
```

Với `MockMvc`, dùng `content(requestBytes)` để test đúng byte sequence mình chủ động gửi. Có thể kết hợp `characterEncoding(StandardCharsets.UTF_8.name())` khi cấu hình request yêu cầu rõ ràng. Đừng tạo bytes theo charset mặc định của hệ thống rồi kỳ vọng CI máy khác diễn giải giống nhau.

### 10.2. Kiểm Unicode theo **giá trị JSON**, không chỉ tìm substring raw

Một số JSON serializer có thể biểu diễn ký tự Unicode trực tiếp:

```json
{"customer_name":"Nguyễn Thị Ánh"}
```

Hoặc bằng escape sequence tương đương về mặt JSON:

```json
{"customer_name":"Nguy\u1ec5n Th\u1ecb \u00c1nh"}
```

Hai representation có thể giải mã ra cùng giá trị chuỗi. Vì vậy:

- Khi contract chỉ yêu cầu **giá trị JSON**, dùng JSONPath/Jackson `JsonNode` để so sánh decoded string.
- Khi contract yêu cầu **byte-for-byte encoding**, kiểm bytes, charset, normalization và chính sách escaping được định nghĩa rõ.
- Đừng mặc định response raw bytes luôn chứa nguyên dạng ký tự tiếng Việt; serializer có thể escape Unicode nhưng vẫn đúng về ngữ nghĩa.

Ví dụ kiểm bytes response:

```java
var result = mvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestBytes))
    .andExpect(status().isCreated())
    .andReturn();

byte[] responseBytes =
    result.getResponse().getContentAsByteArray();

JsonNode body = objectMapper.readTree(responseBytes);

assertThat(body.get("customer_name").asText())
    .isEqualTo("Đặng Thị Ánh");
```

Đoạn này giả định service trong test đã được cấu hình trả một `OrderResponse` phù hợp. `objectMapper` nên là mapper trong Spring context nếu muốn kiểm cấu hình Jackson thực, hoặc mapper độc lập nếu chủ đích là JSON contract thuần.

## 11. Unicode normalization: chuỗi nhìn giống nhau chưa chắc bằng nhau

Một số ký tự Unicode có thể được biểu diễn bằng:

- **Precomposed form** (ví dụ ký tự có dấu được biểu diễn bằng một code point).
- **Decomposed form** (ký tự cơ sở kết hợp với combining mark).

Vì vậy hai chuỗi có thể nhìn như cùng một chữ nhưng không bằng nhau dưới so sánh code point/binary.

Ví dụ kiểm normalization trong Java:

```java
import java.text.Normalizer;

String composed = "\u00E9";   // é
String decomposed = "e\u0301"; // e + combining acute

assertThat(composed).isNotEqualTo(decomposed);

String normalized =
    Normalizer.normalize(decomposed, Normalizer.Form.NFC);

assertThat(normalized).isEqualTo(composed);
```

**Đừng tự chuẩn hóa mọi input trong test nếu production contract không làm vậy.** Cần quyết định:

- API có chủ động normalize input ở một ranh giới xác định không?
- Database có dùng collation/unique constraint nào ảnh hưởng so sánh không?
- Search hoặc dedup có coi NFC/NFD tương đương không?
- Nếu contract yêu cầu giữ nguyên dữ liệu người dùng, normalization có làm thay đổi ý nghĩa không?

Một ca integration test có thể gửi cả composed/decomposed string, rồi kiểm database và response theo **quy tắc nghiệp vụ đã được xác định**. Nếu chưa có quy tắc, đây là điểm cần làm rõ trong thiết kế contract, không phải lý do tự sửa input.

### 11.1. Kiểm ký tự đặc biệt và boundary của độ dài

Ma trận dữ liệu thử nghiệm hữu ích:

| Dữ liệu | Lỗi có thể lộ ra |
|---|---|
| `Nguyễn Thị Ánh` | UTF-8/Unicode round-trip |
| `Đặng Thị Ánh ☕` | Non-ASCII và multi-byte |
| `e\u0301` và `\u00E9` | Normalization |
| `O'Connor` | SQL escaping/query parameterization |
| `A&B` | URL/form encoding |
| `A+B` | Phân biệt dấu cộng literal và khoảng trắng trong query |
| `100%` | Percent encoding |
| `<script>...` | Escaping ở response/rendering layer; không nên đánh đồng JSON với HTML |
| `` | Chuỗi rỗng/null/absent phải có semantics riêng |

Test Unicode không thay thế kiểm an toàn SQL/HTML. Ví dụ dấu nháy đơn là dữ liệu hợp lệ và phải được đưa xuống DB qua **prepared statements/ORM parameterization**, không ghép chuỗi SQL thủ công.

## 12. URL encoding: path, query và form không có cùng quy tắc

HTTP URI có các phần khác nhau:

```text
https://api.example.test/api/v1/products/cafe%20sua?q=c%C3%A0%20ph%C3%AA
                         |________________| |_______________________|
                          encoded path      encoded query value
```

Đừng nhầm:

- **JSON body encoding:** chuỗi trong JSON được encode thành UTF-8 bytes.
- **Percent encoding trong URI:** các byte/ký tự của URI components được biểu diễn bằng `%HH` khi cần.
- **Form encoding (`application/x-www-form-urlencoded`):** có quy tắc biểu diễn space bằng `+`, và literal plus cần encode `%2B`.
- **Path variable decoding:** còn chịu tác động của servlet container, proxy, router và chính sách xử lý slash/encoded slash.

### 12.1. Dấu cộng trong query là một bẫy

Giả sử client muốn tìm chính xác chuỗi `C++`:

```text
Giá trị logic: C++
URL query được encode theo form convention: q=C%2B%2B
Không an toàn nếu viết thủ công: q=C++
```

Một số bộ giải mã query theo quy tắc form sẽ coi dấu `+` là space. Nếu test chỉ gửi query `q=abc`, lỗi này không bao giờ xuất hiện.

Nguyên tắc:

- Dùng URI builder/encoder chuẩn theo từng component, không tự nối URL từ input chưa encode.
- Kiểm các giá trị có `+`, `&`, `?`, `%`, Unicode và khoảng trắng.
- Không double-encode giá trị đã encode: `%2B` bị biến thành `%252B` là một lỗi thường gặp.
- Xác định rõ test đang gửi **giá trị logic** cho mock request builder hay đang kiểm raw encoded URI qua network.

### 12.2. Path variable chứa dấu slash

Ví dụ mã hàng hợp lệ có ký tự `/`, như `chapter/1`. Nó không thể được xem như một path segment bình thường nếu route đang dùng `/products/{code}`, vì slash phân tách các segment.

Encoded slash `%2F` cũng có thể bị servlet container/proxy chặn hoặc xử lý khác nhau vì lý do routing/security. Do đó:

- Nếu identifier có thể chứa slash, cân nhắc thiết kế resource ID không sử dụng slash trong path hoặc dùng một cơ chế khác rõ contract.
- Không giả định `@PathVariable` luôn nhận một literal slash chỉ bằng cách percent encode.
- Nếu cần kiểm đường đi thực qua proxy/container, test in-memory `MockMvc` không đủ để kết luận hành vi mạng triển khai.
- Tránh decode URI nhiều lần ở các lớp, vì có thể dẫn đến route bypass hoặc dữ liệu sai.

### 12.3. Path/query encoding và logic nghiệp vụ

Ví dụ endpoint:

```java
@GetMapping(path = "/api/v1/products", produces = "application/json")
List<ProductResponse> search(@RequestParam String q) {
    return productService.search(q);
}
```

Test cần chứng minh service nhận **giá trị logic đã decode đúng**, không nhận chuỗi percent-encoded literal hay phiên bản bị mất dấu.

Có thể dùng `MockMvcRequestBuilders.get("/api/v1/products").param("q", "C++")` để kiểm argument binding ở MVC, nhưng đây là cách test **giá trị request parameter được set sẵn**; để kiểm **bộ mã hóa URI của HTTP client**, cần tạo URI đã encode bằng thư viện client/URI builder thật và kiểm request đi qua ranh giới HTTP phù hợp.

## 13. Encoding giữa API và database: kiểm round-trip trên PostgreSQL thật

Bài `@WebMvcTest` kiểm JSON wire/DTO nhưng repository là mock. Khi muốn khẳng định chuỗi Unicode được bảo toàn qua **API → service → PostgreSQL → response**, cần một test tích hợp với engine DB thật.

Ví dụ Spring Boot + PostgreSQL Testcontainers, giả định ứng dụng có:

- `OrdersApplication` là Spring Boot root.
- `OrderController`, `OrderService` thật dùng DTO như các mục trên.
- `OrderRepository` dùng entity có `id` UUID và `customerName`.
- Migration PostgreSQL đúng schema và encoding.
- Security/publisher/payment adapter được cấu hình phù hợp phạm vi test.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    classes = OrdersApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@Testcontainers
class OrderContractPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void preservesVietnameseTextAcrossHttpAndPostgres()
            throws Exception {

        String name = "Đặng Thị Ánh ☕";
        String product = "sach-tieng-viet";
        String json = """
            {
              "customer_name": "Đặng Thị Ánh ☕",
              "product_code": "sach-tieng-viet",
              "quantity": 2
            }
            """;

        var response = mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .characterEncoding(StandardCharsets.UTF_8.name())
                    .content(json.getBytes(StandardCharsets.UTF_8)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.customer_name").value(name))
            .andReturn();

        String idText = JsonPath.read(
            response.getResponse().getContentAsString(
                StandardCharsets.UTF_8
            ),
            "$.order_id"
        );
        UUID id = UUID.fromString(idText);

        var saved = orders.findById(id);
        assertThat(saved).isPresent();
        assertThat(saved.orElseThrow().getCustomerName())
            .isEqualTo(name);
        assertThat(saved.orElseThrow().getProductCode())
            .isEqualTo(product);
    }
}
```

Đây là **khung minh họa**, cần code domain, schema, dependencies và cài đặt driver thực. Testcontainers Java 1.x và 2.x có thể sử dụng tên artifact/module khác nhau; phải chọn phiên bản tương thích với Spring Boot/JUnit trong dự án. PostgreSQL JDBC driver phải có trên runtime classpath; container runtime phải chạy được trên máy phát triển hoặc CI.

### 13.1. Cẩn trọng với giả định response encoding trong test

`MockHttpServletResponse.getContentAsString(StandardCharsets.UTF_8)` hữu ích để đọc response theo charset đã biết. Nhưng nếu yêu cầu là kiểm raw response bytes ở tầng network, `MockMvc` chưa mở socket HTTP thật. Với lỗi liên quan actual servlet container, proxy, compression hoặc charset transformation, cần test `RANDOM_PORT`/deployed HTTP và đọc body bytes của client.

Tương tự, JSON string có thể được escape Unicode mà vẫn có cùng decoded value. Với contract JSON thông thường, so sánh decoded value bằng JSONPath/JsonNode là bằng chứng chính xác hơn so sánh raw source string.

### 13.2. Transaction và fixture khi test ghi thật

Nếu test method có `@Transactional` và `MockMvc` chạy đồng bộ cùng thread, repository assertion có thể đọc dữ liệu **chưa commit** trong test-managed transaction. Khi mục tiêu là chứng minh committed state, không tự bọc toàn bộ test bằng transaction rollback; để service transaction hoàn tất rồi đọc ở transaction phù hợp.

Khi nhiều test/CI worker cùng dùng DB:

- Tạo `orderId`, external reference hoặc customer business key riêng cho mỗi invocation.
- Query theo ID của order vừa tạo, không chỉ `COUNT(*)` trên bảng chung.
- Dọn dữ liệu theo ownership hoặc dùng database/container riêng với vòng đời rõ.
- Nếu có outbox/consumer bất đồng bộ, chờ side effect kết thúc trước khi xóa fixture.
- Không dùng `TRUNCATE` toàn bảng trên DB dùng chung.
- Đảm bảo Spring context cache không tái sử dụng datasource trỏ tới container đã dừng.

**Kết luận đúng từ bài test trên:** JSON field names và chuỗi Unicode đi qua API → Java service → PostgreSQL row mà test đọc được. Nếu cần chứng minh HTTP network thật hoặc broker consumer, phải có test thêm ở ranh giới đó.

## 14. Kiểm negotiation và encoding trong WebFlux

Với ứng dụng Spring WebFlux, `WebTestClient` là công cụ tương ứng để kiểm response status, headers và body. Có thể bind vào application context/controller để test in-memory hoặc kết nối đến embedded server đang chạy.

Ví dụ minh họa:

```java
webTestClient.post()
    .uri("/api/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .bodyValue(new CreateOrderRequest(
        "Nguyễn Thị Ánh", "sach-tieng-viet", 2
    ))
    .exchange()
    .expectStatus().isCreated()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    )
    .expectBody()
    .jsonPath("$.customer_name").isEqualTo("Nguyễn Thị Ánh")
    .jsonPath("$.order_id").exists();
```

Khi `bodyValue(new CreateOrderRequest(...))`, WebTestClient serialize Java object bằng client codec, có thể dùng cùng naming strategy đã cấu hình. Điều đó có nguy cơ che lỗi tương thích với **client bên ngoài khác công nghệ** nếu test không kiểm raw request JSON. Để kiểm canonical wire contract, nên có thêm test gửi **JSON bytes/string với exact field names**.

Với streaming như NDJSON/SSE, content negotiation còn quyết định kiểu stream:

- `application/x-ndjson` là một kiểu có thể dùng cho JSON objects phân dòng trong một số API.
- `text/event-stream` thường dùng cho Server-Sent Events.
- `application/json` có thể đại diện một object/array hữu hạn, không mặc định giống NDJSON/SSE.

Nếu response là stream bất đồng bộ, dùng `returnResult(...).getResponseBody()` cùng Reactor `StepVerifier` để kiểm item và cancellation. **Không dùng `collectList()` với stream vô hạn** nếu không giới hạn điểm kết thúc.

### 14.1. WebFlux và Spring MVC không tự động tương đương về mọi converter

Cả hai đều có khái niệm codec/converter và HTTP media types nhưng đường xử lý khác: Spring MVC dùng servlet stack và `HttpMessageConverter`; WebFlux có reactive codecs và `HttpMessageReader/Writer`.

Nếu ứng dụng đổi từ MVC sang WebFlux, nên chạy lại contract tests ở tầng HTTP, không chỉ đổi annotation mà mặc định mọi thông báo lỗi, charset hoặc coercion giống hệt nhau.

## 15. Naming strategy cho messaging và external contracts

HTTP API có thể dùng snake_case nhưng Kafka event hoặc đối tác thanh toán lại dùng camelCase. Việc mọi adapter cùng dùng một global `ObjectMapper` có thể dẫn đến breaking change không cố ý:

```json
{
  "orderId": "9f15d2c3-0713-4dcf-8ce0-601f45987f0b",
  "eventType": "OrderCreated",
  "schemaVersion": 2
}
```

Nếu đổi serializer toàn ứng dụng sang snake_case, event có thể thành:

```json
{
  "order_id": "9f15d2c3-0713-4dcf-8ce0-601f45987f0b",
  "event_type": "OrderCreated",
  "schema_version": 2
}
```

Hai payload trên **không mặc định tương đương** đối với consumer. Nếu event schema đã công bố tên camelCase, sửa global naming có thể làm consumer đọc thiếu field.

Cách tổ chức tốt:

- Định nghĩa DTO/schema riêng cho HTTP API, event và external provider.
- Cấu hình serializer/`ObjectMapper` theo contract của từng adapter khi cần.
- Dùng contract tests cho producer/consumer và các field bắt buộc.
- Không để đổi tên Java property tự động phá wire schema của message.
- Có schema versioning/compatibility policy nếu event là hợp đồng nhiều consumer.
- Với Protobuf/Avro, phân biệt field naming của language representation với field number/schema evolution rules; không áp dụng trực tiếp quy tắc Jackson JSON cho tất cả định dạng.

### 15.1. Bài integration test messaging nên assert gì?

Nếu order API sau commit phát `OrderCreated`:

1. Tạo fixture có `orderId`/`correlationId` riêng.
2. Gọi API với JSON canonical và Unicode text nếu event phải mang field đó.
3. Chờ outbox/publisher hoặc broker acknowledgment theo contract.
4. Nhận event bằng consumer test thực từ broker phù hợp.
5. Assert event field names hoặc schema decoding, giá trị Unicode, ID và schemaVersion.
6. Không chỉ kiểm producer mock đã được gọi.
7. Cleanup topic/queue/state theo ownership và tránh xung đột khi nhiều worker dùng chung broker.

Những assertion này vượt phạm vi một bài `@WebMvcTest`; chúng cần Spring TestContext, broker container hoặc service thật và cơ chế chờ bất đồng bộ có timeout.

## 16. Chiến lược tiến hóa contract mà không phá client

Đổi naming convention hoặc representation không nên diễn ra ngầm trong một pull request refactor.

### 16.1. Một kế hoạch chuyển đổi camelCase → snake_case

| Giai đoạn | Server đọc request | Server phát response | Kiểm thử |
|---|---|---|---|
| Hiện trạng | camelCase | camelCase | Snapshot/contract test hiện tại |
| Giai đoạn tương thích | camelCase + snake_case nếu được thiết kế | Canonical theo version đã công bố | Test cả canonical và alias |
| Version mới | snake_case | snake_case | Test API version/representation mới |
| Bỏ legacy | Chính sách deprecation đã thực thi | Chỉ tên chính thức | Negative tests cho input legacy nếu contract yêu cầu |

Nếu endpoint đã dùng version trong URL, có thể duy trì hai DTO/version mapping rõ ràng. Không nên thêm alias vô thời hạn vì nó tăng số trường hợp mơ hồ, đặc biệt khi request gửi cả tên cũ và mới.

### 16.2. Contract test tốt không phải raw snapshot của toàn bộ response

Một snapshot so sánh toàn bộ JSON có thể quá giòn do thứ tự field, field mới không phá compatibility hoặc thông điệp lỗi thay đổi. Hãy xác định **invariants**:

- Tên field chính thức và kiểu dữ liệu bắt buộc.
- Giá trị/cấu trúc không được thay đổi.
- Null/absent semantics nếu là contract.
- Media type và status.
- Field lỗi công khai ổn định.
- Compatibility policy khi thêm field.
- ID/Unicode được bảo toàn qua ranh giới.

Nếu thứ tự JSON properties **không có nghĩa nghiệp vụ**, đừng coi thay đổi thứ tự là breaking change chỉ vì raw string khác. JSON object là tập name/value, không nên dựa vào thứ tự property để suy luận business semantics.

## 17. Ma trận kiểm thử hợp đồng cần có

| ID | Tình huống | Ranh giới | Assertion chính |
|---|---|---|---|
| C01 | Serialize Java camelCase sang snake_case | Jackson DTO | `customer_name` xuất hiện, `customerName` không có |
| C02 | Deserialize snake_case request | Jackson DTO | Java `customerName` đúng |
| C03 | Request gửi tên camelCase cũ | Jackson/MVC | Hành vi đúng policy: alias hoặc 4xx |
| C04 | Cả alias cũ và field mới cùng xuất hiện | JSON contract | Không xử lý mơ hồ theo thứ tự tình cờ |
| C05 | Thiếu field `quantity` | Validation | 400/422 theo contract, service không chạy |
| C06 | `Content-Type: text/plain` trên POST JSON-only | MVC media match | 415, service không chạy |
| C07 | `Accept: application/xml`, server JSON-only | MVC media match | 406 |
| C08 | Accept có XML ưu tiên, JSON vẫn `q > 0` | Content negotiation | JSON được chấp nhận khi route hỗ trợ |
| C09 | Không có Accept hoặc `*/*` | Content negotiation | Response JSON nếu server hỗ trợ |
| C10 | Malformed JSON với Content-Type JSON | Jackson parse | 400, không có side effect |
| C11 | Tiếng Việt có dấu và biểu tượng | UTF-8 body/DTO/response | Giữ đúng decoded value |
| C12 | Unicode NFC và NFD | Normalization policy | Xử lý theo contract, không tự làm mất dữ liệu |
| C13 | Query `C++` | URI encoding | Controller nhận literal `C++` |
| C14 | Query có `&`, `%`, space, emoji | URI encoding | Không mất/tách sai giá trị |
| C15 | Path có encoded slash | Router/server | Xử lý theo URI/security policy |
| C16 | JSON request → PostgreSQL | Full integration | Row thực có Unicode/naming mapping đúng |
| C17 | Response trả `Location` | HTTP contract | ID/path phù hợp entity |
| C18 | Error body có field name public | Error contract | `customer_name`, không lộ internal names |
| C19 | Event producer serializer | Messaging | Event field names/schema đúng |
| C20 | Test chạy nhiều worker | Fixture/CI | Không trùng business key, không xóa nhầm state |

Một số case là **unit/serializer tests** (C01–C02), nhiều case là **MVC/web slice tests** (C03–C11, C17–C18), và các case cần database/broker là **integration tests** (C16, C19, C20). Không cần khởi động cả stack cho mọi đầu vào lỗi nếu một slice test đủ phát hiện regression.

## 18. Debug theo dấu hiệu lỗi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Response có `customerName` thay `customer_name` | Mapper không dùng strategy/DTO được chọn | Kiểm `@JsonNaming`, ObjectMapper bean, DTO thật |
| Request snake_case vào service thành null | Sai property name, unknown fields, alias hoặc mapper | Capture DTO, kiểm validation/JSON parse |
| Test ObjectMapper xanh, HTTP test sai | Mapper trong test khác mapper của Spring | Dùng `@JsonTest`/Spring context hoặc inspect converter |
| 415 trên request “đúng JSON” | `Content-Type` thực tế không phải JSON | Xem headers, `consumes` |
| 406 khi client gửi XML-only Accept | Handler chỉ hỗ trợ JSON | Xem `produces` và converters |
| 400 thay vì 415 | Content-Type đúng nhưng body parse sai | Xem resolved exception |
| Unicode mất dấu trong response | Bytes bị encode/decode sai hoặc JSON escaping bị hiểu nhầm | So sánh decoded JSON, inspect bytes/charset |
| Query `C++` trở thành `C  ` | Dấu cộng chưa được percent encode đúng | Kiểm raw URI và decoding |
| `%2F` gây 404/400 | Encoded slash bị xử lý bởi container/proxy | Kiểm deployment path rules |
| Field trong PostgreSQL sai hoặc rỗng | DTO→entity mapping/SQL column khác contract | Test API→DB với Testcontainers |
| Consumer không hiểu event sau refactor | Global Jackson naming ảnh hưởng event schema | Contract test message serializer |
| Chạy độc lập xanh, CI song song đỏ | Fixture trùng hoặc cleanup shared state | Scope ID/run/worker, DB/container lifecycle |
| Test trả 401 thay vì lỗi binding | Security filter chặn trước MVC | Cấp auth phù hợp, không vô hiệu hóa bừa bãi |

### 18.1. Quy trình chẩn đoán có thứ tự

1. Ghi **HTTP method, URI đã encode, `Content-Type`, `Accept` và response status**.
2. Xác định handler đã được chọn chưa và có bị security/filter chặn không.
3. Kiểm Spring MVC `HttpMessageConverter` hoặc WebFlux codec đang xử lý kiểu dữ liệu nào.
4. Xem DTO value sau deserialization bằng captor/assertion tại ranh giới controller→service.
5. So sánh output JSON **theo parsed tree**, không chỉ raw string.
6. Khi lỗi Unicode, xem bytes/charset/URI encoding và normalization, không chỉ Java string đang in log.
7. Nếu DB/messaging có liên quan, kiểm record/schema thực ở Testcontainers hoặc broker.
8. Khi chỉ lỗi trên CI, kiểm versions, locale/charset mặc định, fixture, transaction, context cache và timing.

Không sửa lỗi `customer_name` không vào DTO bằng cách thêm mock repository: đó là lỗi ở ranh giới HTTP→Java và cần assertion đúng tầng.

## 19. Bài thực hành: bảo vệ một API đa ngôn ngữ

**Bối cảnh:** API tạo đơn hàng cho phép tên khách hàng tiếng Việt, sử dụng snake_case trên HTTP, Java camelCase bên trong, PostgreSQL có cột `customer_name`. Một đối tác cũ vẫn gửi camelCase; nhóm đang cân nhắc hỗ trợ alias trong một giai đoạn chuyển đổi. Dịch vụ chỉ trả JSON; callback/event nội bộ đã có JSON schema riêng.

### Yêu cầu

1. Thiết kế DTO request/response với `@JsonNaming(SnakeCaseStrategy.class)`.
2. Viết một serializer test chứng minh `customer_name` được serialize, `customerName` không xuất hiện trong response.
3. Viết `@WebMvcTest` gửi JSON bằng UTF-8 bytes, capture `CreateOrderRequest` và kiểm tên `Đặng Thị Ánh ☕`.
4. Kiểm `Content-Type: text/plain` trả 415 khi endpoint chỉ `consumes = application/json`.
5. Kiểm `Accept: application/xml` trả 406 khi endpoint chỉ `produces = application/json`.
6. Kiểm `Accept: application/xml;q=0.9, application/json;q=0.5` vẫn có thể nhận JSON.
7. Thiết kế test cho request chứa cả `customer_name` và `customerName` khi alias còn được hỗ trợ, nêu policy xử lý xung đột.
8. Viết test API → PostgreSQL với Testcontainers và verify Unicode round-trip qua entity thật.
9. Tạo test query có `C++` và `cà phê + sữa` ở HTTP network/client boundary, tránh dùng string concatenation thủ công.
10. Kiểm serializer event riêng, không để thay đổi JSON naming của API phá event contract.
11. Tổ chức fixture ID riêng theo test/worker và cleanup có giới hạn để chạy CI song song.

### 19.1. Một mẫu Given–When–Then

```text
Given:
  Spring MVC có OrderController thực,
  request/response DTO dùng snake_case,
  PostgreSQL Testcontainers đã migration,
  order external reference mới cho invocation này.

When:
  POST /api/v1/orders
  Content-Type: application/json
  Accept: application/json
  UTF-8 JSON body chứa "customer_name":"Đặng Thị Ánh ☕".

Then:
  HTTP 201, Content-Type tương thích application/json,
  JSON trả "customer_name" và "order_id" (không có "orderId"),
  controller/service nhận đúng customerName Unicode,
  PostgreSQL row lưu đúng giá trị Unicode,
  các transaction/cleanup tuân theo ownership của test.
```

### 19.2. Tự đánh giá

1. Vì sao `@JsonNaming` của DTO không quyết định tên cột PostgreSQL?
2. `@JsonAlias` có tự làm response phát cả hai key cũ/mới không?
3. `Content-Type` của request và `Accept` của request khác nhau ra sao?
4. Khi Accept ưu tiên XML nhưng vẫn chấp nhận JSON, vì sao server JSON-only có thể trả 201?
5. JSON body sai cú pháp và request `Content-Type: text/plain` khác nhau ở tầng xử lý nào?
6. Vì sao `MockMvc` kiểm đúng request DTO nhưng chưa chứng minh được URL encoding của một HTTP client thực?
7. Vì sao `C++` cần chú ý đến dấu `+` khi encode query?
8. Hai representation NFC/NFD nhìn giống nhau; test nên so sánh theo quy tắc nào?
9. Đổi global Jackson naming có thể phá Kafka event contract như thế nào?
10. Vì sao test `@Transactional` dùng MockMvc có thể đọc được một row mà không chứng minh commit?
11. Khi nhiều CI worker cùng ghi database, tại sao dùng cùng `externalRef = "test-order"` là không an toàn?
12. Nếu JSON serializer escape ký tự Unicode, liệu decoded JSON value có nhất thiết khác không?

## 20. Checklist trước khi đưa contract tests vào CI

- [ ] Đã xác định canonical naming convention cho từng public API/version.
- [ ] Đã phân biệt JSON naming với Java field naming và database physical naming.
- [ ] Có test serialization **và** deserialization cho field names quan trọng.
- [ ] Alias/deprecation policy rõ, kể cả trường hợp hai tên field đồng thời xuất hiện.
- [ ] Không dùng global mapper strategy làm thay đổi external contract hoặc event schema ngoài dự kiến.
- [ ] Có test JSON field bắt buộc, null, absent, wrong type và validation.
- [ ] Có test `Content-Type` đúng/sai và `Accept` đúng/sai ở HTTP layer.
- [ ] Có test wildcard/quality factor khi API hỗ trợ nhiều representation.
- [ ] Có assertion cho 400/406/415 và service không chạy khi request bị từ chối trước controller.
- [ ] Đã kiểm error body/media type theo contract, kể cả nếu dùng `application/problem+json`.
- [ ] Dữ liệu request/response có tiếng Việt và ký tự Unicode được encode/decode UTF-8 đúng.
- [ ] Khi so sánh JSON, dùng semantic JSON comparison trừ khi wire bytes chính là contract.
- [ ] Có policy normalization khi dữ liệu NFC/NFD/collation ảnh hưởng nghiệp vụ.
- [ ] URI path/query/form được encode bằng đúng cơ chế, không nối chuỗi thủ công.
- [ ] Có test dấu `+`, `&`, `%`, space, Unicode và path edge cases khi cần.
- [ ] Test MVC/WebFlux xác minh đúng converter/codec trong application context.
- [ ] Các đường dữ liệu quan trọng có test API → service → PostgreSQL Testcontainers.
- [ ] Test cần committed state không chỉ đọc entity trong transaction chưa commit.
- [ ] Messaging/external HTTP contracts có DTO/serializer tests riêng nếu khác naming strategy.
- [ ] Fixture có ID riêng và cleanup theo ownership để chạy độc lập trên nhiều CI worker.
- [ ] Test hẹp chạy nhanh; test có database/broker chỉ dựng hạ tầng khi thật sự cần.
- [ ] CI ghi đủ HTTP status/headers, correlation ID và kết quả mapping mà không lộ secret/PII.

## Kết luận

**Naming strategy, content negotiation và encoding** tạo thành một hợp đồng liền mạch từ HTTP bytes đến Java model và dữ liệu được lưu. Naming strategy quy định field name trên wire nhưng không đồng nhất với tên Java hoặc cột SQL; `Content-Type` mô tả request body trong khi `Accept` quy định những response representation được client chấp nhận; encoding quyết định Unicode và URI có giữ được đúng giá trị qua các ranh giới hay không.

Một bộ integration test đáng tin phải kiểm **tên và giá trị** ở DTO, **status/media type** ở HTTP, **Unicode/URI encoding** ở byte-level khi cần, và **dữ liệu thực** ở PostgreSQL hoặc event schema khi nằm trong mục tiêu. Kết hợp JUnit, Spring TestContext, MockMvc/WebTestClient, Testcontainers, fixture cô lập và transaction đúng phạm vi sẽ giúp nhóm phát hiện sớm regression hợp đồng, tránh false positive và chạy ổn định trong CI.
