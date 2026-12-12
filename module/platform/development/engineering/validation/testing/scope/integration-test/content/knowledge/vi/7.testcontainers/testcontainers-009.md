# Container reuse, tốc độ khởi động và rủi ro trạng thái tồn dư

## 1. Bài toán: nhanh hơn nhưng kết quả có còn đáng tin?

Một bộ kiểm thử tích hợp có thể dùng **Testcontainers** khởi động PostgreSQL, Kafka, Redis hoặc một HTTP dependency bằng container thật. Nhờ đó test xác minh được SQL, transaction, message delivery, serialization và cấu hình kết nối thay vì chỉ kiểm tra mock. Tuy nhiên, nếu mỗi method tạo lại toàn bộ hệ thống, thời gian khởi động có thể lớn hơn nhiều lần thời gian thực thi assertion.

Để chạy nhanh, đội phát triển thường muốn **tái sử dụng container (container reuse)**. Điều này hợp lý, nhưng tạo ra một rủi ro: hàng dữ liệu, topic, consumer offset, file, cache, connection pool hoặc một tác vụ retry từ test trước vẫn còn tồn tại. Khi đó bộ test có thể xanh vì dựa vào dữ liệu có sẵn, đỏ tùy thứ tự chạy hoặc thất bại riêng trên CI.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Công cụ thực hành gồm **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI. Bài thuộc chương **Testcontainers** này giải quyết ba câu hỏi:

1. Container được khởi động và dừng ở **vòng đời nào**, và đó là kiểu reuse nào?
2. Thời gian thực sự mất ở bước nào, có thể giảm mà không làm thay đổi ý nghĩa của test không?
3. Khi dùng chung hạ tầng, làm thế nào chứng minh **mỗi test chỉ quan sát dữ liệu và hiệu ứng thuộc về mình**?

Sau bài học, bạn có thể thiết kế các cấp vòng đời container phù hợp, đọc và viết cấu hình JUnit/Spring tương ứng, đo thời gian cold/warm start, chọn cơ chế isolation cho database/Kafka/HTTP stub, và đưa ra quyết định dùng hoặc không dùng reusable containers trong môi trường phát triển và CI.

**Nguyên tắc xuyên suốt:** **tái sử dụng hạ tầng không đồng nghĩa tái sử dụng dữ liệu nghiệp vụ**. Reuse chỉ có giá trị khi mỗi ca kiểm thử vẫn độc lập, chạy lặp lại được và phát hiện lỗi thật.

## 2. Ví dụ xuyên suốt: từ HTTP đến PostgreSQL và Kafka

Giả sử ứng dụng Order xử lý luồng:

1. Client gửi `POST /orders`.
2. Order Service ghi đơn `PENDING` và một outbox event trong cùng transaction PostgreSQL.
3. Outbox publisher gửi `order.created` tới Kafka.
4. Consumer nhận sự kiện, gọi Inventory HTTP API để giữ hàng.
5. Kết quả được ghi vào database; đơn cuối cùng chuyển `CONFIRMED` hoặc `REJECTED`.

```mermaid
flowchart LR
    J["JUnit 5 + Spring TestContext"] --> APP["Order API / Service"]
    APP --> DB[("PostgreSQL Testcontainer")]
    APP --> PUB["Outbox publisher"]
    PUB --> K[("Kafka Testcontainer")]
    K --> CON["Reservation consumer"]
    CON --> INV["Inventory HTTP stub"]
    CON --> DB
```

Một suite có thể gồm:

- `OrderRepositoryIT`: kiểm tra JPA mapping và unique constraint trên PostgreSQL.
- `OrderTransactionIT`: kiểm tra order và outbox cùng commit hoặc rollback.
- `CreateOrderHttpIT`: gửi HTTP thật tới Spring Boot và đọc trạng thái đã commit.
- `OrderCreatedConsumerIT`: kiểm tra Kafka listener, retry và xử lý event trùng.
- `OrderReservationFlowIT`: kiểm tra hành trình API → database/outbox → Kafka → Inventory stub.

Không phải mọi class đều cần khởi động Kafka hay toàn bộ Spring application. Cũng không nên tái sử dụng database chỉ để tiết kiệm vài giây nếu test đó cần chứng minh migration có thể chạy trên một database hoàn toàn mới.

## 3. Năm cơ chế tăng tốc thường bị gọi nhầm là “reuse”

| Cơ chế | Thực sự được giữ lại là gì? | Phạm vi thường gặp | Rủi ro chính |
| --- | --- | --- | --- |
| **Docker image cache** | Các image layer đã tải | Nhiều container, nhiều lần chạy nếu Docker daemon còn cache | Image tag thay đổi, runner khác không có cache |
| **Container theo class** | Một container chạy cho nhiều method | Một JUnit test class | DB/topic/queue còn trạng thái giữa các method |
| **Container singleton theo JVM** | Một container chạy cho nhiều class | Một test JVM/worker process | Chia sẻ dữ liệu giữa class, Spring context giữ URL cũ nếu lifecycle sai |
| **Spring TestContext cache** | Spring ApplicationContext và các singleton bean | Nhiều lớp có cấu hình context tương đương | Bean/cache/proxy/connection pool còn state giữa test |
| **Reusable container qua nhiều lần chạy** | Container đang chạy từ test JVM trước | Máy phát triển khi bật reuse thử nghiệm | Trạng thái từ hôm trước, migration cũ, orphan data, khó bảo đảm CI sạch |

Các cơ chế này **không thay thế nhau**. Chẳng hạn, image cache chỉ giảm thời gian pull image; nó không giữ một database đang chạy. Ngược lại, Spring context cache có thể giúp giảm startup JVM/Spring dù mỗi class sử dụng container riêng, nhưng cũng có thể tạo lỗi nếu cached beans vẫn trỏ tới container đã bị dừng.

Một nguyên tắc ra quyết định đơn giản:

