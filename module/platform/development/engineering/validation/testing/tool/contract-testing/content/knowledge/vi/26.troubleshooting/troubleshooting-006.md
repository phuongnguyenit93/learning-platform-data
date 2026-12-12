# Lỗi cổng động, URL gốc hoặc kết nối HTTP được tái sử dụng

Trong contract testing, một bài kiểm thử có thể thất bại dù contract và implementation đều đúng chỉ vì test gửi request tới sai cổng, ghép sai URL gốc hoặc tiếp tục dùng một kết nối HTTP đã được mở từ lần chạy trước. Những lỗi này thường xuất hiện khi Spring Boot khởi động bằng cổng động, Stub Runner cấp phát port riêng, Pact verifier cần target provider, hoặc nhiều test chạy song song và chia sẻ cấu hình HTTP client.

Các triệu chứng có thể giống lỗi API: connection refused, timeout, 404, response từ nhầm service, hoặc test chỉ fail khi chạy cả suite. Muốn chẩn đoán đúng, cần lần theo **địa chỉ mà test dự định gọi, địa chỉ server thực sự lắng nghe, URL mà client đã tạo và vòng đời của connection pool**.

Bài thuộc chương **Chẩn đoán sự cố**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là xử lý lỗi cổng động, base URL và kết nối HTTP được tái sử dụng trong provider verification, consumer test với stub, generated tests và CI/CD.

## 1. Phân biệt port, base URL và HTTP connection

Ba khái niệm này liên quan nhưng không thể thay thế cho nhau.

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Host | 127.0.0.1 hoặc localhost | Máy/interface mà client kết nối |
| Port | 49172 | Cổng TCP server đang lắng nghe |
| Scheme | http hoặc https | Giao thức và cách thiết lập kết nối |
| Base URL | http://127.0.0.1:49172 | Gốc địa chỉ để client tạo request |
| Context path | /inventory | Prefix ứng dụng được triển khai |
| Endpoint path | /api/stock/SKU-42 | Đường dẫn operation |
| Connection | TCP connection được giữ hoặc đóng | Kênh vận chuyển có thể được HTTP client tái sử dụng |
| Connection pool | Tập connection do client quản lý | Giữ các connection theo route để dùng lại |

Một request hoàn chỉnh có thể là:

```text
http://127.0.0.1:49172/inventory/api/stock/SKU-42
```

Trong đó base URL là http://127.0.0.1:49172, context path là /inventory và endpoint path là /api/stock/SKU-42.

Nếu test bỏ context path, request có thể tới đúng port nhưng nhận 404. Nếu dùng sai port, kết nối có thể bị từ chối hoặc tới một service khác. Nếu URL đúng nhưng connection cũ không còn hợp lệ, client có thể báo lỗi reset hoặc stale connection.

## 2. Vì sao dùng cổng động?

Spring Boot có thể khởi động embedded server trên cổng được hệ điều hành cấp phát bằng:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryHttpContractTest {
}
```

Cổng động tránh xung đột khi nhiều developer chạy test trên cùng máy, CI chạy nhiều job hoặc fork song song, một suite cần khởi động nhiều provider/stub server, port mặc định đang được ứng dụng khác sử dụng, hoặc test cần tạo nhiều application context độc lập.

Không nên giả định cổng là 8080 chỉ vì ứng dụng production thường dùng cổng đó. Khi dùng RANDOM_PORT, test phải lấy port thực tế được Spring Boot cấp cho context hiện tại.

### Lấy port từ Spring Boot

Trong JUnit 5:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryHttpContractTest {

    @LocalServerPort
    int port;

    @Test
    void serverHasAnAssignedPort() {
        assertThat(port).isPositive();
    }
}
```

@LocalServerPort được inject sau khi embedded server của test context khởi động. Giá trị đó mới là port mà HTTP client cần dùng.

Nếu dùng WebEnvironment.MOCK hoặc một test slice chỉ tạo MockMvc, không có embedded TCP server để inject port. Đừng dùng @LocalServerPort trong test mode không khởi động server thật.

## 3. Lỗi dùng nhầm port cố định

Một test cũ có thể viết:

```java
RestAssured.baseURI = "http://localhost";
RestAssured.port = 8080;
```

Khi suite chuyển sang RANDOM_PORT, server có thể lắng nghe ở cổng khác, còn Rest Assured vẫn gửi request tới 8080.

Triệu chứng:

- Connection refused nếu không có server ở 8080.
- Test gọi nhầm một ứng dụng developer khác đang chạy ở 8080.
- Test pass cục bộ nhưng fail trên CI.
- Kết quả thay đổi theo thứ tự test hoặc môi trường.

Sửa bằng cách lấy port runtime và truyền trực tiếp vào request:

```java
String baseUri = "http://127.0.0.1:" + port;

given()
    .baseUri(baseUri)
.when()
    .get("/api/stock/SKU-42")
.then()
    .statusCode(200);
```

Ví dụ trên dùng Rest Assured DSL. Trong dự án thực tế, có thể tạo request specification sau khi port được inject và tái sử dụng trong phạm vi test context, miễn là target không thay đổi.

Không lưu port động vào file cấu hình cố định hoặc commit một port được quan sát từ lần chạy trước.

## 4. Phân biệt cổng động của provider và cổng động của stub

Một consumer test có thể cần nhiều server:

- Consumer application chạy trên một port.
- Stub của inventory chạy trên port khác.
- Stub của pricing chạy trên port khác.
- Provider verification khởi động provider trên một port riêng.

