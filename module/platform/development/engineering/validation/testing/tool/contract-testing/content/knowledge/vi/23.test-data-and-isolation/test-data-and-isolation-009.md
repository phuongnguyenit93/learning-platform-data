# Chạy song song với cổng, tệp và tài nguyên kiểm thử độc lập

Khi chạy contract tests trên máy cá nhân, một test thường có thể chiếm cổng mặc định, tạo file vào một thư mục cố định, dùng chung database hoặc khởi động một stub server duy nhất. Cách làm này có vẻ ổn khi chỉ chạy một test. Nhưng khi JUnit chạy nhiều test đồng thời, Maven/Gradle mở nhiều JVM, hoặc CI chạy nhiều job cùng lúc, các test bắt đầu tranh chấp tài nguyên.

Một provider verification có thể vô tình gửi request vào server của test khác. Hai test có thể ghi đè cùng file Pact hoặc cùng file fixture. Một test xóa dữ liệu database trong khi test khác đang xác minh interaction. Một Kafka consumer test có thể đọc message của test khác vì dùng chung topic và consumer group. Kết quả thường là lỗi chập chờn: chạy riêng thì xanh, chạy song song thì đỏ, chạy lại có khi lại xanh.

Trong contract testing Java/Spring, tính độc lập của test quan trọng vì mỗi Pact interaction hoặc Spring Cloud Contract verifier test cần một trạng thái provider có thể dự đoán. **Chạy song song chỉ an toàn khi mỗi test có quyền sở hữu rõ ràng đối với cổng, tệp, dữ liệu và các tài nguyên có thể thay đổi.**

Bài học này trình bày cách thiết kế test song song với cổng động, thư mục tạm riêng, database namespace độc lập, container và message resources riêng; cách quản lý tài nguyên dùng chung có chủ đích; và cách điều tra race condition trong JUnit, Pact JVM, Spring Cloud Contract và CI/CD.

## 1. Vì sao test chạy riêng thành công nhưng chạy song song lại lỗi?

Một contract test thường thực hiện nhiều bước:

1. Khởi động Spring application hoặc test context.
2. Tạo provider state và fixture.
3. Khởi động HTTP stub, message broker hoặc dependency giả.
4. Gửi request/message theo contract.
5. So sánh kết quả với expectation.
6. Dọn dữ liệu, đóng server và xóa file tạm.

Nếu mỗi bước đều dùng tài nguyên riêng, các test có thể chạy đồng thời. Nếu chúng dùng chung tài nguyên có thể thay đổi, kết quả phụ thuộc vào thứ tự thực thi.

Ví dụ hai test cùng dùng cổng **8089**:

```text
Test A: start provider -> bind localhost:8089
Test B: start provider -> bind localhost:8089
```

Test A có thể khởi động thành công, còn Test B nhận lỗi **Address already in use**. Một trường hợp tinh vi hơn: Test B không khởi động server mà gửi request tới **localhost:8089**, vô tình gọi vào provider của Test A. Test B có thể pass hoặc fail tùy fixture của Test A.

Tương tự, hai test ghi **target/test-output/response.json** có thể đọc nhầm nội dung của nhau. Một test xóa file sau khi hoàn tất trong khi test kia vẫn đang đọc. Với database, test A gọi **deleteAll()** đúng lúc test B đang xác minh Pact interaction.

### Các nhóm tài nguyên dễ xung đột

| Tài nguyên | Cách xung đột thường gặp | Biểu hiện |
|---|---|---|
| TCP port | Hai server bind cùng cổng | Address already in use, gọi nhầm server |
| File/path | Nhiều test ghi cùng tên file | Nội dung bị ghi đè, file biến mất |
| Database/schema | Dùng chung dữ liệu hoặc cleanup toàn bảng | Test phụ thuộc thứ tự, record mất bất ngờ |
| HTTP stub | Dùng chung mapping và request journal | Response hoặc verification count lẫn nhau |
| Message topic/queue | Dùng chung topic và consumer group | Đọc nhầm message, offset bị chia sẻ |
| Container | Nhiều test sửa cùng một container | State rò rỉ giữa test |
| JVM global state | Thay system property/static singleton | Test khác nhận cấu hình sai |
| Pact output | Nhiều build publish cùng version/path | Pact bị ghi đè hoặc result không rõ nguồn |
| Spring context | Bean singleton chứa mutable state | Fixture hoặc cache rò rỉ giữa test |

Một test chạy riêng chỉ chứng minh nó hoạt động trong điều kiện không có đối thủ cạnh tranh. Nó không chứng minh tài nguyên của nó được cô lập.

## 2. Xác định phạm vi song song trước khi thiết kế

“Chạy song song” có thể xảy ra ở nhiều tầng:

- **Trong một test class:** JUnit chạy các method cùng lúc.
- **Giữa các test class:** nhiều class cùng dùng Spring context, database hoặc stub.
- **Giữa JVM:** Maven Surefire/Gradle mở nhiều process.
- **Giữa module:** nhiều module build đồng thời.
- **Giữa CI jobs:** nhiều pipeline hoặc matrix jobs cùng dùng service ngoài.
- **Giữa developer và CI:** cùng kết nối tới môi trường test dùng chung.

```mermaid
flowchart TD
    A["CI pipeline"]
    B["Job / matrix"]
    C["Build process"]
    D["JVM fork"]
    E["JUnit test class"]
    F["Test method"]
    A --> B --> C --> D --> E --> F
    F --> R["Port / file / DB / broker / stub"]
```

Cô lập ở một tầng không tự động cô lập các tầng khác. Ví dụ JUnit tạo một instance test class cho mỗi method nhưng hai JVM fork vẫn có thể cùng ghi vào một file cố định. Một Testcontainers container riêng cho mỗi class vẫn có thể dùng chung database name hoặc topic name bên trong broker.

Trước khi bật parallel execution, cần trả lời:

