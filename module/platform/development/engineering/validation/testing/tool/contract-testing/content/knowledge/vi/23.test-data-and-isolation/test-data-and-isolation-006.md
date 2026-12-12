# Tách lỗi hợp đồng khỏi lỗi mạng và tài nguyên ngoài

Một provider verification thất bại không phải lúc nào cũng có nghĩa API đã vi phạm hợp đồng. Test có thể không kết nối được provider, database test chưa sẵn sàng, container khởi động lỗi, token hết hạn hoặc một dịch vụ bên ngoài bị gián đoạn. Nếu gộp các tình huống này thành “Pact mismatch”, nhóm sẽ sửa nhầm implementation; nếu coi mọi lỗi kết nối là lỗi môi trường rồi bỏ qua, một breaking change thực sự có thể lọt qua cổng triển khai.

Trong contract testing, cần **phân loại đúng lớp lỗi trước khi kết luận**. Lỗi hợp đồng là bằng chứng request/response hoặc message thực tế không đáp ứng kỳ vọng đã công bố. Lỗi mạng và tài nguyên ngoài là những sự cố khiến interaction không thể được thực thi hoặc không có đủ điều kiện để đánh giá. Hai nhóm có thể xuất hiện cùng lúc, vì vậy log, provider state, test target và dependency setup phải đủ rõ để truy nguyên.

Bài thuộc chương **Dữ liệu và cô lập**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là thiết kế provider verification có thể tái lập, cô lập các dependency không thuộc phạm vi hợp đồng, nhận diện lỗi mạng/tài nguyên và bảo đảm kết quả PASS/FAIL trên Broker phản ánh đúng bằng chứng.

## 1. Hai câu hỏi khác nhau khi một contract test thất bại

Giả sử consumer order-service gọi provider inventory-service:

```http
GET /api/stock/SKU-42 HTTP/1.1
Accept: application/json
```

Pact mong đợi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Provider verification có thể gặp hai nhóm tình huống:

**Lỗi hợp đồng:** provider nhận request, xử lý interaction và trả HTTP 200, nhưng body thiếu availableQuantity, trả sai kiểu hoặc status không đúng. Đây là mismatch có thể so sánh với Pact.

**Lỗi thực thi/hạ tầng:** verifier không mở được socket tới provider, Spring Boot chưa bind port, database từ chối kết nối, provider state không chuẩn bị được hoặc dependency ngoài timeout trước khi endpoint tạo response. Lúc này chưa có response nghiệp vụ đủ tin cậy để kết luận contract mismatch.

| Quan sát | Phân loại ban đầu | Có thể kết luận contract FAIL? |
|---|---|---|
| HTTP 200, body thiếu field Pact yêu cầu | Response mismatch | Có |
| HTTP 200, field có kiểu khác matcher | Response mismatch | Có |
| HTTP 404 từ provider trong khi Pact yêu cầu 200 | Có response nhưng sai status/route hoặc state | Có mismatch; cần xem request và state |
| Connection refused tới provider target | Lỗi kết nối/test lifecycle | Chưa |
| DNS lookup Broker thất bại trước khi tải Pact | Lỗi truy cập nguồn hợp đồng | Chưa |
| Provider state không kết nối được database | Lỗi setup fixture/dependency | Chưa có bằng chứng response contract |
| Provider trả 500 do dependency timeout | Có response HTTP nhưng nguyên nhân bên trong chưa rõ | Cần phân loại; không tự động coi là mismatch logic |
| Broker không nhận được publish result | Lỗi công bố bằng chứng | Verification có thể đã chạy, nhưng Broker chưa có result |

Điểm quan trọng: **một test process exit code khác 0 không tự giải thích nguyên nhân**. Cần xem giai đoạn thất bại, request đã được gửi chưa, provider có trả response chưa và response có được verifier so sánh hay không.

## 2. Vòng đời provider verification và các ranh giới lỗi

Một provider verification thường có các giai đoạn:

1. Kết nối Pact Broker hoặc đọc Pact từ nguồn đã chọn.
2. Nạp các Pact/interaction cần xác minh.
3. Khởi động Spring Boot hoặc chuẩn bị provider target.
4. Chuẩn bị provider state và dữ liệu test.
5. Gửi request HTTP hoặc gọi message producer theo interaction.
6. Nhận response/message thực tế.
7. So khớp status, headers, body, metadata và matching rules.
8. Thu thập kết quả và publish verification result lên Broker.

```mermaid
flowchart TD
    A[Load Pact] --> B[Start provider target]
    B --> C[Prepare provider state]
    C --> D[Execute interaction]
    D --> E[Receive response/message]
    E --> F[Compare with contract]
    F --> G[Publish verification result]
    A -->|Broker/network error| X[Infrastructure or source error]
    B -->|Port/startup error| X
    C -->|Fixture/database error| X
    D -->|Connection/dependency error| X
    F -->|Mismatch| Y[Contract verification failure]
    G -->|Publish/auth/network error| Z[Evidence publication failure]
```

Mỗi giai đoạn có một loại bằng chứng riêng:

| Giai đoạn | Bằng chứng nên thu thập | Ví dụ lỗi |
|---|---|---|
| Load Pact | Broker URL, HTTP status, selector, Pact identity | 401, 403, timeout, DNS |
| Start target | Host, port, readiness state, startup log | Port chưa mở, context failed |
| Provider state | State name, fixture ID, DB readiness, transaction | DB unavailable, fixture setup exception |
| Execute interaction | Request method/path, correlation ID, socket/HTTP trace | Connection reset, timeout |
| Compare | Actual status/headers/body và mismatch report | Missing field, wrong status, type mismatch |
| Publish result | Provider version, Broker endpoint, publish response | Token thiếu quyền, network failure |

Một test có thể gặp nhiều lỗi nối tiếp. Ví dụ database không sẵn sàng khiến provider state fail; nếu test harness vẫn cố gửi request, provider trả 500. Khi đó không nên chỉ đọc dòng mismatch cuối cùng mà bỏ qua lỗi setup đầu tiên.

## 3. Nguyên tắc cô lập: giữ thật boundary đang kiểm tra

Cô lập không có nghĩa là mock tất cả mọi thứ. Cần quyết định **boundary nào là đối tượng của contract test** và boundary nào chỉ là dependency hỗ trợ.

Trong Pact provider verification cho HTTP:

- Giữ **Spring controller, routing, serialization, validation và service behavior thuộc phạm vi contract** là thật.
- Dùng provider state để chuẩn bị dữ liệu xác định.
- Có thể thay thế hệ thống ngoài như payment gateway, email provider, geocoding API hoặc fraud service bằng fake/stub có kiểm soát nếu chúng không phải boundary đang xác minh.
- Không mock controller hoặc serializer rồi kết luận endpoint thật đáp ứng Pact.
- Nếu contract trực tiếp bao gồm tương tác với một dependency khác, cần xác định dependency đó thuộc phạm vi test hay phải có test riêng.

Ví dụ inventory-service trả số lượng tồn kho từ database. Nếu Pact đang xác minh API tồn kho, có thể dùng database test thật hoặc repository fixture phù hợp để giữ đường đi từ HTTP tới logic và persistence mà dự án muốn kiểm chứng. Nhưng nếu service còn gọi một API định giá không liên quan, có thể stub API định giá để tránh phụ thuộc mạng ngoài.

### Bảng quyết định giữ thật hay thay thế

| Thành phần | Cách xử lý thường phù hợp | Lý do |
|---|---|---|
| HTTP endpoint đang được Pact xác minh | Giữ thật | Đây là boundary cần bằng chứng |
| Controller và JSON serialization | Giữ thật | Sai route/DTO/serializer là lỗi hợp đồng thực |
| Provider state handler | Chạy thật, fixture xác định | Phải dựng đúng tiền điều kiện |
| Repository/database | Test DB hoặc container nếu nằm trong đường đi cần xác minh | Kiểm tra mapping/query và dữ liệu |
| Payment/email bên thứ ba không thuộc contract | Fake/stub | Tránh mạng ngoài và side effect |
| Broker dùng để tải/publish Pact | Broker thật hoặc nguồn được cấu hình | Cần bằng chứng đúng Pact/version |
| Kafka broker nếu message contract kiểm tra producer/consumer boundary | Container/test broker phù hợp | Kiểm tra protocol/serialization thực |
| DNS, internet, production endpoint | Không phụ thuộc trong test thường quy | Tính không ổn định và rủi ro dữ liệu |

Một fake dependency chỉ có giá trị nếu nó mô phỏng đúng phần hợp đồng nội bộ mà provider cần. Nếu fake trả dữ liệu quá lý tưởng hoặc không có failure behavior cần thiết, business/integration tests riêng vẫn phải kiểm tra các trường hợp đó.

## 4. Phân biệt ba target: Broker, provider và dependency

Một nguyên nhân gây chẩn đoán sai là gọi chung mọi URL là “Pact endpoint”.

| Target | Dùng để làm gì? | Ví dụ | Nếu lỗi |
|---|---|---|---|
| Pact Broker | Tải Pact và publish verification result | https://broker.example.test | Lỗi source/evidence |
| Provider target | Nơi verifier gửi HTTP request theo Pact | http://localhost:49152 | Lỗi target hoặc provider |
| External dependency | Thành phần provider gọi khi xử lý request | DB, pricing API, Kafka | Lỗi dependency/fixture/runtime |