Các port này có vòng đời độc lập. Không thể dùng port của consumer application để gọi stub provider, hoặc dùng port của stub để gọi provider thật.

Ví dụ:

```text
consumer application:  127.0.0.1:49172
inventory stub:        127.0.0.1:49173
pricing stub:          127.0.0.1:49174
provider verification: 127.0.0.1:49175
```

Tên biến nên biểu đạt rõ vai trò:

```java
int consumerPort;
int inventoryStubPort;
int pricingStubPort;
int providerVerificationPort;
```

Một biến chung tên port trong test có nhiều server dễ bị gán nhầm. Khi log, hãy in tên service cùng host/port, không chỉ in một số port đơn lẻ.

## 5. Lấy port của Spring Cloud Contract Stub Runner

Stub Runner có thể khởi chạy nhiều stub server từ artifact được cấu hình. Với port động, dùng cơ chế inject port do Stub Runner cung cấp thay vì giả định cổng mặc định.

Ví dụ:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.inventory:inventory-service:2.8.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryContractTest {

    @StubRunnerPort("inventory-service")
    int inventoryStubPort;
}
```

Trong cấu hình này, phần cuối 0 yêu cầu port động theo cú pháp Stub Runner của ví dụ. @StubRunnerPort lấy port của stub được nhận diện bởi tên tương ứng. Cách định danh artifact và API injection cần khớp phiên bản Spring Cloud Contract đang dùng.

### Những điều cần xác nhận

- Artifact đã resolve đúng group, artifact, version và classifier.
- Stub server đã được khởi động.
- Port được inject thuộc đúng stub ID.
- Client dùng port sau khi Stub Runner sẵn sàng.
- Nếu có nhiều artifact trùng tên, dùng định danh không mơ hồ.
- Không lấy port từ log của một lần chạy cũ.

Nếu test có nhiều stub, inject riêng từng port và gắn từng HTTP client với đúng provider.

## 6. Lấy port cho Pact provider verification

Với Pact JVM và JUnit 5, provider verification thường khởi động Spring Boot trên random port rồi cấu hình verifier target trong từng invocation.

Ví dụ:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ý nghĩa:

1. Spring Boot khởi động provider trong test context.
2. @LocalServerPort nhận cổng thực tế.
3. Trước mỗi interaction, Pact verification context được gắn target host/port tương ứng.
4. Verifier gửi request tới provider đang chạy.

Tên constructor/import của HttpTestTarget và cách cấu hình context phụ thuộc phiên bản Pact JVM. Điều cốt lõi là target phải được đặt bằng port runtime của đúng provider instance, không phải port mặc định hoặc port của một service khác.

Nếu ứng dụng có context path, cần cấu hình target path phù hợp với cách ứng dụng được mount. Không thêm path prefix vào cả base target và contract path nếu điều đó làm prefix xuất hiện hai lần.

## 7. MockMvc không dùng TCP port

Một nguồn nhầm lẫn khác là trộn test mode MockMvc với HTTP server thật.

```java
@SpringBootTest
@AutoConfigureMockMvc
class InventoryMvcContractTest {

    @Autowired
    MockMvc mockMvc;
}
```

Trong chế độ này, request đi qua Spring MVC trong JVM. Test không cần host/port TCP. Một số generated tests dùng Rest Assured MockMvc adapter:

```java
@BeforeEach
void configureMvc() {
    RestAssuredMockMvc.mockMvc(mockMvc);
}
```

Nếu test dùng MockMvc mà vẫn cấu hình một port HTTP ngẫu nhiên rồi gửi request qua Rest Assured HTTP client, nó đã chuyển sang một đường thực thi khác với adapter được dự định.

Ngược lại, nếu test được cấu hình chạy qua HTTP thật nhưng chỉ khởi tạo MockMvc, generated request có thể không sử dụng target mong muốn.

Hãy xác định rõ test mode:

| Mode | Target |
|---|---|
| MockMvc | MockMvc trong Spring context |
| HTTP thật | Host + port của embedded server |
| WebTestClient | Client gắn với WebFlux/application hoặc server |
| Stub Runner | Host + port của stub server |

Không cấu hình đồng thời nhiều adapter nếu generated tests chỉ dùng một loại.

## 8. Lỗi ghép base URL và endpoint path

Một URL có thể được tạo từ nhiều phần:

```text
scheme://host:port + context-path + endpoint-path + query
```

Ví dụ ứng dụng có context path /inventory, endpoint /api/stock/{sku}. URL đúng:

```text
http://127.0.0.1:49172/inventory/api/stock/SKU-42
```

Các lỗi thường gặp:

| URL được tạo | Nguyên nhân |
|---|---|
| http://127.0.0.1:49172/api/stock/SKU-42 | Thiếu context path |
| http://127.0.0.1:49172/inventory/inventory/api/stock/SKU-42 | Context path bị thêm hai lần |
| http://127.0.0.1:49172inventory/api/stock/SKU-42 | Thiếu dấu phân cách |
| http://127.0.0.1:49172//api/stock/SKU-42 | Ghép slash không nhất quán |
| http://127.0.0.1:49172/api/stock/SKU-42? | Query builder tạo dấu ? thừa hoặc rỗng |

Nên giữ base URL và path riêng, để HTTP client/URI builder xử lý việc ghép. Nếu buộc phải ghép chuỗi, chuẩn hóa slash và không tự encode path segment bằng các phép replace đơn giản.

## 9. Context path, servlet path và reverse proxy prefix

Spring Boot có thể dùng:

- server.servlet.context-path: prefix của toàn bộ web application.
- Servlet path: prefix do servlet mapping sử dụng.
- Reverse proxy/gateway prefix: prefix được thêm hoặc loại bỏ bên ngoài ứng dụng.

Ba loại prefix này không nhất thiết giống nhau.

Ví dụ:

```properties
server.servlet.context-path=/inventory
```

Nếu controller map /api/stock/{sku}, request tới embedded server phải có context path:

```text
http://localhost:49172/inventory/api/stock/SKU-42
```

Nhưng khi deploy sau gateway, public URL có thể là https://api.example.com/services/inventory/api/stock/SKU-42. Test chạy trực tiếp embedded server không tự kiểm tra gateway prefix. Cần xác định test đang kiểm tra application boundary hay public ingress boundary.

### Đừng sửa contract path để bù cho target sai

Nếu contract mô tả /api/stock/{sku} và ứng dụng có context path /inventory, cấu hình test target phải phản ánh context path. Không tự thêm prefix vào mọi contract path nếu prefix thuộc deployment configuration chứ không thuộc operation.

## 10. Rest Assured global state có thể làm test gọi nhầm server

Rest Assured có các cấu hình dùng chung như RestAssured.baseURI, RestAssured.port và RestAssured.basePath. Nếu nhiều test sửa các biến global này, test chạy song song có thể ghi đè cấu hình của nhau.

Ví dụ rủi ro:

```java
@BeforeEach
void setUp() {
    RestAssured.port = inventoryStubPort;
}
```

Một test khác đồng thời gán:

```java
@BeforeEach
void setUp() {
    RestAssured.port = pricingStubPort;
}
```

Kết quả phụ thuộc thời điểm hai thread ghi/đọc cấu hình. Test inventory có thể gửi request tới pricing stub hoặc ngược lại.

### Cách tốt hơn: request specification riêng

```java
RequestSpecification inventoryRequest =
    new RequestSpecBuilder()
        .setBaseUri("http://127.0.0.1")
        .setPort(inventoryStubPort)
        .build();

