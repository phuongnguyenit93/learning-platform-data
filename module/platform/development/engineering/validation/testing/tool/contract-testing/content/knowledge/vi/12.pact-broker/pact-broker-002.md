# Phân biệt Pact Broker nguồn mở với nền tảng PactFlow

## 1. Câu trả lời ngắn: giống nhau ở workflow hợp đồng, khác nhau ở cách cung cấp và mở rộng dịch vụ

Khi học kiểm thử hợp đồng (*contract testing*) với Java/Spring, hai cái tên **Pact Broker** và **PactFlow** thường xuất hiện cùng nhau. Chúng có mối liên hệ chặt chẽ, nhưng **không phải là hai tên gọi thay thế hoàn toàn cho cùng một sản phẩm**:

- **Pact Broker nguồn mở** là ứng dụng máy chủ trong hệ sinh thái Pact, lưu và phân phối pact, phiên bản của các *pacticipant*, kết quả provider verification và thông tin giúp quyết định khả năng triển khai. Nhóm có thể **tự vận hành** máy chủ Broker và cơ sở dữ liệu của nó.
- **PactFlow** là **nền tảng thương mại** phục vụ quản lý và phối hợp contract testing, cung cấp các workflow dùng nền tảng tương thích với hệ sinh thái Pact Broker và có thể bổ sung năng lực riêng, nổi bật là **bi-directional contract testing**. Việc sử dụng, hỗ trợ, bảo mật, giới hạn và triển khai phụ thuộc sản phẩm/gói dịch vụ cùng điều khoản hiện hành.

Điểm dễ nhầm nhất là nghĩ “muốn dùng Pact Broker để hỏi `can-i-deploy` thì phải mua PactFlow”. **Không đúng về mặt nguyên lý**: workflow Pact Broker nguồn mở đã có cơ chế lưu hợp đồng, ghi nhận verification và đánh giá tương thích giữa các phiên bản. Ngược lại, chọn PactFlow không có nghĩa nền tảng tự viết consumer test, tự tạo dữ liệu provider state hay tự chạy toàn bộ provider verification thay nhóm phát triển.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, người học thực hành Pact JVM, Pact Broker và Spring Cloud Contract từ consumer test, provider verification đến CI/CD. Bài này thuộc chương **Pact Broker**, với mục tiêu giúp chọn và dùng đúng nền tảng **mà không nhầm đặc điểm sản phẩm với bằng chứng kiểm thử**.

> **Phạm vi thông tin:** các khác biệt về mô hình sản phẩm và nguyên tắc kỹ thuật ở đây là kiến thức nền. Tính năng cụ thể, gói thương mại, giới hạn người dùng, cách triển khai, chứng nhận bảo mật và giá có thể thay đổi; cần xác nhận trực tiếp tài liệu và hợp đồng cung cấp dịch vụ trước khi ra quyết định thực tế. Bài không đưa ra bảng giá hay cam kết SLA chưa được xác minh.

## 2. Trước khi so sánh, thống nhất thuật ngữ

| Thuật ngữ | Nghĩa thực tế | Ví dụ trong Java/Spring |
|---|---|---|
| **Consumer** | Ứng dụng cần một giao diện từ ứng dụng khác | `order-service` cần tồn kho |
| **Provider** | Ứng dụng cung cấp giao diện đó | `inventory-service` |
| **Pact** | Tài liệu mô tả các interaction và matching rules do consumer test tạo | GET tồn kho trả JSON |
| **Pacticipant** | Tên thành phần tham gia quan hệ hợp đồng, thường là tên service | `order-service`, `inventory-service` |
| **Consumer version** | Định danh một bản dựng consumer, nên bất biến | Commit SHA của `order-service` |
| **Provider version** | Định danh bản dựng provider đã được xác minh | Commit SHA của `inventory-service` |
| **Provider verification** | Chạy interaction lên provider thật và so response với pact | Pact JVM + JUnit 5 |
| **Pact Broker** | Lưu pact, phiên bản, verification và trạng thái triển khai; cung cấp truy vấn tương thích | Máy chủ Broker |
| **PactFlow** | Nền tảng thương mại quản lý contract-testing workflow | Dịch vụ do nhà cung cấp cung cấp |
| **Compatibility matrix** | Quan hệ phiên bản consumer/provider đã có bằng chứng xác minh | C1 với P1: pass; C2 với P1: fail |
| **`can-i-deploy`** | Câu hỏi về tính tương thích trước triển khai dựa trên dữ liệu đã ghi nhận | Kiểm tra consumer v2 với môi trường đích |
| **Bi-directional contract testing** | Workflow so sánh kỳ vọng consumer với hợp đồng provider và bằng chứng provider đáp ứng hợp đồng đó | Consumer Pact kết hợp provider OpenAPI contract |

**Pact JVM** là tập thư viện phục vụ viết/chạy Pact tests trên JVM. **Pact Broker** và **PactFlow** là nơi lưu, chia sẻ, truy vấn hoặc quản lý bằng chứng hợp đồng theo workflow. Không nhầm thư viện kiểm thử với nền tảng quản lý kết quả.

## 3. Một bài toán dùng chung: hai service phát hành độc lập

`order-service` gửi:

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

Consumer test tạo pact mô tả request và response mà `order-service` sử dụng. Provider test phải bảo đảm `inventory-service` thực tế đáp ứng hợp đồng đó.

Khi hai dự án có CI riêng, trao pact bằng cách sao chép file giữa repository tạo ra khó khăn:

1. Bản hợp đồng nào tương ứng với **consumer version** sắp triển khai?
2. **Provider version** nào đã chạy verification cho pact đó?
3. Provider thay đổi schema liệu có phá consumer **đang chạy production** không?
4. Nếu nhiều consumer cùng dùng một provider, cần xác minh hợp đồng của những ai?
5. Ai/điều gì quyết định pipeline được tiếp tục deploy sau khi có kết quả test?

Cả Pact Broker nguồn mở lẫn PactFlow đều hướng tới việc tổ chức các bằng chứng này. Sự khác biệt không nằm ở việc có phải viết `@Pact` hay `@TestTemplate` từ đầu theo một cú pháp hoàn toàn khác; sự khác biệt lớn nằm ở **hạ tầng vận hành, năng lực nền tảng và cách phối hợp nhiều loại hợp đồng**.

## 4. Pact Broker nguồn mở là gì?

Pact Broker là ứng dụng máy chủ trong hệ sinh thái Pact. Nó có thể được triển khai trong hạ tầng do nhóm quản lý và được các bước build/test truy cập qua API hoặc công cụ tương thích.

