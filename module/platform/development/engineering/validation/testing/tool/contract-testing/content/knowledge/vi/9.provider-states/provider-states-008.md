# Cô lập dữ liệu và dọn dẹp sau từng tương tác

## Mục tiêu bài học

Trong **Pact provider verification**, mỗi tương tác cần được kiểm tra trên một trạng thái dữ liệu có thể dự đoán. Một bài test trả về đúng JSON ở lần chạy đầu nhưng sai ở lần chạy tiếp theo thường không chỉ ra lỗi hợp đồng: dữ liệu từ tương tác trước có thể còn trong database, cache, hàng đợi hoặc mock.

Sau bài học, bạn có thể:

- Giải thích `provider state` dùng để tạo **điều kiện đầu vào** và vì sao mỗi interaction cần độc lập với thứ tự chạy.
- Tổ chức chu trình **thiết lập dữ liệu → gửi request → xác minh → dọn dẹp** cho Pact JVM và Spring Boot.
- Chọn chiến lược cô lập database, bộ nhớ, mock, message broker và dịch vụ phụ thuộc theo phạm vi hợp đồng.
- Phân biệt rollback của một transaction test với việc dọn dữ liệu được ghi bởi HTTP request chạy trên thread/transaction khác.
- Thiết kế fixture có định danh riêng, teardown có thể chạy lặp lại, và cơ chế chạy CI song song mà không làm các interaction ảnh hưởng nhau.

## 1. Vấn đề: Pact xanh hoặc đỏ tùy bài nào chạy trước

Xét hệ thống có **Checkout** là consumer và **Orders** là provider. Checkout cần hai tương tác:

**Trạng thái A — đơn hàng tồn tại:**

~~~http
GET /api/v1/orders/ord-contract-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-contract-42",
  "totalMinor": 125000,
  "deliveryStatus": "READY"
}
~~~

**Trạng thái B — đơn hàng không tồn tại:**

~~~http
GET /api/v1/orders/ord-contract-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "ORDER_NOT_FOUND"
}
~~~

Hai request giống nhau, nhưng kết quả khác do **điều kiện dữ liệu ban đầu**. Trong Pact, consumer mô tả điều kiện bằng tên provider state; phía Orders chịu trách nhiệm chuẩn bị đúng điều kiện trước khi verifier gửi request.

Nếu trạng thái A chèn bản ghi rồi không dọn, trạng thái B có thể trả 200 thay vì 404. Nếu trạng thái B chạy trước, cả hai interaction có thể lại PASS. Test lúc đó **phụ thuộc thứ tự**, không còn là phép xác minh đáng tin.

Trong bài học này:

- **Fixture** là dữ liệu được tạo phục vụ kiểm thử, chẳng hạn đơn hàng `ord-contract-42`.
- **Isolation (cô lập)** nghĩa là trạng thái đầu vào và tác dụng phụ của một interaction không được làm thay đổi kết quả interaction khác.
- **Cleanup/teardown (dọn dẹp)** là việc trả các tài nguyên đã thay đổi về trạng thái kiểm soát được sau interaction, kể cả khi assertion thất bại.
- **Determinism (tính xác định)** nghĩa là cùng một contract, provider build và cấu hình test sẽ cho kết quả tương đương khi chạy lại.

## 2. Vòng đời một interaction của Pact provider

~~~mermaid
sequenceDiagram
    participant V as Pact verifier
    participant S as Provider state setup
    participant P as Orders HTTP API
    participant D as Test dependencies
    participant C as Cleanup
    V->>S: Yêu cầu state "order exists"
    S->>D: Seed fixture và cấu hình double
    S-->>V: Setup hoàn tất
    V->>P: Gửi HTTP request từ Pact
    P->>D: Đọc/ghi dữ liệu, gọi dependency
    P-->>V: HTTP response
    V->>V: So khớp status, header, body
    V->>C: State teardown / test teardown
    C->>D: Xóa dữ liệu, reset mock, dọn side effects
    C-->>V: Kết quả cleanup
~~~

Hình mô tả **luồng hợp lý**. Cách gọi callback teardown và điều kiện callback chạy khi có lỗi phụ thuộc phiên bản Pact/JUnit và cấu hình runner; cần thêm cơ chế dọn dẹp dự phòng hoặc tài nguyên có vòng đời tự động khi thiết kế test.

