# Xác minh controller bằng MockMvc khi phù hợp

**Pact provider verification** trả lời câu hỏi: *ứng dụng provider có tạo ra request/response phù hợp với hợp đồng mà consumer đang phụ thuộc không?* Với Java/Spring, cách trực quan nhất là khởi động một HTTP server rồi để Pact gửi request qua `HttpTestTarget`. Nhưng trong một số dự án, mục tiêu chỉ là xác minh **hợp đồng của lớp Spring MVC**: đường dẫn, HTTP method, tham số, validation, status, header, JSON serialization và cách controller chuyển kết quả của service thành response. Lúc đó, **MockMvc** có thể kiểm tra hợp đồng nhanh hơn mà không phải mở một cổng mạng thật.

Để Pact dùng MockMvc, cần một **test target chuyên biệt** cho Spring MVC, thường là `MockMvcTestTarget` trong các phiên bản Pact JVM hỗ trợ. Bài thuộc chương **Pact với Spring**, trong mô-đun contract testing Java/Spring bằng **Pact, Pact Broker và Spring Cloud Contract**. Nội dung tập trung vào điều kiện **“khi phù hợp”**: lúc nào MockMvc đủ bằng chứng, lúc nào phải dùng embedded HTTP server và cách tránh bài test xanh vì đã mock mất phần hành vi thật cần xác minh.

> **Ý chính:** Pact vẫn là công cụ so khớp hợp đồng. MockMvc chỉ thay **cơ chế đưa HTTP request vào Spring MVC**. Dùng MockMvc không tự làm test trở thành end-to-end test và cũng không bảo đảm các phụ thuộc mà mình đã mock thực sự hoạt động.

## 1. Tình huống xuyên suốt: consumer gọi API đơn hàng

Giả sử `checkout-service` (consumer) gọi `order-service` (provider):

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response mà consumer cần:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

Phía consumer tạo Pact để diễn tả tương tác đó và publish lên Pact Broker. Phía provider phải lấy Pact, chuẩn bị tình huống “đơn hàng đã thanh toán”, thực thi request và đối chiếu response thật.

Có hai hướng chính:

```mermaid
flowchart TD
    P["Pact interaction từ consumer"] --> V["Pact JUnit 5 provider verifier"]
    V --> T{"Chọn test target"}
    T --> M["MockMvcTestTarget"]
    T --> H["HttpTestTarget / HttpsTestTarget"]
    M --> MVC["Spring MVC DispatcherServlet / Controller"]
    H --> NET["HTTP server thật trên host:port"]
    NET --> MVC
    MVC --> R["HTTP response được tạo"]
    R --> C["Đối chiếu matching rules Pact"]
```

**Cả hai có thể kiểm tra contract**, nhưng đường thực thi và những thứ được bao phủ khác nhau. Nếu controller phụ thuộc một service đã được mock, MockMvc verification chứng minh controller/MVC mapping xử lý dữ liệu mẫu đúng, chứ **không chứng minh repository, database hoặc remote service hoạt động**.

## 2. MockMvc thực sự làm gì?

`MockMvc` là công cụ kiểm thử **Spring MVC không cần chạy HTTP server qua socket**. Nó dựng một request mô phỏng ở mức servlet, chuyển request qua cấu hình `DispatcherServlet`, controller, converter, exception handler và những filter được thêm vào test context rồi trả về kết quả để assertion.

Khi kết hợp Pact:

1. Pact verifier đọc request từ interaction.
2. `MockMvcTestTarget` chuyển request đó đến đối tượng `MockMvc` đã cấu hình.
3. Spring MVC chọn handler và thực thi controller.
4. MockMvc thu status, headers và body của response.
5. Pact so response ấy với matching rules của contract.

Vì không mở cổng thực, MockMvc không kiểm tra đường truyền TCP, TLS handshake, hostname, ingress, servlet container networking hoặc kết nối qua proxy thực tế. Nó **có thể** kiểm tra những thành phần bảo mật/filter/serialization **đã được cấu hình trong MockMvc**, nhưng không nên suy ra mọi phần cấu hình production đều có mặt.

### Một số câu hỏi MockMvc phù hợp để trả lời

- Request `GET /orders/ORD-42` có được Spring MVC map đến đúng controller method không?
- `@PathVariable`, `@RequestParam` hoặc `@RequestBody` có được bind như API đã cam kết không?
- Controller có trả `200`, `404`, `400`, `415` phù hợp với từng interaction không?
- Jackson có serialize DTO thành đúng tên field và kiểu JSON mà consumer cần không?
- `@Valid`, `@ControllerAdvice`, message converter và filters **được nạp trong test** có xử lý request/exception đúng không?

Những câu hỏi ấy thường tập trung ở **web adapter** của ứng dụng, vì vậy MockMvc có thể là mức thử nghiệm hợp lý.

## 3. Khi nào chọn MockMvc, khi nào không?

