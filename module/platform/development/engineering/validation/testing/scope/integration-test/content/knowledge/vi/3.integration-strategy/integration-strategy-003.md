# Phân biệt kiểm tra một adapter với kiểm tra cả luồng thành phần

## 1. Hai loại kiểm thử cùng dùng phụ thuộc thật nhưng trả lời hai câu hỏi khác nhau

Trong chương **Chiến lược tích hợp** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học cách xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu đều có thể được dùng ở cả hai mức kiểm thử. Điểm khác biệt quyết định nằm ở **ranh giới được thực thi** và **giả thuyết mà test cần chứng minh**.

Giả sử một ứng dụng nhận yêu cầu đặt hàng:

- HTTP controller nhận `POST /api/orders`.
- `CreateOrderService` kiểm tra yêu cầu, áp dụng quy tắc nghiệp vụ và gọi `OrderPersistencePort`.
- `JpaOrderAdapter` hiện thực port để ghi order vào PostgreSQL qua Spring Data JPA.
- Ứng dụng có thể có thêm `OrderEventPublisherAdapter` để gửi sự kiện qua broker.

Trong kiến trúc ports-and-adapters (hexagonal), **port** là hợp đồng mà phần lõi sử dụng hoặc cung cấp; **adapter** là lớp cụ thể kết nối hợp đồng đó với giao thức, framework hoặc hệ thống ngoài.

```mermaid
flowchart LR
    C["HTTP Client"] --> A["HTTP Controller<br/>Inbound adapter"]
    A --> S["CreateOrderService<br/>Use case / application"]
    S --> P["OrderPersistencePort"]
    P --> J["JpaOrderAdapter<br/>Outbound adapter"]
    J --> D[("PostgreSQL")]
    S --> E["OrderEventPort"]
    E --> K["KafkaPublisherAdapter"]
    K --> B[("Kafka broker")]
    classDef core fill:#edf4ff,stroke:#4d74a5,color:#18345a
    classDef edge fill:#f4f0e7,stroke:#947c51,color:#43351f
    class S,P,E core
    class A,J,K edge
```

Hai cách kiểm tra quan trọng:

1. **Kiểm tra một adapter (adapter-focused integration test):** khởi chạy `JpaOrderAdapter` và PostgreSQL thật, gọi trực tiếp qua `OrderPersistencePort`, rồi quan sát dữ liệu trong DB. Hỏi: *Adapter có chuyển đổi dữ liệu, thao tác SQL/JPA và tuân thủ hợp đồng của port không?*
2. **Kiểm tra cả luồng thành phần (component-flow integration test):** gửi HTTP request đến ứng dụng, để controller → service → persistence adapter → PostgreSQL cùng chạy, rồi xác minh response lẫn trạng thái dữ liệu. Hỏi: *Các lớp thật của thành phần có phối hợp đúng để hoàn tất hành vi nghiệp vụ này không?*

Ở đây **thành phần** có thể là một ứng dụng/service có thể triển khai độc lập. “Cả luồng thành phần” là luồng xuyên qua các lớp trong thành phần theo kịch bản đã chọn; nó **không tự động đồng nghĩa** với kiểm thử end-to-end qua toàn bộ microservice hay toàn bộ hạ tầng production.

## 2. Kiểm tra một adapter: tập trung vào hợp đồng tại một ranh giới

Một adapter chuyển đổi giữa mô hình hoặc giao thức của ứng dụng và giao diện kỹ thuật của phụ thuộc. Adapter thường là nơi phát sinh lỗi có tính kỹ thuật: sai column mapping, sai enum, timezone, câu SQL không tương thích, transaction configuration, header HTTP, encoding, retry hoặc message serialization.

Test tập trung vào adapter cố ý thu hẹp đường chạy:

```text
Test ──gọi port──> Persistence Adapter ──JPA/SQL──> PostgreSQL thật
                   [đối tượng đang thử]           [phụ thuộc thật]

Không đi qua Controller hoặc CreateOrderService.
```

### 2.1. Cấu trúc và assertion phù hợp