- Tầng nào đang chạy đồng thời?
- Tài nguyên nào được chia sẻ giữa các test?
- Tài nguyên nào được tạo mới cho từng method, class, JVM hay CI job?
- Ai chịu trách nhiệm cleanup?
- Nếu test bị kill giữa chừng, tài nguyên còn sót lại có ảnh hưởng lần chạy sau không?

## 3. Dùng cổng động thay cho cổng cố định

### 3.1. Spring Boot random port

Với provider test cần HTTP server thật, dùng web environment có cổng ngẫu nhiên:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderContractTest {

    @LocalServerPort
    int port;

    @Test
    void providerEndpointIsReachable() {
        URI uri = URI.create(
            "http://localhost:" + port + "/api/products/KB-42"
        );

        // Gửi request tới URI dùng cổng do Spring Boot cấp.
    }
}
```

Spring Boot khởi động server trên một cổng khả dụng và cung cấp cổng thực qua **@LocalServerPort**. Test không cần giả định cổng là 8080 hoặc 8089.

Với Pact JVM provider verification, có thể đặt target theo cổng được cấp:

```java
@BeforeEach
void configureTarget(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
```

Tên class và package import phụ thuộc Pact JVM version. Ý tưởng quan trọng là target của verifier phải lấy cổng từ server đang chạy trong **cùng test context**, không đọc một hằng số dùng chung.

### 3.2. Không tự chọn cổng bằng cách kiểm tra rồi đóng socket

Một anti-pattern phổ biến:

```java
int port = findFreePort(); // mở socket port 0 rồi đóng
startServer(port);
```

Giữa lúc hàm kiểm tra đóng socket và server thật bind cổng, một process khác có thể chiếm cổng đó. Đây là race condition kiểu time-of-check/time-of-use.

Tốt hơn, hãy để chính server bind cổng 0 hoặc dùng cơ chế random port được framework hỗ trợ. Server giữ socket sau khi bind nên không có khoảng trống giữa kiểm tra và sử dụng.

Nếu thư viện stub không hỗ trợ port 0 trực tiếp, hãy dùng API khởi động server có thể chọn port động và truy xuất port thực sau khi server đã bind.

### 3.3. Stub server cũng cần port riêng

Nếu test khởi động WireMock hoặc HTTP stub server, cấu hình dynamic port và đọc port thực từ instance:

```java
WireMockServer wireMock = new WireMockServer(
    WireMockConfiguration.options().dynamicPort()
);

wireMock.start();
int stubPort = wireMock.port();
```

Sau đó truyền **stubPort** vào cấu hình HTTP client hoặc Spring test property. Không để mọi test dùng chung **localhost:8089** chỉ vì đó là cổng mặc định trong cấu hình local.

### 3.4. Cổng động không giải quyết mọi vấn đề

Dynamic port chỉ giải quyết xung đột bind. Test vẫn cần:

- Truyền đúng port vào client/verifier.
- Đóng server sau test.
- Không giữ port trong static mutable variable dùng chung.
- Không dùng URL hard-code ở một bean singleton.
- Không để test khác dùng lại port của server đã dừng.

Nếu server được khởi động một lần cho cả class, hãy đảm bảo mọi test trong class dùng chung server đó có thể chạy đồng thời mà không ghi đè state của nhau.

## 4. Truyền cổng động vào Spring configuration

Một ứng dụng Spring có thể gọi một stub hoặc dependency ngoài. Nếu stub chạy trên port ngẫu nhiên, URL phải được đăng ký vào environment trước khi bean cần nó được tạo.

Với Testcontainers, **@DynamicPropertySource** là một cách phổ biến:

```java
@Testcontainers
@SpringBootTest
class OrderClientContractTest {

    @Container
    static final GenericContainer<?> catalogStub =
        new GenericContainer<>("wiremock/wiremock:3.9.1")
            .withExposedPorts(8080);

    @DynamicPropertySource
    static void registerProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
            "catalog.base-url",
            () -> "http://" + catalogStub.getHost()
                + ":" + catalogStub.getMappedPort(8080)
        );
    }
}
```

Ví dụ giả định image stub có server lắng nghe cổng 8080 trong container. Testcontainers ánh xạ cổng container sang host port động; **getMappedPort** trả cổng host thực.

Điểm cần lưu ý:

- Dùng host và mapped port do Testcontainers cung cấp, không giả định container port cũng là host port.
- Property phải được đăng ký trước khi Spring tạo client bean.
- Container lifecycle phải bao phủ toàn bộ test dùng nó.
- Nếu nhiều test cần stub state khác nhau, mỗi test phải reset mapping/journal hoặc có instance riêng.
- Nếu test class chạy song song và cùng sửa một stub server, dynamic port không ngăn chúng ghi đè mapping.

Với một server được Spring khởi động trực tiếp, dùng **@LocalServerPort**. Với dependency container, dùng host/mapped port. Hai trường hợp đều tránh hằng số cổng trong test.

## 5. Tách vòng đời server theo test, class hoặc suite

Không nhất thiết phải khởi động server mới cho từng method. Khởi động Spring context hoặc container có thể tốn thời gian. Nhưng chia sẻ server phải có ranh giới state rõ ràng.

| Phạm vi | Lợi ích | Rủi ro |
|---|---|---|
| Mỗi test method | Cô lập mạnh | Startup chậm |
| Mỗi test class | Tái sử dụng server trong class | State phải reset giữa method |
| Mỗi JVM/suite | Tốc độ tốt | Dễ rò state, khó cleanup |
| Mỗi CI job | Chia sẻ trong job, cô lập với job khác nếu tài nguyên riêng | Cần namespace/container riêng |

Một nguyên tắc thực tế:

- Dùng server per-class khi cấu hình bất biến và mỗi test có mapping/state riêng hoặc reset an toàn.
- Dùng server per-method khi test thay đổi global mapping hoặc lifecycle không thể reset đáng tin cậy.
- Dùng suite-level container cho dependency đắt đỏ nhưng cô lập dữ liệu bằng database/schema/topic riêng cho từng test.
- Tránh singleton server chứa mutable state nếu test song song không thể tách state.

## 6. Cô lập tệp bằng thư mục tạm riêng

### 6.1. JUnit @TempDir

Không ghi output vào một đường dẫn cố định như **target/test-output/response.json**. JUnit Jupiter cung cấp **@TempDir** để cấp thư mục tạm riêng cho test:

```java
class PactFileExportTest {

