# Luồng hai chiều với đặc tả provider và bằng chứng kiểm thử riêng

## 1. Ba góc nhìn cần kết hợp

Trong kiến trúc microservices, `order-service` gọi `inventory-service` để đọc tồn kho. Consumer team viết Pact test mô tả request mà client gửi và response mà nó cần đọc. Provider team lại quản lý một đặc tả API tổng thể, chẳng hạn OpenAPI, để mô tả các endpoint mà `inventory-service` công bố.

Hai artifact trả lời hai câu hỏi khác nhau:

- **Consumer contract (Pact):** consumer này thực sự cần provider đáp ứng những interaction nào?
- **Provider contract (ví dụ OpenAPI):** provider công bố giao diện nào, gồm path, method, parameters, status, headers và schema?

Workflow **bi-directional contract testing** kết hợp cả hai hướng thông tin. Nền tảng quản lý hợp đồng đối chiếu kỳ vọng consumer với đặc tả provider để đánh giá mức tương thích. Provider team đồng thời cung cấp **bằng chứng kiểm thử riêng** cho thấy implementation thực sự tuân thủ đặc tả mà họ công bố.

Phải phân biệt ba hoạt động:

1. Consumer test tạo kỳ vọng từ cách client sử dụng API.
2. Provider contract mô tả giao diện mà provider tuyên bố hỗ trợ.
3. Provider-side tests kiểm tra implementation đang chạy có thực hiện đúng provider contract hay không.

**Đặc tả khớp với Pact chưa tự chứng minh code provider đúng.** Nếu OpenAPI khai báo `quantity` là integer nhưng controller thực tế trả một chuỗi, tài liệu và consumer contract có thể trông tương thích trong khi ứng dụng vẫn vi phạm đặc tả. Bằng chứng kiểm thử riêng giúp phát hiện khoảng cách đó.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, người học thực hành Pact JVM, Pact Broker và Spring Cloud Contract từ consumer interaction, provider verification đến quản lý version và CI/CD. Bài này thuộc chương **Đặc tả và lược đồ**, tập trung vào luồng hai chiều giữa consumer Pact, provider specification và bằng chứng test phía provider.

## 2. Mô hình tổng thể

Giả sử `order-service` gọi:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Consumer Pact có thể yêu cầu đúng interaction trên. Provider OpenAPI mô tả endpoint `GET /v1/inventory/{sku}`, response `200` và schema object tồn kho. Provider verification evidence là kết quả từ pipeline `inventory-service` chứng minh implementation đã được kiểm tra với provider contract đó.

~~~mermaid
flowchart TD
    A["Consumer code + Pact test"] --> B["Consumer contract: Pact"]
    C["Provider API design"] --> D["Provider contract: OpenAPI"]
    E["Provider implementation + test suite"] --> F["Provider verification evidence"]
    B --> G["Nền tảng quản lý hợp đồng"]
    D --> G
    F --> G
    G --> H["Đối chiếu consumer expectation với provider contract"]
    G --> I["Đánh giá evidence của provider version"]
    H --> J{"Tương thích và có evidence phù hợp?"}
    I --> J
    J -->|Đạt| K["Có cơ sở cho quyết định release/deploy"]
    J -->|Không hoặc thiếu| L["Điều tra contract, implementation hoặc evidence"]
~~~

Sơ đồ là mô hình khái niệm. API, tên trường metadata, cách publish evidence và điều kiện quyết định triển khai phụ thuộc nền tảng cùng phiên bản công cụ đang dùng.

## 3. Bi-directional khác gì consumer-driven contract testing?

Trong **consumer-driven contract testing (CDC)** với Pact:

1. Consumer test tạo Pact.
2. Consumer publish Pact lên Broker.
3. Provider lấy Pact liên quan.
4. Provider chạy verifier trên implementation thật cho từng interaction được chọn.
5. Provider publish verification result.

Provider verification theo CDC kiểm tra trực tiếp Pact interactions. Cách này hữu ích khi provider và consumer muốn xác minh từng request/response cụ thể và provider có thể chạy Pact verifier.

Trong **bi-directional contract testing**:

1. Consumer vẫn tạo Pact từ client tests.
2. Provider công bố provider contract, ví dụ OpenAPI.
3. Nền tảng đối chiếu consumer Pact với provider contract.
4. Provider chạy test suite riêng để chứng minh implementation tuân thủ provider contract.
5. Provider công bố kết quả/bằng chứng đó theo provider version.

| Khía cạnh | CDC với provider Pact verification | Bi-directional |
|---|---|---|
| Artifact phía consumer | Pact từ consumer tests | Pact từ consumer tests |
| Artifact phía provider | Provider implementation được verifier gọi theo Pact interactions | Provider contract, ví dụ OpenAPI |
| Kiểm tra consumer expectation | Verifier đối chiếu response thật với Pact | Nền tảng đối chiếu Pact với provider contract |
| Bằng chứng implementation | Kết quả Pact provider verification | Kết quả test riêng xác minh implementation tuân thủ provider contract |
| Provider có cần chạy Pact verifier cho mọi consumer pact? | Có trong workflow CDC tương ứng | Không nhất thiết; provider có thể dùng bộ công cụ test riêng |
| Điểm cần chú ý | State setup, request/response và matcher từng interaction | Chất lượng provider spec, độ bao phủ và độ tin cậy của evidence |