given()
    .spec(inventoryRequest)
.when()
    .get("/api/stock/SKU-42")
.then()
    .statusCode(200);
```

Request specification cục bộ giúp cấu hình host/port đi cùng request cụ thể. Nếu cần dùng Rest Assured global config trong generated tests, hãy bảo đảm suite không chạy song song trên cùng global state hoặc tách test execution/context phù hợp.

## 11. Reset global HTTP configuration sau test

Nếu dự án vẫn cần thay đổi global Rest Assured configuration, phải khôi phục sau test để tránh rò rỉ sang test tiếp theo.

Ví dụ:

```java
private int originalPort;

@BeforeEach
void configureTarget() {
    originalPort = RestAssured.port;
    RestAssured.port = port;
    RestAssured.baseURI = "http://127.0.0.1";
}

@AfterEach
void restoreTarget() {
    RestAssured.port = originalPort;
    RestAssured.reset();
}
```

Ví dụ minh họa ý tưởng; việc lưu và khôi phục toàn bộ cấu hình cần tính tới base URI, base path, authentication, filters, request specification và config khác. RestAssured.reset() có thể đặt lại nhiều global defaults; chỉ gọi nếu suite không dựa vào các cấu hình global khác cần giữ.

Giải pháp bền vững hơn vẫn là request specification riêng hoặc adapter có base URL được inject. Reset global state không làm test thread-safe nếu các test vẫn chạy song song và cùng thay đổi cấu hình.

## 12. Base path bị thêm hai lần

Giả sử contract path đã chứa /api/stock/SKU-42, nhưng base class lại đặt:

```java
RestAssured.basePath = "/api";
```

Request có thể trở thành:

```text
http://localhost:49172/api/api/stock/SKU-42
```

Khi đó server trả 404 dù port đúng. Quy tắc nên thống nhất:

- Nếu contract path chứa context/API prefix, basePath để rỗng.
- Nếu contract path chỉ chứa resource path, basePath có thể chứa prefix chung.
- Context path của ứng dụng phải được xử lý riêng với endpoint path.
- Không để cả reverse proxy prefix và application context path được thêm hai lần.

Trong provider verification, contract thường mô tả path theo API boundary. Target setup phải khớp cách provider được mount trong test environment.

## 13. localhost, 127.0.0.1 và IPv4/IPv6

localhost có thể phân giải thành IPv4 loopback hoặc IPv6 loopback tùy hệ điều hành và cấu hình. Server có thể bind trên một địa chỉ nhưng client lại kết nối tới địa chỉ khác.

Ví dụ:

- Server bind 127.0.0.1.
- Client resolve localhost thành ::1.
- Kết nối thất bại dù port đúng.

Hoặc server bind 0.0.0.0 trong container nhưng test client dùng hostname không thể resolve từ network namespace của nó.

Cách điều tra:

1. Ghi host mà server bind.
2. Ghi hostname mà client dùng.
3. Kiểm tra hostname resolve thành địa chỉ nào trong cùng môi trường test.
4. Thử dùng loopback nhất quán nếu client và server cùng host.
5. Với container, dùng host/port mapping mà runtime cung cấp.

Không thay hostname tùy tiện trước khi xác định server bind interface. Dùng 127.0.0.1 thường hữu ích cho test cùng máy, nhưng không phải địa chỉ đúng cho mọi container hoặc remote runner.

## 14. Lỗi chọn port bằng cách tự tìm một cổng còn trống

Một pattern dễ gặp là mở ServerSocket(0) để lấy port, đóng socket, rồi khởi động Spring Boot/WireMock trên port vừa lấy.

Có một khoảng thời gian giữa lúc đóng socket và lúc server bind. Process khác có thể chiếm port đó. Đây là race condition.

Không nên:

1. Tự tìm port trống.
2. Đóng socket giữ port.
3. Ghi số port ra biến.
4. Khởi động server sau đó và giả định port vẫn còn trống.

Hãy để framework quản lý random port:

- Spring Boot RANDOM_PORT.
- Stub Runner với port động.
- WireMock dynamic port.
- Testcontainers mapped port.

Nếu framework trả port sau khi server đã start, sử dụng giá trị đó. Không tạo cơ chế reserve-port thủ công trừ khi framework yêu cầu và giữ socket reservation xuyên suốt.

## 15. WireMock và dynamic port

Một test dùng WireMock trực tiếp có thể cấu hình port động, ví dụ với Spring Cloud Contract WireMock integration hoặc WireMock JUnit extension tùy dependency version.

Mẫu khái niệm:

```java
@AutoConfigureWireMock(port = 0)
@SpringBootTest
class InventoryWireMockTest {