Đầu vào nên thể hiện *hợp đồng của port*, ví dụ một đơn hàng có `requestId`, `productId`, `quantity`, `status`. Kết quả cần kiểm tra ở phía phụ thuộc thật hoặc thông qua giao diện port; chỉ xác nhận method của mock được gọi là chưa đủ cho một integration test với DB.

| Adapter cần kiểm tra | Phụ thuộc nên hiện diện trong test | Bằng chứng quan trọng |
| --- | --- | --- |
| Persistence adapter | PostgreSQL/MySQL đúng họ DB đích, schema/migration thực tế | Mapping, query, constraint, insert/update/find, thứ tự và điều kiện lọc. |
| HTTP client adapter | HTTP stub có thể nhận request như WireMock, hoặc sandbox đối tác nếu cần | URL, method, headers, JSON, timeout/error mapping; stub không chứng minh dịch vụ thật tương thích. |
| Message producer adapter | Broker thật chạy trong Testcontainers khi tích hợp broker là trọng tâm | Topic/queue, key, headers, payload serialization, publish/ack theo cấu hình thử. |
| Message consumer adapter | Broker thật và handler liên quan | Deserialization, mapping, xử lý message hợp lệ/lỗi, cơ chế ack/retry đã đưa vào phạm vi. |
| Cache adapter | Redis thật hoặc backend tương đương phụ thuộc đích | Key encoding, TTL, serialization, read/write/invalidation ở case đã định. |

Adapter-focused test thích hợp khi yêu cầu có tính *biên dịch dữ liệu hoặc giao thức*: “lưu `PENDING` thành giá trị đúng trong database”, “HTTP client map `404` thành `NotFound`”, “Kafka message chứa `orderId` ở key”. Test chạy qua ít lớp nên khi đỏ dễ xác định lỗi ở ranh giới.

### 2.2. Ví dụ: xác minh JPA adapter với PostgreSQL thật

Giả sử hệ thống có port `OrderPersistencePort#save(Order)`, domain object `Order` và adapter `JpaOrderAdapter`. SQL schema có bảng `orders` với các cột `request_id`, `product_id`, `quantity`, `status`. Đây là khung test minh họa cho **Spring Boot 3 + JUnit 5 + Testcontainers**, cần chỉnh tên lớp/schema theo dự án:

```java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(JpaOrderAdapter.class)
@Testcontainers
class JpaOrderAdapterIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderPersistencePort adapter;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    @Test
    void savesDomainOrderWithCorrectDatabaseMapping() {
        String requestId = UUID.randomUUID().toString();
        Order order = new Order(
                requestId, "SKU-42", 2, OrderStatus.PENDING
        );

        adapter.save(order);
        entityManager.flush(); // Buộc JPA gửi SQL xuống DB.
        entityManager.clear(); // Tránh dùng entity còn nằm trong persistence context.

        List<Map<String, Object>> rows = jdbc.queryForList(
                """
                select product_id, quantity, status
                from orders
                where request_id = ?
                """,
                requestId
        );

        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("product_id")).isEqualTo("SKU-42");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
    }
}
```

Các annotation/import JUnit, Spring Data JPA, Testcontainers, Jakarta Persistence, AssertJ và Java được lược khỏi đoạn trích để tập trung vào ranh giới; ví dụ giả định migration đã tạo schema tương ứng. Trong dự án thực tế, cần bảo đảm migration được chạy trong test profile và adapter được import cùng các dependency cần thiết. Có thể khai báo `@ServiceConnection` thay `@DynamicPropertySource` nếu dùng phiên bản Spring Boot hỗ trợ.

**Điều test chứng minh khi xanh:** lời gọi vào persistence port đi qua adapter thật, JPA sinh thao tác DB hợp lệ và PostgreSQL thấy những cột/giá trị được assert trong transaction của test. Nó phát hiện một số lỗi mapping/schema mà unit test mock repository khó bắt được.

**Điều test chưa chứng minh:** controller chấp nhận request đúng, service áp dụng đúng validation, Spring ứng dụng đầy đủ chọn đúng implementation port, hoặc đơn hàng đã commit sau một request HTTP. Theo mặc định, `@DataJpaTest` dùng transaction và rollback khi test kết thúc; `flush()` xác minh SQL được thực thi, **không** tương đương bằng chứng về commit và durability. Nếu mục tiêu là kiểm tra commit/rollback tại ranh giới request, phải thiết kế test riêng với transaction phù hợp.

