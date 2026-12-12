# Kiểm thử consumer bằng stub đã được provider xác minh

Consumer thường được phát triển và phát hành độc lập với provider. Nhóm consumer cần kiểm tra cách ứng dụng tạo request, đọc response, xử lý lỗi và phối hợp với nghiệp vụ mà không phải khởi động toàn bộ hệ thống provider trong mỗi lần chạy test. Stub do Spring Cloud Contract (SCC) sinh ra giúp mô phỏng HTTP API theo hợp đồng đã thống nhất.

Tuy nhiên, một stub chỉ đáng tin khi nhóm biết **nó được sinh từ contract revision nào và provider implementation đã vượt qua kiểm thử hợp đồng tương ứng hay chưa**. Nếu consumer tải một stub mới được publish trước khi provider tests hoàn tất, hoặc dùng một version snapshot thay đổi nội dung, test có thể xanh với một hành vi mà provider thực tế chưa đáp ứng.

Bài thuộc chương **Stub Runner**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là sử dụng Spring Cloud Contract Stub Runner để tải và khởi chạy stub có version cụ thể, sau khi pipeline provider đã chạy generated contract tests thành công; từ đó kiểm tra consumer trong môi trường cô lập, có thể tái lập và truy nguyên.

## 1. Stub đã được provider xác minh có nghĩa là gì?

Với Spring Cloud Contract, provider thường sở hữu source contract. Từ contract đó, plugin tạo hai đầu ra liên quan:

- **Generated provider tests:** test gửi request vào implementation provider và kiểm tra response theo contract.
- **Stub mappings:** mô tả request/response để một stub server mô phỏng hành vi đã định nghĩa.

Khi generated provider tests chạy thành công, provider implementation tại build đó đã đáp ứng các tương tác được mô tả trong contract. Nếu pipeline chỉ publish stubs JAR sau khi các test này PASS, consumer có thể tải stub artifact từ một kênh phát hành đã được kiểm soát.

```mermaid
flowchart TD
    A[Provider contract source] --> B[Generate provider tests]
    A --> C[Generate stub mappings]
    B --> D[Run tests against real provider]
    D -->|PASS| E[Promote/publish verified stubs]
    D -->|FAIL| X[Block release publication]
    E --> F[(Maven artifact repository)]
    F --> G[Consumer Stub Runner]
    G --> H[Consumer integration tests]
    H --> I[Consumer test report]
```

Có ba điều cần phân biệt:

1. Contract source định nghĩa hành vi được mong đợi.
2. Generated provider tests kiểm tra provider implementation có đáp ứng contract đó hay không.
3. Stub là mô phỏng được sinh từ contract, giúp consumer kiểm tra cách tích hợp với hành vi đã thống nhất.

**Stub Runner không tự xác minh provider.** Nó tải artifact và khởi chạy stub server. Trạng thái “đã được provider xác minh” phải được bảo đảm bởi quy trình publish/promote, versioning và provenance của artifact. Nếu ai đó publish stub trước khi provider tests PASS, Stub Runner vẫn có thể tải và chạy artifact đó.

## 2. Phân biệt consumer test với provider verification

Hai phía có mục tiêu khác nhau:

| Kiểm thử | Chạy thành phần nào? | Câu hỏi được trả lời |
|---|---|---|
| Provider contract verification | Provider implementation thật | Provider có đáp ứng contract đã công bố không? |
| Consumer test với stub | Consumer code + stub server | Consumer có gửi request và xử lý response theo contract không? |
| End-to-end test | Nhiều thành phần được triển khai cùng nhau | Luồng tích hợp tổng thể có hoạt động trong môi trường đó không? |

Ví dụ với order-service gọi inventory-service:

- Provider verification khởi động inventory-service, gửi GET /api/stock/SKU-42 và kiểm tra response thực tế.
- Consumer test khởi động stub inventory-service từ stubs JAR đã publish, rồi kiểm tra order-service xử lý kết quả tồn kho.
- End-to-end test có thể triển khai cả hai service trong một môi trường tích hợp.

Consumer test PASS với stub **không chứng minh provider runtime đang hoạt động**. Provider verification PASS cũng **không chứng minh consumer đã xử lý response đúng**. Hai kết quả bổ sung cho nhau.

## 3. Chuỗi tin cậy từ contract tới consumer test

Một luồng phân phối đáng tin nên có các bước:

1. Provider cập nhật contract source trong repository của mình.
2. SCC sinh provider tests và stub mappings từ cùng contract revision.
3. Provider build chạy generated tests trên implementation thật.
4. Pipeline chỉ cho phép publish/promote stubs JAR khi generated tests PASS.
5. Stubs JAR được publish với version bất biến và provenance.
6. Consumer chọn đúng version đã được provider xác minh.
7. Stub Runner tải artifact và khởi chạy stub server.
8. Consumer tests chạy và lưu version/digest stub đã dùng.