Một lần verification đáng tin cần ba bảo đảm:

1. **Trước request:** provider state tạo ra đầy đủ điều kiện đã mô tả trong Pact. Dữ liệu cũ không làm thay đổi kết quả.
2. **Trong request:** endpoint, routing, validation, serialization và phần logic tạo response của Orders thực sự chạy. State callback không dựng sẵn response để thay Orders.
3. **Sau request:** tài nguyên được khôi phục hoặc loại bỏ, và lỗi dọn dẹp được báo ra; interaction tiếp theo không phải phụ thuộc vào việc interaction trước có PASS hay không.

**Thứ tự các interaction không phải hợp đồng.** Không viết một provider state giả định rằng interaction “tạo đơn” đã chạy trước interaction “đọc đơn”. Mỗi interaction cần tự thiết lập dữ liệu cần thiết.

## 3. Cô lập cái gì? Không chỉ là bảng trong database

| Nguồn trạng thái | Ví dụ gây nhiễm chéo | Cách cô lập thường dùng |
| --- | --- | --- |
| Database | Bản ghi `ord-contract-42` còn sau test 200 | Database/schema riêng, fixture có khóa định danh, cleanup theo khóa |
| Transaction | Request HTTP commit bản ghi trong transaction riêng | Xóa/khôi phục bằng thao tác thực; không chỉ dựa vào `@Rollback` |
| Cache | GET 200 đã cache kết quả, sau đó state 404 vẫn đọc cache cũ | Prefix key riêng, evict đúng key, test cache với cấu hình phù hợp |
| Mockito mock | Stub `when(...).thenReturn(...)` từ state trước còn hiệu lực | Reset hoặc cấu hình lại trước interaction; tránh mock dùng chung giữa luồng song song |
| Đồng hồ / ID generator | Thời gian hoặc ID ngẫu nhiên làm fixture thay đổi | Inject `Clock`/ID generator có thể điều khiển trong test |
| Hàng đợi / sự kiện | Message của interaction trước được consumer khác xử lý | Test broker/namespace riêng, correlation ID, dọn subscription/message phù hợp |
| Search index | Bản ghi đã xóa trong DB nhưng vẫn còn trong Elasticsearch | Dọn index test, chờ refresh có giới hạn, hoặc stub adapter tìm kiếm |
| Object storage / file | File từ lần chạy trước vẫn tồn tại | Prefix/bucket/path test riêng và xóa có mục tiêu |
| Remote service stub | WireMock lưu request journal hoặc scenario state cũ | Reset mappings, requests và scenario state trước interaction |
| Static/singleton state | Cờ in-memory hoặc counter của Spring bean bị giữ qua nhiều test | Tránh mutable global state; reset rõ ràng hoặc dùng context cô lập |

Một provider state “đúng” chỉ ở database vẫn có thể “sai” khi cache đọc lại phiên bản trước. Hãy xác định **toàn bộ các nguồn có thể ảnh hưởng response mà Pact đang so khớp**.

Không có yêu cầu phải dùng mọi công cụ thật trong từng provider verification. Có thể thay gateway bên ngoài bằng mock hoặc HTTP stub, miễn response đi qua logic provider phù hợp và phần bị thay thế được kiểm thử riêng ở tầng thích hợp.

## 4. Chọn chiến lược cô lập dữ liệu

### 4.1. Database hoặc schema riêng cho suite

Với Spring Boot, dùng một database test độc lập (thường khởi động bằng Testcontainers) giúp chạy migration, repository và JPA trên loại database gần production. Khi suite hoàn tất, container có thể được hủy để xóa toàn bộ trạng thái.

**Ưu điểm:** ít bị ảnh hưởng bởi môi trường chia sẻ; lỗi schema, constraint, SQL và transaction có cơ hội lộ ra.

**Hạn chế:** một container dùng chung cho cả suite vẫn có thể có tương tác nhiễm chéo. Container tách theo suite bảo vệ giữa các suite, nhưng **không thay thế cleanup sau từng interaction**.

### 4.2. Fixture theo định danh và dọn đúng phạm vi

