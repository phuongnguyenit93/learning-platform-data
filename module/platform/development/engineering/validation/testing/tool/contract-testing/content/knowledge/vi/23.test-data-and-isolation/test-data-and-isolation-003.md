# Cô lập cơ sở dữ liệu và trạng thái giữa các tương tác

Trong kiểm thử hợp đồng, một provider có thể phải đáp ứng hàng chục interactions của nhiều consumer. Mỗi interaction thường giả định một trạng thái nghiệp vụ cụ thể: đơn hàng đã được xác nhận, sản phẩm đang còn hàng, tài khoản bị khóa hoặc một khoản thanh toán đã hoàn tất. Nếu dữ liệu của interaction trước còn sót lại, interaction sau có thể nhận kết quả sai dù code provider không thay đổi. Test có thể lúc xanh lúc đỏ tùy thứ tự chạy, chạy song song hoặc dữ liệu còn lại từ lần CI trước.

**Cô lập dữ liệu và trạng thái giữa các interactions** là điều kiện để kết quả contract verification đáng tin. Với Java/Spring, điều này bao gồm database rows, transaction boundaries, cache, in-memory singleton, clock, message broker, file/object storage và các dịch vụ phụ thuộc. Mục tiêu là mỗi interaction có thể được xác minh trong một trạng thái xác định, độc lập với interaction khác và có thể tái tạo trên máy developer lẫn CI.

Bài thuộc chương **Dữ liệu và cô lập** của module thực hành contract testing bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là provider verification: cách chuẩn bị provider state, reset và seed database, xử lý transaction khi request đi qua HTTP server thread, cô lập dữ liệu khi chạy song song, dọn trạng thái sau test và kiểm soát các side effects ngoài database. Consumer tests cũng được đề cập ở mức cần thiết để phân biệt dữ liệu mock của consumer với trạng thái thật mà provider phải chuẩn bị.

## 1. Vì sao mỗi interaction cần trạng thái độc lập?

Giả sử `orders-api` có ba interactions:

| Interaction | Provider state mong muốn | Kết quả cần xác minh |
|---|---|---|
| Lấy đơn đã xác nhận | Đơn `ord-100` tồn tại và có trạng thái CONFIRMED | HTTP 200, trả chi tiết đơn |
| Lấy đơn không tồn tại | Không có đơn `ord-404` | HTTP 404 |
| Hủy đơn đang chờ | Đơn `ord-200` tồn tại và có trạng thái PENDING | HTTP 200/204, trạng thái chuyển thành CANCELLED |

Nếu interaction đầu tạo `ord-100` nhưng không dọn dữ liệu, lần chạy sau có thể gặp dữ liệu trùng. Nếu interaction thứ hai chỉ giả định `ord-404` chưa từng tồn tại mà database test giữ lại dữ liệu từ run cũ, kết quả có thể là 200 thay vì 404. Nếu interaction hủy đơn chạy trước interaction đọc đơn, trạng thái của đơn có thể đã đổi và làm sai kỳ vọng.

Một contract verifier có thể chạy interactions theo thứ tự khác nhau, chạy lại một interaction khi retry hoặc chạy song song theo cấu hình. Vì vậy không được dựa vào giả định rằng:

- Interaction A luôn chạy trước B.
- Mỗi build có database mới hoàn toàn.
- Một test thất bại sẽ tự rollback mọi side effect.
- Mỗi provider state chỉ được gọi một lần.
- Các interactions của một Pact file luôn dùng chung một trạng thái an toàn.

**Mỗi interaction phải tự chuẩn bị toàn bộ trạng thái mà nó cần.** Đây là nguyên tắc quan trọng nhất của provider state isolation.

## 2. Provider state là điểm bắt đầu của việc cô lập

Trong Pact, consumer có thể mô tả provider state bằng `given`. Ví dụ:

```text
given("order ord-100 is confirmed")
uponReceiving("a request for a confirmed order")
GET /orders/ord-100
willRespondWith(200, confirmed order body)
```

`given` không phải một lệnh SQL và cũng không tự tạo dữ liệu. Nó là tên trạng thái mà provider verification cần chuẩn bị trước khi gửi request tới provider. Phía provider phải có state handler/fixture tương ứng để tạo đúng điều kiện đó.

Một provider state tốt có ba thuộc tính:

1. **Đủ cụ thể:** biết chính xác dữ liệu nào cần tồn tại và trạng thái nghiệp vụ nào cần đúng.
2. **Tái lập:** chạy nhiều lần vẫn tạo ra cùng kết quả quan sát được.
3. **Độc lập:** không phụ thuộc interaction khác đã chạy hay chưa.

Ví dụ tên state `order ord-100 is confirmed` có ý nghĩa hơn `valid data`. Tên state tốt giúp người đọc hiểu precondition và tìm đúng setup code khi verification fail.

### 2.1. Không dùng provider state để che lỗi nghiệp vụ

State handler chỉ nên tạo precondition mà contract yêu cầu. Nếu contract nói đơn đã xác nhận, handler có thể tạo đơn ở trạng thái CONFIRMED. Nó không nên gọi endpoint production của chính ứng dụng để thực hiện toàn bộ quy trình checkout chỉ nhằm đưa đơn tới trạng thái đó, trừ khi chính hành vi đó là mục tiêu của bài test.

Provider verification kiểm tra API provider phản hồi như thế nào trong state đã chuẩn bị. Nếu setup gọi business workflow phức tạp, test có thể thất bại do những thành phần không liên quan hoặc vô tình bỏ qua logic cần kiểm tra.

### 2.2. State phải được hiểu ở phạm vi provider