| Tiêu chí | MockMvc + Pact | Provider HTTP thật + Pact |
|---|---|---|
| Mục tiêu chính | Xác minh hợp đồng ở Spring MVC/controller layer | Xác minh hợp đồng qua HTTP endpoint đang chạy |
| Có mở cổng TCP? | Không | Có |
| Kiểm tra mapping/status/header/JSON? | Có, trong MVC context được tạo | Có, qua web server thật |
| Kiểm tra Spring Security filters? | Nếu filters/security được cấu hình trong test | Nếu security được bật trên ứng dụng chạy |
| Kiểm tra kết nối DB thật? | Chỉ nếu dùng context/dependency thật | Tùy cách khởi động provider và dependencies |
| Kiểm tra TLS, ingress, gateway? | Không | Có thể nếu target thực sự đi qua các tầng đó |
| Chi phí khởi động | Thường thấp với `@WebMvcTest` | Thường cao hơn với embedded server/full app |
| Nguy cơ lớn | Mock quá nhiều, pass mà business behavior sai | Setup chậm, dữ liệu test/network phụ thuộc môi trường |

**Ưu tiên MockMvc** khi giao diện cần bảo vệ là hành vi controller/MVC, các dependency được thay thế có chủ đích và đã có kiểm thử riêng bảo vệ phần bị thay thế.

**Ưu tiên HTTP target** khi hợp đồng cần phản ánh **ứng dụng đầy đủ qua mạng**, ví dụ phải xác minh filter chain thật, servlet container configuration, integration với database ở mức request, TLS hoặc proxy path rewriting.

Đừng đánh giá MockMvc chỉ bằng tiêu chí “nhanh hơn”. Câu hỏi quyết định là **có đang cắt bỏ chính phần triển khai tạo ra hành vi mà consumer phụ thuộc không?**

## 4. Ba thành phần không được nhầm lẫn

| Thành phần | Vai trò | Chỗ sử dụng |
|---|---|---|
| Pact consumer `MockServer` | Giả lập provider cho **consumer test**, trả response ví dụ | Phía consumer |
| Spring `MockMvc` | Thực thi request qua MVC layer của **provider** | Phía provider |
| Pact `MockMvcTestTarget` | Cầu nối giữa Pact verifier và Spring MockMvc | Provider verification |

Đối với `HttpTestTarget`, Pact verifier gọi một URL có host/port thật. Đối với `MockMvcTestTarget`, Pact verifier làm việc qua `MockMvc` đã được test inject.

**Không dùng `MockServer` của consumer làm provider target**, vì như thế test có thể chỉ so hợp đồng với chính stub sinh từ hợp đồng. Và đừng khởi động `@SpringBootTest(RANDOM_PORT)` chỉ để tìm port nếu bài test cố ý dùng `MockMvcTestTarget` không có cổng.

## 5. Các dependency và điều kiện phiên bản

Một dự án Spring Boot có thể khai báo test dependencies sau.

Maven (trích đoạn trong `pom.xml`):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>REPLACE_WITH_PACT_JVM_VERSION</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:REPLACE_WITH_PACT_JVM_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

`REPLACE_WITH_PACT_JVM_VERSION` chỉ là placeholder. Chọn phiên bản Pact JVM tương thích với Java, Spring Boot, Spring Framework và JUnit Jupiter đang dùng. Tọa độ `junit5spring` dành cho tích hợp Pact provider với Spring trong các bản cung cấp artifact đó; **lớp/constructor của `MockMvcTestTarget` phải đối chiếu với đúng phiên bản được chọn**.

Ví dụ sau giả định project có:

- Spring MVC và Jackson cho JSON response.
- JUnit 5/JUnit Platform.
- Pact provider JUnit 5 với tích hợp Spring và `MockMvcTestTarget`.
- Cơ chế Mockito test bean phù hợp với thế hệ Spring đang sử dụng.

Với Spring Framework 6.2/Spring Boot 3.4 trở lên, nhiều dự án dùng `@MockitoBean` của Spring Test để thay service bean bằng Mockito mock. Với Spring Boot cũ hơn, thường gặp `@MockBean`; không chép nguyên annotation mới sang dự án cũ nếu chưa có dependency hỗ trợ.

## 6. Thiết kế controller production để có gì mà xác minh