    @Value("wiremock.server.port")
    int wireMockPort;
}
```

Tên property và annotation phụ thuộc integration được dùng. Với WireMock JUnit extension, API có thể cung cấp runtime port qua extension instance. Không lấy port từ property của integration khác.

Nếu vừa dùng Stub Runner vừa tự khởi chạy WireMock, cần biết service nào đang sở hữu từng server. Tránh tạo hai stub server cho cùng provider rồi client không rõ phải gọi server nào.

## 16. Kết nối HTTP được tái sử dụng là gì?

HTTP client thường tái sử dụng TCP connection để giảm chi phí handshake và tăng hiệu năng. Một connection có thể được giữ trong pool và dùng cho nhiều request tới cùng route.

Các thành phần như Spring RestClient với underlying request factory, RestTemplate dùng Apache HttpClient hoặc request factory khác, WebClient dùng Reactor Netty connection pool, Apache HttpClient/OkHttp và Pact/Rest Assured HTTP clients có thể duy trì hoặc tái sử dụng kết nối tùy cấu hình và implementation.

Tái sử dụng connection là hành vi bình thường. Vấn đề xảy ra khi **client giữ một connection hoặc route configuration không còn phù hợp với server hiện tại**.

Ví dụ:

1. Test khởi động provider ở port 49172.
2. HTTP client tạo connection pool tới localhost:49172.
3. Spring context bị đóng hoặc provider server restart.
4. Test khác khởi động server mới ở port 49218.
5. Client cũ vẫn giữ base URL hoặc pool state cũ.
6. Request tiếp theo gửi tới port cũ hoặc thử dùng một socket đã đóng.

## 17. Dấu hiệu stale connection hoặc connection pool cũ

Các lỗi thường gặp:

| Triệu chứng | Khả năng |
|---|---|
| Lần gọi đầu PASS, lần sau reset | Server đóng keep-alive connection hoặc pool giữ socket cũ |
| Connection reset by peer | Socket bị peer đóng trong khi client đang dùng |
| NoHttpResponseException | Client không nhận response hợp lệ từ connection đã lấy khỏi pool |
| Timeout sau khi server restart | Client chờ trên connection cũ hoặc server mới chưa sẵn sàng |
| Test chỉ fail khi chạy suite | Shared client/global state hoặc context reuse |
| Test gọi port của lần chạy trước | Base URL/client được tạo từ port cũ |
| Response từ instance khác | Port được tái sử dụng hoặc client trỏ nhầm route |

Không phải mọi lỗi reset đều là stale connection. Có thể server crash, request timeout, TLS mismatch hoặc proxy đóng socket. Cần đối chiếu log server và client trước khi kết luận.

## 18. Connection pool không tự biết base URL mới của test

Một HTTP client thường được tạo cùng base URL/configuration tại thời điểm khởi tạo. Nếu test thay port sau đó nhưng vẫn giữ client cũ, client không tự động chuyển sang port mới.

Ví dụ:

```java
RestClient client = RestClient.builder()
    .baseUrl("http://localhost:49172")
    .build();

// Server sau đó restart ở port 49218.
// Client này vẫn được cấu hình với port 49172.
```

Cách xử lý là tạo client từ port runtime hiện tại hoặc inject base URL qua cấu hình test được khởi tạo đúng lifecycle.

Ví dụ:

```java
RestClient clientFor(int port) {
    return RestClient.builder()
        .baseUrl("http://127.0.0.1:" + port)
        .build();
}
```

Nếu client dùng connection pool riêng, đóng/dispose pool khi test context kết thúc. Không tạo pool mới trong từng request nếu có thể tái sử dụng trong một context ổn định; hãy quản lý vòng đời rõ ràng.

## 19. Spring TestContext cache và cổng động

Spring TestContext Framework có thể cache ApplicationContext để các test class có cùng cấu hình dùng lại context. Khi context được cache, embedded server và port của nó cũng có thể tiếp tục được dùng.

Điều này có hai hệ quả:

- Hai test class dùng cùng context có thể thấy cùng port; đó là bình thường nếu cùng server instance.
- Nếu context bị đóng/recreated, port có thể đổi; client/global state giữ port cũ sẽ lỗi.

Không nên giả định mỗi test method luôn có một port mới. Port thuộc về application context/server lifecycle, không phải một giá trị ngẫu nhiên độc lập cho từng method.

### Khi dùng @DirtiesContext

```java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryContextTest {
}
```

@DirtiesContext đánh dấu context cần loại khỏi cache theo phạm vi cấu hình. Khi context được khởi động lại, port có thể khác. Mọi client hoặc static configuration phụ thuộc port cũ cần được tái tạo.

Không thêm @DirtiesContext như một cách chữa mọi lỗi. Nó làm tăng thời gian khởi động và có thể che vấn đề lifecycle hoặc shared state. Chỉ dùng khi test thực sự làm thay đổi context khiến không thể tái sử dụng.

## 20. Đóng response body và giải phóng connection đúng cách

HTTP client có connection pool thường cần response body được consume hoặc close để connection được trả lại pool. Nếu response stream bị bỏ quên, pool có thể cạn connection hoặc connection không được tái sử dụng đúng cách.

Với client streaming/low-level, cần đóng response trong try-with-resources hoặc API tương ứng. Với Spring RestClient, các method đọc body thành object/string thường consume response trong quá trình mapping. Với WebClient, subscription và body consumption cần được quản lý đúng.

Ví dụ với Java HttpClient:

```java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);