    @TempDir
    Path tempDir;

    @Test
    void writesPactArtifact() throws IOException {
        Path pactFile = tempDir.resolve("catalog-pact.json");

        Files.writeString(
            pactFile,
            "{\"consumer\":\"order-service\"}"
        );

        assertTrue(Files.exists(pactFile));
    }
}
```

Với lifecycle mặc định, JUnit quản lý thư mục tạm cho field/parameter theo phạm vi test tương ứng và dọn dẹp sau khi test kết thúc. Có thể dùng parameter injection:

```java
@Test
void writesUniqueReport(@TempDir Path tempDir) throws IOException {
    Path report = tempDir.resolve("verification.json");
    Files.writeString(report, "{}");
}
```

Mỗi invocation có thư mục riêng, giảm nguy cơ hai test ghi cùng tên file. Nếu cần giữ file để debug, có thể cấu hình cleanup policy phù hợp với JUnit version; không để thư mục tạm tồn tại vô hạn mà không có quy trình dọn.

### 6.2. Tên file duy nhất không thay thế ownership của thư mục

Một cách khác là thêm UUID vào filename:

```java
String filename = "pact-" + UUID.randomUUID() + ".json";
Path output = tempDir.resolve(filename);
```

Tuy nhiên, tốt nhất vẫn là **mỗi test có thư mục gốc riêng**. Khi đó các file con có thể giữ tên cố định dễ đọc mà không xung đột.

### 6.3. Tránh ghi file vào source tree

Không ghi fixture được tạo ra vào **src/test/resources** hoặc thư mục contract source. Những thư mục này là đầu vào version control, có thể được nhiều test/build đọc cùng lúc.

Phân biệt:

- Contract source: dữ liệu đầu vào được quản lý trong repository.
- Generated test source: mã do plugin tạo trong build directory.
- Runtime output: file test tạo ra khi thực thi.

Runtime output nên nằm trong temporary directory hoặc build output được phân vùng theo task/test run.

## 7. Generated files và Pact artifacts trong build song song

Spring Cloud Contract plugin có thể sinh provider test source và stub artifacts. Pact consumer tests có thể ghi Pact JSON. Khi nhiều module, build hoặc job chạy song song, cần tránh hai process cùng ghi vào một output path.

Một cấu trúc phân vùng có thể là:

```text
build/
  generated/
    contract-tests/
      module-catalog/
  pact-output/
    run-<unique-build-id>/
      order-service/
  reports/
    contract/
      <unique-test-run>/
```

Đường dẫn chỉ minh họa. Plugin hoặc Pact JVM có thể có output directory mặc định riêng; hãy cấu hình theo khả năng của version đang dùng.

### Quy tắc với generated source

- Một build task chịu trách nhiệm generate một tập source vào một output directory.
- Test task chỉ đọc generated source sau khi generation hoàn tất.
- Không chạy hai generation task độc lập cùng ghi một directory.
- Nếu cần build nhiều variant, dùng output directory riêng cho từng variant.
- Không sửa file generated bằng tay; sửa contract hoặc plugin configuration.

### Quy tắc với Pact file

- Mỗi consumer build có version bất biến và output path riêng.
- Không để hai CI jobs publish nội dung khác nhau dưới cùng consumer version.
- Không dùng một thư mục Pact output chung giữa các test run song song.
- Publish artifact sau khi test hoàn tất và xác định rõ nguồn build.
- Không xóa thư mục Pact output trong khi một job khác còn đang đọc hoặc publish.

Pact Broker lưu version và content theo metadata. Nếu hai build cùng dùng một version nhưng tạo Pact khác nhau, dữ liệu có thể không còn phản ánh duy nhất một build. Hãy dùng commit/build identity phù hợp và một publisher có trách nhiệm rõ ràng.

## 8. Database: tách dữ liệu trước khi bật parallel tests

Database thường là nguồn race condition khó tìm nhất. Hai provider verification tests có thể cùng tạo product ID **KB-42**, cùng xóa bảng trước test hoặc cùng thay đổi trạng thái đơn hàng.

Ví dụ nguy hiểm:

```java
@BeforeEach
void reset() {
    productRepository.deleteAll();
    productRepository.save(product("KB-42"));
}
```

Nếu Test A và Test B chạy đồng thời:
1. A xóa dữ liệu.
2. A tạo **KB-42**.
3. B xóa toàn bộ dữ liệu.
4. A gửi request và không tìm thấy **KB-42**.

Mỗi test riêng lẻ đều có thể pass; chạy song song thì A fail ngẫu nhiên.

### 8.1. Namespace dữ liệu theo test

Tạo tenant, schema hoặc key namespace riêng cho từng invocation:

```java
String testRunId = UUID.randomUUID().toString();
String productId = "KB-" + testRunId;
```

Nếu API chỉ chấp nhận ID có định dạng nhất định, dùng fixture ID riêng trong vùng dữ liệu test và truyền qua provider state. Namespace có thể là:

- Database/schema riêng.
- Tenant hoặc account riêng.
- Prefix cho entity ID.
- Một run ID lưu trong metadata test.
- Một database/container riêng cho test class.

### 8.2. Không cleanup toàn database khi test song song

Lệnh **repository.deleteAll()** chỉ an toàn khi test sở hữu toàn bộ database và không có test khác đang dùng. Nếu database dùng chung, cleanup phải giới hạn theo namespace:

```java
repository.deleteByTestRunId(testRunId);
```

Đây là phương thức minh họa cần được triển khai trong repository. Cleanup cũng cần chạy trong finally/afterEach để xử lý cả khi assertion fail.

### 8.3. Transaction test không phải lúc nào cũng cô lập request HTTP

Một test có thể được đánh dấu **@Transactional** và kỳ vọng rollback sau method. Nhưng nếu test gửi request tới server trên random port, request thường được xử lý ở thread khác và transaction khác. Transaction của test thread không tự bao quanh transaction của server thread.

Vì vậy, dữ liệu fixture cần commit để application request nhìn thấy. Cleanup phải thực hiện tường minh theo namespace hoặc cơ chế database reset phù hợp.

Với MockMvc chạy trong cùng process, transaction behavior có thể khác tùy cách gọi và cấu hình. Đừng dựa vào giả định chung; hãy kiểm tra đường thực thi thật của test adapter.

## 9. Testcontainers: container riêng hay container dùng chung?

Testcontainers giúp khởi chạy database, Kafka, RabbitMQ hoặc dependency thật trong test. Nhưng container riêng không tự động bảo đảm dữ liệu bên trong container riêng cho từng method.

### 9.1. Container per class

Một PostgreSQL container dùng chung cho class có thể giảm thời gian startup:

```java
@Testcontainers
@SpringBootTest
class CatalogProviderTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