Một cấu hình Spring Boot test có thể dùng cổng ngẫu nhiên:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }
}
```

Ví dụ minh họa Pact JVM JUnit 5. Broker URL được cấu hình riêng cho Pact loader; nó không phải target mà verifier gửi GET /api/stock/SKU-42.

Nếu Broker truy cập được nhưng provider port chưa mở, lỗi nằm ở provider lifecycle. Nếu provider chạy tốt nhưng Broker không publish được result, test verification có thể đã hoàn thành nhưng evidence trên Broker chưa được cập nhật. Hai tình huống cần xử lý khác nhau.

## 5. Dùng provider state để cô lập dữ liệu

Provider state mô tả tiền điều kiện nghiệp vụ của một interaction, ví dụ:

- SKU-42 exists with 5 available units
- SKU-99 is out of stock
- customer cus-42 has no delivery preference

Trong Pact JVM JUnit 5, provider state có thể được xử lý bằng @State:

```java
@State("SKU-42 exists with 5 available units")
void stockAvailable() {
    inventoryFixtures.reset();
    inventoryFixtures.createStock("SKU-42", 5);
}
```

Đây là ví dụ khái niệm; inventoryFixtures là helper của dự án. State phải:

1. Dọn dữ liệu do interaction trước để lại.
2. Tạo dữ liệu với ID xác định hoặc namespace riêng.
3. Commit dữ liệu nếu request HTTP chạy ở thread khác.
4. Không phụ thuộc thứ tự interaction.
5. Dọn tài nguyên sau test khi cần.
6. Trả lỗi rõ nếu fixture không tạo được.

Nếu provider state cần database, readiness của database phải được kiểm tra trước khi tạo fixture. Đừng bắt lỗi kết nối rồi tiếp tục với dữ liệu cũ; kết quả verification khi đó không còn đáng tin.

### Phân biệt state setup với assertion

Provider state chỉ chuẩn bị tiền điều kiện. Nó không chứng minh provider trả đúng response. Verifier vẫn phải gửi request tới ứng dụng thật và so sánh response với Pact.

Một state method hoàn tất không đồng nghĩa interaction PASS. Ngược lại, nếu state method thất bại vì database timeout, chưa thể kết luận response contract mismatch.

## 6. Cô lập database: embedded, container hay fake repository?

Chọn chiến lược database theo mục tiêu bằng chứng.

### Embedded/in-memory database

Phù hợp khi schema/query được hỗ trợ và hành vi cần kiểm tra tương thích với database đó. Nó khởi động nhanh, nhưng có thể khác PostgreSQL/MySQL về kiểu dữ liệu, transaction, locking, collation, JSON operators hoặc SQL dialect.

Không nên dùng H2 để kết luận một query PostgreSQL-specific hoạt động giống production nếu chưa có bằng chứng tương đương.

### Testcontainers hoặc database container

Phù hợp khi provider behavior phụ thuộc vào engine thật, migration, constraint, transaction hoặc query cụ thể. Container hóa giúp môi trường có thể tái lập và giảm phụ thuộc vào database chia sẻ.

Cần kiểm tra readiness, healthcheck, migration completion và port mapping trước khi chạy provider state. Container process tồn tại chưa chắc database đã nhận kết nối.

### Fake repository/in-memory adapter

Phù hợp khi contract test chủ yếu kiểm tra HTTP serialization/routing và persistence không phải rủi ro cần xác minh trong test đó. Tuy nhiên, fake repository không kiểm tra SQL, transaction hoặc mapping thật.

### Bảng lựa chọn

| Mục tiêu | Chiến lược | Giới hạn cần ghi nhận |
|---|---|---|
| Kiểm tra route, DTO, status và serialization | Fake adapter hoặc in-memory | Không chứng minh persistence thật |
| Kiểm tra repository query quan trọng | Test DB cùng engine/container | Tốn thời gian khởi động |
| Kiểm tra migration và constraint | Database container đúng engine | Cần readiness/migration lifecycle |
| Kiểm tra business service độc lập | Fake repository | Không kiểm tra HTTP boundary |
| Kiểm tra toàn bộ đường HTTP tới database | Spring Boot + DB container | Cần fixture, cleanup và timeout rõ |

Có thể chia provider verification thành các lớp test khác nhau nếu một suite đầy đủ quá chậm. Nhưng suite được dùng làm cổng contract phải chạy trên đường đi đủ thật để kiểm tra điều consumer phụ thuộc.

## 7. Cô lập HTTP dependency ngoài bằng WireMock hoặc MockWebServer

Giả sử inventory-service gọi pricing-service để bổ sung giá vào response. Pact đang xác minh response của inventory-service, nhưng pricing API không phải provider boundary của Pact này.

Có thể khởi chạy mock HTTP server trong test và cấu hình base URL của pricing client trỏ đến server đó. Test có thể thiết lập response xác định:

```json
{
  "sku": "SKU-42",
  "unitPrice": 125000,
  "currency": "VND"
}
```

Khi provider nhận request tồn kho, pricing client gọi mock server. Mock server trả dữ liệu đã định nghĩa; verifier chỉ quan sát response cuối của inventory-service.

Cách làm này giúp tránh:

- Phụ thuộc internet hoặc DNS bên ngoài.
- Dữ liệu thay đổi từ hệ thống pricing thật.
- Rate limit hoặc credential production.
- Side effect ngoài ý muốn.
- Timeout khó tái lập.

Tuy nhiên, nếu lỗi mapping từ pricing response sang inventory-service là rủi ro cần kiểm tra, hãy giữ client adapter và mapping thật; chỉ stub HTTP peer. Đừng mock chính PricingClient ở mức method nếu mục tiêu là xác minh URL, headers, serialization hoặc cách ứng dụng xử lý response HTTP.

### Ví dụ cấu hình base URL động

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @DynamicPropertySource
    static void externalServiceProperties(DynamicPropertyRegistry registry) {
        registry.add("pricing.base-url", () -> "http://localhost:9099");
    }
}
```

Địa chỉ 9099 chỉ là minh họa; trong test thực tế nên lấy URL/port do mock server cấp phát động. Với JUnit 5, có thể dùng lifecycle extension để khởi động và dừng server trong phạm vi test.

Cần tránh để ứng dụng vô tình gọi URL production khi mock server chưa khởi động. Hãy cấu hình test profile rõ ràng và fail fast nếu base URL test không được thiết lập.

## 8. Phân biệt lỗi mạng với response mismatch

