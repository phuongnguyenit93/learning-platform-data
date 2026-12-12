# Luồng phát triển trên feature branch

Trong một hệ thống Java/Spring có nhiều service triển khai độc lập, hai nhóm có thể phát triển cùng một tính năng trên **hai feature branch khác nhau hoặc cùng một tên branch**. Ví dụ nhóm `checkout-service` muốn hiển thị tình trạng tồn kho trong giỏ hàng, còn nhóm `catalog-api` phải bổ sung dữ liệu tồn kho vào API. Nếu chỉ đợi merge vào `main` rồi mới chạy Pact, một thay đổi có thể phá vỡ tích hợp trước khi phát hiện. Nếu ngược lại, consumer publish Pact mới trên feature branch và provider CI lập tức coi mọi kỳ vọng chưa được hỗ trợ là lỗi bắt buộc của production, nhóm provider sẽ bị chặn bởi những tính năng **chưa được triển khai**.

Luồng phát triển với **Pact Broker branches**, **application versions bất biến**, **consumer version selectors**, **pending/WIP pacts** và **can-i-deploy** giúp hai nhóm trao đổi kỳ vọng sớm nhưng vẫn phân biệt được *hợp đồng đang thử nghiệm* với *phiên bản đang hoạt động ở một môi trường*. Bài thuộc chương **Phiên bản và nhánh** của module kiểm thử hợp đồng Java/Spring, sử dụng Pact JVM, Pact Broker và CI/CD; Spring Cloud Contract được đối chiếu ở các điểm cần phân biệt.

Mục tiêu của bài là trả lời có hệ thống:

1. Consumer tạo Pact mới trên feature branch thì publish thế nào để không làm hỏng dữ liệu của `main`?
2. Provider chọn Pact nào để vừa bảo vệ các consumer đang deploy, vừa nhận phản hồi sớm cho tính năng mới?
3. Khi một Pact mới chưa tương thích, kết quả test, pending status và khả năng deploy khác nhau ra sao?
4. Sau khi merge, build mới mang branch/version gì và cần kiểm tra điều gì trước khi triển khai?

## 1. Bốn khái niệm không được đánh đồng

| Khái niệm | Ví dụ | Trả lời câu hỏi | Điều không được suy ra |
|---|---|---|---|
| **Git branch** | `feature/show-stock` | Mã nguồn đang phát triển ở nhánh nào? | Branch chính là một bản build bất biến |
| **Pact Broker branch** | `feature/show-stock` gắn với participant version | Version ứng dụng nào thuộc luồng phát triển nào? | Hai participant trùng tên branch tự động tương thích |
| **Application version** | `checkout-service@c8f42a1` | Bản consumer/provider cụ thể nào đã tạo/test Pact? | Version có thể đổi nội dung mã mà vẫn được coi là một bản |
| **Deployment environment** | `test`, `staging`, `production` | Version nào thực sự đang chạy ở môi trường đích? | Branch `main` luôn là version đang chạy production |

Ví dụ `checkout-service@c8f42a1` thuộc branch `feature/show-stock`. Dù cả branch tiếp tục nhận commit, version `c8f42a1` vẫn định danh **một build cụ thể**, không phải toàn bộ trạng thái hiện tại của branch. Cùng tên branch `feature/show-stock` có thể xuất hiện ở `catalog-api`; đó là **hai participant độc lập**, và việc trùng tên chỉ hữu ích nếu workflow chủ động sử dụng matching-branch selection.

Một version có thể được liên kết với branch qua metadata trên Broker. Khi commit tiếp theo được build, tạo **application version mới** thay vì publish Pact nội dung khác dưới cùng version. Khi merge vào `main`, CI của `main` thường sinh build/version mới và publish Pact với branch `main`, chứ không “đổi nhãn” bản Pact feature thành bằng chứng của một build không được kiểm thử.

## 2. Vì sao feature-branch workflow cần Pact Broker?

Không có thông tin branch/version, provider có thể gặp hai thái cực:

- **Chỉ kiểm tra Pact cũ:** provider CI rất xanh, nhưng không nhận ra rằng consumer mới sắp cần field `availability`.
- **Kiểm tra mọi Pact mới như điều kiện bắt buộc:** một consumer PR vừa publish hợp đồng chưa được provider hỗ trợ có thể làm đỏ toàn bộ provider pipeline `main`, dù không có ứng dụng đang triển khai nào bị phá vỡ.

Pact Broker giúp lưu một quan hệ có nhiều chiều:

```text
consumer participant + consumer version + branch
              |
              | publishes Pact (interaction expectations)
              v
provider participant + provider version + branch
              |
              | verification result for the selected Pact
              v
environment / deployment records + compatibility decision
```

Vì vậy, **khả năng tương thích không phải thuộc tính của một branch đứng riêng**. Nó là bằng chứng về **cặp consumer–provider version** và tập hợp ứng dụng thực sự cần bảo vệ khi deploy.

## 3. Tình huống xuyên suốt: hiển thị tồn kho trên checkout

Giả sử ban đầu `checkout-service` lấy giá từ `catalog-api` qua:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Response đang được hai bên hỗ trợ:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

