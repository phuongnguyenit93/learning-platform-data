# Sinh định danh động và trả dữ liệu cho biểu thức provider state

## 1. Mục tiêu và bối cảnh

Trong kiểm thử hợp đồng giữa các microservice Java/Spring, consumer thường cần gọi một tài nguyên theo ID: **GET /api/reservations/{id}**, **DELETE /api/reservations/{id}** hoặc cập nhật một bản ghi đã tồn tại. Nếu test luôn dùng ID cố định **RSV-001**, môi trường provider verification có thể thất bại vì ID đã bị sử dụng, dữ liệu đã bị xóa, database phân bổ khóa tự tăng hoặc test khác chạy song song. Cách giải quyết không phải là yêu cầu hệ thống production luôn sinh ID cố định.

**Provider state** của Pact có thể chuẩn bị bản ghi test thật, **sinh hoặc lấy ID tại runtime**, rồi **trả về một map giá trị** cho **provider state generators**. Khi verifier thực thi interaction, nó dùng giá trị từ state để thay những biểu thức được khai báo trong pact. Nhờ vậy, cùng một hợp đồng có thể được kiểm tra bằng các ID khác nhau ở những lần chạy độc lập.

Bài thuộc chương **Trạng thái provider** trong module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Phạm vi module là tự động hóa contract testing bằng Pact, Pact Broker và Spring Cloud Contract trên Java/Spring, từ consumer test đến provider verification, stub, cô lập dữ liệu, version và CI/CD. Ở đây, trọng tâm là **định danh động**, **giá trị trả về từ handler @State** và **biểu thức được dùng ở request/response khi provider verification**.

Sau bài học, bạn có thể:

1. Giải thích vì sao ví dụ ID cố định ở consumer test khác với ID runtime ở provider.
2. Phân biệt provider state name, state parameters, state handler return values và generator expressions.
3. Viết Pact JVM consumer interaction sử dụng **pathFromProviderState** và **valueFromProviderState**.
4. Viết Spring Boot/JUnit 5 provider verifier có handler **@State trả Map** từ fixture database.
5. Chẩn đoán lỗi thiếu key, sai kiểu dữ liệu, sai đường dẫn, dữ liệu chưa commit và biến động khi chạy song song.
6. Hiểu giới hạn của state generator với ID chỉ được sinh **sau khi request POST đã thực hiện**.
7. Gắn kết quả provider verification với phiên bản provider trên Pact Broker và pipeline CI/CD.

## 2. Vấn đề của ID cố định

Giả sử checkout-service cần đọc một reservation do inventory-service quản lý:

~~~http
GET /api/reservations/RSV-001 HTTP/1.1
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "reservationId": "RSV-001",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "ACTIVE"
}
~~~

Trong **Pact consumer test**, ID **RSV-001** có thể là **giá trị ví dụ**: Pact mock server nhận request có ID ấy và trả response mẫu. Nhưng trong **provider verification**, bản ghi thực có thể được tạo với ID như **RSV-7f6c...**. Nếu bắt buộc database test có bản ghi RSV-001, bạn đang buộc một quyết định triển khai/fixture thành điều kiện hợp đồng dù consumer chỉ cần **ID request khớp ID response**.

Các vấn đề thường gặp khi giữ ID cố định:

- Database dùng khóa **IDENTITY**, **SEQUENCE** hoặc UUID; ID thực được cấp khi lưu.
- Một test khác đã tạo hoặc xóa bản ghi cùng ID.
- Provider state chạy lại không idempotent: lần đầu tạo thành công, lần hai bị lỗi unique key.
- CI chạy song song, hai job tranh cùng bản ghi.
- Mỗi môi trường dùng một tập dữ liệu khác nhau.
- Consumer không có lý do nghiệp vụ để phụ thuộc vào đúng chuỗi RSV-001.

**Mục tiêu của generator:** cho provider state tạo dữ liệu theo điều kiện thực tế của provider, rồi chuyển ID runtime đó vào đúng nơi pact cần sử dụng, **không buộc consumer test phải biết ID runtime từ trước**.

## 3. Bốn khái niệm phải phân biệt

| Khái niệm | Ví dụ | Chạy ở đâu? | Vai trò |
| --- | --- | --- | --- |
| **Provider state name** | “Một reservation ACTIVE tồn tại” | Được khai báo trong pact, tra cứu lúc verifier chạy | Chọn tiền điều kiện cho interaction. |
| **Provider state parameters** | sku=SKU-123, quantity=2 | Do pact truyền đến handler, nếu có cấu hình | Đầu vào cho việc tạo fixture. |
| **Giá trị trả về từ state handler** | reservationId=RSV-a81... | Do **@State** chạy tại provider test trả về | Cung cấp dữ liệu động để generator dùng. |
| **Provider state expression** | ${reservationId} | Được định nghĩa trong pact, đánh giá khi verifier thực thi | Tham chiếu key trong map để thay giá trị. |

Một ví dụ thu gọn:

~~~text
Tên state trong pact:
  Một reservation ACTIVE tồn tại

Handler ở phía provider:
  tạo bản ghi trong database test -> ID = RSV-8b3e...
  return {"reservationId": "RSV-8b3e..."}

Biểu thức trong pact:
  ${reservationId}

Verifier thay vào request:
  GET /api/reservations/RSV-8b3e...
~~~

**Provider state parameters và giá trị return không tự động là một.** Parameters là dữ liệu pact đưa **vào** handler, trong khi map return là dữ liệu handler đưa **ra** cho generator. Handler có thể dùng parameters để tạo fixture và trả một ID mới; đừng nhầm parameters với output của một thao tác insert.

Đồng thời, **runtime reservation ID** không liên quan đến **provider version** dùng khi publish verification results lên Pact Broker. Một thứ nhận diện **bản ghi test**, một thứ nhận diện **build/commit của dịch vụ**.

## 4. Luồng dữ liệu có ID động