### Những năng lực nền tảng cần hiểu

- **Lưu pact theo consumer, provider và consumer version.** Không phải thư mục chứa JSON không có metadata.
- **Lưu kết quả provider verification** tương ứng với một provider version và pact đã được xác minh.
- **Cho phép chọn các pact có liên quan** khi provider CI chạy, thường dựa trên branch, phiên bản hoặc tình trạng triển khai theo cách cấu hình.
- **Duy trì dữ liệu tương thích giữa các phiên bản** để hỏi liệu một bản dựng có thể triển khai tới môi trường đích.
- **Hỗ trợ ghi nhận trạng thái triển khai/phát hành** theo các workflow và API/CLI tương ứng.
- **Cung cấp giao diện/API và khả năng tích hợp sự kiện/webhook** để các pipeline phối hợp với nhau theo phiên bản Broker đang dùng.

Điều cốt lõi: **Broker giữ bằng chứng, không tự tạo bằng chứng**. Consumer CI vẫn phải chạy test để sinh pact; provider CI vẫn phải chạy ứng dụng thật, chuẩn bị provider states và xác minh interaction; pipeline vẫn phải publish đúng phiên bản.

### Khi tự vận hành Pact Broker cần gì?

Một triển khai minh họa:

~~~mermaid
flowchart LR
    CT["Consumer CI: Pact JVM test"] -->|"Publish pact + consumer version"| B["Pact Broker nguồn mở"]
    PV["Provider CI: Pact JVM verification"] -->|"Fetch pacts"| B
    PV -->|"Publish verification + provider version"| B
    B --> DB["Database của Broker"]
    CD["Release pipeline"] -->|"can-i-deploy / record deployment"| B
    OPS["Nhóm vận hành"] -->|"Backup, upgrade, monitoring, TLS/access"| B
~~~

Vận hành thực tế thường phải có:

- Máy chủ/container cho Broker và cơ sở dữ liệu phù hợp.
- URL có thể truy cập từ các runner consumer/provider và release pipeline.
- Phân quyền, xác thực, TLS và kiểm soát network phù hợp môi trường.
- Quản lý backup, restore, migration schema, nâng cấp và giám sát.
- Quy tắc sử dụng tên pacticipant, branch, version và environment thống nhất giữa các nhóm.

**Nguồn mở không đồng nghĩa không có khả năng xác thực hoặc bắt buộc phải mở công khai.** Những cách cấu hình bảo mật cụ thể tùy bản triển khai và hệ thống mạng. Điểm khác biệt là nhóm tự chịu trách nhiệm cấu hình và vận hành thay vì mặc định giao trách nhiệm đó cho một dịch vụ được quản lý.

### Một nhầm lẫn về “miễn phí”

Phần mềm Broker nguồn mở có thể không có phí giấy phép tương đương sản phẩm thương mại, nhưng hệ thống chạy thực vẫn phát sinh **chi phí máy chủ, database, sao lưu, bảo mật, thời gian vận hành và xử lý sự cố**. Khi so sánh lựa chọn, cần tính **tổng chi phí sở hữu (TCO)**, không chỉ phí phần mềm.

## 5. PactFlow là gì và khác ở đâu?

PactFlow là nền tảng thương mại gắn với hệ sinh thái Pact, giúp nhóm quản lý những workflow contract testing trong môi trường có nhiều thành viên và dịch vụ. Trong các workflow dựa trên Pact, nó có thể đóng vai trò điểm tập trung để lưu hợp đồng, kết quả xác minh và thông tin tương thích, tương tự mục đích sử dụng của Broker.

Điểm mở rộng quan trọng về mặt khái niệm là **bi-directional contract testing**, một cách phối hợp trong đó:

1. Consumer công bố kỳ vọng giao diện, ví dụ Pact được sinh từ consumer test.
2. Provider công bố hợp đồng giao diện của chính mình, ví dụ bản đặc tả OpenAPI phù hợp với workflow đó.
3. Provider cung cấp **bằng chứng riêng** rằng triển khai của mình thỏa provider contract.
4. Nền tảng đối chiếu các kỳ vọng consumer với provider contract và bằng chứng đã công bố để đánh giá tương thích theo quy tắc workflow.

Điều này khác với consumer-driven provider verification truyền thống, nơi **provider chạy từng Pact interaction** trên provider thật. Trong workflow hai chiều, provider có thể dùng những công cụ kiểm thử khác để chứng minh sự tuân thủ provider contract, thay vì buộc mọi provider phải sử dụng Pact verifier. Nhưng **không có nghĩa chỉ cần tải OpenAPI lên là provider đã được kiểm thử đầy đủ**.

### PactFlow không phải “Pact Broker nguồn mở được đổi tên”

Không nên chỉ thay logo rồi xem hai hệ thống bằng nhau trong mọi khía cạnh. Cần phân biệt:

- **Tính năng cốt lõi Pact Broker:** quản lý pact/version/verification/compatibility cho Pact workflow.
- **Năng lực nền tảng thương mại:** các khả năng vận hành, quản trị/tích hợp, hỗ trợ và workflow mở rộng mà sản phẩm/gói đang dùng cung cấp.
- **Bi-directional workflow:** logic và artifact bổ sung cho hợp đồng phía provider, không chỉ là lưu thêm một pact JSON.

Không mặc định tất cả tính năng thương mại đều có sẵn ở mọi gói, mọi khu vực hoặc mọi hình thức triển khai. Phải đối chiếu tài liệu phiên bản và điều khoản sản phẩm thực tế.

## 6. Bảng so sánh thực tiễn