> Chỉ chia sẻ một tài nguyên khi biết rõ **vòng đời sở hữu**, **biên giới dữ liệu** và **điều kiện kết thúc** của tài nguyên đó.

## 4. Vòng đời container trong JUnit 5

Testcontainers có JUnit Jupiter extension. Kết hợp `@Testcontainers` với `@Container` sẽ để extension quản lý vòng đời container gắn với test.

### 4.1. Container cho từng method

```java
@Testcontainers
class PerMethodContainerIT {

    @Container
    PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void firstCase() {
        // Container thuộc vòng đời của riêng method này.
    }

    @Test
    void secondCase() {
        // Extension chuẩn bị một container cho method này.
    }
}
```

Với field **instance**, container thường được start/stop cho mỗi test method. Cách này có tính cô lập mạnh ở mức container, nhưng khởi động lặp tốn thời gian. Nó cũng có thể không phù hợp với `@SpringBootTest` nếu Spring context được cache qua nhiều method trong khi endpoint/container lại đổi từng method: beans được khởi tạo từ URL cũ có thể không tự cấu hình lại.

Nếu có yêu cầu dữ liệu sạch tuyệt đối theo method hoặc test sửa cả cấu hình hạ tầng, cách này đáng cân nhắc. Để kiểm thử Spring thông thường, trước hết nên thử container theo class.

### 4.2. Container dùng chung trong một class

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    @Test
    void givenNewOrder_whenSavingAndReloading_thenFieldsRemainIntact() {
        String key = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(key));
        entityManager.clear();

        Order actual = orders.findByExternalOrderId(key).orElseThrow();
        assertThat(actual.getStatus())
            .isEqualTo(OrderStatus.PENDING);
    }
}
```

Field **static** có `@Container` được JUnit extension khởi động một lần cho lớp rồi dừng khi lớp kết thúc. `@DataJpaTest` mặc định chạy test trong transaction được rollback sau mỗi method, giúp cách này hiệu quả cho test repository. Mã trên minh họa domain, import/fixture/migration của dự án cần được cung cấp tương ứng.

**Ranh giới phải hiểu đúng:** `saveAndFlush()` thực thi SQL và giúp kiểm tra mapping/constraint nhưng chưa tự chứng minh transaction đã được commit. `@DataJpaTest` rollback dữ liệu trong test transaction; không được suy ra mọi test chạy chung container đều tự cô lập, nhất là khi có HTTP server thread hoặc Kafka listener commit ở transaction khác.

### 4.3. Container singleton cho nhiều class trong một JVM

Với suite có nhiều class dùng cùng PostgreSQL, có thể chủ động khởi chạy container singleton ở một lớp hạ tầng:

```java
public abstract class SharedPostgresITSupport {

    protected static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}

@SpringBootTest
class OrderTransactionIT extends SharedPostgresITSupport {
    // Dùng chung PostgreSQL trong cùng test JVM.
}
```

Đây là **singleton container pattern theo JVM**. Container được `start()` trong static initializer, không được đánh dấu `@Container` để JUnit extension không dừng nó sau class đầu tiên. `@DynamicPropertySource` có thể được kế thừa bởi subclass trong Spring TestContext. Container chuẩn sẽ được cleanup theo vòng đời Testcontainers/JVM khi test process kết thúc theo cơ chế thông thường.

Ưu điểm: tránh lặp PostgreSQL startup cho các class cùng JVM. Đổi lại, mọi class phải tự cô lập dữ liệu. Nếu build chia test thành **nhiều JVM fork**, mỗi fork có static singleton riêng và có thể tạo container riêng. Mẫu này **không phải reusable containers qua những lần chạy độc lập**.

Không nên tạo singleton toàn cục cho nhiều dependency rồi buộc mọi test dùng chúng. Khi có bài chỉ cần JPA và bài cần Kafka, có thể tách fixture `PostgresIntegrationSupport` và `KafkaIntegrationSupport`, hoặc những suite chuyên biệt theo nhu cầu.

### 4.4. Reuse xuyên nhiều JVM/lần chạy

Testcontainers có cơ chế **reusable containers** dành cho môi trường phát triển và được mô tả là tính năng thử nghiệm ở nhiều phiên bản. Khi bật, container đủ điều kiện có thể được giữ đang chạy sau khi một test JVM kết thúc và tái sử dụng ở lần chạy sau. Đây là loại reuse tạo rủi ro trạng thái tồn dư lớn nhất.

Nó khác với `static @Container` và static singleton. Dùng loại nào phải được ghi rõ trong tài liệu suite; từ “reuse” đơn lẻ dễ gây hiểu nhầm.

## 5. Cấu hình reusable containers: chỉ dùng có chủ đích

Để thử reuse xuyên các lần chạy trên máy phát triển, cơ chế Java Testcontainers hỗ trợ gồm:

**Bước 1 — bật opt-in trong cấu hình Testcontainers của người phát triển** (ví dụ `~/.testcontainers.properties`):

```properties
testcontainers.reuse.enable=true
```

**Bước 2 — opt-in trên chính container:**

```java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withReuse(true);

