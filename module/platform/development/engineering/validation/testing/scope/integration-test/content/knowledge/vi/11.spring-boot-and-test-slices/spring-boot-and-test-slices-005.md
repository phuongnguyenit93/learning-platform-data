# @WebFluxTest cho lớp web reactive

> **Chương:** Spring Boot và test slice  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi học:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích **@WebFluxTest** là một Spring Boot **test slice** cho lớp web reactive, không phải phép kiểm thử toàn bộ ứng dụng.
2. Dùng **WebTestClient** xác minh routing, JSON serialization/deserialization, validation, HTTP status và xử lý lỗi qua Spring WebFlux.
3. Thay thế service ngoài slice bằng mock có kiểm soát, hiểu vì sao **Mono/Flux** cần được stub bằng publisher phù hợp.
4. Biết khi nào cần đưa **@ControllerAdvice**, **WebFilter**, security configuration hoặc functional router vào slice và cách tránh tạo context quá lớn.
5. Chọn giữa **@WebFluxTest**, **@SpringBootTest**, các slice persistence và Testcontainers dựa trên mục tiêu chứng minh tương tác thực giữa API, service, database, Kafka.
6. Thiết kế test nhanh, tách biệt fixture, ít phụ thuộc thứ tự, có báo cáo đáng tin trong CI.

## 1. Bài toán: muốn kiểm chứng lớp HTTP reactive nhưng chưa cần toàn hệ thống

Một backend Spring WebFlux nhận request HTTP, giải mã JSON, ràng buộc input, đi qua filter/security và gọi application service. Service có thể trả về **Mono** (không hoặc một phần tử) hoặc **Flux** (nhiều phần tử), lấy dữ liệu từ R2DBC/PostgreSQL hoặc xử lý message.

Ví dụ **POST /v1/reservations** nhận mã đơn, SKU và số lượng cần giữ. Những rủi ro ở **lớp web** bao gồm:

- Request đi vào sai handler hoặc binding nhầm tên field, path variable.
- JSON thiếu **quantity** vẫn được chấp nhận không đúng hợp đồng.
- Controller trả **200** trong khi hợp đồng yêu cầu **201**.
- Một **Mono.empty()** từ service dẫn đến body rỗng nhưng status không đúng.
- Một lỗi nghiệp vụ được publish qua **Mono.error(...)** bị ánh xạ thành **500** thay vì **409**.
- Header, content type, filter, authentication/authorization hoặc cấu trúc JSON không tuân hợp đồng.

Để phát hiện những lỗi này, không nhất thiết phải khởi động PostgreSQL, Kafka và toàn bộ application service. Ta có thể khởi tạo riêng **web layer** và dùng mock tại ranh giới service.

**@WebFluxTest** là công cụ của Spring Boot để dựng **một phần ApplicationContext tập trung vào Spring WebFlux MVC tương ứng theo mô hình reactive**: controller, thành phần web cần thiết, codec và cơ chế kiểm thử HTTP của WebFlux, thay vì quét mọi **@Service**, **@Repository** hay hạ tầng persistence.

Vì vậy, bài test dùng @WebFluxTest được gọi chính xác là **web slice test** hoặc **component integration test cho web layer**. Nó kiểm tra nhiều thành phần web thật phối hợp với nhau nhưng **không chứng minh service/database/message broker thật đang hoạt động**.

## 2. Slice test nằm ở đâu trong chiến lược integration test?

~~~mermaid
flowchart LR
    W[WebTestClient] --> F[WebFilter/Security]
    F --> C[Reactive Controller]
    C --> M[Mock application service]
    S[Full application test] --> A[Reactive API + real service]
    A --> R[R2DBC Repository]
    R --> DB[(PostgreSQL Testcontainers)]
    A --> K[(Kafka Testcontainers nếu có)]
~~~

Hai đường đi trong sơ đồ giải quyết **hai câu hỏi khác nhau**:

| Câu hỏi | Công cụ phù hợp | Điều chứng minh được |
|---|---|---|
| JSON request có được bind và validate đúng? | **@WebFluxTest + WebTestClient** | HTTP binding, validation và response của web layer |
| Controller mapping lỗi nghiệp vụ thành status đúng? | **@WebFluxTest** + mock publisher/error | Controller, exception handler và HTTP contract |
| Filter/security của web layer có xử lý request đúng? | **@WebFluxTest** + cấu hình/filter/security cần thiết | Những filter thật được đưa vào test slice |
| SQL/migration/constraint có hoạt động đúng với PostgreSQL? | **@DataR2dbcTest** (nếu phù hợp) hoặc integration test với DB thật | Repository và dependency persistence trong phạm vi đã nạp |
| HTTP → service → repository có ghi đúng dữ liệu? | **@SpringBootTest** + PostgreSQL Testcontainers | Luồng tích hợp trong ứng dụng, DB thật |
| Kafka consumer có nhận và áp dụng event? | Spring integration test với Kafka và dependency thật | Kết quả xử lý ở consumer, không chỉ publisher mock |
| Hai dịch vụ thực tương tác đúng sau deploy? | System integration test với cả hai ứng dụng và phụ thuộc | Trạng thái liên hệ thống trong môi trường kiểm thử |

**Web slice nhỏ không phải test “kém chất lượng”.** Nó cung cấp phản hồi nhanh và chính xác về web contract. Điều cần tránh là suy rộng từ kết quả slice sang hành vi ngoài phạm vi, chẳng hạn “đã kiểm thử transaction PostgreSQL” khi repository thực bị thay bằng mock.

## 3. @WebFluxTest nạp những gì?

Khi sử dụng **@WebFluxTest(controllers = SomeController.class)**, Spring Boot tập trung cấu hình context cho một hoặc một nhóm **@Controller / @RestController**. Những thành phần web như **@ControllerAdvice**, JSON components/converters, cấu hình WebFlux và các WebFilter có thể được nhận diện theo quy tắc slice auto-configuration và component scanning.

Điều **không nên giả định**:

- Slice **không** tự load mọi bean **@Service**, **@Component** nghiệp vụ, repository hoặc kết nối database.
- Slice **không** tự chứng minh **Kafka producer/consumer**, cache và service bên ngoài chạy thật.
- Nếu controller inject một service không được nạp, Spring sẽ báo thiếu bean trừ khi bạn **cung cấp mock/bean test**.
- Chọn controller cụ thể **không bảo đảm** mọi filter/advice/custom security policy của toàn ứng dụng đều được nạp; cần kiểm tra danh sách bean và import chính xác thành phần thuộc mục tiêu test.
- **@WebFluxTest** không tự mở HTTP server nghe trên cổng mạng. **WebTestClient** trong slice giao tiếp với WebFlux handler trong test application context.

### Phân biệt với @WebMvcTest

