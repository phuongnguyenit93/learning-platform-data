# Tránh phụ thuộc vào môi trường dùng chung hoặc dữ liệu production

Một bài contract test có thể xanh trên máy của một developer nhưng thất bại trong CI vì hai lần chạy cùng sửa một đơn hàng, cùng dùng một Kafka topic, hoặc cùng đọc một bản ghi đã bị job khác thay đổi. Nguy hiểm hơn, nếu provider verification gọi thẳng vào **database, message broker hoặc API production**, bài test có thể làm thay đổi dữ liệu thật, gửi thông báo thật, hoặc vô tình phụ thuộc vào trạng thái mà nhóm không kiểm soát.

Trong contract testing, mục tiêu là xác minh **ranh giới giao tiếp giữa consumer và provider**: request/response HTTP hoặc message có đúng cấu trúc, status, header, metadata và semantics mà bên kia đã thỏa thuận hay không. Kết quả chỉ đáng tin khi provider test có thể tạo lại trạng thái cần thiết, quan sát một response xác định và chạy lặp lại mà không phụ thuộc môi trường dùng chung hay dữ liệu production.

Bài học này trình bày cách thiết kế **test data isolation** và **environment isolation** cho Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Nội dung bao gồm dữ liệu tổng hợp, provider states, database riêng, Testcontainers, broker giả lập, namespace theo build, chạy CI song song, cleanup, quản lý secrets và xử lý các dịch vụ bên ngoài. Mục tiêu là tạo một quy trình có thể tái tạo, an toàn và có thể truy vết: **mỗi contract interaction có fixture riêng, mỗi lần chạy có ranh giới tài nguyên rõ ràng, và không dùng dữ liệu production để làm nguồn kiểm thử**.

## 1. Vì sao môi trường dùng chung làm contract test thiếu tin cậy?

Giả sử provider `order-service` có interaction:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

Pact yêu cầu response:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
~~~

Provider state của test là `order ORD-42 is paid`. Nếu test truy vấn một database dùng chung và hy vọng bản ghi ORD-42 đang tồn tại, kết quả phụ thuộc vào người hoặc job nào đã tạo, sửa, xóa đơn hàng đó.

Một số dạng phụ thuộc thường gặp:

- **Database dùng chung:** test đọc dữ liệu do QA, developer hoặc job khác tạo; một test cleanup có thể xóa dữ liệu của test khác.
- **Message broker dùng chung:** consumer test đọc nhầm message cũ; hai job dùng cùng topic, queue hoặc consumer group.
- **API staging dùng chung:** response phụ thuộc dữ liệu staging, feature flags, lịch deploy và trạng thái dịch vụ khác.
- **Tài khoản dùng chung:** một test đổi mật khẩu, khóa tài khoản, tiêu thụ quota hoặc làm hết số dư mà test khác cần.
- **File/object storage dùng chung:** tên object cố định bị ghi đè hoặc xóa nhầm.
- **Cache dùng chung:** dữ liệu stale hoặc cache invalidation từ job khác làm thay đổi response.
- **Clock và lịch chạy:** test dựa vào thời gian thật, timezone hoặc lịch cleanup.
- **External service thật:** gửi email/SMS, tạo payment hoặc gọi webhook gây side effect ngoài kiểm soát.

Các phụ thuộc này tạo ra **flaky tests**: cùng source code, cùng contract nhưng kết quả thay đổi theo thời điểm và thứ tự chạy. Chúng cũng làm cho một verification pass không còn đại diện rõ ràng cho provider code, bởi response có thể đến từ dữ liệu hoặc dịch vụ bên ngoài thay vì fixture mà bài test định nghĩa.

### 1.1. Bốn thuộc tính cần có của test environment

| Thuộc tính | Câu hỏi cần trả lời | Dấu hiệu đạt |
|---|---|---|
| Deterministic | Cùng input và fixture có tạo cùng response không? | Dữ liệu, clock và dependency được kiểm soát |
| Isolated | Test này có thể làm ảnh hưởng test khác không? | Database/schema/namespace hoặc container riêng |
| Reproducible | Có thể chạy lại trên máy khác và CI không? | Dependency và fixture được khai báo rõ |
| Disposable | Sau test có thể hủy tài nguyên mà không để lại rác không? | Container, database, topic và file có lifecycle rõ |

Không phải lúc nào cũng cần dựng toàn bộ production stack. Cần dựng **đúng ranh giới mà contract test muốn kiểm tra**, đồng thời thay thế những dependency ngoài phạm vi bằng fixture hoặc test double có kiểm soát.

## 2. Không dùng production data làm fixture

Dữ liệu production thường chứa thông tin cá nhân, bí mật kinh doanh, token, địa chỉ, giao dịch và trạng thái thật. Dùng trực tiếp chúng trong contract test tạo ra nhiều vấn đề:

1. **Rủi ro riêng tư:** dữ liệu có thể bị copy vào log, Pact artifact, test report, CI cache hoặc máy developer.
2. **Side effect:** provider state handler có thể cập nhật, xóa hoặc phát message liên quan đến đối tượng thật.
3. **Không ổn định:** bản ghi production thay đổi liên tục theo hoạt động kinh doanh.
4. **Khó tái tạo:** không thể bảo đảm một customer/order vẫn ở trạng thái cũ khi chạy lại.
5. **Quyền truy cập quá rộng:** CI cần credentials production để đọc dữ liệu, làm tăng hậu quả nếu secret bị lộ.
6. **Sai mục đích:** contract test cần kiểm tra interface, không cần chứng minh một khách hàng thật đang có dữ liệu cụ thể.

**Nguyên tắc mặc định: dùng dữ liệu tổng hợp (synthetic data) do test tạo ra.** Dữ liệu này phải đủ thực tế để kiểm tra schema và quy tắc nghiệp vụ, nhưng không đại diện cho cá nhân hoặc giao dịch thật.

Ví dụ fixture an toàn:

~~~json
{
  "orderId": "TEST-ORDER-7F31",
  "customerId": "TEST-CUSTOMER-91",
  "status": "PAID",
  "totalCents": 125000,
  "currency": "VND"
}
~~~

Tên có tiền tố TEST giúp nhận biết dữ liệu test, nhưng **tiền tố không tự tạo isolation**. Nếu hai job cùng ghi TEST-ORDER-7F31 vào một database chung, chúng vẫn có thể đụng nhau. Cần thêm namespace theo test run hoặc tài nguyên riêng.

### 2.1. Nếu cần dữ liệu gần production để tái hiện lỗi

Đôi khi một lỗi chỉ xuất hiện với dữ liệu có hình dạng phức tạp, ví dụ tên có dấu, chuỗi dài, nhiều item, số tiền lớn hoặc một tổ hợp trạng thái hiếm. Khi ấy:

- Ưu tiên tạo **synthetic fixture** mô phỏng cấu trúc và đặc tính cần kiểm tra.
- Nếu cần dùng dữ liệu được biến đổi từ nguồn thật, chỉ dùng quy trình đã được tổ chức cho phép, loại bỏ hoặc tổng hợp dữ liệu nhận dạng và kiểm tra khả năng tái nhận diện.
- Không đưa bản sao database production vào laptop, CI artifact, Pact file hay log chỉ vì thuận tiện.
- Không coi việc che tên hoặc email là đủ nếu các trường khác vẫn có thể nhận diện cá nhân.
- Không lưu token, session cookie, password, payment credential hoặc secret thật trong fixture.

Contract test thường không cần dữ liệu production. Nó cần **một ví dụ đại diện cho contract**, với matcher phù hợp để không phụ thuộc vào ID hay timestamp cụ thể.

## 3. Thiết kế fixture theo provider state

Trong Pact provider verification, consumer mô tả điều kiện qua `given`; provider triển khai điều kiện đó bằng provider state handler. Ví dụ:

~~~text
given: "order ORD-42 is paid"
interaction: "a request for the paid order"
expected: HTTP 200 with status PAID
~~~

Provider state là **hợp đồng setup dữ liệu**, không phải tên bảng hay câu SQL. Handler cần tạo điều kiện mà request thực sự đọc được.

Ví dụ với Java/Spring:

~~~java
@State("order ORD-42 is paid")
void orderIsPaid() {
    orderFixture.createPaidOrder(
        "ORD-42",
        125000L,
        "VND"
    );
}
~~~

`OrderFixture` là thành phần test do dự án định nghĩa. Nó có thể gọi repository, test data builder hoặc API setup nội bộ trong test environment. Nó không nên gọi production endpoint hay dùng tài khoản production để sửa dữ liệu.

### 3.1. Fixture phải idempotent

Pact có thể chạy nhiều interaction hoặc chạy lại test. Provider state handler nên có hành vi lặp an toàn:

~~~java
void createPaidOrder(String orderId, long cents, String currency) {
    repository.deleteById(orderId);
    repository.save(OrderEntity.paid(orderId, cents, currency));
}
~~~

Đoạn này chỉ an toàn nếu repository nằm trong **database riêng của test run** và orderId được namespace đúng. Trong database dùng chung, thao tác delete theo ID cố định có thể xóa dữ liệu của một job khác. Một lựa chọn tốt hơn là dùng schema/database riêng cho mỗi job và tạo dữ liệu theo transaction/setup có kiểm soát.

Idempotent không có nghĩa mọi fixture đều phải delete trước. Có thể dùng upsert hoặc reset toàn bộ test database trước suite. Chọn chiến lược phù hợp với storage và đảm bảo không tác động dữ liệu ngoài scope test.

### 3.2. Tên state mô tả điều kiện nghiệp vụ

Tên tốt:

~~~text
"order ORD-42 is paid"
"customer TEST-CUSTOMER-91 has an active subscription"
"inventory SKU-7 has five available units"
"payment PAY-TEST-12 has been declined"
~~~