Nhóm checkout tạo branch `feature/show-stock` để hiển thị số lượng có thể đặt. Consumer mới muốn đọc trường `availability.inStock`:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  },
  "availability": {
    "inStock": true
  }
}
```

`catalog-api` `main` hiện chưa trả `availability`. Trong giai đoạn phát triển, đây là **một kỳ vọng mới chưa được đáp ứng**, không nhất thiết là lỗi của provider đang phục vụ production. Nhưng **checkout mới không được deploy** vào môi trường còn dùng provider thiếu field này, trừ khi consumer có cơ chế tương thích/feature flag đúng và hợp đồng phản ánh hành vi thực.

Từ tình huống này, ta sẽ thiết kế một luồng hợp đồng trên branch không làm giả bằng chứng hoặc biến mismatch thành “green”.

## 4. Sơ đồ vòng đời của một feature branch

```mermaid
flowchart TD
    A["Consumer branch: feature/show-stock"] --> B["Viết Pact consumer test cho availability"]
    B --> C["Chạy test với mock, sinh Pact JSON"]
    C --> D["Publish Pact + consumer SHA + branch"]
    D --> E["Broker lưu Pact của feature branch"]
    E --> F["Provider feature branch chọn Pact mới"]
    F --> G["Implement + verify trên provider test target"]
    G --> H["Publish verification + provider SHA"]
    H --> I{"Compatibility của candidate versions đạt?"}
    I -->|Không| J["Điều chỉnh provider/consumer, tạo version mới"]
    J --> B
    I -->|Có| K["PR review và merge theo thứ tự an toàn"]
    K --> L["Main CI build version mới, publish/verify"]
    L --> M["can-i-deploy theo environment"]
    M --> N{"Đủ bằng chứng cho deploy?"}
    N -->|Không| O["Bổ sung verification hoặc sửa breaking change"]
    N -->|Có| P["Triển khai artifact đã verify"]
    P --> Q["Record deployment thành công"]
```

**Không tự động chuyển từ “feature branch Pact PASS” sang “production được phép deploy”.** Phải hỏi Broker về **candidate version và môi trường đích**, vì production có thể đang chạy một tập consumer/provider versions khác với branch đang test.

## 5. Bước 1 — Consumer sửa code và Pact trên feature branch

Consumer có thể dùng Pact JVM JUnit 5 để mô tả phần API mới. Ví dụ rút gọn:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutStockPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact productWithStock(PactDslWithProvider pact) {
        return pact
            .given("product sku-42 has stock")
            .uponReceiving("checkout requests product availability")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "VND")
                    .closeObject()
                    .object("availability")
                        .booleanType("inStock", true)
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "productWithStock")
    void checkoutCanReadAvailability(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());
        ProductDetail product = client.load("sku-42");

        assertEquals("sku-42", product.sku());
        assertTrue(product.availability().inStock());
    }
}
```

Ví dụ giả định các lớp `CatalogClient` và `ProductDetail` đã được dự án định nghĩa; cần import và dependency Pact consumer/JUnit Jupiter tương ứng. Ý nghĩa:

- `@Pact` biểu diễn nhu cầu của **checkout**, không phải response hiện tại của catalog `main`.
- `@PactTestFor` gắn interaction test với provider logic.
- Test thực sự dùng HTTP client trỏ vào Pact `MockServer`; nếu chỉ mock chính client bằng Mockito, không còn kiểm thử request HTTP thực.
- `booleanType("inStock", true)` bảo vệ JSON boolean; nếu consumer chỉ cần kiểu boolean thì `true` là giá trị ví dụ. Nếu nghiệp vụ đòi hỏi “còn hàng = true” cho provider state này, có thể cần equality/value assertion mạnh hơn.
- `given("product sku-42 has stock")` là provider state cần chuẩn bị khi provider verify; consumer test không tự seed database thật.

### 5.1. Consumer test xanh chưa chứng minh catalog sẵn sàng

Consumer test PASS cho biết checkout đọc được response mà Pact mock server đã trả. Nó **không chứng minh** `catalog-api` `main` có field `availability`. Bước cần tiếp theo là publish Pact mới, rồi provider feature branch hoặc provider CI xác minh.

### 5.2. Chú ý version và matcher trong tính năng đang thay đổi

Không nên tạo Pact khóa cứng `availableQuantity=17` nếu checkout chỉ cần kiểu số; dữ liệu tồn kho thay đổi tự nhiên. Nhưng cũng không nên dùng matcher quá lỏng đến mức nhận string `"seventeen"` khi client yêu cầu integer.

Với endpoint có nhiều trạng thái, hãy tạo interaction rõ ràng cho `inStock=true` và `inStock=false` nếu checkout thực sự có các luồng xử lý khác nhau. Việc bỏ các nhánh lỗi hoặc tình trạng hết hàng khỏi Pact khiến hợp đồng không phản ánh đúng phạm vi consumer mới.

## 6. Bước 2 — Publish Pact từ branch với version bất biến

Sau consumer test, CI có thể tạo:

```text
build/pacts/
└── checkout-service-catalog-api.json
```

Chỉ publish khi test đã chạy, file mới thuộc **run hiện tại**, đúng participant names và có interaction cần thiết. Một lệnh CLI minh họa:

```bash
pact-broker publish build/pacts --consumer-app-version "$CONSUMER_SHA" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Ví dụ biến trong trusted CI:

```text
CONSUMER_SHA=c8f42a1
CONSUMER_BRANCH=feature/show-stock
PACT_BROKER_URL=https://pact.example.internal
PACT_BROKER_TOKEN=<CI secret, không hiển thị giá trị>
```

Đây là cú pháp Pact Broker CLI mang tính minh họa; cần ghim CLI/Broker version và kiểm tra options thực tế của toolchain. Token phải lấy từ secret store, không hardcode vào repo, file Pact hoặc log.

**Những metadata quyết định đúng/sai:**

| Trường | Giá trị đúng | Giá trị dễ gây hỏng workflow |
|---|---|---|
| Consumer participant | `checkout-service` | `checkout-service-feature-show-stock` |
| Consumer version | SHA/build ID của **checkout** | SHA của catalog hoặc chuỗi `latest` |
| Consumer branch | `feature/show-stock` | Mặc định `main` cho mọi PR |
| Provider participant trong Pact | `catalog-api` | `catalog-api-staging` |
| Pact artifact | File vừa sinh từ consumer test | File còn sót của workspace cũ |

Tạo participant khác cho mỗi feature branch làm **phân mảnh danh tính**: provider selectors và lịch sử compatibility khó liên kết các version của cùng ứng dụng. Broker branch và application version đã được thiết kế để biểu đạt đúng tình huống này.

### 6.1. Có thể publish bằng Gradle plugin không?

Có. Trong dự án Gradle, build plugin Pact có thể điều phối tác vụ publish với `pactDirectory`, Broker URL, credentials, version và branch từ CI. Tên DSL và task như `pactPublish` phụ thuộc phiên bản plugin. Dù dùng plugin hay CLI, nguyên tắc không thay đổi:

1. Consumer Pact tests chạy trước.
2. Output directory Pact được kiểm tra.
3. Application version không bị tái sử dụng cho nội dung khác.
4. Publish khai báo **branch thực**, không ghi cố định `main`.
5. CI kiểm tra Broker đã nhận Pact đúng participant/version.

Đừng chạy cả plugin và CLI với hai thư mục khác nhau chỉ để “chắc chắn”; chúng có thể publish hai hợp đồng mâu thuẫn dưới cùng version.

## 7. Bước 3 — Provider chọn Pact nào trên feature branch?

Phía provider `catalog-api` có hai nhu cầu đồng thời:

- **Bảo vệ production:** xác minh Pact của những consumer versions đang được deploy/released ở các môi trường cần hỗ trợ.
- **Phản hồi sớm:** kiểm tra Pact mới của `checkout-service` feature branch trước khi các bên merge.

Pact Broker hỗ trợ **consumer version selectors**; các khái niệm thường gặp gồm:

| Selector/nhóm lựa chọn | Mục tiêu | Chú ý |
|---|---|---|
| **main branch** | Pact đại diện cho luồng chính của consumer | Không mặc nhiên là version đang chạy production |
| **matching branch** | Chọn Pact có branch trùng tên branch provider đang chạy | Chỉ hiệu quả khi hai nhóm thống nhất tên branch |
| **explicit branch** | Chọn Pact của branch consumer chỉ định | Phù hợp khi branch names hai repo khác nhau |
| **deployed/released versions** | Bảo vệ consumer versions đang chạy hoặc đã phát hành ở environment | Cần deployment/release records được cập nhật |
| **WIP Pact selection** | Khám phá các Pact mới chưa được chọn bằng selectors thông thường theo cơ chế Broker hỗ trợ | Phụ thuộc cấu hình tính năng và phiên bản Broker/verifier |

Một chiến lược thực dụng là **luôn bảo vệ các consumer hiện hoạt**, đồng thời **thêm Pact đang phát triển** mà provider muốn hỗ trợ. Không nên thay tập production consumers bằng “chỉ latest feature Pact”.

### 7.1. Matching branch không phải “matching provider version”

Giả sử:

```text
checkout-service:
  branch = feature/show-stock
  version = c8f42a1

catalog-api:
  branch = feature/show-stock
  version = p77ab33