Một khóa dữ liệu dành riêng cho Pact, chẳng hạn `ord-contract-42`, giúp xác định tài nguyên cần tạo và xóa. Với chạy song song, thêm run ID hoặc namespace vào khóa nếu giao diện và provider state cho phép; request và Pact phải thống nhất cùng giá trị hoặc có cơ chế tham số hóa hợp lý.

**Ưu điểm:** cleanup hẹp, không xóa dữ liệu của test khác.

**Hạn chế:** cần quản lý quan hệ khóa ngoại, các bản ghi phụ thuộc, cache key và các tác dụng phụ khác. Cố định cùng một ID khi nhiều suite chạy song song vào chung DB sẽ gây đụng độ dù mỗi suite tự xóa sau test.

### 4.3. Rollback transaction

Rollback rất phù hợp cho unit/repository test chạy cùng transaction test. Nhưng với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, JUnit test và HTTP request thường chạy trên **thread và transaction khác nhau**.

Ví dụ:

~~~text
JUnit test thread:
  BEGIN test transaction
  seed dữ liệu qua repository
  verify request qua localhost:randomPort
  ROLLBACK test transaction

HTTP server thread:
  nhận request
  BEGIN application transaction
  đọc/ghi dữ liệu
  COMMIT application transaction
  trả response
~~~

Rollback ở test thread **không tự đảo ngược commit của HTTP server thread**. Thậm chí dữ liệu seed chưa commit ở test thread có thể không nhìn thấy từ request HTTP. Vì vậy, nếu verification chạy qua HTTP thật, hãy seed dữ liệu với transaction được commit và cleanup bằng thao tác có hiệu lực, hoặc dùng database/container riêng rồi reset giữa các interaction.

Nếu dùng MockMvc trong cùng test context, cách transaction lan truyền có thể khác; vẫn phải kiểm tra thực tế phạm vi transaction thay vì giả định mọi request sẽ rollback.

### 4.4. Truncate/reset toàn bộ dữ liệu

Xóa sạch toàn bộ bảng có thể đơn giản trong **database dành riêng hoàn toàn cho một quá trình test không chạy song song**. Nhưng `deleteAll()` hoặc `TRUNCATE` là nguy hiểm khi chạy trên database chia sẻ: có thể xóa fixture của interaction khác, dữ liệu của suite khác, hoặc phá khóa ngoại.

Với hệ thống có nhiều quan hệ, cleanup nên tuân thủ thứ tự bảng con trước bảng cha hoặc reset toàn bộ database test chuyên biệt bằng migration/fixture manager được kiểm soát. Không chạy reset rộng khi không chắc database thuộc sở hữu riêng của test.

## 5. Viết provider state trong Pact JVM và Spring Boot

Giả sử Orders có:

~~~text
GET /api/v1/orders/{id}
    -> OrderController
    -> OrderService
        -> OrderRepository
        -> CarrierGateway (downstream, có thể mock)
    -> JSON response
~~~

Consumer Checkout tạo Pact với hai state rõ ràng:

~~~java
// Consumer Pact tương tác thành công (minh họa):
given("order ord-contract-42 exists")
    .uponReceiving("checkout reads an existing order")
    .path("/api/v1/orders/ord-contract-42")
    .method("GET")
    .willRespondWith()
    .status(200);

// Consumer Pact tương tác không tồn tại:
given("order ord-contract-42 does not exist")
    .uponReceiving("checkout reads a missing order")
    .path("/api/v1/orders/ord-contract-42")
    .method("GET")
    .willRespondWith()
    .status(404);
~~~

Hai state chỉ khác điều kiện ban đầu; provider vẫn chạy cùng endpoint.

### 5.1. Khung test provider

~~~java
@Provider("orders")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersPactVerificationTest {

    static final String ORDER_ID = "ord-contract-42";

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderAuditRepository audits;

    // Spring Framework 6.2+; dự án Spring Boot cũ có thể dùng @MockBean.
    @MockitoBean
    CarrierGateway carrierGateway;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("order ord-contract-42 exists")
    void existingOrder() {
        cleanupFixture();
        orders.save(new OrderEntity(
            ORDER_ID, 125000, "trk-contract-42"
        ));
        when(carrierGateway.statusFor("trk-contract-42"))
            .thenReturn("READY");
    }

    @State("order ord-contract-42 does not exist")
    void missingOrder() {
        cleanupFixture();
    }

    @AfterEach
    void cleanAfterInteraction() {
        try {
            cleanupFixture();
        } finally {
            Mockito.reset(carrierGateway);
        }
    }

    private void cleanupFixture() {
        // Xóa dữ liệu phụ thuộc trước bản ghi cha.
        audits.deleteByOrderId(ORDER_ID);
        orders.findById(ORDER_ID).ifPresent(orders::delete);
    }
}
~~~