assertThat(response.statusCode()).isEqualTo(200);
```

Body handler đã đọc body thành String. Nếu dùng InputStream body handler, phải đóng stream sau khi đọc.

Không dùng connection pool nhỏ hơn số request đồng thời mà không hiểu tác động. Nếu suite chạy song song nhiều interactions, pool exhaustion có thể xuất hiện như timeout dù provider vẫn hoạt động.

## 21. Keep-alive và server restart

HTTP/1.1 thường hỗ trợ persistent connection. Server có thể đóng connection khi idle timeout, context shutdown hoặc resource limit. Client có thể chưa biết socket đã bị đóng cho tới lần gửi request tiếp theo.

Trong test, nếu server restart giữa các interactions:

- Đợi server mới sẵn sàng trước khi gửi request.
- Tạo client/connection pool mới nếu target thay đổi.
- Đóng client/pool cũ theo lifecycle.
- Không tái sử dụng connection qua lần restart nếu framework không bảo đảm.
- Tránh restart provider trong khi generated tests còn đang chạy.

Với HTTP/2, connection có thể multiplex nhiều stream; việc server shutdown, GOAWAY hoặc connection pool reconfiguration cũng cần được quản lý. Đừng giả định mọi lỗi connection reuse chỉ là HTTP/1.1 keep-alive.

## 22. Không dùng sleep cố định để chờ server

Một cách chữa tạm thời thường thấy:

```java
Thread.sleep(2000);
```

Sleep cố định không chứng minh server đã sẵn sàng. Trên máy nhanh, nó lãng phí thời gian; trên CI chậm, hai giây có thể không đủ.

Nên dùng readiness signal:

- Spring TestContext chỉ bắt đầu test sau khi application context và embedded server khởi động thành công.
- Stub Runner cung cấp lifecycle để khởi động stub; lấy port sau khi context được tạo.
- Testcontainers có wait strategy.
- Với process tự quản lý, poll health endpoint hoặc socket readiness với timeout hữu hạn.

Readiness check cần gọi đúng host/port mới. Không kiểm tra một cổng mặc định rồi gửi test tới cổng khác.

## 23. Base URL và client bị giữ trong singleton Spring bean

Consumer application thường tạo HTTP client bean một lần:

```java
@Configuration
class InventoryClientConfiguration {