postgres.start();
// Dùng endpoint postgres.getJdbcUrl()/getUsername()/getPassword().
// Không gọi stop() khi muốn giữ container để chạy lại.
```

Với kiểu reuse này, **không dùng JUnit `@Container` lifecycle để tự động stop container**: extension quản lý stop sau test class, mâu thuẫn mục tiêu giữ container. Cấu hình reuse còn có những điều kiện/giới hạn phụ thuộc phiên bản Testcontainers và module container; cần xác nhận cơ chế thực sự hoạt động thay vì chỉ thấy `withReuse(true)` trong mã.

**Không xem đây là lựa chọn mặc định cho CI.** Reusable containers không phù hợp với CI cần dữ liệu sạch, có vòng đời job rõ ràng và khả năng tái hiện từ runner mới; trên nhiều phiên bản, chức năng này không được bảo đảm hỗ trợ cho CI. Container được giữ qua phiên chạy có thể không bị cơ chế dọn tài nguyên thông thường dừng lại, khiến máy phát triển tồn nhiều tiến trình, port và dữ liệu.

Một chính sách hợp lý:

- **Mặc định:** mọi CI job dùng container có vòng đời rõ, được dọn sau job; không bật reuse xuyên lần chạy.
- **Cho phép opt-in cục bộ:** developer hiểu rõ container đang được giữ và chủ động reset dữ liệu hoặc xóa container khi schema/binary thay đổi.
- **Không buộc thành viên khác dùng reuse:** code test phải chạy đúng trên máy hoặc runner sạch.

**Lưu ý bảo mật/vận hành:** nếu reuse giữ database có dữ liệu thật/nhạy cảm hoặc credentials lâu dài, rủi ro lớn hơn thời gian tiết kiệm được. Chỉ dùng dữ liệu test giả lập, giới hạn truy cập và quản lý việc dừng/xóa container theo chính sách của máy.

## 6. Thời gian startup đến từ đâu?

Một cách chia nhỏ thời gian chạy:

```text
Tổng thời gian suite ≈
  chuẩn bị runtime / tải image
  + tạo và khởi động container
  + chờ service ready
  + chạy migration, seed dữ liệu
  + khởi tạo Spring context
  + thực thi test / polling kết quả
  + cleanup và teardown
```

Đây là mô hình đo lường, không phải công thức cộng cố định trong mọi CI. Một số bước chạy song song hoặc được chia sẻ giữa các test; thời gian thực tế cần đo từ log của pipeline.

| Thành phần thời gian | Lần chạy cold | Lần chạy warm | Hướng tối ưu |
| --- | --- | --- | --- |
| Pull image | Có thể lớn nếu runner chưa có image | Thường nhỏ hơn nếu cache còn | Pin version, cache image/layer phù hợp |
| Container start | Khởi động PostgreSQL/Kafka/process | Có thể bỏ qua với singleton đang chạy | Dùng class/JVM-scoped lifecycle khi hợp lý |
| Readiness | Đợi cổng/health đáp ứng | Vẫn cần xác nhận với container mới | Wait strategy theo điều kiện, tránh sleep cố định |
| Schema migration | Tạo schema, chạy Flyway/Liquibase | Có thể ít việc nếu DB đã migrate | Tách test migration sạch khỏi test chức năng |
| Spring context | Bean wiring, datasource, listener, server | Có thể được cache trong một JVM | Giữ config/context nhất quán |
| Test body | Fixture, API, Kafka, assertions | Thường không đổi nếu đúng | Giảm polling vô ích; tách phạm vi test |
| Cleanup | Rollback, delete dữ liệu, stop container | Có thể tốn thời gian | Cleanup theo scope, tránh quét toàn DB |

### 6.1. Cách đo có thể so sánh

Trước khi chọn reuse, ghi lại tối thiểu:

1. Thời gian lần chạy **cold** trên runner/image cache trống hoặc vừa tạo.
2. Thời gian lần chạy **warm** trên cùng môi trường khi image đã có.
3. Số lần startup container **theo loại và theo class**.
4. Thời gian migration/Spring context initialization so với thời gian thực thi test.
5. Kết quả pass/fail khi chạy lại và khi đổi thứ tự test.

Không cần đặt một “ngưỡng tốt” chung như “suite phải dưới 2 phút”: app, CI runner và số dependency khác nhau. Nên có baseline của chính suite để xác định điểm nghẽn thực tế. Nếu phần lớn thời gian nằm ở Spring context, bật reusable container qua nhiều lần chạy có thể không mang lại lợi ích tương xứng với rủi ro.

### 6.2. Cẩn thận khi benchmark

- Không đo lần chạy đầu có pull image rồi so với lần warm như thể chỉ thay đổi reuse.
- Cùng cấu hình CI, CPU/RAM, số worker và version image khi so sánh.
- Chạy lại một vài lần để nhận ra nhiễu do tải hệ thống.
- Quan sát **tỷ lệ flaky** cùng thời gian; suite nhanh hơn nhưng nhiều lần phải rerun có thể tốn tổng thời gian hơn.
- Phân biệt tốc độ **một test** và throughput khi chạy **nhiều test song song**.

## 7. Các kỹ thuật giảm startup an toàn trước khi bật reuse xuyên lần chạy

Một thứ tự tối ưu thường ít rủi ro:

| Thứ tự xem xét | Kỹ thuật | Lợi ích | Đổi lại |
| --- | --- | --- | --- |
| 1 | Chỉ khởi động dependency cần thiết cho từng nhóm test | Giảm tài nguyên và thời gian rõ rệt | Cần chia suite theo ranh giới |
| 2 | Chuyển container phù hợp từ per-method sang per-class | Tránh startup lặp trong class | Cần rollback/cleanup giữa method |
| 3 | Dùng static singleton trong một test JVM khi có nhiều class cùng hạ tầng | Giảm startup xuyên class | Isolation theo class chặt chẽ hơn |
| 4 | Tận dụng Spring TestContext cache có cấu hình ổn định | Giảm khởi tạo bean/server | Nguy cơ rò singleton state |
| 5 | Cache/pin Docker image và readiness đúng mục đích | Giảm pull và đợi vô ích | Cache phụ thuộc runner |
| 6 | Tối ưu fixture/migration thật sự đang tốn thời gian | Giảm phần test setup | Không được bỏ migration quan trọng |
| 7 | Reusable containers xuyên lần chạy trên máy dev | Có thể tiết kiệm start nhiều lần | Trạng thái khó tái hiện; tránh CI |

Ví dụ, `OrderRepositoryIT` chỉ cần PostgreSQL và JPA context. Không nên khởi động Kafka, Inventory và cả web server vì một abstract base class “dùng chung tất cả” đã tải mọi thứ.

### 7.1. Không tối ưu bằng cách bỏ kiểm tra quan trọng

Không thay PostgreSQL bằng H2 chỉ để nhanh hơn nếu mục tiêu kiểm tra SQL dialect, JSONB, constraint, migration hay transaction thực của PostgreSQL. Không loại Kafka broker thật khỏi test kiểm chứng serialization/topic/consumer group chỉ vì mock nhanh hơn. Có thể **tách nhóm unit test nhanh** và **integration test thực**, nhưng không làm mờ ranh giới bằng tên gọi.

Không bỏ Flyway/Liquibase migration ở mọi test rồi nghĩ schema tự tạo là đủ; ít nhất một nhóm integration test phải kiểm chứng schema thực. Cũng không dùng `Thread.sleep(5000)` thay cho readiness: trên CI chậm, 5 giây có thể chưa đủ; trên máy nhanh, đó là 5 giây lãng phí.

## 8. Trạng thái tồn dư: điều gì thực sự còn lại khi container sống lâu?

Nếu một PostgreSQL container chạy lâu hơn một test, dữ liệu và những cấu hình bên trong nó sẽ tồn tại cho tới khi được dọn hoặc container/volume liên quan bị xóa. Với Kafka, topic/offset/message có thể sống rất lâu và tác động test sau; với Spring, connection pool và task bất đồng bộ còn giữ trạng thái ngoài container.

| Nhóm trạng thái | Ví dụ tồn dư | Dấu hiệu gây lỗi |
| --- | --- | --- |
| PostgreSQL rows | `orders`, `outbox_events`, `idempotency_keys` | Duplicate key, số đếm khác, test đọc nhầm order |
| PostgreSQL schema | Migration version, index, trigger, extension | Test chỉ xanh vì schema đã có từ hôm trước |
| Database session | Lock, open transaction, temp table theo session | Test sau bị timeout/lock, lỗi khó tái hiện |
| Kafka topics/messages | Event chưa consume, DLQ, retry topic | Consumer mới xử lý message cũ |
| Kafka consumer groups | Offset đã commit, membership | Không nhận event như mong đợi, đọc từ offset sai |
| HTTP stub | Stubs, request journal, scenario state | Test 503→200 bắt đầu từ trạng thái “đã phục hồi” |
| Redis/cache | Key, TTL, distributed lock | Service bỏ qua code path vì cache hit |
| Files/volumes | Uploaded file, batch output, checkpoint | Test thành công nhờ file còn lại |
| Time/job state | Scheduled retry, next_retry_at, clock-dependent rows | Cleanup xong lại có worker tạo dữ liệu |
| Spring beans | In-memory map, circuit breaker, static cache, pool | Test phụ thuộc thứ tự dù DB sạch |

**Ranh giới quan trọng:** “database đã dọn” không chứng minh Kafka, HTTP stub và ứng dụng đã sạch. Isolation phải xét **toàn bộ các thành phần có trạng thái** tham gia scenario.

### 8.1. Một ví dụ flaky thường gặp

```text
Test A:
  tạo order có externalOrderId = "ORDER-001"
  gửi event lên Kafka
  chờ HTTP 202 rồi kết thúc