Bi-directional **không có nghĩa** consumer test và provider test cùng gửi request cho nhau hai lần. “Hai chiều” nói đến việc kết hợp **kỳ vọng được consumer quan sát** với **hợp đồng do provider công bố**, cùng bằng chứng provider implementation đáp ứng hợp đồng của chính nó.

Hai cách tiếp cận có thể cùng tồn tại. Một số service tiếp tục CDC; những service đã quản lý OpenAPI và test conformance độc lập có thể cân nhắc luồng hai chiều nếu nền tảng hỗ trợ.

## 4. Consumer Pact mô tả điều consumer thực sự sử dụng

Consumer Pact không cần sao chép toàn bộ OpenAPI. Nó mô tả những interaction mà consumer code phụ thuộc.

Ví dụ consumer `order-service` dùng một client:

~~~java
public InventoryView getInventory(String sku) {
    return restClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(InventoryView.class);
}
~~~

Pact JVM có thể mô tả interaction tương ứng:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("a request for SKU-42 inventory")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

Đây là đoạn DSL minh họa, không phải một lớp test đầy đủ. Project thật cần Pact JVM/JUnit 5 dependencies, extension thích hợp, consumer test gọi client thật qua Pact Mock Server và assertion trên dữ liệu client đọc.

Các thành phần:

- `@Pact` xác định consumer và provider pacticipants.
- `given(...)` mô tả điều kiện provider cần có trong workflow CDC; trong luồng hai chiều, nó vẫn là metadata của Pact nhưng không tự seed dữ liệu ở provider.
- `uponReceiving(...)` đặt tên interaction.
- `method`, `path` và `headers` mô tả request consumer gửi.
- `willRespondWith()` cùng status/body mô tả response mà client cần xử lý.
- `integerType("quantity", 5)` thể hiện kỳ vọng kiểu số nguyên theo matcher của Pact, không nhất thiết khẳng định mọi response phải đúng bằng 5.

Pact đáng tin khi được tạo bởi test thực sự chạy client. Việc tự viết JSON hoặc khai báo interaction mà không assert hành vi client có thể tạo hợp đồng không phản ánh cách consumer dùng API.

## 5. Provider contract mô tả bề mặt API

Provider có thể quản lý OpenAPI specification:

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
paths:
  /v1/inventory/{sku}:
    get:
      operationId: getInventory
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Inventory information
          content:
            application/json:
              schema:
                type: object
                required:
                  - sku
                  - available
                  - quantity
                properties:
                  sku:
                    type: string
                  available:
                    type: boolean
                  quantity:
                    type: integer
                    format: int32
        "404":
          description: SKU not found
~~~

Đây là một đoạn OpenAPI minh họa. Đặc tả thực tế cần mô tả đầy đủ headers, security requirements, error schemas, response codes, formats và các ràng buộc liên quan.

Provider contract có vai trò:

1. Mô tả operations mà provider công bố.
2. Định nghĩa request parameters và kiểu dữ liệu.
3. Mô tả status codes, response headers và body schemas.
4. Thể hiện các ràng buộc có thể biểu diễn bằng định dạng đặc tả.
5. Cung cấp artifact có version để so sánh với consumer contracts và liên kết với bằng chứng test.

Provider contract thường rộng hơn một Pact consumer cụ thể. OpenAPI có thể mô tả nhiều endpoint, response và loại client; một Pact chỉ tập trung vào interaction của một consumer.

### OpenAPI không mô tả mọi quy tắc nghiệp vụ

Schema nói `quantity` là integer chưa đủ để thể hiện:

- Nếu `quantity=0` thì `available` phải là false.
- SKU bị khóa không thể đặt hàng.
- Một tenant chỉ đọc được tồn kho thuộc tenant đó.
- Khi kho chưa đồng bộ, API phải trả lỗi retryable.

Một số ràng buộc có thể diễn đạt một phần trong OpenAPI, nhưng không phải mọi hành vi nghiệp vụ đều được biểu diễn hoặc được công cụ compatibility so sánh đầy đủ. Những quy tắc này cần test nghiệp vụ/integration bổ sung.

## 6. Vì sao cần bằng chứng kiểm thử riêng cho provider?

| Provider contract | Implementation thực tế | Nhận xét |
|---|---|---|
| Có `quantity` kiểu integer | Controller trả `quantity` là integer | Có thể phù hợp, cần test xác nhận |
| Có `quantity` kiểu integer | Controller serialize `quantity` thành chuỗi | Implementation vi phạm contract |
| Thiếu mô tả response `404` | Controller có nhánh `404` đúng nghiệp vụ | Contract chưa mô tả đầy đủ hành vi này |

Nếu nền tảng chỉ so consumer Pact với OpenAPI, tình huống thứ hai có thể trông tương thích ở mức tài liệu: provider spec và consumer expectation đều nói `quantity` là integer, nhưng code thực tế lại trả string.

**Provider verification evidence** trả lời câu hỏi khác: với provider version cụ thể, đội provider đã chạy những bài kiểm tra nào để chứng minh implementation tuân thủ provider contract?

Bằng chứng có thể đến từ:

- Kiểm thử HTTP integration chạy trên Spring Boot server thật.
- Kiểm thử conformance dùng OpenAPI-aware tooling để so request/response thực tế với schema.
- Test suite kiểm tra các operations, status codes, headers và body schemas.
- Các kiểm tra bổ sung cho authentication, authorization, error handling và quy tắc nghiệp vụ mà OpenAPI không thể diễn tả đủ.