```

Khi provider verifier dùng chiến lược matching branch, Broker có thể chọn Pact từ consumer branch `feature/show-stock` phù hợp với provider branch đang chạy. Nó **không** khẳng định hai SHA liên quan, cũng không tự tạo verification result. Phải thực sự chạy provider verifier trên build `p77ab33`.

Nếu hai repository đặt tên khác nhau:

```text
checkout: feature/show-stock
catalog:  feature/add-availability
```

matching branch đơn thuần có thể không chọn được Pact cần thiết. Khi đó chọn explicit consumer branch hoặc một workflow liên kết branch có chủ đích. Nếu có fallback sang main khi không tìm được matching branch, log phải làm rõ Pact nào **thực sự được chọn**. Một build xanh vì vô tình chỉ verify Pact main cũ **không chứng minh tính năng mới tương thích**.

### 7.2. Pseudo-configuration chọn Pact

Ví dụ **khái niệm** của cấu hình provider CI, không phải JSON API bắt buộc của mọi Pact JVM:

```json
{
  "providerBranch": "feature/show-stock",
  "consumerVersionSelection": [
    {"deployedOrReleased": true},
    {"matchingBranch": true},
    {"branch": "feature/show-stock"}
  ],
  "includeWipPacts": true
}
```

Các selector và cách kết hợp có thể khác theo Pact Broker/JVM versions, khả năng của plugin và quyền truy cập. Không copy đoạn pseudo-JSON vào `@PactBroker` rồi mặc định nó có hiệu lực. Cần cấu hình bằng annotation, system properties hoặc client option đúng phiên bản; sau đó xác nhận danh sách Pact thực được tải.

**Điều cần kiểm tra sau khi chọn:** số Pact/interactions phải tương ứng với mục tiêu của run; không chấp nhận `0 interactions` hoặc chỉ một Pact cũ là bằng chứng tính năng đã được kiểm chứng.

## 8. Bước 4 — Provider thực hiện tính năng và verify Pact

`catalog-api` tạo branch `feature/show-stock`, thêm field `availability.inStock` và chạy provider verification bằng Pact JVM/JUnit 5 trên Spring Boot test runtime.

Khung provider test:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 has stock")
    void productHasStock() {
        // Fixture chỉ trong database test cô lập.
        products.deleteAll();
        products.save(productFixture("sku-42", 12, "VND"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Ví dụ cần imports, definition `productFixture`, repository, Broker auth, consumer version selectors và dependency đúng Pact JVM version. Mục đích minh họa integration path chứ không phải project có thể biên dịch độc lập.

Quan trọng:

- `@Provider("catalog-api")` phải trùng provider name bên trong Pact.
- `@PactBroker` chỉ xác định **nguồn Pact**, không tự đảm bảo result được publish.
- `@State` phải tạo được đúng dữ liệu theo `given` của consumer.
- `HttpTestTarget` gọi server Spring Boot thực đang lắng nghe, không gọi Pact mock server.
- `context.verifyInteraction()` kiểm tra response provider theo Pact matcher.
- Test phải chạy với **candidate provider version** và các Pact thực sự được chọn trên feature branch.

Nếu verifier báo `availability` missing, cần xác nhận provider đang chạy build feature mới và fixture đúng; không sửa Pact bỏ field chỉ để vượt qua test khi consumer vẫn cần nó.

## 9. Bước 5 — Publish kết quả verification cho provider version

Một provider test JUnit PASS ở branch chỉ là **bằng chứng cục bộ**. Để Broker có cơ sở kiểm tra cặp candidate versions, provider CI cần publish result theo đúng provider build identity.

Ví dụ các JVM properties thường dùng trong workflow Pact JVM provider:

```text
pact.verifier.publishResults=true
pact.provider.version=p77ab33
pact.provider.branch=feature/show-stock
```

Định danh:

| Bằng chứng | Participant | Version | Branch |
|---|---|---|---|
| Consumer Pact | `checkout-service` | `c8f42a1` | `feature/show-stock` |
| Provider verification | `catalog-api` | `p77ab33` | `feature/show-stock` |

Tên property và việc hỗ trợ branch/publication phải được kiểm tra với bản Pact JVM đang sử dụng. Đừng publish verification từ máy cá nhân với provider SHA của CI main: test có thể chạy trên code chưa commit hoặc cấu hình khác, tạo bằng chứng sai nguồn.

Sau publish, xác minh trên Broker:

1. Consumer Pact mới nằm dưới đúng `checkout-service@c8f42a1`.
2. Provider result nằm dưới `catalog-api@p77ab33`.
3. Đúng Pact content/consumer version đã được verify, không phải hợp đồng main cũ.
4. Kết quả ghi nhận PASS/FAIL thật; không biến trạng thái “not selected” thành PASS.
5. Branch và môi trường được quản lý riêng, không trộn vào participant name.

## 10. Pending pacts: một Pact mới thất bại chưa chắc phải chặn provider main

Trong phối hợp consumer-driven, consumer có quyền đề xuất expectation mới, nhưng provider có thể chưa kịp triển khai. Nếu mọi Pact mới đều làm **provider main CI fail ngay**, một nhánh consumer chưa merge có thể gây áp lực lớn lên mọi provider build.

**Pending pact** là một cơ chế của Pact Broker/provider verifier giúp xử lý vấn đề này. Nói đơn giản, một Pact chưa được provider branch liên quan verify thành công có thể được xem là *pending*, tùy điều kiện và dữ liệu Broker. Khi tính năng này được bật và hỗ trợ, thất bại của pending Pact có thể **không làm build provider bị fail** chỉ vì yêu cầu chưa được provider chính thức đáp ứng.

Nhưng cần phân biệt ba sự thật:

1. **Interaction có thể đã verify FAIL thật.** Pending không biến response sai thành đúng.
2. **Build provider CI có thể không bị chặn bởi pending failure**, theo cấu hình verifier.
3. **Kết quả tương thích dùng cho deploy vẫn phải xét thực tế.** Không được diễn dịch “test job xanh vì pending” thành “provider candidate tương thích consumer candidate”.

### 10.1. Ví dụ

```text
Consumer Pact: checkout-service@c8f42a1
Branch: feature/show-stock
Request: GET /products/sku-42
Expected: response.availability.inStock (boolean)

Provider main build: catalog-api@p70
Actual: availability field absent

Verification result: FAIL for this Pact
Pending handling: có thể không chặn main CI
Deployability of checkout c8f42a1 against catalog p70: chưa được chứng minh
```

Nếu nhóm muốn deploy checkout mới mà provider production vẫn là `p70`, chính kết quả mismatch này cho biết **không an toàn** khi không có backward-compatible fallback. Cơ chế pending giúp phát triển linh hoạt, **không phải giấy phép bỏ qua breaking changes**.

### 10.2. Pending không đồng nghĩa bỏ qua tất cả lỗi

Thông thường các Pact đã từng được verify thành công theo dữ liệu/bối cảnh provider branch không nên được đối xử như một feature Pact hoàn toàn chưa có cam kết. Nếu phiên bản provider kế tiếp phá vỡ một contract đã hỗ trợ, đây là lỗi hồi quy cần chặn theo chính sách.

Các chi tiết xác định “pending” phụ thuộc Broker và provider verifier version. Phải xem trạng thái thực trong kết quả verification, tránh tự gắn cờ pending bằng cách đổi tên branch hoặc sửa Pact.

## 11. WIP pacts: khám phá nhu cầu consumer mới mà không phá main

**Work-in-progress pacts** (WIP pacts) là cơ chế chọn bổ sung những Pact mới liên quan mà selectors đã cấu hình có thể chưa bao phủ, tùy hỗ trợ/cấu hình trên Broker và verifier. Mục tiêu là để provider nhận được tín hiệu sớm về nhu cầu consumer đang phát triển mà không phải khai báo thủ công mọi tên branch.

Ví dụ:

```text
Consumer checkout feature branch -> Pact availability mới
Provider main selectors -> Pact main/deployed consumers
WIP enabled -> có thể nhận thêm Pact availability mới
Provider main chưa hỗ trợ -> verification fail ở Pact đó
Pending semantics -> có thể không chặn provider main CI
```

**Hai cơ chế không đồng nghĩa:**

- *WIP selection* liên quan **Pact nào được chọn để thử verify**.
- *Pending semantics* liên quan **mismatch của Pact đã chọn có làm build fail theo chính sách hiện tại hay không**.

Chúng thường phối hợp nhưng không nên bị gộp thành “WIP là những Pact tự động pass”. Cần kiểm tra phiên bản Broker/verifier, điều kiện thời gian và khả năng cấu hình WIP, cũng như hiển thị Pact list/verification results thực tế.

### 11.1. Khi nào không nên bật WIP bừa bãi?

Trong repository có hàng chục consumer feature branches, WIP selection có thể làm tăng số interaction và thời gian build. Nếu producer state handlers phải tạo dữ liệu cho nhiều tính năng chưa được triển khai, CI có thể gặp noise lớn. Cần:

- Thiết kế nguồn Pact đúng participants và provider ownership.
- Theo dõi số Pact được chọn và thời gian verify.
- Phân biệt pending failures với regression failures.
- Hạn chế branch/tính năng lỗi thời theo chính sách retention/cleanup.
- Giữ release gate dựa trên actual compatibility, không chỉ exit code của job có pending.

## 12. Bước 6 — Kiểm tra tương thích của candidate versions

Khi hai nhánh feature đã verify nhau thành công, đừng vội merge chỉ dựa vào dòng `BUILD SUCCESS`. Một kết quả quan trọng là **cặp version nào đã được verify** và **bản nào sẽ triển khai vào môi trường nào**.

Giả sử:

```text
checkout-service@c8f42a1 (feature/show-stock)
catalog-api@p77ab33    (feature/show-stock)
Verification of c8f42a1 against p77ab33: PASS