Tên state trong Pact là một phần của contract interaction, nhưng implementation setup nằm ở provider. Consumer không cần biết provider dùng PostgreSQL, JPA, MongoDB hay repository nào để tạo trạng thái. Provider state handler ánh xạ tên state sang fixture nội bộ.

Điều này giữ ranh giới: contract diễn tả điều kiện quan sát được, provider test chịu trách nhiệm chuẩn bị hạ tầng nội bộ tương ứng.

## 3. Một chiến lược database isolation cho provider verification

Một cách dễ kiểm soát là **reset dữ liệu liên quan rồi seed fixture mới trước mỗi interaction**.

Ví dụ schema đơn giản:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    customer_id VARCHAR(40) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL
);
```

Provider state có thể cần đơn `ord-100` với trạng thái CONFIRMED. Khi setup, test xóa dữ liệu phụ thuộc theo thứ tự phù hợp rồi insert fixture xác định:

```java
@Component
class OrderProviderStates {

    private final JdbcTemplate jdbc;

    OrderProviderStates(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void resetAndSeedConfirmedOrder() {
        jdbc.update("DELETE FROM order_items");
        jdbc.update("DELETE FROM orders");

        jdbc.update(
            """
            INSERT INTO orders
                (id, status, customer_id, total_amount)
            VALUES (?, ?, ?, ?)
            """,
            "ord-100",
            "CONFIRMED",
            "customer-10",
            new BigDecimal("12500.00")
        );
    }
}
```

Đây là ví dụ dùng JDBC để làm rõ trình tự. Trong dự án thực, có thể dùng repository, SQL fixture, migration-based test database hoặc factory. Cần xóa theo quan hệ foreign key và chỉ thao tác trong database test cô lập.

### 3.1. Reset trước, seed sau

Trình tự nên là:

1. Xóa hoặc reset dữ liệu thuộc phạm vi test.
2. Xóa cache chứa dữ liệu liên quan.
3. Tạo parent rows.
4. Tạo child rows và quan hệ.
5. Thiết lập trạng thái phụ trợ như outbox/test clock nếu interaction cần.
6. Xác nhận fixture có thể được đọc qua application path mà contract sẽ gọi.

Không seed trước rồi mới xóa bảng cha; thao tác cleanup có thể xóa luôn fixture vừa tạo. Nếu schema có nhiều bảng, thứ tự cleanup phải tôn trọng foreign keys hoặc dùng transaction/constraint strategy phù hợp.

### 3.2. Chỉ xóa dữ liệu của test

Không dùng lệnh xóa toàn bộ database trên một database shared mà các test khác đang sử dụng. Nếu database test được dùng chung giữa nhiều job hoặc nhiều developer, thao tác `DELETE FROM orders` không có tenant/test namespace có thể xóa dữ liệu của run khác.

Các lựa chọn an toàn hơn:

- Database riêng cho mỗi test worker hoặc CI job.
- Schema riêng cho mỗi test worker.
- Tenant/test-run identifier riêng trong fixture.
- Container database riêng cho suite.
- Serialization khi không thể tách tài nguyên, đồng thời reset state có kiểm soát.

Chọn chiến lược theo khả năng chạy song song và chi phí hạ tầng.

## 4. Pact JVM provider state handler trong Java

Với Pact JVM JUnit 5, provider test có thể liên kết provider state với method được đánh dấu `@State`. Ví dụ khung:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("orders-api")
@PactBroker
class OrdersProviderPactTest {

    @Autowired
    OrderProviderStates states;

    @State("order ord-100 is confirmed")
    void confirmedOrder() {
        states.resetAndSeedConfirmedOrder();
    }

    @State("order ord-404 does not exist")
    void missingOrder() {
        states.resetOrders();
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là skeleton; cần imports, Broker configuration, test dependencies và target setup đúng Pact JVM version. Với `RANDOM_PORT`, provider chạy trong HTTP server thực của Spring Boot test context. Provider state callback cần hoàn thành trước khi interaction request được gửi.

Nếu dùng `HttpTestTarget`, cấu hình target phải trỏ tới port server thực tế. State handler chỉ chuẩn bị dữ liệu; nó không thay thế target hoặc xác minh endpoint.

### 4.1. Mỗi state handler phải tự đủ

Ví dụ sai:

```java
@State("order ord-100 is confirmed")
void confirmedOrder() {
    // Chỉ cập nhật status, giả định row đã được test khác tạo.
    jdbc.update(
        "UPDATE orders SET status = ? WHERE id = ?",
        "CONFIRMED", "ord-100"
    );
}
```

Nếu row chưa tồn tại, update không tác động bản ghi nào. Test có thể phụ thuộc vào một interaction khác hoặc dữ liệu còn sót từ run trước.

Cách tốt hơn là reset và tạo đầy đủ:

```java
@State("order ord-100 is confirmed")
void confirmedOrder() {
    states.resetOrders();
    states.insertOrder(
        "ord-100",
        "CONFIRMED",
        "customer-10",
        new BigDecimal("12500.00")
    );
}
```

Không phải mọi state đều cần xóa toàn bộ database. Nếu fixture được phân vùng bằng test-run ID hoặc database riêng, có thể chỉ reset phạm vi liên quan. Điều bắt buộc là **state handler không dựa vào dữ liệu không do nó kiểm soát**.

### 4.2. Teardown state khi cần

Một số state tạo tài nguyên cần dọn sau interaction, ví dụ file upload, temporary object, lease hoặc test tenant. Pact JVM có hỗ trợ setup/teardown state callback theo API/version tương ứng. Có thể tổ chức teardown riêng, nhưng cần nhớ:

- Teardown không phải biện pháp duy nhất bảo đảm cô lập.
- Nếu process bị kill hoặc test crash, teardown có thể không chạy.
- Setup kế tiếp vẫn nên có khả năng reset dữ liệu cần thiết.
- Teardown phải chỉ xóa tài nguyên do chính test đó sở hữu.
- Không xóa dữ liệu shared chỉ dựa trên một ID chung có thể bị test khác dùng.

**Setup độc lập là lớp bảo vệ chính; teardown là lớp dọn dẹp bổ sung.**

## 5. Vì sao @Transactional trên test không phải lúc nào cũng đủ?

Một cách thường thấy trong Spring integration tests:

```java
@SpringBootTest
@Transactional
class OrdersProviderPactTest {
    // ...
}
```

Spring Test có thể mở transaction gắn với test thread và rollback khi test kết thúc. Tuy nhiên, khi provider verifier gọi HTTP tới một server Spring Boot chạy ở **thread khác**, request handler thường mở transaction riêng qua transaction manager. Transaction của test thread không tự bao phủ transaction của server thread.

Kết quả có thể là:

1. State handler insert dữ liệu trong test transaction.
2. Transaction chưa commit.
3. HTTP request tới server thread dùng connection/transaction khác.
4. Server không nhìn thấy dữ liệu chưa commit.
5. Interaction trả 404 dù fixture setup vừa chạy thành công.

Hoặc chiều ngược lại: request server thread commit dữ liệu riêng, nhưng transaction rollback ở test thread không xóa những thay đổi đó. Điều này có thể để lại dữ liệu giữa các interactions.

### 5.1. Khi nào transaction rollback hữu ích?

Rollback có ích khi mọi thao tác database nằm trong cùng transaction context được test quản lý, chẳng hạn một số test gọi trực tiếp service/repository hoặc MockMvc execution theo cấu hình transaction phù hợp. Nhưng không nên giả định nó áp dụng cho mọi kiểu provider target.

Với provider verification qua `RANDOM_PORT` hoặc external process, hãy dùng database cleanup/reset hoặc database/schema isolation rõ ràng. Nếu muốn dùng transaction, cần chứng minh request thực sự tham gia cùng transaction boundary; không dựa vào annotation đơn thuần.

### 5.2. Transaction của business request vẫn cần test

Không nên tắt transaction trong application chỉ để làm contract test dễ hơn. Contract test cần quan sát hành vi provider gần với production. Nếu business operation được thiết kế transactional, request nên đi qua transaction thật trong test context. Cơ chế cô lập dữ liệu của test là một lớp riêng với transaction semantics của ứng dụng.

## 6. Dùng Testcontainers hoặc database riêng

Với PostgreSQL/MySQL thật về mặt engine, Testcontainers giúp tạo database tạm cho test suite. Ví dụ khung:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersProviderPactTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

Ví dụ cần dependency Testcontainers PostgreSQL/JUnit Jupiter và cấu hình migration/schema tương ứng. Pin image version/digest theo chính sách dự án; không dựa vào tag thay đổi bất ngờ cho release verification.

### 6.1. Một container cho suite hay mỗi test?

| Chiến lược | Ưu điểm | Rủi ro/đánh đổi |
|---|---|---|
| Một container cho cả suite, reset trước mỗi interaction | Khởi tạo nhanh hơn, ít tài nguyên | Phải kiểm soát cleanup và concurrency |
| Container riêng cho mỗi test class | Cô lập tốt giữa class | Startup và tài nguyên tốn hơn |
| Database/schema riêng cho mỗi worker | Có thể chạy song song | Quản lý schema và cleanup phức tạp hơn |
| Database dùng chung với namespace test-run | Tái sử dụng hạ tầng | Mọi query/cleanup phải giới hạn namespace |

Không có một chiến lược tốt nhất cho mọi project. Điều quan trọng là dữ liệu của interaction A không thể ảnh hưởng interaction B và test worker khác.

### 6.2. Dùng cùng loại database với production khi cần

H2 có thể tiện cho unit/integration tests nhưng khác PostgreSQL/MySQL về SQL dialect, constraint, isolation level, JSON type và locking. Nếu provider phụ thuộc các behavior đó, Testcontainers với engine gần production sẽ giảm sai khác. Tuy nhiên, database engine giống production không tự đảm bảo data isolation; vẫn cần reset/seed và quản lý concurrency.

## 7. Cô lập giữa các interactions và giữa các test workers

Có hai cấp độ:

- **Isolation giữa interactions trong cùng verification run.**
- **Isolation giữa nhiều verification runs/test workers đồng thời.**

Ví dụ hai CI jobs cùng dùng một database:

```text
Job A: Pact verification for checkout-service
  setup order ord-100 -> CONFIRMED

Job B: Pact verification for shipping-service
  setup order ord-100 -> SHIPPED

Shared database:
  both jobs write orders.id = ord-100
```

Nếu hai job dùng cùng primary key, một job có thể ghi đè hoặc xóa dữ liệu của job kia. Dù mỗi job có cleanup trước test, race condition vẫn xảy ra.

### 7.1. Namespace fixture theo run

Một cách là tạo ID riêng cho mỗi test run:

```text
runId = ci-482-worker-3
orderId = runId + "-ord-100"
tenantId = runId + "-tenant"
```

Nhưng nếu contract request path cố định `/orders/ord-100`, việc thay ID tùy tiện có thể không phù hợp. Khi đó có thể:

- Tạo database/schema riêng cho worker.
- Dùng tenant routing mà provider state có thể cấu hình.
- Serialize các tests chia sẻ một tài nguyên.
- Chạy mỗi provider verification trong container stack riêng.

Không sửa Pact interaction để tránh race nếu ID là một phần của contract; hãy cô lập hạ tầng phía provider.

### 7.2. Tránh static mutable state

Một số test dùng biến static để lưu fixture hoặc map trạng thái. Khi JUnit chạy parallel, state có thể bị ghi đè giữa interactions. Tương tự, Spring singleton bean có mutable fields như `currentOrder` hoặc `lastRequest` có thể làm test phụ thuộc thứ tự.

Dữ liệu nghiệp vụ nên nằm trong database/test store được phân vùng hoặc fixture instance được quản lý. Không dùng biến static như nguồn chân lý cho provider state khi test có thể chạy song song.

### 7.3. Cấu hình parallel execution có chủ đích

Chỉ bật parallel execution khi:

- Database/schema được cô lập cho mỗi worker hoặc fixture không xung đột.
- Cache/key và message destinations được phân vùng.
- Port và test server được quản lý riêng.
- Shared external mocks có thể xử lý concurrent requests.
- Cleanup không xóa tài nguyên của worker khác.

Nếu chưa bảo đảm các điều kiện đó, chạy tuần tự là lựa chọn đúng hơn. Tăng tốc CI bằng parallelism không có ý nghĩa nếu kết quả verification không đáng tin.

## 8. Cô lập cache và trạng thái trong memory

Database không phải nơi duy nhất giữ trạng thái. Provider có thể dùng:

- Caffeine/Guava cache.
- Redis.
- Spring singleton services có mutable state.
- Session store.
- In-memory maps.
- Idempotency key store.
- Rate limiter hoặc circuit breaker state.

Một interaction tạo cache entry `order:ord-100`. Interaction tiếp theo seed database với dữ liệu mới nhưng cache vẫn trả dữ liệu cũ. Database đã reset nhưng response vẫn sai.

### 8.1. Cách reset cache

Tùy ứng dụng, có thể:

1. Xóa cache key liên quan trong provider state setup.
2. Dùng cache namespace theo test run.
3. Tạo cache instance riêng trong test profile.
4. Disable cache trong một số test nếu cache không phải behavior cần xác minh.
5. Test cache behavior riêng nếu nó ảnh hưởng trực tiếp contract response.

Không tắt cache toàn bộ nếu mục tiêu contract là kiểm tra API behavior có cache semantics hoặc stale data policy. Cần xác định cache là dependency nội bộ hay một phần behavior observable.

### 8.2. Redis và external cache

Nếu provider dùng Redis thật trong test, hãy dùng key prefix riêng, database index/container riêng hoặc namespace theo run. Không chạy `FLUSHALL` trên Redis shared. Cleanup phải chỉ xóa keys do test sở hữu.

Nếu Redis là container riêng của suite, có thể reset container/database giữa test groups. Với parallel workers, mỗi worker cần namespace/database độc lập.

## 9. Cô lập message broker và outbox state

Contract testing message provider thường xác minh payload/metadata được tạo ra, nhưng state có thể còn trong outbox table, Kafka topic hoặc RabbitMQ queue.

Ví dụ interaction đầu phát `order.confirmed`, interaction sau mong đợi `order.cancelled`. Nếu test đọc message đầu tiên từ queue mà không reset/consume đúng, có thể nhận event cũ.

### 9.1. Tách message content test và transport test

Pact message verification thường có thể kiểm tra message content do provider tạo mà không cần broker thật. Nhưng nếu test dùng broker integration:

- Topic/queue phải được phân vùng theo test run.
- Consumer group phải riêng để tránh offset dùng chung.
- Trước interaction cần xác định offset/queue state.
- Outbox rows phải được reset hoặc gắn run ID.
- Message key, headers và schema version cần được xác minh ở đúng layer.
- Cleanup phải chờ consumer/producer hoàn tất để tránh race.

Pact content verification không tự chứng minh delivery, retry, ordering hoặc exactly-once. Những behavior đó cần integration tests phù hợp.

### 9.2. Outbox pattern

Nếu ứng dụng ghi order và outbox event trong cùng transaction, provider state cần seed/reset cả hai phần. Nếu chỉ xóa order mà để outbox row cũ, background publisher có thể phát event ngoài dự kiến trong test kế tiếp.

Một chiến lược là disable background scheduler trong contract test nếu không cần xác minh scheduler, hoặc dùng test clock/queue riêng. Nếu contract cần xác minh event factory, có thể gọi factory độc lập; nếu cần xác minh outbox integration, test trên outbox/broker thực với isolation phù hợp.

## 10. Cô lập clock, random values và external services

### 10.1. Clock

Provider tạo response có `createdAt` hoặc message có `occurredAt`. Nếu test dùng system clock thật, timestamp thay đổi và có thể làm Pact equality fail hoặc khiến test biên không ổn định.

Trong Spring, có thể inject `Clock`:

```java
@Configuration
class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Trong test profile, cung cấp Clock cố định hoặc có thể điều khiển:

```java
@TestConfiguration
class FixedClockConfiguration {

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T09:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

Ví dụ cần đảm bảo chỉ một bean Clock phù hợp được inject; cấu hình thực tế phụ thuộc application context. Với Pact matcher cho timestamp động, có thể không cần equality, nhưng test nghiệp vụ về cutoff/expiry vẫn nên dùng clock cố định.

### 10.2. Random IDs

UUID ngẫu nhiên không nên bị khóa equality nếu consumer chỉ cần một string theo format. Tuy nhiên, random ID có thể làm fixture và cleanup khó kiểm soát. Có thể inject ID generator hoặc dùng deterministic fixture trong provider state. Đừng thay đổi ID production logic nếu ID generation là behavior đang được kiểm thử; thay dependency qua test profile có chủ đích.

### 10.3. External services

Provider có thể gọi payment gateway, email service, tax service hoặc inventory API. Những external calls có thể:

- Tạo side effect thật.
- Chậm hoặc không khả dụng.
- Trả dữ liệu khác nhau.
- Gửi email/webhook ra ngoài.
- Tính phí hoặc tạo giao dịch.

Trong contract test, thay dependency ngoài phạm vi bằng stub/mock server có kiểm soát hoặc sandbox chuyên dụng. Đảm bảo mỗi interaction reset expectation, request history và state của mock server. Không để interaction A tạo một expectation khiến interaction B vô tình thỏa mãn.

## 11. Spring transaction và test target: chọn đúng cách cô lập

Có nhiều loại provider target:

| Target | Đặc điểm | Lưu ý isolation |
|---|---|---|
| MockMvc | Request qua Spring MVC test infrastructure | Có thể chạy cùng test thread tùy setup; cần xác minh transaction boundary thực |
| WebTestClient bound to application context | Gọi reactive/test context | Reactive transaction context khác thread-local JDBC transaction |
| RANDOM_PORT HTTP server | Request qua server thread và socket | Test-thread transaction thường không bao phủ request transaction |
| Explicit/custom target | Tùy cách project gọi provider | Phải xác định rõ transaction và lifecycle |

Không nên áp dụng một quy tắc transaction cho mọi target. Với HTTP server thật, cách dễ dự đoán thường là **database riêng cho test run + reset/seed trước interaction**. Với MockMvc, rollback có thể hữu ích trong một số setup, nhưng vẫn phải kiểm tra các async operations, scheduler, event listener hoặc executor có thoát khỏi transaction test thread không.

### 11.1. Async event listeners

Một request ghi database rồi publish Spring application event. Listener chạy qua executor khác có thể commit dữ liệu hoặc cập nhật cache sau khi interaction kết thúc. Rollback transaction của request/test không tự đảo ngược side effect ở thread khác.

Trong contract test, có thể:

- Chờ event processing hoàn tất bằng synchronization test.
- Dùng executor đồng bộ trong test profile nếu phù hợp.
- Reset state sau khi background work đã dừng.
- Tắt scheduler không thuộc behavior cần kiểm tra.
- Tách asynchronous behavior sang integration tests chuyên biệt.

Không dùng sleep cố định dài như cơ chế đồng bộ. Dùng condition/latch/await có timeout rõ ràng để tránh race và CI chậm.

## 12. Cleanup: trước mỗi interaction quan trọng hơn chỉ cleanup cuối suite

Có hai thời điểm dọn dữ liệu:

- **Before each interaction:** bảo đảm interaction bắt đầu từ trạng thái sạch.
- **After suite/run:** giải phóng tài nguyên test, container, schema, queue và temporary files.

Chỉ cleanup cuối suite không ngăn interaction sau nhìn thấy dữ liệu interaction trước. Chỉ cleanup trước mỗi interaction có thể vẫn để lại tài nguyên nếu job bị hủy giữa chừng. Cần cả hai lớp.

Một quy trình:

```text
Start verification run
  -> create isolated test resources
  -> for each interaction:
       reset state owned by this worker
       prepare provider state
       execute interaction
       optionally teardown interaction-specific resources
  -> stop background tasks
  -> clean temporary resources
  -> destroy database/schema/container
End verification run
```

### 12.1. Idempotent cleanup

Cleanup nên chạy nhiều lần mà không làm hỏng trạng thái:

- Xóa theo run ID hoặc test namespace.
- Nếu fixture không tồn tại, cleanup vẫn thành công.
- Không xóa resource không thuộc worker.
- Dọn child records trước parent nếu có foreign key.
- Chờ background process ngừng sử dụng resource.
- Có cơ chế TTL/garbage collection cho resource còn sót nếu CI bị kill.

Không nên dựa vào một lần teardown duy nhất. Job runner có thể timeout hoặc process bị kill khiến teardown không chạy.

### 12.2. Cleanup phải không che lỗi

Nếu interaction thất bại, đừng để cleanup exception ghi đè hoàn toàn lỗi mismatch gốc. Ghi nhận cả lỗi chính và cleanup failure; giữ đủ thông tin để điều tra nhưng không log secrets/PII.

## 13. Dữ liệu fixture: nhỏ, xác định và đúng ngữ nghĩa

Fixture tốt không cần sao chép database production. Nó chỉ cần đủ để tạo response/message mà contract kiểm tra.

Ví dụ:

```java
record OrderFixture(
    String id,
    String status,
    String customerId,
    BigDecimal total
) {}

OrderFixture confirmedOrder() {
    return new OrderFixture(
        "ord-100",
        "CONFIRMED",
        "customer-10",
        new BigDecimal("12500.00")
    );
}
```

Quy tắc:

- Dùng ID có ý nghĩa và ổn định trong phạm vi test.
- Chỉ seed các field cần thiết cho behavior đang kiểm tra.
- Có quan hệ nhất quán giữa parent/child rows.
- Tránh timestamp/random data không cần thiết.
- Không dùng PII thật hoặc dữ liệu production.
- Mỗi provider state tự tạo fixture đầy đủ.
- Nếu cần nhiều trạng thái, đặt tên state cụ thể thay vì một fixture khổng lồ cho mọi test.

### 13.1. Builder/factory dùng chung

Có thể tái sử dụng fixture factory để tránh lặp, nhưng factory không được giữ mutable global state. Ví dụ builder nên tạo object mới mỗi lần, không sửa một static entity dùng chung. Nếu factory có default values, test cần override rõ field quan trọng để tránh implicit assumptions.

### 13.2. Tránh fixture quá lớn

Một dataset production-like với hàng nghìn rows có thể làm test chậm và khó hiểu. Contract test thường cần một vài rows để xác minh boundary. Dùng dataset lớn ở performance/load/data migration tests; giữ provider state contract nhỏ, xác định và tập trung.

## 14. Cô lập database giữa các interactions của nhiều Pact files

Một provider có thể nhận Pact từ nhiều consumers:

- `checkout-service` đọc đơn hàng.
- `shipping-service` đọc địa chỉ giao hàng.
- `billing-service` đọc tổng tiền.

Các interactions có thể dùng cùng bảng `orders` nhưng yêu cầu state khác nhau. Không nên tạo một state chung `some order exists` cho mọi interaction nếu từng consumer phụ thuộc điều kiện khác.

Ví dụ:

| Consumer interaction | Provider state | Fixture |
|---|---|---|
| Checkout reads order | `order ord-100 is confirmed` | Đơn CONFIRMED, có total |
| Shipping reads address | `order ord-200 is ready for shipping` | Đơn READY_TO_SHIP, có address/items |
| Billing reads amount | `order ord-300 is invoiced` | Đơn INVOICED, currency/amount đúng |
| Search checks missing order | `order ord-404 does not exist` | Đảm bảo không tồn tại row |

Mỗi state handler phải reset/seed phần cần thiết để không phụ thuộc thứ tự Pact files. Nếu các consumers có fixture IDs trùng nhau, dùng namespace/schema riêng hoặc đảm bảo cleanup trước mỗi interaction.

## 15. Cô lập khi chạy verification song song

Parallel verification giúp rút ngắn CI nhưng chỉ an toàn nếu resource isolation được thiết kế trước.

### 15.1. Ma trận tài nguyên

| Tài nguyên | Rủi ro khi share | Chiến lược |
|---|---|---|
| Database rows | Trùng primary key, cleanup xóa dữ liệu worker khác | DB/schema/run namespace riêng |
| Redis/cache | Key trùng hoặc flush nhầm | Prefix theo run/worker |
| Kafka topic | Offset/message lẫn nhau | Topic/group riêng hoặc broker container riêng |
| RabbitMQ queue | Consumer cạnh tranh message | Queue/vhost riêng |
| Filesystem | Cùng path ghi đè | Temp directory riêng |
| Object storage | Object key trùng | Bucket/prefix riêng |
| Mock server | Request history/expectation lẫn nhau | Server instance riêng hoặc reset an toàn |
| Clock/ID generator | Shared mutable state | Dependency injection theo test context |
| Static singleton | Mutable field dùng chung | Tránh mutable global hoặc serialize |
| External sandbox | Giao dịch/test account trùng | Account/tenant riêng hoặc fake service |

### 15.2. Một worker, một namespace

Một mô hình thực tế:

```text
CI run: build-482
  worker-1 -> schema pact_w1, cache prefix w1, topic w1
  worker-2 -> schema pact_w2, cache prefix w2, topic w2
  worker-3 -> schema pact_w3, cache prefix w3, topic w3
```

Khi mỗi worker có namespace riêng, reset của worker-1 không ảnh hưởng worker-2. Nếu ứng dụng không hỗ trợ namespace hoặc schema riêng, có thể chạy các verification jobs tuần tự hoặc tạo container stack riêng.

### 15.3. Đừng dùng lock để che thiết kế state không rõ

Một global lock có thể ngăn hai tests chạy đồng thời nhưng không giải quyết việc interaction B phụ thuộc dữ liệu interaction A. Sau khi bỏ lock hoặc đổi thứ tự, test lại flaky. Lock chỉ nên bảo vệ tài nguyên thực sự không thể phân vùng; mỗi interaction vẫn phải có setup độc lập.

## 16. Database isolation levels và ý nghĩa của test cleanup

Isolation level của database (READ COMMITTED, REPEATABLE READ, SERIALIZABLE) kiểm soát visibility/concurrency của transactions, nhưng không thay thế reset fixture giữa interactions.

Ví dụ hai test cùng cập nhật một row có thể gặp lost update hoặc lock timeout. Nâng isolation level không biến hai test thành độc lập; thậm chí có thể làm suite chậm và deadlock nhiều hơn.

Cần phân biệt:

- **Transaction isolation:** cách các transaction đồng thời nhìn thấy và sửa dữ liệu.
- **Test data isolation:** dữ liệu test nào thuộc interaction/run nào.
- **Environment isolation:** test dùng database/container/service riêng hay shared.
- **Contract isolation:** interaction không phụ thuộc test khác đã chạy.

Một suite có transaction isolation tốt vẫn có thể flaky nếu mọi interaction dùng chung `ord-100` và cleanup xóa dữ liệu lẫn nhau.

## 17. Cô lập trong consumer contract tests

Consumer Pact tests thường dùng mock server và không cần database provider thật. Tuy nhiên consumer vẫn có thể giữ trạng thái nội bộ:

- Cache client response.
- Retry counter.
- Circuit breaker.
- Local database.
- Session/context.
- Message listener state.

Nếu consumer test chạy nhiều Pact interactions, hãy reset client state và test fixtures giữa các tests. Không dùng response của Pact interaction trước để thỏa assertion của interaction sau.

Ví dụ consumer test có thể dùng một client bean singleton. Nếu client cache `sku-42`, test sau thay expectation nhưng vẫn đọc cache cũ. Cần tắt/reset cache trong test profile hoặc dùng key/instance riêng tùy behavior muốn xác minh.

Consumer test cô lập không chứng minh provider database isolation; đó là trách nhiệm provider verification. Hai bên đều cần isolation ở phạm vi riêng.

## 18. Spring Cloud Contract: provider states và test data

Spring Cloud Contract generated provider tests cũng cần dữ liệu/fixture xác định. Plugin có thể sinh tests từ contract DSL, nhưng **không tự biết cách seed database**. Base test class hoặc setup method của dự án chịu trách nhiệm.

Ví dụ base class:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected JdbcTemplate jdbc;

    @BeforeEach
    void resetDatabase() {
        jdbc.update("DELETE FROM order_items");
        jdbc.update("DELETE FROM orders");
    }

    protected void insertConfirmedOrder() {
        jdbc.update(
            """
            INSERT INTO orders(id, status, total_amount)
            VALUES (?, ?, ?)
            """,
            "ord-100",
            "CONFIRMED",
            new BigDecimal("12500.00")
        );
    }
}
```

Đây là base class minh họa; nếu generated test có nhiều provider states, cần callback/setup tương ứng để seed đúng dữ liệu cho từng contract. Một `@BeforeEach` xóa database rồi không insert state cần thiết có thể khiến mọi endpoint trả 404; cần đảm bảo fixture được chuẩn bị ở đúng thời điểm trước interaction.

Nếu dùng `RANDOM_PORT`, lưu ý vấn đề transaction thread boundary giống phần Pact. SCC generated tests cũng gọi provider qua test target; cách target được cấu hình quyết định transaction và cleanup strategy.

## 19. Message provider và trạng thái ngoài database

Với Pact asynchronous message verification, provider state có thể cần chuẩn bị order, outbox row và message factory. Message content verification thường gọi producer callback/factory mà không cần gửi qua broker thật. Nếu test cần xác minh transport, cần integration suite riêng.

Một state setup có thể:

1. Reset order và outbox records của run.
2. Seed order ở trạng thái CONFIRMED.
3. Gọi message factory hoặc provider callback.
4. Assert payload/metadata.
5. Dọn outbox/test resources.

Nếu background publisher vẫn chạy, nó có thể gửi message trong khi verification cũng gọi factory. Disable scheduler hoặc dùng broker/topic riêng nếu scheduler không thuộc behavior đang kiểm tra. Không để một message từ interaction trước được tiêu thụ như kết quả của interaction hiện tại.

## 20. Lỗi phổ biến và cách nhận biết

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Chạy riêng PASS, chạy cả suite FAIL | State rò giữa interactions | Reset/seed độc lập trước mỗi interaction |
| Lần CI thứ hai FAIL | Database/cache giữ dữ liệu run trước | Database/container mới hoặc cleanup theo run |
| RANDOM_PORT request không thấy fixture vừa insert | Transaction test thread chưa commit | Commit setup hoặc reset/seed bằng transaction riêng |
| Interaction trả dữ liệu của test trước | Cache/static state chưa reset | Reset cache hoặc phân vùng key |
| Test chạy song song lúc PASS lúc FAIL | Shared DB IDs/queue/topic | Namespace/schema/container riêng |
| Delete fixture thất bại vì FK | Cleanup sai thứ tự | Xóa child trước parent hoặc dùng cascade có kiểm soát |
| Message provider trả event cũ | Outbox/topic/offset còn dữ liệu | Reset outbox, topic/queue riêng |
| Test bị treo khi cleanup | Background task vẫn giữ connection/resource | Đồng bộ và dừng task trước cleanup |
| Teardown không chạy khi job timeout | Cleanup chỉ dựa vào callback cuối | Setup idempotent, run namespace và TTL |
| Provider state chỉ UPDATE nhưng không INSERT | Phụ thuộc dữ liệu cũ | State handler tự tạo đầy đủ fixture |
| Pact state callback gọi API thật | Setup phụ thuộc nhiều side effects | Seed qua fixture/repository phù hợp |
| Database H2 PASS, PostgreSQL FAIL | Engine semantics khác nhau | Testcontainers với engine production-like |
| Spring transaction rollback nhưng row vẫn tồn tại | Server thread transaction độc lập | Cleanup/reset database rõ ràng |
| Contract PASS nhưng test data nhạy cảm bị lộ | Fixture sao chép production | Dữ liệu giả và secret/PII scanning policy |

### 20.1. Runbook điều tra

```text
Interaction có chạy độc lập PASS?
  |
  +-- Không -> kiểm tra contract/endpoint/provider state
  |
  +-- Có -> Chạy cả suite có FAIL?
              |
              +-- Có -> kiểm tra dữ liệu/state/cache còn sót
              |
              +-- Không -> chạy lặp CI có FAIL?
                            |
                            +-- Có -> kiểm tra cleanup giữa run/container
                            |
                            +-- Không -> chạy parallel có FAIL?
                                          |
                                          +-- Có -> kiểm tra namespace/shared resources
                                          |
                                          +-- Không -> xem các boundary conditions khác
```

Khi debug, ghi nhận interaction description, provider state, test worker/run ID và resource namespace. Không log toàn bộ dữ liệu khách hàng hoặc credentials chỉ để tìm race condition.

## 21. Thiết kế một provider verification suite có thể tái lập

Một suite tốt có thể tuân theo quy trình:

```text
Initialize isolated test environment
  -> run database migrations
  -> initialize test cache/broker/mocks
  -> for each Pact interaction:
       reset only resources owned by this worker
       apply provider state fixture
       wait for required async setup
       execute provider interaction
       capture verification result
       cleanup interaction-specific side effects
  -> stop schedulers/listeners
  -> clean worker namespace
  -> destroy container/schema
```

Các nguyên tắc:

- Mỗi interaction có state setup độc lập.
- Test data nhỏ, có ý nghĩa và deterministic.
- Database reset không tác động worker khác.
- Không phụ thuộc thứ tự interaction.
- External side effects được fake hoặc sandbox.
- Background tasks được đồng bộ/dừng đúng cách.
- Cleanup có thể chạy lại và không xóa tài nguyên ngoài quyền sở hữu.
- Test reports giữ đủ thông tin để truy vết mismatch.

Nếu cần chạy song song, chứng minh isolation trước rồi mới tăng concurrency. Không lấy việc chạy tuần tự làm bằng chứng state setup đúng; suite tuần tự vẫn có thể phụ thuộc thứ tự.

## 22. Bài tập: tìm nguyên nhân rò rỉ trạng thái

### Tình huống A — interaction missing order trả 200

Interaction A tạo `ord-404` vì test setup dùng fixture chung. Interaction B yêu cầu order không tồn tại nhưng chỉ kiểm tra không có order ở đầu suite, không reset trước interaction.

**Nguyên nhân:** dữ liệu interaction A còn tồn tại.  
**Cách sửa:** state `order ord-404 does not exist` phải reset/xóa đúng row và cache liên quan trước request.

### Tình huống B — setup insert thành công nhưng RANDOM_PORT trả 404

Test class có `@Transactional`. State handler insert row nhưng không commit; HTTP server thread dùng transaction khác nên không thấy row.

**Nguyên nhân:** transaction boundary khác nhau.  
**Cách sửa:** dùng setup transaction được commit trước request hoặc database reset/seed độc lập với test thread transaction.

### Tình huống C — chạy parallel làm test sai trạng thái

Hai workers cùng seed `ord-100`. Worker A xóa bảng để setup confirmed order trong khi worker B đang verify shipped order.

**Nguyên nhân:** shared database và fixture key.  
**Cách sửa:** database/schema/namespace riêng hoặc serialize nếu không thể phân vùng. Tạo ID riêng chỉ khi contract cho phép; không đổi request contract chỉ để né race.

### Tình huống D — database đã reset nhưng response vẫn cũ

Provider cache order detail theo ID. Test seed database mới nhưng cache giữ object cũ.

**Nguyên nhân:** chỉ cô lập database mà bỏ quên cache.  
**Cách sửa:** reset cache key hoặc namespace cache trong provider state setup; test cache semantics riêng nếu cần.

### Tình huống E — message verification nhận event từ lần trước

Outbox row cũ vẫn còn và scheduler publish khi interaction mới bắt đầu.

**Nguyên nhân:** trạng thái outbox/background publisher không được cô lập.  
**Cách sửa:** reset outbox theo run, dừng scheduler không liên quan hoặc dùng broker/topic riêng.

### Tình huống F — suite pass ở local, fail trong CI lặp lại

Local developer dùng database mới, CI reuse service container và database volume giữa jobs.

**Nguyên nhân:** vòng đời test database khác nhau.  
**Cách sửa:** tạo database/schema/container cho CI job hoặc cleanup theo run ID và xác minh cleanup hoàn tất.

## 23. Checklist cô lập dữ liệu và trạng thái giữa các interactions

- [ ] Mỗi Pact/SCC interaction có provider state cụ thể và dễ hiểu.
- [ ] State handler tự chuẩn bị đầy đủ dữ liệu, không dựa interaction trước.
- [ ] Database test được tách khỏi production.
- [ ] Fixture dùng dữ liệu giả, deterministic và tối thiểu cần thiết.
- [ ] Reset/seed diễn ra trước mỗi interaction cần trạng thái riêng.
- [ ] Cleanup tuân thủ foreign keys và chỉ xóa resource thuộc test.
- [ ] Transaction boundary được hiểu đúng theo provider target.
- [ ] Không dựa mù quáng vào `@Transactional` khi request chạy ở server thread khác.
- [ ] Testcontainers/database engine phù hợp với behavior cần xác minh.
- [ ] Cache, Redis và mutable singleton state được reset/phân vùng.
- [ ] Outbox, Kafka/RabbitMQ topics, consumer groups và offsets được cô lập nếu test dùng chúng.
- [ ] Clock và random ID được kiểm soát khi chúng ảnh hưởng assertion.
- [ ] External services được fake hoặc sandbox để tránh side effects thật.
- [ ] Teardown không phải lớp bảo vệ duy nhất; setup kế tiếp vẫn reset độc lập.
- [ ] Parallel workers có DB/schema/key/topic/file namespace riêng hoặc được serialize có chủ đích.
- [ ] Không dùng global lock để che phụ thuộc state giữa interactions.
- [ ] Async listeners/schedulers được đồng bộ và dọn đúng lifecycle.
- [ ] Consumer Pact tests cũng reset cache/session/client state của chính consumer.
- [ ] SCC generated tests có base class/state fixture phù hợp.
- [ ] Suite có thể chạy lặp, đổi thứ tự và chạy trên CI sạch mà cho kết quả xác định.
- [ ] Test reports ghi nhận interaction, provider state và run/worker ID để debug.
- [ ] Cleanup failure không che mất mismatch ban đầu.

## Kết luận

Cô lập cơ sở dữ liệu và trạng thái giữa các interactions là nền tảng của provider contract verification đáng tin. Mỗi interaction phải tự chuẩn bị provider state; database được reset/seed trong phạm vi sở hữu; cache, message broker, clock, background tasks và external services cũng phải được tính đến. Đặc biệt, transaction rollback của test thread không mặc nhiên bao phủ HTTP request chạy trên server thread khác, nên database cleanup hoặc namespace isolation thường dễ dự đoán hơn cho provider target kiểu `RANDOM_PORT`.

Với Java/Spring, Pact `@State`, SCC generated tests và Spring test base classes cung cấp điểm móc để chuẩn bị fixture, nhưng chính dự án phải thiết kế vòng đời dữ liệu. Khi mỗi interaction độc lập, test workers không ghi đè tài nguyên của nhau và cleanup phản ánh đúng resource ownership, contract verification sẽ tái lập được, ít flaky và cung cấp bằng chứng đáng tin về khả năng tương thích của provider.