## 3. Kiểm tra cả luồng thành phần: xác minh sự phối hợp của các lớp thật

Đối với một hành vi nghiệp vụ, rủi ro có thể nằm **giữa** adapter và phần lõi ứng dụng: cấu hình dependency injection sai, controller map sai field, service quên gọi port, transaction đặt sai vị trí hoặc exception bị biến thành response không đúng.

Test cả luồng chọn điểm vào công khai rồi quan sát kết quả bên ngoài:

```text
Test HTTP
   ↓
Controller thật → CreateOrderService thật → OrderPersistencePort
                                           ↓
                                   JpaOrderAdapter thật
                                           ↓
                                      PostgreSQL thật

Assert: HTTP response + dữ liệu đã lưu sau khi request hoàn tất.
```

Một test như vậy kiểm tra đồng thời hợp đồng request/response, wiring Spring, quy tắc xử lý đi qua service, thao tác persistence và một phần transaction behavior. Mức bằng chứng mạnh hơn cho **kịch bản nghiệp vụ cụ thể** vì có nhiều lớp cùng tham gia; đổi lại, khi test đỏ cần truy vết đường chạy dài hơn.

### 3.1. Ví dụ: đi qua HTTP, service và PostgreSQL

Vẫn với kịch bản tạo order ở trên, giả định API có hợp đồng: `POST /api/orders` nhận `requestId`, `productId`, `quantity`; tạo thành công trả HTTP `201`, body chứa `status = PENDING`; database lưu đúng một record tương ứng. Đoạn khung dưới đây chỉ thử luồng lưu order; nếu ứng dụng bắt buộc publish sự kiện, phải bổ sung broker thật hoặc test double có chủ đích và nêu rõ phần đó trong ranh giới.

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
class CreateOrderFlowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createsOrderThroughEntireComponentFlow() {
        requestId = UUID.randomUUID().toString();