Đây là **khung minh họa** để thấy trách nhiệm setup/cleanup: `OrderEntity`, `OrderRepository`, `OrderAuditRepository` và `CarrierGateway` là kiểu của ứng dụng; cần import, dependency Pact/JUnit/Mockito, cấu hình kết nối Pact Broker, test datasource và security nếu API yêu cầu. Hai interaction trong Pact phải có response matcher/body tương ứng; đoạn consumer trước chỉ minh họa provider state.

Các điểm then chốt:

- `@State` là nơi dựng **điều kiện** cho request, không gọi controller hay trả JSON thay ứng dụng.
- `cleanupFixture()` chạy trước khi seed và sau interaction. Xóa theo khóa test để các lần chạy cũ không ảnh hưởng kết quả mới.
- `@AfterEach` giúp cleanup khi một invocation hoàn tất, kể cả assertion của verification báo lỗi trong luồng JUnit thông thường. Nên có cơ chế tài nguyên tự dọn khi tiến trình bị hủy đột ngột.
- `finally` bảo đảm có nỗ lực reset mock ngay cả khi xóa dữ liệu thất bại. Lỗi cleanup phải hiển thị trong kết quả test hoặc log CI, không được nuốt bằng một catch rỗng.
- Chỉ mock `CarrierGateway` là ranh giới outbound; controller, service mapping, response status và serialization vẫn cần chạy thật.
- Nếu repository xóa có trigger hoặc event không đồng bộ, cleanup phải bao gồm cả hệ quả đó hoặc thay bằng test double để chúng không rò rỉ qua interaction khác.

**Lưu ý transaction:** phương thức `cleanupFixture()` phải có quyền ghi và commit theo cấu hình repository thật. Không giả định `@Transactional` trên test sẽ bao trùm thread HTTP khi dùng RANDOM_PORT.

### 5.2. State teardown của Pact

Một số phiên bản Pact JVM hỗ trợ callback teardown tương ứng với provider state. Có thể dùng khi một state có tài nguyên riêng cần trả về sau tương tác:

~~~java
@State(
    value = "order ord-contract-42 exists",
    action = StateChangeAction.TEARDOWN
)
void teardownExistingOrder() {
    cleanupFixture();
}
~~~

Phải kiểm tra phiên bản Pact JVM/JUnit đang dùng để chọn chính xác annotation/import và cách callback được gọi. Teardown theo state hữu ích để gom logic sát state tạo fixture; `@AfterEach` hoặc vòng đời database/container vẫn là lớp bảo vệ phù hợp trước tình huống setup/verification bị lỗi, không chạy tới callback bình thường.

**Không cần chồng nhiều cách dọn dẹp gây tác dụng phụ:** nếu vừa dùng state teardown vừa dùng `@AfterEach`, hàm cleanup nên **idempotent** — gọi hai lần không thất bại hoặc xóa nhầm dữ liệu.

### 5.3. Vì sao cleanup phải idempotent?

Giả sử test bị ngắt giữa bước tạo Order và bước tạo Audit. Cleanup chỉ được viết như sau thì dễ lỗi:

~~~java
void cleanupFixture() {
    audits.deleteRequiredAuditFor(ORDER_ID); // Có thể không tồn tại.
    orders.deleteRequiredOrder(ORDER_ID);     // Có thể chưa được tạo.
}
~~~

Cách phù hợp là dùng thao tác “xóa nếu tồn tại”, gắn đúng khóa test, và xử lý quan hệ phụ thuộc an toàn. Mục tiêu:

~~~text
cleanup(empty state)      -> PASS, vẫn rỗng
cleanup(seed state)       -> PASS, trở về rỗng
cleanup(already cleaned)  -> PASS, vẫn rỗng
cleanup(partially seeded) -> PASS, xóa phần còn tồn tại
~~~