~~~mermaid
sequenceDiagram
    participant C as Pact consumer test
    participant F as Pact file
    participant V as Pact provider verifier
    participant S as Handler @State
    participant D as Database test
    participant P as Inventory-service thật
    C->>C: Dùng ID ví dụ RSV-DEMO-001
    C->>F: Sinh interaction kèm provider-state generators
    V->>F: Đọc interaction và generator expressions
    V->>S: Thiết lập state trước request
    S->>D: Tạo reservation ACTIVE
    D-->>S: ID runtime RSV-8b3e...
    S-->>V: Map reservationId = RSV-8b3e...
    V->>V: Thay ID ở request theo generator
    V->>P: GET /api/reservations/RSV-8b3e...
    P->>D: Truy vấn reservation tương ứng
    D-->>P: Reservation đã tạo
    P-->>V: 200 + JSON với reservationId runtime
    V->>V: So khớp response đã áp dụng generator/matcher
~~~

**Thứ tự thời gian là điều cốt lõi:** state handler phải hoàn tất và trả map trước khi verifier dựng/gửi request có ID động. Giá trị được trả phải là giá trị có thật, truy cập được bởi HTTP request đến provider.

Ở consumer test, Pact mock server vẫn dùng **example value** để kiểm thử HTTP client. Nó không gọi database provider và không gọi handler @State để lấy ID thật.

## 5. Provider state generators là gì?

Ở các Pact Specification/toolchain hỗ trợ tính năng này, **provider state generator** là cơ chế lấy dữ liệu từ kết quả state setup rồi thay vào một vị trí trong interaction khi **provider verification** chạy. Trong Pact JVM consumer DSL, các API thường gặp cho HTTP interaction gồm:

- **pathFromProviderState(expression, examplePath):** dùng expression để tạo đường dẫn request từ dữ liệu state, đồng thời cung cấp path ví dụ để consumer test sử dụng.
- **valueFromProviderState(fieldName, expression, exampleValue):** gắn một giá trị body trong Pact DSL với expression và example value, dùng được ở ngữ cảnh DSL hỗ trợ.
- Các cách tạo value generator ở **header**, **query** hoặc các vị trí khác tùy phiên bản/thư viện Pact JVM; không giả định mọi bản hỗ trợ giống nhau.

Ví dụ biểu thức:

~~~text
${reservationId}
~~~

Nếu state handler trả:

~~~json
{"reservationId":"RSV-a81c5b"}
~~~

thì expression trên được giải quyết thành **RSV-a81c5b** trong interaction cần dữ liệu này. **Tên key phải trùng chính xác**; return map có key **id** mà expression đòi **reservationId** thì không phải cùng biến.

### Hai giá trị song song: example và runtime

| Tại consumer Pact test | Tại provider verification |
| --- | --- |
| Example path: /api/reservations/RSV-DEMO-001 | Generated path: /api/reservations/RSV-a81c5b |
| Example JSON: reservationId=RSV-DEMO-001 | Expected/generated JSON: reservationId=RSV-a81c5b |
| Không cần state handler của provider | Chạy state handler để tạo fixture và map |
| Kiểm tra HTTP client của checkout | Kiểm tra endpoint implementation thật |

Example value **phải hợp lệ với HTTP client và schema**, không nên lấy một chuỗi vô nghĩa làm client parse lỗi. Nhưng cũng không nên khóa ID production vào example value chỉ vì người viết test muốn kết quả dễ đọc.

### Điều kiện phiên bản và Pact Specification

Generator từ provider state là tính năng phụ thuộc **Pact Specification/DSL và verifier đang sử dụng**. Ví dụ trong bài minh họa phong cách Pact JVM với JUnit 5 và HTTP request/response. Với dự án thật cần chọn **consumer library, provider verifier và Pact Specification** cùng hiểu generator đó; nếu không tương thích, bạn có thể gặp lỗi đọc pact, generator không được áp dụng hoặc verification fail. Không suy rằng mọi implementation Pact ở mọi ngôn ngữ đều cung cấp API Java tương tự.

## 6. Thiết kế interaction: GET reservation theo ID runtime

Ta cần hợp đồng:

**Given:** Một reservation ACTIVE của SKU-123 tồn tại.

**When:** checkout-service gọi GET theo ID reservation đó.

**Then:** inventory-service trả HTTP 200 và JSON có đúng **reservationId** tương ứng cùng status ACTIVE.

Phần có tính động là **định danh**, không phải method, endpoint pattern hoặc schema. Không đổi một interaction xác định thành request bất kỳ chỉ vì ID thay đổi.

Mẫu giá trị ở consumer:

~~~http
GET /api/reservations/RSV-DEMO-001 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "reservationId": "RSV-DEMO-001",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "ACTIVE"
}
~~~

Mẫu runtime ở provider sau khi setup:

~~~http
GET /api/reservations/RSV-8b3ec4 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "reservationId": "RSV-8b3ec4",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "ACTIVE"
}
~~~

Hai response có cùng cấu trúc và quan hệ ID, chỉ khác **giá trị do state setup tạo ra**. Trong bài, **status ACTIVE** và **sku SKU-123** là các giá trị nghiệp vụ được ràng buộc trong state này; quantity 2 là fixture cụ thể.

## 7. Pact JVM consumer DSL: pathFromProviderState và valueFromProviderState

Đoạn Java minh họa Pact JVM consumer DSL. Một số package/API chi tiết thay đổi giữa các phiên bản Pact JVM; hãy dùng phiên bản hỗ trợ provider state generators như trong ví dụ.

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;

import java.util.Map;

@Pact(
    consumer = "checkout-service",
    provider = "inventory-service"
)
RequestResponsePact existingReservationPact(
    PactDslWithProvider builder
) {
    return builder
        .given("Một reservation ACTIVE tồn tại")
        .uponReceiving("GET reservation theo ID từ provider state")
        .pathFromProviderState(
            "/api/reservations/${reservationId}",
            "/api/reservations/RSV-DEMO-001")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .valueFromProviderState(
                "reservationId",
                "${reservationId}",
                "RSV-DEMO-001")
            .stringValue("sku", "SKU-123")
            .integerType("quantity", 2)
            .stringValue("status", "ACTIVE"))
        .toPact();
}
~~~