Lỗi mạng thường xuất hiện trước khi có HTTP response có thể so sánh. Các biểu hiện thường gặp:

- Connection refused: không có process lắng nghe tại host/port.
- Connection timeout: không thiết lập được kết nối trong thời hạn.
- Read timeout: đã kết nối nhưng không nhận response kịp.
- Connection reset: kết nối bị đóng bất ngờ.
- DNS resolution failure: hostname không phân giải được.
- TLS handshake failure: không thiết lập được phiên TLS.
- HTTP 502/503 từ proxy/gateway: có HTTP response, nhưng có thể là lỗi trung gian chứ không phải response nghiệp vụ của provider.

Trong khi đó, response mismatch có thể bao gồm:

- Status thực tế khác status kỳ vọng.
- Header Content-Type sai hoặc thiếu.
- Body thiếu key hoặc có kiểu dữ liệu khác.
- Giá trị không khớp matcher.
- Response body không hợp lệ JSON.
- Message metadata hoặc payload không đáp ứng Pact.

### Ma trận chẩn đoán

| Dấu hiệu trong log | Kiểm tra đầu tiên | Cách phân loại |
|---|---|---|
| Connection refused | Provider đã start và bind đúng port chưa? | Lifecycle/target |
| UnknownHostException | DNS, hostname và network namespace | Network |
| SocketTimeoutException | Provider treo hay dependency chậm? | Runtime/dependency; cần trace |
| TLS certificate error | Truststore, hostname, certificate chain | TLS/config |
| HTTP 200 nhưng field thiếu | DTO/mapper/serializer | Contract mismatch |
| HTTP 400 thay vì 200 | Validation, request mapping, provider state | Contract mismatch nếu Pact yêu cầu 200 |
| HTTP 500 | Exception phía provider hoặc dependency | Điều tra nguyên nhân; response có thể mismatch nhưng root cause cần phân biệt |
| HTTP 502/503 | Gateway/proxy hoặc service availability | Hạ tầng/trung gian trước tiên |
| Broker HTTP 401/403 | Token và quyền truy cập Broker | Source/publish auth |
| Broker timeout khi publish | Network và Broker availability | Evidence publication |

Không phân loại chỉ bằng status code. Ví dụ HTTP 500 là response mà verifier có thể so với Pact và báo mismatch, nhưng root cause có thể là DB unavailable chứ không phải logic contract. Cần giữ cả hai thông tin: **kết quả so khớp** và **nguyên nhân thực thi**.

## 9. Khi provider trả 500 vì dependency ngoài bị lỗi

Giả sử Pact yêu cầu GET /api/stock/SKU-42 trả 200. Provider gọi một service kiểm tra quyền truy cập kho; service đó timeout. Controller bắt exception chung và trả 500.

Verifier thấy status 500 thay vì 200, do đó interaction không đáp ứng Pact. Nhưng sửa response thành 200 trong controller không phải cách xử lý đúng nếu dependency thiết yếu không sẵn sàng.

Quy trình chẩn đoán:

1. Kiểm tra provider target đã nhận request chưa.
2. Dùng correlation ID để tìm log cùng request trong Spring Boot.
3. Xem stack trace và outbound HTTP/database trace.
4. Xác định dependency đó có thuộc phạm vi contract đang xác minh không.
5. Nếu dependency chỉ là điều kiện hỗ trợ, stub/fake nó với response xác định và chạy lại.
6. Nếu dependency là boundary phải kiểm tra, dùng container/test environment phù hợp và readiness thật.
7. Chỉ kết luận contract mismatch về implementation khi test đã có điều kiện thực thi hợp lệ.

Nếu dependency ngoài đang outage trong production, đó có thể là một rủi ro availability cần test riêng. Contract test không nên biến thành bài kiểm tra uptime của internet hoặc một nhà cung cấp bên ngoài.

## 10. Readiness khác với process đã khởi động

Một ứng dụng Spring Boot có thể đã tạo process nhưng chưa sẵn sàng phục vụ request. Database container có thể đang chạy nhưng chưa hoàn tất recovery hoặc migration.

Một test harness tốt nên chờ **readiness condition**, không chỉ chờ một khoảng sleep cố định.

Ví dụ, trong Spring Boot có thể dùng health endpoint hoặc kiểm tra port và một điều kiện readiness nội bộ phù hợp. Với Testcontainers, chờ healthcheck/log strategy hoặc thử kết nối có giới hạn trước khi chạy provider state.

Không nên dùng Thread.sleep(10000) rồi giả định mọi dependency đã sẵn sàng. Trên máy chậm, 10 giây có thể không đủ; trên máy nhanh, phần lớn thời gian bị lãng phí.

Thay vào đó, chờ theo điều kiện với timeout hữu hạn:

- Provider HTTP endpoint trả trạng thái readiness mong đợi.
- Database chấp nhận kết nối và query đơn giản.
- Migration đã hoàn tất.
- Mock server đang lắng nghe.
- Broker truy cập được nếu suite cần tải/publish Pact.

Nếu readiness timeout, báo rõ dependency nào chưa sẵn sàng. Không chạy interaction và không publish một kết quả FAIL giả do fixture chưa được dựng.

## 11. Testcontainers: cô lập tài nguyên ngoài theo vòng đời test