Idempotency quan trọng khi state setup bị lỗi một nửa, khi JUnit và Pact cùng thực hiện teardown, hoặc khi CI retry test.

## 6. Xử lý song song: mỗi tương tác cần không gian riêng

Một test suite Pact có thể được chạy nhiều lần trên CI, ở nhiều branch hoặc nhiều phiên bản provider. Nếu hai worker dùng chung database với cùng key `ord-contract-42`:

~~~text
Worker A                         Worker B
--------                         --------
seed ord-contract-42
                                 delete ord-contract-42
GET ord-contract-42 -> 404
                                 seed ord-contract-42
cleanup: delete ord-contract-42
                                 GET ord-contract-42 -> 404
~~~

Cả hai worker có thể FAIL do **race condition**, dù Orders implementation đúng.

Một số cách xử lý:

1. **Isolation theo tiến trình/suite:** mỗi worker dùng database hoặc schema riêng, thường kèm port, cache namespace và broker topic/test server riêng.
2. **Isolation theo tương tác:** nếu nhiều invocation trong cùng suite chạy song song, dùng key khác nhau hoặc khóa bảo vệ tài nguyên chia sẻ. Khi path đã bị cố định trong Pact, lựa chọn an toàn là cô lập môi trường test hoặc không chạy đồng thời các state dùng chung key.
3. **Sequential verification có chủ đích:** chỉ dùng khi các tài nguyên shared không thể cô lập dễ dàng; ghi rõ giới hạn throughput, tránh coi chạy tuần tự là đủ để giải quyết dữ liệu tồn dư giữa các lần chạy.
4. **Namespace theo CI run:** bổ sung run ID cho Redis key, object storage prefix, queue subscription, search index; dọn namespace tương ứng sau suite.

**Không tự thay ID** trong Pact bằng run ID nếu matching rule hoặc URL consumer đã cố định một ID cụ thể; việc tham số hóa phải nhất quán giữa fixture và interaction. Trường hợp URL cố định là lý do thuyết phục để tách database/namespace theo runner.

## 7. Các phụ thuộc không phải database

### 7.1. Cache của provider

Ví dụ Orders có `@Cacheable` trên `findOrder`. State 200 tạo dữ liệu và request lần đầu đưa response vào cache. State 404 xóa order nhưng không xóa cache; Orders vẫn trả 200.

Giải pháp phụ thuộc mục tiêu test:

- Nếu Pact cần xác minh hành vi cache trong API, dùng cache test độc lập và evict key tương ứng trước/sau interaction.
- Nếu cache không nằm trong phạm vi hợp đồng, thay cache manager bằng implementation test hoặc cô lập namespace.
- Không tắt cache rồi tuyên bố đã kiểm tra logic invalidation production; cần cache integration test riêng.

~~~java
@AfterEach
void cleanupCache() {
    Cache cache = cacheManager.getCache("ordersById");
    if (cache != null) {
        cache.evict("ord-contract-42");
    }
}
~~~

Phương thức minh họa giả định cache name/key thực tế được biết rõ. Nếu hệ thống dùng key phức hợp hoặc nhiều tầng cache, phải evict đúng dữ liệu. Tránh gọi “clear all” trên cache dùng chung cho nhiều runner.

### 7.2. Mock của downstream service

Một mock như Mockito có thể giữ stubbing và lịch sử lời gọi của state trước:

~~~java
@State("carrier reports READY")
void carrierReady() {
    when(carrierGateway.statusFor("trk-contract-42"))
        .thenReturn("READY");
}
~~~

State kế tiếp yêu cầu Carrier timeout có thể bị ảnh hưởng nếu mock không được reset hoặc không ghi đè đầy đủ. Hãy reset theo vòng đời invocation hoặc dùng double riêng. Nếu cần kiểm chứng adapter HTTP thật, dùng WireMock/MockWebServer và reset **request journal, scenario state** và mappings tương ứng trước interaction.

Không chia sẻ một mock instance giữa những interaction chạy đồng thời rồi reset nó trong lúc invocation khác đang thực thi.

### 7.3. Message broker, event và job bất đồng bộ

Với thao tác POST tạo đơn, Orders có thể publish `OrderCreated`. Dù Pact chỉ kiểm tra HTTP 201, side effect này có thể ảnh hưởng lần chạy tiếp theo (worker xử lý message tạo bản ghi, gửi email, cập nhật cache).