| Tiêu chí | Pact Broker nguồn mở | PactFlow |
|---|---|---|
| **Bản chất** | Ứng dụng Broker nguồn mở có thể tự triển khai | Nền tảng thương mại cho quản lý contract testing |
| **Vận hành cơ sở hạ tầng** | Nhóm tự chuẩn bị và bảo trì Broker/database | Có phương án dịch vụ được nhà cung cấp quản lý; hình thức cụ thể cần xác nhận |
| **Lưu Pact và phiên bản** | Là chức năng cốt lõi | Hỗ trợ workflow Pact theo khả năng sản phẩm |
| **Nhận kết quả provider verification** | Có trong Pact workflow | Có trong Pact workflow |
| **Truy vấn `can-i-deploy`** | Có trong workflow Broker nguồn mở | Có trong workflow tương ứng của nền tảng |
| **Ghi nhận deployment/release** | Có API/CLI và quy trình cần cấu hình đúng | Có khả năng quản lý theo workflow/gói tương ứng |
| **Webhooks/tích hợp CI** | Có cơ chế tích hợp, nhóm tự cấu hình/vận hành | Có tích hợp của nền tảng; phạm vi tùy gói/phiên bản |
| **Bi-directional contract testing** | Không phải workflow cốt lõi tiêu chuẩn của OSS Pact Broker | Là điểm mở rộng nổi bật của nền tảng |
| **Hợp đồng phía provider như OpenAPI** | Không mặc định biến thành một luồng hai chiều tích hợp | Có thể dùng trong workflow bi-directional khi định dạng/công cụ được hỗ trợ |
| **Quản lý nâng cấp, backup, sự cố hạ tầng** | Trách nhiệm nhóm tự vận hành | Phần dịch vụ được quản lý do nhà cung cấp đảm nhiệm theo điều khoản |
| **An ninh và tuân thủ** | Nhóm cấu hình và chịu trách nhiệm hệ thống | Cần đánh giá tính năng, phân quyền, nơi lưu dữ liệu và cam kết theo hợp đồng |
| **Hỗ trợ** | Cộng đồng/nguồn lực vận hành của nhóm, hoặc bên thứ ba nếu có | Kênh hỗ trợ thương mại theo dịch vụ/gói |
| **Chi phí** | Hạ tầng và công vận hành; không nên xem là bằng 0 | Chi phí hợp đồng/dịch vụ và công tích hợp; không suy đoán giá |
| **Phù hợp khi** | Muốn kiểm soát môi trường, tự vận hành, chủ yếu dùng Pact CDC | Ưu tiên dịch vụ quản lý, workflow đa nhóm và/hoặc hợp đồng hai chiều |

**Chú thích:** bảng mô tả sự khác biệt về hướng thiết kế, không phải danh mục tính năng cam kết tại một thời điểm. “Có” về mặt workflow không bảo đảm một dự án mới đã cấu hình đúng quyền, version, branch, selector hoặc công cụ CLI.

### Điều gì **không** phải lợi thế độc quyền của PactFlow?

Các khả năng **lưu Pact**, **publish provider verification**, **theo dõi phiên bản** và **hỏi khả năng deploy** không tự nhiên chỉ xuất hiện khi dùng sản phẩm thương mại. Chúng là cốt lõi của cách sử dụng Pact Broker. Nếu một bài hướng dẫn mô tả PactFlow là điều kiện tiên quyết để dùng `can-i-deploy` thì cần kiểm tra lại kết luận đó.

### Điều gì **không** tự xuất hiện khi dựng Broker nguồn mở?

Khi tự triển khai Broker, nhóm không tự nhiên có một dịch vụ managed, hỗ trợ thương mại, chính sách tổ chức hoặc workflow hai chiều chỉ vì database đã lưu được pact. Muốn có những năng lực bổ sung, cần thiết kế/tích hợp thêm hoặc sử dụng sản phẩm cung cấp chúng.

## 7. Workflow consumer-driven contract testing: cả hai lựa chọn đều liên quan

Xét một quy trình Pact JVM điển hình:

~~~mermaid
flowchart TD
    A["order-service: JUnit consumer Pact test"] --> B["Pact Mock Server kiểm tra request"]
    B --> C["Sinh Pact JSON + matcher"]
    C --> D["Publish Pact với consumer version/branch"]
    D --> E["Pact Broker hoặc workflow PactFlow"]
    E --> F["inventory-service CI: chọn các pact liên quan"]
    F --> G["Spring Boot provider + @State fixtures"]
    G --> H["PactVerificationContext.verifyInteraction()"]
    H --> I{"Response thật đáp ứng Pact?"}
    I -->|Có| J["Publish verification + provider version"]
    I -->|Không| K["Báo mismatch/CI fail"]
    J --> E
    E --> L["Release CI: can-i-deploy dựa trên dữ liệu liên quan"]
~~~

Một điều dễ quên: **“đã publish pact” khác “provider đã xác minh pact”**. Sau khi consumer publish phiên bản mới, bảng tương thích có thể **chưa có bằng chứng** cho provider version hiện tại. Đây không phải lỗi của Broker hoặc PactFlow; hệ thống chỉ phản ánh việc workflow provider verification chưa chạy hoặc chưa publish kết quả.

## 8. Ví dụ Pact JVM consumer: artifact được gửi lên nền tảng nào?

Giả sử consumer `order-service` định nghĩa interaction:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("order looks up available inventory")
        .method("GET")
        .path("/v1/inventory/SKU-42")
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

Đoạn mã là **khung DSL minh họa**. Consumer test thực tế còn phải cấu hình Pact JUnit 5 extension, gọi HTTP client thật vào Pact Mock Server và assert dữ liệu đã đọc. Mục tiêu ở đây là hiểu pact được sinh từ **bằng chứng client sử dụng giao diện**, không phải viết tay một file JSON cho có.

Sau khi consumer test thành công, pact artifact có thể được publish bằng cách tích hợp Pact JVM build tool hoặc Pact Broker CLI. Trong workflow thông thường, thay từ OSS Broker sang PactFlow **không yêu cầu viết lại business logic consumer test**, dù cấu hình endpoint, authentication, selectors và khả năng nền tảng phải được xác nhận.

### Ví dụ lệnh publish về mặt quy trình

Với một dự án có Pact Broker CLI phù hợp và thư mục pact đã được tạo, ví dụ lệnh tham khảo:

~~~bash
# Biến môi trường phải do CI cung cấp; không hard-code credential.
PACT_BROKER_BASE_URL="http://localhost:9292"
GIT_SHA="c0ffee123"

pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch main \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây là **ví dụ dành cho shell Bash** và một Broker cục bộ không yêu cầu credential; không phải lệnh đã chạy. Đường dẫn `./target/pacts` chỉ là ví dụ, phụ thuộc Maven/Gradle và cấu hình xuất pact. CLI, flags, khả năng branch và cơ chế xác thực cần khớp phiên bản đang cài.

Với nền tảng yêu cầu token, nên cấp qua secret manager/CI environment theo cách CLI hỗ trợ, không chép token thật vào source hoặc log. Với PactFlow, endpoint và quyền cấp token phải thuộc tenant/workspace được phép sử dụng.