Nếu có thay đổi contract mới nhưng provider tests thất bại, pipeline không nên phát hành stub đó như một bản verified. Consumer tiếp tục dùng artifact verified gần nhất theo policy hoặc giữ build ở trạng thái blocked nếu bắt buộc phải dùng version mới.

### Hai cổng độc lập

- **Provider gate:** generated provider tests phải PASS trước khi stub được promote vào repository/kênh verified.
- **Consumer gate:** consumer tests phải PASS với đúng stub version mà consumer dự định hỗ trợ.

Một cổng không thay thế cổng còn lại.

## 4. Artifact stub được phân phối ở đâu?

Spring Cloud Contract thường đóng gói stub mappings thành JAR có classifier stubs, sau đó publish lên Maven-compatible repository như Nexus, Artifactory hoặc GitHub Packages.

Ví dụ tọa độ:

```text
groupId    = com.example.inventory
artifactId = inventory-service
version    = 2.8.0
classifier = stubs
extension  = jar
```

Consumer có thể tải artifact theo tọa độ:

```text
com.example.inventory:inventory-service:2.8.0:stubs
```

Artifact repository cung cấp cơ chế phân phối và versioning. Nó không tự biết provider tests đã PASS hay chưa. Trách nhiệm gắn trạng thái verified thuộc về pipeline và chính sách repository:

- Chỉ provider pipeline có quyền publish/promote stubs.
- Release version không được overwrite.
- Artifact được publish vào verified/release repository sau khi test đạt.
- Snapshot hoặc candidate chưa được xác minh phải nằm ở kênh riêng.
- Build metadata lưu source commit, provider version, build URL và checksum.

## 5. Chuẩn bị contract và generated provider tests ở phía provider

Giả sử inventory-service cung cấp endpoint:

```http
GET /api/stock/SKU-42
Accept: application/json
```

Response khi SKU có tồn kho:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "availableQuantity": 5
}
```

Một contract Groovy minh họa:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Returns available stock for a SKU"

    request {
        method GET()
        url "/api/stock/SKU-42"
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            availableQuantity: 5
        )
    }
}
```

Plugin SCC dùng contract source để sinh provider test và stub mapping. Provider generated test phải gọi application thật trong test context, với fixture phù hợp, để chứng minh endpoint trả đúng status, header và body.

Ví dụ này minh họa một interaction thành công. Contract thực tế có thể có thêm interaction cho SKU không tồn tại, hết hàng, request không hợp lệ hoặc authorization failure nếu đó là hành vi consumer cần.

## 6. Provider pipeline phải kiểm tra trước khi publish

Một pipeline provider có thể tổ chức theo thứ tự:

| Giai đoạn | Việc thực hiện | Điều kiện đi tiếp |
|---|---|---|
| Checkout | Lấy đúng source commit | Revision xác định |
| Generate | Sinh provider tests và stub mappings | Generation thành công |
| Compile | Compile implementation và generated tests | Không có lỗi compile |
| Verify | Chạy generated tests trên provider | Tất cả contract tests đạt |
| Package | Đóng gói stubs JAR và provider artifact | Đúng contract revision |
| Publish | Đưa artifact vào verified repository | Version bất biến, provenance đủ |
| Announce | Thông báo consumer có version mới | Artifact đã sẵn sàng tải |

Không publish stub release như đã xác minh nếu generated provider tests thất bại. Nếu cần lưu artifact để debug, có thể publish vào repository quarantine hoặc CI artifact tạm thời, nhưng không để consumer release pipeline chọn nhầm nó.

### Một lần build, một danh tính

Provider version và stub version cần truy nguyên về cùng source contract revision. Manifest có thể ghi:

```json
{
  "provider": "inventory-service",
  "providerVersion": "2.8.0",
  "sourceCommit": "8f3a1c9d4b2e7a6f",
  "buildRun": "run-842",
  "providerTests": "PASS",
  "stubArtifact": {
    "coordinate": "com.example.inventory:inventory-service:2.8.0:stubs",
    "sha256": "4c91..."
  }
}
```

Đây là manifest minh họa do CI tạo, không phải schema mặc định của SCC. Giá trị phải được lấy từ build thực tế, không nhập thủ công.

## 7. Stub Runner làm gì ở phía consumer?

Spring Cloud Contract Stub Runner giúp consumer test:

- Resolve stubs artifact theo tọa độ.
- Tải artifact từ repository khi dùng remote mode.
- Đọc mappings trong stubs JAR.
- Khởi chạy stub server, thường dựa trên WireMock.
- Cung cấp port để consumer gửi request.
- Dừng stub server theo lifecycle test context.

