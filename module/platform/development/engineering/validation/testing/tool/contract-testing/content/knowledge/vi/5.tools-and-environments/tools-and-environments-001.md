# Tổng quan Pact JVM và các thành phần của hệ sinh thái Pact

## 1. Pact JVM giải quyết vấn đề gì?

Trong hệ thống nhiều dịch vụ, consumer gọi API hoặc nhận message do provider cung cấp. Hai nhóm có thể triển khai mã độc lập. Vấn đề xuất hiện khi provider thay đổi giao diện mà consumer vẫn đang dùng: đổi đường dẫn, bỏ một trường trong JSON, đổi kiểu dữ liệu, thay mã lỗi hoặc thay cấu trúc sự kiện. Unit test của từng dịch vụ có thể đều xanh nhưng tích hợp thật vẫn hỏng.

**Pact** là hệ sinh thái công cụ hỗ trợ *consumer-driven contract testing* (CDC): consumer mô tả các tương tác mà chính nó cần, thực thi test trên mã consumer với một mock provider, rồi tạo **pact** — tài liệu hợp đồng có thể được provider xác minh. Provider chạy một bước kiểm tra độc lập trên triển khai của mình để chứng minh nó đáp ứng những tương tác đã công bố.

**Pact JVM** là tập thư viện/tiện ích Pact dành cho hệ sinh thái JVM, thường được dùng với Java, Kotlin, JUnit và các ứng dụng Spring. Pact JVM không phải một giao thức HTTP mới, cũng không phải tên khác của Pact Broker. Nó cung cấp các thành phần giúp viết consumer test, tạo hợp đồng và chạy provider verification trong môi trường JVM.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, mục tiêu học tập là tự động hóa kiểm thử hợp đồng bằng Java/Spring: khai báo interaction, tạo pact, xác minh provider, cô lập dữ liệu, quản lý hợp đồng theo phiên bản qua Pact Broker và kết nối với CI/CD. Spring Cloud Contract là một lựa chọn khác trong cùng lĩnh vực, nhưng bài này tập trung vào **Pact JVM và vai trò từng thành phần của hệ sinh thái Pact**.

Sau bài này, người học cần có thể:

1. Giải thích sự khác biệt giữa Pact, Pact JVM, Pact file, mock server, provider verifier và Pact Broker.
2. Mô tả vòng đời từ consumer test đến provider verification và quyết định triển khai.
3. Nhận diện những phần cần cài trong dự án Java/Spring và những phần là dịch vụ/hạ tầng dùng chung.
4. Đọc được một interaction và hiểu cách provider state, matching rules và version tham gia xác minh.
5. Tránh nhầm kết quả “consumer test xanh” với việc “provider thật đã được xác minh”.

## 2. Bản đồ hệ sinh thái Pact

Pact là một hệ sinh thái nhiều thành phần. Các thành phần giữ vai trò khác nhau và không nhất thiết được cài chung trong cùng ứng dụng.

| Thành phần | Vai trò chính | Thường chạy ở đâu? | Đầu vào/đầu ra quan trọng |
|---|---|---|---|
| **Pact Specification** | Định nghĩa cấu trúc/khả năng của tài liệu Pact, các interaction và quy tắc so khớp | Chuẩn định dạng dùng chung giữa các implementation | Quy ước phiên bản specification và nội dung pact |
| **Pact JVM – Consumer DSL/Test Support** | Cho phép JVM consumer mô tả interaction và kiểm tra client thực tế | Test suite của consumer | Tương tác, mock expectations, pact file |
| **Pact Mock Server** | Giả lập provider theo interaction đã khai báo | Trong quá trình chạy consumer test | Request từ client; response giả lập; đối chiếu request |
| **Pact file** | Artifact mô tả những tương tác consumer yêu cầu ở provider | Kết quả test, artifact store hoặc Broker | Consumer/provider name, request, response, matcher, provider state |
| **Pact JVM – Provider Verification** | Chạy các interaction đã được công bố trên provider thật trong môi trường test | Test suite hoặc pipeline của provider | Pact file/Broker, provider target, kết quả xác minh |
| **Provider State Handler** | Chuẩn bị dữ liệu và tiền điều kiện của mỗi interaction | Mã test phía provider | Tạo trạng thái trước khi gửi request |
| **Pact Broker** | Lưu hợp đồng, version, branch và kết quả verification; hỗ trợ đánh giá khả năng triển khai | Dịch vụ dùng chung hoặc dịch vụ được quản lý | Pact versions, verification results, deployment/release metadata |
| **Pact Broker CLI / các công cụ tích hợp** | Tự động hóa publish, kiểm tra tương thích và ghi nhận phát hành | Developer machine hoặc CI/CD | Các lệnh/workflow tương tác với Broker |
| **Pact Stub Server** | Phục vụ response theo pact đã có mà không cần viết lại consumer test | Môi trường test, demo hoặc test của ứng dụng khác | Hợp đồng làm nguồn cho mock/stub |
| **Pact Plugins** | Mở rộng một số loại tương tác/giao thức theo khả năng của specification và implementation | Công cụ Pact hỗ trợ plugin | Matcher, transport hoặc nội dung do plugin định nghĩa |