### Đọc từng dòng quan trọng

1. **given(...):** tên của provider state; phía provider phải đăng ký đúng tên này.
2. **pathFromProviderState:** đường dẫn dùng ID do state handler trả về khi verifier gọi provider; đường dẫn ví dụ phục vụ consumer mock server.
3. **method và headers:** vẫn mô tả request mà consumer gửi; generator không thay thế các điều kiện HTTP khác.
4. **valueFromProviderState:** dùng cùng ID runtime để mô tả trường **reservationId** trong response; ví dụ RSV-DEMO-001 dùng trong consumer mock.
5. **stringValue status:** ở interaction này, consumer cần đúng trạng thái ACTIVE.
6. **integerType quantity:** quantity được bảo vệ về kiểu; example 2 không nhất thiết là equality nếu matcher đang yêu cầu integer.

Chú ý: khai báo một generator ở request path **không tự động gắn ID ấy vào response body**. Nếu consumer cần bảo vệ quan hệ ID trong response, cần diễn đạt tương ứng ở response (bằng generator hoặc quy tắc phù hợp) và kiểm tra được verifier thực sự áp dụng nó.

### Biểu thức là tham chiếu, không phải thuật toán sinh UUID

**${reservationId}** không nói với Pact “hãy tạo ngẫu nhiên một UUID”. Nó chỉ nói “lấy giá trị cho key reservationId từ state result”. **Handler @State mới quyết định cách tạo/đọc ID** và chịu trách nhiệm tạo dữ liệu tồn tại trong provider test.

## 8. Consumer JUnit 5 vẫn gọi client bằng example ID