**Nguyên tắc:** ID version nên là bản dựng bất biến (chẳng hạn commit SHA), không phải chuỗi chung `"latest"`; khi code thay đổi mà version không đổi, kết quả tương thích có thể bị gắn sai artifact.

## 9. Ví dụ provider Spring: ai chạy `verifyInteraction()`?

Đối với workflow consumer-driven, provider `inventory-service` vẫn thực hiện test:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableInventory() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là **khung test minh họa**, chưa thể build nếu thiếu imports, dependencies, cấu hình nguồn Broker/token/selectors và lớp `InventoryFixture` do dự án cài đặt. `@PactBroker` là cách thể hiện nguồn Pact Broker với Pact JVM JUnit 5 ở các phiên bản hỗ trợ; cấu hình chi tiết tùy bản thư viện.

Khi chạy:

1. JUnit/Pact lấy những interaction được chọn từ nguồn hợp đồng.
2. Provider-state handler dựng dữ liệu test thích hợp.
3. `HttpTestTarget` trỏ tới **đúng Spring Boot provider version** đang được test.
4. `context.verifyInteraction()` thực hiện tương tác và đối chiếu response theo pact.
5. Kết quả được báo về CI và có thể publish lên Broker/nền tảng quản lý.

**Không phải PactFlow “đứng trong đám mây” gọi trực tiếp mọi provider đang chạy ở laptop hoặc mạng private.** Trong quy trình điển hình, công việc test diễn ra trên CI runner hoặc môi trường provider do nhóm kiểm soát; nền tảng quản lý hợp đồng/bằng chứng thông qua API. Việc kết nối đến mạng private, đặc biệt với dịch vụ thương mại, phải được thiết kế rõ theo network policy.

## 10. Compatibility matrix và `can-i-deploy`: cùng một nguyên tắc

Giả sử hai consumer version và hai provider version:

| Consumer version | Provider P1 | Provider P2 |
|---|---|---|
| C1 | Verification PASS | Verification PASS |
| C2 | Verification FAIL | Verification PASS |

Bảng chỉ là **tình huống minh họa**, không phải dữ liệu từ hệ thống thật. Nó cho thấy:

- Triển khai C2 khi môi trường đích vẫn dùng P1 là rủi ro vì tương tác tương ứng đã được xác minh **FAIL**.
- Triển khai C2 khi môi trường đích dùng P2 có thể được chấp nhận **nếu** các điều kiện tương thích liên quan khác cũng đầy đủ.
- Nếu một ô **chưa từng được xác minh**, không được suy rằng nó PASS chỉ vì hai ô khác đã PASS.
- Câu hỏi triển khai phải xét tập consumer/provider versions **liên quan tới môi trường đích**, không chỉ một cặp ngẫu nhiên trong bảng.

`can-i-deploy` hỏi liệu một pacticipant/version có bằng chứng tương thích cần thiết để triển khai tới môi trường cụ thể theo dữ liệu mà Broker quản lý. Nó **không chạy test** và **không chủ động tạo verification mới** khi thiếu kết quả.

Ví dụ về mặt cú pháp CLI, giả sử công cụ và quyền đã được cấu hình:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Sau khi một deploy **đã thực sự thành công**, quy trình có thể ghi nhận:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$GIT_SHA" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Không được đánh đồng:

- `can-i-deploy`: **kiểm tra trước deploy** dựa trên bằng chứng có sẵn;
- `record-deployment`: **ghi nhận thực tế sau deploy thành công**;
- provider verification: **tạo bằng chứng** bằng cách chạy test lên provider thật.

Hành vi cụ thể của CLI, khả năng dùng environments và điều kiện khi thiếu dữ liệu phụ thuộc phiên bản; ví dụ chỉ để đọc luồng, không phải yêu cầu chạy lệnh trên môi trường thật.

### Branch, tag, environment: vì sao liên quan?

Mỗi nhóm có thể build trên branch riêng. Trước đây nhiều workflow gắn tag để biểu diễn các nhánh hoặc môi trường; trong các workflow hiện đại, **branch selectors** và **deployment/environment records** thường diễn đạt quan hệ đó rõ hơn. Đừng tùy tiện đồng nhất một tag tên `prod` với việc version thực sự đang được triển khai; cần hiểu cách Broker và pipeline ghi nhận trạng thái.

Nếu CI publish pact với cùng một version cho nhiều thay đổi khác nhau, hoặc không record deployment khi release thành công, `can-i-deploy` khó có thể đưa ra quyết định tin cậy bất kể máy chủ là Broker nguồn mở hay PactFlow.

## 11. Bi-directional contract testing: điểm phân biệt quan trọng của PactFlow

Consumer-driven workflow truyền thống:

~~~text
Consumer Pact  -->  Provider chạy verification trên từng interaction
                    -->  Kết quả Pact verification
                    -->  Tương thích
~~~

Một workflow **bi-directional** có thể được mô tả:

~~~mermaid
flowchart TD
    C["Consumer Pact: những gì consumer cần"] --> X["PactFlow: đối chiếu tương thích"]
    S["Provider contract: ví dụ OpenAPI"] --> X
    T["Provider CI: test implementation theo provider contract"] --> E["Bằng chứng provider thực thi contract"]
    E --> X
    X --> R{"Kỳ vọng consumer tương thích với provider contract và bằng chứng?"}
    R -->|Có| P["Kết quả tương thích theo workflow"]
    R -->|Không / thiếu dữ liệu| F["Cần điều chỉnh hoặc cung cấp bằng chứng"]
~~~

Ở cách này, không phải mỗi provider đều bắt buộc chạy Pact verifier cho từng consumer pact. Nó hữu ích khi một provider đã có cách thiết kế và kiểm thử API độc lập, nhưng vẫn cần kiểm tra các consumers có thể sử dụng phiên bản provider đó.

### Ví dụ bên provider dùng OpenAPI

Provider `inventory-service` quản lý một đặc tả:

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
paths:
  /v1/inventory/{sku}:
    get:
      parameters:
        - in: path
          name: sku
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Inventory available
          content:
            application/json:
              schema:
                type: object
                required: [sku, available, quantity]
                properties:
                  sku:
                    type: string
                  available:
                    type: boolean
                  quantity:
                    type: integer
~~~

Đoạn YAML **minh họa** một phần OpenAPI, không phải mô tả đầy đủ tất cả response và authorization. Consumer Pact yêu cầu `GET /v1/inventory/SKU-42` với các trường `sku`, `available` và `quantity`; nền tảng hai chiều có thể đối chiếu phần kỳ vọng với định nghĩa provider.

