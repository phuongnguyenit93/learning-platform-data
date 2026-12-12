# Giới hạn của việc chỉ xác minh lớp controller với service bị mock

## Mục tiêu bài học

Trong **Pact với Spring**, một bài kiểm thử provider có thể khởi chạy riêng lớp Spring MVC controller, mock service bằng Mockito rồi dùng Pact so khớp HTTP response. Cách làm này nhanh và có giá trị, nhưng **kết quả xanh không đồng nghĩa toàn bộ bản triển khai provider đã đáp ứng hợp đồng**. Hợp đồng có thể được thỏa mãn bởi một response do chính test dựng ra, trong khi service, repository và logic nghiệp vụ thực tế đã thay đổi hoặc bị lỗi.

Sau bài học, bạn có thể:

- Chỉ ra chính xác **phạm vi bằng chứng** khi xác minh Pact với `@WebMvcTest`, `MockMvcTestTarget` và service bị mock.
- Phân biệt lỗi mà controller slice phát hiện được với những lỗi chỉ lộ ra khi chạy **service thật, mapper thật, database test** hoặc ứng dụng qua HTTP.
- Giải thích vì sao **provider state** có nhiệm vụ dựng điều kiện dữ liệu, không được thay thế toàn bộ response của provider.
- Xây dựng provider verification cân bằng: giữ những lớp tạo cam kết quan sát được, cô lập các dependency phía sau phù hợp.
- Thiết kế cổng CI/CD và diễn giải chính xác kết quả Pact Broker để tránh việc deploy dựa vào **false confidence** (cảm giác an toàn sai).

## 1. Một kết quả PASS thực sự có nghĩa gì?

Giả sử hệ thống có:

- **Checkout**: ứng dụng Java/Spring gọi API để hiển thị đơn hàng; đây là consumer.
- **Orders**: Spring Boot API nhận request và trả JSON; đây là provider.
- **Carrier**: dịch vụ vận chuyển Orders gọi ở phía sau; đây là downstream dependency.

Checkout cần API:

~~~http
GET /api/v1/orders/ord-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-42",
  "totalMinor": 125000,
  "deliveryStatus": "READY"
}
~~~

Đặc tả phía Checkout nói rằng response có `id` là chuỗi, `totalMinor` là số tiền theo đơn vị nhỏ nhất, và `deliveryStatus` là trạng thái Checkout biết xử lý. Trong Pact, consumer test tạo interaction này rồi publish Pact với **consumer version** lên Pact Broker. Provider verification có nhiệm vụ kiểm tra **một phiên bản Orders cụ thể** có thực sự đáp ứng interaction hay không.

Nếu provider test làm như sau:

~~~java
when(orderService.findById("ord-42"))
    .thenReturn(new OrderResponse(
        "ord-42", 125000, "READY"
    ));
~~~

thì test đã tự cung cấp gần như toàn bộ nội dung response. Nó vẫn có thể xác minh controller chuyển object này thành HTTP 200/JSON đúng, nhưng **không kiểm tra Orders có thể tạo ra object đó từ dữ liệu và logic thật**.

Phân biệt hai phát biểu:

- **Phát biểu hẹp, có thể đúng:** “Controller hiện tại serialize một `OrderResponse` đã được mock thành response khớp Pact.”
- **Phát biểu rộng, chưa được chứng minh:** “Bản build Orders hiện tại xử lý nghiệp vụ và trả đúng kết quả cho Checkout.”

Đó là vấn đề trung tâm của bài học.

## 2. Ranh giới kiểm chứng quan trọng hơn tên framework

Một request thật có thể đi qua các lớp sau:

~~~mermaid
flowchart TB
    C["Checkout gọi GET /orders/{id}"] --> R["HTTP server / Spring Security / filters"]
    R --> M["Spring MVC: routing, binding, validation"]
    M --> K["OrderController"]
    K --> S["OrderService: tính toán và quy tắc nghiệp vụ"]
    S --> D["OrderRepository / database"]
    S --> G["CarrierGateway / remote Carrier"]
    S --> A["OrderResponseMapper"]
    A --> J["Jackson + exception handler"]
    J --> O["HTTP status, headers, JSON"]
~~~

Ở **controller slice**, nhiều phần bên dưới `OrderController` không được khởi tạo hoặc được thay bằng mock:

~~~mermaid
flowchart LR
    P["Pact verifier"] --> MV["MockMvc + controller thực"]
    MV --> MS["OrderService mock"]
    MS --> DTO["DTO do test cung cấp"]
    DTO --> MV
    MV --> MATCH["Pact so khớp response"]
~~~

Khi so khớp PASS, Pact không thể tự biết rằng DTO đến từ production service hay từ `thenReturn(...)`. Nó chỉ thấy response tại **target** mà bạn cấu hình. Vì vậy độ tin cậy phụ thuộc mạnh vào những thành phần đã đưa vào Spring test context.

### 2.1. Những việc controller slice thường kiểm tra được

Với `@WebMvcTest(OrderController.class)` và `MockMvcTestTarget` được cấu hình đúng, bài kiểm thử có thể kiểm tra:

- **Request mapping:** URL, HTTP method, path variable, query parameter, media type.
- **Request binding:** cách Spring MVC chuyển query/body thành tham số hoặc DTO của controller.
- **Response serialization:** tên và kiểu JSON field do controller trả ra thông qua ObjectMapper trong test context.
- **HTTP status và header:** những status/header thực sự được controller và cấu hình MVC tạo ra.
- **Validation và exception mapping:** nếu các validator, `@ControllerAdvice`, filter liên quan đã được nạp và thực thi.
- **Một phần authentication/authorization:** chỉ khi Spring Security tương ứng được cấu hình và không bị bypass.

Lợi ích này là thật. Controller slice có thể báo lỗi khi developer đổi `@GetMapping("/api/v1/orders/{id}")` thành `"/api/v2/orders/{id}"`, sửa `@JsonProperty`, hoặc xóa một response header **nếu** request/response đi qua đoạn code đó và Pact có kỳ vọng tương ứng.

### 2.2. Những việc controller slice không tự chứng minh

| Thành phần hoặc hành vi | Khi service bị mock, điều gì có thể bị bỏ sót? |
| --- | --- |
| Service logic | Tính tiền sai, lọc đơn sai, mapping trạng thái sai, nhánh nghiệp vụ chưa triển khai |
| Entity → domain → DTO | Quy đổi tiền, timezone, enum, trường thiếu hoặc null xuất phát từ dữ liệu thật |
| Repository và database | Query sai, quan hệ JPA lazy, migration/schema sai, constraint và transaction |
| Cache | Trả dữ liệu cũ, không invalidation sau ghi |
| Client gọi downstream | Gọi nhầm path/header, xử lý timeout hay lỗi remote sai |
| Configuration | Bean wiring, feature flag, profile, cấu hình production khác MVC slice |
| Security | Chuỗi filter/token/authorization khác nếu bị tắt hoặc thay thế trong slice |
| Exception từ service | `@ControllerAdvice` không được thử với exception xảy ra từ service thật |
| Side effect | Publish event, lưu bản ghi, giao dịch và thao tác tiếp theo không chạy |
| Runtime HTTP stack | Network port, servlet container/HTTP config không có trong MockMvc target |

Điều đáng chú ý: **không phải mọi mục trong bảng đều buộc phải có trong một Pact provider test**. Nhưng nếu một mục nằm ngoài phạm vi, không được dùng kết quả PASS để tuyên bố rằng mục đó đã được xác minh.

## 3. Ví dụ lỗi nghiệp vụ bị mock che khuất

Giả sử Orders lưu tổng tiền theo **đơn vị tiền chính** trong database:

~~~text
Database:
  order_id = ord-42
  total_major = 1250.00
  carrier_code = trk-42

Hợp đồng HTTP với Checkout:
  totalMinor = 125000  (1250.00 × 100)
~~~

Service đúng cần quy đổi từ `totalMajor` sang `totalMinor`:

~~~java
OrderResponse getOrder(String id) {
    OrderEntity entity = repository.findById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));

    long minorUnits = entity.getTotalMajor()
        .movePointRight(2)
        .longValueExact();

    return new OrderResponse(
        entity.getId(),
        minorUnits,
        carrierGateway.deliveryStatus(entity.getCarrierCode())
    );
}
~~~

Một thay đổi sai vô tình bỏ phép nhân 100:

~~~java
// Lỗi nghiệp vụ: chưa chuyển từ đơn vị chính sang đơn vị nhỏ.
long minorUnits = entity.getTotalMajor().longValueExact();
// totalMinor trở thành 1250 thay vì 125000.
~~~