Static container thường được quản lý theo class lifecycle của extension. Các method trong class vẫn có thể cùng dùng database đó. Nếu bật method-level parallelism, cần schema hoặc data namespace riêng, hoặc khóa test truy cập tài nguyên chung.

### 9.2. Container per test

Container per-method tăng cô lập nhưng tốn thời gian và tài nguyên CPU/RAM. Chỉ dùng khi lợi ích cô lập cần thiết hoặc state reset trong container dùng chung quá phức tạp.

### 9.3. Database/schema riêng bên trong một container

Một phương án cân bằng:
- Một container PostgreSQL cho test class/suite.
- Mỗi test tạo schema hoặc database riêng.
- Datasource test trỏ tới namespace riêng.
- Cleanup schema sau test.
- Không dùng cùng migration/cleanup target giữa các test.

Cách này cần cấu hình Spring datasource theo test instance và quản lý connection pool/lifecycle cẩn thận.

### 9.4. Container reuse và CI

Container reuse có thể tiết kiệm thời gian local nhưng để lại state từ lần chạy trước. Không giả định container reuse đồng nghĩa database sạch. Cần migration/reset rõ ràng và không dựa vào dữ liệu tồn tại ngẫu nhiên.

Trong CI, mỗi job nên có container/network/resource scope phù hợp. Không để job xóa container hoặc volume mà job khác đang sử dụng.

## 10. Cô lập HTTP stub và request journal

WireMock hoặc stub server có thể dùng chung một process để tiết kiệm startup. Nhưng mapping và request journal thường là mutable state.

Hai test cùng dùng stub:
- Test A đăng ký mapping trả **200** với body sản phẩm A.
- Test B đăng ký mapping cùng path trả **404**.
- Request của A có thể nhận response của B tùy priority/matching.

Một test có thể reset mapping trong khi test kia còn đang verify request count.

### Phương án cô lập

**Một stub server per test:** mỗi test có instance và port riêng. Dễ hiểu nhất nhưng tốn tài nguyên.

**Một stub server per class với mapping namespace:** dùng path/query/header khác nhau và quản lý mapping theo test ID. Phải chắc chắn mapping không overlap.

**Một server dùng chung nhưng khóa truy cập:** test được serialize bằng resource lock khi cùng thay đổi mapping/journal. Cách này giảm song song nhưng bảo đảm an toàn.

Không chỉ reset stub ở **@BeforeEach** rồi nghĩ rằng parallel an toàn. Nếu hai **@BeforeEach** cùng chạy, reset của test này có thể xóa mapping của test kia.

### Request journal cũng cần ranh giới

Nếu test A xác minh “đã nhận đúng một request” bằng journal dùng chung, request của test B có thể làm số đếm thành hai. Dùng server riêng, request metadata/ID riêng hoặc API journal query có filter rõ nếu stub hỗ trợ.

## 11. Messaging: topic, queue, group và offset riêng

Contract test cho message thường chạy qua Kafka hoặc RabbitMQ. Dùng chung topic và consumer group có thể khiến test nhận message của nhau.

Ví dụ hai test cùng dùng:
- Topic **orders.events**.
- Consumer group **contract-test**.
- Message key **order-1**.

Kafka phân phối partition giữa consumer trong cùng group. Hai test có thể chia nhau message; một test chờ mãi vì message đã được test kia consume.

### Tạo namespace cho mỗi test run

```java
String runId = UUID.randomUUID().toString().replace("-", "");
String topic = "contract-orders-" + runId;
String groupId = "contract-verifier-" + runId;
```

Tên topic phải tuân theo giới hạn và quy tắc broker. Nếu hệ thống không cho tạo topic tùy ý, dùng topic test cố định nhưng message key, correlation ID và consumer subscription phải được phân vùng; tuy nhiên điều này đòi hỏi cơ chế lọc và cleanup đáng tin cậy.

### Cô lập message assertion

Một message contract test nên xác minh:
- Message thuộc đúng test ID/correlation ID.
- Topic/queue và routing key đúng.
- Header/content type/schema version đúng.
- Body khớp contract.
- Message không bị test khác consume.
- Consumer group/offset được tạo riêng hoặc reset có kiểm soát.

### Không chỉ kiểm tra body

Một provider test có thể xác minh message body đúng nhưng publish nhầm topic. Nếu topic/routing là dependency của consumer, nó cần được kiểm tra trong integration test có broker hoặc message contract setup thực sự quan sát destination.

## 12. JVM global state và Spring singleton có thể phá cô lập

Một số tài nguyên không có đường dẫn hay port nhưng vẫn dùng chung giữa các test:

- Static mutable fields.
- System properties.
- Default locale/timezone.
- Environment-dependent singleton cache.
- Shared Spring singleton bean chứa list/map có thể thay đổi.
- Shared random seed.
- Global WireMock static DSL.
- Static Pact verifier configuration.