Ta dùng một controller có logic ánh xạ HTTP rõ ràng:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderReader orderReader;

    public OrderController(OrderReader orderReader) {
        this.orderReader = orderReader;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> findById(
            @PathVariable String id) {
        return orderReader.findById(id)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}

public interface OrderReader {
    Optional<OrderView> findById(String id);
}

public record OrderView(
    String id,
    String status,
    long totalAmount
) {}
```

Các lớp là **mã minh họa của ứng dụng**, cần đặt vào các file/package Java thích hợp và import Spring/JDK tương ứng. Điều cốt lõi:

- Controller map request `GET /orders/{id}`.
- `@PathVariable` lấy ID.
- Controller trả `200` cùng DTO khi đọc được đơn hàng.
- Controller trả `404` khi không tìm được đơn.
- Jackson có trách nhiệm serialize `OrderView` thành JSON.

Trong `@WebMvcTest`, ta có thể thay `OrderReader` bằng Mockito mock để tập trung vào contract của controller. Khi đó Pact xác minh **hành vi MVC dựa trên response của dependency giả lập**, không kiểm chứng DB/query thực tế phía sau `OrderReader`.

## 7. Consumer Pact: định nghĩa tương tác trước khi provider xác minh

Một consumer interaction ví dụ:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringValue("id", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalAmount", 125000L);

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

Đoạn trên thuộc **consumer Pact test**; giả định đã có import và dependency Pact consumer phù hợp. Nó nêu request, provider state và expected response. Sau khi consumer test chạy với Pact MockServer, Pact file được sinh và có thể publish lên Broker.

Với provider verification, **không chạy lại phương thức `@Pact` như một unit test controller**. Provider đọc Pact đã được consumer công bố, chuẩn bị `@State` rồi thực thi request qua test target.

Matcher `integerType("totalAmount", 125000L)` có example 125000, nhưng kỳ vọng provider trả kiểu số nguyên. Ngược lại, `status = PAID` là giá trị chính xác mà consumer dùng trong tương tác này. Chọn matcher theo phụ thuộc của consumer, không nới lỏng chỉ để controller test xanh.

## 8. Provider verification bằng `@WebMvcTest` và `MockMvcTestTarget`

Ví dụ sau tập trung vào một **MVC slice** của `OrderController`. Đây là cấu trúc chuẩn để hiểu cách kết nối Pact với MockMvc:

```java
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import au.com.dius.pact.provider.spring.junit5.MockMvcTestTarget;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.Optional;

import static org.mockito.Mockito.when;

@Provider("order-service")
@PactFolder("pacts")
@WebMvcTest(controllers = OrderController.class)
class OrderControllerPactTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderReader orderReader;

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        when(orderReader.findById("ORD-42"))
            .thenReturn(Optional.of(
                new OrderView("ORD-42", "PAID", 125000L)
            ));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Giả định của ví dụ:** Dự án sử dụng phiên bản Spring hỗ trợ `@MockitoBean`; Pact JVM cung cấp `MockMvcTestTarget` và các JUnit 5 classes theo namespace nêu trên; Pact file nằm ở vị trí phù hợp với cấu hình `@PactFolder("pacts")`; không có chính sách authentication riêng ngăn request trong ví dụ. Nếu ứng dụng có security, cần cấu hình test identity hoặc authentication phù hợp thay vì tắt filter tùy tiện.

### Đọc từng bước

1. `@WebMvcTest(OrderController.class)` nạp MVC test slice, tập trung vào controller đã chọn.
2. Spring cung cấp `MockMvc` đã cấu hình cho slice.
3. `@MockitoBean OrderReader` cung cấp dependency cho controller mà không cần database thật.
4. `@Provider("order-service")` định danh đúng provider ghi trong Pact.
5. `@PactFolder("pacts")` cho verifier biết nguồn Pact local; có thể thay bằng `@PactBroker` trong dự án dùng Broker.
6. `@BeforeEach` gọi `context.setTarget(new MockMvcTestTarget(mockMvc))` để chuyển tương tác Pact qua MockMvc.
7. `@State(...)` chuẩn bị kết quả mà dependency của controller trả cho kịch bản.
8. `@TestTemplate` cùng `PactVerificationInvocationContextProvider` cung cấp từng invocation của interaction.
9. `context.verifyInteraction()` thực thi xác minh; chỉ có annotation mà không gọi verify có thể khiến bài test không kiểm tra gì hữu ích.

**Cần đọc số interaction đã chạy trong kết quả test.** “BUILD SUCCESS” mà không tìm thấy Pact hoặc không thực thi invocation nào không phải bằng chứng provider tương thích.

## 9. Phạm vi của `@WebMvcTest`: nhanh nhưng có chủ đích bị cắt giảm

`@WebMvcTest` nạp phần cấu hình phục vụ Spring MVC, thường gồm controller, MVC infrastructure, serializer, converter, validation, controller advice/filter thích hợp theo quá trình scanning/configuration. Nó **không nạp toàn bộ ứng dụng** như `@SpringBootTest`; các service, repository, client và nhiều bean nghiệp vụ có thể không được tạo.

Ví dụ, controller cần `OrderReader` nhưng `@WebMvcTest` không có bean đó, nên test phải thêm mock, fake, `@Import` hoặc cấu hình test bean phù hợp.

Điều này tạo hai khả năng:

- **Có ích:** Nếu cần bảo vệ HTTP contract của controller và hành vi nội bộ `OrderReader` đã được kiểm tra riêng, ta có một bài provider verification nhanh, dễ cô lập.
- **Nguy hiểm:** Nếu consumer phụ thuộc cách service truy vấn database hoặc kiểm tra quyền, mà bài test mock chính service ấy, Pact chỉ xác minh controller đã được cấp một DTO hợp lệ rồi serialize nó.

Nói cách khác, **Provider verification dùng MockMvc không mặc nhiên đồng nghĩa với verification toàn bộ provider**. Cần công bố rõ mức độ kiểm chứng của pipeline.

### Bảng phạm vi điển hình

| Thành phần | `@WebMvcTest` + mocks | `@SpringBootTest` + MockMvc | `@SpringBootTest(RANDOM_PORT)` + HTTP target |
|---|---|---|---|
| Request mapping, JSON serialization | Có | Có | Có |
| Controller advice/validation | Nếu được nạp | Thường có khi app được cấu hình đúng | Theo cấu hình ứng dụng chạy |
| Service logic thật | Thường được mock/không nạp | Có thể có | Có thể có |
| Repository/database thật | Thường không | Tùy test setup | Tùy test setup |
| Filter/security chain | Tùy slice test | Tùy `MockMvc` config | Theo server app được khởi chạy |
| Mạng/embedded HTTP server | Không | Không cần nếu dùng MOCK environment | Có |
| TLS, servlet container networking, gateway | Không | Không | Chỉ nếu đường test thực sự đi qua chúng |

Không nên đánh giá một test chỉ qua annotation `@WebMvcTest` hay `@SpringBootTest`: còn phải nhìn **bean nào bị thay bằng test double, filter nào bật và target nào nhận request**.

## 10. Provider state: `given` của consumer và `@State` của provider

Trong consumer Pact:

```java
.given("order ORD-42 is paid")
```

Trong provider `@WebMvcTest`:

```java
@State("order ORD-42 is paid")
void paidOrderExists() {
    when(orderReader.findById("ORD-42"))
        .thenReturn(Optional.of(
            new OrderView("ORD-42", "PAID", 125000L)
        ));
}
```

Tên state phải phù hợp. Nhưng ở đây, **state handler chỉ cấu hình một Mockito mock**. Nó không tạo đơn hàng trong database. Đó là điều có thể chấp nhận nếu mục tiêu là **contract của MVC mapping/response**.

Với full-context verification, một state handler có thể thay việc stub bằng fixture thật:

```java
@State("order ORD-42 is paid")
void paidOrderExists() {
    orderFixture.ensurePaidOrder("ORD-42", 125000L);
}
```

`orderFixture` là helper ứng dụng tự định nghĩa. Khi dùng database thật, phải tính đến transaction visibility, commit/flush, cleanup và isolation.

**Đừng để state handler âm thầm “sửa” response bằng cách mock controller method hoặc bypass serializer.** Pact cần gọi đúng HTTP controller/serialization path mà consumer phụ thuộc.

## 11. Provider state cho lỗi 404

Một contract thường có cả nhánh không tìm thấy đơn:

```text
Given: order ORD-404 does not exist
When:  GET /orders/ORD-404
Then:  404 Not Found
```

Với MVC slice, state handler:

```java
@State("order ORD-404 does not exist")
void missingOrder() {
    when(orderReader.findById("ORD-404"))
        .thenReturn(Optional.empty());
}
```

Controller sẽ trả `ResponseEntity.notFound()` khi `Optional.empty()`. Pact verifier thu response qua `MockMvcTestTarget` và đối chiếu status `404`.

Mẫu này kiểm tra **quyết định mapping HTTP** khi service trả “không tìm thấy”; nó không kiểm chứng truy vấn repository có thật sự tìm đúng đơn hoặc transaction có đang nhìn thấy dữ liệu.

Nếu API có body lỗi chuẩn `application/problem+json` hoặc một `ErrorResponse` riêng, hãy đưa vào Pact và bảo đảm `@ControllerAdvice`/exception handler liên quan đã được nạp. Không phải mọi ứng dụng đều mặc định trả cùng định dạng lỗi.

## 12. Validation, `@RequestBody` và converter: chỗ MockMvc có giá trị

Giả sử provider còn có endpoint:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "CUS-7",
  "quantity": 2
}
```

Controller:

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @Min(1) int quantity
) {}

@PostMapping
ResponseEntity<CreateOrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    CreateOrderResponse created = service.create(request);
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(created);
}
```