Không có một công cụ duy nhất tự động chứng minh mọi thuộc tính của provider. Đội provider phải xác định **phạm vi test, dữ liệu, endpoint, version và điều kiện thành công** rồi publish evidence theo workflow được nền tảng hỗ trợ.

## 7. Ví dụ provider Spring Boot và test riêng

Controller minh họa:

~~~java
@RestController
@RequestMapping("/v1/inventory")
class InventoryController {

    private final InventoryService inventoryService;

    InventoryController(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @GetMapping("/{sku}")
    InventoryResponse getInventory(@PathVariable String sku) {
        return inventoryService.findBySku(sku)
            .map(item -> new InventoryResponse(
                item.sku(),
                item.quantity() > 0,
                item.quantity()
            ))
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Inventory item not found"
            ));
    }
}

record InventoryResponse(
    String sku,
    boolean available,
    int quantity
) {}
~~~

Đây là code minh họa, không phải provider đã được chạy. Giả sử provider contract yêu cầu response `200` chứa `sku` dạng string, `available` dạng boolean và `quantity` dạng integer.

Một test HTTP integration có thể kiểm tra response:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryApiContractTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setUp() {
        fixture.replaceSku("SKU-42", 5);
    }

    @Test
    void returnsInventoryWithContractedTypes() {
        RestClient client = RestClient.create(
            "http://localhost:" + port
        );

        ResponseEntity<InventoryResponse> response = client.get()
            .uri("/v1/inventory/SKU-42")
            .retrieve()
            .toEntity(InventoryResponse.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().sku()).isEqualTo("SKU-42");
        assertThat(response.getBody().available()).isTrue();
        assertThat(response.getBody().quantity()).isEqualTo(5);
    }
}
~~~

Đây cũng là ví dụ cấu trúc. `InventoryFixture` phải là helper test do dự án cung cấp; test cần imports, dependency, test database và cấu hình phù hợp. Việc deserialize response vào DTO typed giúp kiểm tra một phần shape, nhưng **không tự động là một OpenAPI conformance test đầy đủ**.

Để tạo evidence tốt hơn, provider CI có thể:

1. Chạy integration tests trên server thật.
2. Dùng validator phù hợp để kiểm tra response HTTP với OpenAPI document đã publish.
3. Kiểm tra các operations và response variants trong phạm vi provider contract.
4. Xuất kết quả với provider version và contract version chính xác.

Nếu chỉ có một test cho `GET /SKU-42`, không nên tuyên bố toàn bộ provider contract đã được xác minh nếu đặc tả còn nhiều operations chưa được test.

## 8. Luồng hai chiều theo từng pipeline

### Consumer pipeline

~~~text
1. Checkout order-service commit C120.
2. Chạy unit tests và Pact JVM consumer tests.
3. Consumer test gọi client thật qua Pact Mock Server.
4. Sinh Pact artifact cho inventory-service.
5. Publish Pact với consumer version C120 và branch tương ứng.
~~~

Consumer không cần tải OpenAPI về rồi tự tạo provider implementation test. Consumer mô tả **nhu cầu sử dụng API**.

### Provider pipeline

~~~text
1. Checkout inventory-service commit P41.
2. Lấy OpenAPI provider contract tương ứng với P41.
3. Khởi chạy Spring Boot provider và test dependencies.
4. Chạy provider-side contract/conformance tests.
5. Kiểm tra implementation đáp ứng provider contract.
6. Publish provider contract với provider version P41.
7. Publish verification evidence cho P41 theo workflow nền tảng hỗ trợ.
~~~

Provider team chịu trách nhiệm **đặc tả và bằng chứng implementation**. Không nên dùng một OpenAPI file cũ từ main để gắn cho provider code mới nếu API đã thay đổi.

### Nền tảng đối chiếu

Nền tảng quản lý hợp đồng nhận:

- Consumer Pact C120.
- Provider contract của inventory P41.
- Bằng chứng provider test cho P41.

Sau đó, workflow bi-directional có thể đối chiếu consumer expectations với provider contract và kiểm tra trạng thái evidence theo version. Kết quả compatibility chỉ có ý nghĩa nếu artifacts và evidence được liên kết đúng provider/consumer version, branch và nội dung.

## 9. Từng bước trong phép đối chiếu contract

Consumer Pact yêu cầu:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Provider OpenAPI khai báo:

~~~yaml
type: object
required:
  - sku
  - available
  - quantity
properties:
  sku:
    type: string
  available:
    type: boolean
  quantity:
    type: integer
~~~

| Consumer expectation | Provider contract | Câu hỏi tương thích |
|---|---|---|
| Response có `sku` | Có `sku` kiểu string | Provider contract có cung cấp field consumer cần không? |
| `available` là boolean | Có `available` kiểu boolean | Kiểu dữ liệu có tương thích không? |
| `quantity` là integer | Có `quantity` kiểu integer | Kiểu và format có đáp ứng kỳ vọng không? |
| HTTP status `200` | OpenAPI có response `200` | Status consumer cần có được mô tả không? |
| Request path có SKU | OpenAPI path có `{sku}` | Path parameter có được khai báo đúng không? |

Đây là cách tư duy để đọc kết quả; thuật toán so khớp cụ thể phụ thuộc nền tảng, OpenAPI version, Pact specification và matcher/generator. Không tự kết luận mọi JSON Schema constraint hoặc mọi semantic rule đều được chuyển đổi đầy đủ giữa hai định dạng.