Nhờ đó consumer không cần khởi động inventory-service thật hoặc tự viết một mock server riêng cho mỗi endpoint.

Stub Runner không:

- Chạy generated provider tests.
- Kiểm tra provider artifact đang chạy có đúng version hay không.
- Hỏi Maven repository xem provider verification đã PASS chưa.
- Thay thế Pact Broker compatibility Matrix.
- Chứng minh business logic của provider ngoài các tương tác có trong stub mappings.

Vì vậy, **chất lượng stub phụ thuộc vào contract source và cổng publish**, còn việc tải đúng stub phụ thuộc vào cấu hình version/repository của consumer.

## 8. Cấu hình Stub Runner bằng annotation

Một consumer integration test có thể dùng AutoConfigureStubRunner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.inventory:inventory-service:2.8.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryContractTest {
    // Consumer test code
}
```

Chuỗi ids minh họa group, artifact, version, classifier và port. Port 0 yêu cầu cấp port động để giảm xung đột khi chạy song song. Cú pháp chi tiết cần khớp phiên bản Spring Cloud Contract được dự án pin.

Các chế độ thường dùng:

| stubsMode | Nguồn tải | Khi phù hợp |
|---|---|---|
| REMOTE | Maven-compatible repository đã cấu hình | CI hoặc môi trường cần tải artifact đã publish |
| LOCAL | Local Maven repository | Phát triển cục bộ sau khi artifact đã được cài vào local repository |
| CLASSPATH | Stub có sẵn trên classpath | Một số test setup đóng gói stub cùng test application |

Đối với release CI, REMOTE với version cụ thể thường giúp kiểm tra chính artifact đã được publish. LOCAL tiện cho vòng phát triển nhưng có thể vô tình dùng artifact cũ đã cache. CLASSPATH phù hợp khi dự án chủ động đưa stub vào test classpath; nó không thay thế việc quản lý nguồn gốc artifact.

## 9. Lấy port do Stub Runner cấp phát

Khi dùng port động, consumer test cần lấy đúng port thay vì giả định một cổng cố định.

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

    @Test
    void readsStockFromProviderVerifiedStub() {
        RestClient http = RestClient.builder()
            .baseUrl("http://localhost:" + inventoryStubPort)
            .build();

        InventoryGateway gateway = new InventoryGateway(http);

        StockResponse stock = gateway.getStock("SKU-42");

        assertThat(stock.sku()).isEqualTo("SKU-42");
        assertThat(stock.availableQuantity()).isEqualTo(5);
    }
}
```

StubRunnerPort lấy port do Stub Runner cấp cho artifact. InventoryGateway ở đây là adapter HTTP thực của consumer, được cấu hình với base URL của stub. Ví dụ dùng Spring RestClient trên Spring Framework 6; với dự án Spring cũ hơn, có thể dùng RestTemplate hoặc WebClient.

Ví dụ này kiểm tra adapter của consumer với stub. Nếu muốn kiểm tra cả endpoint/controller của consumer, hãy khởi động ứng dụng consumer trong test context và cấu hình outbound base URL của nó trỏ tới port Stub Runner theo cơ chế property injection phù hợp phiên bản.

### Không hard-code port

Nếu nhiều test suite chạy đồng thời, port cố định có thể bị chiếm hoặc request đi nhầm stub server. Dùng port động và lấy giá trị do Stub Runner cung cấp qua StubRunnerPort hoặc API phù hợp của phiên bản đang dùng.

## 10. Consumer test cần kiểm tra hành vi của consumer

Một test chỉ gửi request thẳng tới stub và assert status 200 chứng minh stub trả response, nhưng chưa chắc kiểm tra được consumer logic.

Consumer test hữu ích nên đi qua adapter hoặc service của consumer:

```java
public record StockResponse(
    String sku,
    int availableQuantity
) {}

public class InventoryGateway {
    private final RestClient http;

    public InventoryGateway(RestClient http) {
        this.http = http;
    }

    public StockResponse getStock(String sku) {
        return http.get()
            .uri("/api/stock/{sku}", sku)
            .retrieve()
            .body(StockResponse.class);
    }
}
```

Test gọi InventoryGateway.getStock("SKU-42") và kiểm tra object mà consumer nhận được. Nếu consumer có service nghiệp vụ như OrderFulfillmentService, có thể đưa gateway đã cấu hình với stub vào service rồi kiểm tra quyết định có cho phép đặt hàng hay không.

Ví dụ:

```java
@Test
void allowsOrderWhenStubReportsEnoughStock() {
    InventoryGateway gateway = gatewayForStub(inventoryStubPort);
    OrderFulfillmentService service =
        new OrderFulfillmentService(gateway);

    boolean canFulfill = service.canFulfill("SKU-42", 3);

    assertThat(canFulfill).isTrue();
}
```