Nhưng lưu ý:

- OpenAPI chỉ mô tả **điều provider tuyên bố**; muốn tin vào triển khai thật còn cần **bằng chứng provider đã được kiểm tra** theo hợp đồng đó.
- Việc schema cho biết `quantity` là integer không tự kiểm tra bất biến `available=true` khi `quantity>0`.
- Nếu đặc tả thiếu `404` hoặc error code mà consumer dùng, cần bổ sung hợp đồng/kiểm tra thích hợp; không mặc định một response `200` đã bảo vệ các nhánh lỗi.
- Khả năng so khớp, định dạng đặc tả, hình thức nộp test evidence và các giới hạn của bi-directional workflow phải được xác nhận theo phiên bản PactFlow đang sử dụng.

### Hai chiều **không phải** “hai lần chạy Pact verification”

Tên gọi dễ gây nhầm. **Bi-directional** ở đây mô tả cách kết hợp hợp đồng/kỳ vọng **từ phía consumer** với một hợp đồng được công bố và kiểm thử **từ phía provider**. Nó không đơn giản là chạy request qua lại hai lần, không đòi consumer phải mở public endpoint, và cũng không có nghĩa hệ thống tự kiểm chứng mọi quy tắc nghiệp vụ.

## 12. PactFlow có phù hợp mọi dự án Spring Cloud Contract không?

**Không nên mặc định.** Spring Cloud Contract (SCC) là bộ công cụ riêng cho contract DSL, sinh provider tests và consumer stubs. Nó có thể được dùng trong một chiến lược contract testing mà không chạy Pact JVM.

Với dự án đang dùng SCC:

1. Xác định nguồn hợp đồng có thẩm quyền: SCC DSL, OpenAPI, Pact hay một quy ước khác.
2. Xem SCC sinh **provider tests/stubs** nào và kết quả đó bảo vệ điều gì.
3. Kiểm tra xem nền tảng được chọn có chấp nhận **định dạng provider contract**, **dữ liệu verification** và công cụ publish tương ứng hay cần chuyển đổi/bộ tích hợp.
4. Kiểm tra tương thích phiên bản và cách xác thực của công cụ publish trước khi thiết kế CI.
5. Tránh vận hành hai nguồn hợp đồng mâu thuẫn cho cùng một endpoint mà không có quy tắc đồng bộ.

PactFlow hỗ trợ bi-directional workflow **không đồng nghĩa có thể nạp mọi file SCC DSL trực tiếp, tự chuyển chúng thành OpenAPI hoặc tự chạy test SCC**. Đây là ranh giới phải xác minh qua khả năng sản phẩm và bản tích hợp cụ thể.

Tương tự, Pact Broker nguồn mở không làm mất giá trị của SCC: nhóm có thể dùng SCC cho một ranh giới và Pact cho ranh giới khác. Tuy nhiên, kết quả SCC đơn lẻ không tự động được hiểu là một Pact verification record trong Broker nếu không có luồng tích hợp phù hợp.

## 13. Mô hình triển khai và quyền sở hữu hạ tầng

### Phương án A: tự vận hành Broker

Nhóm triển khai các thành phần cơ bản:

~~~text
Consumer/Provider CI
        |
        | HTTPS / auth theo cấu hình tổ chức
        v
Self-hosted Pact Broker
        |
        v
Database của Broker
        |
        +-- Backup / restore
        +-- Retention / upgrades
        +-- Monitoring / alerting
~~~

Ưu điểm:

- Chủ động lựa chọn nơi đặt dữ liệu, mạng, phương án sao lưu và thời điểm nâng cấp.
- Có thể phù hợp hạ tầng nội bộ đã có cơ chế vận hành container/database.
- Phù hợp khi nhóm chủ yếu dùng workflow Pact consumer-driven và cần kiểm soát hệ thống.

Đánh đổi:

- Phải chịu trách nhiệm availability, backup, migration, TLS, truy cập API và xử lý sự cố.
- Muốn hoạt động ổn định cho nhiều team cần chính sách vận hành và giám sát lâu dài.
- Các tích hợp doanh nghiệp đặc thù cần tự thiết kế hoặc dùng phần mềm bổ trợ.

### Phương án B: dùng nền tảng PactFlow

Với hình thức dịch vụ được quản lý, các nhóm dùng endpoint nền tảng để publish và truy vấn, thay vì tự quản lý máy chủ Broker và database cốt lõi. Mức độ nhà cung cấp chịu trách nhiệm về hạ tầng, support, bảo mật, dữ liệu, backup hoặc phương án triển khai **phải được xác định theo dịch vụ và hợp đồng thực tế**.

Ưu điểm có thể có:

- Giảm phần công việc vận hành máy chủ Broker tự quản lý.
- Tiếp cận các workflow và công cụ quản trị/tích hợp thương mại phù hợp với nhu cầu.
- Sử dụng khả năng bi-directional khi một số provider theo OpenAPI hoặc không muốn chạy Pact verifier trong pipeline.

Đánh đổi:

- Có phí/điều khoản dịch vụ và yêu cầu quản lý quyền truy cập, vòng đời tài khoản.
- Cần đánh giá nơi lưu dữ liệu hợp đồng, dữ liệu nhạy cảm, mạng và chính sách tuân thủ.
- Các tính năng/API có thể phụ thuộc gói, phiên bản và quyền được cấp.

**Không có lựa chọn mặc định tốt nhất cho mọi tổ chức.** Quyết định phụ thuộc cả workflow test lẫn khả năng vận hành và chính sách dữ liệu.

## 14. Bảo mật, phân quyền và nội dung pact file

Pact file thường chứa HTTP paths, headers, body examples, tên service và metadata branch/version. Dù là “chỉ dữ liệu kiểm thử”, nó vẫn có thể hé lộ cách tổ chức API.

Các nguy cơ thường gặp:

- Dùng bearer token/JWT thật làm example trong Pact.
- Đưa email, số điện thoại, mã khách hàng thật vào JSON body.
- Publish secret của staging/prod dưới dạng request header.
- Cấp một token CI có quyền ghi/xóa hoặc đọc dữ liệu của mọi team mà không cần thiết.
- Lưu artifact vô thời hạn mà không có chính sách data lifecycle phù hợp.

Một quy ước nên áp dụng cho cả Broker OSS và PactFlow:

1. **Dùng dữ liệu tổng hợp**: `SKU-42`, `customer-test-01`, token vô hại không có quyền thật.
2. **Phân tách quyền**: pipeline consumer publish pact; pipeline provider đọc pact/publish verification; release pipeline hỏi tương thích/ghi nhận deployment theo quyền cần thiết.
3. **Cấp credential qua secret store của CI**; không commit trực tiếp vào repository hay command log.
4. **Giới hạn mạng và TLS** theo nơi dữ liệu đi qua.
5. **Xem xét retention và khả năng xóa/sao lưu** cả pact, verification và audit metadata.

Khác biệt giữa hai lựa chọn nằm ở **ai triển khai, ai vận hành và dịch vụ cung cấp công cụ gì**. Không nên nói “PactFlow an toàn hơn tuyệt đối” hoặc “Broker OSS không hỗ trợ security” nếu chưa so sánh cấu hình và phạm vi trách nhiệm thực.

### Checklist riêng khi đánh giá nền tảng quản lý

Với PactFlow, cần hỏi nhà cung cấp/gói thực tế về SSO, quyền, audit trail, data region, retention, network access, incident response và các cam kết liên quan. **Không mặc định** một chứng nhận, khu vực lưu trữ hay SLA cụ thể nếu chưa được xác minh.

Với Broker tự vận hành, đội ngũ phải tự kiểm tra IAM, TLS termination, secrets, database permissions, backup encryption, logging và recovery. Việc tự đặt Broker trong mạng nội bộ không tự bảo đảm mọi máy CI đã được phân quyền đúng.

## 15. CI/CD: phần nào phải chạy ở pipeline của đội phát triển?

Một ranh giới quan trọng là **nền tảng quản lý hợp đồng không thay thế build/test pipeline**.

| Hoạt động | Chỗ thường thực hiện | Broker/PactFlow giữ vai trò nào? |
|---|---|---|
| Chạy consumer Pact JUnit test | Consumer CI | Nhận pact sau khi test sinh thành công |
| Chạy Spring provider verification | Provider CI | Phân phối pact được chọn, nhận kết quả |
| Chuẩn bị dữ liệu provider states | Test runtime/database của provider | Không thực hiện thay ứng dụng |
| Sinh SCC stub | Build/test của dự án SCC | Không mặc định tự sinh stub |
| Chạy test implementation theo OpenAPI | Provider CI theo workflow phù hợp | Nhận hợp đồng/bằng chứng nếu nền tảng hỗ trợ |
| `can-i-deploy` | Release pipeline | Trả lời theo quan hệ version/verification/deployment đã ghi |
| `record-deployment` | Sau deployment thành công | Cập nhật trạng thái version triển khai |
| Khôi phục database Broker | Đội vận hành với self-hosted Broker | Với dịch vụ managed: phụ thuộc trách nhiệm nhà cung cấp |

Tùy khả năng nền tảng có thêm workflow tự động hóa hoặc tích hợp, nhưng cần xác nhận rõ **hành động nào thực sự chạy test code** và **hành động nào chỉ thao tác metadata**. Cả hai loại đều cần cho quyết định phát hành đáng tin.

### Không dùng `latest` làm định danh bản dựng

Ví dụ sai:

~~~text
Consumer version = latest
Provider version = latest
~~~

Nếu hai commit khác nhau đều publish dưới cùng nhãn “latest”, matrix có thể không phân biệt được bằng chứng của hai bản dựng. Nên dùng commit SHA/build ID bất biến và branch là metadata riêng.

### Không chạy `record-deployment` trước khi deployment thành công

Nếu pipeline ghi “P2 deployed production” trước khi rollout thực sự kết thúc, `can-i-deploy` ở pipeline sau có thể đánh giá trên môi trường **không phản ánh trạng thái thật**. Ghi nhận deployment nên được thực hiện ở bước thành công sau rollout, với handling phù hợp nếu rollout rollback hoặc đa phiên bản đang chạy đồng thời.

## 16. Chọn dịch vụ theo nhu cầu thay vì tên sản phẩm

Một bảng tình huống:

| Nhu cầu của nhóm | Lựa chọn thường đáng thử trước | Vì sao? |
|---|---|---|
| Một consumer và một provider Java/Spring mới học Pact | Pact file local, rồi Broker OSS khi cần chia sẻ | Chưa cần mua/quản lý nền tảng để học matcher và verification |
| Nhiều consumer Pact, đội có hạ tầng nội bộ tốt | Broker nguồn mở tự vận hành | Workflow Pact cốt lõi đủ hữu dụng; nhóm kiểm soát hạ tầng |
| Không có đội vận hành Broker/database riêng, muốn dịch vụ được quản lý | Đánh giá PactFlow | Chuyển một phần gánh nặng vận hành theo hợp đồng dịch vụ |
| Provider đã công bố và kiểm thử OpenAPI bằng tool riêng, consumer dùng Pact | Đánh giá bi-directional workflow của PactFlow | Có thể phối hợp hai nguồn bằng chứng mà không ép provider chuyển tất cả sang Pact JVM |
| Tổ chức yêu cầu dữ liệu luôn ở hạ tầng tự kiểm soát | Đánh giá Broker OSS hoặc phương án sản phẩm được phép triển khai | Quyết định dựa trên data residency, legal, network policy |
| Dự án đã có SCC contract DSL/stub pipeline ổn định | Giữ SCC, đánh giá tích hợp trước khi thay nền tảng | Không cần đổi contract tool chỉ để có UI mới |
| Muốn compatibility gate trước deploy | Cả Broker OSS và workflow PactFlow đều đáng xem xét | Điều kiện chính là dữ liệu version/verification/deployment đúng |
| Muốn hỗ trợ thương mại, tính năng quản trị dành cho nhiều team | Đánh giá PactFlow/gói phù hợp | Phải so chi phí, năng lực, hợp đồng và tích hợp cụ thể |

**Quy tắc lựa chọn:** đừng mua PactFlow chỉ vì nghĩ Broker OSS không có `can-i-deploy`; cũng đừng từ chối PactFlow chỉ vì “Pact Broker là open source nên mọi thứ đều miễn phí và tương đương”.

## 17. Một phương pháp đánh giá tổng chi phí và trách nhiệm

Không nên so sánh “giá giấy phép OSS = 0” với “giá subscription = X” rồi kết luận.

### Với Broker tự quản lý

Tính đến:

- Máy chủ và database theo môi trường.
- Dung lượng dữ liệu, backup/restore, retention và monitoring.
- Giờ kỹ sư dành cho patching, nâng cấp, migration, incident response.
- Cấu hình auth, TLS, audit, network và quản lý access.
- Tích hợp CI/CD/webhook, kiểm tra release gate.