Test B:
  tìm order "ORDER-001"
  mong chỉ có một record

Chạy riêng B trên DB sạch: FAIL
Chạy sau A trên DB cũ: PASS
Chạy parallel: kết quả phụ thuộc timing
```

Test B đang vô tình dùng fixture của Test A; test A lại kết thúc trước khi chắc chắn consumer xử lý event xong. Reuse chỉ khiến vấn đề dễ xuất hiện hơn; nguyên nhân gốc là **test không sở hữu dữ liệu và không chờ kết quả theo hợp đồng**.

## 9. Cô lập PostgreSQL khi dùng chung container

Không có một cleanup strategy phù hợp cho mọi loại test. Hãy chọn theo **transaction boundary** và **mức chạy song song**:

| Loại test | Isolation phù hợp | Điều cần tránh |
| --- | --- | --- |
| `@DataJpaTest` repository | Rollback test transaction mặc định | Tưởng flush đồng nghĩa commit |
| Service transaction test | Giao dịch do service quản lý; dọn theo key/schema hoặc DB riêng | Transaction của test bao ngoài che mất rollback/commit |
| `@SpringBootTest(RANDOM_PORT)` HTTP | ID duy nhất; database/schema riêng hoặc cleanup rõ ràng | Trông chờ `@Transactional` trên test rollback HTTP request |
| Consumer Kafka → DB | ID riêng; cleanup khi consumer/scheduler đã yên | Xóa row trong khi consumer còn đang xử lý |
| Migration test | Database/schema tạo từ trạng thái biết trước | Dùng DB đã migrate, khiến test nâng cấp “giả” xanh |
| Parallel test suites | Database/schema/container theo job hoặc suite | `TRUNCATE` chung khi lớp khác đang chạy |

### 9.1. Rollback cho test cùng transaction

`@DataJpaTest` chạy trong transaction của test và mặc định rollback cuối method; cách này giúp tái sử dụng PostgreSQL giữa nhiều repository test. Nhưng `@Transactional` gắn lên JUnit method không tự bao lấy transaction của HTTP request xử lý trong server thread hoặc Kafka consumer chạy thread khác.

```java
@Test
void givenSavedOrder_whenReloaded_thenStatusIsPending() {
    String key = "it-" + UUID.randomUUID();

    orders.saveAndFlush(OrderFixtures.pendingOrder(key));
    entityManager.clear();

    assertThat(orders.findByExternalOrderId(key))
        .get()
        .extracting(Order::getStatus)
        .isEqualTo(OrderStatus.PENDING);
}
```

Ví dụ trên phù hợp khi chạy trong `@DataJpaTest` hoặc một test transaction được rollback. Việc `clear()` tránh kiểm tra nhầm entity trong first-level cache; nó không thay thế commit. Test qua HTTP cần kiểm tra bằng kết nối độc lập **sau khi request transaction đã commit**.

### 9.2. ID riêng và cleanup theo scope

```java
String externalId = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + externalId;
```

Với application thật, cần xác định **thứ tự dọn** và các khóa liên quan. Ví dụ có thể dọn retry logs/outbox theo `orderId`, rồi xóa order của test đó, nhưng chỉ khi publisher/consumer không còn đang xử lý. Hãy kiểm tra FK/cascade thật; không tự dùng `TRUNCATE ... CASCADE` trên một database chia sẻ song song.

Nếu nhiều suite hoặc thread cùng sử dụng một database, **một khóa dữ liệu riêng chỉ giúp phân vùng truy vấn**. Nó không bảo vệ khỏi một test chạy `DELETE FROM orders` không có điều kiện, `TRUNCATE` toàn bảng, mutation schema, hoặc tác vụ nền đọc tất cả pending rows. Trường hợp này cần schema/database/container riêng hoặc tắt parallelism cho tập test liên quan.

### 9.3. Database/schema riêng trong cùng PostgreSQL container

Một cách dung hòa giữa thời gian startup và isolation là dùng **một PostgreSQL process** nhưng tạo **database hoặc schema riêng** cho từng suite. Tùy ứng dụng:

- Database riêng có namespace và migration history độc lập, phù hợp khi application cấu hình connection string theo suite.
- Schema riêng cần thiết lập `search_path`/default schema nhất quán cho ORM, migration và mọi connection.
- Các thành phần chia sẻ ngoài database (Kafka, Redis, HTTP stub) vẫn phải được cô lập riêng.

Không dùng schema riêng để tuyên bố isolation tuyệt đối nếu app có shared database roles, global extensions, bảng ngoài schema hoặc background worker quét nhiều namespace. Cần kiểm tra thực tế những resource được dùng.

## 10. Cô lập Kafka và messaging khi broker được chia sẻ

Kafka là ví dụ điển hình mà reuse broker và test data reuse rất dễ bị nhầm:

- **Topic** chứa event có thể chưa bị xóa khi test method kết thúc.
- **Consumer group** giữ offset; dùng lại `group.id` có thể khiến test mới bỏ qua event.
- Nếu consumer mới dùng `auto.offset.reset=latest`, nó có thể không thấy event đã gửi trước khi assignment sẵn sàng.
- Nếu dùng `earliest`, nó có thể xử lý lại event cũ từ test trước.
- Retry topics và dead-letter topics cũng mang state, không chỉ topic chính.

### 10.1. Thiết kế key và namespace

Một số hướng:

| Cấp test | Cách cô lập | Giới hạn |
| --- | --- | --- |
| Producer test | Topic test riêng hoặc message key/event ID riêng; consumer chuyên dụng | Cần quan sát subscription/assignment và offset |
| Consumer test | Consumer group riêng, event ID riêng, DB riêng/cleanup | Group mới có thể đọc message cũ nếu topic dùng chung |
| Parallel full-flow | Topic/consumer group/database riêng theo suite nếu cấu hình cho phép | Startup/admin overhead và cleanup topic |
| Replay/idempotency test | Chủ động gửi duplicate event ID, kiểm tra business effect | Không được dựa vào “broker không bao giờ redeliver” |

Ví dụ tên topic hoặc group chứa suite/run key:

```java
String suiteId = UUID.randomUUID().toString().replace("-", "");
String topic = "orders-it-" + suiteId;
String groupId = "reservation-it-" + suiteId;
```

Code này **chỉ sinh tên**. Ứng dụng cần thật sự dùng topic và group được inject cho test; producer/consumer phải cấu hình theo chúng, tạo topic trước khi publish và đợi consumer được assign. Kafka có giới hạn về topic/partition và overhead; đừng tạo một topic mới cho từng method nếu suite rất lớn mà không có chiến lược dọn.

Khi dùng chung topic, cần bảo đảm consumer test chỉ xử lý message liên quan, không phải một listener production tự động tiếp nhận mọi event. Với những listener có side effect, một số case nên chạy trong broker/container riêng để đơn giản hóa isolation.

### 10.2. Đừng chỉ assert “message được gửi”

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadCommittedOrderStatus(orderId))
            .isEqualTo(OrderStatus.CONFIRMED)
    );
```