Ví dụ test A thay system property:

```java
System.setProperty("catalog.base-url", "http://localhost:9001");
```

Test B có thể đọc giá trị này khi khởi tạo client. Nếu A chưa restore property, B nhận cấu hình sai.

Nếu buộc phải thay global state:
1. Lưu giá trị cũ.
2. Thay đổi trong phạm vi được khóa.
3. Khôi phục trong finally/afterEach.
4. Dùng JUnit resource lock để ngăn test khác truy cập đồng thời.
5. Tốt hơn nữa, inject property qua test context riêng thay vì thay system-wide property.

Spring context cache có thể tái sử dụng application context giữa test classes. Đây là tối ưu hữu ích khi bean/configuration bất biến. Nhưng nếu test thay đổi singleton bean state, cache hoặc shared mock, state có thể rò rỉ sang class khác. Dùng context riêng hoặc reset state một cách đồng bộ khi cần.

## 13. Cấu hình JUnit Jupiter chạy song song

JUnit Jupiter có thể bật parallel execution qua configuration parameters. Ví dụ file **junit-platform.properties** trong test resources:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

Cấu hình trên cho phép test nodes chạy đồng thời theo execution mode đã chọn. Hãy bắt đầu bằng một nhóm test đã được cô lập và quan sát report; không bật song song toàn bộ suite trước khi rà soát tài nguyên dùng chung.

### Khóa tài nguyên dùng chung

Nếu một test phải dùng tài nguyên toàn cục không thể tạo riêng, JUnit có **@ResourceLock**:

```java
@ResourceLock(
    value = "shared-contract-broker",
    mode = ResourceAccessMode.READ_WRITE
)
@Test
void updatesSharedBrokerConfiguration() {
    // Thao tác thay đổi tài nguyên dùng chung.
}
```

Các test khai báo cùng resource key sẽ được điều phối theo lock của JUnit. Test chỉ đọc có thể dùng READ khi phù hợp. Tất cả test truy cập tài nguyên đó phải khai báo cùng key; một test không khai báo lock vẫn có thể gây race.

Một class có thể dùng **@Isolated** trong JUnit version hỗ trợ để không chạy đồng thời với các test khác trong cùng engine execution. Đây là biện pháp cho trường hợp thật sự cần isolation rộng; không thay thế việc quản lý lifecycle hoặc tài nguyên ngoài JVM.

### Khóa không thay thế namespace

Resource lock làm các test chạy lần lượt. Nó không ngăn CI job khác hoặc JVM khác dùng cùng cổng/file/database. Với tài nguyên liên process, hãy tạo namespace riêng hoặc dùng cơ chế lock ngoài process có phạm vi phù hợp.

## 14. Maven Surefire và Gradle có thể tạo thêm concurrency

Ngay cả khi JUnit parallel execution bị tắt, build tool có thể chạy nhiều JVM hoặc nhiều module đồng thời.

### Maven Surefire

Các tùy chọn như **forkCount** và **reuseForks** quyết định cách Maven chạy test processes. Ví dụ cấu hình minh họa:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
    </configuration>
</plugin>
```

Đây không phải cấu hình tối ưu cho mọi dự án; nó chỉ minh họa việc kiểm soát số JVM. Khi tăng fork count, static variables và JUnit locks không còn chia sẻ giữa process, nhưng file path, database, port và container bên ngoài vẫn có thể xung đột.

### Gradle Test task

Gradle có thể chạy nhiều test worker:

```groovy
tasks.withType(Test).configureEach {
    maxParallelForks = 2
}
```

Giá trị 2 chỉ là ví dụ. Khi tăng số fork, mỗi worker là một process riêng. Nếu tất cả worker ghi vào **build/pacts/pact.json** hoặc dùng chung port cố định, chúng vẫn tranh chấp.

### Kiểm soát theo tầng

| Tầng | Cơ chế điều khiển |
|---|---|
| JUnit methods/classes | JUnit parallel configuration |
| Maven JVM forks | Surefire fork settings |
| Gradle test workers | maxParallelForks |
| Gradle project tasks | task dependencies/parallel project execution |
| CI matrix/jobs | workspace, service container, database và namespace riêng |
| Shared external service | tenant/topic/path/lock theo run ID |

Tăng concurrency ở nhiều tầng cùng lúc có thể tạo số test process lớn hơn dự kiến. Hãy xác định tổng mức song song và giới hạn CPU/RAM/container phù hợp.

## 15. Tách dữ liệu provider state cho Pact và Spring Cloud Contract

Mỗi contract interaction có thể yêu cầu provider state riêng, ví dụ:
- Product **KB-42** tồn tại.
- Order **ORD-201** đã được thanh toán.
- Customer **C-08** không có địa chỉ giao hàng.
- Inventory của SKU bằng 0.

Nếu nhiều generated tests cùng gọi một state setup dùng ID cố định, dữ liệu có thể xung đột.

### Với Pact provider states

Provider state handler nên:
- Tạo fixture theo interaction/test run.
- Dùng ID hoặc namespace riêng khi có thể.
- Không xóa dữ liệu toàn bảng dùng chung.
- Dọn dữ liệu do chính state handler tạo.
- Không phụ thuộc thứ tự interaction.
- Có thể chạy lặp lại mà không để state từ lần trước ảnh hưởng.

Ví dụ ý tưởng:

```java
@State("product exists")
void productExists(Map<String, Object> params) {
    String productId = (String) params.get("productId");
    fixture.createProduct(testNamespace, productId);
}
```

Đây là pseudocode; cách truyền state parameters phụ thuộc Pact JVM provider API version. **testNamespace** phải được tạo theo invocation hoặc test run và truyền tới fixture store.

### Với Spring Cloud Contract

Generated tests có thể gọi setup method trong base class hoặc test configuration theo cơ chế plugin/version. Nếu nhiều test dùng chung Spring context, state setup phải độc lập và cleanup chỉ xóa dữ liệu của contract invocation hiện tại.

Không để một state handler tạo record có ID cố định rồi handler khác xóa toàn bộ repository. Nếu contract cần một ID cố định trong request/response, có thể giữ ID đó trong schema riêng hoặc namespace riêng của test, thay vì dùng chung database toàn suite.

## 16. Database transaction và request chạy ở thread khác

Đây là nguồn lỗi thường xuất hiện khi chuyển từ MockMvc sang random-port HTTP tests.

Với một test **@Transactional**, test framework có thể mở transaction trên test thread. Nhưng embedded server nhận HTTP request trên worker thread. Transaction của test thread không tự truyền sang worker thread.

Hệ quả:
- Fixture chưa commit nên provider không nhìn thấy.
- Cleanup rollback chỉ tác động transaction test, không rollback side effect của request server.
- Request có thể commit dữ liệu mà test transaction không kiểm soát.
- Hai request cùng sửa một record có thể gặp lock hoặc lost update.

Giải pháp:
1. Commit fixture trước khi gửi request.
2. Tạo namespace test riêng.
3. Cleanup theo namespace sau khi request kết thúc.
4. Nếu test cần kiểm tra transaction semantics, dùng test được thiết kế rõ cho boundary đó.
5. Không dựa vào rollback annotation để dọn mọi side effect của external process.

Với MockMvc chạy trong cùng process, transaction behavior có thể khác tùy cách gọi và cấu hình. Đừng dựa vào giả định chung; hãy kiểm tra đường thực thi thật của test adapter.

## 17. Dùng file lock khi phải chia sẻ file thực sự

Một số test phải ghi vào file duy nhất vì đang kiểm tra một integration có quy định đường dẫn cố định. Khi không thể thay path, cần đồng bộ truy cập.

Trong Java có thể dùng **FileChannel** và **FileLock** cho file lock liên process trên filesystem hỗ trợ:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    writeSharedArtifact();
}
```