Các phương án gồm: dùng test broker/queue riêng, mock publisher khi event không nằm trong Pact HTTP, dùng correlation ID, tắt consumer background không cần thiết trong profile test, hoặc dọn test topic và dữ liệu đã được xử lý.

Nếu consumer khác thực sự phụ thuộc vào message, cần **message Pact** hoặc bài test hợp đồng sự kiện tương ứng. HTTP Pact không tự chứng minh event đã đúng schema.

Đối với tác vụ bất đồng bộ, không dùng `Thread.sleep` cố định và hy vọng cleanup đã hoàn tất. Hãy đồng bộ bằng tín hiệu trạng thái có giới hạn thời gian, hoặc cô lập tài nguyên để công việc chưa xong không thể tác động đến interaction khác.

### 7.4. Đồng hồ, mã ngẫu nhiên và thứ tự

Nếu đơn hàng có trường `createdAt`, giá trị tạo bởi `Instant.now()` có thể khác giữa các lần chạy. Có thể inject `Clock.fixed(...)` vào service khi điều kiện nghiệp vụ cho phép, hoặc dùng Pact matching rule cho định dạng timestamp và để provider tính thực. Hãy giữ nguyên ý nghĩa nghiệp vụ, đừng cố định mọi giá trị chỉ để test dễ xanh.

Với danh sách đơn hàng, nếu thứ tự không phải cam kết, tránh kiểm tra đúng thứ tự ngẫu nhiên từ database; nếu thứ tự là cam kết API, phải có `ORDER BY` hoặc cơ chế tương đương trong implementation thật.

## 8. Dọn dẹp ngay cả khi kiểm thử thất bại

### 8.1. Các điểm có thể thất bại

~~~mermaid
flowchart TD
    A["Bắt đầu interaction"] --> B["Dọn fixture cũ"]
    B --> C["Seed provider state"]
    C --> D["Gửi HTTP tới provider"]
    D --> E["Pact so khớp response"]
    E --> F["Teardown state / afterEach"]
    B -. "Lỗi" .-> X["Ghi lỗi và dọn tài nguyên khả dụng"]
    C -. "Lỗi" .-> X
    D -. "Lỗi" .-> X
    E -. "Lỗi" .-> X
    F --> G{"Cleanup thành công?"}
    X --> G
    G -- "Có" --> H["Ghi kết quả verification"]
    G -- "Không" --> I["Báo lỗi cleanup; không tin kết quả chạy tiếp"]
~~~

Khi assertion thất bại, vẫn phải cố gắng cleanup. Khi provider state setup bị lỗi, fixture có thể đã được ghi một phần. Khi runner hoặc máy bị hủy bất ngờ, callback nội bộ có thể không chạy. Vì vậy thiết kế **nhiều lớp phòng vệ**:

- Cleanup idempotent ở cấp interaction.
- Tài nguyên test tách riêng và có vòng đời cấp suite, chẳng hạn Testcontainers.
- Namespace theo CI run với quy trình thu hồi tài nguyên còn sót sau crash.
- Cảnh báo khi cleanup thất bại, thay vì âm thầm bỏ qua exception.

Báo PASS của test chỉ đáng tin khi provider verification hoàn tất và điều kiện cô lập được bảo đảm. Nếu cleanup lỗi khiến tương tác sau có thể sai, cần báo lỗi rõ ràng và dừng hoặc làm mới môi trường test theo chính sách CI.

### 8.2. Không nuốt lỗi cleanup

Phản ví dụ:

~~~java
@AfterEach
void cleanup() {
    try {
        orders.deleteById(ORDER_ID);
    } catch (Exception ignored) {
        // Sai: lỗi xóa dữ liệu bị che.
    }
}
~~~

Nếu delete thất bại do khóa ngoại, kết nối database hoặc permission, interaction kế tiếp bị ô nhiễm mà log không giải thích được. Thay vào đó, ghi lỗi kèm định danh test và để framework báo lỗi; nếu cần xử lý nhiều tài nguyên, cố gắng dọn tất cả và tổng hợp các lỗi thành một báo cáo hữu ích.

### 8.3. Không xóa dữ liệu của người khác

Đặc biệt tránh:

~~~java
@BeforeEach
void resetSharedDatabase() {
    orderRepository.deleteAll();
}
~~~

Trên database test dùng chung, lệnh này có thể phá dữ liệu của worker khác. Dùng schema/container riêng hoặc xóa theo test ID. Không bao giờ áp dụng reset rộng vào môi trường staging/production chỉ vì muốn Pact verification ổn định.

## 9. Trách nhiệm giữa consumer và provider

Pact tách hai vai trò:

| Vai trò | Trách nhiệm với dữ liệu |
| --- | --- |
| Consumer test | Định nghĩa request/response và state cần thiết; chạy mock server để kiểm thử client |
| Pact artifact | Chứa mô tả tương tác, provider state name và các matcher; không phải bản sao database |
| Provider state handler | Tạo đúng fixture và cấu hình dependency để interaction chạy trên provider thật |
| Provider verification | Gửi request đến provider build được chọn, kiểm tra response và ghi kết quả |
| Test infrastructure | Cung cấp database/cache/broker/mock có thể cô lập và reset |
| CI/CD | Chạy verification với tài nguyên độc lập, công bố kết quả gắn phiên bản provider/Pact, chặn khi bằng chứng không đủ |

**Consumer không cần biết chi tiết Orders sử dụng bảng nào.** Consumer chỉ mô tả trạng thái “order exists” bằng ý nghĩa nghiệp vụ; provider quyết định setup bằng repository, test fixture hay gateway mock. Điều này giữ contract ổn định khi Orders thay đổi schema nội bộ.

Không dùng tên state như `insert row into orders table with pk=42` nếu đây chỉ là chi tiết nội bộ của provider. Tên nên mô tả điều kiện quan sát được mà tương tác cần, ví dụ `order ord-contract-42 exists`.

## 10. CI/CD và Pact Broker: đảm bảo kết quả có thể tái lập

Một pipeline phù hợp có thể vận hành theo luồng:

~~~mermaid
flowchart TD
    A["Checkout CI publish Pact + consumer version"] --> B["Pact Broker"]
    B --> C["Orders CI lấy Pact cho provider version"]
    C --> D["Khởi tạo test DB/cache/stub độc lập"]
    D --> E["Setup state → verify → cleanup cho từng interaction"]
    E --> F{"Tất cả interaction và cleanup đạt?"}
    F -- "Không" --> G["Fail build, giữ log có correlation ID"]
    F -- "Có" --> H["Publish verification result + provider version"]
    H --> I["Đánh giá can-i-deploy và môi trường đích"]
    G --> J["Thu hồi test resources"]
    I --> J
~~~

Nên ghi lại ở CI:

- **Phiên bản consumer Pact** và **phiên bản provider build** đang được xác minh.
- **Provider state name**, ID dữ liệu test, tên schema/container hoặc namespace để điều tra khi fail.
- Các lỗi setup, HTTP verification, assertion và cleanup **theo từng interaction**, không gộp thành một thông báo “Pact failed”.
- Các test adapter/repository riêng cho phần bị mock trong Pact verification.

Khi dùng Pact Broker, kết quả verification phải gắn đúng provider version, branch và Pact liên quan; điều kiện triển khai như `can-i-deploy` cần thông tin về các phiên bản đã triển khai trong môi trường đích. **Không kết luận build mới an toàn** từ một verification xanh của build cũ hoặc khi dữ liệu về phiên bản liên quan chưa đầy đủ.

Cô lập dữ liệu giúp giảm lỗi không ổn định, nhưng tự nó **không chứng minh tính tương thích**. Bằng chứng tương thích đến từ Pact verification trên implementation thật cùng các matcher tương ứng với nhu cầu consumer.