Điểm quan trọng là test phải đi qua code consumer cần kiểm chứng. Không mock chính InventoryGateway nếu mục tiêu của test là xác minh HTTP request/response mapping của adapter đó.

## 11. Kiểm tra request consumer gửi có khớp stub

Stub mappings được sinh từ contract thường chứa điều kiện về:

- HTTP method.
- Path.
- Query parameters.
- Headers.
- Request body.
- Matching rules như kiểu dữ liệu hoặc regex.

Nếu consumer gửi sai path /api/stocks/SKU-42 thay vì /api/stock/SKU-42, stub có thể trả 404 hoặc mapping mismatch. Đây là tín hiệu hữu ích: consumer đang giao tiếp khác với contract.

Nên kiểm tra request qua adapter thực, không thay request bằng một chuỗi literal được copy từ contract trong test. Nếu test tự tạo đúng request nhưng production adapter lại tạo request khác, test có thể không phát hiện lỗi tích hợp.

### Request body và matching

Với POST:

```http
POST /api/reservations
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
```

Stub có thể yêu cầu sku là string và quantity là số nguyên, hoặc dùng matcher để cho phép các giá trị biến thiên. Consumer cần gửi đúng cấu trúc và kiểu dữ liệu. Nếu body mismatch, đọc mapping diagnostic để xác định path hoặc header không khớp.

Không nới matcher chỉ để làm test xanh nếu consumer thực sự gửi sai payload. Matching rule phải phản ánh mức linh hoạt mà provider cam kết.

## 12. Kiểm thử response thành công và các trường hợp lỗi

Consumer thường cần biết cách xử lý nhiều response:

| Tình huống | Response ví dụ | Consumer cần kiểm tra |
|---|---|---|
| Có tồn kho | 200 + quantity dương | Hiển thị/cho phép xử lý đơn |
| Hết hàng | 200 + quantity 0 hoặc status nghiệp vụ đã định | Không cho đặt vượt tồn kho |
| Không tìm thấy SKU | 404 | Chuyển thành lỗi domain phù hợp |
| Request sai | 400 | Không retry như lỗi tạm thời |
| Không được phép | 401/403 | Xử lý credential/authorization |
| Provider tạm unavailable | 503 nếu contract có | Retry/fallback theo policy |
| Response không hợp lệ | JSON thiếu/sai kiểu field | Báo lỗi tích hợp, không âm thầm dùng giá trị mặc định |

Một stub đã được provider xác minh có thể chứa nhiều mappings cho các trường hợp này. Consumer test nên chọn các interaction mà consumer thực sự dùng, không cần sao chép toàn bộ mọi edge case của provider.

### Ví dụ kiểm tra lỗi 404

```java
@Test
void mapsUnknownSkuToDomainException() {
    InventoryGateway gateway = gatewayForStub(inventoryStubPort);

    assertThatThrownBy(() -> gateway.getStock("SKU-404"))
        .isInstanceOf(UnknownSkuException.class);
}
```

Ví dụ chỉ đúng nếu stubs JAR có mapping 404 tương ứng và gateway có exception mapping như mô tả. Không giả định một contract thành công duy nhất tự sinh ra response lỗi.

## 13. Kiểm tra headers và content negotiation

Consumer có thể phụ thuộc vào:

- Content-Type.
- Accept.
- Authorization.
- Correlation-Id.
- ETag hoặc cache headers nếu API có cam kết.
- Version header hoặc tenant header.

Stub mappings có thể kiểm tra request headers và trả response headers. Consumer test cần đi qua HTTP client thật của consumer để xác nhận các header được tạo đúng.

Ví dụ:

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-Id", "contract-test-42");
```

Trong test thực tế, header thường được tạo bởi interceptor/filter của consumer. Nếu mục tiêu là kiểm tra interceptor, hãy để request đi qua interceptor thay vì tự set header trong test rồi bỏ qua code production.

Không dùng token production. Nếu contract yêu cầu Authorization header, dùng test credential hoặc test security mechanism có kiểm soát.

## 14. Kiểm tra consumer xử lý field mới hoặc field optional

Stub đã được provider xác minh giúp consumer thử với response có field mới, field optional hoặc null theo contract.

Ví dụ response:

```json
{
  "sku": "SKU-42",
  "availableQuantity": 5,
  "warehouseZone": "NORTH"
}
```

Consumer cũ có thể bỏ qua warehouseZone; consumer mới có thể sử dụng nó. Khi contract thay đổi, consumer cần nâng stub version có chủ đích và kiểm tra:

- DTO có deserialize field mới không?
- Field absent có được xử lý không?
- Explicit null có khác với absent không?
- Enum/number/string có đúng kiểu không?
- Default của consumer có làm thay đổi business behavior không?

Một stub mới chỉ chứng minh hành vi mà contract mapping mô tả. Consumer vẫn phải có assertion về kết quả nghiệp vụ, đặc biệt khi response field ảnh hưởng quyết định.

## 15. Pin version stub để test có thể tái lập

Không nên dùng version động cho release verification nếu muốn biết chính xác consumer đã test với stub nào.

Ví dụ:

```yaml
stubrunner:
  ids:
    - "com.example.inventory:inventory-service:2.8.0:stubs:0"
  stubs-mode: remote