Testcontainers hữu ích khi cần database, Kafka hoặc một service phụ trợ thật trong môi trường test. Ví dụ với PostgreSQL:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderTest {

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

Đây là khung minh họa; cần dependency Testcontainers, driver, cấu hình Spring và cách khởi tạo schema/migration phù hợp. Pin image version rõ ràng thay vì dùng tag thay đổi tùy thời điểm.

### Các lỗi thường gặp với container

- Docker daemon không sẵn sàng hoặc runner không có quyền truy cập.
- Image pull bị chặn hoặc registry rate limit.
- Container start nhưng healthcheck chưa đạt.
- Port mapping thay đổi nhưng ứng dụng vẫn dùng port mặc định.
- Database start trước khi migration hoàn tất.
- Test dùng container tĩnh giữa nhiều test nhưng không reset dữ liệu.
- Cleanup không chạy khi job bị hủy, để lại tài nguyên chiếm chỗ.

Phân loại các lỗi này là lỗi môi trường test/container lifecycle. Nếu container đã sẵn sàng, query chạy được và provider trả body sai, khi đó mới điều tra contract mismatch.

## 12. Cô lập Kafka và message broker

Với message Pact, provider có thể phải tạo message từ producer code để verifier so payload và metadata. Nếu producer publish lên Kafka thật dùng chung, test có thể bị nhiễu bởi consumer group, topic cũ, message từ test khác hoặc offset không xác định.

Có thể dùng Kafka container hoặc broker test riêng, với topic/namespace được tạo theo test run.

Các nguyên tắc:

- Topic test không dùng chung với production hoặc môi trường staging.
- Message key và correlation ID riêng cho interaction.
- Reset topic/consumer offset hoặc dùng topic mới cho từng test run.
- Chờ broker readiness và metadata propagation trước khi publish.
- Giữ serializer, header mapping và producer adapter thật nếu đó là boundary cần xác minh.
- Stub các dịch vụ ngoài producer không liên quan để tránh phụ thuộc mạng.

### Phân biệt lỗi message contract và lỗi broker

| Dấu hiệu | Phân loại |
|---|---|
| Producer không kết nối được Kafka | Broker/network |
| Topic chưa tồn tại hoặc ACL từ chối | Hạ tầng/config |
| Message được tạo nhưng payload thiếu field Pact yêu cầu | Contract mismatch |
| Header/metadata sai | Contract mismatch |
| Verifier không lấy được message do timeout | Có thể là broker, producer hoặc test synchronization; cần trace |
| Message cũ từ test trước bị đọc | Data isolation/offset |
| Serialization exception trước khi publish | Runtime/serializer; có thể là implementation issue nhưng chưa có message để compare |

Một message contract PASS không chứng minh Kafka cluster production có đủ partition, replication hoặc retention. Những đặc tính hạ tầng đó cần integration/operational tests riêng.

## 13. Phân biệt lỗi Broker tải Pact với lỗi provider target

Pact Broker nằm trong đường điều phối test nhưng không nằm trong đường request nghiệp vụ.

**Lỗi tải Pact:**

- URL Broker sai.
- Token hết hạn hoặc thiếu quyền.
- TLS/DNS/network không truy cập được.
- Selector không tìm thấy Pact cần thiết.
- Broker trả lỗi khi tải nội dung.

**Lỗi provider target:**

- Spring Boot không khởi động.
- Cổng ngẫu nhiên không được truyền đúng vào HttpTestTarget.
- Ứng dụng chỉ bind vào interface khác.
- Request path/base path sai.
- Target bị đóng trước khi test hoàn tất.

**Lỗi publish result:**

- Provider verification đã chạy nhưng token chỉ có quyền đọc.
- Provider version thiếu hoặc không khớp artifact.
- Broker URL publish khác URL được truy vấn bởi deployment gate.
- Network lỗi sau khi verifier đã hoàn tất.

Không nên xử lý cả ba bằng một retry duy nhất. Retry Broker access không sửa provider port; restart Spring Boot không sửa token publish. Hãy retry đúng lớp lỗi, có giới hạn và log rõ.

## 14. Dùng log, correlation ID và report để xác định root cause

Một report hữu ích cần cho phép nối một Pact interaction với log provider và dependency.

Nên ghi:

- Consumer name/version và Pact identity.
- Provider name/version.
- Interaction description.
- Provider state name.
- Test run ID và correlation ID.
- HTTP method/path; không log secret hoặc payload nhạy cảm.
- Provider target host/port.
- Request/response status và content type.
- Mismatch path, ví dụ $.availableQuantity.
- Outbound dependency host/service name (không ghi credential).
- Thời gian chờ, số lần retry và exception class.
- Kết quả publish lên Broker.

Ví dụ log có cấu trúc:

```text
testRun=run-204
provider=inventory-service
providerVersion=inv-7f31
consumer=order-service
consumerVersion=ord-a91c
interaction="available stock for SKU-42"
state="SKU-42 exists with 5 units"
correlationId=contract-run-204-01
target=http://localhost:49152
httpStatus=200
mismatchPath=$.availableQuantity
mismatch="expected integer field was missing"
```

Đây là log minh họa. Trong production-like tests, cần che dữ liệu cá nhân, token, authorization header và các trường nhạy cảm. Không lưu toàn bộ body vào log nếu payload có bí mật.

### Dấu hiệu quyết định

- Có correlation ID và HTTP response từ provider: có thể đi sâu vào response/contract comparison.
- Không có request tới provider: kiểm tra loader, lifecycle và target.
- Có request nhưng provider không vào controller: kiểm tra network mapping, gateway/filter hoặc routing.
- Có request tới controller nhưng exception trước response: kiểm tra provider state và dependency.
- Có response nhưng mismatch report nêu JSON path: kiểm tra serializer/DTO/implementation.
- Test PASS nhưng Broker không có result: kiểm tra publish step riêng.

## 15. Khi nào nên dùng retry và khi nào phải sửa test?

Retry chỉ phù hợp với lỗi tạm thời có thể phục hồi, chẳng hạn container đang khởi động hoặc Broker tạm thời mất kết nối. Retry không được dùng để che lỗi deterministic.

| Lỗi | Retry có thể phù hợp? | Việc cần làm |
|---|---|---|
| Container chưa ready trong thời gian startup | Có, với timeout | Chờ healthcheck/readiness |
| Broker timeout ngắn do network chập chờn | Có, giới hạn | Retry truy cập đúng URL |
| Connection refused vì target port sai | Không lặp vô hạn | Sửa target/port mapping |
| Provider state luôn tạo sai dữ liệu | Không | Sửa fixture/state |
| Body thiếu field trong mọi lần chạy | Không | Sửa implementation hoặc contract theo thỏa thuận |
| Token hết hạn | Không chỉ retry | Cấp credential hợp lệ |
| HTTP 500 do dependency outage | Chỉ sau khi phục hồi dependency hoặc stub đúng | Xác định root cause |
| Race condition do dùng chung database | Retry không giải quyết gốc | Cô lập dữ liệu và transaction |
| Test timeout không rõ nguyên nhân | Chỉ retry sau khi thu thập trace | Xác định giai đoạn treo |

Một retry có giới hạn có thể giảm false failure do startup chậm, nhưng nếu cùng một interaction liên tục thất bại với cùng mismatch thì đó là tín hiệu deterministic cần xử lý. Không publish kết quả PASS giả chỉ vì lần chạy lại thành công trên một tập Pact khác.

## 16. Cô lập dữ liệu và cleanup để tránh nhiễu giữa các interaction

Provider verification thường chạy nhiều interaction trong cùng test suite. Nếu state của interaction trước còn tồn tại, interaction sau có thể nhận dữ liệu sai.

Ví dụ:

- Interaction A tạo SKU-42 với quantity 5.
- Interaction B yêu cầu SKU-42 hết hàng.
- Nếu fixture B chỉ cập nhật một phần hoặc không reset cache, response có thể vẫn là 5.

Cần thiết kế fixture theo nguyên tắc:

1. **Arrange:** tạo dữ liệu đúng cho provider state.
2. **Act:** verifier gửi request/message theo Pact.
3. **Assert:** verifier so kết quả; test bổ sung có thể kiểm tra side effect.
4. **Cleanup:** xóa dữ liệu hoặc hủy container/namespace.

Nếu dùng database transaction rollback ở test thread nhưng provider request chạy trên HTTP server thread, rollback có thể không bao phủ thao tác server. Dữ liệu setup cần commit để request thấy được; cleanup có thể chạy sau interaction bằng transaction riêng.

Không dùng ID cố định trên database chia sẻ nếu các job chạy song song. Tạo namespace theo test run hoặc container riêng để tránh collision.

## 17. Không biến contract test thành kiểm tra uptime của nhà cung cấp ngoài

Một provider có thể gọi nhiều hệ thống khác: payment gateway, address validation, tax service, notification, fraud scoring. Nếu contract test gọi internet thật, kết quả có thể phụ thuộc:

- Nhà cung cấp ngoài có uptime hay không.
- DNS và proxy của runner.
- API key có còn hiệu lực.
- Rate limit và quota.
- Dữ liệu bên ngoài thay đổi.
- Chi phí hoặc side effect của request.

Nếu mục tiêu là xác minh inventory-service đáp ứng Pact với order-service, những yếu tố này thường không nên quyết định kết quả.

Dùng fake/mock server hoặc test double tại outbound boundary. Định nghĩa response thành công và lỗi cần thiết, giữ HTTP client, mapping và xử lý lỗi của provider thật. Những kiểm thử riêng cho tích hợp bên ngoài có thể chạy ở suite integration có kiểm soát, với sandbox credentials và lịch chạy phù hợp.

**Không gọi production endpoint hoặc dùng credential production trong provider verification thường quy.**

## 18. Một chiến lược test theo tầng

Không cần chọn giữa “mọi thứ mock” và “mọi thứ thật”. Có thể phân chia bằng chứng theo tầng:

| Tầng test | Phạm vi thật | Dependency có thể thay thế | Bằng chứng |
|---|---|---|---|
| Consumer Pact test | Consumer code tạo request và xử lý response | Provider được mô phỏng bởi Pact mock server | Consumer thực sự cần giao tiếp như thế nào |
| Provider Pact verification | Provider HTTP/message boundary, serialization, validation, state | Dependency ngoài contract được stub | Provider đáp ứng consumer Pact |
| Repository integration | Repository, ORM, DB engine | Các service ngoài DB được fake | Query, mapping, transaction |
| External adapter integration | HTTP/Kafka client và protocol tới peer | Peer chạy sandbox/container/mock server | Adapter xử lý giao thức và lỗi |
| End-to-end/smoke | Hành trình qua nhiều thành phần đã chọn | Có thể dùng môi trường tích hợp riêng | Khả năng hoạt động tổng thể trong môi trường |

Pact provider verification không thay thế repository integration hoặc end-to-end. Ngược lại, E2E pass cũng không thay thế được việc kiểm tra từng consumer contract version trong Broker.

## 19. Ví dụ điều tra một lần provider verification thất bại

Giả sử provider test log có:

```text
Interaction: available stock for SKU-42
State: SKU-42 exists with 5 units
Request: GET /api/stock/SKU-42
Error: expected HTTP 200 but received HTTP 500
```

Không nên lập tức sửa Pact hoặc đổi expected status thành 500. Điều tra theo thứ tự:

**Bước 1 — Kiểm tra request tới đúng provider chưa.** Xác nhận host, port, path và Spring Boot startup.

**Bước 2 — Tìm correlation ID.** Xem controller có nhận request không và exception xảy ra ở đâu.

**Bước 3 — Kiểm tra provider state.** Fixture có tạo SKU-42 và commit dữ liệu chưa?

**Bước 4 — Kiểm tra dependency.** Repository có kết nối database? Pricing API hoặc inventory cache có timeout?

**Bước 5 — Chạy lại trong môi trường cô lập.** Dùng DB container/test database và stub external API không thuộc boundary.

**Bước 6 — Xem response sau khi điều kiện thực thi hợp lệ.** Nếu provider trả 200 nhưng thiếu availableQuantity, đó mới là mismatch body rõ ràng.

**Bước 7 — Chỉ publish kết quả có ý nghĩa.** Không biến lỗi hạ tầng setup thành bằng chứng provider contract FAIL nếu verifier không thực sự đánh giá interaction. Nếu runner ghi nhận interaction FAIL do response 500, vẫn cần giữ report và điều tra root cause trước khi quyết định sửa contract.

## 20. Kiểm soát timeout theo từng dependency

Một timeout tổng quá lớn có thể khiến test treo lâu; timeout quá ngắn tạo false failure. Nên thiết lập timeout riêng cho:

- Khởi động Spring context.
- Readiness của database/container.
- Kết nối HTTP tới provider target.
- Outbound HTTP dependency.
- Kafka metadata/publish/consume.
- Từng interaction.
- Tải Pact và publish result lên Broker.

Ví dụ cấu hình khái niệm:

```yaml
test:
  startup-timeout: 60s
  database-ready-timeout: 45s
  provider-http-connect-timeout: 3s
  provider-http-read-timeout: 10s
  external-api-timeout: 2s
  interaction-timeout: 15s
  broker-connect-timeout: 5s
  broker-publish-timeout: 10s
```

Đây là cấu hình minh họa, không phải tên property chuẩn của Spring/Pact. Dự án cần ánh xạ sang các property của HTTP client, Testcontainers, JUnit, Pact và CI runner tương ứng.

Khi timeout xảy ra, log nên ghi rõ timeout thuộc thành phần nào. SocketTimeoutException từ pricing client khác với timeout khi verifier chờ provider HTTP target.

## 21. Kết quả verification và Pact Broker

Sau khi provider verification chạy, cần phân biệt:

1. **Interaction verification:** verifier đã gửi request/nhận response và so khớp.
2. **Test execution result:** JUnit/Gradle/Maven tổng hợp kết quả suite.
3. **Publish result:** Pact verifier có gửi kết quả lên Broker và Broker đã nhận hay chưa.
4. **Compatibility decision:** can-i-deploy đánh giá các participant versions và environment liên quan.

Một suite có thể chạy interaction và mismatch, sau đó publish FAIL result. Một suite khác có thể không chạy interaction do DB startup fail; đó là lỗi môi trường test. Một suite có thể PASS nhưng publish bị lỗi token; Broker vẫn thiếu bằng chứng.

Không nên chỉ dựa vào exit code tổng thể hoặc một dòng “Tests passed”. Hãy kiểm tra:

- Pact/consumer version nào đã được nạp.
- Provider version nào đang verify.
- Số interaction được thực thi.
- Mismatch report.
- Provider state errors.
- Infrastructure/dependency exceptions.
- Publish response từ Broker.

can-i-deploy chỉ có ý nghĩa khi dữ liệu version và verification result được công bố đúng. Nếu Broker không nhận result, deployment gate có thể trả unknown dù test local đã pass.

## 22. Ví dụ Spring Boot: giữ HTTP boundary thật, stub dependency ngoài

Giả sử controller gọi service, service gọi PricingClient:

```java
@RestController
@RequestMapping("/api/stock")
class StockController {
    private final StockService stockService;

    StockController(StockService stockService) {
        this.stockService = stockService;
    }

    @GetMapping("/{sku}")
    StockResponse getStock(@PathVariable String sku) {
        return stockService.getStock(sku);
    }
}
```

Service sử dụng repository thật và pricing client:

```java
@Service
class StockService {
    private final StockRepository repository;
    private final PricingClient pricingClient;

    StockService(
            StockRepository repository,
            PricingClient pricingClient) {
        this.repository = repository;
        this.pricingClient = pricingClient;
    }

    StockResponse getStock(String sku) {
        Stock stock = repository.findBySku(sku)
            .orElseThrow(() -> new StockNotFoundException(sku));

        Price price = pricingClient.getPrice(sku);

        return new StockResponse(
            stock.getSku(),
            stock.getAvailableQuantity(),
            price.amount(),
            price.currency()
        );
    }
}
```

Trong provider verification:

- Controller và StockService được chạy thật.
- Repository có thể truy cập DB container để kiểm tra dữ liệu và mapping.
- PricingClient vẫn dùng HTTP client thật, nhưng base URL trỏ tới WireMock/MockWebServer.
- Mock server trả price fixture xác định.
- Pact verifier gửi HTTP request tới Spring Boot target thật.

Như vậy test vẫn phát hiện lỗi route, serialization, repository mapping, gọi sai URL pricing hoặc mapping response pricing, đồng thời không phụ thuộc pricing service thật.

Nếu Pact không bao gồm unitPrice và logic giá không phải phạm vi contract, có thể cân nhắc fake ở tầng adapter sâu hơn. Quyết định phải dựa vào boundary cần chứng minh, không dựa vào thói quen mock mọi interface.

## 23. Những dấu hiệu cho thấy test đang bị cô lập sai

| Dấu hiệu | Rủi ro |
|---|---|
| Mock controller trong provider verification | Không kiểm tra route và serialization thật |
| Mock ObjectMapper hoặc response DTO mapper | Bỏ qua lỗi JSON thực tế |
| Mock provider service trả sẵn body Pact | Test chỉ xác minh mock, không xác minh provider |
| Gọi API production từ test | Phụ thuộc uptime, credential, dữ liệu và side effect |
| Dùng database chia sẻ không reset | Nhiễu giữa interaction và CI jobs |
| Test chỉ pass trên máy developer | Dependency/port/config local không tái lập |
| Dùng sleep cố định để đợi container | Race condition và test chậm |
| Bắt mọi exception rồi trả response mặc định | Che lỗi dependency và tạo false pass |
| Chạy retry vô hạn | Che lỗi deterministic |
| Chỉ kiểm tra test suite exit code | Không biết interaction nào chạy và Broker đã nhận result chưa |
| Không kiểm tra số Pact được nạp | Có thể PASS với zero interactions |
| Dùng cùng provider version cho nhiều artifact | Kết quả Broker không còn gắn với code cụ thể |

Cô lập tốt làm test **ít phụ thuộc hơn nhưng vẫn giữ boundary cần kiểm chứng**. Nếu một test trở nên xanh vì mock đã thay thế chính implementation đang muốn kiểm tra, đó là cô lập quá mức.

## 24. Checklist trước khi kết luận contract mismatch

| Câu hỏi | Nếu câu trả lời là “chưa” |
|---|---|
| Pact đã tải thành công và đúng consumer version chưa? | Điều tra Broker URL, token, selector |
| Provider target đã sẵn sàng chưa? | Kiểm tra Spring startup, port và readiness |
| Provider state đã hoàn tất chưa? | Kiểm tra fixture, DB và transaction |
| Request có thực sự tới endpoint không? | Kiểm tra routing, network và target |
| Provider có trả HTTP response/message không? | Điều tra exception, dependency và timeout |
| Response có phải response nghiệp vụ của provider không? | Kiểm tra proxy/gateway và error mapping |
| Có mismatch path/status/header cụ thể không? | So sánh actual với Pact |
| External dependencies có được cô lập phù hợp không? | Dùng test double/container đúng boundary |
| Dữ liệu có tái lập và không nhiễu không? | Reset fixture, namespace và cleanup |
| Publish result có thành công không? | Kiểm tra token, version và Broker endpoint |
| Broker có ghi đúng provider version không? | Đối chiếu immutable version với artifact |
| Gate có đánh giá đúng environment không? | Kiểm tra deployment records và Matrix |

## 25. Ghi nhớ

Muốn tách lỗi hợp đồng khỏi lỗi mạng và tài nguyên ngoài, hãy nhìn theo **giai đoạn thực thi** và **boundary đang được kiểm tra**:

- Pact Broker là nguồn hợp đồng và nơi lưu verification result.
- Provider target là HTTP/message implementation thật cần xác minh.
- Provider state chuẩn bị dữ liệu cho interaction.
- Database, Kafka và external APIs là dependency cần chọn chiến lược cô lập phù hợp.
- Response mismatch là bằng chứng contract không được đáp ứng.
- Connection, readiness, credential hoặc resource failure thường là lỗi setup/hạ tầng; cần khôi phục điều kiện rồi chạy lại.
- HTTP 500 có thể khiến interaction mismatch nhưng root cause vẫn có thể là dependency outage; phải giữ cả kết quả so khớp và nguyên nhân thực thi.
- Test PASS chỉ có giá trị khi đúng Pact được nạp, đúng provider artifact được chạy và kết quả được publish lên Broker.

Với Java/Spring, một provider verification đáng tin thường giữ controller, serialization và logic thuộc contract là thật; chuẩn bị provider state bằng fixture cô lập; dùng database/container khi cần bằng chứng persistence; và stub những dependency ngoài phạm vi để loại bỏ mạng không ổn định. Cách làm này giúp nhóm sửa đúng nguyên nhân, tránh false failure và không để một lỗi môi trường che khuất breaking change thực sự.