Đây là kiểm tra **kết quả nghiệp vụ cuối cùng** của consumer (helper minh họa). Đừng dùng `Thread.sleep(2000)` rồi hy vọng Kafka xử lý đủ nhanh. Khi test fail, lưu `eventId`, topic, group, offset nếu biết, status DB và thông tin retry để hiểu message đang bị kẹt hay dữ liệu bị sai.

## 11. HTTP stubs, Redis, filesystem và scheduler cũng cần reset

Ngay cả khi database/container được dùng chung hợp lý, một số test vẫn flaky vì trạng thái ngoài DB:

| Dependency | Dữ liệu còn lại | Cách xử lý |
| --- | --- | --- |
| WireMock/MockWebServer | Request journal, stub mapping, scenario state | Reset trước/sau test, hoặc server riêng cho nhóm test |
| Redis | Session, cache key, lock, rate-limit counters | Key prefix theo test, database instance riêng hoặc cleanup có điều kiện |
| Object storage (ví dụ S3 emulator) | Bucket, object, version, metadata | Prefix/bucket riêng, cleanup sau khi async jobs hoàn tất |
| Filesystem/volume | Uploaded file, temp report, checkpoint | Temporary directory hoặc mount riêng theo suite |
| In-memory cache | Static map, Spring singleton cache, local Caffeine | Clear có chủ đích hoặc context riêng |
| Retry scheduler | Job pending, timer, next_retry_at | Tạm dừng/đợi idle, xử lý hoặc dọn job theo key |
| HTTP connection pool | Socket/endpoint state, breaker state | Cùng lifecycle với context và dependency; không dùng URL đã chết |