```

Version 2.8.0 phải là version bất biến được provider pipeline promote sau khi generated provider tests PASS.

Dynamic version như dấu cộng có thể hữu ích trong một job khám phá hoặc compatibility sweep, nhưng kết quả phụ thuộc artifact mới nhất tại thời điểm resolve. Nếu dùng, report phải ghi version thực tế đã tải và job không được coi kết quả đó là bằng chứng cho một release pin khác.

### Tránh snapshot trong release gate

Snapshot có thể thay đổi nội dung dưới cùng version theo metadata repository. Một consumer build hôm nay và ngày mai có thể tải hai stub khác nhau. Dùng release/build version bất biến cho cổng release, và tách snapshot channel cho phát triển liên tục.

## 16. Cấu hình remote repository và quyền truy cập

Trong remote mode, Stub Runner cần biết repository chứa stubs JAR. Cấu hình có thể đến từ Maven settings, Gradle/Maven repository config hoặc property của Stub Runner, tùy cách tổ chức dự án.

Ví dụ cấu hình minh họa:

```yaml
stubrunner:
  stubs-mode: remote
  repository-root: https://packages.example.com/maven/releases
  ids:
    - "com.example.inventory:inventory-service:2.8.0:stubs:0"
```

URL trên là ví dụ. CI cần credential read-only được cấp qua secret store hoặc Maven settings được bảo vệ. Không commit password/token vào application.yml, test source hoặc repository.

### Quyền tối thiểu

| Thành phần | Quyền |
|---|---|
| Provider publish job | Publish stubs artifact sau khi provider gate đạt |
| Consumer test job | Read artifact đã publish |
| Developer local | Read artifact phù hợp |
| Release pipeline | Đọc metadata/provenance và triển khai artifact được phép |
| Stub Runner | Truy cập repository theo credential test |

Consumer không cần quyền ghi vào repository stub của provider. Nếu dùng credential riêng cho Maven repository và Pact Broker, giữ chúng tách biệt.

## 17. Phân biệt LOCAL, REMOTE và CLASSPATH khi điều tra

Nếu test local PASS nhưng CI FAIL, hoặc ngược lại, hãy xác định nguồn stub:

- LOCAL: có thể đang dùng artifact được cài thủ công từ build cũ.
- REMOTE: tải artifact từ repository theo tọa độ và version.
- CLASSPATH: dùng stub được đóng gói trong classpath của test application.

Một developer có thể vô tình chạy với stubs JAR mới vừa cài vào local repository, trong khi CI tải version remote khác. Vì vậy cần ghi lại:

- groupId, artifactId, version và classifier.
- Repository/source mode.
- Artifact URI hoặc repository identity.
- Checksum/digest nếu quy trình cung cấp.
- Provider commit/build tạo artifact.
- Consumer commit/build chạy test.

Không xóa toàn bộ cache để xử lý mọi mismatch. Trước hết xác định artifact đã resolve; nếu cùng version có digest khác nhau giữa local và remote, đó là lỗi immutability/provenance cần dừng và điều tra.

## 18. Dùng StubRunnerPort khi có nhiều provider stubs

Một consumer có thể gọi nhiều provider:

- inventory-service.
- pricing-service.
- customer-service.

Có thể khai báo nhiều stub IDs và lấy từng port:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example.inventory:inventory-service:2.8.0:stubs:0",
        "com.example.pricing:pricing-service:4.1.0:stubs:0"
    },
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderCheckoutIntegrationTest {

    @StubRunnerPort("inventory-service")
    int inventoryPort;

    @StubRunnerPort("pricing-service")
    int pricingPort;
}
```

Tên được truyền vào StubRunnerPort cần khớp cách Stub Runner nhận diện artifact trong phiên bản đang dùng; khi có trùng artifact ID giữa group khác nhau, dùng định danh đầy đủ theo API được hỗ trợ để tránh mơ hồ.

Mỗi client outbound phải trỏ tới đúng stub. Nếu hai base URL bị đảo, test có thể nhận response sai hoặc lỗi mapping dù cả hai stub server đã khởi động.

## 19. Tích hợp Stub Runner với consumer Spring Boot

Có hai cách phổ biến để cấu hình consumer application:

**Cách A — Test tạo adapter với port được inject.** Phù hợp khi muốn kiểm tra HTTP adapter/service trực tiếp và cấu hình URL trong phạm vi test.

**Cách B — Consumer application đọc base URL từ test property.** Phù hợp khi muốn chạy controller/flow của consumer qua Spring context và để outbound client thật gọi stub.

Ví dụ property trong profile test có thể được cung cấp từ test context sau khi Stub Runner khởi động. Cách lấy port phụ thuộc phiên bản SCC và lifecycle; hãy dùng cơ chế StubRunnerPort, StubFinder hoặc property mà phiên bản hiện tại công bố. Không giả định một port cố định trước khi stub server được khởi động.

Dù chọn cách nào, cần bảo đảm:

- HTTP client production code vẫn được dùng.
- Base URL trỏ tới stub, không phải provider production.
- Stub server sẵn sàng trước khi consumer gửi request.
- Test context và stub lifecycle được đóng đúng cách.
- Không để cấu hình test lọt sang profile production.

## 20. Test data và provider states khác nhau thế nào?

Stub Runner chạy mappings được sinh từ contract. Nó không chạy provider state callback để tạo dữ liệu trong provider database, vì provider không được khởi động trong consumer test này.

Trong provider verification, provider state chuẩn bị dữ liệu để implementation thật trả response. Trong consumer test với stub, response đã được mô tả trong stub mapping; không cần tạo dữ liệu trong database của provider.

| Khái niệm | Provider verification | Consumer test với Stub Runner |
|---|---|---|
| Provider state | Chuẩn bị dữ liệu provider thật | Không chạy provider state callback |
| Database provider | Có thể cần test DB/container | Không cần nếu chỉ chạy stub |
| Response body | Do provider implementation tạo | Do stub mapping trả |
| Mục tiêu | Xác minh provider | Xác minh consumer |
| Side effect provider | Có thể kiểm tra nếu contract/test cần | Không chứng minh side effect thật |

Đừng viết consumer test rồi khẳng định database provider đã xử lý đúng. Điều đó cần provider verification hoặc integration test riêng.

## 21. Độ bao phủ của stub phụ thuộc contract mappings

Một stubs JAR có thể có nhiều mapping. Nhưng consumer test chỉ kiểm tra được những request/response mà artifact chứa.

Nếu consumer cần xử lý 200 có dữ liệu, 404 không tìm thấy, 409 xung đột trạng thái, 429 rate limit hoặc 503 provider tạm unavailable, thì contract source phải mô tả các tương tác tương ứng và stubs JAR phải chứa mappings đó. Một contract chỉ có response 200 không tự sinh ra mọi lỗi còn lại.

Cũng cần phân biệt **stub coverage** với **business branch coverage**. Stub có mapping 404 không có nghĩa consumer đã test logic xử lý 404. Phải có test method thực sự kích hoạt mapping đó và assert hành vi của consumer.

## 22. Stub mapping mismatch không phải lúc nào cũng là provider failure

Khi consumer gửi request không khớp mapping, stub server có thể trả 404 hoặc thông báo không tìm thấy mapping. Điều đó thường chỉ ra consumer request khác contract/stub.

Các nguyên nhân:

- Sai method hoặc path.
- Thiếu query parameter.
- Header Accept/Content-Type không khớp.
- JSON field sai tên hoặc kiểu.
- Request body bị serializer đổi format.
- Consumer gọi nhầm port.
- Artifact stub version không phải version mong muốn.

Hãy đọc mapping diagnostic và log request. Đừng sửa provider contract để chấp nhận request sai của consumer nếu API chưa được hai nhóm thống nhất thay đổi.

## 23. Bảo đảm stub thực sự đã được provider xác minh

Stub Runner không truy vấn trạng thái generated provider tests. Vì vậy cần cơ chế tổ chức và kỹ thuật ở pipeline:

1. Provider pipeline chạy generated tests.
2. Chỉ khi PASS mới promote stubs JAR vào release/verified repository.
3. Version release là bất biến và không bị ghi đè.
4. Stubs artifact có provenance chứa contract source commit, provider version và build URL.
5. Consumer release pipeline chỉ resolve từ verified repository.
6. Test report lưu tọa độ/version/digest stub đã tải.
7. Nếu verification thất bại, artifact candidate không được promote.

Có thể tách repository/channel:

| Kênh | Nội dung | Consumer release có được dùng? |
|---|---|---|
| Snapshot/dev | Stub từ build đang phát triển | Chỉ khi job cho phép thử nghiệm |
| Candidate/quarantine | Artifact chờ provider verification/review | Không |
| Verified/release | Stub từ provider build đã đạt gate | Có |
| Archived | Version cũ phục vụ tái lập/rollback | Theo policy |