Đây chỉ là mẫu minh họa. File lock có giới hạn theo filesystem/OS và cách process mở file; cần xử lý **OverlappingFileLockException**, lock timeout và cleanup. Không nên dùng file lock làm giải pháp mặc định cho mọi test.

Ưu tiên:
- Tạo thư mục/file riêng.
- Dùng tên artifact duy nhất.
- Ghi file tạm rồi atomic move nếu filesystem hỗ trợ.
- Chỉ dùng lock khi tài nguyên thật sự phải được chia sẻ.

Nếu hai test có thể ghi hai file riêng, đó là thiết kế đơn giản và đáng tin hơn việc serialize toàn bộ test suite.

## 18. Cleanup phải an toàn khi test fail hoặc bị hủy

Một test có thể fail giữa lúc đã:
- Khởi động stub server.
- Tạo topic.
- Tạo schema.
- Ghi file.
- Mở container hoặc connection pool.

Cleanup nên gắn với lifecycle mà framework quản lý:
- JUnit **@AfterEach/@AfterAll**.
- **AutoCloseable** trong try-with-resources.
- Testcontainers extension lifecycle.
- **@TempDir** cleanup.
- Spring bean destruction hoặc test context lifecycle.

Ví dụ server tự đóng:

```java
class StubServerResource implements AutoCloseable {

    private final WireMockServer server;

    StubServerResource() {
        server = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        server.start();
    }

    int port() {
        return server.port();
    }

    @Override
    public void close() {
        server.stop();
    }
}
```

Nếu khởi động resource trong setup rồi test fail, teardown vẫn phải có cơ hội đóng resource. Tránh chỉ gọi **stop()** ở cuối test method sau assertion, vì assertion fail sẽ bỏ qua dòng đó.

### Cleanup idempotent

Cleanup có thể được gọi sau một lần setup chưa hoàn tất hoặc sau một retry. Nên thiết kế để:
- Xóa đúng namespace do test sở hữu.
- Không lỗi nghiêm trọng nếu resource đã được dọn.
- Không xóa resource của test khác.
- Ghi lại lỗi cleanup để điều tra.
- Có cơ chế dọn orphan resource sau khi CI job bị kill.

## 19. Chia sẻ container có kiểm soát

Không phải tài nguyên dùng chung nào cũng cần tạo riêng. Một PostgreSQL container cho cả class có thể an toàn nếu mỗi test:
- Có schema riêng.
- Có data namespace riêng.
- Không chạy migration đồng thời trên cùng schema.
- Không reset toàn database.
- Không chia sẻ mutable transaction/session.
- Cleanup chỉ xóa dữ liệu của test đó.

Tương tự, một Kafka container có thể dùng chung nếu mỗi test có topic/group riêng và cleanup rõ. Một HTTP server có thể dùng chung nếu routing/mapping bất biến và request journal được phân vùng.

Hãy phân biệt **chia sẻ hạ tầng bất biến** với **chia sẻ state có thể thay đổi**. Chia sẻ một container database không nhất thiết nguy hiểm; chia sẻ bảng và cleanup toàn cục mới là nguồn race.

## 20. Kiểm soát tài nguyên bằng run ID

CI thường chạy nhiều pipeline của cùng branch hoặc cùng commit. Một namespace duy nhất theo branch không đủ vì hai run có thể chạy cùng lúc.

Tạo run ID riêng cho mỗi build/test execution, ví dụ:
- CI build number.
- Pipeline execution ID.
- UUID sinh khi suite bắt đầu.

Dùng run ID để đặt:
- Database schema hoặc tenant.
- Kafka topic và consumer group.
- Temporary root directory.
- Stub server name hoặc mapping metadata.
- Container/network label.
- Log correlation ID.
- Pact artifact output directory.

Ví dụ tên namespace:

```text
contract-test-<run-id>-<module>-<test-class>
```

Không đưa dữ liệu nhạy cảm vào namespace. Cần tuân theo giới hạn độ dài và ký tự hợp lệ của database, broker hoặc filesystem.

### Không dùng một run ID cố định trong repository