| Nội dung | @WebFluxTest | @WebMvcTest |
|---|---|---|
| Web stack | **Spring WebFlux** reactive | **Spring MVC** servlet |
| Công cụ HTTP test phổ biến | **WebTestClient** | **MockMvc** |
| Kiểu trả về thường gặp | **Mono**, **Flux**, ResponseEntity, reactive types khác | ResponseEntity, object hoặc async servlet handlers |
| Filter/infrastructure | WebFilter, WebFluxConfigurer, WebExceptionHandler... theo slice | Servlet Filter, HandlerInterceptor, MVC config... |
| Phù hợp | Ứng dụng/controller chạy trên WebFlux | Ứng dụng/controller chạy trên Spring MVC |

Không lựa chọn @WebFluxTest chỉ vì controller sử dụng một **Mono** mà ứng dụng thực tế lại được Boot cấu hình bằng stack MVC. Nếu **spring-boot-starter-web** và **spring-boot-starter-webflux** cùng có mặt, Spring Boot thường ưu tiên loại ứng dụng servlet/MVC trong cấu hình mặc định; hãy kiểm tra web stack thực sự của SUT.

## 4. Ví dụ nghiệp vụ: API giữ hàng

Ta dùng một hợp đồng minh họa cho **Inventory Reservation**:

| HTTP | Ý nghĩa | Kỳ vọng |
|---|---|---|
| **POST /v1/reservations** | Tạo reservation cho một đơn | **201**, JSON có reservationId và status |
| **GET /v1/reservations/{orderId}** | Tra cứu reservation theo mã đơn | **200** và JSON khi có kết quả |
| GET orderId không tồn tại | Không tìm thấy reservation | **404** |
| POST với quantity không dương | Input không hợp lệ | **400**, không gọi service |
| POST với service báo hết hàng | Lỗi nghiệp vụ | **409**, code **OUT_OF_STOCK** |

Quy ước response/status là **hợp đồng giả định của bài học**, không bắt buộc cho mọi ứng dụng. Trong dự án thật, điều chỉnh test theo API contract được các nhóm thống nhất.

Sơ đồ luồng web slice:

~~~text
WebTestClient
    |
    v
WebFlux handler mapping
    |
    +--> Codec: đọc JSON thành ReservationRequest
    +--> Bean Validation
    +--> Controller
             |
             +--> ReservationService (mock trả Mono)
             |
             +--> Exception handler cho lỗi nghiệp vụ
    |
    v
HTTP status, headers, JSON response
~~~

Trong bài web slice, **fixture** thường là **request JSON** và trạng thái trả về từ service mock; chưa cần insert **stock** hay **reservation** vào PostgreSQL. Với full integration test, fixture sẽ chuyển thành dữ liệu thật và state thật ở DB/broker.

## 5. Mã production tối thiểu: contract và controller reactive

Ví dụ dùng Java **record**, Spring Boot tương thích với WebFlux và Jakarta Bean Validation. Để tạo request validation, project cần dependency validation phù hợp (ví dụ Spring Boot validation starter trong nhánh Boot 3.x). Các lớp dưới chỉ minh họa hợp đồng/đường web; service implementation thực không thuộc phạm vi slice.

### 5.1. DTO và service boundary

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import reactor.core.publisher.Mono;

record ReservationRequest(
        @NotBlank String orderId,
        @NotBlank String sku,
        @NotNull @Positive Integer quantity
) {}

record ReservationResponse(
        String reservationId,
        String orderId,
        String status
) {}

interface ReservationService {
    Mono<ReservationResponse> reserve(ReservationRequest request);
    Mono<ReservationResponse> findByOrderId(String orderId);
}
~~~

Việc dùng **Integer** giúp **@NotNull** từ chối **quantity** bị thiếu hoặc null, trong khi **@Positive** từ chối **0** và số âm. Nếu dùng primitive **int**, một số đường binding có thể mặc định thiếu field thành 0 nên khó phân biệt “thiếu” và “gửi 0”. Đây là vấn đề hợp đồng input cần kiểm thử qua HTTP.

### 5.2. Controller WebFlux

~~~java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping
    Mono<ResponseEntity<ReservationResponse>> reserve(
            @Valid @RequestBody ReservationRequest request) {
        return service.reserve(request)
                .map(body ->
                    ResponseEntity.status(HttpStatus.CREATED).body(body)
                );
    }

    @GetMapping("/{orderId}")
    Mono<ResponseEntity<ReservationResponse>> getByOrderId(
            @PathVariable String orderId) {
        return service.findByOrderId(orderId)
                .map(ResponseEntity::ok)
                .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

Chú ý đến **Mono.empty()** ở GET: thay vì trả thành công nhưng không có body, controller chuyển nó thành **404** qua **defaultIfEmpty(...)**. Đây là **quyết định tại web layer** có thể được kiểm thử không cần PostgreSQL thật.

Đối với POST, ví dụ giả định service luôn phát ra một kết quả khi tạo thành công hoặc **Mono.error(...)** khi thất bại; nếu service trả **Mono.empty()**, handler có thể không tạo status/body theo kỳ vọng. Trường hợp này cần quy tắc xử lý riêng theo hợp đồng, không nên mặc định coi empty publisher là thành công.

### 5.3. Ánh xạ lỗi nghiệp vụ

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String message) {
        super(message);
    }
}

record ApiError(String code, String message) {}

@RestControllerAdvice
class ReservationExceptionAdvice {
    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ApiError> outOfStock(OutOfStockException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ApiError("OUT_OF_STOCK", ex.getMessage()));
    }
}
~~~

Điểm cần kiểm tra: khi service **phát ra lỗi qua publisher**, WebFlux pipeline chuyển tới **@ExceptionHandler**, trả **409** kèm JSON có code cụ thể. Trong slice test, nên chủ động **@Import** advice nếu muốn chắc chắn cấu hình cần thử được nạp. Những lỗi validation của framework có thể theo một format khác với ApiError ở đây, trừ khi ứng dụng định nghĩa handler chung.

## 6. Test bằng @WebFluxTest và WebTestClient

Đoạn test sau giả định **Spring Boot 3.4+ với Spring Framework 6.2+**, có **@MockitoBean** trong Spring Test. Ở các dự án Spring Boot 3.x cũ hơn, có thể dùng **@MockBean** của Spring Boot nếu phiên bản đó hỗ trợ; **@MockBean** đã được đánh dấu deprecated trong các nhánh mới hơn, nên lựa chọn đúng theo version đang dùng. Không nên copy đồng thời cả hai annotation cho cùng dependency.

Test dùng **WebTestClient** để gửi request vào **WebFlux context**, không mở cổng HTTP thật. Giả định ví dụ không bật Spring Security; nếu ứng dụng có security filter chain, cần chuẩn bị authentication/CSRF và cấu hình slice phù hợp (mục 9).

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@WebFluxTest(controllers = ReservationController.class)
@Import(ReservationExceptionAdvice.class)
class ReservationControllerWebFluxTest {

    @Autowired WebTestClient client;
    @MockitoBean ReservationService service;