Tên repository không tự bảo đảm nội dung. ACL, promotion rule và audit log phải ngăn publish nhầm artifact chưa được xác minh.

### Một giới hạn cần nhớ

Nếu ai có quyền publish vào verified repository có thể bỏ qua generated tests, consumer vẫn tải được artifact đó. Vì vậy “verified” là một bảo đảm từ pipeline, quyền publish và provenance; không phải thuộc tính mà Stub Runner tự suy ra từ JAR.

## 24. Nếu tổ chức dùng cả Pact Broker và Spring Cloud Contract

Một tổ chức có thể dùng Pact cho consumer-driven interactions và SCC để quản lý contract/stubs ở những boundary khác. Khi đó phải phân biệt nguồn bằng chứng:

- SCC generated tests xác minh provider theo contract DSL của SCC.
- SCC stubs JAR được tải qua Maven-compatible repository/Stub Runner.
- Pact Broker lưu Pact documents, provider verification results và compatibility Matrix.
- can-i-deploy là lệnh/gate của Pact Broker workflow; nó không tự đánh giá một SCC stubs JAR nếu chưa có integration policy riêng.

Không dùng việc một SCC stub artifact đã publish làm bằng chứng rằng mọi Pact consumer versions đều đã được provider verify. Ngược lại, Pact Broker PASS không tự động tạo stubs JAR SCC.

Nếu cùng một API được mô tả bằng cả hai công cụ, phải có policy xác định contract nào là nguồn sự thật hoặc cách đồng bộ; tránh hai contract khác nhau cùng được gọi là verified.

## 25. Kiểm soát version và tương thích ngược

Một consumer có thể cần stub từ nhiều provider versions để kiểm tra migration. Nên giữ version rõ ràng:

| Consumer workflow | Stub version |
|---|---|
| Local development | Version dev/snapshot được chỉ định |
| Pull request | Version candidate cụ thể, gắn build ID |
| Main branch CI | Version verified gần nhất hoặc version được pin |
| Release regression | Version release bất biến |
| Reproduce incident | Chính xác version/digest đã dùng khi build/deploy |

Khi provider thêm field response theo hướng tương thích, publish stub version mới sau provider verification; consumer có thể nâng version và kiểm tra parser/business behavior.

Khi provider xóa field hoặc đổi status code, đây có thể là breaking change. Stub mới sẽ làm consumer tests bộc lộ ảnh hưởng, nhưng việc chuyển đổi vẫn cần migration và kiểm soát consumer versions đang triển khai.

Không dùng version stub mới để thay đổi behavior của consumer một cách ngầm định trong mọi build. Version bump phải là thay đổi dependency có review.

## 26. Kết hợp stub test với Pact Broker khi cần deployment gate

Nếu workflow sử dụng Pact Broker cho consumer-driven compatibility, provider verification result và deployment records cần được publish riêng theo provider/consumer versions.

Một pipeline có thể:

1. Consumer publish Pact với consumer version.
2. Provider verify Pact và publish result.
3. Pact Broker cập nhật Matrix.
4. Deployment pipeline gọi can-i-deploy cho provider version/environment.
5. Nếu dự án đồng thời dùng SCC, consumer integration test có thể tải SCC stubs đã được provider generated tests xác minh.
6. Pipeline tổng hợp cả hai loại bằng chứng theo policy.

Không được thay can-i-deploy bằng việc Stub Runner tải được artifact. Tải được artifact chỉ chứng minh repository cung cấp artifact, không chứng minh toàn bộ consumer/provider compatibility Matrix đạt.

## 27. Tái lập test trong CI và trên máy developer

Để cùng một consumer commit có kết quả ổn định:

- Pin version stub.
- Dùng cùng test profile.
- Dùng port động.
- Chờ stub server sẵn sàng theo lifecycle của Stub Runner.
- Không gọi provider production.
- Cô lập dữ liệu consumer test.
- Ghi artifact version và digest.
- Khóa các dependency quan trọng.
- Giữ log mapping mismatch và test report.

Local developer có thể dùng LOCAL sau khi cài đúng artifact, nhưng report cần nói rõ mode và version. CI release nên tải artifact đã publish để kiểm tra đúng đường phân phối thực tế.

Không dùng một stub local tự viết rồi ghi report như thể đó là stubs JAR đã được provider xác minh.