Tên kém:

~~~text
"insertOrder"
"runSql"
"setupCase3"
"callKafka"
"databaseReady"
~~~

Tên state rõ giúp người review hiểu consumer cần điều kiện nào, đồng thời cho phép provider thay đổi cách chuẩn bị dữ liệu mà không làm lộ schema nội bộ.

### 3.3. Một state không nên phụ thuộc test khác

Không nên để state A tạo một customer, rồi state B giả định customer đó đã tồn tại vì test A chạy trước. Pact verifier có thể chạy interaction theo thứ tự khác hoặc song song tùy cấu hình. Mỗi state cần chuẩn bị đầy đủ **tiền điều kiện riêng của interaction**.

Nếu nhiều interaction cần cùng một customer, mỗi interaction nên có fixture có thể tái tạo hoặc dùng immutable seed trong database riêng. Không chia sẻ mutable singleton object giữa các test.

## 4. Cô lập database: từ schema riêng đến container riêng

Có nhiều mức isolation; chọn mức phù hợp với rủi ro và thời gian chạy.

| Mức | Ví dụ | Ưu điểm | Giới hạn |
|---|---|---|---|
| Transaction rollback | Mỗi test trong transaction riêng | Nhanh, ít tài nguyên | Không luôn cô lập được server thread/async worker |
| Schema riêng | Schema theo test run trong cùng DB instance | Tách namespace dữ liệu | Vẫn chia sẻ instance, config và quota |
| Database riêng | Database tạm cho mỗi job | Tách dữ liệu rõ hơn | Cần quyền tạo/xóa database |
| Container riêng | PostgreSQL Testcontainer cho suite/job | Version và lifecycle được kiểm soát | Tốn thời gian khởi động/tài nguyên |
| Instance ephemeral | DB tạm theo pipeline | Isolation mạnh | Cần hạ tầng cấp phát và cleanup |

### 4.1. Transaction rollback không phải lúc nào cũng đủ

Một test Spring dùng `@Transactional` có thể rollback thay đổi sau khi test kết thúc. Nhưng nếu Pact provider verification gửi HTTP request đến **Spring Boot server thật** trên một thread khác, request có thể không tham gia transaction test thread. Dữ liệu setup chưa commit có thể không nhìn thấy từ server; hoặc server commit side effect mà transaction test không rollback được.

Tương tự, message consumer xử lý bất đồng bộ có thể chạy sau khi test thread kết thúc. Transaction boundary của test không tự bao phủ mọi thread, connection hoặc process.

Vì vậy, khi provider verification chạy qua HTTP socket hoặc broker thật:

- Commit fixture trước khi verifier gửi request.
- Dùng database/schema riêng cho test run.
- Dọn dữ liệu theo namespace sau khi interaction/suite kết thúc.
- Không giả định rollback của test thread sẽ đảo ngược side effect ở worker khác.
- Nếu dùng in-memory web test cùng transaction, xác minh ranh giới transaction thực tế.

### 4.2. PostgreSQL với Testcontainers

Testcontainers giúp khởi động database có lifecycle riêng cho test. Ví dụ cấu trúc Spring Boot test:

~~~java
@Testcontainers
@SpringBootTest
class OrderProviderPactTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("contract_test")
            .withUsername("test")
            .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

Ví dụ dùng Testcontainers JUnit Jupiter và Spring Boot; cần dependency phù hợp và Docker/container runtime sẵn sàng trên máy/CI. Tag image cần được pin hoặc quản lý theo policy để build có thể tái tạo. Không dùng container password ví dụ này ở môi trường production.

Container có thể được chia sẻ cho nhiều test trong cùng suite để tiết kiệm thời gian, nhưng **không chia sẻ mutable data giữa test**. Reset schema/fixture hoặc tạo namespace riêng theo test.

### 4.3. Flyway/Liquibase migration phải chạy như production

Database test nên dùng schema migration thực tế của ứng dụng, thay vì tạo một schema đơn giản khác hẳn production. Điều này giúp provider code chạy trên cấu trúc gần đúng. Tuy nhiên, migration test vẫn không chứng minh rollout migration an toàn khi old/new application cùng chạy; đó là một bài kiểm thử riêng.

Nếu migration phụ thuộc extension, collation hoặc tính năng database cụ thể, dùng đúng loại database engine/version phù hợp. H2 không phải lúc nào cũng mô phỏng chính xác PostgreSQL hoặc MySQL.

## 5. Namespace dữ liệu cho CI chạy song song

Ngay cả khi dùng một database test instance chung, có thể giảm xung đột bằng namespace. Ví dụ mỗi job tạo prefix:

~~~text
contract-test/
  repository = order-service
  branch = feature/order-currency
  run = 1842
  attempt = 2
  namespace = ct-order-1842-2
~~~

ID dữ liệu:

~~~text
ct-order-1842-2-ORD-42
ct-order-1842-2-CUSTOMER-9
~~~