Tên package, API và mức hỗ trợ một tính năng có thể khác nhau giữa phiên bản Pact JVM. Khi triển khai, cần chọn **bộ phiên bản tương thích** giữa Pact JVM, Pact specification và JUnit/Spring đang dùng, thay vì sao chép mù một ví dụ của phiên bản khác.

### Sơ đồ quan hệ

~~~mermaid
flowchart TD
    subgraph Consumer["Consumer: order-service"]
        C["Mã HTTP client thật"]
        CT["Pact JVM consumer test"]
        MS["Pact Mock Server"]
        C --> MS
        CT --> C
        CT --> MS
    end
    CT --> P["Pact file: interaction, matcher, provider state"]
    P --> B["Pact Broker: version, branch, verification"]
    subgraph Provider["Provider: inventory-service"]
        PV["Pact JVM provider verifier"]
        PS["Provider-state handlers"]
        API["Spring Boot API thật trong test environment"]
        PS --> API
        PV --> PS
        PV --> API
    end
    B --> PV
    PV --> VR["Kết quả verification"]
    VR --> B
    B --> D["CI/CD: quyết định tương thích khi triển khai"]
~~~

Đường từ Pact Broker đến verifier có thể được thay bằng việc đọc pact file trực tiếp khi thử nghiệm cục bộ. **Broker rất hữu ích cho nhiều phiên bản và nhiều nhóm**, nhưng không phải điều kiện bắt buộc để viết consumer contract test đầu tiên.

## 3. Các khái niệm nền tảng

### Consumer và provider

- **Consumer** là bên phụ thuộc vào một giao diện. Ví dụ `order-service` gọi `inventory-service` để tra cứu tồn kho.
- **Provider** là bên cung cấp giao diện đó. Provider có thể phục vụ nhiều consumer khác nhau.
- Consumer/provider là **vai trò tại một ranh giới**, không phải nhãn cố định cho cả ứng dụng. `order-service` là consumer của inventory API nhưng cũng có thể là provider cho một ứng dụng web.

### Interaction và pact

Một **interaction** là một ví dụ về cuộc trao đổi mà consumer cần, thường gồm request kỳ vọng và response tương ứng. Một **pact** là tập tương tác giữa một consumer và một provider, kèm metadata và các quy tắc cần thiết.

Giả sử consumer gọi `GET /v1/inventory/SKU-42`. Interaction có thể yêu cầu:

- Method `GET` và path `/v1/inventory/SKU-42`.
- Provider state: “SKU-42 tồn tại và có 5 đơn vị hàng”.
- Status response `200`.
- Body với `sku` là chuỗi, `available` là boolean đúng với trạng thái còn hàng và `quantity` là số nguyên.

Nếu consumer cũng cần xử lý SKU không tồn tại, hãy tạo interaction riêng: `GET /v1/inventory/UNKNOWN` trả `404` với mã lỗi đã thống nhất. Không cần mô tả mọi đường dẫn hay mọi lỗi mà consumer không sử dụng.

### Matching rules và example values

Pact cho phép khai báo **giá trị ví dụ** và **quy tắc so khớp** (*matchers*). Chúng không phải cùng một thứ.

| Trường | Giá trị ví dụ | Quy tắc có thể phù hợp | Lý do |
|---|---|---|---|
| `sku` | `"SKU-42"` | String hoặc biểu thức chính quy theo định dạng SKU | Consumer cần chuỗi định danh hợp lệ |
| `available` | `true` | Giá trị chính xác nếu tương tác mô tả “còn hàng” | `false` sẽ làm consumer đi nhánh khác |
| `quantity` | `5` | Integer, có thể kèm điều kiện nghiệp vụ riêng | Không chấp nhận string `"5"` nếu contract yêu cầu number |
| `requestId` | `"req-101"` | Kiểu/định dạng thay vì giá trị cố định | Giá trị có thể thay đổi ở mỗi request |
| `error.code` | `"SKU_NOT_FOUND"` | Giá trị chính xác nếu consumer phân nhánh theo mã | Đổi mã lỗi có thể phá vỡ consumer |

Matcher quá chặt có thể làm test đỏ khi provider thay đổi một trường không ảnh hưởng consumer. Matcher quá rộng có thể bỏ sót thay đổi quan trọng. Mục tiêu là ràng buộc **điều consumer thực sự phụ thuộc**.

### Provider state

Provider state là tên của điều kiện phải đúng trước khi verifier thực hiện interaction. Ví dụ `"SKU-42 exists with five items"` không phải header hoặc tham số HTTP; đó là thông tin dành cho test setup phía provider.

Provider cần chuẩn bị một bản ghi tồn kho phù hợp, thường trong database test hoặc fixture cô lập. Nếu cùng interaction được chạy lại, state phải tái lập được, không dựa vào dữ liệu đang tồn tại ngẫu nhiên trong môi trường dùng chung.

## 4. Tập tin Pact được tạo ra như thế nào?

Consumer test chạy trước **Pact Mock Server**. Mã HTTP client của consumer gửi request thật tới địa chỉ mock server. Công cụ kiểm tra request có khớp interaction đã khai báo hay không và trả response mẫu. Sau khi kiểm thử thành công, pact file được ghi ra để provider sử dụng.

Một pact đơn giản hóa có dạng JSON:

~~~json
{
  "consumer": { "name": "order-service" },
  "provider": { "name": "inventory-service" },
  "interactions": [
    {
      "description": "lookup an available SKU",
      "providerStates": [
        { "name": "SKU-42 exists with five items" }
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/SKU-42"
      },
      "response": {
        "status": 200,
        "headers": { "Content-Type": "application/json" },
        "body": {
          "sku": "SKU-42",
          "available": true,
          "quantity": 5
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": { "version": "3.0.0" }
  }
}
~~~

Đây là **ví dụ cấu trúc giản lược** để hiểu thành phần, không phải artifact được sinh từ dự án cụ thể. Pact thực tế có thể chứa matching rules, generators và metadata khác; cấu trúc chi tiết phụ thuộc phiên bản Pact specification. Không nên chỉnh thủ công pact file để làm test xanh; hãy sửa consumer test và để công cụ sinh artifact theo đúng tương tác mà mã consumer thực hiện.

Pact file không phải API documentation đầy đủ, không chứng minh mọi endpoint provider đều hoạt động và cũng không thay thế OpenAPI. Nó tập trung vào **những ví dụ tương tác đã được consumer xác nhận là cần thiết**.

## 5. Pact JVM phía consumer: DSL, mock server và JUnit

Trong dự án Java/Spring, test phía consumer thường sử dụng:

1. **Pact JVM consumer dependency** tương thích với JUnit đang dùng.
2. **DSL** để khai báo tương tác, ví dụ `PactDslWithProvider` và `PactDslJsonBody`.
3. **Pact Mock Server**, được quản lý trong vòng đời test.
4. **HTTP client thật** của ứng dụng, chẳng hạn lớp bọc `RestClient`, `WebClient` hoặc một client khác.
5. **Assertion** kiểm tra không chỉ request khớp, mà còn client giải mã và xử lý response đúng.

### Ví dụ interaction của consumer Java

Giả sử `InventoryClient` là HTTP client mà `order-service` dùng trong production. Đoạn code dưới đây minh họa phần Pact DSL với JUnit 5:

~~~java
@Pact(consumer = "order-service")
RequestResponsePact inventoryAvailable(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five items")
        .uponReceiving("a request for inventory SKU-42")
        .path("/v1/inventory/SKU-42")
        .method("GET")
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

Đây là **phần khai báo tương tác**, không phải toàn bộ một file test có thể chạy ngay. `@Pact` và DSL API cụ thể cần dependency/import phù hợp phiên bản Pact JVM. Trong test JUnit 5, thường sử dụng extension consumer của Pact và cấu hình provider name; một phương thức test cần thực sự gọi client qua URL của mock server:

~~~java
// Minh họa ý tưởng test; InventoryClient là lớp của ứng dụng.
@Test
@PactTestFor(pactMethod = "inventoryAvailable")
void readsAvailableInventory(MockServer mockServer) {
    InventoryClient client = new InventoryClient(mockServer.getUrl());

    InventoryResult result = client.lookup("SKU-42");

    assertTrue(result.available());
    assertEquals(5, result.quantity());
}
~~~

Trong lớp JUnit 5 thực tế, việc khởi tạo mock server và chọn pact method cần được cấu hình với `@ExtendWith(PactConsumerTestExt.class)` và `@PactTestFor(providerName = "...")` hoặc cơ chế tương đương của phiên bản được dùng. Đoạn trên cố ý lược bỏ lớp, import và cấu hình project để tập trung vào vai trò thành phần.

**Tại sao phải gọi client thật?** Nếu test chỉ khai báo JSON kỳ vọng rồi không thực hiện HTTP request từ mã consumer, nó không chứng minh rằng client đang gửi đúng method/path/header hoặc giải mã response đúng. Pact Mock Server phải quan sát được request phù hợp với interaction.

### Consumer test bảo đảm điều gì, và không bảo đảm điều gì?

Consumer test có thể chứng minh:

- Client gửi request theo thỏa thuận tại ranh giới.
- Response mẫu theo hợp đồng có thể được client đọc/diễn giải.
- Các nhánh xử lý của consumer được test bằng dữ liệu có ý nghĩa.
- Pact artifact được tạo từ những tương tác đã qua bài kiểm tra.

Consumer test **không chứng minh**:

- Provider thật hiện đang hỗ trợ interaction.
- Database thật của provider có dữ liệu chính xác.
- Cấu hình gateway, mạng, xác thực và triển khai production đều đúng.
- Toàn bộ luồng đặt hàng–thanh toán–vận chuyển hoạt động end-to-end.

Phần chứng minh provider đáp ứng hợp đồng nằm ở **provider verification**.

## 6. Pact JVM phía provider: verifier và provider state

Provider verification tải các interaction từ pact file hoặc Pact Broker, chuẩn bị điều kiện cho từng interaction rồi gửi request tới **ứng dụng provider đang chạy trong môi trường test**. Verifier đối chiếu kết quả thực tế với response và matcher đã định nghĩa.

Với Spring Boot và JUnit 5, một cấu trúc minh họa:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-42 exists with five items")
    void prepareAvailableSku() {
        // Chuẩn bị SKU-42, quantity = 5 trong database test cô lập.
        // Không phụ thuộc vào dữ liệu production hoặc test khác.
    }
}
~~~

Đây là **khung khái niệm**: cần cấu hình địa chỉ/credentials của Broker, dependency và import của Pact JUnit 5, môi trường Spring, fixture và version phù hợp với dự án. `@PactBroker` cho biết nguồn hợp đồng từ Broker theo cấu hình; một pilot local có thể chọn đọc pact file từ thư mục qua annotation/cấu hình tương ứng thay vì dùng Broker.

Các vai trò trong ví dụ:

| Thành phần | Trách nhiệm |
|---|---|
| `@Provider("inventory-service")` | Gắn tên provider với tên trong pact |
| `@PactBroker` | Chỉ nguồn hợp đồng từ Broker khi đã cấu hình |
| `@SpringBootTest` | Khởi chạy ứng dụng Spring để kiểm tra HTTP thật |
| `HttpTestTarget` | Chỉ host/port nơi verifier gửi request |
| `@TestTemplate` và invocation provider | Chạy các interaction được chọn qua JUnit |
| `context.verifyInteraction()` | Thực thi kiểm tra tương tác hiện tại |
| `@State(...)` | Tạo điều kiện dữ liệu mà interaction yêu cầu |

Nếu provider đổi `available` từ JSON boolean thành string, hoặc bỏ đường dẫn `/v1/inventory/{sku}`, verification của interaction tương ứng có thể thất bại. Tuy nhiên, nếu provider state chưa được tạo, hoặc verifier trỏ nhầm môi trường, test cũng có thể đỏ. Khi xử lý lỗi, hãy xem phần sai khác cụ thể thay vì lập tức sửa hợp đồng.

### Dữ liệu độc lập và có thể chạy lại

Mỗi interaction có thể cần trạng thái khác nhau:

| Provider state | Dữ liệu cần tạo | Kết quả mong đợi |
|---|---|---|
| `SKU-42 exists with five items` | Tồn kho SKU-42 với quantity 5 | `200` và body còn hàng |
| `UNKNOWN-SKU does not exist` | Không có bản ghi UNKNOWN-SKU | `404` và mã lỗi tương ứng |
| `SKU-EMPTY has no available quantity` | SKU tồn tại nhưng quantity 0 | `200` với trạng thái hết hàng |

Đối với ứng dụng Java/Spring, có thể dùng repository fixture, test database riêng hoặc Testcontainers. Cần tạo/reset dữ liệu ở từng interaction, tránh chia sẻ ID giữa các lượt chạy song song. Tên provider state là mô tả điều kiện nghiệp vụ, **không phải lệnh tự động khiến Pact tạo bản ghi**: nhóm provider phải triển khai handler thực sự.

## 7. Từ pact file đến Pact Broker

Khi chỉ có một consumer và một provider, có thể trao đổi pact file cục bộ để kiểm thử ban đầu. Nhưng khi nhiều nhóm phát hành độc lập, cần giải quyết các câu hỏi:

- Consumer phiên bản nào tạo hợp đồng?
- Hợp đồng nào đang được provider xác minh?
- Provider phiên bản nào đã xác minh hợp đồng nào và kết quả ra sao?
- Phiên bản consumer nào đang được triển khai trong staging/production?
- Provider mới có tương thích với những consumer đang chạy hay không?

**Pact Broker** là kho lưu và điều phối dữ liệu hợp đồng để trả lời các câu hỏi đó. Broker không chạy business logic của provider và không thay thế test runner; verifier vẫn thực hiện HTTP request và gửi kết quả xác minh.

### Những đối tượng quan trọng trong Broker

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Pacticipant | Một bên tham gia hợp đồng (consumer hoặc provider) | `order-service`, `inventory-service` |
| Consumer version | Phiên bản bản dựng của consumer | Commit SHA hoặc định danh build bất biến |
| Provider version | Phiên bản bản dựng của provider được xác minh | Commit SHA của provider |
| Pact content/version | Nội dung hợp đồng giữa hai bên; có thể đổi khi consumer đổi kỳ vọng | Tập interaction cho lookup tồn kho |
| Branch | Nhánh phát triển của pacticipant, hỗ trợ chọn hợp đồng liên quan | `main`, `feature/inventory` |
| Verification result | Kết quả provider version có đáp ứng pact cụ thể hay không | Pass/fail với interaction chi tiết |
| Environment/deployment | Phiên bản được ghi nhận đã triển khai ở đâu | `test`, `staging`, `production` |
| Compatibility matrix | Quan hệ tương thích được tổng hợp từ kết quả verification | Provider vB tương thích với consumer vA |

**Không đồng nhất pact version với provider version.** Consumer tạo hợp đồng từ nhu cầu của nó; provider xác minh với một bản dựng riêng. Một pact có thể được nhiều phiên bản provider xác minh, và một phiên bản provider có thể cần xác minh pact của nhiều consumer.

### Về naming và phiên bản

Hai service phải dùng tên pacticipant nhất quán. Nếu consumer gọi provider `inventory-service` nhưng verifier khai báo `inventory-api`, Broker có thể coi đó là hai pacticipant khác nhau. Kết quả không liên kết đúng dù endpoint và JSON giống nhau.

Version identifier nên gắn với bản dựng bất biến, thường là commit SHA, không phải một nhãn `latest` được ghi đè cho nhiều nội dung khác nhau. Branch, deployment và release status cần được công bố đúng quy trình để quyết định khả năng triển khai có dữ liệu đáng tin cậy.

## 8. Pact Broker CLI, can-i-deploy và ghi nhận triển khai

**Pact Broker CLI** và các API/tích hợp của Broker cho phép thao tác từ pipeline mà không cần làm thủ công trên giao diện quản trị. Các nhiệm vụ thường gặp:

1. Publish pact của consumer sau khi consumer test thành công.
2. Lấy pact liên quan để provider verification.
3. Publish kết quả verification kèm provider version và branch.
4. Hỏi Broker liệu một version có thể triển khai vào môi trường đích hay không.
5. Ghi nhận deployment hoặc release sau khi triển khai thực tế.

Lệnh `can-i-deploy` là bước **đánh giá tương thích dựa trên dữ liệu pact/verification/deployment**, không phải health check production và không tự chạy hết test. Nó hữu ích khi consumer/provider triển khai độc lập: chẳng hạn provider phiên bản mới cần bảo đảm vẫn đáp ứng các consumer được ghi nhận đang chạy trong production.

Một chuỗi thao tác ở mức **khái niệm**, không phải lệnh CLI copy-paste:

~~~text
Consumer CI:
  run unit tests
  run Pact consumer tests
  publish pact with consumer version and branch

Provider CI:
  select relevant pacts from Broker
  run verification against Spring provider
  publish verification with provider version and branch

Before deploy:
  evaluate can-i-deploy for target environment
  stop or continue based on compatibility result

After successful deploy:
  record deployed application version in environment
~~~

Flags, command names bổ sung và cách xác thực phụ thuộc phiên bản CLI/Broker. Khi áp dụng cần dùng tài liệu tương ứng với phiên bản đang triển khai. Không nên tự tạo cú pháp cho một pipeline rồi mặc định nó đúng với mọi bản Pact Broker.

### Nhánh, selector, pending pact và WIP pact

Trong hệ thống có nhiều branch, provider không nên xác minh mọi pact lịch sử một cách vô điều kiện. **Consumer version selectors** giúp chọn các hợp đồng liên quan, chẳng hạn hợp đồng của main branch hoặc những phiên bản đang triển khai. Tập chọn cụ thể nên theo chính sách release của tổ chức.

Một số workflow hỗ trợ **pending pacts** và **work-in-progress (WIP) pacts** để đội provider có thể nhận thay đổi từ consumer sớm mà không nhất thiết chặn mọi bản dựng ngay lập tức. Cần hiểu rằng:

- Pending không có nghĩa hợp đồng đã tương thích.
- Một verification thất bại vẫn phải được ghi nhận và điều tra, kể cả khi chính sách pipeline cho phép build tiếp tục.
- Các tính năng và selector này cần cấu hình phù hợp với khả năng của Broker/verifier đang dùng.
- Trước khi phát hành, điều kiện tương thích với các phiên bản/môi trường liên quan vẫn phải được đánh giá theo chính sách đã thống nhất.

Đừng dùng pending hoặc WIP như cách che giấu lỗi: chúng là công cụ hỗ trợ luồng phối hợp thay đổi giữa các nhóm.

## 9. Webhook, thông báo và nền tảng quản lý hợp đồng

Ngoài lưu trữ artifact và verification, Pact Broker có thể tích hợp với CI qua webhook hoặc cơ chế kích hoạt tương đương. Ví dụ:

- Khi consumer publish pact mới, pipeline provider được thông báo để chạy verification.
- Khi provider verification được publish, pipeline hoặc dashboard cập nhật trạng thái tương thích.
- Khi triển khai, pipeline ghi nhận version/môi trường để các quyết định sau đó có dữ liệu hiện hành.

**Pactflow** là một dịch vụ/nền tảng được quản lý liên quan đến hệ sinh thái Pact. Tùy nhu cầu và môi trường tổ chức, nhóm có thể dùng Broker tự vận hành hoặc dịch vụ được quản lý; lựa chọn triển khai không thay đổi nguyên tắc consumer test và provider verification.

Credentials của Broker là bí mật CI, không nhúng trực tiếp trong test source hoặc pact file. Nếu dùng Broker qua mạng, cần quan tâm quyền publish, quyền verify, quyền đọc hợp đồng và khả năng pipeline truy cập an toàn. Lưu trữ hợp đồng không cần quyền ghi vào database nghiệp vụ của provider.

## 10. Pact Stub Server và sự khác biệt với Pact Mock Server

Hai khái niệm dễ bị nhầm:

| Thành phần | Mục đích | Nguồn mô tả tương tác | Bằng chứng mà nó tạo ra |
|---|---|---|---|
| Mock server trong consumer test | Nhận request từ client thật và trả response theo expectation đang xây dựng | Consumer Pact DSL/test | Client gửi request phù hợp với pact trong test |
| Stub server dùng pact đã có | Phục vụ response theo pact như một dependency giả trong các bài test khác | Pact file/artifact đã được tạo | Ứng dụng thử nghiệm có thể làm việc với stub theo interaction được mô tả |
| Provider verification | Gửi request đến provider thật và đối chiếu hợp đồng | Pact file/Broker và provider state | Provider phiên bản cụ thể đáp ứng pact hay không |

Một stub có thể giúp consumer phát triển ngay cả khi provider chưa chạy, nhưng **stub không thay thế provider verification**. Nếu provider thay đổi response thật và chưa có verification cho pact tương ứng, stub vẫn có thể trả dữ liệu cũ khiến consumer test xanh. Cần xác minh hai phía và dùng artifact đúng version.

## 11. Pact Specification, phiên bản và plugin

Pact Specification quy định cách biểu diễn interaction, matching rules và các khả năng tương ứng. Hệ sinh thái Pact có nhiều implementation theo ngôn ngữ như JVM, JavaScript và các môi trường khác. Việc cùng chia sẻ định dạng giúp consumer và provider có thể dùng thư viện Pact khác nhau, miễn chúng hỗ trợ những tính năng specification đã được sử dụng.

Một số khái niệm cần phân biệt:

- **Version của thư viện Pact JVM:** phiên bản dependency trong Gradle/Maven.
- **Version của Pact Specification:** mức tính năng/định dạng mà pact file sử dụng.
- **Version của ứng dụng consumer/provider:** bản dựng phần mềm được kiểm thử và triển khai.
- **Version của nội dung hợp đồng:** trạng thái pact giữa consumer/provider được lưu trong Broker.

Bốn loại phiên bản này có liên quan nhưng **không phải một số duy nhất**. Nâng dependency Pact JVM không đồng nghĩa đã tạo consumer app version mới, cũng không đảm bảo provider verifier cũ hiểu mọi tính năng specification mới.

Pact có khả năng hỗ trợ tương tác HTTP và một số dạng tương tác message; các phiên bản specification/implementation mới có thể hỗ trợ plugin để mở rộng giao thức hoặc quy tắc so khớp. Tuy nhiên, **khả năng cụ thể phải được xác nhận theo phiên bản thư viện và plugin đang dùng**. Không nên suy rằng một ví dụ HTTP Pact JVM chạy được nguyên trạng cho Kafka, gRPC hoặc một giao thức bất kỳ.

### Message contracts không giống HTTP contracts

Với HTTP, verifier gửi request rồi so sánh response. Với message pact, trọng tâm thường là **message provider tạo ra** và **consumer có thể xử lý nội dung/metadata đó**. Tùy công cụ và dạng interaction, bước verification có thể gọi một hàm tạo message hoặc sử dụng cơ chế đặc thù, chứ không nhất thiết khởi chạy message broker thật.

Một pact message xanh chứng minh nội dung tương tác đã chọn theo hợp đồng, không chứng minh cấu hình topic, offset, ACL, retry, thứ tự message hay độ tin cậy vận chuyển trong production. Những điều đó vẫn cần integration và kiểm thử vận hành riêng.

## 12. Pact JVM và Spring Cloud Contract: cùng mục tiêu, khác cách tổ chức

Module cũng sử dụng **Spring Cloud Contract (SCC)** để sinh test và stub trong hệ sinh thái Spring. Hai công cụ có những điểm tương đồng và khác biệt:

| Tiêu chí | Pact JVM / Pact Broker | Spring Cloud Contract |
|---|---|---|
| Điểm xuất phát thường gặp | Consumer mô tả những tương tác mà nó cần | Contract DSL thường được quản lý cùng provider hoặc qua repository dùng chung |
| Bài test phía consumer | Mã client thật chạy với Pact mock server | Consumer sử dụng stub theo hợp đồng được phát hành |
| Xác minh phía provider | Verifier đọc pact và chạy interaction trên provider | Test sinh ra từ contract DSL được chạy trên provider |
| Quản lý quan hệ version nhiều bên | Pact Broker lưu pact, verification, branch, deployment | Thường dựa vào repository và version của contract/stub artifact |
| Tài sản sinh ra | Pact files, verification results | Generated provider tests và stubs |
| Quan tâm chính | Consumer/provider độc lập và tương thích với các consumer thực tế | Workflow contract DSL, build/test/stub tích hợp với Spring |

Đây là các mô hình áp dụng phổ biến, không phải quy định tuyệt đối rằng một công cụ chỉ được dùng một cách. Cùng một tổ chức có thể có các nhóm sử dụng cả hai. Với một ranh giới cụ thể, cần xác định **một nguồn hợp đồng có thẩm quyền** và cách các nhóm cập nhật để tránh hai bộ expectation mâu thuẫn.

## 13. Quy trình CI/CD tối thiểu cho một ứng dụng Java/Spring

Chọn ranh giới `order-service` → `inventory-service` để thí điểm. Một workflow hoàn chỉnh:

~~~mermaid
flowchart TD
    A["Consumer thay đổi HTTP client"] --> B["JUnit + Pact consumer test"]
    B --> C{Test xanh?}
    C -->|Không| X["Sửa interaction/client"]
    C -->|Có| D["Publish pact, version, branch"]
    D --> E["Provider lấy pact liên quan"]
    E --> F["Spring provider chạy trong test environment"]
    F --> G["Setup provider state"]
    G --> H["Provider verification"]
    H --> I{Verification đạt?}
    I -->|Không| Y["Điều tra sai khác và phối hợp thay đổi"]
    I -->|Có| J["Publish verification result"]
    J --> K["Kiểm tra tương thích phiên bản trước deploy"]
    K --> L{Được phép deploy?}
    L -->|Không| Y
    L -->|Có| M["Deploy và record deployed version"]
~~~

Các bước có thể xuất hiện ở những pipeline khác nhau và không nhất thiết chạy đồng thời. Trong giai đoạn đầu, Broker có thể được thay bằng việc trao đổi pact file để chứng minh consumer/provider verification; nhưng khi triển khai độc lập, **version tracking và compatibility gate** giúp tránh triển khai phiên bản phá vỡ consumer cũ.

### Đề xuất tách trách nhiệm

| Chủ thể | Trách nhiệm tối thiểu |
|---|---|
| Nhóm consumer | Viết interaction dựa trên hành vi client thật; cập nhật pact khi nhu cầu đổi; publish đúng version |
| Nhóm provider | Tạo provider state; giữ provider verification ổn định; điều tra mismatch và publish kết quả |
| Người quản lý CI/CD | Cấu hình truy cập Broker, branch/version, chạy test, chặn deploy theo chính sách và ghi nhận deployment |
| Người thiết kế API | Thống nhất thay đổi tương thích, lỗi có ý nghĩa và kế hoạch migration |

Các tác vụ này không tự sinh chỉ vì cài dependency Pact JVM. Một hệ thống có Pact test nhưng không publish version hoặc không xác minh provider sẽ chưa thu được đầy đủ lợi ích của kiểm thử hợp đồng trong phát hành độc lập.

## 14. Thực hiện pilot: từ máy phát triển đến CI

Một pilot có thể triển khai theo trình tự:

1. **Chọn ranh giới đủ nhỏ.** Ví dụ `GET /v1/inventory/{sku}` với một SKU còn hàng và một SKU không tồn tại.
2. **Chọn dependency Pact JVM và JUnit 5.** Dùng version tương thích với Java/Spring và build tool hiện tại. Với Maven/Gradle, khai báo dependency test theo artifact chính thức tương ứng phiên bản.
3. **Viết consumer test.** Dùng mock server, gọi client thật, assert các nhánh xử lý cần thiết và tạo pact file.
4. **Dùng pact file local để xác minh provider.** Chuẩn bị provider state, chạy Spring Boot ở test environment và kiểm tra response thực tế.
5. **Tích hợp Pact Broker.** Publish pact và kết quả verification với version/branch đã định danh.
6. **Đưa vào CI.** Chạy test tự động, lựa chọn pact liên quan và thêm kiểm tra tương thích trước triển khai khi dữ liệu môi trường sẵn sàng.
7. **Thử một thay đổi phá vỡ trên nhánh test.** Ví dụ đổi `available` thành `inStock` và quan sát verification thất bại; sau đó khôi phục hoặc áp dụng phương án migration đã thống nhất.
8. **Đánh giá pilot.** Đo thời gian phản hồi, độ ổn định, khả năng truy vết tương tác lỗi và công sức duy trì.

### Cấu hình tối thiểu cần quan tâm

| Phần | Ví dụ cấu hình cần có | Lưu ý |
|---|---|---|
| Consumer test runtime | JUnit 5 và Pact consumer test support | Chạy trên JVM; mock server có vòng đời test |
| Provider runtime | Spring Boot test và Pact provider verifier | Target phải trỏ đến đúng phiên bản ứng dụng đang kiểm tra |
| Pact storage | Thư mục pact cục bộ hoặc Broker | Artifact cần đồng nhất tên consumer/provider |
| Broker credentials | Secret/CI variable được cấp quyền | Không commit token vào source |
| Version | Commit SHA hoặc build ID bất biến | Phải gắn đúng consumer/provider build |
| Provider state | Handler, fixture hoặc test database | Mỗi interaction có thể chạy lại |
| Release data | Branch và môi trường triển khai | Là đầu vào quan trọng cho compatibility gate |

Không cần tạo toàn bộ hạ tầng production để viết pact đầu tiên. Nhưng để dùng `can-i-deploy` cho release thật, phải có dữ liệu hợp đồng, kết quả xác minh và phiên bản môi trường đáng tin cậy.

## 15. Chẩn đoán những lỗi Pact thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Consumer test báo request không khớp | Client gửi sai method/path/header/body; interaction mô tả chưa đúng | Xem request thực mà client gửi; so với pact DSL; không chỉ sửa mock cho xanh |
| Pact file được sinh nhưng consumer không thực hiện HTTP call | Test chỉ khai báo expectation, không exercise client thật | Gọi đúng client trong test với URL mock server |
| Provider không tìm thấy pact | Sai tên provider, nguồn pact, selector hoặc credentials | Đồng bộ pacticipant name và kiểm tra cấu hình lấy hợp đồng |
| Provider verification trả `404` | Sai route, context path, gateway prefix hoặc dữ liệu không tồn tại | Xác minh request/target URL và provider state |
| Provider response không khớp body | Đổi field, đổi kiểu, matcher quá chặt hoặc dữ liệu state sai | Đọc diff và xác định liệu đây là thay đổi giao diện hay lỗi fixture |
| Verification chập chờn | Database dùng chung, state setup không độc lập, race condition | Dùng fixture riêng, reset trạng thái, tránh ID dùng chung |
| Consumer xanh nhưng provider chưa được chứng minh | Chỉ chạy mock/stub test | Thêm provider verification và publish result |
| Broker không đủ dữ liệu cho quyết định deploy | Thiếu version/verification/deployment record hoặc selector sai | Hoàn thiện publish và ghi nhận environment/version |
| Build xanh vì pending dù verification thất bại | Chính sách pending/WIP không chặn build | Đánh giá lại điều kiện phát hành và ghi nhận lỗi cần xử lý |
| Pact DSL không tương thích ví dụ | Khác phiên bản Pact JVM, JUnit hoặc specification | Đối chiếu dependency và API tương ứng với phiên bản dự án |

Đặc biệt, một kết quả verification đỏ có thể đến từ **sai khác tương thích thực sự** hoặc **môi trường kiểm thử**. Báo cáo cần giữ được consumer, provider, interaction, version, request và response thực tế để phân loại nguyên nhân đúng.

## 16. Những giới hạn cần hiểu để dùng Pact đúng chỗ

Pact không thay thế toàn bộ chiến lược kiểm thử.

- **Unit test** tiếp tục bảo vệ logic cục bộ, như tính tồn kho còn lại hoặc làm tròn tiền.
- **Integration test** bảo vệ repository, database, message broker, cấu hình hạ tầng và một số kết nối thật.
- **Contract test** bảo vệ tương tác đã được mô tả tại ranh giới consumer/provider.
- **End-to-end test** bảo vệ một số hành trình nghiệp vụ cần phối hợp nhiều dịch vụ.
- **Security/performance/resilience test** kiểm tra các thuộc tính mà pact không tự chứng minh, như quyền truy cập, tải lớn, timeout hoặc phục hồi sau lỗi mạng.

Pact chỉ có thể phát hiện sự phá vỡ mà hợp đồng **đã bảo vệ**. Nếu consumer cần trường `available` nhưng pact không kiểm tra nó, việc provider xóa trường đó có thể không bị phát hiện. Nếu chưa có consumer nào mô tả một endpoint, Pact không tự động tạo coverage cho endpoint đó.

**Không phải mọi thay đổi provider đều phải làm pact thất bại.** Nếu provider thêm một trường mà consumer không phụ thuộc, thay đổi thường có thể tương thích. Hợp đồng nên hạn chế phụ thuộc vào các chi tiết không cần thiết để provider vẫn có khả năng phát triển độc lập.

## 17. Bài tập thiết kế pipeline Pact JVM

Giả sử công ty có:

- `order-service`: Java/Spring, triển khai vài lần mỗi tuần.
- `inventory-service`: Java/Spring, do nhóm khác quản lý, có API `GET /v1/inventory/{sku}`.
- `mobile-api`: một consumer khác của cùng provider.
- Một Pact Broker dùng chung và pipeline CI cho từng service.

Hãy thực hiện bài tập:

1. Xác định pacticipant nào là consumer/provider tại từng ranh giới.
2. Viết hai interaction cho `order-service`: SKU có hàng và SKU không tồn tại. Nêu provider state cần có.
3. Chọn matcher cho `sku`, `quantity`, `available` và mã lỗi theo hành vi consumer thực.
4. Mô tả nơi chạy consumer Pact test và nơi chạy provider verification; giải thích vì sao chỉ dùng stub là chưa đủ.
5. Thiết kế naming và version policy để Broker có thể phân biệt các build của `order-service`, `inventory-service` và `mobile-api`.
6. Mô tả cách kiểm tra một phiên bản `inventory-service` mới vẫn tương thích với cả hai consumer đang triển khai.
7. Chủ động thay đổi JSON field `available` → `inStock` trên nhánh test và dự đoán kết quả consumer test, provider verification và compatibility gate.

Một lời giải tốt phải chỉ rõ **artifact nào do phía nào tạo**, **kiểm tra nào chạy trên mock** và **kiểm tra nào chạy trên provider thật**. Ngoài ra, cần nêu khi nào ghi nhận deployment để Broker đánh giá đúng môi trường.

## 18. Tổng kết và thuật ngữ cốt lõi

| Thuật ngữ | Ghi nhớ ngắn |
|---|---|
| Pact JVM | Các thư viện/công cụ Pact để viết và xác minh hợp đồng trong hệ sinh thái JVM |
| Consumer contract test | Test gọi client thực tế trên mock provider và tạo hợp đồng |
| Pact Mock Server | Giả lập provider theo interaction trong consumer test |
| Pact file | Artifact mô tả các tương tác đã thỏa thuận, không phải mọi endpoint provider |
| Provider state | Điều kiện dữ liệu được provider chuẩn bị để verification tái lập được |
| Provider verification | Xác minh phiên bản provider thật đáp ứng pact |
| Pact Broker | Kho lưu hợp đồng, version, verification và dữ liệu phát hành |
| Pact Broker CLI | Công cụ tự động hóa thao tác Broker từ CI |
| Can-I-Deploy | Câu hỏi tương thích dựa trên ma trận hợp đồng/xác minh/triển khai |
| Pact Specification | Định dạng và khả năng hợp đồng được chia sẻ giữa các implementation |
| Pact Plugins | Khả năng mở rộng theo loại tương tác hoặc giao thức được implementation hỗ trợ |

**Tư duy xuyên suốt:** Pact JVM giúp nhóm JVM tạo và xác minh những thỏa thuận mà consumer đang dùng; Pact Broker giúp theo dõi thỏa thuận đó qua các phiên bản và môi trường; CI/CD biến kết quả verification thành tín hiệu trước triển khai. Chỉ khi kết hợp cả **consumer test trên client thật**, **provider verification với dữ liệu cô lập**, và **quản lý phiên bản đúng**, nhóm mới có bằng chứng đáng tin cậy rằng thay đổi giao diện không âm thầm phá vỡ tích hợp.