### Provider contract thiếu field

Nếu OpenAPI bỏ `available` trong khi Pact consumer yêu cầu nó, có khả năng incompatibility sẽ được phát hiện ở bước đối chiếu. Cần đọc chi tiết báo cáo để biết vấn đề là thiếu property, kiểu dữ liệu, response status hay path.

### Provider contract có field nhưng implementation không trả

OpenAPI và Pact có thể khớp ở mức khai báo. Nếu provider test evidence thực thi endpoint và phát hiện `available` vắng mặt, evidence phải phản ánh lỗi implementation. Nếu test suite không bao phủ endpoint/field đó, kết quả “test suite pass” không đủ để khẳng định provider contract được thực hiện đầy đủ.

## 10. Version và branch phải liên kết đúng

| Artifact | Chủ sở hữu | Version cần gắn |
|---|---|---|
| Consumer Pact | Consumer | Consumer commit/build version |
| Provider contract | Provider | Provider commit/build version |
| Provider test evidence | Provider | Cùng provider version đã được kiểm thử |

Ví dụ:

~~~text
order-service:
  version = C120
  branch  = feature/new-inventory-view
  artifact = Pact(C120, inventory-service)

inventory-service:
  version = P41
  branch  = main
  artifact = OpenAPI(P41)
  evidence = ProviderContractTests(P41)
~~~

Không gắn provider contract P40 với evidence P41 rồi tuyên bố P41 đã xác minh P40 nếu nội dung contract/version không được liên kết rõ. Không dùng branch name làm version; cùng branch có thể chứa nhiều commit và nhiều provider contracts.

### Khi contract thay đổi nhưng code chưa đổi

Nếu provider chỉnh OpenAPI nhưng implementation vẫn ở P41, phải xác định liệu đặc tả mới có thực sự mô tả P41 hay chỉ là đề xuất cho version kế tiếp. Không publish một contract mới như thể nó đã được P41 thực thi nếu chưa có bằng chứng test tương ứng.

### Khi code thay đổi nhưng contract không đổi

Provider version mới P42 có thể vẫn dùng cùng OpenAPI contract content. Tuy vậy, evidence phải gắn với **P42**, bởi code thực tế đã thay đổi và cần được kiểm tra lại theo workflow. Reuse cùng nội dung spec không có nghĩa reuse kết quả test của P41.

## 11. Bi-directional không thay thế provider implementation tests

Một hiểu nhầm thường gặp:

> “PactFlow đã đối chiếu Pact với OpenAPI và báo compatible, vậy không cần chạy test provider nữa.”

Đây là kết luận thiếu một bước. Đối chiếu có thể cho biết **consumer expectation nằm trong phạm vi provider contract được mô tả**, nhưng không chứng minh implementation thực tế tuân thủ đặc tả đó.

| Bằng chứng | Điều nó chứng minh | Điều nó chưa chứng minh |
|---|---|---|
| Consumer Pact test PASS | Client hoạt động theo interaction đã mô tả | Provider thật đáp ứng interaction |
| OpenAPI parse/validation PASS | File đặc tả hợp lệ về cấu trúc | Implementation tuân thủ file |
| Pact/OpenAPI compatibility PASS | Hai artifact tương thích theo phép đối chiếu hỗ trợ | Provider runtime chắc chắn trả đúng response |
| Provider contract test PASS | Những hành vi được test đáp ứng assertions/contract được kiểm tra | Những endpoint/nhánh chưa được test |
| Provider evidence được publish đúng version | Có kết quả test gắn với provider build cụ thể | Mọi rủi ro nghiệp vụ, security hoặc runtime đều đã được bao phủ |

Một quyết định release đáng tin cần xét **compatibility result và provider evidence**, đồng thời bảo đảm test suite có phạm vi phù hợp.

## 12. Giới hạn của OpenAPI trong luồng hai chiều

OpenAPI hữu ích để mô tả HTTP API, nhưng không phải bản mô phỏng hoàn chỉnh mọi hành vi ứng dụng.

### Schema và matcher không hoàn toàn giống nhau

Pact có matching rules để mô tả consumer cần giá trị cụ thể, kiểu dữ liệu, pattern hoặc cấu trúc lặp. OpenAPI/JSON Schema có cách biểu diễn type, format, required properties, enum, constraints và composition riêng.

Khi đối chiếu, cần chú ý:

- Field có nằm trong danh sách required của response object không?
- Nullable hoặc kiểu union được biểu diễn ra sao trong phiên bản OpenAPI?
- `format: int32`/`int64` có phù hợp phạm vi consumer chấp nhận không?
- `additionalProperties` có cho phép field ngoài schema không?
- Enum có chứa mọi giá trị consumer chấp nhận không?
- Mảng có giới hạn phần tử và kiểu item phù hợp không?

Không tự dịch một matcher Pact thành JSON Schema bằng phép thay chuỗi. Cần dùng khả năng chuyển đổi/compatibility của nền tảng và hiểu giới hạn của nó.

### Error response và status codes

Consumer có thể cần xử lý `404` hoặc `409`. Provider contract chỉ mô tả `200` sẽ chưa thể hiện đầy đủ các nhánh lỗi đó. Ngược lại, OpenAPI có thể mô tả nhiều response mà một consumer không dùng; Pact không nhất thiết cần test hết mọi response của provider.