Namespace cần được áp dụng nhất quán vào:

- Database schema hoặc tenant key.
- Kafka topic/queue và consumer group.
- Redis key prefix.
- Object storage bucket/prefix.
- Fake server route/state.
- File tạm và report.
- Resource được tạo bởi provider state.

Không chỉ thêm prefix vào orderId rồi quên cache key hoặc queue. Một test có thể đọc nhầm cache entry hoặc message của run khác dù database đã cô lập.

### 5.1. Tạo namespace an toàn

Namespace có thể được tạo từ CI run ID và attempt, cộng với service/branch đã chuẩn hóa. Tránh dùng tên branch nguyên dạng làm identifier nếu có ký tự không hợp lệ hoặc dễ va chạm sau normalization. Có thể thêm một phần hash ngắn của branch/commit để phân biệt.

Không dùng một namespace cố định như `contract-test` cho tất cả job chạy đồng thời. Nếu có job retry, quyết định rõ retry có dùng lại namespace sau cleanup hay cấp namespace mới. Namespace mới thường giảm nguy cơ đọc lại dữ liệu cũ.

### 5.2. Cô lập theo tenant trong ứng dụng

Một số hệ thống multi-tenant có thể dùng tenant test riêng. Nhưng tenant chỉ là ranh giới isolation nếu mọi truy vấn, cache, event và storage đều áp dụng tenant context đúng. Một repository query bỏ quên tenant filter có thể làm lộ dữ liệu tenant khác.

Trong contract test, nên có assertion bảo đảm tenant context được truyền tới request/handler khi đó là một phần interface. Dữ liệu fixture phải thuộc đúng tenant test, không sử dụng tenant của khách hàng thật.

## 6. Cô lập message broker và event stream

Contract testing cho message cần đặc biệt chú ý vì queue/topic có thể chứa message tồn từ test trước.

Các rủi ro:

- Hai job cùng subscribe một consumer group nên chia nhau message.
- Test đọc được message cũ và pass sai.
- Một job purge queue làm mất message của job khác.
- Topic partition/key không được cô lập.
- Retry/DLQ làm message xuất hiện sau khi test đã kết thúc.
- Message được publish thật và kích hoạt consumer production.

Các cách giảm rủi ro:

1. Dùng broker/container riêng cho suite hoặc job khi cần kiểm tra transport.
2. Nếu chia sẻ broker test, tạo topic/queue và consumer group riêng theo namespace.
3. Dùng correlation ID hoặc event ID duy nhất cho từng interaction.
4. Đợi message theo điều kiện cụ thể, không đọc “message tiếp theo bất kỳ”.
5. Dọn topic/queue chỉ trong namespace do test sở hữu.
6. Tắt hoặc thay thế downstream consumers không thuộc phạm vi.
7. Không kết nối tới broker production.

### 6.1. Kafka Testcontainers

Một integration test có thể khởi động Kafka container và cấp bootstrap server động cho Spring:

~~~java
@Testcontainers
@SpringBootTest
class OrderEventPublisherTest {

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
~~~

Đây là ví dụ cấu trúc; chọn image và API Testcontainers phù hợp dependency version. Nếu chỉ kiểm tra message payload contract qua Pact MessageTestTarget, có thể không cần Kafka container. Chỉ thêm broker khi mục tiêu bao gồm producer adapter, topic, key, header hoặc delivery.

### 6.2. MessageTestTarget không thay thế transport isolation

Pact message provider verification có thể gọi method tạo payload trực tiếp. Nó giúp kiểm tra event factory/serializer nhưng không tự kiểm tra Kafka routing hoặc RabbitMQ exchange. Nếu test thêm một broker thật, phải tạo topic/queue riêng và đảm bảo message của test không đi vào consumer production.

## 7. Thay external services bằng test doubles có ranh giới

Provider có thể phụ thuộc payment gateway, email service, identity provider, address lookup hoặc một API bên thứ ba. Contract test của order API thường không cần gọi các hệ thống đó thật.

Chọn cách thay thế:

| Dependency | Test double gợi ý | Điều vẫn cần kiểm tra riêng |
|---|---|---|
| Payment gateway | Stub HTTP server/WireMock hoặc fake adapter | Contract với gateway và payment flow |
| Email/SMS | Fake sender ghi message vào test sink | Template, delivery integration |
| Identity provider | Token test/signed fixture trong sandbox | Authentication/authorization end-to-end |
| Address lookup | Stub response cố định | Mapping và fallback |
| Object storage | Local emulator/container hoặc fake client | Permission, lifecycle, cloud integration |
| Clock | Clock bean cố định | Scheduler/time behavior thực tế |
| Feature flag | Test configuration rõ ràng | Config rollout và flag service |

Một test double cần **hành vi xác định và fail khi request ngoài dự kiến**. Stub server trả 200 cho mọi URL có thể che việc provider gọi nhầm endpoint hoặc gửi sai body. Hãy khai báo expected request và verify số lần gọi.

### 7.1. WireMock cho dependency HTTP bên ngoài

Ví dụ khái niệm:

~~~java
stubFor(get(urlEqualTo("/payments/PAY-7"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"paymentId":"PAY-7","status":"SETTLED"}
        """)));
~~~

WireMock stub ở đây mô phỏng payment service mà order-service phụ thuộc. Nó **không phải Pact provider mock server** của consumer test; hai công cụ có thể có vai trò khác nhau trong suite. Khi dùng stub, hãy verify request và không cho phép kết nối ra endpoint production nếu test cố gọi nhầm.

### 7.2. Fake clock thay vì đợi thời gian thật

Nếu response chứa expiration hoặc logic phụ thuộc ngày, inject `Clock`:

~~~java
@Configuration
class ContractTestClockConfiguration {

    @Bean
    @Primary
    Clock contractTestClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T10:00:00Z"),
            ZoneOffset.UTC
        );
    }
}
~~~

Điều này giúp timestamp có thể tái tạo. Nếu consumer chỉ cần ISO timestamp hợp lệ, Pact matcher nên kiểm tra định dạng thay vì khóa một timestamp tuyệt đối. Nếu test kiểm tra semantics hết hạn, fixed clock cho phép tạo thời điểm trước/sau ranh giới một cách rõ ràng.

## 8. Tách provider contract test khỏi môi trường staging/production

Provider verification cần chạy implementation với fixture được kiểm soát. Không nên cấu hình provider test gọi vào staging URL hoặc production URL chỉ vì endpoint đã có sẵn.

Một cấu hình test có thể dùng profile riêng:

~~~yaml
# application-contract-test.yml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/contract_test
  jpa:
    hibernate:
      ddl-auto: validate

app:
  payment:
    base-url: http://localhost:9091
  notifications:
    enabled: false
~~~

Đây là cấu hình minh họa. Trong thực tế, Testcontainers có thể cấp URL/port động và `DynamicPropertySource` ghi đè property. Các adapter ngoài phạm vi được trỏ tới fake server; side effect như gửi email được tắt hoặc ghi vào sink.

**Không dùng profile contract test nhưng vẫn nạp secret production.** Profile chỉ là cấu hình; nó không tự bảo đảm an toàn nếu biến môi trường hoặc default URL vẫn trỏ ra production.

### 8.1. Chặn kết nối ngoài ngoài ý muốn

Một số biện pháp hữu ích:

- Test environment chỉ cho outbound network tới container/test doubles đã khai báo.
- Dùng allowlist hostname/port cho test process.
- Cấu hình base URL test qua dependency injection, không hard-code production endpoint.
- Kiểm tra startup log để xác nhận profile và endpoint đang dùng.
- Dùng fake credentials không có quyền truy cập production.
- Nếu test cần sandbox bên thứ ba, dùng account và endpoint sandbox riêng, không phải production.

Network restriction là lớp phòng vệ bổ sung. Test double và configuration vẫn phải rõ ràng để người đọc biết response nào đang được xác minh.

## 9. Không để Pact artifact và log chứa dữ liệu thật

Pact artifact được publish lên Broker để nhiều nhóm đọc. Vì vậy, nội dung ví dụ trong consumer test có thể lan rộng hơn phạm vi repo ban đầu.

Không đưa vào Pact:

- Tên, email, số điện thoại hoặc địa chỉ của khách hàng thật.
- Access token, refresh token, cookie hoặc API key.
- Số thẻ, tài khoản ngân hàng, payment reference thật.
- Nội dung message riêng tư hoặc dữ liệu nhạy cảm.
- Header chứa session/authorization thật.
- URL nội bộ có credential trong query string.

Dùng giá trị giả có hình dạng phù hợp:

~~~http
Authorization: Bearer test-token-not-valid-outside-suite
X-Correlation-ID: ct-run-1842-ORD-42
~~~

Nếu contract cần kiểm tra header authorization, dùng token test hoặc matcher phù hợp để không lưu secret. Không dùng exact token production làm expected value.

### 9.1. Log và test report

Một test fail có thể in toàn bộ request/response body. Cần kiểm soát log sanitization, đặc biệt khi contract test chạy trên CI có log lưu lâu hoặc hiển thị cho nhiều người. Pact mismatch report cần đủ thông tin để debug nhưng không nên chứa dữ liệu nhạy cảm.

Pact Broker cần được bảo vệ bằng authentication và quyền truy cập participant phù hợp. Artifact là tài liệu giao tiếp giữa các nhóm; nó không phải nơi lưu secrets.

## 10. Dọn dẹp tài nguyên sau test

Mỗi tài nguyên test cần có owner và lifecycle:

| Tài nguyên | Cách tạo | Cách dọn |
|---|---|---|
| Test database/container | Suite setup | Container stop/remove sau suite |
| Schema/tenant | Setup theo run | Drop đúng namespace khi kết thúc |
| Kafka topic/queue | Provision theo run | Xóa topic/queue thuộc namespace |
| Redis keys | Prefix theo run | Delete theo prefix, không flush toàn instance |
| Object storage | Bucket/prefix test | Xóa objects trong prefix |
| Temp files | Thư mục riêng | Xóa thư mục của run |
| WireMock mappings | Test setup | Reset mappings trong server riêng |
| Test accounts | Synthetic identity | Disable/delete theo policy |
| Pact artifact | Consumer build output | Quản lý bằng build lifecycle; Broker retention riêng |

**Không dùng lệnh global như FLUSHALL hoặc purge toàn bộ queue** trên môi trường chia sẻ. Chỉ dọn tài nguyên mà job sở hữu. Nếu suite fail giữa chừng, cleanup vẫn cần chạy trong finally/teardown hoặc cơ chế CI janitor theo TTL.

### 10.1. TTL và janitor cho tài nguyên bị bỏ quên

Container hoặc schema có thể tồn tại nếu runner bị kill trước teardown. Có thể gắn label/tag chứa owner, build ID và thời điểm hết hạn. Một cleanup job định kỳ chỉ xóa tài nguyên test đã quá TTL và được xác định rõ owner. Không để janitor xóa database hoặc topic không có nhãn test.

## 11. Chạy contract tests song song mà không đạp dữ liệu nhau

CI thường chạy nhiều module hoặc nhiều Pact interactions cùng lúc. Parallelism có ích nhưng chỉ an toàn khi state và tài nguyên không chia sẻ mutable data.

Ví dụ hai job:

~~~text
Job A: order-service build 1842
  namespace ct-order-1842
  database schema ct_1842
  Kafka topic ct_orders_1842

Job B: order-service build 1843
  namespace ct-order-1843
  database schema ct_1843
  Kafka topic ct_orders_1843
~~~

Các nguyên tắc:

1. ID dữ liệu không trùng giữa job.
2. State handler không dựa vào thứ tự interaction.
3. Cache và queue cũng có namespace.
4. Cleanup chỉ xóa namespace của job.
5. Test không dùng static mutable singleton để chuyển state.
6. External fake server có port động hoặc instance riêng.
7. Test report và Pact artifact được lưu theo build version.

Nếu không thể cô lập một dependency, giới hạn parallelism ở đúng suite cần thiết và ghi rõ lý do. Không nên khóa toàn bộ CI chỉ vì một test đang dùng tài nguyên global; hãy tìm ranh giới chia sẻ và cô lập nó.

### 11.1. Cổng động tránh xung đột port

Provider HTTP verification có thể khởi động Spring Boot với random port và cấu hình Pact target bằng port thực tế. Điều này tránh nhiều job cùng bind `8080`. Nhưng random port chỉ cô lập socket HTTP; nó **không cô lập database, broker, cache hoặc file system**.

## 12. Provider state và dữ liệu reactive/asynchronous

Trong Spring WebFlux hoặc message-driven service, setup dữ liệu có thể bất đồng bộ. Một provider state method tạo `Mono<Void>` nhưng không subscribe thì thao tác có thể chưa thực thi:

~~~java
@State("order ORD-42 is paid")
void paidOrder() {
    fixture.createPaidOrder("ORD-42"); // trả Mono<Void>
}
~~~

Nếu API callback của integration yêu cầu handler đồng bộ và không tự subscribe publisher, verifier có thể gửi request trước khi dữ liệu được lưu.

Trong test setup thread, có thể chờ completion theo cách phù hợp:

~~~java
@State("order ORD-42 is paid")
void paidOrder() {
    fixture.createPaidOrder("ORD-42")
        .block(Duration.ofSeconds(5));
}
~~~

Đây chỉ là minh họa. Không block trên Reactor event-loop của ứng dụng production. Cần xác minh Pact JVM version đang dùng hỗ trợ kiểu state callback nào; đừng giả định method trả Mono sẽ được framework tự chờ nếu API không quy định.

Với message consumer chạy bất đồng bộ, cần đợi điều kiện cụ thể như event ID đã được xử lý, thay vì sleep cố định một khoảng thời gian. Polling có timeout và assertion rõ thường ổn định hơn sleep tùy ý.

## 13. Dữ liệu nhạy cảm và quyền truy cập tối thiểu

Contract test cần credentials cho database test, broker test hoặc Pact Broker. Mỗi credential chỉ nên có quyền cần thiết:

- Database test account chỉ truy cập database/schema test.
- Kafka test principal chỉ tạo/đọc topic thuộc namespace test.
- Pact Broker token chỉ có quyền publish/verify cần thiết cho participant liên quan.
- Fake payment credentials không thể trừ tiền thật.
- Test cloud role không có quyền xóa bucket/queue production.
- Không dùng credential cá nhân của developer trong CI.

Nếu test environment vô tình nhận production credentials, cấu hình sai có thể tạo side effect thật. Có thể bổ sung startup guard: nếu profile là contract-test mà URL/host trỏ vào domain production hoặc account ID không phải test, ứng dụng dừng ngay. Guard phải dựa trên cấu hình đáng tin, không chỉ tìm chuỗi "prod" trong hostname.

## 14. Contract testing và test doubles: ranh giới nào được bảo vệ?

Không phải dependency nào cũng cần thật. Hãy chọn theo câu hỏi:

| Mục tiêu | Dùng gì? | Bằng chứng thu được |
|---|---|---|
| Consumer gửi đúng request theo Pact | Pact mock server + client production | Request consumer thực tế khớp pact |
| Provider trả đúng HTTP response | Provider verification trên Spring app + isolated fixture | Status/header/body thực khớp pact |
| Provider tạo đúng event payload | Pact message provider method dùng serializer thật | Message content khớp pact |
| Kafka publisher dùng đúng topic/key | Kafka test broker/container | Transport mapping thực tế |
| DB repository hoạt động với dialect thật | DB Testcontainer | Query/schema behavior trên engine tương ứng |
| Email adapter được gọi đúng | Fake mail sink | Side effect dự kiến được tạo |
| Payment gateway contract | Pact/SCC interaction riêng hoặc sandbox có kiểm soát | Tương thích với gateway |
| Toàn bộ hệ thống end-to-end | Environment integration có quản lý | Luồng xuyên nhiều thành phần, nhưng chi phí và phạm vi lớn hơn |

**Test double không làm contract test vô nghĩa.** Nó giúp tập trung vào boundary cần kiểm tra. Nhưng nếu thay thế chính thành phần nằm trong phạm vi muốn chứng minh, test có thể không còn đại diện. Ví dụ provider contract test muốn kiểm tra JSON serializer production nhưng lại mock serializer trả một DTO mẫu thì đã bỏ qua một rủi ro quan trọng.

## 15. Ví dụ thiết kế provider test hoàn chỉnh hơn

Giả sử order-service dùng Spring Boot, PostgreSQL và có HTTP endpoint. Test cần:

- Spring application context thật.
- Database riêng trong Testcontainers.
- Provider state tạo order tổng hợp.
- Pact verifier gửi HTTP tới random port.
- Không gọi email/payment thật.

Cấu trúc minh họa:

~~~java
@Provider("order-service")
@PactBroker
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("contract-test")
class OrderProviderContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.replaceWithPaidOrder(
            "ORD-42",
            125000L,
            "VND"
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là cấu trúc tích hợp minh họa; imports, dependency versions, Pact Broker selectors, authentication và publish-result properties cần cấu hình riêng theo Pact JVM version. `OrderFixture` phải tạo dữ liệu trong database container và có thể chạy lại. Profile `contract-test` cần trỏ email/payment tới fake adapter hoặc tắt side effects ngoài phạm vi.

Nếu database container được dùng cho nhiều interaction trong suite, state handler vẫn phải thiết lập lại bản ghi cần thiết. Không để interaction trước sửa trạng thái rồi interaction sau vô tình dựa vào thay đổi ấy.

## 16. Ví dụ consumer test dùng client thật và dữ liệu tổng hợp

Consumer `checkout-service` dùng WebClient để gọi order-service. Pact mock server mô phỏng provider, nhưng code client và DTO vẫn là của ứng dụng:

~~~java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    return builder
        .given("order TEST-ORD-42 is paid")
        .uponReceiving("a request for a paid order")
        .method("GET")
        .path("/v1/orders/TEST-ORD-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("orderId", "TEST-ORD-42")
            .stringValue("status", "PAID")
            .integerType("totalCents", 125000))
        .toPact();
}
~~~

Test nên gọi method client thật với base URL trỏ đến Pact mock server và assert DTO/business behavior. Không dùng URL provider staging/production. Dữ liệu ID giả giúp Pact artifact không chứa dữ liệu thật.

Nếu consumer cần test nhiều trường hợp, dùng matcher cho ID động và giá trị mẫu synthetic. Đừng đưa token production vào request headers trong Pact. Nếu cần xác minh auth header, dùng test token hoặc matcher kiểm tra presence/format.

## 17. Checklist nhận biết test đang phụ thuộc môi trường ngoài ý muốn

Dấu hiệu cảnh báo:

- Test chỉ pass khi chạy sau một test khác.
- Một ID cố định đã tồn tại trong database developer nhưng không tồn tại trên CI.
- Test cần VPN hoặc kết nối tới staging dù mục tiêu chỉ là contract provider.
- Cùng suite chạy đơn lẻ pass nhưng chạy song song fail.
- Queue có message cũ khiến assertion nhận nhầm.
- Test gửi email/SMS hoặc tạo payment thật.
- Test cần tài khoản có quyền admin production.
- Cleanup xóa dữ liệu ngoài namespace của test.
- Pact artifact hoặc log chứa email/token/ID thật.
- Build local và CI dùng database engine/configuration khác nhau.
- Test phụ thuộc thứ tự hoặc thời gian sleep cố định.
- Provider state handler chỉ mock response thay vì chuẩn bị dữ liệu qua đường xử lý muốn xác minh.

Khi gặp một dấu hiệu, xác định resource nào được chia sẻ, ai sở hữu nó, lifecycle của nó là gì và test thực sự cần boundary nào. Không chỉ tăng timeout hoặc retry cho đến khi flaky test “ít đỏ hơn”.

## 18. Checklist thiết kế môi trường contract testing

### Dữ liệu

- [ ] Dùng dữ liệu tổng hợp, không lấy trực tiếp dữ liệu production.
- [ ] Không lưu PII, payment data, token hoặc secret trong Pact artifacts/logs.
- [ ] Provider states mô tả điều kiện nghiệp vụ rõ ràng.
- [ ] Fixture tự chuẩn bị đầy đủ dữ liệu và idempotent.
- [ ] ID có namespace theo test run hoặc tài nguyên riêng.
- [ ] Không phụ thuộc thứ tự interaction/test.

### Hạ tầng

- [ ] Database test riêng, schema riêng hoặc container riêng.
- [ ] Broker test riêng hoặc topic/queue/consumer group theo namespace.
- [ ] Cache, storage, file và fake server cũng được cô lập.
- [ ] Port động cho server test chạy song song.
- [ ] External dependencies được thay bằng fake/stub/sandbox có kiểm soát.
- [ ] Network/credentials không cho test vô tình gọi production.

### Lifecycle và CI

- [ ] Mỗi tài nguyên có owner, setup, cleanup và TTL.
- [ ] Cleanup chỉ xóa namespace do test sở hữu.
- [ ] Retry/parallel job không dùng chung mutable state.
- [ ] Build metadata và Pact artifact gắn với version bất biến.
- [ ] Log/report được kiểm soát dữ liệu nhạy cảm.
- [ ] Test environment dùng version/config gần production ở những thành phần cần xác minh.
- [ ] Các test double không thay thế nhầm boundary đang được contract test bảo vệ.

## 19. Bài tập phân tích: hai provider verification chạy cùng lúc

CI chạy hai job của order-service:

~~~text
Job A:
  build = 1842
  orderId = ORD-42
  database = shared_test
  topic = order-events

Job B:
  build = 1843
  orderId = ORD-42
  database = shared_test
  topic = order-events
~~~

Job A chuẩn bị order ORD-42 ở trạng thái PAID. Job B chuẩn bị cùng order ở trạng thái CANCELLED. Cả hai verifier gọi GET cùng lúc. Một request có thể đọc trạng thái do job kia vừa ghi; message consumer cũng có thể đọc event không thuộc interaction của mình.

**Cách sửa:**

~~~text
Job A:
  namespace = ct-order-1842
  database/schema = ct_1842
  orderId = ct_1842-ORD-42
  topic = ct_order_events_1842

Job B:
  namespace = ct-order-1843
  database/schema = ct_1843
  orderId = ct_1843-ORD-42
  topic = ct_order_events_1843
~~~

Mỗi provider state chỉ ghi dữ liệu trong namespace của job. Message consumer chỉ đọc event có correlation ID thuộc run của mình. Cleanup xóa schema/topic đúng namespace. Nếu không thể cấp namespace cho topic, có thể dùng broker container riêng hoặc hạn chế song song ở suite đó.

Câu hỏi: nếu hai job có database schema riêng nhưng cùng dùng Redis key `order:ORD-42` thì đã đủ isolation chưa? **Chưa**. Cache vẫn là shared mutable dependency và có thể trả trạng thái sai. Isolation phải bao phủ toàn bộ đường dữ liệu mà provider đọc.

## 20. Tài liệu tham khảo để tra cứu theo công cụ

Các tài liệu sau giúp cấu hình test resources và hiểu phạm vi của từng thành phần; chọn hướng dẫn phù hợp version dự án:

- [Testcontainers for Java](https://java.testcontainers.org/)
- [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/)
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html)
- [Pact — Provider states](https://docs.pact.io/getting_started/provider_states)
- [Pact JVM — JUnit 5 provider](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker — Provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)

**Kết luận:** Contract test chỉ có giá trị khi có thể chạy lại trong một môi trường kiểm soát được. Dùng **synthetic data**, provider state tự chuẩn bị, database/broker riêng hoặc namespace theo build, test doubles cho dependency ngoài phạm vi và cleanup theo owner giúp tránh race condition cũng như side effect. Không dùng dữ liệu production hay credentials production làm fixture. Với Pact và Spring Cloud Contract, hãy kiểm tra đúng ranh giới cần bảo vệ: consumer client thật, provider implementation thật và serializer thật; những dependency còn lại được cô lập có chủ đích. Khi mỗi job có dữ liệu và tài nguyên riêng, verification trong CI sẽ ổn định, an toàn và có thể truy nguyên về đúng application version.