Nếu Pact test chỉ mock `OrderService` để trả DTO có `totalMinor=125000`, nó vẫn PASS: phần code có bug **không được thực thi**.

Nếu Pact test sử dụng service thật với fixture có `totalMajor=1250.00`, response sẽ là 1250 và Pact có khả năng báo mismatch — với điều kiện contract thực sự ràng buộc giá trị hoặc tính chất tương ứng. Một matcher chỉ kiểm tra **kiểu số** không tự bắt được lỗi đổi 125000 thành 1250; cần chọn matching rule theo **nhu cầu thật của Checkout** và bổ sung unit/business tests để xác minh tính tiền.

Đây là hai giới hạn độc lập:

1. **Giới hạn phạm vi thực thi:** mock che code service nên mọi matcher đều không nhìn thấy bug bên trong service.
2. **Giới hạn độ mạnh của hợp đồng:** dù chạy service thật, matcher quá lỏng cũng có thể không xem kết quả sai là vi phạm.

Vì vậy “chạy nhiều lớp hơn” và “viết expectation đúng mức” đều cần thiết; không thể thay thế nhau.

## 4. Ví dụ Pact provider test chỉ ở controller

Ví dụ Java/Spring dùng Pact JVM JUnit 5 cùng MockMvc. Các import và dependency được lược bỏ; cú pháp minh họa cần đối chiếu phiên bản Pact/Spring được chọn.

~~~java
@Provider("orders")
@PactBroker
@WebMvcTest(controllers = OrderController.class)
class OrdersControllerSlicePactTest {

    @Autowired
    MockMvc mockMvc;

    // Spring Framework 6.2+; phiên bản Boot cũ thường dùng @MockBean.
    @MockitoBean
    OrderService orderService;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-42 exists")
    void orderExists() {
        when(orderService.getOrder("ord-42"))
            .thenReturn(new OrderResponse(
                "ord-42", 125000, "READY"
            ));
    }

    @State("order ord-404 does not exist")
    void orderMissing() {
        when(orderService.getOrder("ord-404"))
            .thenThrow(new OrderNotFoundException("ord-404"));
    }
}
~~~

**Bài test này có ích**, nếu mục tiêu được phát biểu đúng: xác minh **HTTP/MVC contract ở controller** với dữ liệu và exception đến từ service đã giả lập. Nó có thể bắt một số thay đổi phá vỡ ở route, DTO serialization, status và exception mapping.

Nhưng nó không chứng minh:

- OrderService lấy được `ord-42` từ repository thật.
- Service tính đúng tiền và đổi trạng thái Carrier.
- Repository tìm được bản ghi dưới database schema đã migrate.
- Ứng dụng Spring Boot khởi động và wiring đầy đủ ở profile triển khai.
- Cấu hình network/server/filters của bản chạy thực giống MVC slice.

Một rủi ro tinh vi: test tự dựng `OrderResponse` với đúng các trường mà Pact đang yêu cầu. Nếu implementation service **chưa từng xây được DTO đó**, test vẫn có thể PASS.

### 4.1. MockMvc có phải là “provider thật” không?

Có hai cách hiểu khác nhau:

- Controller là **code thật** đang được thực thi trong một Spring MVC test context. Việc kiểm tra routing/serialization bằng MockMvc có giá trị đối với tầng đó.
- Nhưng **toàn bộ provider application** không được chạy theo đường xử lý nghiệp vụ thật nếu service đã bị mock. Kết quả vì vậy có **phạm vi hẹp hơn** xác minh qua ứng dụng thật.

Không nên kết luận MockMvc vô dụng hoặc bắt buộc mọi hợp đồng đều phải dùng TCP port. Điều quan trọng là tính trung thực của **đường tạo response**. Một MockMvc test với service thật và database test có thể mạnh hơn một HTTP test qua cổng thật nhưng lại mock chính service tạo response.

### 4.2. Lưu ý Spring test slice và cấu hình an ninh

`@WebMvcTest` thường nạp một tập cấu hình Spring MVC giới hạn và có thể tự cấu hình security tùy phiên bản, dependency và cấu hình. Nếu thêm `@AutoConfigureMockMvc(addFilters = false)` hoặc vô hiệu hóa bảo mật, kết quả không còn chứng minh request đã đi qua security filter thực.

Tương tự, nếu `@ControllerAdvice`, custom Jackson module, filter, interceptor hoặc validator trong sản phẩm không được nạp, test có thể sai khác với ứng dụng chạy thật.