Nếu test hard-code **contract-test-main**, hai CI jobs của branch main vẫn tranh chấp. Run ID phải khác nhau giữa các lần chạy đồng thời. Đồng thời, ID cần được truyền nhất quán tới mọi resource do test tạo để cleanup đúng.

## 21. Log và chẩn đoán race condition

Lỗi song song thường chập chờn. Log cần đủ dữ liệu để xác định test nào sở hữu tài nguyên.

Mỗi test nên log:
- Test class/method hoặc Pact interaction.
- CI run ID/JVM worker ID.
- Provider version và consumer version nếu liên quan.
- HTTP port và target URL.
- Temporary directory hoặc artifact path.
- Database schema/tenant/test namespace.
- Topic/queue/consumer group.
- Resource lifecycle: created, started, stopped, cleaned.
- Correlation ID của request/message.

Không log credential, bearer token, dữ liệu cá nhân hoặc toàn bộ secret-bearing payload.

Ví dụ log có thể đọc:

```text
run=ci-4821
test=CatalogProviderContractTest.firstPage
providerVersion=c-205
httpPort=53142
dbSchema=ct_ci4821_catalog_firstpage
stubPort=54210
result=PASS
```

Khi test fail:
1. Chạy lại riêng test để xác định behavior cơ bản.
2. Chạy nhóm test liên quan song song để tái hiện.
3. Kiểm tra resource identity có bị trùng không.
4. Xác định cleanup của test nào chạy trong lúc test khác còn dùng.
5. Kiểm tra Spring context cache và static mutable state.
6. Tăng log lifecycle, không chỉ tăng timeout.
7. Tạo namespace riêng hoặc lock tài nguyên đúng phạm vi.
8. Chạy lại cùng mức parallelism để xác nhận.

Tăng timeout có thể che race condition nhưng không sửa nguyên nhân. Nếu test A xóa dữ liệu của B, chờ lâu hơn không làm dữ liệu trở lại.

## 22. Phân biệt test flakiness do concurrency với lỗi contract thật

| Dấu hiệu | Nghiêng về concurrency | Nghiêng về contract/provider mismatch |
|---|---|---|
| Chạy riêng pass, suite song song fail | Có | Có thể nhưng ít hơn |
| Lỗi Address already in use | Rất rõ | Không |
| Test nhận fixture của test khác | Rất rõ | Không |
| File output thay đổi giữa lần chạy | Có | Có thể |
| Response field/type sai ổn định | Ít khả năng | Rõ |
| Provider trả 404 khi fixture biến mất ngẫu nhiên | Có | Có thể là state setup sai |
| Verification mismatch luôn tái hiện cùng interaction | Ít khả năng | Rõ |
| Kafka message lúc có lúc mất | Có thể do group/topic/offset | Có thể do producer behavior |
| Test report thiếu test khi build song song | Có thể do output/source race | Có thể do plugin lifecycle |

Không được tự động retry một verification mismatch và coi lần pass sau là bằng chứng đủ. Hãy xác định lỗi do provider behavior hay do resource isolation trước khi kết luận.

## 23. Một kiến trúc provider test song song trong Java/Spring

Một cấu hình tổng thể có thể như sau:

```text
JUnit test invocation
  ├── Spring provider on random HTTP port
  ├── Testcontainers PostgreSQL
  │     └── schema/test namespace riêng
  ├── WireMock on dynamic port
  ├── @TempDir output directory
  ├── provider state fixture scoped by run ID
  └── cleanup owned resources after invocation
```

Provider verification chạy Pact JVM hoặc Spring Cloud Contract Verifier trên application boundary thật. Mỗi invocation có:
- Port target được cấp động.
- Dữ liệu provider state độc lập.
- Stub/dependency URL truyền vào Spring context.
- File output nằm trong thư mục tạm riêng.
- Resource lifecycle được quản lý rõ.

Nếu chi phí khởi động cao, có thể chia sẻ container hoặc Spring context, nhưng phải chứng minh state không rò giữa test và bảo đảm thao tác mutable được namespace/lock.

## 24. Ví dụ JUnit Jupiter: test resource per invocation