MockMvc có thể chạy Spring MVC argument resolution, body conversion và Bean Validation khi được cấu hình đúng. Những điều Pact kiểm tra được gồm:

- JSON input có được đọc vào DTO theo contract không?
- Request thiếu trường bắt buộc có trả `400` (hoặc status đã được API cam kết) không?
- `Content-Type` sai có bị từ chối hợp lý không?
- Response `201` và field JSON có được tạo đúng tên/kiểu không?
- Controller advice có chuyển exception thành error envelope mà consumer xử lý được không?

Tuy vậy, nếu phần `service.create(...)` được mock, MockMvc Pact test không chứng minh business validation bên trong service. Với các điều kiện phụ thuộc domain (hạn mức mua, quyền sở hữu, tồn kho), cần bổ sung component/integration test hoặc dùng full-context verification.

## 13. Spring Security: không loại bỏ filter để làm test xanh

Một lỗi thường gặp là `@WebMvcTest` trả `401` hoặc `403` dù Pact cho status `200`. Nguyên nhân có thể là Spring Security filters đang hoạt động, trong khi contract request không có credentials phù hợp.

**Không nên sửa bằng `@AutoConfigureMockMvc(addFilters = false)` theo phản xạ**, đặc biệt khi consumer thực sự phụ thuộc cơ chế authentication/authorization. Làm vậy có thể bỏ qua hành vi HTTP quan trọng.

Các cách tiếp cận có chủ đích:

1. Dùng một **test identity** phù hợp với điều kiện của contract, không nhúng token production vào Pact.
2. Cấu hình Spring Security test support (ví dụ Spring Security Test) và test authentication context cho scenario nếu kiến trúc cho phép.
3. Giữ filters được nạp trong MockMvc và xác minh response của các kịch bản `401/403` nếu consumer xử lý chúng.
4. Nếu phạm vi hợp đồng cố ý loại trừ security, ghi rõ giới hạn và có test security độc lập; đừng gọi đó là bằng chứng full-stack provider verification.

Một assertion `200` chỉ hữu ích khi request đi qua một cấu hình security đủ đại diện cho môi trường mà consumer sẽ gặp. Một số test security context có thể thay thế việc xác thực token qua network; cần xác định ranh giới đã kiểm tra.

## 14. Chọn `@SpringBootTest` + `@AutoConfigureMockMvc` khi cần nhiều bean thật hơn