### Authentication và authorization

OpenAPI có thể khai báo security schemes/scopes. Nhưng nó không tự chứng minh JWT signature, issuer, tenant policy hoặc Spring Security filter chain đang hoạt động đúng. Những phần đó cần provider-side security tests và integration tests riêng.

### Quy tắc nghiệp vụ

OpenAPI có thể mô tả kiểu và ràng buộc cấu trúc, nhưng những bất biến như `available` phải phù hợp `quantity` cần test logic nghiệp vụ. Compatibility ở mức schema không đảm bảo các quy tắc này.

## 13. Thiết kế provider evidence có chất lượng

Provider evidence chỉ hữu ích khi trả lời rõ:

1. **Artifact nào?** Provider version, branch, contract revision.
2. **Đã test gì?** Operations, methods, status variants, request/response schemas.
3. **Test trên cái gì?** Spring Boot application thật, test database, external dependencies giả lập hay environment nào?
4. **Kết quả là gì?** PASS/FAIL, lỗi cụ thể, test suite và timestamp.
5. **Phạm vi nào chưa được test?** Endpoint, response hoặc policy nào còn ngoài coverage?

### Ma trận coverage minh họa

| OpenAPI operation/response | Test provider cần có | Evidence |
|---|---|---|
| `GET /v1/inventory/{sku}` — 200 | SKU tồn tại, response shape/type | PASS/FAIL |
| `GET /v1/inventory/{sku}` — 404 | SKU không tồn tại, error response | PASS/FAIL |
| `GET /v1/inventory/{sku}` — 401 | Thiếu/credential không hợp lệ | PASS/FAIL |
| `GET /v1/inventory/{sku}` — 403 | Có identity nhưng thiếu quyền | PASS/FAIL |

Đây là ví dụ phạm vi; API thực tế có thể có status và security policy khác. Một test chỉ gọi endpoint success không đủ chứng minh mọi response được mô tả trong OpenAPI đã được triển khai đúng.

### Tránh test tautology

Một test chỉ đọc OpenAPI file rồi kiểm tra file parse thành công không chứng minh implementation Spring trả response phù hợp. Tương tự, generate DTO từ OpenAPI rồi serialize DTO đó trong unit test không chứng minh controller, filters, serialization config và endpoint runtime hoạt động đúng.

Evidence tốt nên có **request HTTP tới provider implementation** và đối chiếu response thực tế với đặc tả hoặc assertions độc lập.

## 14. Quy trình kiểm tra provider contract với Spring

~~~mermaid
flowchart TD
    A["Checkout inventory-service P41"] --> B["Lấy OpenAPI contract gắn P41"]
    B --> C["Build Spring Boot application"]
    C --> D["Start server + test dependencies"]
    D --> E["Seed fixture độc lập"]
    E --> F["Run HTTP contract/conformance tests"]
    F --> G{"Implementation đáp ứng provider contract?"}
    G -->|Không| H["Fail provider pipeline"]
    G -->|Có| I["Publish provider contract P41"]
    I --> J["Publish provider verification evidence P41"]
    J --> K["Compatibility workflow với consumer Pacts"]
~~~

Trong thực tế, publish provider contract có thể diễn ra trước hoặc sau khi chạy tests tùy công cụ. Điều quan trọng là contract content, provider version và evidence được liên kết chính xác, và pipeline không công bố trạng thái thành công trước khi test hoàn tất.

Với Spring Boot, provider tests thường dùng:

- `@SpringBootTest(webEnvironment = RANDOM_PORT)` để kiểm tra HTTP server thật.
- Test database hoặc Testcontainers để cô lập dữ liệu.
- Fixture builders để tạo trạng thái nghiệp vụ xác định.
- `RestClient`/`WebTestClient` hoặc HTTP client phù hợp để gửi request.
- Validator/OpenAPI tooling để kiểm tra response với schema đã chọn.

Không nên dùng production data hoặc credential production làm provider evidence. Cần cố định clock, external service responses và test identity khi chúng ảnh hưởng response.

## 15. Vai trò của Pact Broker, PactFlow và công cụ đặc tả

Pact Broker nguồn mở tập trung vào workflow Pact consumer-driven: lưu Pact, versions, provider verification results và dữ liệu deployment/compatibility theo khả năng của phiên bản. Không nên mặc định một Broker OSS tự có mọi chức năng bi-directional của nền tảng thương mại.

PactFlow là nền tảng thương mại trong hệ sinh thái Pact, hỗ trợ các workflow mở rộng, trong đó có bi-directional contract testing với provider contracts và bằng chứng phía provider theo khả năng sản phẩm/gói. Khi triển khai thật, phải xác nhận định dạng provider contract, cách publish evidence, metadata và tính năng trong phiên bản/gói được cấp.

Các công cụ OpenAPI validator hoặc test framework có thể chạy trong provider CI. Chúng thực hiện việc kiểm tra implementation; nền tảng quản lý hợp đồng nhận artifacts và evidence theo integration được hỗ trợ.

| Thành phần | Trách nhiệm chính |
|---|---|
| Pact JVM consumer test | Tạo consumer expectation và kiểm tra client |
| OpenAPI/provider contract | Mô tả giao diện provider công bố |
| Spring provider tests | Kiểm tra implementation thực tế |
| OpenAPI conformance/validator | Đối chiếu HTTP behavior với provider specification trong phạm vi hỗ trợ |
| Pact Broker/PactFlow | Lưu, liên kết, so sánh artifacts và kết quả theo workflow |
| CI/CD | Chạy test, publish đúng version, áp dụng release gate và triển khai |