### Với nền tảng thương mại

Tính đến:

- Phí dịch vụ/giấy phép/gói thực tế và quy mô sử dụng.
- Phí phát sinh có thể có do số người dùng, tích hợp hoặc giới hạn tùy hợp đồng (không tự đoán).
- Thời gian onboarding team, chuyển đổi và duy trì integration.
- Đánh giá pháp lý, bảo mật, data residency và vendor risk.
- Chi phí duy trì CI runners, dữ liệu provider fixture và security testing — **vẫn còn ngay cả khi thuê nền tảng**.

Nhiều tổ chức thấy lựa chọn thương mại đáng giá vì giảm việc tự vận hành và có workflow mở rộng; nhiều tổ chức khác đã có nền tảng DevOps và thấy Broker OSS là đủ. Không có ngưỡng số service hoặc số user “chuẩn” để ra quyết định mà không đánh giá bối cảnh.

## 18. Chuyển từ Pact Broker OSS sang PactFlow hoặc ngược lại

Với workflow Pact consumer-driven, các khái niệm *pacticipant, pact, consumer/provider version, verification, branch, environment* tạo một nền tảng tương đồng. Nhưng **không được giả định** chỉ đổi `PACT_BROKER_BASE_URL` là toàn bộ lịch sử và chính sách sẽ tự chuyển nguyên vẹn.

Một kế hoạch chuyển đổi an toàn:

1. **Kiểm kê**: pacticipants, consumer/provider names, branch names, versions, current selectors, môi trường và các tích hợp CI đang dùng.
2. **Xác định phạm vi dữ liệu cần giữ**: pact artifacts, lịch sử verification, deployment records và các thông tin hỗ trợ quyết định tương thích.
3. **Đánh giá API/công cụ tương thích**: endpoint, authentication, khả năng import/export/migration, tính năng theo gói và phiên bản.
4. **Thử publish trong môi trường pilot** với **một consumer/provider không nhạy cảm**, xác nhận có thể truy vấn các artifacts mới.
5. **Chạy lại provider verification** từ pipeline thực tế, chắc chắn kết quả được gắn đúng provider version.
6. **Kiểm tra `can-i-deploy` cho một kịch bản đã biết**, so sự phù hợp của selected versions/environments; không chỉ so giao diện UI.
7. **Chuyển secret và webhook một cách kiểm soát**; không sao chép token production vào cấu hình cá nhân.
8. **Chuyển pipeline và theo dõi** trong giai đoạn xác nhận; tránh publish một bản dựng với metadata khác nhau khiến dữ liệu bị chia đôi.
9. **Định nghĩa phương án quay lại** nếu quá trình chuyển đổi bị lỗi hoặc lịch sử version/deployment không chuyển được.

Nếu dữ liệu lịch sử không thể di chuyển đầy đủ bằng API/công cụ được hỗ trợ, nhóm cần kế hoạch tái tạo **bằng chứng mới** và quản lý giai đoạn chuyển tiếp. Không báo “đã an toàn để deploy” chỉ vì hệ thống mới có một vài pact và verification mới nhất.

### Khi chuyển sang bi-directional workflow

Công việc không chỉ đổi URL. Cần:

- Chọn provider contract có thẩm quyền và version rõ ràng.
- Xây provider test suite chứng minh implementation tuân thủ provider contract.
- Xuất bản bằng chứng test theo định dạng/công cụ được nền tảng hỗ trợ.
- Xác định ranh giới OpenAPI/AsyncAPI hoặc hợp đồng khác có hỗ trợ đến đâu.
- Đảm bảo consumer Pact vẫn mô tả đúng request/response mà client thực sự dùng.
- Kiểm tra các trường hợp schema/semantics không được đặc tả đủ, bổ sung test ngoài workflow hai chiều.

Không tự coi những contract tests cũ đã được thay thế cho tới khi chứng minh workflow mới bảo vệ các rủi ro quan trọng tương đương.

## 19. Lỗi dễ nhầm trong thực hành

| Nhận định hoặc triệu chứng | Vấn đề | Cách hiểu/điều tra đúng |
|---|---|---|
| “Broker OSS không có `can-i-deploy`” | Nhầm tính năng cốt lõi với sản phẩm thương mại | Kiểm tra workflow Broker và metadata cần thiết |
| “PactFlow tự verify provider cho tôi” | Nhầm quản lý bằng chứng với chạy test | Xác định pipeline nào thực thi provider/code tests |
| Consumer test pass nhưng release gate không có kết quả | Pact đã publish, provider chưa verify/publish | Kiểm tra provider verification version và selectors |
| Provider verification pass trên P2 nhưng production vẫn P1 | Kết quả không khớp trạng thái triển khai | Kiểm tra deployment records và version thực |
| “Đã đưa OpenAPI lên, không cần test provider” | Đặc tả chỉ là lời hứa | Cần bằng chứng implementation thỏa provider contract |
| `can-i-deploy` cho kết quả thiếu dữ liệu | Version/branch/environment/deployment chưa đầy đủ | Không biến “unknown” thành “pass” |
| Dự án SCC không thấy contract trong Broker | SCC DSL không tự động là Pact artifact | Xem quy trình publish/convert tích hợp được hỗ trợ |
| Lỗi xác thực khi đổi endpoint | URL/token/permissions chưa cấu hình đúng | Kiểm tra credential test, network và API hỗ trợ |
| Thay đổi JSON Pact bằng tay để CI xanh | Hợp đồng tách khỏi consumer code | Sửa consumer test và sinh pact version mới |
| Dựng Broker trong Docker là xong | Thiếu backup, TLS, auth, monitoring, CI wiring | Thiết kế đầy đủ vòng đời vận hành |
| PactFlow có thể dùng ở mọi khu vực/gói | Giả định về khả năng thương mại | Kiểm tra tài liệu/hợp đồng hiện hành |

### Ví dụ cụ thể: provider bỏ field `available`

Consumer hiện cần:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Provider mới trả:

~~~json
{
  "sku": "SKU-42",
  "inStock": true,
  "quantity": 5
}
~~~

Với **consumer-driven Pact verification**, provider kiểm tra hợp đồng consumer đã công bố; nếu pact yêu cầu `available`, việc thiếu trường đó dẫn đến mismatch phù hợp.