Không bắt buộc dùng `@WebMvcTest` mới kết hợp được Pact và MockMvc. Khi muốn chạy nhiều thành phần Spring Boot nhưng **vẫn không cần cổng HTTP thật**, có thể sử dụng:

```java
@Provider("order-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class FullContextMockMvcPactTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderFixture orderFixture;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @State("order ORD-42 is paid")
    void preparePaidOrder() {
        orderFixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ví dụ giả định `OrderFixture` được định nghĩa trong test configuration hoặc application context. `webEnvironment = MOCK` cho phép Spring MVC được kiểm tra bằng MockMvc mà không dùng socket server.

**Ưu điểm:** Nhiều bean/service thật được nạp, giúp tránh mock mất hành vi quan trọng.

**Giới hạn:** Vẫn không có TCP/TLS transport thật. Ngoài ra, full context có thể khởi động DB connection, scheduler, message listener hoặc các dependency phụ thuộc môi trường; cần cô lập và kiểm soát chúng. Khi các service mở connection bên ngoài trong lúc test, MockMvc không khiến những kết nối đó tự trở thành mock.

## 15. Chuyển sang `HttpTestTarget` khi cần HTTP server thật

Nếu mục tiêu là provider contract verification qua HTTP, dùng Spring Boot embedded server với `RANDOM_PORT`:

```java
@Provider("order-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class HttpOrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port, "/")
        );
    }

    @State("order ORD-42 is paid")
    void paidOrder() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Với target HTTP, Pact gửi request qua cổng thật, vì vậy có thể kiểm tra hành vi của embedded server, filter chain và ứng dụng theo cấu hình test. Khi endpoint cần TLS, dùng loại HTTPS target phù hợp với **phiên bản Pact JVM** và cấu hình certificate/truststore tương ứng.

Không nhất thiết chạy cả MockMvc và HTTP verification cho mọi interaction. Hãy chọn mức phù hợp với rủi ro và các kiểm thử khác đang có:

- MockMvc cho contract MVC rõ ràng, nhanh, được cô lập.
- HTTP target cho những endpoint quan trọng yêu cầu xác minh wiring đầy đủ hoặc cần kiểm tra behavior qua transport.
- Integration test chuyên dụng cho DB, broker, gateway, TLS, retry và những thuộc tính ngoài Pact matchers.

## 16. Một quyết định thực dụng cho nhóm Java/Spring

Cân nhắc ba tầng:

| Tầng | Cấu hình | Phù hợp khi |
|---|---|---|
| **MVC slice** | `@WebMvcTest` + `MockMvcTestTarget` | Contract phụ thuộc chủ yếu mapping, DTO, validation và error mapping |
| **Full Spring context không qua network** | `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc` + `MockMvcTestTarget` | Muốn giữ nhiều bean thật nhưng không cần socket |
| **HTTP provider** | `@SpringBootTest(RANDOM_PORT)` + `HttpTestTarget`/HTTPS target | Contract cần xác minh endpoint qua mạng thật |

Không có một lựa chọn đúng cho mọi dự án. Một controller trả DTO đơn giản có thể phù hợp với MVC slice; một gateway xác thực, service phụ thuộc serialization phức tạp hoặc cơ chế đăng nhập qua filter chain sẽ cần test đầy đủ hơn.

### Câu hỏi trước khi chọn MockMvc

1. Consumer phụ thuộc những behavior nào?
2. MockMvc test context có chứa **chính những component tạo behavior đó** không?
3. Dependency nào được mock và có test riêng bảo vệ nó không?
4. Pact file thực sự xác minh request/response nào?
5. Có rủi ro nào chỉ xuất hiện trên HTTP server/ingress không?
6. Kết quả provider verification sẽ được publish như bằng chứng của **phạm vi nào**?

Nếu nhóm không trả lời được câu 2 và 3, một bài MockMvc Pact test rất dễ tạo cảm giác an toàn sai.

## 17. Rủi ro của “tự đặt expectation rồi tự trả lại”

Cách viết dễ gây hiểu nhầm:

```java
@State("order ORD-42 is paid")
void state() {
    when(orderReader.findById("ORD-42"))
        .thenReturn(Optional.of(
            new OrderView("ORD-42", "PAID", 125000L)
        ));
}
```

Pact cũng mong chính những trường đó. Test pass chứng minh:

- Spring MVC route đúng tới controller.
- Controller gọi dependency theo ID trong kịch bản.
- DTO được chuyển thành response thỏa Pact.

Nhưng nó **không chứng minh**:

- `OrderReader` thực sự tìm được đơn `ORD-42`.
- Service tính đúng `totalAmount` từ line items.
- Database schema/query xử lý đúng dữ liệu production.
- Logic phân quyền ở service hoạt động nếu service đã bị mock.

Đây không phải lý do cấm dùng Mockito; đó là lý do phải **diễn đạt đúng phạm vi bằng chứng**. Nếu rủi ro thực là “repository mapping làm mất totalAmount”, MockMvc slice với mocked repository/service không bắt được lỗi, nên cần thêm test chạy qua repository thật hoặc HTTP integration.

## 18. Pact body matchers vẫn hoạt động như thế nào?

MockMvc và HTTP target là hai cách **thực thi request**. Matching rules trong Pact không biến mất chỉ vì dùng MockMvc.

Ví dụ consumer đã khai báo:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("id", "ORD-42")
    .stringValue("status", "PAID")
    .integerType("totalAmount", 125000L);