Vì thế khi dùng controller slice, ghi rõ:

- Bean/configuration nào được đưa vào test.
- Filter/security nào được áp dụng hoặc bypass.
- Exception handler và JSON config có khớp application thật không.
- Lớp nào bị thay thế và bài test khác nào bảo vệ chúng.

## 5. Provider state không được dùng để “viết hộ” response

Một Pact interaction thường có trạng thái như:

~~~json
{
  "description": "checkout reads an existing order",
  "providerStates": [
    {"name": "order ord-42 exists"}
  ]
}
~~~

State name diễn tả **điều kiện nghiệp vụ**; nó không ép provider phải có bảng, field hay service cụ thể. Phía provider tự quyết định cách tạo điều kiện đó.

Hai dạng state setup:

| Cách setup | Điều nó làm | Mức bằng chứng |
| --- | --- | --- |
| Stub OrderService trả OrderResponse có sẵn | Tạo output ngay tại ranh giới controller/service | Chỉ kiểm chứng controller/MVC với DTO do test quyết định |
| Seed OrderEntity trong database test, stub CarrierGateway outbound | Tạo input cho service thật xử lý | Bao gồm controller, service, mapper, repository, serializer và hành vi dependency giả lập |

Khi viết provider state, hãy tự hỏi:

> “Tôi đang chuẩn bị **đầu vào/điều kiện** cho provider xử lý, hay đang tạo **chính response** mà Pact sẽ kiểm tra?”

Nếu state trả chính response, bạn cần ghi rõ đây chỉ là controller contract test; đừng trình bày nó như bằng chứng của full provider implementation.

### 5.1. Tránh state rò rỉ

Một state thêm đơn hàng vào database nhưng không dọn sạch có thể khiến state “order does not exist” trả 200. Ngược lại, mock của state trước còn stub có thể làm status hoặc body của state sau sai.

Cần setup độc lập cho từng interaction và cleanup/reset idempotent; tránh phụ thuộc thứ tự Pact chạy. Nếu request HTTP qua Spring Boot random port, test thread và server thread có thể có transaction khác nhau: **rollback trên test thread không tự rollback tác dụng phụ được commit trong request server**.

## 6. Mở rộng phạm vi: xác minh provider chạy thật

Một phương án mạnh hơn là chạy ứng dụng Orders bằng Spring Boot với service thật, repository thật trên database test, nhưng **cô lập CarrierGateway** — một phụ thuộc bên ngoài ranh giới Checkout–Orders.

~~~mermaid
flowchart LR
    V["Pact verifier HTTP"] --> API["Orders Spring Boot thực"]
    API --> CT["Controller + exception handler"]
    CT --> SV["OrderService thực"]
    SV --> DB["OrderRepository + test database"]
    SV --> CG["CarrierGateway mock"]
    SV --> MAP["DTO mapper + Jackson thực"]
    MAP --> RES["HTTP response được Pact so khớp"]
~~~

Khung minh họa:

~~~java
@Provider("orders")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ContractOrderFixture fixture;

    // Chỉ thay outbound dependency; không thay OrderService.
    @MockitoBean
    CarrierGateway carrierGateway;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-42 exists")
    void existingOrder() {
        fixture.reset();
        fixture.saveOrder(
            "ord-42",
            new BigDecimal("1250.00"),
            "trk-42"
        );
        when(carrierGateway.deliveryStatus("trk-42"))
            .thenReturn("READY");
    }

    @State("order ord-404 does not exist")
    void missingOrder() {
        fixture.reset();
    }

    @AfterEach
    void cleanup() {
        fixture.reset();
    }
}
~~~

Ở đây `ContractOrderFixture` là helper test do dự án tự xây dựng, không phải API của Pact. Nó phải ghi dữ liệu qua transaction phù hợp để request HTTP nhìn thấy fixture, xóa đúng tài nguyên test và hoạt động lặp lại được. `OrderService`, `OrderController`, mapper, Jackson và repository là bean thật.

Pact gọi Orders qua HTTP tới port test; Orders đọc dữ liệu từ test database và dùng mock cho CarrierGateway. Khi service tính sai số tiền hoặc controller serialize sai, response thực tế có thể khác Pact. Để kiểm tra đúng trường tiền, các matcher cần phản ánh **giá trị hoặc quy tắc consumer phụ thuộc**, không chỉ kiểu number.