        ResponseEntity<JsonNode> response = http.postForEntity(
                "/api/orders",
                Map.of(
                        "requestId", requestId,
                        "productId", "SKU-42",
                        "quantity", 2
                ),
                JsonNode.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("PENDING");

        List<Map<String, Object>> rows = jdbc.queryForList(
                """
                select product_id, quantity, status
                from orders
                where request_id = ?
                """,
                requestId
        );
        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("product_id")).isEqualTo("SKU-42");
        assertThat(((Number) rows.get(0).get("quantity")).intValue())
                .isEqualTo(2);
        assertThat(rows.get(0).get("status")).isEqualTo("PENDING");
    }

    @AfterEach
    void deleteFixture() {
        if (requestId != null) {
            jdbc.update(
                    "delete from orders where request_id = ?",
                    requestId
            );
        }
    }
}
```

Ở đây code minh họa cũng lược phần `import` và cấu hình xây dựng ứng dụng. Test cần những dependency thích hợp (Spring Boot test, JDBC, PostgreSQL driver, Testcontainers JUnit/PostgreSQL), Docker hoạt động và schema được migration. Nếu có bảng liên kết, cleanup phải theo quan hệ khóa ngoại; trong suite chạy song song nên dùng chiến lược cô lập database/schema/fixture rõ ràng thay vì xóa dữ liệu chung một cách tùy tiện.

**Điều test chứng minh khi xanh:** request HTTP đi vào ứng dụng qua cổng thật, các lớp được nối đủ để tạo response như contract và PostgreSQL có bản ghi mang ID duy nhất được tạo trong request đó. Vì request chạy ở luồng server riêng và query kiểm tra được thực hiện sau khi response về, kết quả này cho thấy trạng thái database đã có thể được đọc từ phía test sau request, với giả định service hoàn tất ghi trước khi trả lời.

**Điều test chưa chứng minh:** mọi field, mọi trường hợp lỗi, retry đồng thời, idempotency, event Kafka hay đối tác thanh toán thật đều đúng. `@SpringBootTest` chỉ tải ứng dụng theo profile hiện hành; nếu `OrderPersistencePort` bị thay bằng mock hoặc datasource chuyển sang H2, phạm vi bằng chứng đổi theo. Phải kiểm tra bean thực sự và nguồn kết nối thực sự.

### 3.2. Vì sao không chỉ dùng `@DataJpaTest` cho mọi thứ?

`@DataJpaTest` ưu tiên một slice liên quan đến JPA và có thể bỏ qua controller, use case hoặc các bean ứng dụng khác. Một test ở mức này trả lời rất tốt “mapping và truy vấn của adapter có đúng không?” nhưng không bảo vệ wiring của toàn luồng.

Ngược lại, `@SpringBootTest` thường khởi tạo phạm vi rộng hơn, song **annotation không tự làm test trở thành integration test đầy đủ**: test phải thực sự kích hoạt những lớp cần xét và có assertion quan sát được tác dụng của chúng. `@WebMvcTest` với service mock là test HTTP layer hữu ích, nhưng không phải test đi hết controller → service → database.

## 4. Bảng so sánh để xác định đúng phạm vi

| Tiêu chí | Kiểm tra một adapter | Kiểm tra cả luồng thành phần |
| --- | --- | --- |
| **Câu hỏi chính** | Adapter thực hiện đúng contract ở một ranh giới không? | Các lớp trong thành phần phối hợp đúng cho một use case không? |
| Điểm vào test | Port, adapter method, client hoặc handler | HTTP/API, application entry point hoặc điểm vào nghiệp vụ đã chọn |
| Thành phần thật | Adapter và phụ thuộc được nhắm tới | Controller/handler, service, port, adapter và phụ thuộc nằm trên luồng |
| Test double | Có thể thay phần lõi không liên quan; với HTTP đối tác có thể stub server | Chỉ thay phụ thuộc ngoài phạm vi và phải công khai thay thế |
| Lỗi nổi bật | SQL, mapping, serialization, header, codec, protocol, error mapping | Wiring, phối hợp use case, validation, transaction, propagation lỗi, kết quả nghiệp vụ |
| Lỗi dễ bỏ lọt | Controller/service không gọi đúng, luồng khác cần adapter | Nhánh hoặc tình huống chưa gọi; lỗi adapter trong trường hợp hiếm |
| Chi phí chạy | Thường nhỏ hơn nếu ít bean/tài nguyên; container thật vẫn có chi phí | Thường nhiều bean và phụ thuộc, thời gian khởi tạo và cô lập cao hơn |
| Khi test đỏ | Khoanh vùng nguyên nhân tương đối hẹp | Bằng chứng ảnh hưởng hành vi đầu cuối của thành phần, chẩn đoán rộng hơn |
| Tính ổn định CI | Tốt khi fixture, version và phụ thuộc được kiểm soát | Cần kiểm soát dữ liệu, thứ tự, đồng bộ, transaction và tài nguyên nhiều hơn |

Không nên phân loại chỉ dựa trên việc có dùng Testcontainers hay không. **Cùng một PostgreSQL container** có thể phục vụ test adapter gọi trực tiếp port và test cả luồng gửi HTTP; mục tiêu, điểm vào và assertion mới quyết định phạm vi.

## 5. Cùng một lỗi, hai mức test phát hiện khác nhau ra sao?

Giả sử hệ thống gặp các lỗi sau:

| Thay đổi gây lỗi | Adapter-focused test | Component-flow test | Lý do |
| --- | --- | --- | --- |
| Map `OrderStatus.PENDING` sai thành `NEW` trong JPA entity | **Có thể bắt**, nếu assert giá trị cột thực tế | **Có thể bắt**, nếu assert trạng thái được lưu | Cả hai cùng đi qua adapter thật và có assertion phù hợp. |
| `CreateOrderService` quên gọi `save()` | **Không bắt** bằng test gọi trực tiếp adapter | **Có thể bắt** bằng assert dữ liệu sau HTTP | Lỗi nằm ở điều phối use case. |
| Controller map `quantity` từ request sai | Không bắt | Có thể bắt | Điểm vào adapter bỏ qua HTTP mapping. |
| Cấu hình DI của ứng dụng inject nhầm adapter | Có thể không bắt khi dùng `@Import` đích danh | Có thể bắt nếu chạy context giống ứng dụng | Adapter test ép chọn implementation để tập trung hợp đồng của nó. |
| PostgreSQL từ chối kiểu cột do schema migration sai | Có thể bắt với DB/migration thật | Có thể bắt với DB/migration thật | Quan sát cùng ranh giới database. |
| Service commit trước/sau việc ghi sai như contract yêu cầu | Thường chưa đủ bằng chứng nếu chỉ test adapter trong transaction rollback | Có thể bắt khi đưa ra tình huống lỗi và kiểm tra dữ liệu sau request | Cần quan sát transaction ở ranh giới use case. |
| Kafka publish bị lỗi | Không bắt bằng test persistence adapter | Chỉ bắt nếu broker/publisher nằm trên luồng test và được quan sát | “Cả luồng” phải xác định rõ luồng nào được thử. |
| Cùng một request chạy đồng thời tạo bản ghi trùng | Chưa bắt với một lời gọi đơn lẻ | Chưa bắt với một request đơn lẻ | Cần test cạnh tranh/idempotency riêng. |

**Quan trọng:** từ “có thể bắt” phụ thuộc vào **assertion cụ thể**, dữ liệu thử và việc thành phần thật tham gia. Không có cấp test nào tự động phát hiện mọi lỗi thuộc nhóm đó.

## 6. Thiết kế một chiến lược kết hợp có hiệu quả

Hai mức test bổ sung cho nhau. Cách thường hữu ích là thử **hợp đồng kỹ thuật ở adapter** với đủ case biên và lỗi, rồi chọn **những luồng nghiệp vụ đại diện, có rủi ro cao** để đi xuyên qua thành phần thật.

### 6.1. Ví dụ phân bổ cho luồng đặt hàng

| Lớp bằng chứng | Một số kịch bản nên có | Vì sao kiểm tra ở mức đó? |
| --- | --- | --- |
| Unit test của use case | Số lượng âm bị từ chối, quy tắc giá, phân nhánh nghiệp vụ | Phản hồi nhanh, thử nhiều biến thể logic, có thể dùng fake port. |
| Persistence adapter integration | Save/find/update, status mapping, unique constraint trên `request_id`, query điều kiện | Cần schema và database thật; không cần HTTP/controller. |
| HTTP client adapter integration | Request/response JSON, auth header, timeout, mapping lỗi với server giả lập | Tập trung tương thích protocol ở phía client mà không phụ thuộc dịch vụ ngoài. |
| Messaging adapter integration | Key, headers, JSON serializer và publish/consume với broker Testcontainers | Cần broker thật để kiểm chứng tích hợp messaging. |
| Component-flow integration | Tạo order hợp lệ → `201` + lưu DB, validation lỗi → `400` + không lưu, lỗi lưu DB → response và rollback phù hợp | Cần đường đi qua nhiều lớp và kiểm chứng tác dụng phụ nghiệp vụ. |
| Contract/E2E/operational check | Consumer downstream hiểu event, sandbox đối tác, luồng qua nhiều service, tải và lỗi mạng | Bổ sung bằng chứng ngoài ranh giới một thành phần. |

Không phải mọi nhánh unit test cần có một phiên bản component-flow trùng hệt. Chọn một số luồng đại diện theo rủi ro: có nhiều điểm nối, giao dịch quan trọng, phụ thuộc thay đổi thường xuyên hoặc lỗi có tác động cao.

### 6.2. Năm câu hỏi để chọn mức test

1. **Khả năng lỗi nằm ở đâu?** Nếu lỗi có thể do mapping SQL/JSON, ưu tiên adapter. Nếu ở phối hợp controller–service–port, ưu tiên component flow.
2. **Điều kiện để tạo bằng chứng là gì?** “Port lưu đúng enum” cần DB thật; “request hợp lệ tạo order” cần điểm vào và service thật.
3. **Phụ thuộc nào bắt buộc phải thật?** Dùng PostgreSQL/Testcontainers để kiểm tra PostgreSQL; dùng WireMock khi cần điều khiển lỗi HTTP của bên ngoài; nếu muốn chứng minh đối tác thật tương thích, cần thêm test với đối tác thật/sandbox.
4. **Assertion nào xác nhận hậu quả có thể quan sát?** Kiểm tra HTTP status **và** DB/event khi hợp đồng yêu cầu; tránh chỉ assert mock interaction.
5. **Chi phí CI có tương xứng rủi ro không?** Tận dụng fixture cô lập, test slice khi phù hợp; giữ một tập luồng đầy đủ đủ mạnh để bắt lỗi wiring và transaction.

Quy tắc thực hành: khi có thể viết assertion đơn giản ở ranh giới gần lỗi nhất, hãy bắt lỗi ở đó; thêm test luồng để bảo vệ **việc ghép nối và kết quả nghiệp vụ** mà test adapter không thấy.

## 7. Những bẫy khiến tên test không phản ánh phạm vi thực

### 7.1. Gọi là “full flow” nhưng thay port quan trọng bằng mock

```java
@SpringBootTest
class CreateOrderFlowTest {
    @MockitoBean // Hoặc @MockBean ở Spring Boot phiên bản cũ.
    OrderPersistencePort orderPersistence;
}
```

Nếu kiểm tra chỉ đến mock, test có thể chứng minh controller/service **cố gọi port** nhưng không chứng minh dữ liệu được lưu. Đây có thể là lựa chọn hợp lý khi muốn tách rủi ro DB, miễn là tên test, mô tả và kết luận phản ánh đúng ranh giới. Một `@SpringBootTest` không làm cho mọi outbound integration tự trở thành thật.

### 7.2. Gọi là “adapter integration” nhưng tất cả dependency đều mock

```java
@Mock Repository repository;
JpaOrderAdapter adapter = new JpaOrderAdapter(repository);