Mẫu sau minh họa cách kết hợp thư mục tạm và HTTP random port. Nó không phải một lớp test hoàn chỉnh cho mọi Pact JVM version; các import, target setup và fixture API cần khớp dependency dự án.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductPaginationProviderTest {

    @LocalServerPort
    int port;

    @TempDir
    Path tempDir;

    @Test
    void firstPageUsesRequestedSort() throws IOException {
        String runId = UUID.randomUUID().toString();
        Path output = tempDir.resolve("response.json");

        // Tạo fixture chỉ thuộc runId.
        // Gọi provider qua localhost và port được cấp động.
        // Ghi response vào tempDir của invocation này.
        // Assert status, pagination metadata và thứ tự.
    }
}
```

Trong test thực tế, fixture cần được seed qua một service/repository được quản lý và commit trước khi request HTTP tới server. Nếu nhiều method trong class chạy đồng thời, **@TempDir** riêng không tự cô lập database; run ID vẫn cần được truyền tới data fixture.

## 25. Khi nào nên serialize thay vì cố chạy song song?

Một số test thực sự cần tài nguyên global không thể namespace:
- Thay đổi cấu hình singleton toàn JVM.
- Kiểm tra migration trên một database/schema duy nhất.
- Sửa một webhook hoặc cấu hình broker dùng chung.
- Test thao tác destructive trên một hệ thống chỉ có một instance.

Trong trường hợp này, serialize các test liên quan là lựa chọn hợp lý. Dùng resource lock hoặc tách chúng sang test task/job riêng. Đừng khóa toàn bộ suite nếu chỉ một nhóm nhỏ cần serialize.

Một chiến lược tốt:
1. Mặc định test độc lập được chạy song song.
2. Gắn resource lock cho test dùng tài nguyên global.
3. Tách integration tests có side effect lớn khỏi unit/provider tests nhẹ.
4. Giới hạn concurrency của container-heavy tests theo tài nguyên máy.
5. Giữ release/contract verification tests có thể tái lập.

Mục tiêu không phải tối đa số thread; mục tiêu là giảm thời gian mà vẫn giữ kết quả đáng tin.

## 26. Checklist trước khi bật parallel execution

- [ ] Xác định các tầng song song: JUnit, JVM forks, modules và CI jobs.
- [ ] HTTP provider và stub server dùng cổng động.
- [ ] Client/verifier lấy port thực từ server instance.
- [ ] Không dùng quy trình kiểm tra free port rồi đóng socket trước khi bind.
- [ ] Mỗi test có temporary directory riêng.
- [ ] Generated sources và Pact artifacts có output path không xung đột.
- [ ] Mỗi CI build có run ID riêng.
- [ ] Database fixture có namespace/schema riêng hoặc test được serialize.
- [ ] Cleanup không xóa dữ liệu thuộc test khác.
- [ ] Transaction semantics phù hợp với request chạy ở thread khác.
- [ ] Testcontainers lifecycle và exposed ports được quản lý đúng.
- [ ] WireMock mappings/request journal không bị reset chéo.
- [ ] Kafka topic, queue, consumer group và correlation ID được phân vùng.
- [ ] Mutable Spring singleton/static state được loại bỏ, reset hoặc khóa.
- [ ] JUnit resource locks được khai báo nhất quán ở mọi test truy cập resource.
- [ ] Maven/Gradle worker count không vượt khả năng CPU/RAM/container.
- [ ] Cleanup chạy khi assertion fail và có cách dọn orphan resources.
- [ ] Log có run ID và resource identity nhưng không chứa secret.
- [ ] Test suite được chạy lại ở đúng mức parallelism để xác nhận không còn race.
- [ ] Verification mismatch được phân loại trước khi retry.

## 27. Bài tập tình huống

### Tình huống A — Hai provider tests cùng chiếm cổng

Hai Pact provider tests cùng khởi động server ở cổng 8089. Một test nhận Address already in use; test còn lại đôi lúc pass với response của test kia.

**Phân tích:** Dùng Spring random port hoặc server dynamic port, lấy port từ instance và truyền cho verifier/client. Không tự dò cổng bằng socket rồi đóng trước khi server bind.

### Tình huống B — Test B mất fixture do Test A cleanup

Hai test cùng dùng database. Test A gọi deleteAll() trong cleanup, đúng lúc Test B đang gửi request.

**Phân tích:** Cleanup toàn bảng phá ownership. Tạo schema/tenant/testRunId riêng và chỉ xóa dữ liệu do test sở hữu. Nếu không thể tách, serialize nhóm test dùng database đó.

### Tình huống C — Pact JSON bị ghi đè

Hai CI jobs cùng ghi **build/pacts/order-catalog.json**; job chạy sau ghi đè file job trước trong lúc publisher còn đọc.

**Phân tích:** Output path cần phân vùng theo build/run và module. Consumer version cũng cần bất biến và khác nhau cho mỗi build; không publish Pact khác nội dung dưới cùng version.

### Tình huống D — Kafka consumer nhận message của test khác

Hai test dùng chung topic và consumer group. Test A gửi message nhưng Test B consume trước.

**Phân tích:** Dùng topic/group namespace riêng hoặc cơ chế correlation/filter được thiết kế rõ. Chỉ thêm sleep hoặc tăng timeout không giải quyết việc broker phân phối message giữa consumer cùng group.

### Tình huống E — WireMock reset mapping chéo

Test A và B dùng cùng WireMock server. BeforeEach của B reset mapping khi A đang verify.

**Phân tích:** Dynamic port không đủ nếu server vẫn dùng chung. Dùng server per test, namespace mapping không overlap hoặc resource lock bao phủ tất cả test sửa mapping/journal.

### Tình huống F — Transaction test không rollback request HTTP

Test được đánh dấu @Transactional, tạo fixture nhưng provider random-port trả 404. Test local dùng MockMvc lại pass.

**Phân tích:** Random-port request chạy ở server thread và transaction khác; fixture chưa commit nên server không nhìn thấy. Commit fixture trước request và cleanup theo namespace. MockMvc và random-port có transaction boundary khác nhau.

### Tình huống G — Test song song dùng chung Spring singleton

Một test thay giá trị trong singleton cache để giả lập provider state. Test khác đọc cache trong cùng Spring context và nhận dữ liệu sai.

**Phân tích:** Singleton mutable state đang bị chia sẻ. Tách state theo test ID, dùng bean scope phù hợp, reset đồng bộ hoặc khóa resource. Spring context cache không đồng nghĩa state trong bean được tự động reset.

### Tình huống H — Test chạy song song trong JUnit vẫn xung đột giữa CI jobs

Mỗi test dùng @ResourceLock, nhưng hai pipeline vẫn xóa cùng database schema contract_test.

**Phân tích:** JUnit lock chỉ có phạm vi engine execution/JVM, không khóa process hoặc CI job khác. Cần namespace theo build ID, database/schema riêng hoặc distributed lock nếu tài nguyên buộc phải dùng chung.

## Kết luận

Chạy song song an toàn đòi hỏi mỗi test có ranh giới sở hữu rõ cho **cổng, tệp, dữ liệu và state bên ngoài**. Dùng random port cho HTTP server, **@TempDir** cho file, namespace riêng cho database/topic, dynamic mapped port cho container, và resource lock chỉ khi tài nguyên global thực sự phải chia sẻ.

Trong Pact JVM và Spring Cloud Contract, provider verification chỉ có giá trị khi interaction được chạy trên đúng provider, đúng fixture và đúng dependency của test đó. Khi một test có thể làm thay đổi hoặc xóa tài nguyên mà test khác đang sử dụng, suite sẽ trở nên chập chờn và kết quả PASS/FAIL không còn đáng tin. Hãy thiết kế isolation trước khi tăng concurrency, quản lý cleanup theo ownership và xác nhận lại ở đúng tầng song song mà CI thực sự sử dụng.