    @Bean
    RestClient inventoryRestClient(
        @Value("inventory.base-url") String baseUrl
    ) {
        return RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }
}
```

Nếu test context được tạo với base URL mặc định rồi sau đó Stub Runner mới cấp port, bean đã tạo có thể vẫn giữ URL cũ.

Cách giải quyết:

- Cung cấp property đúng trước khi client bean được tạo.
- Dùng cơ chế dynamic property source/context customization phù hợp lifecycle.
- Hoặc tạo adapter/client trong test sau khi có port.
- Không thay property sau khi singleton bean đã được khởi tạo rồi kỳ vọng bean tự cập nhật.
- Nếu test cần thay target giữa các trường hợp, thiết kế factory/provider cho HTTP client thay vì giữ một base URL immutable cũ.

Điểm mấu chốt là **thời điểm cấu hình URL phải trước thời điểm tạo client**.

## 24. DynamicPropertySource và thứ tự khởi động

Với Testcontainers hoặc resource động khác, Spring cần biết URL/port trước khi khởi tạo bean phụ thuộc vào nó.

Mẫu khái niệm:

```java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "inventory.base-url",
        () -> "http://" + inventoryContainer.getHost()
            + ":" + inventoryContainer.getMappedPort(8080)
    );
}
```

Đây là ví dụ cho Testcontainers khi container đã được khởi động theo lifecycle phù hợp. Không gọi getMappedPort trước khi container start. Cách khai báo container và extension phải bảo đảm container sẵn sàng trước lúc Spring resolve property.

Với Stub Runner, không mặc định dùng DynamicPropertySource để lấy port nếu Stub Runner được khởi động sau thời điểm Spring cần property. Chọn cơ chế integration được SCC hỗ trợ hoặc cấu hình adapter trong lifecycle test phù hợp. Tránh vòng phụ thuộc: Spring cần URL để tạo bean, nhưng URL chỉ có sau khi context đã khởi động.

## 25. Nhiều test chạy song song và chia sẻ target

Khi JUnit chạy song song, những cấu hình mutable dùng chung có thể gây race:

- RestAssured.port hoặc baseURI là global.
- Một static HTTP client giữ base URL.
- Shared WireMock instance bị reset giữa tests.
- Hai test dùng chung port cố định.
- Fixture reset database trong lúc test khác đang gọi.
- Một context bị đóng khi test khác còn dùng bean/client của nó.

Các biện pháp:

1. Ưu tiên request specification và client theo test context.
2. Dùng port động do framework cấp.
3. Không sửa static HTTP configuration trong test song song.
4. Tách stub instance hoặc namespace dữ liệu khi cần.
5. Không đóng shared application context trong khi test khác còn dùng.
6. Nếu thư viện chỉ có global mutable state, tắt parallelism cho nhóm test đó hoặc cô lập JVM/fork.
7. Ghi rõ target/port cho từng test class để điều tra.

Không mặc định tắt toàn bộ test parallelism nếu chỉ một nhóm sử dụng global state. Có thể cô lập đúng nhóm contract tests có cấu hình không thread-safe.

## 26. Đóng gói lỗi theo triệu chứng

Bảng dưới giúp phân biệt nhanh các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần xem |
|---|---|---|
| Connection refused | Sai port, server chưa start, bind interface sai | Server startup log, runtime port |
| Connect timeout | Host/network route, firewall, server không accept | Client connect timeout, socket/listener |
| Read timeout | Server xử lý lâu, dependency treo, response không hoàn tất | Server request log, dependency timing |
| 404 | Port đúng nhưng path/context path sai hoặc stub không có mapping | Actual URL, context path, mapping log |
| 401/403 | Request tới đúng service nhưng security không phù hợp | Auth header, security log |
| Connection reset | Server đóng socket, restart, stale keep-alive | Server lifecycle, pool diagnostics |
| NoHttpResponseException | Client lấy connection không còn hợp lệ | Pool state, idle timeout |
| Response từ service lạ | Port bị gán nhầm hoặc cố định trùng service khác | PID/listener, response headers |
| Chỉ fail khi chạy song song | Global config/port/fixture race | Thread logs, test ordering |
| Chỉ fail sau @DirtiesContext | Client giữ port/context cũ | Context lifecycle, client creation |
| Stub Runner không có port | Stub artifact chưa start hoặc ID sai | Stub Runner startup log, resolved coordinates |
| Test PASS local, FAIL CI | Profile, port binding, IPv4/IPv6, cache | Runtime config và resolved target |

Phân biệt connect timeout với read timeout: connect timeout xảy ra trước khi kết nối được thiết lập; read timeout xảy ra sau khi kết nối đã thành công nhưng client chờ dữ liệu response.

## 27. Quy trình chẩn đoán theo thứ tự

Khi một contract test gặp lỗi port/base URL/connection reuse, không sửa nhiều cấu hình cùng lúc. Đi theo thứ tự:

### Bước 1: Xác định server cần gọi

Ghi rõ service name, test mode và lifecycle owner: Spring Boot provider, Stub Runner, WireMock, Testcontainers hay deployed environment.

### Bước 2: Xác nhận server đã sẵn sàng

Tìm startup log hoặc readiness signal. Không dựa vào cổng mặc định hay sleep cố định.

### Bước 3: Lấy địa chỉ thực tế

Ghi host và port do framework trả về. Với container, dùng mapped host/port; với Spring Boot, dùng LocalServerPort; với Stub Runner, dùng port injection tương ứng.

### Bước 4: In URL cuối cùng

Log scheme, host, port, context path, base path, endpoint path và query đã chuẩn hóa. Che token hoặc dữ liệu nhạy cảm.

### Bước 5: Kiểm tra request target

Xác nhận HTTP client đang dùng đúng URL. Với Pact, kiểm tra verifier target; với SCC generated tests, kiểm tra adapter/mode; với consumer Stub Runner, kiểm tra stub port.

### Bước 6: Kiểm tra connection lifecycle

Nếu URL đúng nhưng lỗi reset/timeout sau lần gọi đầu, kiểm tra connection pool, keep-alive, response body và server restart.

### Bước 7: Kiểm tra concurrency và context reuse

Xem có static config, singleton client, test parallel hoặc Spring context cache/eviction không.

### Bước 8: Phân loại kết quả

- Lỗi transport: chưa chứng minh được contract mismatch.
- HTTP response sai status/path: có thể là routing/config hoặc behavior mismatch.
- Response nhận được nhưng schema/body khác: điều tra contract và implementation.
- Stub mapping mismatch: consumer request có thể không khớp contract hoặc tải sai stub version.

Chỉ kết luận contract failure sau khi xác nhận request đã tới đúng target và response thực tế đã được thu thập.

## 28. Log gì để điều tra mà không lộ dữ liệu nhạy cảm?

Một log hữu ích có thể ghi:

```text
testClass=InventoryPactVerificationTest
service=inventory-service
targetHost=127.0.0.1
targetPort=49172
contextPath=/inventory
endpoint=/api/stock/SKU-42
httpClient=RestAssured
testMode=RANDOM_PORT
providerVersion=8f3a1c9d
attempt=1
```

Với Stub Runner:

```text
consumer=order-service
stubCoordinate=com.example.inventory:inventory-service:2.8.0:stubs
stubMode=REMOTE
stubHost=127.0.0.1
stubPort=49173
```

Không log Authorization header, access token, password, private key hoặc body có dữ liệu cá nhân. Nếu cần correlation ID, dùng giá trị test giả.

Ghi request URL đã chuẩn hóa thường đủ để phát hiện sai prefix/port. Nếu log cả query, loại bỏ token hoặc thông tin bí mật trong query parameters.

## 29. Timeout và retry phải có chủ đích

Một client cần timeout riêng:

- Connect timeout: thời gian tối đa để thiết lập TCP connection.
- Response/read timeout: thời gian tối đa chờ dữ liệu.
- Pool acquisition timeout: thời gian chờ lấy connection từ pool.
- Overall test timeout: giới hạn tổng thời gian test.

Nếu timeout quá ngắn, CI chậm có thể fail giả. Nếu quá dài, lỗi server/port sai làm pipeline treo lâu.

Retry cũng cần cẩn trọng:

- Request GET thường có thể retry nếu policy cho phép.
- POST/PUT có thể tạo side effect hoặc lặp thao tác nếu provider đã xử lý nhưng response bị mất.
- Contract verification không nên retry vô hạn vì có thể che lỗi connection lifecycle.
- Retry không sửa được base URL sai hoặc port không tồn tại.

Khi test dùng stub, một retry có thể khiến request được gửi nhiều lần và làm thay đổi mapping scenario/state nếu stub được cấu hình sequence. Đặt retry policy rõ ràng và report số lần thử.

## 30. HTTP/HTTPS và TLS mismatch

Một base URL sai scheme cũng tạo lỗi kết nối:

- Server test chỉ chạy HTTP nhưng client dùng HTTPS.
- Server bật TLS nhưng client dùng HTTP.
- Certificate test không được trust.
- Hostname certificate không khớp host client.
- Proxy môi trường chèn TLS hoặc routing không mong muốn.

Kiểm tra scheme trước khi điều tra matcher. https://localhost:49172 không tương đương http://localhost:49172.

Trong test nội bộ, dùng HTTP nếu server test được cấu hình HTTP. Nếu contract hoặc gateway test cần TLS, cấu hình certificate/test truststore riêng và giữ hostname/SAN phù hợp. Không tắt certificate validation toàn cục để làm test xanh.

## 31. Context path và proxy prefix trong Pact/SCC

Contract thường mô tả endpoint path theo API contract. Nhưng provider có thể được deploy dưới context path, hoặc public traffic đi qua gateway thêm prefix.

Ví dụ:

- Contract path: /api/stock/{sku}.
- Embedded provider context path: /inventory.
- Public gateway prefix: /services.

Test trực tiếp provider có thể gọi /inventory/api/stock/SKU-42. Test qua gateway có thể gọi /services/inventory/api/stock/SKU-42. Cần xác định boundary mà contract đại diện.

Nếu contract mô tả path sau gateway rewrite, provider verifier trực tiếp vào app cần cấu hình target tương ứng hoặc test qua gateway. Không thay đổi path contract chỉ để khớp một test target đang cấu hình sai.

## 32. Cách cấu hình client ổn định trong Spring

Một cách rõ ràng là bind base URL từ property và tạo client trong application context:

```java
@Configuration
class InventoryClientConfiguration {