Một HTTP client thực của checkout-service có thể dùng Spring RestClient:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class ReservationClient {
    private final RestClient rest;

    public ReservationClient(String baseUrl) {
        this.rest = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public ReservationView get(String id) {
        return rest.get()
            .uri("/api/reservations/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(ReservationView.class);
    }
}

public record ReservationView(
    String reservationId,
    String sku,
    int quantity,
    String status
) {}
~~~

Ví dụ Pact JUnit 5:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class ReservationConsumerPactTest {

    // Đặt existingReservationPact(...) ở lớp test này.

    @Test
    @PactTestFor(pactMethod = "existingReservationPact")
    void checkoutDocDuocReservation(MockServer mockServer) {
        ReservationClient client =
            new ReservationClient(mockServer.getUrl());

        ReservationView result = client.get("RSV-DEMO-001");

        assertNotNull(result);
        assertEquals("RSV-DEMO-001", result.reservationId());
        assertEquals("SKU-123", result.sku());
        assertEquals(2, result.quantity());
        assertEquals("ACTIVE", result.status());
    }
}
~~~

Pact consumer test xác nhận checkout-service gửi GET với **example path** và đọc được JSON mẫu. Nó **không yêu cầu inventory-service thật tạo ID RSV-DEMO-001**, cũng không tự chạy handler @State tại provider.

Đừng truyền một ID random do chính consumer test tạo thay cho example ID mà mock interaction đang mong đợi, trừ khi đã thay đổi interaction/matcher cho request tương ứng. Giá trị động ở **provider verification** và request mẫu ở **consumer mock test** có vai trò khác nhau.

## 9. Provider thực phải đọc đúng reservation được tạo

Inventory-service có controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reservations")
public class ReservationController {
    private final ReservationService service;

    public ReservationController(ReservationService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<ReservationView> find(@PathVariable String id) {
        return ResponseEntity.ok(service.findById(id));
    }
}
~~~

Trong ứng dụng thực, ReservationService tra database hoặc nguồn dữ liệu tương ứng, có thể trả 404 nếu không tồn tại. **ReservationService**, repository và entity là thành phần ứng dụng, không phải class do Pact cung cấp.

Mục tiêu provider verification:

- Verifier gửi GET đến **Spring Boot đang chạy thật**.
- Controller nhận ID runtime từ path.
- Service truy vấn bản ghi do state handler đã tạo.
- Response có reservationId phản ánh **cùng bản ghi**.
- Pact đối chiếu status, header, body theo các điều kiện của interaction.

Một test chỉ để controller trả hardcoded RSV-DEMO-001 sẽ che đúng vấn đề mà provider state generator được thiết kế để giải quyết.

## 10. Handler @State trả Map chứa ID runtime

Đây là phần cốt lõi ở phía provider. Mẫu helper fixture:

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class ReservationContractFixture {
    private final ReservationRepository repository;

    public ReservationContractFixture(ReservationRepository repository) {
        this.repository = repository;
    }

    public Map<String, Object> createActiveReservation() {
        String id = "RSV-" + UUID.randomUUID();

        // ReservationEntity / ReservationRepository là code ứng dụng.
        // Bản ghi cần được lưu hoàn tất, có thể đọc qua HTTP request
        // trên server thực sau khi state handler trả về.
        repository.saveAndFlush(
            new ReservationEntity(id, "SKU-123", 2, "ACTIVE")
        );

        return Map.of("reservationId", id);
    }
}
~~~

**Ví dụ này giả định ReservationRepository hỗ trợ saveAndFlush và ReservationEntity có constructor tương ứng** (như một JPA repository). Nếu provider dùng khóa database tự tăng, đừng tự đặt ID bằng UUID; hãy lưu entity bằng cơ chế thật, lấy ID đã sinh, rồi đưa ID đã xác nhận vào map.

Ví dụ trường hợp database cấp ID:

~~~java
// Minh họa hướng xử lý: constructor/entity tùy ứng dụng.
ReservationEntity entity = repository.saveAndFlush(
    new ReservationEntity("SKU-123", 2, "ACTIVE")
);
String id = String.valueOf(entity.getId());
return Map.of("reservationId", id);
~~~

Chỉ trả ID **sau khi đã được cấp và lưu**. Nếu DB sử dụng sequence, ID có thể tồn tại trong entity trước khi transaction commit; điều đó không đảm bảo HTTP request chạy ở transaction khác có thể nhìn thấy dữ liệu. Phải giải quyết **visibility/commit** theo môi trường test thực tế.

### State handler trong lớp Pact provider verification

~~~java
import au.com.dius.pact.provider.junitsupport.State;
import java.util.Map;

@State("Một reservation ACTIVE tồn tại")
public Map<String, Object> reservationExists() {
    return fixture.createActiveReservation();
}
~~~

Lời gọi này **trả Map cho verifier**. Pact tìm key **reservationId** để giải quyết expression **${reservationId}**; giá trị ví dụ RSV-DEMO-001 không thay thế ID runtime khi generator đã được áp dụng thành công.

**Một handler trả void** có thể dựng được fixture, nhưng không cung cấp ID động cho expression. Khi cần thay dữ liệu vào request/response, handler phải trả các giá trị theo API được thư viện provider verifier hỗ trợ.

## 11. Provider JUnit 5 chạy với Spring Boot thực

Ví dụ lớp verifier dùng pact file cục bộ:

~~~java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.ActiveProfiles;

import java.util.Map;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
@Provider("inventory-service")
@PactFolder("src/test/pacts")
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ReservationContractFixture fixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("Một reservation ACTIVE tồn tại")
    Map<String, Object> reservationExists() {
        return fixture.createActiveReservation();
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

**@PactFolder** ở đây là ví dụ về nguồn pact file cục bộ. Khi dùng **Pact Broker**, cấu hình loader/consumer-version selectors thay thế theo phiên bản Pact JVM đã chọn; nguyên lý handler **@State trả Map** vẫn phục vụ việc lấy giá trị động.

### Điều gì được kiểm tra?

1. Pact verifier đọc interaction và biết state nào phải được thiết lập.
2. Handler **reservationExists** tạo một reservation mới trong database test.
3. Handler trả **reservationId = RSV-<UUID thực tế>**.
4. Generator thay ID vào path request để gọi GET của inventory-service thật.
5. Endpoint trả bản ghi có ID vừa được tạo.
6. Generator ở expected response cùng các matcher của pact được dùng để so khớp dữ liệu thực.

Đừng dùng WireMock thay thế inventory-service đang được verify. Có thể dùng WireMock mô phỏng **dịch vụ phụ thuộc mà inventory-service gọi ra ngoài**, nhưng endpoint đang chịu trách nhiệm với contract vẫn phải là implementation thật.

## 12. State parameters: đầu vào của fixture khác output của generator

Khi cần tái sử dụng handler cho nhiều SKU hoặc nhiều trạng thái, provider state có thể có **parameters**. Ví dụ tương tác consumer mô tả:

~~~text
State name: Một reservation ACTIVE tồn tại
Parameters:
  sku = SKU-123
  quantity = 2
~~~

Ở provider, phương thức @State có thể nhận map parameters trong phiên bản Pact JVM hỗ trợ:

~~~java
@State("Một reservation ACTIVE tồn tại")
public Map<String, Object> setupReservation(
    Map<String, Object> parameters
) {
    String sku = (String) parameters.get("sku");
    int quantity = ((Number) parameters.get("quantity")).intValue();

    String id = fixture.createActiveReservation(sku, quantity);

    return Map.of("reservationId", id);
}
~~~

Chú ý:

- **parameters** là dữ liệu do pact cung cấp để state handler biết cần tạo gì.
- **return Map** là dữ liệu runtime mà generator sẽ tham chiếu.
- Tên **reservationId** trong return map phải khớp biểu thức trong pact.
- Handler cần xử lý kiểu dữ liệu JSON được deserialise phù hợp, ví dụ quantity là Number, không giả định mọi runtime đều trả Integer.
- Nếu pact không khai báo parameters nhưng handler trông chờ sku/quantity, setup có thể fail. Hãy định nghĩa input và test fixture đồng bộ.

Ví dụ phần trước không cần parameters vì handler đã tự quy định SKU-123 và quantity 2. Đây là hai cách tổ chức độc lập; khi triển khai hãy chọn một cách thống nhất, tránh khai báo cùng tên @State với nhiều handler gây không rõ phương thức được chọn.

## 13. Dynamic ID trong request path, query, header và body

Giá trị từ provider state không chỉ hữu ích cho path GET. Những vị trí có thể cần dữ liệu động:

| Vị trí HTTP | Ví dụ | Vì sao cần |
| --- | --- | --- |
| **Path** | GET /api/reservations/{id} | Resource đã được tạo ở state setup, có ID runtime. |
| **Query** | GET /api/reservations?id={id} | Endpoint nhận ID qua query param. |
| **Request header** | If-Match: {etag} | Resource state tạo ETag mới trước khi request. |
| **Request JSON body** | {"reservationId":"..."} | Một thao tác cập nhật cần tham chiếu bản ghi tồn tại. |
| **Expected response body** | {"reservationId":"..."} | Phản hồi cần khớp bản ghi được tạo. |
| **Expected response header** | Location: /api/reservations/{id} | Consumer phụ thuộc vào Location trỏ đúng resource. |

Nhưng khả năng tạo generator ở từng vị trí phụ thuộc **Pact Specification và API của phiên bản Pact JVM**. Không tự bịa một method DSL từ tên vị trí; hãy dùng các hàm generator thực sự được hỗ trợ bởi phiên bản đã chọn và xác nhận verifier hiểu được chúng.

### Ví dụ request body cần ID do state tạo

Giả sử consumer gửi POST để xác nhận một reservation **đã tồn tại**, với request body có reservationId. Ở vị trí JSON được Pact JVM hỗ trợ generator, có thể dùng cấu trúc:

~~~java
new PactDslJsonBody()
    .valueFromProviderState(
        "reservationId",
        "${reservationId}",
        "RSV-DEMO-001")
    .stringValue("action", "CONFIRM")
~~~

Trong **consumer test**, request body có example reservationId. Trong **provider verification**, request body được tạo với ID do handler trả về. Đây là cách giữ request tham chiếu đúng fixture thay vì ép fixture phải mang ID mẫu.

**Chọn đường đi theo API thật:** nếu một phương thức phải là PATCH theo contract, không đổi nó thành POST chỉ vì dễ mô phỏng. Provider state generator giúp thay giá trị động, không thay đổi semantic của HTTP endpoint.

## 14. ID từ provider state và ID được sinh trong POST là hai bài toán khác nhau

Đây là giới hạn rất quan trọng.

### Trường hợp A: ID đã có trước request — dùng state generator

Ở GET /api/reservations/{id}, handler **@State** tạo bản ghi trước, lấy ID rồi trả map. Verifier biết ID **trước khi gửi GET** nên có thể thay vào request path và expected response.

~~~text
@State tạo reservation -> trả ID -> verifier gọi GET -> response có ID
~~~

### Trường hợp B: ID chỉ được tạo bởi request POST — thường dùng matcher

Ở POST /api/reservations, provider nhận request tạo mới và **chỉ sinh ID khi thực thi POST**. State handler chạy **trước request**, nên nó **không thể biết trước** ID mà request POST sẽ tạo, trừ khi ứng dụng có cơ chế cấp trước ID được thiết kế riêng.

~~~text
@State tạo tiền điều kiện (SKU đủ hàng)
       |
       v
verifier gọi POST /api/reservations
       |
       v
provider tạo reservation và sinh ID mới
       |
       v
response 201 + reservationId động
~~~

Trong trường hợp B, contract có thể mô tả **status 201**, **Location**, **reservationId là string theo pattern**; dùng matching rules để chấp nhận ID biến thiên hợp lệ. **Đừng lấy một UUID giả từ @State rồi buộc response POST phải bằng UUID ấy** nếu ID được sinh bởi chính request và không có cơ chế dự đoán trước.

Ví dụ body Pact DSL cho POST thành công:

~~~java
new PactDslJsonBody()
    .stringMatcher(
        "reservationId",
        "RSV-[0-9a-fA-F-]+",
        "RSV-40c274f0-0dc5-4a23-85be-6b7c7eaed90a")
    .stringValue("status", "CREATED")
~~~

Nếu consumer cần quan hệ giữa Location và reservationId, hai regex độc lập chưa đủ chứng minh chúng cùng tham chiếu một tài nguyên. Có thể cần matcher/generator hỗ trợ ràng buộc đó hoặc **provider integration test riêng** để kiểm tra quan hệ thực tế.

## 15. Giữ nhất quán giữa path, body và header

Một lỗi phổ biến là generator chỉ được gắn vào path, nhưng expected response vẫn chứa equality ID ví dụ:

~~~text
Path khi verify:
  /api/reservations/RSV-8b3e...

Expected body bị khóa vào ví dụ:
  {"reservationId":"RSV-DEMO-001"}

Actual body:
  {"reservationId":"RSV-8b3e..."}
~~~

Khi đó provider thật có thể hoàn toàn đúng nhưng verification fail vì **hợp đồng dùng ID từ hai nguồn khác nhau**. Giải pháp là quyết định:

1. Nếu cần **đúng cùng ID**, sử dụng provider state generator ở cả path và expected response tại những vị trí được hỗ trợ.
2. Nếu consumer chỉ cần **một ID hợp lệ** trong response, chọn matcher type/regex phù hợp và không tuyên bố đã kiểm tra equality với request.
3. Nếu cần kiểm tra nhiều vị trí phức tạp (ví dụ Location chứa ID trong body), bổ sung test thích hợp thay vì tin rằng hai matcher regex độc lập bảo đảm tương quan.

### Nhiều giá trị động trong một map

Một state setup có thể trả:

~~~java
return Map.of(
    "reservationId", generatedId,
    "customerId", generatedCustomerId,
    "revision", revisionValue
);
~~~

Mỗi expression phải tham chiếu đúng key và đúng kiểu dữ liệu. Map **không tự chứng minh** rằng reservationId thuộc customerId; fixture phải tạo quan hệ đúng trong database, và test cần kiểm tra điều kiện mà consumer phụ thuộc.

Nên dùng key phẳng, rõ nghĩa như **reservationId**, **customerId**, **revision** để tránh nhầm lẫn với object path khi DSL/verifier có khác biệt về cách diễn giải expression lồng nhau.

## 16. Kiểu dữ liệu của ID và vấn đề URL encoding

Không phải ID nào cũng là string UUID. Có thể có:

- **Long** được database tự tăng: 10524.
- **UUID**: 40c274f0-0dc5-4a23-85be-6b7c7eaed90a.
- **Business key**: RSV-2026-0042.
- **Composite key**: nhiều phần tạo thành một định danh nghiệp vụ.

Nếu API path dùng ID dạng số, state handler có thể trả **Long** rồi generator chuyển thành text ở URL. Nếu response JSON cam kết number, **đừng vô tình biến ID số thành string** khi tạo expected body. Kiểu của map return, example value và response contract phải nhất quán.

**Ví dụ nhầm kiểu:**

~~~json
{"reservationId": 10524}
~~~

khác với:

~~~json
{"reservationId": "10524"}
~~~

Nếu consumer DTO dùng Long và pact bảo vệ number, provider chuyển thành string là thay đổi có thể phá vỡ tích hợp.

### URL encoding và path segment

ID được đưa vào URL nên cần biểu diễn hợp lệ như path segment. Giá trị chứa dấu **/**, **?**, **#** hoặc khoảng trắng có thể làm thay đổi nghĩa đường dẫn nếu không encode đúng. Với ID do fixture tạo, ưu tiên định dạng URL-safe hoặc dùng cách encode mà application endpoint và Pact verifier đều hiểu.

Không lấy một user-supplied string bất kỳ rồi nối thẳng vào path expression và giả định đã an toàn. Với composite ID, có thể cần tách path segment hoặc thống nhất URL encoding rõ trong contract.

## 17. Tính tái lập của provider state: tạo, commit, dọn dẹp

Provider verification thường chạy **HTTP request thực** vào ứng dụng Spring Boot trên cổng test. Request này có thể được xử lý ở thread và transaction khác với phương thức @State.

### Vì sao transaction có thể gây “không tìm thấy” giả?

Nếu state setup lưu entity trong một transaction chưa commit, rồi Pact verifier gọi endpoint ở transaction khác, provider có thể **không nhìn thấy bản ghi**. Kết quả là 404 dù handler vừa in log “đã tạo”.

Một kiểm thử có thể sai theo chuỗi:

~~~text
@State: save reservation nhưng transaction chưa commit
       |
       v
Verifier: GET /api/reservations/{id}
       |
       v
Controller: SELECT trong transaction khác -> không thấy bản ghi
       |
       v
404 thay vì 200
~~~

**saveAndFlush không đồng nghĩa với commit transaction**. Flush đưa SQL đến database nhưng không đảm bảo một transaction khác đọc được record khi mức cô lập không cho phép. Cần chiến lược rõ ràng: fixture commit trước request, sử dụng cơ chế transaction phù hợp cho test hoặc API setup được thiết kế riêng cho môi trường verification.

### Đảm bảo idempotency và isolation

- Mỗi lần setup tạo ID mới hoặc xóa/reset đúng những bản ghi test mà nó sở hữu.
- Không phụ thuộc số thứ tự ID (ví dụ ID phải là 1).
- Không xóa dữ liệu ngoài phạm vi test, đặc biệt không đụng môi trường thật.
- Cleanup/teardown cần phù hợp vòng đời và phiên bản Pact JVM; có thể dùng test database riêng được reset giữa các chạy.
- Các test song song không nên dùng một kho dữ liệu hoặc key fixture cố định gây xung đột.
- Nếu cần kiểm tra DELETE, state phải tạo reservation mới trước **mỗi interaction**, không giả định reservation từ interaction trước còn tồn tại.

Không nên lưu ID vừa tạo trong **static mutable field** để các interaction khác dùng tiếp: thứ tự interaction và lịch chạy song song không được bảo đảm. Trả map cho verifier trong phạm vi **chính interaction đó** là mô hình an toàn hơn.

## 18. Một interaction không phải chuỗi thao tác xuyên nhiều interaction

Những người mới dùng Pact đôi khi muốn:

~~~text
Interaction 1: POST tạo reservation -> sinh ID
Interaction 2: GET cùng ID
Interaction 3: DELETE cùng ID
~~~

rồi kỳ vọng Pact tự truyền ID từ response interaction 1 sang request interaction 2. **Pact provider verification không phải workflow engine theo phiên liên tục**; mỗi interaction cần state setup phù hợp và nên có thể chạy độc lập.

Để verify GET, state handler tạo một reservation trước GET rồi trả ID. Để verify DELETE, handler tạo một reservation trước DELETE rồi trả ID. Để verify POST, chuẩn bị tiền điều kiện cần thiết cho việc tạo mới rồi dùng matcher cho ID được sinh bởi POST.

Nếu cần kiểm tra **chuỗi nghiệp vụ POST → GET → DELETE** với cùng ID thật qua nhiều bước, hãy viết **integration/end-to-end test** riêng. Nó bổ sung cho contract testing nhưng không nên biến mọi provider-state interaction thành một kịch bản phụ thuộc thứ tự.

## 19. Chẩn đoán sự cố generator và @State

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Verifier báo thiếu giá trị reservationId | Handler return map thiếu key hoặc tên key sai chữ hoa/thường | Đối chiếu expression với key trong map. |
| Provider vẫn nhận path có ID ví dụ | Generator không được khai báo/đọc đúng hoặc phiên bản không hỗ trợ | Xem pact artifact và cấu hình verifier; không chỉ xem DSL nguồn. |
| Request path chứa placeholder chưa thay | Biểu thức hoặc return map không hợp lệ | Kiểm tra chính tả expression, state result và khả năng generator. |
| HTTP 404 sau khi state đã tạo record | Chưa commit DB, sai schema/tenant, target sai, ID sai | Kiểm tra transaction visibility, base path, DB datasource và record tồn tại. |
| Provider trả đúng ID runtime nhưng body mismatch | Expected response vẫn khóa ID ví dụ | Khai báo generator/matcher tương ứng ở response. |
| Provider trả ID sai kiểu JSON | String/number không thống nhất giữa map, DSL, DTO | Kiểm tra example, generator và serialization. |
| JUnit consumer test fail với ID random | Consumer mock vẫn mong example path | Dùng example ID trong consumer test; runtime ID chỉ có ở provider verifier. |
| @State nhận parameters rỗng | Pact không khai báo params hoặc cấu trúc không phù hợp | Kiểm tra sự khác biệt giữa input params và return map. |
| Lỗi flake khi chạy song song | Fixture chung, ID trùng, cleanup đụng nhau | Mỗi interaction tạo fixture độc lập và URL-safe ID. |
| POST tạo ID khác map được trả trước request | Đã nhầm ID được sinh sau request với ID state setup | Dùng matcher cho response POST hoặc đổi thiết kế theo hợp đồng thực. |
| Verification local xanh, Broker pipeline lỗi | Pact/spec version khác hoặc artifact mới có generator khác | Kiểm tra phiên bản Pact JVM, Pact Specification, artifact và selector. |
| CI xanh nhưng Broker thiếu kết quả | Chưa publish verification hoặc provider version không được truyền | Cấu hình publish riêng với version cụ thể. |

### Quy trình debug theo thứ tự

1. Xác định **pact file thực sự được verifier đọc**, không chỉ nhìn source DSL.
2. Xem interaction có **provider state generator** ở đúng vị trí không.
3. Xác nhận **@State handler tương ứng đã chạy**, không phải state khác cùng tên.
4. Kiểm tra handler đã tạo fixture **thực sự đọc được** và trả map có key/value đúng.
5. Quan sát request HTTP tới provider: ID ở path/body đã được thay chưa?
6. Quan sát response thật: status, headers, ID, JSON type.
7. So sánh theo matching rules; tách lỗi fixture khỏi breaking change thật.
8. Sau khi xác minh đúng, mới xem cấu hình publish kết quả lên Broker.

Không nới matcher thành “mọi string đều hợp lệ” chỉ để che việc generator không được áp dụng. Nếu consumer phụ thuộc ID của response trùng ID trong request, phải bảo vệ quan hệ đó bằng cơ chế phù hợp.

## 20. Từ pact file đến Pact Broker và CI/CD

Pact consumer test tạo file hợp đồng có interaction, provider state và generator. Trong pipeline:

~~~mermaid
flowchart TD
    A["Consumer Pact test với example ID"] --> B["Pact file chứa provider state generators"]
    B --> C["Publish pact theo consumer version/branch"]
    C --> D["Provider CI chọn pact liên quan từ Pact Broker"]
    D --> E["Provider state setup tạo dữ liệu + trả map"]
    E --> F["Verifier thay giá trị runtime vào interaction"]
    F --> G["Gọi Spring Boot provider thật và so khớp response"]
    G --> H["Publish verification result gắn provider version"]
    H --> I["can-i-deploy xét kết hợp phiên bản"]
~~~

Ba loại ID/version cần phân biệt:

| Loại | Ví dụ | Phục vụ mục đích gì? |
| --- | --- | --- |
| **Runtime reservation ID** | RSV-a81c5b | Chọn bản ghi test trong interaction. |
| **Consumer version** | checkout-commit-7c9... | Xác định bản consumer sinh pact. |
| **Provider version** | inventory-commit-b52... | Xác định bản provider đã được verifier kiểm tra. |

**Map từ @State không tự trở thành provider version.** Khi publish verification result, CI phải cấu hình provider version theo commit/build của inventory-service. Ví dụ các cấu hình hệ thống thường được Pact JVM hỗ trợ (kiểm tra tên property theo phiên bản):

~~~properties
pact.verifier.publishResults=true
pact.provider.version=<CI_COMMIT_SHA>
pact.provider.branch=<CI_BRANCH_NAME>
~~~

Trong môi trường thật, lấy version từ metadata CI và cung cấp credentials Pact Broker qua secret, không hardcode token. Việc bật publish không làm một verification thất bại trở thành pass; nó chỉ giúp Broker ghi nhận kết quả của phiên bản đã chạy.

**can-i-deploy** hỏi Pact Broker về tính tương thích các phiên bản sẽ triển khai với phiên bản liên quan ở môi trường đích. Kết quả verification của inventory commit B không chứng minh inventory commit C tương thích nếu C chưa được test. Runtime reservation ID có thể khác nhau mỗi lần chạy, nhưng tính đúng đắn của hợp đồng vẫn phải được verify cho đúng **provider version**.

## 21. Quan hệ với Spring Cloud Contract và WireMock

Trong **Spring Cloud Contract (SCC)**, đội thường định nghĩa contract bằng DSL, sinh provider tests và stub artifact, rồi dùng **WireMock/Stub Runner** cho consumer test. Các ví dụ ID động cũng cần dữ liệu test hợp lệ, matcher phù hợp và cơ chế thay giá trị (nếu DSL/toolchain có hỗ trợ), nhưng **không tự dùng nguyên API @State trả Map của Pact JVM**.

| Tình huống | Pact | Spring Cloud Contract / WireMock |
| --- | --- | --- |
| Consumer muốn GET bằng ID mẫu | Pact mock server phục vụ example interaction. | Stub sinh từ SCC hoặc WireMock mapping trả response mẫu. |
| Provider có ID runtime trong database test | Handler @State trả Map, provider state generator thay giá trị khi verify. | Provider-side generated test/fixture cần chiến lược dựng dữ liệu phù hợp với contract DSL. |
| Provider được xác minh | Pact verifier gọi provider thật, matching rules/generators được áp dụng. | Generated provider tests gọi implementation provider. |
| Artifact/phiên bản | Pact file và verification results trong Pact Broker. | Contract/stub artifact versioned theo repository/build. |

**WireMock có thể mô phỏng một dependency bên ngoài của provider**, ví dụ payment-service, để provider verification ổn định. Tuy nhiên, nếu đang xác minh inventory-service, request của Pact verifier phải đi vào **inventory-service thật**. Không xác minh một WireMock stub rồi kết luận code thật đã đáp ứng hợp đồng.

## 22. Bài thực hành: hai ID động và một POST mới

Giả sử checkout-service cần xác minh:

**Tình huống A — GET reservation đã tồn tại**

~~~http
GET /api/reservations/{reservationId}
~~~

Response 200 có reservationId, customerId, sku và status ACTIVE.

**Tình huống B — DELETE reservation đã tồn tại**

~~~http
DELETE /api/reservations/{reservationId}
~~~

Response 204 không có body.

**Tình huống C — POST tạo reservation mới**

~~~http
POST /api/reservations
Content-Type: application/json

{"customerId":"CUS-123","sku":"SKU-123","quantity":2}
~~~

Response 201 có reservationId được sinh bởi provider.

### Nhiệm vụ 1: thiết kế provider state

Đề xuất:

| Case | Setup | Map return cần thiết |
| --- | --- | --- |
| A | Tạo customer, tạo reservation ACTIVE với ID runtime | reservationId; customerId nếu response cần cùng customerId runtime. |
| B | Tạo reservation hợp lệ, có thể hủy | reservationId. |
| C | Tạo customer/SKU đủ hàng nhưng **chưa tạo reservation của request POST** | Có thể không cần reservationId; dùng matcher cho ID mới tạo trong response. |

Nếu dùng customerId động ở case A, hãy khai báo expression tương ứng cho những vị trí mà contract yêu cầu equality. Nếu customerId chỉ cần đúng định dạng và consumer không phụ thuộc mối quan hệ, matcher type/pattern có thể phù hợp hơn. Không tạo bất biến giả không tồn tại trong API.

### Nhiệm vụ 2: tìm lỗi trong handler

~~~java
@State("Một reservation ACTIVE tồn tại")
Map<String, Object> state() {
    String id = fixture.createActiveReservation();
    return Map.of("id", id);
}
~~~

Trong khi pact dùng:

~~~text
${reservationId}
~~~

**Vấn đề:** key **id** khác **reservationId**. Generator không có dữ liệu phù hợp để giải quyết expression. Cần trả:

~~~java
return Map.of("reservationId", id);
~~~

hoặc thống nhất đổi expression nếu công cụ và contract tương ứng thực sự muốn dùng key id.

### Nhiệm vụ 3: phân loại các phát biểu

1. “Pact mock server của consumer sẽ gọi @State bên provider để xin ID động.”
2. “Provider state có thể sinh ID trước GET và trả về map để verifier dùng.”
3. “Một generator ở request path tự động làm body response dùng cùng ID.”
4. “Một transaction chưa commit có thể khiến HTTP request không đọc được fixture.”
5. “Map return từ @State là provider version dùng khi publish results.”
6. “Với POST sinh ID sau request, matcher kiểu/pattern thường phù hợp hơn giá trị @State có trước request.”

**Đáp án:** (1) sai; consumer dùng example. (2) đúng. (3) sai, phải bảo vệ body riêng. (4) đúng. (5) sai, version đến từ build/CI. (6) đúng trong trường hợp không có cơ chế cấp trước ID được thỏa thuận.

### Nhiệm vụ 4: thiết kế cho chạy song song

Hai job provider verification chạy đồng thời. Cả hai cần dựng một reservation. Hãy chọn:

- ID UUID độc lập hoặc khóa do DB cấp.
- Môi trường database test riêng hoặc namespace/tenant test được cô lập.
- State setup có thể chạy lại, cleanup không tác động fixture của job khác.
- Không có static field dùng chung để truyền ID giữa các interaction.
- Log correlation theo interaction và ID test nhưng không chứa dữ liệu nhạy cảm.

Giải thích vì sao cách dùng ID cố định RSV-001 trong cả hai job dễ gây lỗi hơn trả ID động qua map.

## 23. Checklist thiết kế và xác minh provider-state dynamic values

- [ ] Nguồn pact đúng cặp consumer/provider và hỗ trợ generator đang sử dụng.
- [ ] Provider state name trong pact khớp tên handler @State.
- [ ] Đã xác định rõ **parameters đầu vào** và **Map return đầu ra**.
- [ ] Handler tạo hoặc tra đúng fixture thực, ID được sinh theo cơ chế provider.
- [ ] Map có đủ key cần thiết, viết đúng chữ hoa/thường và đúng kiểu.
- [ ] Expression trong pact tham chiếu đúng key, không nhầm với example value.
- [ ] Consumer Pact test dùng example path/body phù hợp, gọi HTTP client thật.
- [ ] Provider verification gọi Spring Boot provider thật, không gọi stub mô phỏng chính provider.
- [ ] Generator được khai báo ở mọi vị trí cần giá trị runtime, không chỉ request path.
- [ ] Không coi hai matcher regex độc lập là bằng chứng các ID bằng nhau.
- [ ] Với POST sinh ID sau request, đã phân biệt matcher cho ID mới và ID do state setup biết trước.
- [ ] Fixture đã commit/có thể đọc qua HTTP transaction, không chỉ flush.
- [ ] State setup độc lập, idempotent và an toàn khi chạy song song.
- [ ] Test không phụ thuộc thứ tự interaction, không truyền ID bằng static field dùng chung.
- [ ] Path ID được encode hợp lệ; kiểu JSON ID phù hợp DTO và matching rules.
- [ ] Nếu generator thiếu key hoặc verifier không hỗ trợ, coi đó là lỗi cần điều tra, không fallback ngầm.
- [ ] Pact/spec version được đồng bộ ở consumer và provider toolchain.
- [ ] Verification results gắn với provider commit/build cụ thể và được publish theo chính sách CI.
- [ ] can-i-deploy đánh giá đúng tổ hợp phiên bản, không dựa vào ID runtime của fixture.

## 24. Kết luận

**Sinh định danh động trong provider state** giúp hợp đồng không phụ thuộc vào một ID được hardcode trong database test. Luồng quan trọng là:

~~~text
Consumer khai báo interaction + example ID + provider-state expression
           |
           v
Pact file có generator
           |
           v
Provider verifier gọi @State
           |
           v
@State tạo fixture, lấy ID thực và trả Map
           |
           v
Verifier thay expression bằng giá trị runtime
           |
           v
Gửi request đến provider thật và so khớp response
           |
           v
Publish verification theo provider version / kiểm tra can-i-deploy
~~~

Hãy nhớ ba ranh giới. **Example value** phục vụ consumer mock test; **Map từ @State** cung cấp giá trị runtime cho provider verification; **provider version** nhận diện build được kiểm tra trên Pact Broker. Không được nhầm lẫn các vai trò đó.

Provider state generator phù hợp nhất khi **giá trị đã biết sau bước setup và trước request**, ví dụ ID một bản ghi GET/DELETE cần truy cập. Nếu ID chỉ được tạo bởi **POST đang được xác minh**, thường cần matcher cho dữ liệu động được trả về. Kết hợp fixture độc lập, transaction đúng, matching rules rõ và CI/CD gắn phiên bản để phát hiện thay đổi phá vỡ tích hợp mà không biến chi tiết dữ liệu test thành yêu cầu API.