```

Provider trả:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 200000
}
```

Với integer matcher cho `totalAmount`, riêng trường này có thể vẫn đạt, vì giá trị là số nguyên; nhưng nếu consumer phụ thuộc đúng giá trị của đơn cụ thể, matcher kiểu đơn thuần chưa bảo vệ quan hệ nghiệp vụ. Cần exact value, provider state rõ ràng hoặc test domain bổ sung tùy thỏa thuận.

Nếu provider trả:

```json
{
  "id": "ORD-42",
  "status": "CANCELLED",
  "totalAmount": "125000"
}
```

thì `status` có thể vi phạm exact matcher, `totalAmount` vi phạm kiểu JSON integer. MockMvc có thể giúp phát hiện lỗi Jackson/DTO làm đổi `totalAmount` từ number sang string, miễn serializer trong slice đúng với production.

**Không nới matching rule chỉ để một slice test xanh** nếu provider đã làm mất điều consumer cần.

## 19. Header và status: Pact kiểm tra response do MVC tạo

Ngoài JSON body, Pact có thể so:

- HTTP status `200`, `201`, `400`, `404`, v.v.
- `Content-Type` và header khác mà consumer phụ thuộc.
- Request method, path, query, headers và request body.
- Error response có format cố định hoặc matcher cấu trúc phù hợp.

Ví dụ với controller dùng `ResponseEntity.status(HttpStatus.CREATED)`, MockMvc có thể tạo response status `201` để Pact so khớp. Nếu `@RestControllerAdvice` chuyển `MethodArgumentNotValidException` thành body `application/problem+json`, MockMvc có thể chạy đường xử lý ấy khi advice được nạp.

Tuy nhiên, một số header có thể do **proxy/gateway/server container** thêm chứ không do controller tạo. MockMvc sẽ không tự tạo chúng. Không nên viết Pact provider test bằng MockMvc rồi khẳng định đã xác minh header `Strict-Transport-Security` do ingress production thêm vào. Khi header đến từ tầng hạ tầng, cần chọn test target và môi trường tương ứng.

## 20. Những lỗi hay gặp với `@WebMvcTest`

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `NoSuchBeanDefinitionException` cho service | MVC slice không nạp service dependency | Thêm `@MockitoBean`, fake hoặc `@Import` phù hợp |
| Pact không tìm thấy interaction | Sai `@Provider` hoặc Pact source | Kiểm tra provider name và nguồn Pact |
| `MockMvcTestTarget` không tìm thấy class | Sai artifact, Pact version hoặc import | Dùng Pact provider Spring/JUnit 5 artifact tương thích |
| Test khởi chạy nhưng 0 interaction | Thiếu `@TestTemplate`/Pact invocation provider hoặc selector | Kiểm tra test report và cấu hình nguồn Pact |
| `401` hoặc `403` thay vì `200` | Spring Security đang hoạt động nhưng test chưa có credentials | Cấu hình authentication test phù hợp |
| `404` mọi endpoint | Sai path, controller không được nạp, context path khác | Kiểm tra Spring MVC mappings và Pact request |
| `400` với body JSON hợp lệ theo consumer | Binding/validation sai hoặc DTO khác format | Kiểm tra request converter, validation, DTO |
| `415 Unsupported Media Type` | Request `Content-Type` không được controller hỗ trợ | Đồng bộ contract và `consumes`/converter |
| Body thiếu field | DTO serialization hoặc service mock | Kiểm tra ObjectMapper, record/getter và expectation |
| Pact state không chạy | `given` khác tên `@State` hoặc handler không được đăng ký | Đồng bộ tên, kiểm tra extension |
| Error JSON khác production | `@ControllerAdvice` hoặc ObjectMapper riêng không được nạp | Import/cấu hình bean thật vào slice hoặc chọn full context |
| MockMvc Pact pass, staging HTTP fail | Khác filter/container/gateway/service wiring | Thêm HTTP integration/provider verification phù hợp |

Với lỗi binding, hãy phân biệt **controller nhận sai request** với **matching rules bị đặt sai**. Không chỉnh Pact expectation trước khi xác minh request thực mà consumer tạo và response thực mà provider sản sinh.

## 21. Trường hợp `@ControllerAdvice`, custom Jackson và filter

Một MVC slice có thể hoạt động khác production nếu dự án dùng nhiều cấu hình MVC tùy chỉnh:

- Custom `ObjectMapper`/Jackson module, chiến lược đặt tên property, kiểu ngày giờ.
- `@ControllerAdvice` hoặc exception resolver từ package khác.
- `HandlerMethodArgumentResolver` hoặc interceptor riêng.
- Security filter chain hoặc CORS filter.
- Custom message converter cho XML, protobuf, CSV hoặc binary.
- Locale/timezone configuration ảnh hưởng format response.
- Context path hoặc servlet path riêng.

Khi Pact có những expectation phụ thuộc các thành phần đó, cần kiểm tra chúng có được **nạp thực sự** trong MockMvc target hay không. Có thể dùng `@Import` hoặc test configuration để đưa cấu hình cần thiết vào slice. Nếu số lượng cấu hình cần import quá lớn, `@SpringBootTest` hoặc HTTP target có thể dễ quản trị hơn.

**Không tạo riêng một ObjectMapper trong test** với config khác production chỉ để Pact pass. Mục tiêu là bảo vệ serialization consumer thực sự sẽ thấy.