Với **bi-directional workflow**, consumer expectation cần được đối chiếu với provider contract mới có/không có `available` cùng bằng chứng provider đã kiểm thử. Nếu provider contract không còn field cần thiết, kết quả tương thích phải phản ánh sự khác biệt trong phạm vi quy tắc kiểm tra; không chỉ vì OpenAPI và Pact đều parse thành công là thay đổi an toàn.

## 20. Bài tập thực hành: hai cách tổ chức cùng một API

**Bối cảnh:** `order-service` và `mobile-checkout` cùng tiêu thụ `inventory-service`. Cả ba ứng dụng phát hành độc lập. `order-service` viết Pact JVM consumer test. `inventory-service` chạy Spring Boot.

### Phần A — workflow Pact Broker nguồn mở

1. Mô tả một Pact interaction từ `order-service` cho `GET /v1/inventory/SKU-42` và một interaction cho SKU không tồn tại.
2. Cho consumer test sinh pact, xuất bản với tên pacticipant, commit SHA/branch rõ ràng.
3. Viết provider verification Spring Boot với `@Provider`, nguồn pact, `@State`, `@TestTemplate` và `context.verifyInteraction()`.
4. Xuất bản kết quả gắn với provider version, chỉ sử dụng test database độc lập.
5. Trình bày quá trình hỏi `can-i-deploy` trước rollout và `record-deployment` sau rollout thành công.
6. Liệt kê thành phần hạ tầng phải vận hành nếu Broker được self-hosted, kể cả sao lưu và kiểm soát truy cập.

### Phần B — cân nhắc PactFlow và hợp đồng hai chiều

1. Giả sử `inventory-service` đã có OpenAPI đầy đủ và CI riêng để kiểm tra implementation khớp đặc tả. Đề xuất workflow sử dụng provider contract và verification evidence.
2. Xác định những bằng chứng cần có từ consumer và provider trước khi kết luận một thay đổi tương thích.
3. Trả lời: liệu chỉ đưa file OpenAPI lên PactFlow có đủ chứng minh response production là đúng không? Vì sao?
4. Xem xét trường hợp consumer cần `available` nhưng OpenAPI mới chỉ có `inStock`.
5. Liệt kê câu hỏi về licensing, vùng dữ liệu, SSO, audit, retention, network và support phải xác minh trước khi dùng thật.
6. Nếu `mobile-checkout` vẫn dùng Pact cũ, đề xuất cách tránh chỉ kiểm tra hợp đồng mới của `order-service` mà bỏ sót consumer đang triển khai.

### Phần C — trình bày quyết định

Viết một bản đề xuất ngắn:

~~~text
Các loại contract đang dùng:
  - order-service -> inventory-service: Pact JVM
  - mobile-checkout -> inventory-service: Pact hoặc công cụ hiện có
  - inventory-service: OpenAPI/Spring test

Nhu cầu bắt buộc:
  - Publish hợp đồng và verification theo version
  - Kiểm tra khả năng deploy theo môi trường
  - Không dùng dữ liệu khách hàng thật trong artifact

Khả năng vận hành nội bộ:
  - Có/không có nhóm quản lý Broker, DB, backup, TLS

Lựa chọn dự kiến:
  - Broker nguồn mở / PactFlow / thí điểm trước

Lý do:
  - Workflow kỹ thuật + vận hành + bảo mật + tổng chi phí

Điều kiện xác minh trước khi rollout:
  - ...
~~~

Tiêu chí đánh giá không phải “dùng sản phẩm mạnh hơn”, mà là **nhóm có tạo và sử dụng được bằng chứng tương thích đúng cho những phiên bản đang chạy hay không**.

## 21. Checklist khi so sánh trong dự án thật

- [ ] Phân biệt Pact JVM test library, Pact Broker nguồn mở và PactFlow.
- [ ] Hiểu Broker nguồn mở đã hỗ trợ quy trình Pact version/verification/`can-i-deploy`.
- [ ] Không nghĩ PactFlow chạy provider implementation test thay mọi CI runner.
- [ ] Hiểu bi-directional contract testing khác provider verification dựa trên từng Pact interaction.
- [ ] Với workflow hai chiều, có cả provider contract **và bằng chứng provider đáp ứng hợp đồng**.
- [ ] Dùng đúng consumer/provider names và immutable version IDs.
- [ ] Chọn đúng pact liên quan đến những consumer đang triển khai hoặc sắp triển khai.
- [ ] Publish provider verification kết nối đúng provider version.
- [ ] Có record-deployment phản ánh những lần rollout thực tế.
- [ ] Không nhầm `can-i-deploy` với bước chạy test hoặc deploy.
- [ ] Dữ liệu trong pact, token và quyền truy cập được quản lý phù hợp.
- [ ] Tính cả công vận hành/backup/upgrade khi đánh giá Broker tự quản lý.
- [ ] Đánh giá gói/tính năng, data region, bảo mật, hỗ trợ và hợp đồng khi chọn PactFlow.
- [ ] Nếu đang dùng Spring Cloud Contract, kiểm tra định dạng và đường tích hợp thực sự được hỗ trợ.
- [ ] Khi chuyển nền tảng, xác nhận khả năng di chuyển lịch sử và tính đúng đắn của compatibility matrix.

## 22. Tổng kết

**Pact Broker nguồn mở** cung cấp hạ tầng cốt lõi để lưu Pact, quản lý phiên bản, nhận provider verification và hỗ trợ quyết định triển khai dựa trên bằng chứng tương thích. Nó phù hợp khi nhóm muốn tự vận hành hoặc đã có đủ năng lực hạ tầng, và workflow consumer-driven Pact đáp ứng nhu cầu.

**PactFlow** là nền tảng thương mại phục vụ contract testing, có thể giảm trách nhiệm tự vận hành hạ tầng theo mô hình dịch vụ và mở rộng các cách phối hợp hợp đồng, trong đó **bi-directional contract testing** là một khác biệt đáng chú ý. Lợi ích, tính năng, hỗ trợ, chi phí và điều kiện bảo mật phải được đánh giá theo sản phẩm/gói thực tế.

Trong cả hai lựa chọn, giá trị kỹ thuật vẫn đến từ **consumer tests mô tả yêu cầu thật, provider tests xác minh triển khai thật, version/deployment metadata chính xác và CI/CD chỉ cho phép triển khai khi có bằng chứng phù hợp**. Nền tảng có thể giúp chia sẻ và ra quyết định từ bằng chứng đó, nhưng không thay thế trách nhiệm thiết kế hợp đồng, chuẩn bị dữ liệu test và bảo vệ các thay đổi phá vỡ tích hợp.