adapter.save(order);
verify(repository).save(any());
```

Đây là một test tương tác của adapter với repository giả; nó không đi qua SQL, schema hay DB engine. Muốn kiểm tra tích hợp persistence, giữ repository/JPA và database thật trong ranh giới thử.

### 7.3. Test transaction trong cùng một transaction rồi suy ra đã commit

`@DataJpaTest` thường mở transaction cho test và rollback sau khi kết thúc; JPA persistence context có thể trả dữ liệu từ cache của nó. Cần `flush()` và một phép đọc phù hợp để kiểm tra lệnh SQL đã được thi hành. Nếu yêu cầu liên quan commit, rollback tại biên HTTP hoặc hiệu lực sau lỗi, thiết kế test quan sát **sau ranh giới transaction cần kiểm tra**; không dùng việc đọc lại entity trong cùng persistence context làm chứng cứ đủ.

Với `RANDOM_PORT`, request được xử lý trong luồng server riêng, nên transaction của phương thức test không tự rollback thao tác phía server. Dùng fixture ID riêng, cleanup chắc chắn và nếu cần xác minh commit sau response thì đọc trạng thái từ database ở phía test.

### 7.4. Test bất đồng bộ bằng thời gian ngủ cố định

Với event consumer hoặc outbox publisher, `Thread.sleep(...)` làm test chậm và chập chờn. Hãy chờ **điều kiện nghiệp vụ** với timeout hữu hạn:

```java
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(jdbc.queryForObject(
            "select count(*) from processed_events where event_id = ?",
            Integer.class,
            eventId
    )).isEqualTo(1);
});
```

Chờ bằng Awaitility chỉ kiểm tra kịch bản trong giới hạn quan sát. Để chứng minh tính idempotent với redelivery, phải **gửi event trùng có chủ đích** và assert tác dụng phụ tương ứng; một event được xử lý một lần không đủ cho kết luận đó.

### 7.5. Fixture không cô lập làm “PASS” sai nghĩa

Nếu nhiều test dùng chung `requestId = "ORDER-1"`, truy vấn thấy bản ghi đã có thể khiến test xanh dù luồng hiện tại không ghi gì. Tạo ID duy nhất, kiểm soát dữ liệu đầu vào, dọn dữ liệu đúng thứ tự và tránh dùng database chia sẻ không cô lập khi chạy CI song song. Cũng cần định rõ ai tạo schema, migration nào chạy và phiên bản container là gì.

## 8. Diễn đạt kết luận theo đúng bằng chứng

| Kết quả quan sát | Phát biểu có cơ sở | Phát biểu quá mức |
| --- | --- | --- |
| `JpaOrderAdapterIT` xanh trên PostgreSQL 16 | “Adapter ghi `PENDING`, `quantity = 2` và `productId` vào đúng cột trong kịch bản được thử.” | “Luồng tạo order của ứng dụng đã đúng.” |
| `CreateOrderFlowIT` xanh khi gửi HTTP vào ứng dụng | “HTTP tạo order hợp lệ trả `201` và bản ghi tương ứng hiện diện trong PostgreSQL được cấu hình.” | “Tất cả order, retry và lỗi phân tán đều đúng.” |
| HTTP client adapter xanh với WireMock | “Client tạo request đúng và xử lý response giả lập theo các case đã assert.” | “Đối tác ngoài production chắc chắn chấp nhận request.” |
| Kafka producer adapter publish được message | “Message với key/payload đã assert xuất hiện trên broker trong test.” | “Mọi consumer downstream đều xử lý chính xác và đúng một lần.” |

Khi review một test, có thể điền mẫu:

> **Điểm vào:** [port/HTTP/message]. **Đường chạy thật:** [các lớp và phụ thuộc]. **Thay thế:** [mock/stub nào]. **Quan sát:** [response, DB, event]. **Kết luận:** [điều test đã xác nhận]. **Giới hạn:** [điều chưa thử].

Mẫu này giúp người đọc hiểu ý nghĩa của test mà không phải đoán từ tên class hay annotation.

## 9. Tự luyện chọn ranh giới kiểm thử

**Tình huống A.** API tạo order trả `201` nhưng cột `quantity` thành `0` trong PostgreSQL. Nên viết test gì trước?

Gợi ý: thêm **adapter-focused test** với input `quantity = 2` và query đọc trực tiếp cột `quantity` để khoanh vùng mapping. Sau đó, nếu cần bảo vệ việc truyền dữ liệu từ HTTP vào service và DB, bổ sung **component-flow test** từ request đến bản ghi.

**Tình huống B.** `JpaOrderAdapterIT` xanh nhưng production endpoint trả `500` vì Spring không inject được `OrderPersistencePort`. Test nào có khả năng phát hiện?

Gợi ý: **component-flow test** chạy Spring context với cấu hình gần ứng dụng triển khai sẽ kiểm tra việc ghép nối bean. Adapter test với `@Import(JpaOrderAdapter.class)` có thể hợp lệ ngay cả khi wiring production sai.

**Tình huống C.** Kafka adapter test xanh nhưng request tạo order thành công mà không phát event. Test nào cần bổ sung?

Gợi ý: **component-flow test** qua service và đường xuất event, có broker thật hoặc outbox được quan sát. Adapter test chỉ chứng minh khả năng publish khi **được gọi**, chưa chứng minh use case luôn gọi publish đúng thời điểm.

**Tình huống D.** Component flow xanh với WireMock, nhưng đối tác thật từ chối header chữ ký.

Gợi ý: giữ adapter-focused test để phát hiện hồi quy việc tạo chữ ký với các test vector có cơ sở; thêm **contract test hoặc sandbox integration** với đối tác thật để có bằng chứng tương thích ở biên đối tác. Không thể suy rộng thành công với một stub thành thành công với mọi môi trường ngoài.

## Kết luận

**Kiểm tra một adapter** trả lời liệu một điểm nối kỹ thuật có thực hiện đúng hợp đồng của nó với phụ thuộc được thử hay không. **Kiểm tra cả luồng thành phần** trả lời liệu những lớp thật có phối hợp để hoàn thành hành vi nghiệp vụ được chọn hay không. Hai mức kiểm tra có thể dùng cùng JUnit, Spring và Testcontainers nhưng khác ở điểm vào, phạm vi thực thi, assertion và giới hạn suy luận. Chiến lược tích hợp hiệu quả giữ các test adapter đủ sâu để bảo vệ từng ranh giới, đồng thời có các test luồng đại diện để bảo vệ wiring, transaction và tác dụng phụ của use case trong CI.