**Bẫy đặc biệt với WireMock scenario:** một test cấu hình `503` trong hai lần gọi đầu rồi `200` ở lần thứ ba; test sau dùng cùng WireMock server có thể bắt đầu ngay từ state `recovered`. Test đó sẽ xanh nhưng không hề chứng minh được retry. Nếu reuse HTTP stub, phải reset scenario state **và** request journal theo bài test, có kiểm soát parallelism.

**Bẫy với tác vụ nền:** nếu một retry worker còn hoạt động khi teardown bắt đầu, nó có thể cập nhật dữ liệu sau cleanup hoặc gọi một stub đã dừng. Đợi điều kiện workflow hoàn tất, chặn/dừng scheduler theo cơ chế của test hoặc dùng môi trường disposable; không chỉ `DELETE` hàng DB và kết thúc method.

## 12. Spring TestContext cache và vòng đời container: một lỗi khó nhận ra

Spring TestContext có thể cache `ApplicationContext` giữa những test class có cấu hình tương đương. Điều đó tốt cho hiệu năng, nhưng Spring beans (ví dụ `DataSource` hoặc HTTP client) có thể đã được khởi tạo với **địa chỉ container của class đầu tiên**.

```mermaid
sequenceDiagram
    participant A as TestClass A
    participant CTX as Cached Spring Context
    participant DB1 as PostgreSQL A
    participant B as TestClass B
    participant DB2 as PostgreSQL B
    A->>DB1: start (mapped port P1)
    A->>CTX: tạo DataSource với P1
    A->>DB1: JUnit extension stop sau class
    B->>DB2: start (mapped port P2)
    B->>CTX: dùng lại context/DataSource P1
    CTX--xDB1: Connection refused
```

Vấn đề này có thể xảy ra khi `@Container static` thuộc từng class và chúng chia sẻ một cached Spring context sau khi container của class trước bị dừng. Các dynamic properties không nhất thiết làm Spring tự tạo lại bean trong một context đã cache.

**Hai phương án nhất quán:**

1. **Một container singleton sống ít nhất bằng cached context** mà nhiều class dùng; dữ liệu/bean state được cô lập theo test.
2. **Container riêng theo class và context riêng tương ứng**, nếu không thể chia sẻ hạ tầng an toàn. Dùng cấu hình context phân biệt hoặc `@DirtiesContext` khi thật sự cần, đồng thời chấp nhận startup cost.

Đừng tự khắc phục bằng cách tăng connection timeout. Connection pool trỏ tới một container đã stop không thể tự chữa bằng thời gian chờ.

### 12.1. Reuse container không kéo theo Spring context reuse

Ngay cả khi PostgreSQL còn sống từ lần chạy cũ, Spring Boot vẫn cần load context mới trong JVM mới. Ngược lại, Spring context được cache trong một JVM không có nghĩa database đã sạch. Đây là hai cơ chế độc lập cần đo và thiết kế riêng.

### 12.2. Kiểm soát cấu hình singleton

Với `@ServiceConnection` (các phiên bản Spring Boot/Testcontainers có hỗ trợ) hoặc `@DynamicPropertySource`, luôn xác định endpoint/credential từ instance container đang chạy. Không hardcode mapped port hoặc lưu URL từ lần chạy trước vào file cấu hình tĩnh. Nếu singleton chung được đổi image, database name hoặc biến môi trường, Spring context phải được tạo tương ứng với cấu hình mới.

## 13. Tối ưu và cô lập khi chạy test song song

Tăng parallelism có thể làm suite nhanh, nhưng dùng chung container chỉ an toàn khi **các ca không tranh cùng trạng thái**:

| Tài nguyên dùng chung | Có thể chạy song song khi | Nên tách/serialize khi |
| --- | --- | --- |
| PostgreSQL process | Mỗi test có key/schema/database riêng, không có truncate chung | Test đổi schema, truncate bảng, dùng global sequence assumption |
| Kafka broker | Topic/group hoặc phạm vi event được cô lập đúng | Consumer toàn topic dùng chung có side effect |
| WireMock server | Stubs/requests scoped rõ và không reset global trong lúc test khác chạy | Test dùng scenario state/global reset |
| Spring context | Singleton beans thread-safe, config ổn định | Test đổi static state, circuit breaker, proxy/SSL global |
| Retry worker | Job định danh theo test và cleanup đúng thời điểm | Worker quét mọi pending rows hoặc shared queue |

Không dùng `@Execution(CONCURRENT)` hoặc cờ parallel CI chỉ vì container chịu được nhiều kết nối. Cần kiểm tra dữ liệu/side effect trước. Một case `givenDuplicateOrderId...` chủ động va unique key phải dùng ID riêng của chính ca đó; không nên dựa vào hai test khác tình cờ ghi cùng `ORDER-1`.

Nếu suite chưa chứng minh được isolation, giảm parallelism cho nhóm dùng chung broker/database có thể đáng tin cậy hơn. Sự khác biệt giữa “container chịu tải” và “test độc lập” cần được thể hiện trong review.

## 14. Thiết kế CI: tối ưu trong ranh giới runner sạch

Một pipeline có thể chia theo chi phí và mục tiêu:

```mermaid
flowchart TD
    A["Unit tests + static checks"] --> B["Repository/service IT với PostgreSQL"]
    B --> C["API + DB / messaging IT"]
    C --> D["Full-flow IT (DB + Kafka + HTTP stub)"]
    D --> E["Test reports + artifacts + quality gate"]
```

Các nhóm độc lập có thể chạy song song nếu được cô lập; sơ đồ thể hiện lớp kiểm chứng tăng dần, không ép mọi job phải chạy tuần tự.