    @Test
    void validRequestReturns201AndJson() {
        var request = new ReservationRequest("ORD-42", "SKU-42", 2);
        var response = new ReservationResponse(
                "RSV-42", "ORD-42", "RESERVED");
        when(service.reserve(request)).thenReturn(Mono.just(response));

        client.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(request)
                .exchange()
                .expectStatus().isCreated()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
                .expectBody()
                .jsonPath("$.reservationId").isEqualTo("RSV-42")
                .jsonPath("$.orderId").isEqualTo("ORD-42")
                .jsonPath("$.status").isEqualTo("RESERVED");

        verify(service).reserve(request);
    }

    @Test
    void missingReservationBecomes404() {
        when(service.findByOrderId("ORD-MISSING"))
                .thenReturn(Mono.empty());

        client.get()
                .uri("/v1/reservations/ORD-MISSING")
                .exchange()
                .expectStatus().isNotFound();

        verify(service).findByOrderId("ORD-MISSING");
    }

    @Test
    void zeroQuantityIsRejectedBeforeService() {
        var invalid = new ReservationRequest(
                "ORD-INVALID", "SKU-42", 0);

        client.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(invalid)
                .exchange()
                .expectStatus().isBadRequest();

        verifyNoInteractions(service);
    }

    @Test
    void outOfStockMapsReactiveErrorTo409() {
        var request = new ReservationRequest("ORD-43", "SKU-42", 4);
        when(service.reserve(request))
                .thenReturn(Mono.error(
                    new OutOfStockException("Không đủ hàng")
                ));

        client.post()
                .uri("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(request)
                .exchange()
                .expectStatus().isEqualTo(409)
                .expectBody()
                .jsonPath("$.code").isEqualTo("OUT_OF_STOCK")
                .jsonPath("$.message").isEqualTo("Không đủ hàng");

        verify(service).reserve(request);
    }
}
~~~

**Bốn điều quan trọng về ví dụ:**

1. **@WebFluxTest** nạp web slice chứa **ReservationController**. Service không được nạp thật vì không thuộc web slice, nên **@MockitoBean** cung cấp một mock.
2. **WebTestClient** thực thi request qua routing, binding, validation, controller và advice. Đây là tương tác giữa các thành phần web thật, không chỉ gọi trực tiếp một method Java.
3. Mock trả **Mono.just(...)**, **Mono.empty()** hoặc **Mono.error(...)** để mô tả ba tình huống ở **ranh giới controller/service**. Không có truy vấn DB nào trong các test này.
4. **verifyNoInteractions(service)** ở case input invalid giúp chứng minh validation đã chặn request trước khi service được gọi. Đối với hệ thống có filter/security, test phải đảm bảo response 400 thực sự đến từ validation, không phải request bị chặn bởi security trước đó.

### 6.1. Vì sao dùng Mono.error(...) thay vì throw ngay lúc stub?

Trong Reactor, lỗi thường là một **tín hiệu trong publisher** được phát khi subscribe. Nếu bạn muốn kiểm tra controller xử lý lỗi từ một pipeline reactive, dùng **Mono.error(new OutOfStockException(...))** phản ánh giao diện reactive thực tế.

Một exception bị ném đồng bộ khi gọi **service.reserve(...)** có thể được WebFlux xử lý ở một đường khác, nhưng nó **không giống** publisher phát ra error khi subscribe. Chọn kiểu lỗi phù hợp điều cần chứng minh.

### 6.2. Nếu cần kiểm tra Flux trả nhiều phần tử

Với một API danh sách, service có thể trả **Flux<ReservationResponse>**:

~~~java
// Trong service mock:
when(service.listBySku("SKU-42"))
    .thenReturn(Flux.just(firstReservation, secondReservation));

// Trong WebTestClient:
client.get().uri("/v1/reservations?sku=SKU-42")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$[0].reservationId").isEqualTo("RSV-1")
    .jsonPath("$[1].reservationId").isEqualTo("RSV-2");
~~~

Đây là **minh họa mở rộng**, giả định controller thực có endpoint, service method và các object tương ứng; không phải đoạn có thể dán nguyên vào lớp ví dụ ở trên mà không bổ sung implementation.

Nếu API dùng **streaming** như Server-Sent Events hoặc NDJSON thay vì gom toàn bộ Flux thành JSON array, cách assertion phải phù hợp với định dạng stream và đặc tính hủy subscription, không dùng JSONPath array một cách máy móc.

## 7. Thiết kế ma trận test cho web contract

Thay vì chỉ kiểm tra một request thành công, hãy mô tả các lớp hành vi khác nhau:

| Scenario | Fixture từ service mock | HTTP request | Assertion ở lớp web |
|---|---|---|---|
| **Tạo thành công** | **Mono.just(response)** | POST JSON hợp lệ | 201; JSON/headers đúng; service nhận DTO đã bind |
| **Input thiếu quantity** | Không cần stub service | POST JSON thiếu field | 400 do validation; service không được gọi |
| **Quantity = 0** | Không cần stub service | POST quantity 0 | 400; không gọi service |
| **Request JSON sai cú pháp** | Không cần stub service | POST JSON malformed | 400; binding không gọi service |
| **Thiếu Content-Type hợp lệ** | Không cần stub service | POST body sai media type | 415 nếu contract/handler yêu cầu JSON và request không được chấp nhận |
| **GET có dữ liệu** | **Mono.just(response)** | GET theo orderId | 200; JSON đúng |
| **GET không có dữ liệu** | **Mono.empty()** | GET orderId không tồn tại | 404 theo hợp đồng ví dụ |
| **Hết hàng** | **Mono.error(OutOfStockException)** | POST hợp lệ | 409, error code chuẩn |
| **Service lỗi không dự kiến** | **Mono.error(...)** | POST hợp lệ | 5xx/hình dạng lỗi theo chính sách ứng dụng; không lộ thông tin nhạy cảm |
| **Security từ chối** | Không cần stub service | Request thiếu/không đủ quyền | 401 hoặc 403 đúng chính sách; không gọi service |
| **Filter thêm header** | Mock không liên quan | GET/POST qua WebFilter | Header và hành vi filter thực đã nạp |

Một test không nên cố xác nhận tất cả các thuộc tính theo cách mơ hồ. Ví dụ test **quantity=0** cần biết **400 do validation**, không phải **403 do CSRF**. Khi có nhiều lớp middleware, hãy cấp fixture auth/CSRF phù hợp hoặc kiểm tra thông tin response để phân biệt nguyên nhân.

### 7.1. Test raw JSON để chứng minh field thực sự vắng mặt

Test dùng **bodyValue(new ReservationRequest(...))** thường serialize đủ field của record. Muốn thử trường hợp **quantity bị thiếu**, hãy gửi **JSON literal**:

~~~java
@Test
void missingQuantityIsBadRequest() {
    client.post()
        .uri("/v1/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("""
            {"orderId":"ORD-EMPTY","sku":"SKU-42"}
            """)
        .exchange()
        .expectStatus().isBadRequest();

    verifyNoInteractions(service);
}
~~~

Đây là method bổ sung có thể đặt trong lớp **ReservationControllerWebFluxTest** của mục 6. **quantity vắng mặt** và **quantity = 0** là hai đầu vào khác nhau; theo hợp đồng chúng có thể cùng trả 400 nhưng thuộc hai lỗi validation riêng.

Khi dùng **@NotNull**, **@Positive** và Jakarta Validation, cần bảo đảm dependency Bean Validation thực sự có mặt. Nếu validation provider không được cấu hình đúng, bài test có thể phát hiện input sai không bị chặn dù annotation trên DTO vẫn hiện diện.

### 7.2. Phân biệt những trường hợp “rỗng”

Trong reactive web, **rỗng** có nhiều ý nghĩa:

- **Request body không có**: chưa chắc giống một JSON object thiếu trường. Với required body, thường bị framework từ chối trước khi gọi method.
- **Một field null**: cần kiểm tra constraint và binding theo kiểu DTO, ví dụ **Integer** kết hợp **@NotNull**.
- **Flux.empty()**: có thể là danh sách rỗng hợp lệ, với API list có JSON **[]** hoặc stream không phát event tùy cách controller trả body.
- **Mono.empty()** khi tìm một resource: controller cần quyết định status **404** hoặc cách diễn đạt resource vắng mặt theo hợp đồng.
- **Mono.error(...)**: tín hiệu lỗi bất đồng bộ, cần ánh xạ qua exception handler.

Không nên viết assertion kiểu “cứ không có dữ liệu là trả 404”: với API danh sách, **200 []** thường hợp lý; với API lấy một đối tượng cụ thể, **404** có thể đúng.

## 8. Reactive semantics: WebTestClient kiểm tra gì và không kiểm tra gì?

### 8.1. WebTestClient kiểm tra hợp đồng HTTP

**WebTestClient** có API fluent:

~~~text
client.get()/post()/put()/delete()
      → uri(...)
      → headers/contentType/bodyValue(...)
      → exchange()
      → expectStatus()/expectHeader()/expectBody()
~~~

Trong một **@WebFluxTest**, nó gửi request qua hạ tầng WebFlux đã dựng trong ApplicationContext. Những nội dung có thể xác minh gồm:

- **Handler mapping**: đường dẫn, HTTP method, query/path variables.
- **Codec**: chuyển JSON ↔ DTO, định dạng response và content type.
- **Bean Validation**: kiểm tra input trước khi gọi logic nghiệp vụ.
- **Controller composition**: mapping response và publisher từ service thành HTTP response.
- **Controller advice/web exception handlers** được nạp: mã lỗi và error payload.
- **WebFilter/Security** được nạp: auth, header, logging/tracing hoặc chính sách của tầng web.

WebTestClient **không tự chứng minh**:

- Hành vi của database, transaction, constraint, migration hoặc isolation.
- Serializer/consumer của Kafka ngoài slice.
- Server thực đã bind port trên mạng, TLS, proxy, load balancer hoặc DNS.
- Một publisher từ service thật có xử lý scheduler/backpressure đúng hay không nếu service bị mock.

### 8.2. Không gọi block() trong reactive HTTP handler chỉ để làm test dễ viết

Một controller reactive nên **trả publisher** để WebFlux subscribe và xử lý bất đồng bộ. Nếu trong handler gọi **.block()** trên event-loop thread, có thể làm nghẽn khả năng xử lý request và gây lỗi runtime. Slice test có thể phát hiện một số vấn đề khi chúng xảy ra, nhưng nó không phải phép đo load/performance đầy đủ.

Nếu cần kiểm tra phép biến đổi một chuỗi **Mono/Flux** phức tạp, hãy viết test ở tầng service với **StepVerifier**; nếu cần kiểm tra contract HTTP, dùng **WebTestClient**. Hai loại assertion có vai trò bổ trợ:

| Mục tiêu | Công cụ thường phù hợp |
|---|---|
| HTTP status, header, JSON body | **WebTestClient** |
| Thứ tự giá trị từ publisher, completion, error, cancellation | **StepVerifier** hoặc các công cụ Reactor Test |
| Virtual time cho operator delay/retry/backoff | **StepVerifier.withVirtualTime** khi publisher được xây đúng cách |
| Query R2DBC, transaction thật | Spring integration test + R2DBC/PostgreSQL thật |
| Toàn bộ đường HTTP → DB → Kafka | **@SpringBootTest** với phụ thuộc thật trong phạm vi đã chọn |

### 8.3. API streaming và cancellation

Với Server-Sent Events (**text/event-stream**) hoặc NDJSON, response có thể không bao giờ “hoàn tất” theo nghĩa một JSON document. Cách tiếp cận là lấy **FluxExchangeResult** và kiểm tra các phần tử mong đợi rồi hủy subscription có chủ đích:

~~~java
// Minh họa API streaming: yêu cầu endpoint, DTO và dữ liệu tương ứng.
var result = client.get()
    .uri("/v1/reservation-events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .exchange()
    .expectStatus().isOk()
    .returnResult(ReservationEventView.class);

StepVerifier.create(result.getResponseBody())
    .expectNextCount(2)
    .thenCancel()
    .verify();
~~~

Đây là đoạn minh họa, **không** thuộc controller mục 5 nếu chưa bổ sung endpoint **/v1/reservation-events** và kiểu **ReservationEventView**. Nó cho thấy không nên dùng **expectBody().jsonPath("$[1]...")** với một stream vô hạn.

Đối với test cancellation, timeout và virtual time, cần đảm bảo nguồn publisher do test điều khiển; nếu mock trả sẵn một **Flux.just(...)**, test chỉ chứng minh việc HTTP layer serialize các phần tử, không chứng minh backpressure của hệ thống thực dưới tải.

## 9. Spring Security, WebFilter và @ControllerAdvice trong slice

### 9.1. Web security có thể làm test thất bại trước controller

Nếu dự án có Spring Security trên classpath, **@WebFluxTest** có thể áp dụng auto-configuration và security filter chain theo cấu hình được nạp. Khi đó một request POST không có authentication hoặc CSRF token có thể bị chặn **401/403** trước khi request đi đến Bean Validation.

Do đó, trước khi đánh giá một test là “validation sai”, cần xác định:

1. Có **SecurityWebFilterChain** nào được nạp trong slice?
2. Chính sách authorization cho endpoint là gì?
3. Request test đã cung cấp user/role/JWT hoặc CSRF token khi cần chưa?
4. Custom security configuration của ứng dụng có được đưa vào test slice không?

Với **spring-security-test** của reactive stack, có thể cấu hình một mock authenticated user và CSRF token ngay trên WebTestClient:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

// Minh họa khi ứng dụng yêu cầu USER và CSRF cho POST.
client.mutateWith(mockUser("tester").roles("USER"))
    .mutateWith(csrf())
    .post()
    .uri("/v1/reservations")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(new ReservationRequest("ORD-S", "SKU-42", 2))
    .exchange()
    .expectStatus().isCreated();
~~~

Mẫu trên phụ thuộc chính sách security thật và service mock đã được stub kết quả tương ứng. **Đừng giả định mọi POST đều phải có CSRF**: một API stateless dùng bearer token có thể cấu hình tắt CSRF; test phải phù hợp chính sách ứng dụng.

### 9.2. Test policy thật thay vì vô hiệu hóa security tùy tiện

Nếu mục tiêu là xác minh **web authorization**, phải đưa chính **security configuration** cần thử vào context (nếu slice không tự nạp), cùng các collaborator cần thiết. Có thể dùng **@Import** với cấu hình security và mock service phụ thuộc.

Nếu security không thuộc mục tiêu cụ thể của một test mapping, test vẫn nên thiết lập authenticated request hoặc môi trường test hợp lệ, thay vì mặc định tắt toàn bộ security mà không ghi rõ điều gì bị loại khỏi bằng chứng.

Với JWT resource server, có thể sử dụng các công cụ test hỗ trợ **mockJwt()** hoặc một cơ chế authentication phù hợp. Test với mock security context chỉ chứng minh logic filter/policy được nạp trong slice; nó không tự chứng minh IdP, token signature, JWKS fetch, TLS hoặc audience verification với nhà cung cấp danh tính thật.

### 9.3. Advice và WebFilter có thể bị cấu hình thiếu hoặc quá rộng

Đối với **@ControllerAdvice**, hãy assert cả **HTTP status** và **mã lỗi** trong response. Trong ví dụ, **@Import(ReservationExceptionAdvice.class)** làm mục tiêu test rõ ràng và giảm nguy cơ phải dựa vào package scanning ngoài phạm vi.

Với **WebFilter**, hãy xác định filter nào ảnh hưởng hợp đồng: correlation ID, security, request header hay response header. Test slice có thể load một số WebFilter theo cơ chế auto-configuration, nhưng không nên mặc định toàn bộ filter trong một hệ thống nhiều module đều có mặt. Khi cần thử một WebFilter cụ thể, import cấu hình tương ứng và assertion lên response/behavior của chính filter đó.

### 9.4. Tránh dùng @SpringBootTest để “chữa” mọi bean thiếu

Khi **@WebFluxTest** báo không tìm thấy service bean, đây thường là hành vi **đúng** của slice. Thay vì chuyển toàn bộ test sang **@SpringBootTest**, hãy:

- Mock service hoặc collaborator ở ranh giới web.
- Import đúng advice/filter/configuration cần kiểm chứng.
- Nếu controller có quá nhiều dependency để mock, xem lại ranh giới controller và service.
- Chỉ nâng lên full application integration test khi mục tiêu thực sự cần đi qua những dependency đó.

Một slice bị kéo vào cả JPA/R2DBC, Kafka, scheduled jobs và nhiều service không liên quan sẽ mất lợi thế nhanh, độc lập, dễ đọc lỗi.

## 10. Controller có functional routing thay vì @RestController

Spring WebFlux hỗ trợ cả mô hình **annotated controller** và **functional endpoints** như **RouterFunction<ServerResponse>** cùng handler. **@WebFluxTest** hướng tới controller slice; không nên giả định mọi **RouterFunction** hoặc handler dạng **@Component** đều được tự động tìm và nạp như ở full application.

Ví dụ:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.server.RouterFunction;
import org.springframework.web.reactive.function.server.ServerResponse;

import static org.springframework.web.reactive.function.server
    .RouterFunctions.route;
import static org.springframework.web.reactive.function.server
    .RequestPredicates.GET;

@Configuration
class InventoryRoutes {
    @Bean
    RouterFunction<ServerResponse> inventoryRouter(
            InventoryHandler handler) {
        return route(GET("/v1/stock/{sku}"), handler::getStock);
    }
}
~~~

Ở đây **InventoryHandler** là handler nghiệp vụ do ứng dụng cung cấp; kiểu này không được khai báo trong snippet. Để kiểm tra functional endpoint, có thể **@Import(InventoryRoutes.class)** vào slice và tạo handler test/mock thích hợp, sau đó dùng **WebTestClient** gọi route. Một lựa chọn khác là **WebTestClient.bindToRouterFunction(...)** để kiểm tra route độc lập; khi đó hãy mô tả chính xác rằng test không dùng đầy đủ Spring Boot slice.

Không cố dùng **@WebFluxTest(controllers = ...)** với một functional handler rồi mặc định router đã được nạp. Nếu mục tiêu kiểm chứng wiring đầy đủ của routing, filter và application configuration, **@SpringBootTest** có thể thích hợp hơn.

## 11. @WebFluxTest khác @SpringBootTest + Testcontainers ở đâu?

### 11.1. Bảng so sánh phạm vi

| Thuộc tính | @WebFluxTest | @SpringBootTest(webEnvironment = MOCK) | @SpringBootTest(webEnvironment = RANDOM_PORT) |
|---|---|---|---|
| Context | Chỉ phần web reactive theo slice | ApplicationContext rộng, phù hợp cấu hình ứng dụng | ApplicationContext rộng, web server thật trên cổng ngẫu nhiên |
| HTTP client | WebTestClient gắn context | Có thể cấu hình WebTestClient phù hợp | WebTestClient gọi HTTP server thật khi được cấu hình đúng |
| Database | Không mặc nhiên có repository/DB thật | Có thể kết nối DB thật nếu cấu hình | Có thể kết nối DB thật nếu cấu hình |
| Kafka | Không mặc nhiên khởi publisher/consumer thật | Có thể nạp listener/broker tích hợp | Có thể nạp listener/broker tích hợp |
| Mock service | Thường cần cho dependency ngoài slice | Tùy mục tiêu test; có thể dùng service thật | Tùy mục tiêu test; thường ưu tiên đường tích hợp thật |
| HTTP network stack | Không mở port mạng | Không mặc nhiên mở port mạng | Có listener thật và đường HTTP qua socket |
| Tốc độ | Thường nhanh hơn nếu cấu hình gọn | Có thể chậm do nhiều bean/dependency | Có thêm chi phí web server và dependency |
| Bằng chứng | Web routing/binding/validation/advice | Thành phần ứng dụng đã nạp; tùy dependency thật | HTTP + ứng dụng + dependency thật trong phạm vi |

**@SpringBootTest** tự nó **không làm database thật xuất hiện**. Bạn vẫn phải có datasource, migration và service dependency phù hợp, ví dụ qua Testcontainers. Và có Kafka container không tự đồng nghĩa với việc consumer đang chạy; cần thiết kế listener readiness và assertion trên kết quả sau xử lý.

### 11.2. Ví dụ skeleton full integration với PostgreSQL

Nếu mục tiêu chuyển sang xác minh **HTTP → ReservationService thật → R2DBC/PostgreSQL thật**, cần test khác:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection
    .ServiceConnection;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class ReservationFullIntegrationIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired WebTestClient client;

    @Test
    void reservationIsCommittedToRealDatabase() {
        // Given: seed stock vào PostgreSQL test container.
        // When: POST qua HTTP thật đến server trên random port.
        // Then: đọc lại dữ liệu từ DB thật, xác nhận có reservation
        // và available giảm đúng; cleanup tài nguyên test tạo.
    }
}
~~~

Đây chỉ là **skeleton minh họa phân tầng**, không phải test hoàn chỉnh: cần application implementation, migration, fixture setup và assertion DB. Ví dụ **@ServiceConnection** dành cho Spring Boot có tích hợp Testcontainers hỗ trợ (như Boot 3.1+ với dependencies thích hợp); tùy ứng dụng sử dụng JDBC hay R2DBC, connection details, driver và migration phải được cấu hình tương thích. Nếu không dùng **@ServiceConnection**, có thể cấp URL/user/password qua **@DynamicPropertySource** theo loại driver phù hợp; URL JDBC **không** dùng nguyên xi làm R2DBC URL.

Trong test full integration, dữ liệu được seed bằng công cụ phù hợp như **DatabaseClient/R2dbcEntityTemplate** nếu ứng dụng dùng R2DBC, hoặc fixture qua SQL có kiểm soát. Khi setup dùng **.block()** trong thread JUnit bên ngoài reactive event loop, cần đặt timeout/cleanup rõ và tránh làm hỏng tính bất đồng bộ ở runtime application.

### 11.3. @DataR2dbcTest có thay thế @WebFluxTest không?

**@DataR2dbcTest** là slice tập trung vào **reactive database access**, không phải kiểm tra routing HTTP. Nếu mục tiêu là query, mapping, constraint hoặc transaction ở repository, test với DB thật và slice persistence có thể phù hợp. Nhưng nó không chứng minh controller JSON/validation.

Một chiến lược có độ bao phủ hợp lý:

1. **@WebFluxTest**: kiểm tra HTTP contract, controller, validation, advice, filter.
2. **Repository integration test** dùng R2DBC/PostgreSQL thật: kiểm tra SQL, mapping, transaction và dữ liệu.
3. **@SpringBootTest** cho luồng trọng yếu: HTTP → service → database thật, có Kafka nếu nghiệp vụ cần.
4. **System integration test**: nhiều service thật phối hợp qua mạng/broker và quan sát trạng thái phía nhận.

Không cần viết hàng trăm full application tests để lặp lại mọi giá trị validation đã được bao phủ tốt ở web slice. Ngược lại, chỉ có web slice test không đủ bảo vệ migration và transaction.

## 12. Cấu hình dependency, context cache và fixture cho CI

### 12.1. Những thư viện cần có

Với Spring Boot sử dụng Gradle, web slice test thường cần:

- **spring-boot-starter-webflux** của ứng dụng production.
- **spring-boot-starter-test** trong test scope: JUnit Jupiter, Spring Test, WebTestClient và thư viện test liên quan theo phiên bản Boot.
- **spring-boot-starter-validation** nếu controller/DTO dựa vào Jakarta Bean Validation.
- **Mockito integration** tương thích với Spring Test; với Spring Framework 6.2+ có **@MockitoBean**. Đối với Boot 3.3 hoặc môi trường cũ hơn, phải dùng API mock bean đúng với phiên bản đang triển khai.
- **spring-security-test** trong test scope nếu test security với **mockUser**, **mockJwt** hoặc **csrf**.
- **reactor-test** nếu muốn dùng **StepVerifier** trực tiếp cho reactive publisher.

Một đoạn khai báo Gradle Kotlin DSL trong dự án Spring Boot đã quản lý các phiên bản:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test")

    // Chỉ cần khi thực sự kiểm tra security reactive:
    testImplementation("org.springframework.security:spring-security-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Đây là **mảnh build script** của một project Spring Boot có BOM/dependency management đang hoạt động; không phải toàn bộ **build.gradle.kts**. Nếu project dùng Gradle Test Suite riêng hoặc source set **integrationTest**, phải bảo đảm dependencies được đưa vào **classpath của chính suite/source set đó**; không mặc định **testImplementation** sẽ được kế thừa.

Đối với test thật với PostgreSQL/Kafka, cần thêm các module Testcontainers và driver tương ứng vào **integration-test scope**, không cần cài chúng trong một slice chỉ mock service. Giữ ít dependency hơn thường giúp slice khởi động nhanh và giảm lỗi cấu hình không liên quan.

### 12.2. Context caching không có nghĩa dữ liệu test tự reset

Spring TestContext có thể cache và dùng lại **ApplicationContext** giữa các test class có cấu hình tương đương. Đây là một lợi thế quan trọng của slice:

- Dựng web layer một lần và dùng lại cho nhiều method, giảm chi phí startup.
- **@MockitoBean** và cơ chế test mock được Spring quản lý có hỗ trợ reset giữa các test trong cấu hình mặc định thích hợp; tuy vậy mỗi bài vẫn phải tự stub kết quả mà nó cần.
- Những biến **static**, singleton tự lưu state, WebFilter mutable hoặc cache do test chủ động thay đổi không tự biến mất chỉ vì bạn tạo một method mới.
- Các tổ hợp **@Import**, profile, property và bean override khác nhau có thể tạo **cache key khác nhau**, dẫn tới nhiều context và tăng startup.

Đừng thêm **@DirtiesContext** lên tất cả các lớp **@WebFluxTest** chỉ vì một test thay đổi dữ liệu trong service mock. Hãy sử dụng cơ chế reset mock, tạo fixture rõ ràng và chỉ evict context khi chính bean/context bị thay đổi đến mức không an toàn để tái sử dụng.

### 12.3. Fixture tốt cho web slice

Khác với fixture database của full integration test, fixture tại web slice thường gồm:

| Fixture | Ví dụ | Điều cần bảo đảm |
|---|---|---|
| Request JSON | orderId, sku, quantity theo hợp đồng | Nêu rõ trường nào tạo scenario |
| Service mock result | Mono.just, Mono.empty, Mono.error | Đúng publisher và nhánh cần thử |
| Authentication | Mock user/JWT, role, CSRF tùy chính sách | Không gây 401/403 ngoài mục tiêu |
| Custom advice/filter | @Import cấu hình cần dùng | Không để test pass khi thành phần cần thử chưa được nạp |
| Serialization config | Jackson module/custom codecs | Test dùng đúng codec mà ứng dụng cam kết |
| Test properties | Profile, converter, limit body size | Không làm web slice khác xa contract production nếu không có chủ đích |

Một scenario có **Given–When–Then** rõ:

~~~gherkin
Scenario: Web layer trả 409 khi service báo hết hàng
  Given ReservationService mock phát Mono.error(OutOfStockException)
  And ReservationExceptionAdvice được nạp
  And request đã thỏa security nếu endpoint được bảo vệ
  When POST /v1/reservations với JSON hợp lệ
  Then HTTP status là 409
  And response có code OUT_OF_STOCK
  And controller đã gọi service với DTO đúng
~~~

**Đừng** dùng SQL fixture để dựng “hết hàng” trong test này rồi chỉ mock service trả 409: SQL đó không được controller truy cập và tạo hiểu nhầm về phạm vi. Muốn chứng minh tồn kho thật làm service phát lỗi, phải dùng full integration test với database thật.

## 13. Ứng dụng trong bộ kiểm thử tích hợp của module

Trong module này, mục tiêu cuối cùng là kiểm tra tương tác giữa **API, service, database, messaging và phụ thuộc ngoài**. Web slice là **một lớp bảo vệ bổ trợ** giúp xác định lỗi thuộc HTTP contract trước khi thử toàn bộ đường đi.

### 13.1. Chiến lược phân tầng cho API giữ hàng

| Lớp kiểm thử | Ví dụ | Phụ thuộc cần chạy thật | Assertion chính |
|---|---|---|---|
| Unit test | Hàm kiểm tra available >= quantity | Không cần | Đúng quy tắc nghiệp vụ |
| **@WebFluxTest** | POST quantity=0; service phát OutOfStockException | WebFlux routing/validation/advice, service mock | 400/409/JSON/không gọi service khi invalid |
| Repository integration | R2DBC query, unique key, migration | PostgreSQL thật | SQL/mapping/constraint đúng |
| Component full integration | POST giữ hàng rồi đọc DB | WebFlux app/service và PostgreSQL thật | 201 + một reservation + stock giảm đúng |
| Messaging integration | Consumer nhận reservation.requested | Kafka, consumer và DB thật | Event được xử lý, không ghi trùng khi replay |
| System integration | Order phát event, Inventory xử lý | Hai ứng dụng thật với hạ tầng liên quan | Trạng thái liên hệ thống nhất quán |

Khi một test full integration fail với status **409** thay vì **201**, kết quả của web slice giúp khoanh vùng:

- Nếu web slice cũng fail với publisher mô phỏng thành công: có thể lỗi ở controller, codec hoặc validation.
- Nếu web slice đúng nhưng full integration fail: xem service logic, repository, fixture, transaction, dữ liệu thật hoặc dependencies.
- Nếu chỉ system integration fail: xem network, auth, contract giữa nhóm, Kafka routing, rollout compatibility và trạng thái liên hệ thống.

Đây là **chiến lược chẩn đoán**, không phải chứng minh toán học rằng từng tầng khác đều đúng. Một lỗi có thể cùng lúc ảnh hưởng nhiều tầng; quan trọng là mỗi test phải nói rõ giới hạn bằng chứng.

### 13.2. Luồng API reactive và transaction

Test web slice dùng **service mock** không tạo ra DB transaction. Do đó nó không thể xác minh việc dữ liệu được commit/rollback, isolation khi hai request đồng thời hoặc truy vấn R2DBC có hoạt động đúng không.

Trong full integration test, phải seed và quan sát state thật:

~~~text
Given:
  SKU-A có available=3 trên PostgreSQL thật
  Chưa có reservation của ORD-A

When:
  POST /v1/reservations với quantity=3 qua server thật

Then:
  HTTP 201
  available còn 0
  đúng một reservation RESERVED đã được lưu
~~~

Nếu test full dùng **RANDOM_PORT**, transaction của method JUnit có thể khác transaction của server; không dựa vào **@Transactional** của test để rollback những commit thuộc server. Fixture cleanup/DB reset cần được thiết kế theo phạm vi thực.

### 13.3. Messaging, retry và dữ liệu cuối

Một WebFlux controller có thể chỉ gọi service trả **Mono<ReservationResponse>**, trong khi service thực publish event lên Kafka. Trong **@WebFluxTest**, chỉ có service mock nên **không chứng minh** một event nào đã được publish.

Để test Kafka:

1. Dựng broker và consumer thật trong phạm vi test, thường bằng Testcontainers.
2. Tạo fixture trạng thái đầu trong database liên quan.
3. Kích hoạt đường publish/consume thật.
4. Đợi trạng thái nghiệp vụ mong đợi bằng polling có deadline, tránh sleep cố định.
5. Với duplicate/replay, chỉ kết luận **idempotent** sau khi có bằng chứng các message đã được tiêu thụ/xử lý hoặc bỏ qua; không chỉ nhìn thấy một reservation sau message đầu.

**@WebFluxTest giúp kiểm tra contract của lớp web**, còn các phép kiểm chứng transaction/message thuộc suite integration rộng hơn.

## 14. Những lỗi cấu hình và anti-pattern thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| **Failed to load ApplicationContext** do thiếu ReservationService | @WebFluxTest không load @Service | Thêm mock bean tại ranh giới web, không tự đổi sang @SpringBootTest |
| **WebTestClient chưa được inject** | Chưa dùng đúng WebFlux slice / auto-configuration, hoặc sai web stack | Kiểm tra @WebFluxTest, dependency webflux và test setup |
| **404 cho route phải tồn tại** | Chọn sai controller, router không được import, path mapping sai | Chỉ rõ controllers, import router cần test và kiểm tra đường dẫn |
| **403 thay vì 400 validation** | Security/CSRF chặn request trước controller | Cung cấp authentication/CSRF phù hợp hoặc kiểm tra policy test |
| **200 body trống thay vì 404** | Controller nhận Mono.empty() nhưng thiếu defaultIfEmpty/switchIfEmpty | Định nghĩa mapping empty theo contract và kiểm thử |
| **500 thay vì 409** | Advice chưa được nạp hoặc Mono.error không được map đúng | @Import advice phù hợp, assert code/status |
| **400 không xuất hiện khi quantity=0** | Thiếu validation provider/annotation hoặc request chưa qua validation | Kiểm tra @Valid, constraints và starter-validation |
| **Mock luôn trả null** | Chưa stub reactive method; Mockito mặc định có thể không cung cấp publisher phù hợp | Stub Mono/Flux rõ ràng cho scenario |
| **Test chỉ assert verify(service)** | Không kiểm tra routing, JSON, status hoặc response body | Dùng WebTestClient kiểm tra hợp đồng HTTP |
| **Test kết luận PostgreSQL đã hoạt động** | Service trong slice là mock | Chạy full integration test với DB thật |
| **Test chậm bất thường** | Import quá nhiều config, mock variation tạo context khác hoặc @DirtiesContext lạm dụng | Giảm scope, dùng cache hợp lý, soát bean overrides |
| **Bật cả MVC và WebFlux nhưng chạy sai stack** | Boot ưu tiên servlet khi hai starter cùng có mặt | Xác nhận loại ứng dụng và chọn @WebMvcTest/@WebFluxTest đúng |
| **Unit tests xanh nhưng CI fail vì Kafka** | Web slice không nạp Kafka; lỗi thuộc suite khác | Đọc report của messaging integration và kiểm tra broker/consumer |

### Anti-pattern 1: mock luôn cả web controller

Nếu test tự gọi **controller.reserve(...)** rồi stub controller hoặc mapping bằng mock, bạn không còn đi qua WebFlux handler mapping, binding hoặc validation. Đó là unit test/controller method test, không phải **@WebFluxTest** đúng mục tiêu.

### Anti-pattern 2: dùng slice để khẳng định transaction đúng

Một test mock **ReservationService.reserve()** trả **Mono.just(RESERVED)** không chứng minh repository đã commit. Hãy đặt assertion transaction ở test với database thật, và giữ test web slice tập trung vào status/contract.

### Anti-pattern 3: đưa toàn bộ application config vào slice

Nếu import hết service, Kafka config, R2DBC config và listener, bạn đã làm phình web slice nhưng vẫn có thể thiếu các điều kiện một full integration test cần. Hãy chọn **đúng mức kiểm thử** thay vì tạo một kiến trúc lai khó hiểu.

### Anti-pattern 4: lạm dụng sleep hoặc test async chưa đợi publisher

Trong reactive tests, một publisher có thể phát tín hiệu khi được subscribe. Thử kiểm tra biến trạng thái **ngay sau khi tạo Mono** mà chưa có subscription có thể cho kết quả sai. WebTestClient kiểm tra HTTP trao đổi phù hợp; với logic Reactor sâu hoặc message async, dùng StepVerifier/Awaitility và điều kiện kết thúc đúng mục tiêu.

## 15. Bài tập thực hành

### Bài tập A — Tạo web slice cho API ví điện tử

Giả sử **Wallet API** có:

~~~http
POST /v1/transfers
Content-Type: application/json

{"transferId":"TR-10","from":"A","to":"B","amount":500}
~~~

Application service trả **Mono<TransferResult>** hoặc phát lỗi **InsufficientFundsException**. Hãy đề xuất:

1. **TransferRequest** dùng validation cho amount > 0 và các trường bắt buộc.
2. Controller trả **201** khi service thành công.
3. **@RestControllerAdvice** ánh xạ InsufficientFundsException thành **409** với code **INSUFFICIENT_FUNDS**.
4. **@WebFluxTest** chứa ít nhất bốn case: thành công, amount=0, from vắng mặt, service phát lỗi.
5. Phép xác nhận service không được gọi khi validation fail.

**Gợi ý:** Dùng Mono.just/Mono.error và WebTestClient. Không seed ledger trong web slice; phép thử “không trừ tiền hai lần” cần có DB/ledger thật ở suite integration khác.

### Bài tập B — Xác định bằng chứng và giới hạn

Một nhóm tuyên bố: “WebFluxTest của chúng tôi kiểm tra việc Order Service publish Kafka thành công vì mock OrderService trả Mono.just(order).” Hãy giải thích vì sao kết luận đó không được phép.

Thiết kế lại ba test:

- **Web slice:** kiểm tra JSON, status, validation và advice ở Order Controller.
- **Component integration:** chạy Order Service, PostgreSQL và Kafka thật; assert order đã lưu và event được publish.
- **System integration:** chạy Inventory consumer thật và kiểm tra trạng thái xử lý sau event.

Nêu cách cô lập **orderId**, **eventId**, topic/group và cleanup khi CI chạy song song.

### Bài tập C — Điều tra 403, 400 và 409

Một test POST với quantity=0 nhận **403** thay vì **400**. Sau khi thêm mock user, test nhận **403** lần nữa. Khi thêm CSRF token, nhận **400**. Một test khác mock **Mono.error(OutOfStockException)** nhưng trả **500**.

Hãy phân tích các tầng:

1. Authentication/authorization và CSRF trước controller.
2. Bean Validation và @RequestBody binding.
3. Reactive service publisher.
4. Controller advice và exception mapping.

Đề xuất phép xác nhận ở từng tầng và cách tránh làm tất cả test phụ thuộc vào một cấu hình security quá rộng.

### Bài tập D — Chọn slice hay full integration

Phân loại các yêu cầu sau vào test phù hợp:

| Yêu cầu | Lựa chọn nên cân nhắc | Giải thích cần trình bày |
|---|---|---|
| GET orderId không tồn tại phải 404 | @WebFluxTest | Mono.empty → HTTP status |
| Quantity âm phải bị từ chối trước service | @WebFluxTest | Validation và không gọi service |
| R2DBC query phải dùng đúng SQL dialect | Repository integration + PostgreSQL thật | Không có DB thật trong web slice |
| Hai order đồng thời tranh đơn vị cuối | Full integration với DB thật | Transaction, concurrency và bất biến |
| Kafka consumer nhận trùng event mà không trừ kho hai lần | Messaging integration | Consumer và dữ liệu đích thật |
| TLS giữa gateway và API thực | HTTP/system integration | WebTestClient gắn context không mở network |

Hãy bổ sung **Given–When–Then** cho ít nhất hai dòng và nêu vị trí đặt assertion để kết quả có đủ bằng chứng.

## 16. Checklist trước khi đưa @WebFluxTest vào CI

- [ ] Xác định SUT là **web layer reactive**, không ngộ nhận là full integration test.
- [ ] Chọn **@WebFluxTest** cho Spring WebFlux, **@WebMvcTest** cho Spring MVC đúng với stack ứng dụng.
- [ ] Chỉ rõ controller hoặc router/configuration cần nạp; hạn chế import các thành phần ngoài mục tiêu.
- [ ] Service dependency ngoài slice được cung cấp bằng mock hoặc test bean có vai trò rõ ràng.
- [ ] Với Spring Boot/Spring Framework đang dùng, chọn đúng **@MockitoBean** hoặc API mock tương thích.
- [ ] Mock trả **Mono/Flux** phù hợp; phân biệt Mono.just, Mono.empty, Mono.error.
- [ ] Dùng **WebTestClient** để kiểm tra routing, HTTP status, headers, JSON và validation.
- [ ] Test invalid input gửi payload đủ để chứng minh field vắng mặt/null/0 là những trường hợp khác nhau.
- [ ] Test invalid xác nhận service không được gọi, tránh false positive do security từ chối trước.
- [ ] Controller advice và WebFilter quan trọng được nạp và kiểm tra thực tế.
- [ ] Nếu có SecurityWebFilterChain, authentication và CSRF/JWT fixture khớp chính sách sản phẩm.
- [ ] Với functional routing, đã import đúng RouterFunction/handler hoặc chọn cách kiểm tra functional phù hợp.
- [ ] Không dùng @WebFluxTest để chứng minh database, transaction, Kafka hoặc service ngoài thực hoạt động.
- [ ] Có suite riêng với PostgreSQL/R2DBC/Kafka Testcontainers và full @SpringBootTest cho những bất biến tích hợp quan trọng.
- [ ] Fixture không chia sẻ mutable global state; context cache được dùng hợp lý, không lạm dụng @DirtiesContext.
- [ ] Test async/streaming có subscription, cancellation/timeout và điều kiện xác nhận phù hợp.
- [ ] CI có Gradle/JUnit Platform chạy đúng nhóm test, lưu báo cáo và fail khi assertion không đạt.

**Ghi nhớ:** **@WebFluxTest** giúp kiểm chứng **lớp web reactive thật** — routing, binding, validation, filter, security và cách controller biến **Mono/Flux** thành HTTP response — trong một Spring test slice nhỏ, nhanh và rõ trách nhiệm. Nó không chứng minh persistence hay messaging ngoài slice. Kết hợp đúng với **@SpringBootTest**, **JUnit**, **Spring TestContext** và **Testcontainers** sẽ tạo một chiến lược kiểm thử vừa có phản hồi nhanh ở HTTP contract, vừa bảo vệ được dữ liệu và tương tác thực trong CI.