## 16. Kết hợp Spring Cloud Contract như thế nào?

Spring Cloud Contract (SCC) có DSL và workflow riêng để mô tả contract, sinh provider tests và consumer stubs. Trong kiến trúc có cả SCC và Pact:

- Consumer có thể dùng Pact để mô tả interaction thực sự cần.
- Provider có thể quản lý OpenAPI làm provider contract.
- SCC có thể tiếp tục sinh test/stub cho các ranh giới đã dùng SCC.
- Provider-side conformance evidence có thể đến từ test suite SCC hoặc công cụ khác **nếu** workflow nền tảng chấp nhận và liên kết evidence theo đúng provider contract/version.

Không mặc định một file SCC DSL tự động tương đương OpenAPI hoặc tự được nền tảng hai chiều hiểu như provider contract. Cần xác định định dạng được hỗ trợ, cách chuyển đổi nếu có và nguồn hợp đồng có thẩm quyền.

Nếu provider dùng SCC-generated tests, cần hiểu test đó xác minh điều gì: request/response được sinh từ contract DSL, implementation thực tế có đáp ứng không, và evidence được xuất ra ở định dạng nào. Không chỉ vì test chạy xanh mà kết luận nền tảng đã nhận được provider verification evidence.

## 17. Tình huống lỗi trong luồng hai chiều

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Consumer Pact không khớp OpenAPI | Thiếu path, method, response, property hoặc kiểu | Đọc báo cáo compatibility, xác định consumer expectation và provider contract |
| OpenAPI khớp Pact nhưng provider trả sai kiểu | Implementation vi phạm spec, evidence thiếu hoặc không bao phủ | Chạy HTTP conformance test trên provider version |
| Provider evidence gắn sai version | Pipeline dùng SHA/branch/artifact không khớp | Sửa metadata publish, chạy lại test cho đúng artifact |
| Provider contract mới nhưng evidence cũ | Code/spec được publish không đồng bộ | Liên kết lại contract revision với provider version đã test |
| Consumer Pact pass nhưng compatibility fail | Mock Server chỉ kiểm client; provider spec có thể không đáp ứng | Kiểm tra provider contract và matching rules |
| Compatibility pass nhưng release gate thiếu evidence | Provider-side tests chưa publish hoặc evidence không hợp lệ | Hoàn tất test/publish theo workflow được hỗ trợ |
| Chỉ có test schema parse | Chưa kiểm tra HTTP implementation | Bổ sung integration/conformance tests |
| OpenAPI thiếu 401/403 | Đặc tả chưa phản ánh security behavior | Bổ sung response/security docs và security tests |
| SCC tests pass nhưng nền tảng không thấy evidence | Chưa có integration/export được hỗ trợ | Xác định cách publish evidence tương ứng |
| Spec thay đổi nhưng consumer Pact không đổi | Provider contract có thể rộng hơn hoặc thay đổi ngoài nhu cầu consumer | Kiểm tra consumer expectations và các consumers liên quan |

### Ví dụ: spec có quantity nhưng provider trả chuỗi

Provider OpenAPI:

~~~yaml
quantity:
  type: integer
~~~

Response thực tế:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": "5"
}
~~~

Consumer Pact có thể yêu cầu `quantity` là integer. Provider contract và Pact có vẻ cùng mô tả integer, nhưng response runtime lại trả string. Bước compatibility giữa hai tài liệu không thay thế provider evidence. Một test HTTP conformance thực thi endpoint phải phát hiện sự không phù hợp này.

## 18. Chọn phạm vi provider tests

Không cần viết một test độc lập cho mọi giá trị dữ liệu, nhưng cần bao phủ những đặc điểm của provider contract mà consumer/release workflow phụ thuộc:

1. Từng operation và method quan trọng.
2. Path/query/header parameters có ràng buộc đáng kể.
3. Response status codes được consumer sử dụng.
4. Required properties, types, formats và enum.
5. Authentication/authorization nếu provider contract công bố.
6. Error responses và content types.
7. Quy tắc nghiệp vụ không thể hiện đủ trong schema.

Một ma trận test có thể nhóm theo operation/response, nhưng **coverage phải dựa trên provider contract version thực tế**. Nếu OpenAPI thay đổi, pipeline nên nhận biết contract revision mới và đánh giá lại evidence phù hợp.

Consumer không cần kiểm tra toàn bộ provider API. Nếu OpenAPI có 30 endpoints nhưng `order-service` chỉ dùng 2 endpoints, Pact consumer chỉ cần thể hiện interaction của `order-service`. Provider evidence có trách nhiệm kiểm tra provider contract theo phạm vi test suite provider đã thiết kế; consumers khác có Pact riêng để diễn đạt nhu cầu của họ.

Đây là lý do hai artifact bổ sung cho nhau:

- Pact tránh buộc consumer biết toàn bộ API provider.
- OpenAPI tránh buộc provider tạo một bản đặc tả riêng cho từng consumer.
- Provider tests kiểm tra implementation tuân thủ hợp đồng công bố.

## 19. Quản lý thay đổi provider contract

Giả sử OpenAPI thêm:

~~~yaml
properties:
  sku:
    type: string
  available:
    type: boolean
  quantity:
    type: integer
  reservable:
    type: boolean
~~~

Nếu thêm một property optional, nhiều consumers có thể vẫn tương thích. Nếu đổi `quantity` từ integer thành string hoặc xóa `available`, consumers đang phụ thuộc vào các trường đó có thể bị ảnh hưởng.

Quy trình nên gồm:

1. Sửa OpenAPI trong provider source control.
2. Tạo provider version/build mới.
3. Chạy lint/schema validation trên đặc tả.
4. Chạy provider-side tests trên implementation mới.
5. Publish provider contract và evidence theo cùng version.
6. Đối chiếu với consumer Pacts đã publish.
7. Xem xét compatibility results và các consumer đang deployed.
8. Chỉ triển khai theo policy sau khi có đủ bằng chứng.

Không sửa trực tiếp provider contract trong nền tảng mà bỏ qua repository nguồn nếu tổ chức cần audit/reproducibility. Contract artifact phải truy về commit/build đã tạo ra nó.

### Thay đổi additive không luôn luôn an toàn

Thêm field optional thường ít rủi ro với consumer tolerant, nhưng có thể ảnh hưởng client strict deserializer hoặc consumer dùng schema đóng. Ngược lại, field required mới có thể làm consumer cũ không nhận được dữ liệu cần thiết. Phải xét matcher và hành vi consumer thực tế, không chỉ gắn nhãn additive/breaking theo tên thay đổi.

## 20. Bằng chứng phải gắn đúng provider version

~~~text
Provider version P41:
  OpenAPI hash: abc123
  Provider contract tests: PASS

Provider version P42:
  OpenAPI hash: def456
  Provider contract tests: NOT RUN
~~~

Không dùng evidence của P41 để khẳng định P42 đã tuân thủ OpenAPI def456. Dù code chỉ thay một dòng hoặc contract chỉ thêm field, provider version mới vẫn phải có bằng chứng theo workflow đã quy định.

Nếu cùng P42 publish hai provider contracts khác nhau do pipeline lấy nhầm file từ branch, dữ liệu compatibility trở nên mơ hồ. Nên dùng:

- Immutable provider version (commit SHA/build ID).
- Branch metadata của provider.
- Contract artifact/revision hoặc digest.
- Evidence gắn với đúng provider version và contract content.

Tên metadata cụ thể tùy nền tảng, nhưng **quan hệ giữa artifact và evidence phải truy vết được**.

## 21. Release gate trong bi-directional workflow

Trước khi triển khai consumer C120, tổ chức cần biết:

- Consumer Pact C120 đã publish chưa?
- Provider contract version nào được dùng để so sánh?
- Provider contract có đáp ứng consumer expectations không?
- Provider implementation version nào sẽ chạy trong environment?
- Provider evidence cho version đó có PASS và gắn đúng contract không?
- Các consumers đang deployed khác có còn tương thích với provider change không?

~~~mermaid
flowchart TD
    A["Consumer C120 Pact published"] --> D["Compatibility workflow"]
    B["Provider P41 OpenAPI published"] --> D
    C["Provider P41 conformance evidence published"] --> D
    D --> E{"Consumer contract compatible?"}
    E -->|No| F["Investigate contract mismatch"]
    E -->|Yes| G{"Provider evidence valid for P41?"}
    G -->|No / missing| H["Run/fix provider tests and publish evidence"]
    G -->|Yes| I["Evaluate deployment compatibility"]
    I --> J{"Target environment safe?"}
    J -->|No / unknown| K["Block or investigate release"]
    J -->|Yes| L["Deploy the exact tested artifact"]
~~~

Đây là logic tổng quát, không phải cú pháp CLI cụ thể của một phiên bản PactFlow. Release gate cần đánh giá cả compatibility và evidence theo quy tắc nền tảng. Nếu một trong hai phần thiếu, không nên tự chuyển thành PASS.

## 22. Điều gì xảy ra nếu provider contract không có evidence?

~~~text
Consumer Pact C120: published
Provider OpenAPI P41: published
Compatibility: PASS
Provider implementation evidence: missing
~~~

Điều này có nghĩa consumer expectation phù hợp với provider contract ở mức đối chiếu được hỗ trợ, nhưng chưa có bằng chứng được công bố cho thấy P41 implementation thực hiện contract đó.

Một workflow có thể phân loại trạng thái này là **chưa đủ điều kiện** theo release policy. Không được coi compatibility PASS là kết luận cuối cùng nếu chính sách yêu cầu provider evidence.

Trường hợp ngược lại:

~~~text
Provider OpenAPI P41: published
Provider evidence: PASS
Consumer Pact C120: published
Compatibility: FAIL
~~~

Provider có thể tuân thủ OpenAPI của chính mình, nhưng contract đó không đáp ứng nhu cầu consumer. Provider tests PASS không làm consumer expectation tự biến mất. Hai nguồn bằng chứng phải được đọc riêng.

## 23. Liên hệ với provider verification truyền thống

| Điều kiện dự án | Cách phù hợp để cân nhắc |
|---|---|
| Provider và consumer dùng Pact; provider có thể lấy và verify mọi pact liên quan | CDC provider verification |
| Provider đã có OpenAPI và test suite conformance độc lập; nền tảng hỗ trợ bi-directional | Provider contract + evidence riêng |
| Một số consumer/provider dùng Pact, một số dùng OpenAPI workflow | Kết hợp theo từng boundary, giữ quy tắc rõ |
| API có nhiều semantic/business rules ngoài schema | Bổ sung provider integration/business tests dù dùng workflow nào |