**Đây vẫn không phải end-to-end test:** client HTTP thực của Carrier và hệ thống Carrier production không được kiểm tra. Kiểm tra chúng ở một lớp khác như adapter integration test với WireMock hoặc contract riêng Orders–Carrier.

### 6.1. Vì sao giữ database thật thường hữu ích?

Service có thể hoạt động với một repository mock nhưng hỏng khi dùng JPA thật do:

- Trường được ánh xạ sai kiểu hoặc tên cột.
- N+1 query, lazy loading hoặc transaction gây lỗi khi tạo DTO.
- Thực thi phân trang/lọc không đúng.
- Migration không tương thích với entity.
- Timezone/decimal precision khác nhau giữa H2 và PostgreSQL.

Dùng database test tương thích production (chẳng hạn PostgreSQL qua Testcontainers) tăng độ tin cậy, dù có chi phí chạy cao hơn. Nếu chọn fake repository để giữ provider verification nhanh, cần ghi rõ phần persistence ngoài phạm vi và có **repository/integration tests** riêng.

### 6.2. Giữ các đường xử lý nghiệp vụ quyết định HTTP response

Có những service gọi downstream phức tạp. Bạn có thể mock **cổng outbound** (ví dụ `CarrierGateway`), nhưng nên giữ:

- Logic ánh xạ lỗi gateway thành HTTP 503/504 nếu Pact có interaction đó.
- Logic quyết định 404, 409, validation error hoặc retry/fallback có ảnh hưởng response.
- Mapper entity/domain sang API DTO và Jackson serializer.
- Những nhánh code thực sự quyết định field mà consumer đang đọc.

Nếu mock toàn bộ `OrderService`, các nhánh này có thể không chạy. Nếu mock `CarrierGateway` trả READY, những nhánh trong `OrderService` vẫn được kiểm tra; nhưng việc HTTP client thực gọi Carrier đúng path/header cần test khác.

## 7. Khi nào controller slice với service mock vẫn là lựa chọn hợp lý?

Không phải lúc nào dùng controller slice cũng là sai. Nó phù hợp khi:

1. **Mục tiêu chỉ là bảo vệ MVC contract:** thay đổi route, request DTO, response serialization, status và exception handler.
2. **Các tầng còn lại được bảo vệ bằng lớp kiểm thử khác:** service integration tests, repository tests, contract với downstream.
3. **Team chấp nhận phạm vi bằng chứng hẹp** và không lấy một mình kết quả đó làm điều kiện triển khai provider.
4. **Cần phản hồi nhanh trên pull request:** controller slice chạy nhiều tương tác và bắt sớm lỗi HTTP trong khi full provider verification vẫn chạy ở cổng sau.
5. **Kiến trúc tách biên rõ:** controller gần như chỉ làm adapter, hợp đồng tại controller/MVC là một phần cam kết API đã xác định.

Ngược lại, chỉ chạy controller slice là đặc biệt rủi ro khi:

- Service mới được refactor, thay đổi quy tắc mapping hoặc tính toán.
- Provider có nhiều nguồn dữ liệu và trạng thái nghiệp vụ.
- Tên field và kiểu dữ liệu phụ thuộc mapper/entity thực.
- Các state có điều kiện 200/404/409 phức tạp.
- Endpoint có auth, filter, exception handler, feature flag quan trọng.
- Pipeline dùng **Pact verification PASS** làm tín hiệu chính để cho triển khai độc lập.

### Ma trận mức độ kiểm chứng

| Cấp | Cách chạy | Bắt lỗi gì tốt? | Không được suy ra điều gì? |
| --- | --- | --- | --- |
| L1 | `@WebMvcTest` + MockMvc + mock service | MVC route, binding, serialization với DTO mock | Service, DB, wiring đầy đủ hoạt động |
| L2 | `@SpringBootTest` + MockMvc + service thật + test DB | Service, repository, MVC context ở mức in-process | Network/server config production luôn đúng |
| L3 | `@SpringBootTest(RANDOM_PORT)` + service thật + test DB + downstream stub | HTTP qua server, service, dữ liệu, mapping và response | Downstream production hoạt động, mọi config production đúng |
| L4 | Environment integration / E2E qua nhiều service thật | Kết nối và hành vi của phiên bản ứng dụng đã triển khai | Bao phủ mọi nhánh, mọi lỗi hiếm hoặc khả năng chịu tải |
| Bổ sung | Service unit, repository/adapter, security/resilience tests | Quy tắc nghiệp vụ và các adapter bị cô lập | Tự động bảo đảm Pact của mọi consumer |