## 28. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Stub Runner không resolve artifact | Sai group/artifact/version/classifier | Đối chiếu tọa độ được provider publish |
| HTTP 401/403 khi tải | Credential hoặc ACL repository | Cấp read-only credential phù hợp |
| HTTP 404 | Artifact chưa publish hoặc version sai | Kiểm tra provider publish job |
| Consumer gọi nhầm port | Port injection không khớp stub ID | Dùng StubRunnerPort đúng artifact |
| Stub trả 404 | Request không khớp mapping hoặc artifact sai | Đọc mapping diagnostic, method/path/body |
| Test dùng stub cũ | Snapshot/cache hoặc version không pin | Ghi version resolve, dùng release version |
| Local PASS, CI FAIL | Khác repository mode/profile/credential | So sánh artifact identity và test config |
| Provider tests FAIL nhưng stub vẫn tải được | Pipeline publish trước gate hoặc repo ACL sai | Chặn promotion, sửa publish policy |
| Consumer test PASS nhưng provider runtime lỗi | Chỉ kiểm tra stub, chưa chạy provider verification | Chạy generated provider tests trên implementation thật |
| Stub server không khởi động | Artifact hỏng, mapping lỗi hoặc port/resource | Xem Stub Runner logs và artifact contents |
| Nhiều stub cùng artifact ID | Định danh mơ hồ | Dùng tọa độ đầy đủ, tránh collision |
| Test treo khi gọi stub | Port sai, readiness hoặc timeout | Kiểm tra lifecycle và target URL |

Khi điều tra, ghi lại ít nhất consumer commit, provider stub coordinate, version, repository mode, port, request và mapping diagnostic. Không đổi contract trước khi biết consumer đã tải đúng artifact hay chưa.

## 29. Bảo mật trong consumer test

Stub và contract thường dùng dữ liệu mẫu. Không đưa credential production hoặc dữ liệu cá nhân thật vào mappings.

- Dùng token giả/test credential.
- Không gọi provider production khi stub tải thất bại.
- Giữ repository artifact ở chế độ xác thực.
- Mask token trong CI logs.
- Không nhúng password trong application.yml.
- Hạn chế quyền publish stubs cho provider pipeline.
- Consumer chỉ cần quyền đọc artifact.
- Không để stub test gửi email, thanh toán hoặc tạo side effect bên ngoài.

Nếu consumer cần kiểm tra authorization, stub có thể mô phỏng response 401/403 theo contract. Việc xác minh JWT signature, OAuth server và policy thật cần security/integration tests riêng phù hợp.

## 30. Checklist cho consumer test với provider-verified stub

| Câu hỏi | Điều kiện chấp nhận |
|---|---|
| Provider có source contract rõ ràng không? | Contract revision có thể truy nguyên |
| Generated provider tests đã PASS chưa? | Pipeline provider có kết quả cho đúng build |
| Stub được publish sau provider gate không? | Promotion rule bắt buộc |
| Version stub có bất biến không? | Release version không overwrite |
| Consumer tải đúng tọa độ không? | Group/artifact/version/classifier chính xác |
| Repository mode có rõ không? | REMOTE/LOCAL/CLASSPATH được ghi |
| Stub Runner có khởi chạy đúng server không? | Port được lấy từ Stub Runner |
| Consumer code thật có được gọi không? | Adapter/service production được test |
| Các response cần thiết có mappings không? | 2xx và error cases theo nhu cầu |
| Test có kiểm tra business behavior không? | Assertion không chỉ xác nhận stub trả 200 |
| Artifact có provenance không? | Provider commit/build/digest có thể truy nguyên |
| Report ghi version stub không? | Consumer commit + stub identity + kết quả |
| Test có gọi provider production không? | Không |
| Pact Broker có bị nhầm với Maven repository không? | Vai trò từng công cụ rõ ràng |

## 31. Ghi nhớ

Kiểm thử consumer bằng stub đã được provider xác minh là một quy trình gồm **provider tạo bằng chứng trước, consumer dùng đúng artifact sau**:

- Spring Cloud Contract sinh provider tests và stub mappings từ cùng contract source.
- Generated provider tests phải chạy trên implementation thật và PASS trước khi stubs JAR được promote.
- Stub Runner tải stubs JAR theo tọa độ/version và khởi chạy server để consumer test gọi.
- Consumer test cần đi qua HTTP adapter/service thật của consumer, kiểm tra request, response mapping và business behavior.
- Stub Runner không tự xác minh provider; trạng thái verified phụ thuộc pipeline, repository permissions, immutable version và provenance.
- Consumer test với stub không thay thế provider verification hoặc end-to-end test.
- Nếu dùng Pact Broker, giữ riêng Pact verification/Matrix và SCC stubs artifact; can-i-deploy không tự kiểm tra stubs JAR.

Trong Java/Spring, một cấu hình thực dụng là provider build sinh và chạy contract tests, publish stubs JAR sau khi gate đạt, rồi consumer dùng AutoConfigureStubRunner với version cụ thể và StubRunnerPort để trỏ HTTP client vào stub. Khi test report lưu provider version, artifact digest và consumer commit, nhóm có thể tái lập kết quả và biết chính xác consumer đã kiểm tra với hành vi provider nào.