    @Bean
    RestClient inventoryRestClient(
        @Value("inventory.base-url") String baseUrl
    ) {
        return RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }
}
```

Nếu test context được tạo với base URL mặc định rồi sau đó Stub Runner mới cấp port, bean đã tạo có thể vẫn giữ URL cũ. Cần cung cấp property đúng trước khi client bean được tạo, dùng cơ chế dynamic property source/context customization phù hợp lifecycle, hoặc tạo adapter/client trong test sau khi có port.

Không thay property sau khi singleton client đã được khởi tạo rồi kỳ vọng bean tự cập nhật. Đối với nhiều provider, mỗi client cần property riêng như inventory.base-url và pricing.base-url.

## 33. Kiểm tra lại target sau khi context được tái sử dụng

Nếu Spring context được cache, port của server có thể vẫn giữ nguyên giữa nhiều test class. Nếu context bị đóng và tạo lại, port có thể đổi.

Một test nên lấy port từ context hiện tại qua injection thay vì giữ nó trong:

- Static field.
- Singleton ngoài Spring context.
- File tạm dùng chung.
- System property không được reset.
- Biến global trong HTTP library.

Nếu có client được tạo trong BeforeAll static và context/port thay đổi giữa các class, client có thể giữ target cũ. Chuyển việc tạo client về lifecycle phù hợp với context hoặc dùng factory nhận port hiện tại.

## 34. Container và port mapping

Trong Docker/Testcontainers, port bên trong container không nhất thiết bằng port host mà test process truy cập.

Ví dụ container lắng nghe port 8080, runtime map ra host port 49175. Test chạy ngoài container cần dùng host và mapped port:

```java
String baseUrl = "http://"
    + container.getHost()
    + ":"
    + container.getMappedPort(8080);
```

Không dùng localhost:8080 từ host nếu port chỉ được expose qua mapping động. Ngược lại, nếu consumer và stub cùng ở Docker network, hostname service và container port có thể là địa chỉ đúng hơn host mapped port.

Xác định test process đang chạy ở đâu: trên host runner, trong một container riêng, trong cùng network với provider/stub, hay trên remote CI agent. Địa chỉ đúng phụ thuộc network namespace, không chỉ phụ thuộc port mà container log hiển thị.

## 35. Lỗi cổng động khi chạy nhiều fork hoặc nhiều module Maven/Gradle

Một build multi-module có thể chạy nhiều test task đồng thời. Mỗi module khởi động provider/stub riêng. Cần tránh:

- Chia sẻ một file chứa port giữa các module.
- Đọc system property được ghi bởi fork khác.
- Dùng một static port trong nhiều test JVM.
- Dùng chung WireMock server nhưng reset mappings từ module khác.
- Dùng chung container nhưng đóng sớm khi module khác còn dùng.

Mỗi test process nên nhận port từ server instance của chính nó và truyền qua dependency injection/lifecycle. Nếu cần chia sẻ service giữa module, hãy định nghĩa một test fixture lifecycle có owner rõ ràng và đảm bảo các module không tự ý dừng service.

## 36. Ví dụ: sửa test Pact dùng nhầm port

Code lỗi:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }
}
```