**Chính sách CI khuyến nghị:**

- Dùng container thường, có vòng đời do test job/Testcontainers quản lý; không phụ thuộc container còn chạy từ job trước.
- Cho phép cache Docker images khi runner hỗ trợ, nhưng kết quả phải đúng cả khi cache trống.
- Pin image version và đồng bộ version thư viện; tránh tag thay đổi ngoài ý muốn.
- Dùng `getHost()`, `getMappedPort()`, `getJdbcUrl()`, `getBootstrapServers()` thay vì cổng host cố định.
- Đợi readiness có nghĩa (service, migration, topic/consumer) và đặt timeout có giới hạn.
- Dùng PostgreSQL/Kafka thật cho những ranh giới cần chứng minh, kết hợp HTTP stub cho bên ngoài khi phù hợp.
- Không tắt cơ chế cleanup mặc định của Testcontainers chỉ để tăng tốc; resource tồn dư làm runner bẩn và tăng rủi ro.
- Lưu report, container logs, thông tin context/connection và correlation ID khi test fail.

### 14.1. Cold runner là một phần của độ tin cậy

Chạy test trên runner sạch phát hiện những phụ thuộc vô hình: schema từ lần chạy trước, topic còn tồn tại, container local bị quên, certificate hoặc environment variable chỉ có trên laptop. Nếu một bộ test chỉ xanh khi reusable PostgreSQL của developer đang chạy, bộ test đó chưa có thiết lập môi trường tái hiện được.

### 14.2. Không lấy “rerun xanh” làm bằng chứng ổn định

Nếu CI fail lần đầu rồi rerun xanh, cần kiểm tra:

- Container readiness có bị nhầm với port open không?
- Context cache có dùng port của container cũ không?
- Có event/consumer offset hoặc retry task từ test trước không?
- Có xóa dữ liệu đang được test khác dùng không?
- Network, DNS, registry pull hay resource limit có gây lỗi thật không?

Retry toàn suite có thể phục vụ theo dõi sự cố tạm thời, nhưng không thay thế việc sửa nguyên nhân flaky. Đo cả **first-run pass rate** và tổng thời gian khi tính rerun.

## 15. Bảng quyết định: khi nào nên reuse?

| Bối cảnh | Phương án phù hợp | Lý do |
| --- | --- | --- |
| Một lớp repository với nhiều test rollback | `static @Container` PostgreSQL | Chạy một lần/class, rollback theo method |
| Nhiều class trong một JVM, cùng schema/config | Singleton PostgreSQL + isolation theo class | Tiết kiệm startup mà giữ lifecycle nhất quán với cached context |
| Test migration từ database trống | Database/schema mới, có thể container mới | Tránh pass nhờ schema đã migrate trước |
| Test thay đổi global Redis/cache/Kafka topic | Instance/namespace riêng hoặc cleanup chặt | Reuse dễ làm rò state |
| Test HTTP timeout/retry với stub stateful | Stub riêng hoặc reset có cô lập, không parallel bừa | Scenario/request journal ảnh hưởng test khác |
| CI ephemeral, ưu tiên reproducibility | Container thường; image cache nếu có | Trạng thái sạch, teardown rõ |
| Developer chạy một bộ test lặp nhiều lần | Reusable container cục bộ có opt-in và reset rõ | Tốc độ có ích, người dùng tự chịu quản lý state |
| Suite full-flow cần nhiều dependency | Shared fixture theo suite với ID/topic/database cô lập | Tránh khởi động không cần thiết nhưng vẫn test luồng thật |

Nếu **lợi ích tốc độ nhỏ hơn chi phí điều tra flaky hoặc dọn môi trường**, không nên tăng mức reuse. Có thể chấp nhận một vài giây startup để bảo đảm thay đổi nghiệp vụ được kiểm chứng trên trạng thái sạch.

## 16. Quy trình chẩn đoán test flaky liên quan reuse

Khi test chỉ fail lúc chạy chung hoặc chạy sau một lần reuse, xử lý theo thứ tự:

1. **Xác định loại reuse đang bật:** image cache, static `@Container`, singleton theo JVM, Spring context cache hay `withReuse(true)` xuyên lần chạy.
2. **So sánh trạng thái đầu test:** DB rows/schema, Kafka topics/groups/offset, WireMock scenarios, Redis keys, pending jobs.
3. **Đối chiếu vòng đời endpoint:** container nào start/stop; context/DataSource nào giữ URL và mapped port nào.
4. **Chạy test ở môi trường sạch:** đánh giá khác biệt với lần chạy trên container được giữ lại.
5. **Chạy đổi thứ tự** các test có shared state và thử concurrent khi policy cho phép.
6. **Sửa isolation hoặc lifecycle**, rồi đo lại thời gian và tỷ lệ ổn định.

### Tình huống A: “Chạy riêng xanh, chạy suite đỏ”

Nguyên nhân có thể là một test trước gọi `TRUNCATE` bảng hoặc làm WireMock scenario chuyển state. Cần xem dữ liệu/stub ở đầu test và code cleanup, không tăng timeout ngay.

### Tình huống B: “Class thứ hai báo Connection refused”

Kiểm tra xem `DataSource` cached có giữ mapped port của container class đầu tiên đã được JUnit extension dừng không. Chọn singleton sống cùng cached context hoặc tách context.

### Tình huống C: “Local xanh, clean CI đỏ vì thiếu bảng”

Reusable PostgreSQL local đã chạy migration từ trước. Trên CI schema trống phơi bày rằng migration không được đăng ký đúng. Bảo đảm migration chạy trên database sạch, kiểm tra thứ tự migration và viết migration IT riêng.

### Tình huống D: “Kafka test thỉnh thoảng mất event”