## 22. Multipart, streaming và binary: cân nhắc trước khi chọn

MockMvc có thể kiểm thử Spring MVC multipart handling và byte response trong phạm vi servlet mocks. Nhưng một contract upload/download có thể yêu cầu kiểm tra:

- Multipart boundary do HTTP client thực tạo.
- Kích thước request tối đa do servlet container/proxy giới hạn.
- Streaming/chunked encoding và ngắt kết nối.
- File storage thật, temp file handling và cleanup.
- Range requests, compression hoặc TLS transport.

Những thuộc tính đó có thể không được kiểm chứng đầy đủ bởi MockMvc, dù `@WebMvcTest` parse part và controller trả status đúng. Với contract thông thường chỉ phụ thuộc **part name, media type và response status**, MockMvc có thể hữu ích nếu Pact target/spec/version hỗ trợ cách chuyển multipart phù hợp. Với transport behavior, dùng HTTP integration test hoặc verification qua server.

Không giả định mọi phiên bản Pact JVM có matcher multipart/binary giống JSON body. Hãy xác nhận khả năng của matcher và target đang dùng trước khi tuyên bố đã bao phủ toàn bộ file upload/download.

## 23. Provider state và dữ liệu: tránh race condition

`@State` thường chuẩn bị một tình huống cụ thể trước Pact interaction. Với MVC slice, việc stub mock có thể rất nhanh, nhưng cần để ý state giữa các lần chạy:

- Mockito mock có thể được reset theo lifecycle Spring Test; không phụ thuộc vào stub từ interaction trước.
- Không dùng static/shared stub state giữa nhiều test class.
- Nếu một Pact interaction yêu cầu `PAID` và interaction khác yêu cầu `PENDING`, stub phải phản ánh đúng từng state.
- Khi dùng real repository/full Spring context, dùng fixture ID/namespace riêng để không tranh chấp.
- Không dựa vào data seed không kiểm soát.
- Nếu HTTP request trong server thread dùng transaction khác, `@Transactional` ở JUnit test không tự giải quyết visibility/rollback.

Ví dụ Pact có hai given:

```text
given: "order ORD-42 is paid"
given: "order ORD-404 does not exist"
```

Đây là **hai trạng thái cho hai interaction khác nhau** trong ví dụ này, không phải yêu cầu chạy đồng thời trong cùng một interaction. Nếu không cô lập, stub của trạng thái thứ nhất có thể ảnh hưởng kỳ vọng thứ hai.

Các state handlers nên có tên phản ánh nghiệp vụ và không tiết lộ cơ chế database nội bộ. Điều đó giúp consumer và provider thay đổi triển khai độc lập.

## 24. Kết nối Pact Broker và quyết định triển khai

Một chu trình thường gặp:

```mermaid
flowchart TD
    C["Consumer test tạo Pact"] --> P["Publish Pact + consumer version"]
    P --> B["Pact Broker"]
    X["Provider build + test context"] --> V["Pact JUnit 5 verification"]
    B --> V
    V --> M["MockMvcTestTarget hoặc HttpTestTarget"]
    M --> R["Response thực từ lớp được kiểm thử"]
    R --> Q["Matching rules"]
    Q --> Y["Publish verification + provider version"]
    Y --> B
    B --> D["Đánh giá khả năng deploy"]
```

Pipeline cần:

1. Chạy consumer test để tạo Pact được quản lý theo version.
2. Lấy đúng Pact cho provider build qua Broker hoặc nguồn thống nhất.
3. Chạy provider verification với target phù hợp phạm vi kiểm tra.
4. Xác nhận **có interactions thực sự được chạy**; tránh “0 tests” giả thành công.
5. Publish verification với **provider version** cụ thể.
6. Sử dụng thông tin Broker và quy trình `can-i-deploy` để đánh giá tổ hợp version có bằng chứng tương thích hay chưa.
7. Chạy các test khác cho những phần đã bị MockMvc test cắt giảm: repository, bảo mật, message broker, TLS/gateway.

**Pact Broker không tự biết MockMvc slice đã mock service nào**. Kết quả verification trong Broker phải được đội kỹ thuật hiểu đúng phạm vi. Nếu các phần bị mock chứa rủi ro lớn, cần bổ sung test hoặc nâng target lên HTTP trước khi tin vào kết quả triển khai.

## 25. Phân biệt với Spring Cloud Contract

Spring Cloud Contract (SCC) cũng hỗ trợ kiểm thử provider ở Spring MVC/MockMvc, nhưng dùng **contract DSL, verifier plugin và cơ chế sinh test** riêng. Không thể dùng `MockMvcTestTarget` của Pact thay trực tiếp cho SCC verifier.

| Nhu cầu | Pact + MockMvc | Spring Cloud Contract |
|---|---|---|
| Nguồn hợp đồng | Pact consumer interactions | SCC DSL do quy trình nhóm quản lý |
| Gọi MVC layer | `MockMvcTestTarget` trong provider JUnit 5 | Generated test có thể dùng MockMvc theo test mode |
| Kiểm tra kết quả | Pact matching rules | Matcher/expectation trong SCC DSL |
| Stub cho consumer | Pact MockServer trong consumer test | SCC Stub Runner/stubs được sinh |
| Quản lý kết quả theo consumer/provider versions | Pact Broker | Version artifact/stub, CI và quy trình riêng |
| Fixture ở provider | `@State` Pact | Cấu hình fixture/base test theo SCC |