Production currently:
checkout-service@c7a0000
catalog-api@p70
```

Điều này chứng minh candidate provider có thể đáp ứng Pact của candidate consumer **trong phạm vi interaction được test**, nhưng production vẫn chạy `p70`. Consumer candidate `c8f42a1` không nên deploy trước provider có hỗ trợ mới, trừ khi checkout có fallback an toàn đã được test và hợp đồng phản ánh điều đó.

### 12.1. can-i-deploy theo môi trường

Một lệnh minh họa để hỏi khả năng triển khai provider candidate:

```bash
pact-broker can-i-deploy --pacticipant catalog-api --version "$PROVIDER_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Và với consumer candidate:

```bash
pact-broker can-i-deploy --pacticipant checkout-service --version "$CONSUMER_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Đây là cú pháp minh họa cho Pact Broker CLI hỗ trợ `--to-environment`. Ý nghĩa là **đánh giá phiên bản ứng viên trước những participant versions có liên quan ở môi trường production**, dựa trên records thực tế. Nếu production đang chạy provider cũ, kết quả cho consumer mới có thể là incompatibility hoặc thiếu bằng chứng, ngay cả khi provider feature branch đã PASS.

Không nhầm `--to-environment production` với nhãn Git branch `main`. Môi trường là **dữ liệu triển khai**, không phải trạng thái mã nguồn.

### 12.2. Sau khi deploy, ghi nhận đúng môi trường

Ví dụ:

```bash
pact-broker record-deployment --pacticipant catalog-api --version "$PROVIDER_SHA" --environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Chỉ ghi nhận sau khi deployment **thực sự thành công**. Nếu rollback, dữ liệu môi trường cũng cần được cập nhật theo quy trình vận hành, nếu không Broker sẽ đánh giá compatibility bằng versions lỗi thời.

## 13. Merge và phát hành theo trình tự expand–contract

Với field mới `availability.inStock`, một trình tự thường an toàn là:

1. **Provider mở rộng** response để hỗ trợ field mới mà không xóa `sku` hoặc `price` cũ.
2. Provider feature branch verify cả Pact cũ của consumer production và Pact mới của checkout feature.
3. Merge provider trước (nếu backward compatibility bảo đảm), CI `main` sinh **provider version mới**, chạy verification và publish result.
4. Triển khai provider mới sau `can-i-deploy` theo environment đích.
5. Consumer merge branch tính năng, main CI sinh **consumer version mới**, chạy Pact tests và publish contract cho `main`.
6. Consumer chạy `can-i-deploy` để xác nhận provider ở environment đích đã hỗ trợ expectation mới.
7. Triển khai consumer, ghi nhận deployment.
8. Chỉ khi tất cả consumer versions cũ ngừng dùng một field cũ mới cân nhắc giai đoạn **contract** (loại bỏ hành vi cũ).

```mermaid
sequenceDiagram
    participant CF as Checkout feature CI
    participant PF as Catalog feature CI
    participant B as Pact Broker
    participant PM as Catalog main/deploy
    participant CM as Checkout main/deploy
    CF->>B: Publish Pact mới + consumer version/branch
    PF->>B: Verify Pact feature và Pact hiện hoạt
    PF->>B: Publish result + provider feature version
    PM->>B: Publish/verify provider main build mới
    PM->>B: can-i-deploy provider vào production
    PM->>PM: Deploy provider tương thích ngược
    PM->>B: Record provider deployment
    CM->>B: Publish Pact consumer main build
    CM->>B: can-i-deploy consumer vào production
    CM->>CM: Deploy consumer có chức năng mới
    CM->>B: Record consumer deployment
```

Đây là **một thứ tự triển khai phù hợp khi provider mở rộng tương thích ngược**; không phải mọi thay đổi đều có thể provider-first. Nếu chỉ có thể đổi giao diện theo cách breaking, cần API version mới, song song hai định dạng hoặc kế hoạch migration có điều phối.

### 13.1. Vì sao không chỉ sửa branch rồi đổi nhãn `main`?

Một Pact đã publish từ `checkout-service@c8f42a1` mang nội dung được tạo bởi mã nguồn và test cụ thể. Sau merge, main CI nên build và chạy lại để chứng minh bản merge thực sự giữ hợp đồng đó. Merge conflict, dependency change hoặc feature flag có thể làm nội dung Pact khác với feature candidate.

Bởi vậy “feature verification PASS” là **feedback sớm có giá trị**, nhưng không tự thay thế verification của build release cuối cùng.

## 14. Hai repo đặt tên branch khác nhau: phối hợp thế nào?

Có nhiều mô hình:

| Mô hình | Ưu điểm | Rủi ro và kiểm soát |
|---|---|---|
| Cùng tên `feature/show-stock` ở consumer/provider | Matching-branch selectors dễ áp dụng | Phụ thuộc kỷ luật đặt tên liên repo |
| Branch consumer khác tên branch provider | Mỗi team tự đặt tên theo ticket | Cần explicit selector/nhánh liên kết trong CI |
| Consumer PR xuất Pact, provider luôn lấy main | CI đơn giản | Không biết expectation mới trước merge |
| Provider bật WIP/pending | Sớm biết Pact chưa được hỗ trợ | Cần phân tích pending failure; tránh overload |
| Có ephemeral integration environment | Thử candidate provider+consumer cùng lúc | Chi phí tài nguyên và cần deployment metadata nhất quán |

Không nên sửa tên **participant** để nối hai branch. Dù branch naming khác nhau, `checkout-service` vẫn là checkout và `catalog-api` vẫn là catalog. Các quan hệ được biểu diễn bằng versions, selectors và test results, không bằng cách tạo những ứng dụng giả như `catalog-api-feature-abc`.

### 14.1. Trường hợp branch không có Pact nào được chọn

Nếu matching branch không tìm được consumer Pact và verifier vẫn báo `0 tests executed`, CI không được kết luận đã verify tính năng. Có thể:

- Consumer chưa publish sau khi chạy test.
- Branch metadata sai.
- Provider đang dùng tên branch khác.
- Broker selector quá chặt hoặc fallback chỉ chọn main.
- Pact chứa provider participant name khác.
- Test task bị skip hoặc không tải được broker credentials.

Cần ghi lại **Pact names, versions và interaction counts thực sự đã verify**, không chỉ exit code.

## 15. PR workflow: tách các loại gate để không chặn nhầm

Một PR consumer và một PR provider có thể có nhiều cổng chất lượng:

| Gate | Chạy ở đâu | Điều kiện để đạt | Lý do không thay thế gate khác |
|---|---|---|---|
| **Consumer Pact test** | Consumer feature CI | Client gọi mock, Pact sinh đúng và test PASS | Chưa chứng minh provider support |
| **Consumer publish** | Trusted consumer CI | Pact JSON đúng version/branch đã lưu Broker | Broker chưa có provider result |
| **Provider feature verification** | Provider feature CI | Candidate provider đáp ứng Pact đã chọn | Chỉ chứng minh những Pact được chạy |
| **Provider main regression** | Provider main CI | Không phá các consumer versions quan trọng | Tính năng mới có thể vẫn pending |
| **Publish verification result** | Provider CI | Broker nhận đúng provider version và Pact | Local PASS không tự hiển thị trong matrix |
| **Compatibility/deploy gate** | Release pipeline | `can-i-deploy` cho target environment đạt | Không chứng minh application đã deploy |
| **Deployment recording** | Sau deployment | Broker phản ánh đúng version đang chạy | Không thay thế việc triển khai thực tế |

Một policy PR có thể cho phép **merge consumer feature Pact** khi provider chưa hỗ trợ nếu mã chưa bật tính năng ở production (ví dụ feature flag), nhưng release policy vẫn phải chặn deployment gây incompatible behavior. Điều này đòi hỏi sự rõ ràng: **Pact mô tả hành vi sẽ có ở candidate version nào?** Nếu test dùng feature flag khác với build deploy, hợp đồng có thể không phản ánh runtime.

### 15.1. Không dùng pending để tô xanh kết quả sai

Nếu verifier nhận Pact feature và báo mismatch, hãy ghi nhận đó là FAIL theo kết quả chuyên môn. Pending có thể chỉ quyết định **có chặn job hay không**. Một dashboard hiển thị job CI xanh không phải bằng chứng mọi Pact đã PASS.

Khi code provider hỗ trợ feature xong, chạy verification lại trên **provider version mới** và publish kết quả thật; không xóa interaction hoặc đổi matcher quá lỏng chỉ để bỏ cảnh báo.

## 16. Thực hành CI/CD với Gradle, Maven và Pact Broker CLI

Đoạn dưới dùng lệnh **minh họa**; cấu hình task và đường dẫn phải được điều chỉnh theo dự án. Không chạy lệnh trong quá trình đọc bài.

### 16.1. Consumer Gradle

```bash
./gradlew clean test
pact-broker publish build/pacts --consumer-app-version "$CONSUMER_SHA" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Khi dự án dùng `contractTest` riêng, cần gọi đúng task, xác định `pact.rootDir` cho nó và kiểm tra file Pact mới sinh. Có thể chọn Pact Gradle plugin `pactPublish` thay CLI, nhưng nên có **một cơ chế publish chính** để tránh publish hai directory hoặc version khác nhau.

### 16.2. Consumer Maven

```bash
./mvnw -B clean verify
pact-broker publish target/pacts --consumer-app-version "$CONSUMER_SHA" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Đường dẫn `target/pacts` chỉ đúng nếu Pact consumer test đã ghi tại đó. Kiểm tra test reports và đúng output path trước publish. Nếu CI chạy multi-module Maven, mỗi consumer có thể nằm trong một module riêng và cần version/artifact được quản lý theo module.

### 16.3. Provider Java/Spring

Trình tự khái niệm:

```text
1. Lấy provider SHA/branch từ CI của catalog-api.
2. Cấu hình provider Pact test tải đúng Pact selectors.
3. Dùng @SpringBootTest(RANDOM_PORT) + HttpTestTarget.
4. Chạy @State fixture cô lập và Pact verification.
5. Kiểm tra mọi interaction cần thiết có được chạy.
6. Publish verification result với provider SHA/branch.
7. Đối chiếu result trên Broker.
8. Dùng can-i-deploy tại release boundary.
```

Ví dụ truyền properties trên CI cho Maven provider test:

```bash
./mvnw -B test -Dpact.verifier.publishResults=true -Dpact.provider.version="$PROVIDER_SHA" -Dpact.provider.branch="$PROVIDER_BRANCH"
```

Cần chắc rằng test runner gọi **đúng provider verification class**. Version support, annotation selectors và publication property phải được kiểm tra với dòng Pact JVM đang dùng; không tự suy từ việc lệnh Maven trả exit 0.

## 17. Spring Cloud Contract trên feature branch: khác mô hình Pact Broker

Spring Cloud Contract (SCC) thường có hợp đồng DSL được version hóa cùng mã nguồn và sinh **provider tests**, **stub mappings/JAR**. Trong workflow feature branch, một consumer có thể thử stub artifact build từ provider feature version. Tuy nhiên, mô hình này không tự có **Pact Broker branch selection và ma trận consumer-provider verification**.

| Khía cạnh | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Contract source thường gặp | Consumer test sinh Pact JSON | Contract DSL Groovy/YAML |
| Feature branch artifact | Pact gắn consumer application version + branch | Generated tests/stubs gắn build/artifact version |
| Provider test | Verify Pact được chọn bởi selectors | Generated provider tests từ DSL |
| Feedback cross-team | Broker lấy Pact từ nhánh/phiên bản consumer liên quan | Cần artifact repo/CI mapping để chọn stub/contract |
| Pending/WIP | Cơ chế của Broker/verifier khi được hỗ trợ | Không có cùng semantics mặc định |
| Compatibility trước deploy | `can-i-deploy` kết hợp Pact/verification/deployments | Cần chính sách CI/release riêng hoặc tích hợp bổ sung |
| Cách xử lý version | Participant versions + branch/environment metadata | Maven coordinates/stub artifact versions và Git branch |

Nếu dự án dùng SCC, vẫn cần bài test consumer theo version stub phù hợp, provider test đáng tin, và phối hợp merge/deploy an toàn. Không chuyển một stub JAR thành Pact chỉ bằng đổi tên; không coi SCC tests PASS như verification record trên Pact Broker.

## 18. Các lỗi feature-branch workflow hay gặp

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra/sửa |
|---|---|---|
| Pact trên branch nhưng provider không tìm thấy | Branch metadata/selector sai, participant name khác | Kiểm tra đúng consumer version và selector |
| Provider feature CI chỉ verify Pact main cũ | Matching-branch không khớp, fallback âm thầm | In Pact/interaction list thực được chọn |
| Consumer PR PASS nhưng deploy bị chặn | Provider môi trường đích chưa hỗ trợ Pact mới | Dùng expand–contract hoặc lộ trình rollout |
| Provider main CI fail do tính năng chưa merge | Đang chọn feature Pact làm bắt buộc | Kiểm tra pending/WIP policy và lỗi thật |
| Provider main CI xanh nhưng Pact feature mismatch | Pending failure không chặn build | Không coi job xanh là compatibility PASS |
| Một Pact đã PASS trước đó nay FAIL | Regression của provider | Sửa breaking change; không dùng pending để che |
| Branch name bị dùng làm consumer version | Version bị tái sử dụng qua nhiều commit | Dùng immutable SHA/build ID |
| Branch name nằm trong participant | Tạo participant mới cho mỗi branch | Giữ participant ổn định, dùng branch metadata |
| Verification result gắn sai provider SHA | Pipeline lấy SHA consumer hoặc dùng `latest` | Gắn chính build provider được verify |
| CI báo 0 interactions PASS | Test không được khám phá/selector rỗng | Fail job hoặc báo missing evidence |
| Merge main nhưng không tạo Pact mới | Dùng artifact feature cũ | Re-run consumer tests trên main build |
| Production vẫn chạy consumer cũ | Chỉ verify Pact latest main | Chọn Pact theo deployment records |
| can-i-deploy UNKNOWN | Thiếu verification hoặc môi trường chưa được ghi nhận | Publish đúng result và record deployment |
| Fork PR thiếu Broker token | CI intentionally không cấp secret | Sử dụng trusted publication workflow |
| Feature Pact lưu token/PII | Copy request thật vào fixtures | Dùng dữ liệu giả, xử lý lộ lọt phù hợp |

### 18.1. Chẩn đoán có thứ tự

```text
Feature Pact consumer test đã chạy và PASS?
  |
  +-- Không -> sửa client/Pact DSL/test discovery
  |
  +-- Có -> Pact JSON mới đúng participant/interaction?
                 |
                 +-- Không -> sửa output/fixture/parallel write
                 |
                 +-- Có -> Publish đúng consumer SHA + branch?
                                |
                                +-- Không -> sửa CLI/plugin/CI metadata
                                |
                                +-- Có -> Provider đã chọn đúng Pact feature?
                                               |
                                               +-- Không -> sửa selectors/branch linkage
                                               |
                                               +-- Có -> Provider version đã verify?
                                                              |
                                                              +-- Không -> sửa implementation/state
                                                              |
                                                              +-- Có -> Broker đã nhận result đúng version?
                                                                             |
                                                                             +-- Không -> sửa publication
                                                                             |
                                                                             +-- Có -> can-i-deploy theo environment
```

Không sửa Pact matcher chỉ vì Broker chọn nhầm branch. Không đổi provider API chỉ vì provider verification dùng sai database fixture. Tách lỗi **test**, **selection**, **publication** và **compatibility** sẽ giúp nhóm giải quyết đúng nguyên nhân.

## 19. Bài tập quyết định merge/deploy

### Kịch bản A — một Pact mới làm pending verification FAIL

```text
checkout feature Pact c8f42a1: availability.inStock required
catalog main p70: returns no availability
provider main CI status: green due to pending handling
actual Pact verification: FAIL
```

Câu hỏi: checkout có được deploy lên production đang chạy `p70` không?