Consumer được subscribe sau khi event publish hoặc dùng group offset cũ; không phải lúc nào cũng lỗi broker. Đợi subscription/assignment, chọn group/topic/reset policy phù hợp và kiểm tra kết quả từ state cuối cùng.

### Tình huống E: “Dùng singleton nhưng suite lại chậm”

Đếm số JVM fork, xem có mỗi fork tạo container riêng không; đo Spring context startup, migration và fixture. Có thể bottle-neck không nằm ở container start. Việc tắt cleanup hoặc bật reuse thêm sẽ không giải quyết đúng điểm nghẽn.

## 17. Bài tập thực hành

### 17.1. Thực hành ba cấu hình có thể so sánh

Cho cùng một nhóm 10 repository test và 3 API integration test, hãy tổ chức:

1. **Phương án A:** PostgreSQL `@Container` instance, một container mỗi method.
2. **Phương án B:** PostgreSQL `static @Container`, một container mỗi class.
3. **Phương án C:** PostgreSQL static singleton chạy một lần trong test JVM, dữ liệu mỗi class được cô lập.

Giữ nguyên assertions/schema và cùng image PostgreSQL. Đo cold/warm, số lần container start, thời gian tổng và tỷ lệ test xanh khi chạy lại. Giải thích vì sao A/B/C không tương đương reusable containers qua nhiều lần chạy.

### 17.2. Thực hành tìm trạng thái tồn dư

Tạo hai test HTTP → Order Service → PostgreSQL/Outbox → Kafka:

- Test 1 tạo đơn với external ID riêng, chờ consumer xử lý xong rồi kiểm tra trạng thái cuối.
- Test 2 tạo đơn khác, assert chỉ có dữ liệu thuộc ID của nó và không bị ảnh hưởng bởi event cũ.

Sau đó cố tình bỏ cleanup hoặc dùng chung `externalOrderId` để quan sát thất bại. Khôi phục isolation bằng ID riêng, topic/group hoặc database/schema phù hợp, đồng thời bảo đảm không còn retry worker đang chạy khi teardown.

### 17.3. Thực hành kiểm tra context cache

Tạo hai test class cùng Spring configuration nhưng mỗi class có `static @Container` riêng. Xem xét trường hợp cached `DataSource` giữ endpoint của container đã dừng; thử thay bằng một singleton PostgreSQL có vòng đời đủ dài hoặc tách Spring context. Quan sát container ID và port ở từng lớp để giải thích vì sao một số tổ hợp hoạt động còn một số tổ hợp lỗi.

### Câu hỏi tự kiểm tra

1. Sự khác nhau giữa Docker image cache, static `@Container`, singleton container và `withReuse(true)` là gì?
2. Vì sao reusable containers không phù hợp làm mặc định cho CI?
3. `@DataJpaTest` rollback dữ liệu nào, và vì sao điều đó không dọn được order do HTTP request đã commit?
4. Cùng một Kafka broker có thể chứa những trạng thái nào dù `orders` trong PostgreSQL đã sạch?
5. Vì sao cached Spring context vẫn lỗi kết nối dù test class mới đã start một PostgreSQL container mới?
6. Nếu suite tiết kiệm 20 giây nhưng thường xuyên phải rerun vì rò dữ liệu, bạn sẽ đo và quyết định thế nào?
7. Khi nào nên tách database/schema thay vì chỉ sinh `UUID` riêng?
8. Vì sao một test migration cần được chạy với database chưa có schema cần kiểm tra?

## 18. Checklist trước khi chấp nhận container reuse

- [ ] Xác định đúng **phạm vi reuse**: method, class, JVM, Spring context hay nhiều lần chạy.
- [ ] Cấu hình JUnit lifecycle không dừng container trước khi những context/bean còn dùng nó.
- [ ] Không dùng `withReuse(true)` như mặc định trên CI; có quy trình quản lý container lưu lại tại máy dev.
- [ ] Image/version được pin; có bài kiểm tra từ môi trường không có image/container cache.
- [ ] Đo được thời gian pull, start, readiness, migration, Spring context, test body và teardown.
- [ ] Fixture có business key riêng; test không dựa vào dữ liệu từ ca trước.
- [ ] Rollback chỉ được dùng trong ranh giới transaction mà nó thực sự kiểm soát.
- [ ] HTTP/Kafka listener, retry worker và tác vụ nền hoàn tất hoặc được cô lập trước cleanup.
- [ ] PostgreSQL schema/database, Kafka topics/groups, HTTP stub scenarios và cache có chiến lược cô lập rõ.
- [ ] Parallelism không làm một test xóa/reset tài nguyên của test khác.
- [ ] Spring context cache và dynamic connection properties có vòng đời tương thích.
- [ ] Assertions dùng dữ liệu đã commit và điều kiện chờ có giới hạn khi xử lý bất đồng bộ.
- [ ] CI log giúp xác định container ID/port, image, correlation ID và trạng thái phụ thuộc khi lỗi.
- [ ] Quyết định tăng reuse dựa vào **thời gian thực tế và độ ổn định**, không chỉ cảm giác chạy nhanh.

## 19. Tổng kết

**Container reuse là một lựa chọn kiến trúc kiểm thử, không chỉ là nút tăng tốc.** Container theo class, singleton trong JVM, image cache, Spring context cache và reusable containers xuyên các lần chạy giải quyết các chi phí khác nhau, đồng thời mở ra những dạng trạng thái tồn dư khác nhau. Hãy ưu tiên đo điểm nghẽn, dùng vòng đời container nhỏ nhất vẫn đáp ứng mục tiêu, cô lập database/message/stub/scheduler theo ca, rồi kiểm chứng khả năng chạy trên CI sạch. Khi giữ được sự tách biệt giữa **hạ tầng được tái sử dụng** và **dữ liệu của mỗi bài test**, bộ integration test với JUnit, Spring TestContext và Testcontainers có thể vừa nhanh vừa đáng tin cậy.