Đừng chuyển toàn bộ hệ thống chỉ vì một workflow mới. Hãy chọn một ranh giới có đặc tả provider đáng tin, consumer Pact được duy trì và provider CI có thể xuất evidence để pilot.

## 24. Bài tập thực hành: inventory API

**Bối cảnh:** `order-service` đọc tồn kho từ `inventory-service`. Consumer dùng Java/Spring và có Pact JVM tests. Provider công bố OpenAPI và chạy Spring Boot.

Consumer interaction:

~~~http
GET /v1/inventory/SKU-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Provider contract khai báo `sku` là string, `available` là boolean, `quantity` là integer. Provider team có test suite độc lập.

### Yêu cầu

1. Viết Pact DSL cho consumer interaction và giải thích test nào gọi client thật.
2. Viết một phần OpenAPI mô tả path parameter `sku` và response `200`.
3. Viết provider integration test với Spring Boot để gọi endpoint qua HTTP và kiểm tra body.
4. Nêu thêm test cần có cho `404`, `401` và `403` nếu API hỗ trợ những response này.
5. Giải thích tại sao chỉ kiểm tra OpenAPI YAML parse thành công không chứng minh implementation đúng.
6. Giả sử OpenAPI và Pact đều nói `quantity` là integer, nhưng provider trả `"5"` dạng string. Bước nào phải phát hiện?
7. Giả sử compatibility PASS nhưng provider evidence chưa được publish. Release gate nên xử lý ra sao?
8. Provider đổi `available` thành `inStock`. Hãy xác định consumer expectation nào bị ảnh hưởng và bằng chứng nào cần cập nhật.
9. Provider P42 dùng cùng OpenAPI với P41 nhưng code đã thay đổi. Vì sao phải có evidence gắn P42?
10. Mô tả metadata cần liên kết giữa Pact C120, OpenAPI P42 và provider test evidence P42.
11. So sánh workflow này với việc provider dùng Pact verifier chạy từng interaction từ Broker.
12. Chỉ ra hai quy tắc nghiệp vụ của inventory không thể kết luận chỉ từ schema và đề xuất test bổ sung.

### Gợi ý thiết kế provider test

~~~java
@Test
void inventoryResponseConformsToProviderContract() {
    // Arrange: seed SKU-42 bằng fixture test độc lập.
    // Act: gửi HTTP GET tới Spring Boot provider.
    // Assert: status, Content-Type và JSON body.
    // Additional: validate response với OpenAPI document đúng version.
}
~~~

Đây là pseudocode minh họa, không phải test đã chạy. Người học cần xác định cách tích hợp OpenAPI validator thực tế với build Java/Spring của dự án.

## 25. Checklist trước khi áp dụng luồng hai chiều

- [ ] Consumer Pact được tạo bởi test gọi client thật, không chỉ viết tay artifact.
- [ ] Provider contract có định dạng/version được nền tảng hỗ trợ.
- [ ] OpenAPI mô tả đúng path, method, parameters, status, headers, schema và security liên quan.
- [ ] Provider contract gắn với provider version và branch chính xác.
- [ ] Provider CI chạy test trên implementation thực tế, không chỉ parse spec.
- [ ] Provider evidence có phạm vi rõ: operations, responses, environment và test suite.
- [ ] Evidence được publish gắn đúng provider version và contract revision.
- [ ] Compatibility result được đọc riêng với provider verification evidence.
- [ ] Consumer expectations và provider schema được so theo matching/compatibility rules thực tế.
- [ ] Những quy tắc nghiệp vụ không diễn đạt được trong OpenAPI có test riêng.
- [ ] Thiếu evidence hoặc thiếu deployment metadata không bị coi là PASS.
- [ ] CI/CD triển khai đúng artifact đã được kiểm tra.
- [ ] Spring Cloud Contract/Pact/OpenAPI được tích hợp theo định dạng được hỗ trợ, không giả định tự tương đương.
- [ ] Secrets và dữ liệu thật không xuất hiện trong Pact, OpenAPI examples hoặc logs.

## 26. Tổng kết

**Luồng hai chiều với đặc tả provider và bằng chứng kiểm thử riêng** kết hợp ba góc nhìn: consumer Pact mô tả nhu cầu thực tế của client; provider contract như OpenAPI mô tả giao diện provider công bố; provider-side tests tạo bằng chứng implementation theo provider contract.

Nền tảng quản lý hợp đồng có thể đối chiếu hai artifact để đánh giá compatibility, nhưng **đối chiếu spec không thay thế việc kiểm tra code provider**. Với Java/Spring, consumer tiếp tục dùng Pact JVM để kiểm tra client; provider duy trì OpenAPI, chạy HTTP conformance/integration tests trên Spring Boot thật và publish evidence gắn với đúng version. Các quy tắc nghiệp vụ, security và behavior ngoài khả năng diễn tả của schema vẫn cần test chuyên biệt.

Khi consumer Pact, provider specification và provider evidence được version hóa và liên kết chính xác trong CI/CD, các nhóm có thể phát hành độc lập với thông tin rõ ràng về **consumer cần gì, provider hứa gì và implementation đã được kiểm tra đến đâu**.