Các cấp không phải “độ tốt” tuyệt đối. Một bài L3 với matcher quá lỏng hoặc fixture giả bị sai vẫn có thể lọt lỗi. Chiến lược tốt là **phạm vi rõ ràng + dữ liệu xác định + matching rules đúng + bằng chứng bổ sung phù hợp**.

## 8. Ba nhóm bug dễ lọt khi chỉ mock service

### 8.1. Lỗi mapping dữ liệu

Ví dụ Orders lưu `totalMajor` trong database nhưng API phải trả `totalMinor`. Controller nhận DTO đúng từ mock, do đó không kiểm tra phép quy đổi.

**Cách bảo vệ:** giữ service và response mapper thật trong provider verification; thêm unit test tính tiền với nhiều giá trị biên và decimal precision.

### 8.2. Lỗi xử lý exception

Controller slice có thể stub:

~~~java
when(orderService.getOrder("ord-404"))
    .thenThrow(new OrderNotFoundException("ord-404"));
~~~

Điều này kiểm tra việc exception handler đổi `OrderNotFoundException` thành HTTP 404, nhưng **không chứng minh** service thật có ném exception đó khi database không có đơn. Nếu service thực trả null, ném exception khác hoặc dùng default object, contract thực có thể sai.

**Cách bảo vệ:** tạo provider state không có bản ghi và gọi service/repository thật. Khi cần, bổ sung test riêng cho logic ánh xạ exception.

### 8.3. Lỗi security và cấu hình môi trường

Một test MVC slice có thể tắt filter và gửi request không token; test PASS. Nhưng khi deploy, Spring Security có thể yêu cầu scope khác, trả 403 hoặc thay đổi CORS/header mà Checkout phụ thuộc.

**Cách bảo vệ:** giữ security chain ở ít nhất một lớp verification nếu hợp đồng phụ thuộc auth; dùng credential/issuer test có kiểm soát và kiểm tra response status 401/403 theo nhu cầu consumer. Không dùng fake auth để kết luận toàn bộ quy trình OAuth production đúng.

## 9. Cân bằng giữa tốc độ và độ tin cậy

Một chiến lược hai tầng thường thực dụng:

~~~mermaid
flowchart TD
    A["PR sửa Orders API"] --> B["L1 controller slice: chạy nhanh"]
    B --> C{"PASS?"}
    C -- "Không" --> X["Sửa HTTP/MVC contract"]
    C -- "Có" --> D["L3 full provider verification: service thật + test DB"]
    D --> E{"PASS?"}
    E -- "Không" --> Y["Sửa service, mapper, fixture hoặc contract"]
    E -- "Có" --> F["Adapter/repository/security tests cần thiết"]
    F --> G{"Đủ bằng chứng cho phiên bản ứng viên?"}
    G -- "Không" --> Z["Chặn phát hành"]
    G -- "Có" --> H["Publish verification result + đánh giá deploy"]
~~~

Controller slice hữu ích cho **feedback nhanh**, nhưng khi mục tiêu là kiểm tra version provider có đáp ứng các consumer Pact hay không, cổng cuối cần dựa trên test có phạm vi triển khai đủ sâu hoặc một tổ hợp kiểm thử được quản trị chặt chẽ.

**Không nên publish một kết quả PASS của controller slice như thể nó đã bảo vệ service/repository thật** nếu tổ chức đang dùng Pact Broker và `can-i-deploy` làm deploy gate. Pact Broker lưu các kết quả verification gắn cặp version; nó **không tự biết sâu bên trong test đã mock đến lớp nào**. Đó là trách nhiệm của pipeline, test ownership và chính sách publish kết quả.

### Gợi ý về phân công cổng

| Cổng CI | Lớp test | Mục tiêu |
| --- | --- | --- |
| PR nhanh | MVC/controller slice + unit tests | Phát hiện lỗi cú pháp và hợp đồng HTTP sớm |
| Provider build candidate | Pact provider verification qua ứng dụng thật với fixture | Bằng chứng tương thích đối với candidate |
| Dependency adapter | WireMock/MockWebServer, database integration | Kiểm tra phần outbound/DB bị thay trong contract test |
| Deployment | Pact Broker compatibility + thông tin version môi trường | Chặn cặp phiên bản không đủ bằng chứng |
| Sau deploy | Smoke/observability | Kiểm tra config, routing và kết nối thực tế có hoạt động |