Biến port được inject nhưng không được dùng. Verifier vẫn gửi request tới 8080.

Sửa:

```java
@BeforeEach
void configure(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
```

Sau đó kiểm tra context path nếu có và xác nhận verifier đang dùng đúng target. Không chỉ dựa vào việc Spring Boot đã khởi động thành công; phải xác nhận Pact request thực sự tới port runtime.

## 37. Ví dụ: sửa consumer test giữ port Stub Runner cũ

Code lỗi về mặt lifecycle:

```java
static RestClient inventoryClient =
    RestClient.create("http://localhost:8080");
```

Test sau đó khởi chạy Stub Runner trên port động nhưng static client vẫn gọi 8080.

Sửa theo hướng tạo client từ port được inject:

```java
RestClient inventoryClient;

@BeforeEach
void configureClient() {
    inventoryClient = RestClient.builder()
        .baseUrl("http://127.0.0.1:" + inventoryStubPort)
        .build();
}
```

Nếu client dùng underlying connection pool cần đóng, hãy quản lý nó bằng lifecycle tương ứng. Không giữ client tĩnh qua nhiều test contexts nếu target có thể thay đổi.

## 38. Khi nào nên đóng hoặc tạo mới HTTP client?

Không phải cứ test xong một request là phải tạo client mới. Client và pool được thiết kế để tái sử dụng khi route/server ổn định.

| Tình huống | Hành động phù hợp |
|---|---|
| Nhiều request tới cùng server trong một test context | Tái sử dụng client/pool |
| Stub/provider có port mới sau restart | Tạo client hoặc route config mới |
| Test context bị đóng | Đóng resource do context sở hữu |
| Server giữ nguyên nhưng test chỉ đổi path | Có thể giữ client |
| Connection pool bị stale sau server restart | Evict/close pool và tạo lại khi cần |
| Tests chạy song song với target khác nhau | Client/spec riêng cho từng target |
| Response stream chưa được consume | Đóng/consume response trước khi trả connection |
| Container bị stop/recreate | Cập nhật host/mapped port và client |

Quản lý connection pool là trách nhiệm của client owner. Nếu dùng connection factory/pool do Spring quản lý, hãy để bean lifecycle đóng nó; nếu tự tạo client trong test, đừng để resource sống qua context không còn hiệu lực.

## 39. Checklist chẩn đoán nhanh

Khi test gặp lỗi port hoặc connection, lần lượt xác nhận:

| Kiểm tra | Câu hỏi |
|---|---|
| Server identity | Test định gọi provider, consumer hay stub nào? |
| Test mode | MockMvc, HTTP thật, Pact target hay Stub Runner? |
| Server readiness | Server đã start và lắng nghe chưa? |
| Runtime port | Port được lấy từ instance hiện tại chưa? |
| Host binding | Server và client dùng địa chỉ tương thích không? |
| Base URL | Scheme, host và port có đúng không? |
| Context path | Prefix có thiếu hoặc bị thêm hai lần không? |
| Endpoint path | Contract path có bị basePath lặp không? |
| Port ownership | Port có thuộc đúng service không? |
| Client lifecycle | Client được tạo sau khi có URL hiện tại chưa? |
| Connection pool | Có giữ socket cũ sau restart không? |
| Response body | Stream có được consume/close không? |
| Parallel tests | Có global/static configuration bị race không? |
| Context cache | Context có được reuse hoặc recreate không? |
| Container mapping | Đang dùng host/mapped port hay container port đúng network? |
| Diagnostics | Log có URL đã chuẩn hóa và service identity không? |

## 40. Ghi nhớ

Lỗi cổng động, URL gốc và kết nối HTTP được tái sử dụng thường xuất phát từ việc các thành phần có vòng đời khác nhau bị coi như một cấu hình cố định. Spring Boot có thể cấp port mới cho application context; Stub Runner cấp port cho từng stub; Pact verifier cần target đúng provider; HTTP client có thể giữ base URL và connection pool từ lần khởi tạo trước.

Cách xử lý đáng tin cậy là:

- Lấy port từ server instance hiện tại qua LocalServerPort, StubRunnerPort hoặc API tương ứng.
- Phân biệt MockMvc với HTTP thật; MockMvc không cần TCP port.
- Ghép scheme, host, port, context path và endpoint path đúng một lần.
- Không dùng static/global Rest Assured config khi test song song nếu chưa cô lập.
- Tạo HTTP client sau khi target đã sẵn sàng; đóng pool theo lifecycle khi server/context kết thúc.
- Phân biệt lỗi connect, read timeout, 404 routing và stale connection.
- Ghi URL/target đã chuẩn hóa nhưng không log credential.
- Dùng readiness signal thay cho sleep cố định.

Trong Java/Spring contract testing, hãy coi **server instance, target URL và HTTP client là ba tài nguyên có lifecycle liên quan nhưng riêng biệt**. Khi mỗi test sử dụng đúng port của server hiện tại và client không mang theo route/connection cũ, các lỗi chỉ xuất hiện ngẫu nhiên trên CI hoặc khi chạy song song sẽ dễ tái hiện và xử lý hơn.