Hai giải pháp có thể cùng xuất hiện trong tổ chức, nhưng phải giữ rõ ranh giới. Đừng dùng `@State` của Pact để thay thế test setup của SCC mà không có cơ chế tích hợp cụ thể.

## 26. Bài tập: chọn target cho ba trường hợp

### Tình huống A — API tra cứu đơn đơn giản

Controller trả `OrderView` từ `OrderReader`. Logic tìm/đọc đơn đã được kiểm thử riêng bằng component test với database. Rủi ro contract chính là path, JSON field name và status.

**Lựa chọn phù hợp:** `@WebMvcTest` + `MockMvcTestTarget` với dependency fake/mock có kiểm soát. Có thể giữ provider verification nhanh và được cô lập, đồng thời công bố rõ phạm vi.

### Tình huống B — API có filter kiểm tra JWT và phân quyền theo tenant

Controller dựa vào token, security filters, service xác định tenant và repository thật. Consumer cần phân biệt `200`, `401` và `403`.

**Lựa chọn phù hợp:** Ưu tiên cấu hình đầy đủ hơn với Spring Security và các test phù hợp; có thể dùng full-context MockMvc nếu filter và authorization logic thực sự hiện diện. Nếu cần xác minh transport/ứng dụng end-to-end, chọn HTTP target. Không tắt filter chỉ để đạt `200`.

### Tình huống C — Download file PDF qua HTTPS ingress

Ứng dụng tạo PDF, qua reverse proxy có path rewrite và giới hạn kích thước, client cần body PDF hợp lệ và download headers đúng.

**Lựa chọn phù hợp:** MockMvc có thể kiểm tra controller và response byte ở mức thành phần; nhưng cần thêm integration/HTTP test qua target phù hợp cho TLS, ingress, streaming, headers từ proxy và cấu trúc file thực. Không xem MockMvc slice như bằng chứng đầy đủ.

### Bài tập sửa lỗi

Code ban đầu:

```java
@Provider("order-service")
@WebMvcTest(OrderController.class)
class OrderProviderTest {
    @Autowired MockMvc mockMvc;

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Những điểm thiếu có thể cần bổ sung:**

- Nguồn Pact (`@PactFolder` hoặc `@PactBroker` theo dự án).
- `@BeforeEach` đăng ký `new MockMvcTestTarget(mockMvc)`.
- Bean dependency mà controller cần; không được có sẵn một cách giả định.
- `@State` tương ứng với các `given` trong Pact.
- Cấu hình authentication/exception handlers nếu controller phụ thuộc chúng.
- Báo cáo xác nhận có interaction thực sự được verify.

Khi bổ sung, hãy kiểm tra response được tạo **qua đúng controller**, không phải một stub HTTP khác.

## 27. Checklist trước khi dùng MockMvc cho provider contract verification

- [ ] Đã xác định rõ **phạm vi muốn chứng minh** là MVC layer hay HTTP provider đầy đủ.
- [ ] Pact source và `@Provider` khớp với consumer/provider names thực.
- [ ] Dependency Pact provider Spring/JUnit 5 hỗ trợ `MockMvcTestTarget`.
- [ ] JUnit 5 `@TestTemplate`/`PactVerificationInvocationContextProvider` thực sự chạy.
- [ ] `MockMvc` được Spring inject hoặc dựng với MVC components phù hợp; target đăng ký trước `verifyInteraction()`.
- [ ] Các `@State` phản ánh given và chuẩn bị fixture đúng với interaction.
- [ ] `@WebMvcTest` có controller, advice, converter, filter, validation mà contract phụ thuộc.
- [ ] Mỗi dependency mock đã được kiểm tra xem có đang làm mất rủi ro cần phát hiện hay không.
- [ ] Spring Security không bị tắt tùy tiện để né `401/403`.
- [ ] Không dùng consumer MockServer như provider target.
- [ ] Không coi MockMvc là test socket, container, gateway, HTTPS hoặc broker.
- [ ] Với full-context MockMvc, kiểm soát database/queue/client ngoài và setup/cleanup.
- [ ] Khi fail, phân biệt lỗi thiếu bean, request mapping, body mismatch, state và security.
- [ ] Có thông tin số interaction thực chạy, Pact source, provider version và kết quả verification.
- [ ] Các contract liên quan được xác minh và kết quả được publish đúng version nếu dùng Pact Broker.
- [ ] Có kiểm thử riêng cho những phần không được MockMvc bao phủ, nhất là service/repository thật, security và network.

**Ghi nhớ:** Xác minh controller bằng **MockMvc** là một lựa chọn hữu ích khi hợp đồng tập trung vào **hành vi của Spring MVC** và nhóm có thể chủ động kiểm soát phần dependency bị mock. Pact `MockMvcTestTarget` đưa các request của provider verification vào MockMvc rồi so response với Pact, không cần mở cổng HTTP thật. Nếu consumer phụ thuộc đến hành vi service, database, filter production, TLS hay gateway, cần mở rộng test context hoặc chuyển sang `HttpTestTarget`/HTTPS target và kiểm thử tích hợp phù hợp. Chọn đúng ranh giới xác minh mới giúp Pact Broker và CI/CD có **bằng chứng tương thích đáng tin**, thay vì chỉ có một bài test chạy nhanh và xanh.