Đừng coi một pipeline đều xanh là bằng chứng tuyệt đối: mỗi lớp có mục tiêu, dữ liệu, môi trường và giới hạn riêng.

## 10. Vai trò của matching rule và provider state trong vấn đề này

Ngay cả khi thay mock bằng service thật, chất lượng Pact còn phụ thuộc vào matching rules.

Ví dụ:

~~~java
new PactDslJsonBody()
    .stringType("id", "ord-42")
    .numberType("totalMinor", 125000)
    .stringValue("deliveryStatus", "READY");
~~~

- `stringType("id", ...)` chỉ yêu cầu id là chuỗi, không bảo đảm đúng `ord-42`.
- `numberType("totalMinor", ...)` chỉ yêu cầu là số, nên 1250 và 125000 đều khớp **kiểu**.
- `stringValue("deliveryStatus", "READY")` cố định đúng trạng thái READY.

Nếu Checkout thực sự phụ thuộc `id` đúng với request và giá chính xác, cần chọn matcher/kiểm thử bổ sung diễn tả được mối liên hệ đó. Pact bảo vệ **những gì contract đã mô tả**, không bảo vệ mọi quy tắc nghiệp vụ ngầm định.

Provider state nên tạo dữ liệu cụ thể để đưa ứng dụng vào nhánh cần xác minh:

~~~java
@State("order ord-42 exists")
void stateOrderExists() {
    fixture.reset();
    fixture.saveOrder("ord-42", new BigDecimal("1250.00"));
}
~~~

State không nên đặt `OrderResponse` trực tiếp vào mock của service nếu mục tiêu là xác minh service thật. Nếu state phục vụ controller slice, có thể dùng stub nhưng phải diễn giải đúng phạm vi hẹp của phép thử.

Một interaction có thể cần thêm downstream mock để trả trạng thái Carrier cố định. Được phép mock **phụ thuộc phía sau provider**, nhưng cần tránh mock chính đoạn code đưa dữ liệu ra response mà consumer phụ thuộc.

## 11. Tương quan với Spring Cloud Contract

**Spring Cloud Contract** có thể tạo provider verification tests và stub từ contract Groovy/YAML DSL; **Pact** thường xuất phát từ nhu cầu consumer và có Pact Broker quản lý phiên bản, verification results. Chúng khác nhau về workflow, nhưng **không framework nào tự giải quyết vấn đề mock sai ranh giới**.

Một provider verification test được sinh bởi Spring Cloud Contract, nếu test base class cấu hình mock toàn bộ service để trả response mong đợi, cũng có nguy cơ chỉ kiểm tra một lát cắt controller. Ngược lại, một test Pact dùng MockMvc nhưng nạp service thật và repository/test database có thể kiểm tra nhiều hơn.

Vì vậy khi review test của cả hai công cụ, đừng chỉ hỏi “dùng Pact hay Spring Cloud Contract?” mà hãy hỏi:

- Test thật sự gửi request đến **thành phần nào**?
- Ai tạo response mà verifier thấy?
- Đầu vào provider state có đi qua business logic không?
- Đâu là nguồn hợp đồng và version được verify?
- Phần bị mock có kiểm thử bổ sung tương ứng không?

Nếu tổ chức cũng publish **Spring Cloud Contract stubs** cho downstream, consumer test với stub không chứng minh provider ứng viên hoạt động đúng trừ khi provider build tương ứng đã được xác minh bằng contract tests. Giữ đúng đường đi của bằng chứng từ contract → provider verification → stub artifact → consumer test → deploy gate.

## 12. Checklist review một Pact provider test với Spring

Trước khi kết luận một bài provider verification đủ dùng làm cổng triển khai, hãy kiểm tra:

1. **Target:** Pact chạy với `MockMvcTestTarget` hay `HttpTestTarget`? Test context thực sự chứa thành phần nào?
2. **Spring scope:** dùng `@WebMvcTest` hay `@SpringBootTest`? Bean service/controller/mapper nào là real, bean nào là mock?
3. **Response source:** DTO/body được tạo bởi service thật, hay được trả trực tiếp từ `when(...).thenReturn(...)`?
4. **Provider state:** tạo fixture có thể tái lập, hay chỉ stub một giá trị để “khớp Pact”?
5. **Security:** filter, authorization và exception handler có được chạy nếu Pact cần kiểm tra chúng?
6. **Database:** query/repository/transaction có được kiểm tra, hay được bảo vệ bằng lớp integration test khác?
7. **Downstream:** gateway nào được stub, lớp adapter HTTP nào không được test, và test nào bảo vệ phần đó?
8. **Matching rules:** những field quan trọng được ràng buộc đúng kiểu/giá trị/format/chính sách không?
9. **Cô lập:** state/setup/cleanup có độc lập giữa các interaction và giữa các CI worker?
10. **Provenance:** verification result gắn với Pact version và provider build nào? Pipeline có phân biệt kết quả controller slice với full verification?
11. **Phát hành:** có đủ dữ liệu Pact Broker và môi trường đích để chạy `can-i-deploy` không?
12. **Giới hạn:** tài liệu test có nêu rõ những gì **chưa được chứng minh** không?

Một hợp đồng “PASS” mà nhóm không trả lời được câu hỏi số 3 và số 10 là dấu hiệu đáng xem lại.

## 13. Bài tập thực hành

Xây dựng một Orders API Spring Boot có:

- `OrderController` với `GET /api/v1/orders/{id}`.
- `OrderService` lấy dữ liệu từ `OrderRepository` và quy đổi `totalMajor` thành `totalMinor`.
- `CarrierGateway` trả trạng thái vận chuyển.
- Hai Pact interaction: đơn tồn tại trả 200 và đơn không tồn tại trả 404.

**Phần A — Chứng minh giới hạn của controller slice**

1. Viết Pact provider verification dùng `@WebMvcTest`, `MockMvcTestTarget` và mock `OrderService` trả DTO chính xác.
2. Cố ý thay đổi service thật để quy đổi tiền sai hoặc không ném `OrderNotFoundException` khi thiếu đơn.
3. Ghi nhận rằng controller slice vẫn có thể PASS, bởi service thật không được chạy.
4. Đổi route, field JSON hoặc response status ở controller và xác định lỗi nào slice phát hiện.

**Phần B — Bổ sung verification trên ứng dụng thật**

5. Dùng `@SpringBootTest(RANDOM_PORT)`, `HttpTestTarget`, repository/test database thật; chỉ mock `CarrierGateway`.
6. Seed `ord-42` có `totalMajor=1250.00`; kiểm tra response và so sánh kết quả với Pact.
7. Tạo state không tồn tại; xác minh logic 404, exception handler và JSON error thực.
8. Làm Pact ràng buộc đúng những giá trị quan trọng mà Checkout thực sự dùng; thêm service unit tests cho quy đổi số tiền.
9. Dọn fixture idempotent sau từng interaction, thử chạy toàn suite nhiều lần và đảo thứ tự.

**Phần C — Thiết kế CI/CD**

10. Đề xuất cổng PR nhanh bằng controller slice và cổng candidate bằng full provider verification.
11. Chỉ rõ kết quả nào được publish lên Pact Broker, kèm provider version; nêu cách tránh publish một PASS của slice với mức khẳng định quá rộng.
12. Bổ sung test cho `CarrierGateway` adapter bằng HTTP stub và mô tả giới hạn còn lại.

**Tiêu chí đạt:** giải thích rõ controller slice PASS không đồng nghĩa Orders service đúng, chứng minh một bug lọt qua mock và bị phát hiện khi chạy service thật (hoặc bởi test nghiệp vụ phù hợp), và thiết kế được chiến lược test có phạm vi bằng chứng rõ ràng trước khi deploy.

## Tổng kết

**Chỉ xác minh controller với service bị mock** là một công cụ hữu ích để bảo vệ phần giao tiếp HTTP/MVC, nhưng nó không chứng minh provider thực sự có thể tạo response từ dữ liệu và quy tắc nghiệp vụ. Pact chỉ đối chiếu response của **target được cấu hình** với contract; nó không tự phân biệt DTO từ mock và DTO từ service thật. Trong Java/Spring, cần chọn độ sâu hợp lý, để những lớp quyết định status/body/header chạy thật khi muốn dùng kết quả làm bằng chứng tương thích, và chỉ thay các dependency nằm ngoài ranh giới cần kiểm chứng. Kết hợp provider state cô lập, matching rules phù hợp, test adapter/repository bổ sung và quản lý version trên Pact Broker giúp cổng CI/CD tránh cảm giác an toàn sai do mock quá sâu.