**Không nên**, vì chưa có bằng chứng provider đang chạy đáp ứng yêu cầu mới. Cần provider tương thích, consumer fallback hợp lệ hoặc kế hoạch rollout/flag có test phù hợp. Pending chỉ giảm nhiễu ở provider main CI trong quá trình phát triển.

### Kịch bản B — hai feature branches đã PASS, main chưa build lại

```text
checkout feature c8f42a1 -> catalog feature p77ab33: PASS
checkout main after merge: not built yet
catalog main after merge: not built yet
```

Câu hỏi: có thể bỏ main CI và deploy feature artifacts không?

**Không mặc định.** Nếu quy trình deploy đúng các feature artifacts đã được kiểm thử thì vẫn cần release gate/môi trường phù hợp; nếu deploy builds mới từ main thì phải kiểm chứng **đúng main builds mới**. Merge có thể thay mã nguồn, dependency và Pact content.

### Kịch bản C — provider mới tương thích consumer cũ và mới

```text
catalog candidate p80:
  checkout production c70: PASS
  checkout candidate c81: PASS
  shipping production s34: PASS
```

Nếu `can-i-deploy catalog@p80` cho production PASS và các điều kiện khác đạt, nhóm có thể ưu tiên deploy provider trước. Sau khi record deployment `p80`, checkout candidate `c81` có thể chạy `can-i-deploy` dựa trên provider version mới đang hoạt động.

### Kịch bản D — hai repository không trùng tên branch

```text
checkout branch: feature/show-stock
catalog branch: feature/availability-api
provider matchingBranch selector: enabled
actual selected Pact: checkout main Pact
```

Cần cấu hình explicit consumer branch hoặc cơ chế liên kết branch đúng, rồi xác minh Pact feature đã được chọn. **Không** đổi `checkout-service` thành tên participant mang branch để ép selector hoạt động.

### Kịch bản E — feature branch xóa endpoint cũ

```text
catalog feature: removes GET /products/{sku}
checkout feature: uses replacement endpoint
checkout production: still calls GET /products/{sku}
```

Nếu provider mới chỉ verify Pact checkout feature, có thể thấy PASS nhưng sẽ phá consumer production. Provider release phải bảo vệ cả Pact của consumer đang deploy. Cần giữ endpoint cũ trong thời gian chuyển tiếp hoặc version hóa API; không dùng matching branch thay thế hoàn toàn deployed-consumer selection.

## 20. Checklist vận hành feature branch với Pact

- [ ] Mỗi consumer/provider có participant name ổn định qua mọi branch.
- [ ] Git branch và Pact Broker branch được liên kết nhất quán với application version.
- [ ] Mỗi commit/build thay đổi nội dung Pact tạo consumer/provider version bất biến mới.
- [ ] Consumer branch chạy Pact mock test với client thật và sinh đúng Pact JSON.
- [ ] Pact output không chứa file cũ, trùng/thiếu interactions hoặc dữ liệu nhạy cảm.
- [ ] Trusted CI publish Pact với đúng consumer SHA và branch; secrets không lộ trong logs.
- [ ] Provider CI biết rõ selectors phục vụ main/deployed consumers và Pact đang phát triển.
- [ ] Nếu dùng matching branch, hai repository có naming convention chung hoặc fallback rõ.
- [ ] Nếu dùng explicit selector, xác nhận branch consumer đã publish và đúng participant.
- [ ] Nếu dùng WIP, biết những Pact nào được chọn thêm và lý do.
- [ ] Nếu dùng pending, phân biệt **verification FAIL** với **CI build không bị chặn**.
- [ ] Provider có state handler/fixture cô lập tương ứng với Pact feature mới.
- [ ] Provider verification thực hiện với build thật, không chỉ đọc JSON hoặc trả mock.
- [ ] Kiểm tra số Pact/interaction đã chạy; không coi `0 tests` là PASS.
- [ ] Provider results được publish gắn với đúng immutable provider version và branch.
- [ ] Đã kiểm tra kết quả trên Broker, không chỉ nhìn terminal `BUILD SUCCESS`.
- [ ] Các consumer versions đang deploy vẫn được bảo vệ khi provider phát triển tính năng mới.
- [ ] Trước merge/deploy xác định rõ candidate versions, target environment và strategy chuyển đổi.
- [ ] Sau merge, main CI build/test/publish Pact hoặc verification cho **main build mới**.
- [ ] `can-i-deploy` dùng participant/version/environment chính xác với dữ liệu deployments đáng tin.
- [ ] Sau khi triển khai thành công, ghi nhận deployment để Broker không dùng dữ liệu lỗi thời.
- [ ] Nếu dùng Spring Cloud Contract, workflow stub/version được quản lý riêng, không giả định có Pact branch semantics.

## Kết luận

**Luồng phát triển trên feature branch** với Pact không chỉ là đưa tên Git branch vào lệnh publish. Đó là cách để hai nhóm Java/Spring trao đổi kỳ vọng API mới **trước khi merge**, lưu Pact và verification theo **application version bất biến**, lựa chọn hợp đồng phù hợp với cả nhánh đang phát triển lẫn các consumer còn hoạt động, và kiểm tra **khả năng triển khai theo môi trường**.

Matching-branch selectors giúp liên kết luồng phát triển khi hai repo có quy ước tên nhất quán; WIP và pending giúp nhận phản hồi sớm mà không biến mọi Pact đang thử nghiệm thành regression của provider main. Nhưng **Pact verifier FAIL vẫn là FAIL về tương thích**, dù pending không chặn CI. Chỉ khi provider/consumer builds cuối cùng được kiểm thử, results được publish đúng version, `can-i-deploy` có đủ bằng chứng và deployment được ghi nhận, feature mới mới có thể phát hành có kiểm soát thay vì dựa vào màu xanh của một job đơn lẻ.