## 11. Các lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Chạy một mình PASS, chạy toàn suite FAIL | Interaction phụ thuộc dữ liệu còn sót | Chạy đảo thứ tự, reset fixture trước state và cleanup sau mỗi lần |
| State 404 lại trả 200 | Order/cache từ state 200 còn tồn tại | Kiểm tra cả database và cache; xóa đúng key |
| State 200 trả 404 dù đã seed | Dữ liệu test chưa commit và HTTP thread không nhìn thấy | Kiểm tra transaction boundary; commit fixture trước request |
| Chạy parallel thì lỗi ngẫu nhiên | Các runner dùng cùng key/database/mock | Database/schema/namespace riêng hoặc vô hiệu parallel phù hợp |
| Database trống nhưng test vẫn sai | Cache, search index, event hoặc stub scenario còn trạng thái | Lập danh sách mọi nguồn dữ liệu ảnh hưởng response |
| Cleanup thỉnh thoảng lỗi constraint | Xóa bảng cha trước bảng con hoặc background job đang ghi | Dọn quan hệ đúng thứ tự, cô lập job và kiểm soát async |
| Pact xanh dù production trả sai JSON | Mock cả OrderService/controller | Giữ route, mapper, serializer và phần logic response thật |
| Test quay vòng vì cần dữ liệu từ interaction trước | State không tự tạo fixture | Biến mỗi provider state thành bước setup độc lập |
| Test đỏ sau khi retry | Retry kế thừa dữ liệu cũ | Cleanup idempotent đầu/cuối và tài nguyên độc lập theo run |
| CI xanh nhưng không biết test đã chạy bản nào | Thiếu version metadata hoặc dùng artifact động | Pin Pact/provider version và lưu provenance |

## 12. Bài tập thực hành

Xây dựng một Orders API Spring Boot với `GET /api/v1/orders/{id}`, `OrderRepository`, `CarrierGateway` và hai Pact interaction: đơn tồn tại trả 200, đơn không tồn tại trả 404.

**Phần A — Tái hiện lỗi nhiễm chéo**

1. Tạo state A chèn `ord-contract-42` nhưng không cleanup; tạo state B kỳ vọng đơn không tồn tại.
2. Chạy riêng state A và B, rồi chạy toàn bộ suite theo hai thứ tự. Ghi nhận cách dữ liệu tồn dư khiến kết quả phụ thuộc thứ tự.
3. Kiểm tra thêm cache nếu endpoint có cache, để thấy xóa database thôi có thể chưa đủ.

**Phần B — Thiết kế cô lập**

4. Dùng database/schema Testcontainers dành riêng cho suite, seed dữ liệu có định danh cố định, và viết cleanup xóa phụ thuộc trước bản ghi cha.
5. Đảm bảo cả state A và B đều **tự thiết lập trạng thái**; thêm `@AfterEach` và, nếu phiên bản Pact cho phép, callback state teardown.
6. Thử làm fixture tạo lỗi giữa chừng và gọi cleanup hai lần để chứng minh cleanup idempotent.
7. Thêm CarrierGateway mock có response READY, kiểm tra reset giữa interaction; sau đó thử thay bằng HTTP stub để biết phạm vi nào được kiểm chứng thêm.

**Phần C — Chạy CI song song**

8. Chạy hai instance verification cùng lúc với chung DB và key để quan sát khả năng race; chuyển sang schema/container riêng và so sánh.
9. Ghi lại version Pact, provider build, provider state, nguồn fixture và kết quả cleanup cho từng interaction.
10. Thử tình huống provider HTTP request ghi dữ liệu; giải thích vì sao rollback của transaction ở thread test không đủ và chứng minh cleanup thực sự xóa thay đổi đã commit.

**Tiêu chí hoàn thành:** mọi interaction chạy độc lập và lặp lại được, test 404 không bị state 200 ảnh hưởng, cleanup vẫn được thực hiện khi assertion thất bại, tài nguyên chạy song song không xung đột, và Pact verifier thực sự kiểm tra API Orders thay vì một response do test dựng sẵn.

## Tổng kết

**Cô lập dữ liệu và dọn dẹp sau từng tương tác** là điều kiện để Pact provider verification tạo ra bằng chứng đáng tin. Provider state cần tạo dữ liệu kiểm thử đủ dùng, request phải đi qua implementation provider phù hợp, và teardown phải khôi phục những tài nguyên có thể ảnh hưởng các lần chạy sau. Trong Java/Spring, đặc biệt lưu ý ranh giới transaction khi gửi HTTP qua RANDOM_PORT, mock/cache/event tồn dư và race condition khi CI chạy song song. Kết hợp fixture có phạm vi, cleanup idempotent, database test độc lập và version metadata trong Pact Broker giúp phát hiện thay đổi phá vỡ tích hợp mà không bị lỗi môi trường che lấp.
