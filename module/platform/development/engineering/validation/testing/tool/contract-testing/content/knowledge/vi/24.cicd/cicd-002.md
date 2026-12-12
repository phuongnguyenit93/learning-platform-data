# Pipeline provider: lấy hợp đồng, xác minh và công bố kết quả

## 1. Vai trò của provider pipeline

Trong consumer-driven contract testing với Pact, consumer và provider có pipeline riêng. Consumer pipeline chạy client tests để sinh Pact và publish hợp đồng lên Pact Broker. Provider pipeline chịu trách nhiệm **lấy các Pact liên quan từ Broker, xác minh chúng trên implementation đang được build và công bố kết quả verification**.

Ví dụ `order-service` gọi `inventory-service`:

~~~text
order-service (consumer)
  - chạy Pact JVM consumer tests
  - publish Pact C120 lên Pact Broker

inventory-service (provider)
  - build provider P41
  - lấy Pact của các consumers liên quan
  - khởi động Spring Boot provider và test dependencies
  - verify từng interaction
  - publish verification result cho provider P41
~~~

Provider pipeline không chỉ kiểm tra ứng dụng có khởi động được hay không. Nó xác nhận implementation hiện tại có đáp ứng những request/response mà consumers đã công bố hay không. Khi provider thay đổi endpoint, status code, header hoặc schema, pipeline có thể phát hiện mismatch trước khi release.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, quy trình này kết nối Pact JVM, Pact Broker và Spring/Spring Boot với CI/CD. Các kỹ năng quan trọng gồm chọn đúng consumer contracts, cô lập provider state, định danh chính xác provider version/branch và lưu kết quả đủ tin cậy để các release gates sử dụng.

## 2. Provider pipeline nhận những đầu vào nào?

Một lượt provider verification cần ít nhất các đầu vào sau:

| Đầu vào | Nguồn | Mục đích |
|---|---|---|
| Provider name | Cấu hình Pact/JUnit | Xác định pacticipant, ví dụ `inventory-service` |
| Provider version | Commit SHA hoặc build/artifact ID | Gắn kết quả với đúng bản dựng |
| Provider branch | Metadata từ CI/Git | Hỗ trợ branch-aware selectors |
| Pact Broker URL | CI configuration | Kết nối tới Broker |
| Credentials/token | Secret store của CI | Đọc Pact và publish verification |
| Consumer version selectors | Cấu hình provider test | Chọn tập Pact cần verify |
| Provider application | Build hiện tại | Đích HTTP mà verifier gửi request |
| Test dependencies | Test profile/Testcontainers | Database, cache hoặc service cần cho provider state |

Các đầu vào phải cùng chỉ đến **một provider build xác định**. Không lấy version từ một commit nhưng chạy application artifact được build từ commit khác. Không lấy branch của consumer làm provider branch.

### Phân biệt ba loại dữ liệu

- **Pact artifact:** hợp đồng consumer đã publish, chứa các interactions.
- **Provider version:** bản dựng provider đang được kiểm tra.
- **Verification result:** kết quả so sánh Pact với response từ provider version đó.

Provider pipeline đọc Pact, chạy verification và ghi kết quả. Consumer pipeline mới là nơi tạo và publish Pact của consumer. Hai việc publish này không nên bị nhầm thành một.

## 3. Luồng tổng thể từ Broker đến verification result

~~~mermaid
flowchart TD
    A["Consumer CI: Pact tests"] --> B["Publish Pact + consumer version/branch"]
    B --> C["Pact Broker"]
    D["Provider CI: checkout/build P41"] --> E["Xác định provider version + branch"]
    E --> F["Cấu hình Broker URL, auth và selectors"]
    F --> C
    C --> G["Lấy các Pact được chọn cho inventory-service"]
    G --> H["Khởi động Spring Boot + test dependencies"]
    H --> I["Provider state setup"]
    I --> J["Gửi request cho từng interaction"]
    J --> K["So response với Pact"]
    K --> L["Publish verification result P41"]
    L --> C
    K --> M{"Kết quả theo policy"}
    M -->|Mismatch bắt buộc| N["Fail provider pipeline"]
    M -->|Đạt policy| O["Cho phép bước release gate tiếp theo"]
~~~

Quy trình có hai loại kết quả:

1. **Verification outcome:** từng Pact/interaction có đáp ứng provider hay không.
2. **CI job outcome:** pipeline có được phép tiếp tục hay không, theo chính sách pending/WIP và release gate.

Một Pact mới có thể được xử lý theo pending policy khiến provider build không bị chặn, nhưng verification mismatch vẫn phải được ghi nhận. Job xanh không tự biến kết quả mismatch thành PASS.

## 4. Bước 1 — định danh đúng provider build

Giả sử CI đang build `inventory-service` từ commit:

~~~text
Provider: inventory-service
Commit:   9f3420a8d7c1...
Branch:   main
Artifact: inventory-service:9f3420a8d7c1
~~~

Nên dùng commit SHA đầy đủ hoặc một build ID bất biến làm provider version. Branch là metadata riêng:

~~~text
pact.provider.version = 9f3420a8d7c1...
pact.provider.branch  = main
~~~

Không dùng `main` làm provider version. Một branch có nhiều commit và nhiều artifacts khác nhau. Nếu mọi lần build trên main đều publish cùng version `main`, Broker không thể phân biệt kết quả của P41 với P42.

### CI có thể chạy ở detached HEAD

Một số CI checkout trực tiếp commit SHA và khiến:

~~~bash
git rev-parse --abbrev-ref HEAD
~~~

trả về `HEAD`. Khi đó, không được publish `HEAD` như tên branch thật. Lấy source branch từ event metadata đáng tin của CI, đồng thời bảo đảm branch đó tương ứng với code đã checkout. Với pull request, phân biệt source/head branch với target/base branch; đừng gắn provider version vào nhánh đích chỉ vì pipeline chạy trên PR đó.

### Artifact phải khớp version

Nếu CI build P41, sau đó build lại code mới và chạy provider test nhưng vẫn publish kết quả dưới P41, evidence bị gắn sai. Giữ cùng một artifact từ build đến test và publish verification. Nếu artifact được tạo bởi nhiều bước đóng gói, version nên định danh đúng artifact thực tế được kiểm tra.

## 5. Bước 2 — kết nối Pact Broker an toàn

Provider verifier cần biết Broker URL và thông tin xác thực. Trong CI, lưu URL/token trong secret hoặc protected variables:

~~~text
PACT_BROKER_URL   = https://broker.example.internal
PACT_BROKER_TOKEN = <secret từ CI secret store>
PROVIDER_VERSION  = <commit SHA hoặc artifact ID>
PROVIDER_BRANCH   = main
~~~

Đây là biến minh họa, không phải endpoint hay credential thật. Không commit token vào:

- `pom.xml`, `build.gradle` hoặc file cấu hình được version control.
- Pact JSON hoặc OpenAPI examples.
- CI logs, test reports hoặc command output.
- Docker image layer hay artifact được lưu lâu dài.

Chỉ cấp quyền tối thiểu cần thiết: provider job cần đọc các Pact được phép và publish verification result. Nếu Broker hỗ trợ token theo resource/role, hãy dùng quyền phù hợp với provider pipeline.

### Kiểm tra kết nối trước khi chạy test

Pipeline nên phân biệt:

- Broker không truy cập được.
- Token hết hạn hoặc thiếu quyền.
- Provider name không khớp pacticipant.
- Không có Pact nào được selectors chọn.
- Pact được tải thành công nhưng provider verification thất bại.

Đây là các nguyên nhân khác nhau và cần log rõ. Không biến lỗi mạng hoặc lỗi xác thực thành kết quả “không có mismatch”.

## 6. Bước 3 — chọn Pact nào cần verify

Một provider có thể phục vụ nhiều consumers. `inventory-service` chẳng hạn được gọi bởi `order-service`, `mobile-api` và `warehouse-batch`. Provider pipeline cần chọn tập hợp contracts phù hợp với mục tiêu build.

**Consumer version selectors** mô tả tập version consumer mà provider muốn kiểm tra. Các lựa chọn thường gặp trong workflow Pact Broker hiện đại:

| Selector | Mục đích |
|---|---|
| `mainBranch` | Chọn Pact từ main branch của consumer |
| `matchingBranch` | Chọn Pact từ branch consumer khớp provider branch hiện tại khi có |
| `deployedOrReleased` | Chọn consumer versions đang deployed hoặc released theo dữ liệu Broker |
| Explicit branch/version | Chọn một nhánh hoặc version cụ thể theo nhu cầu |

Ví dụ cấu hình **ý niệm**:

~~~json
{
  "consumerVersionSelectors": [
    { "mainBranch": true },
    { "matchingBranch": true },
    { "deployedOrReleased": true }
  ]
}
~~~

Đây là minh họa selector strategy, không phải file cấu hình dùng trực tiếp cho mọi phiên bản Pact JVM. Cách truyền selectors có thể nằm trong annotation, system properties hoặc cấu hình plugin tùy phiên bản.

### Tại sao cần deployed/released consumers?

Consumer mới nhất trên main không nhất thiết là consumer đang chạy production. Ví dụ:

~~~text
order-service:
  C119 branch main, deployed production
  C120 branch main, mới publish, chưa deployed
~~~

Nếu provider chỉ verify C120, có thể bỏ sót C119 vẫn đang dùng API trong production. Selector deployed/released giúp provider bảo vệ những consumer versions thực sự quan trọng với môi trường phát hành.

### Matching branch cần provider branch chính xác

Giả sử provider CI chạy branch `feature/reservation`. Matching branch chỉ hữu ích khi provider version được gắn đúng branch và consumer có branch tương ứng. Nếu CI publish provider branch là `main` do dùng default sai, Broker có thể chọn Pact không đúng phạm vi mong muốn.

Hai repository không bắt buộc luôn có cùng tên branch. Nếu consumer dùng `feature/cart-reservation` còn provider dùng `feat/stock-api`, matching branch không tự suy ra hai nhánh liên quan. Khi đó cần selector explicit hoặc một quy tắc phối hợp đã thống nhất.

### Không dùng selectors để thay thế inventory

Selectors chọn contracts từ dữ liệu Broker. Chúng không tự phát hiện partner client không publish Pact hoặc batch job không record deployment. Với các integrations ngoài Broker, cần inventory và quy trình kiểm tra riêng.

## 7. WIP pacts và phạm vi kiểm tra bổ sung

Provider team có thể muốn nhận feedback sớm về Pact mới từ feature branches dù Pact đó chưa nằm trong selectors tường minh. Workflow hỗ trợ **Work In Progress (WIP) pacts** có thể bổ sung các Pact đủ điều kiện vào provider verification.

Một cấu hình khái niệm:

~~~text
Explicit selectors:
  - main branch
  - deployed/released consumers
  - matching branch (nếu phù hợp)

WIP:
  - bật theo khả năng Broker/verifier
  - include WIP pacts since một mốc ngày đã chọn
~~~

WIP mở rộng tập hợp Pact cần nhận feedback, không phải cơ chế bỏ qua mismatch. **Pending** có thể ảnh hưởng việc một verification failure mới có chặn provider CI hay không; nó không biến kết quả FAIL thành PASS và không chứng minh consumer mới có thể deploy.

Mốc `includeWipPactsSince` giới hạn phạm vi ứng viên WIP theo thời gian được Broker hỗ trợ. Nó không thay thế selectors chính và không loại các Pact đã được chọn tường minh chỉ vì chúng cũ hơn cutoff.

Không đặt cutoff là ngày hiện tại mỗi lần chạy nếu điều đó khiến Pact mới publish hôm trước bị bỏ qua. Chọn mốc có chủ đích và quan sát những Pact được thêm tự động.

## 8. Bước 4 — cấu hình Pact JVM để lấy hợp đồng

Với Pact JVM/JUnit 5, provider test thường khai báo provider name và cấu hình Broker:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // Provider verification tests
}
~~~

`@Provider("inventory-service")` xác định provider pacticipant. `@PactBroker` cho biết Pact được lấy từ Broker theo cấu hình kết nối. URL, token, selectors và tùy chọn liên quan được truyền bằng annotation/configuration tương ứng với phiên bản Pact JVM đang sử dụng.

Các thông tin thường cần cấu hình:

- Broker base URL.
- Authentication.
- Consumer version selectors.
- Provider version/branch.
- Có publish verification results hay không.
- Pending/WIP options nếu workflow hỗ trợ.

Không mặc định annotation trống có thể tự tìm đúng Broker trong mọi project. Nếu cấu hình thiếu URL hoặc token, verifier có thể không tải được Pact.

### Khác biệt giữa phiên bản

Pact JVM có nhiều module và thế hệ API. Cú pháp selector trong JUnit 4, JUnit 5, Maven plugin hoặc Gradle plugin có thể khác nhau. Hãy khóa dependency version nhất quán và dùng cấu hình tương ứng với module đang chạy. Không sao chép annotation của tutorial khác phiên bản mà không kiểm tra.

## 9. Bước 5 — khởi động Spring provider và test dependencies

Provider verification phải gửi request đến implementation đang được kiểm tra. Với Spring Boot, thường dùng test context khởi động server trên cổng ngẫu nhiên:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là khung minh họa; project cần imports, dependencies và cấu hình Pact Broker đầy đủ. `HttpTestTarget` trỏ verifier tới Spring Boot server đã khởi động.

Trước khi verification bắt đầu, provider cần các dependencies phù hợp:

- Test database hoặc container database.
- Cache/queue nếu endpoint thực sự cần chúng.
- Stub hoặc fake cho external services không thuộc ranh giới đang kiểm tra.
- Test identity/credentials nếu endpoint yêu cầu authentication.
- Clock/configuration ổn định nếu response phụ thuộc thời gian hoặc feature flags.

Có thể dùng Testcontainers để chạy database/cache tương thích trong CI, hoặc một test profile có fixture riêng. Mục tiêu là provider chạy thật ở ranh giới HTTP, còn dependencies được kiểm soát để test lặp lại được.

## 10. Bước 6 — chuẩn bị provider state cho từng interaction

Pact interaction có thể yêu cầu một trạng thái provider:

~~~text
Given: SKU-42 exists with five units
Upon receiving: a request for SKU-42 inventory
Expected response: 200 with quantity 5
~~~

Provider state handler chuẩn bị dữ liệu trước khi verifier gửi request:

~~~java
@Autowired
InventoryFixture fixture;

@State("SKU-42 exists with five units")
void skuExists(Map<String, Object> params) {
    fixture.reset();

    String sku = (String) params.getOrDefault("sku", "SKU-42");
    int quantity = ((Number) params.getOrDefault("quantity", 5)).intValue();

    fixture.createSku(sku, quantity);
}
~~~

Đây là ví dụ khung; kiểu dữ liệu state parameters và cách bind phụ thuộc Pact JVM version. Fixture phải dùng database/test dependency của provider, không sửa production data.

### Provider state không phải dữ liệu consumer tự gửi

`given("SKU-42 exists with five units")` trong consumer Pact mô tả điều kiện cần có ở provider. Nó không có nghĩa request HTTP chứa thông tin seed database. Provider verification cần state handler tương ứng để chuẩn bị hệ thống trước khi interaction chạy.

### Cô lập dữ liệu giữa các interaction

Một interaction có thể thay đổi tồn kho; interaction tiếp theo cần trạng thái ban đầu độc lập:

~~~text
Interaction A: quantity = 5 -> endpoint giảm còn 4
Interaction B: mong quantity = 5
Nếu dùng chung dữ liệu, B có thể nhận 4 và fail giả.
~~~

Giải pháp:

1. Reset fixture/database trước khi chuẩn bị state.
2. Tạo dữ liệu tối thiểu đúng với interaction hiện tại.
3. Không phụ thuộc thứ tự invocation.
4. Dọn dữ liệu sau interaction hoặc dùng transaction/test container phù hợp.
5. Không chạy song song các interaction trên cùng shared mutable fixture nếu chưa cô lập được.

Provider state là một phần quan trọng của chất lượng provider pipeline. Test thất bại do dữ liệu còn sót có thể làm nhóm điều tra nhầm lỗi implementation.

## 11. Bước 7 — verifier thực thi từng interaction

Trong Pact JVM/JUnit 5, `@TestTemplate` kết hợp `PactVerificationInvocationContextProvider` tạo invocation cho các interaction được chọn. Test method gọi:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Về mặt luồng:

1. Verifier lấy Pact từ Broker.
2. Nó xác định consumer/provider pair và các interactions trong Pact.
3. Trước mỗi interaction, provider state handler tương ứng được gọi nếu có.
4. Verifier gửi request HTTP tới Spring Boot provider.
5. Response thực tế được so với expected response và matching rules trong Pact.
6. Kết quả được ghi nhận cho interaction/Pact.

Verifier kiểm tra các phần như HTTP method/path, query parameters, request headers/body, response status, response headers và response body theo matching rules.

Provider không được giả lập response theo Pact ngay trong test; mục đích là gửi request tới implementation thật để phát hiện sai khác.

### Ví dụ mismatch

Pact yêu cầu:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Spring provider trả:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": "5"
}
~~~

Consumer yêu cầu `quantity` là number nhưng provider serialize thành string. Verifier có thể báo mismatch kiểu dữ liệu. Sửa đúng ở serializer/DTO/controller hoặc contract nếu consumer expectation không chính xác; không sửa report hay Pact artifact để che lỗi.

## 12. Bước 8 — công bố verification result lên Broker

Sau khi provider verification chạy, kết quả cần được publish để Broker liên kết với provider version. Trong các phiên bản Pact JVM hỗ trợ, các JVM properties thường gặp gồm:

~~~properties
pact.provider.version=9f3420a8d7c1
pact.provider.branch=main
pact.verifier.publishResults=true
~~~

Các giá trị có ý nghĩa:

- `pact.provider.version`: version bất biến của provider build đang được xác minh.
- `pact.provider.branch`: branch của provider version đó, nếu phiên bản Pact JVM hỗ trợ branch metadata.
- `pact.verifier.publishResults`: bật việc publish verification results theo cấu hình Broker.

Broker URL và authentication cũng phải được cung cấp. Tên property và hỗ trợ branch có thể thay đổi theo phiên bản/module; cần xác nhận với dependency Pact JVM cụ thể.

### Ví dụ cấu hình Maven Surefire

Một cấu hình minh họa để chuyển properties vào JVM chạy tests:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <pactbroker.url>${env.PACT_BROKER_URL}</pactbroker.url>
      <pactbroker.auth.token>${env.PACT_BROKER_TOKEN}</pactbroker.auth.token>
      <pact.provider.version>${env.PROVIDER_VERSION}</pact.provider.version>
      <pact.provider.branch>${env.PROVIDER_BRANCH}</pact.provider.branch>
      <pact.verifier.publishResults>true</pact.verifier.publishResults>
    </systemPropertyVariables>
  </configuration>
</plugin>
~~~

Đây là mẫu cấu hình; xác nhận tên property, interpolation, module Pact JVM và plugin version của dự án. Nếu dùng Failsafe hoặc Gradle test workers, phải bảo đảm các properties đến đúng JVM thực thi provider tests. Không giả định biến truyền cho Gradle daemon tự động xuất hiện trong test worker.

Token lấy từ CI secret store; không ghi giá trị thật vào POM hoặc logs. Nếu dùng cơ chế authentication khác, cấu hình theo hướng dẫn của Broker/Pact JVM đang cài.

### Có nên publish result khi verification thất bại?

Có. Verification failure cũng là thông tin quan trọng cho Broker. Nếu provider test mismatch nhưng pipeline chỉ publish khi mọi interaction pass, Broker có thể thiếu bằng chứng failure và các nhóm khác không biết version này đã được kiểm tra nhưng không tương thích.

Hãy cấu hình publish results theo khả năng verifier, giữ log mismatch và để CI áp dụng exit code/policy tương ứng. Không đổi một result FAIL thành PASS chỉ để publish được.

## 13. Bước 9 — phân biệt verification result với trạng thái provider build

Ví dụ:

~~~text
Provider P41, branch main
  order-service C120 -> PASS
  mobile-api M45     -> PASS
  warehouse-batch B19 -> FAIL (WIP/pending)
~~~

Tùy cấu hình pending và version công cụ, failure của Pact pending có thể không chặn provider build. Tuy nhiên Broker vẫn cần lưu kết quả để consumer team thấy mismatch và provider team biết behavior mới chưa được hỗ trợ.

Không kết luận `CI job xanh => tất cả Pact đều PASS`. Hãy đọc từng verification result và chính sách pending. Release gate cho provider deployment vẫn cần kiểm tra các consumer versions đang deployed/released trong environment đích.

## 14. Tổ chức các bước trong provider CI pipeline

| Stage | Việc thực hiện | Điều kiện chuyển tiếp |
|---|---|---|
| Checkout | Lấy provider commit và branch | Định danh được version |
| Build | Compile/package provider artifact | Build thành công |
| Dependencies | Start database/cache/external test dependencies | Health checks đạt |
| Pact retrieval | Kết nối Broker và chọn Pact | Đọc được Pact cần verify |
| Provider verification | Chạy Spring Boot/JUnit 5 verifier | Có kết quả từng interaction |
| Publish result | Công bố PASS/FAIL theo provider version | Broker nhận kết quả |
| Release gate | `can-i-deploy` provider vào target environment | Compatibility policy đạt |
| Deployment | Triển khai đúng artifact | Rollout thành công |
| Record deployment | Ghi nhận provider version vào environment | Broker phản ánh trạng thái thực |

Không phải pipeline nào cũng cần deploy ngay sau verification. Pull request job thường chỉ build và verify; release pipeline riêng mới chạy `can-i-deploy`, deploy và record deployment.

### Pseudoconfiguration cho provider job

~~~yaml
provider_contract_verification:
  variables:
    PROVIDER_NAME: inventory-service
    PROVIDER_VERSION: commit-sha-from-checkout
    PROVIDER_BRANCH: source-branch-from-ci
  steps:
    - checkout_provider_source
    - build_provider
    - start_test_dependencies
    - run_pact_provider_verification
    - publish_verification_results
    - archive_test_reports
~~~

Đây là pseudoconfiguration, không phải cú pháp của GitHub Actions, GitLab CI hay Jenkins. Các bước thể hiện thứ tự và dữ liệu cần thiết; adapter thực tế phụ thuộc hệ thống CI.

## 15. Ví dụ provider CI với Maven

Một job minh họa có thể chuẩn bị biến môi trường rồi chạy:

~~~bash
set -euo pipefail

if [ -z "$PACT_BROKER_URL" ]; then exit 1; fi
if [ -z "$PACT_BROKER_TOKEN" ]; then exit 1; fi
if [ -z "$PROVIDER_VERSION" ]; then exit 1; fi
if [ -z "$PROVIDER_BRANCH" ]; then exit 1; fi

# Maven/Surefire phải chuyển các biến vào JVM chạy Pact tests.
mvn --batch-mode verify
~~~

Đoạn shell chỉ là ví dụ, chưa chạy. Việc `mvn verify` có chạy provider Pact tests hay không phụ thuộc cấu hình test class, Surefire/Failsafe và Maven lifecycle. CI phải bảo đảm:

- Provider verification test thực sự được phát hiện và thực thi.
- Properties Broker/version/branch tới đúng test JVM.
- Test report được lưu ngay cả khi có mismatch.
- Verifier publish kết quả theo cấu hình.
- Pipeline thất bại khi có mismatch bắt buộc theo policy.

Không thêm `|| true` sau Maven để che test failure. Nếu pending policy được dùng, cấu hình Pact/JVM/Broker phải xử lý pending đúng cách; không bỏ qua toàn bộ lỗi của job.

## 16. Kiểm soát số Pact được chọn và tránh chạy rỗng

Provider job có thể chạy xanh nhưng thực tế không verify Pact nào nếu:

- Sai provider name.
- Broker URL trỏ nhầm workspace/tenant.
- Token không có quyền đọc Pact.
- Selectors quá hẹp hoặc metadata branch sai.
- Consumer chưa publish Pact.
- Pacticipant pair trong Pact không trùng tên provider test.

Vì vậy, pipeline nên lưu thông tin về tập Pact được chọn và số interaction thực thi. Với provider có consumers đang hoạt động, một lượt chạy không có interaction cần được điều tra hoặc xác nhận theo policy; không mặc định “0 tests” là PASS đầy đủ.

### Chọn đủ nhưng tránh kiểm tra mọi lịch sử

Chọn mọi Pact version từng publish có thể khiến CI kéo dài và kiểm tra những version không còn liên quan. Chọn chỉ latest main lại có thể bỏ sót consumer đang deployed. Một chiến lược thường cân nhắc:

- Main branch consumers.
- Deployed/released consumers.
- Matching branch nếu hai repository phối hợp cùng tên nhánh.
- WIP additions có cutoff hợp lý cho feedback sớm.
- Explicit version/branch trong tình huống điều tra hoặc pilot.

Selectors phải phù hợp với mục tiêu job. PR feedback job và provider release job có thể có phạm vi khác nhau, nhưng release job vẫn phải bảo vệ consumers thực sự đang chạy.

## 17. Xử lý provider state có tham số

Một Pact có thể dùng provider state parameters:

~~~json
{
  "description": "SKU exists with requested quantity",
  "params": {
    "sku": "SKU-42",
    "quantity": 5
  }
}
~~~

Provider state handler có thể nhận parameters để chuẩn bị fixture:

~~~java
@State("SKU exists with requested quantity")
void skuExists(Map<String, Object> params) {
    fixture.reset();
    fixture.createSku(
        (String) params.get("sku"),
        ((Number) params.get("quantity")).intValue()
    );
}
~~~

Dùng `Number` rồi chuyển kiểu giúp tránh giả định JSON number luôn deserialize thành một wrapper cụ thể. Tên state phải khớp với Pact; parameters chỉ dùng để tạo trạng thái test, không được xem là dữ liệu request của API.

Nếu state handler cần gọi database hoặc service phụ, giữ thao tác trong test boundary và dọn sạch sau interaction. Tránh phụ thuộc vào dữ liệu production hoặc một thứ tự test ngầm định.

## 18. Khi nào dùng provider states và khi nào dùng stub?

Trong provider verification, mục tiêu là xác minh provider implementation. Do đó:

- Request phải tới provider thật đang chạy.
- Database có thể là test database được seed theo provider state.
- External dependency ngoài phạm vi có thể stub/fake nếu không làm thay đổi behavior đang xác minh.
- Không stub chính endpoint/provider đang được kiểm tra.

Ví dụ `inventory-service` dùng database test thật nhưng gọi hệ thống pricing bên ngoài. Nếu interaction đang kiểm tra tồn kho độc lập với pricing, có thể giả lập pricing dependency. Nếu contract behavior phụ thuộc trực tiếp vào pricing, test phải thiết kế để kiểm tra dependency đó đúng phạm vi.

Provider state setup phải tạo điều kiện xác định, không chỉ “đưa vài dòng dữ liệu vào database”. Hãy làm rõ tenant, quyền, trạng thái tồn kho, thời gian và các yếu tố ảnh hưởng response.

## 19. Đọc và xử lý verification report

Khi provider verification thất bại, đọc theo thứ tự:

1. Consumer/provider pair và Pact version.
2. Interaction description.
3. Provider state đã được áp dụng.
4. Request thực tế verifier gửi.
5. Response thực tế provider trả.
6. Expected response và matching rules.
7. Mismatch cụ thể: status, header, body path, type hoặc value.

Ví dụ report khái niệm:

~~~text
Consumer: order-service
Provider: inventory-service
Interaction: a request for SKU-42 inventory

Expected:
  $.quantity -> integer

Actual:
  $.quantity -> string

Result: FAIL
Provider version: P41
~~~

Không chỉ xem dòng tổng kết Maven. Artifact/report chi tiết giúp phân biệt lỗi code, provider state, cấu hình serializer, auth hoặc mismatch do consumer contract.

### Các nhóm mismatch phổ biến

| Mismatch | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Status code | Controller/exception handler thay đổi | Mapping và error handling |
| Header | Content-Type, cache hoặc custom header khác | Filter/interceptor và HTTP config |
| Path/query | Route hoặc parameter binding sai | Controller mapping và URL |
| Body field thiếu | DTO/serializer hoặc dữ liệu fixture | Response mapping và state setup |
| Kiểu dữ liệu | Serialization hoặc schema không nhất quán | DTO type, Jackson config |
| Value khác | Business rule hoặc fixture không đúng | Domain logic và provider state |
| 401/403 | Test credential hoặc security filter | Spring Security configuration |
| Timeout/connection | App chưa sẵn sàng hoặc dependency lỗi | Startup/health checks và test environment |

## 20. Khi provider verification không thể kết nối Broker

Không phải lỗi nào cũng là contract mismatch:

| Triệu chứng | Kiểm tra |
|---|---|
| DNS/TLS/connect timeout | URL, network policy, certificate và Broker availability |
| HTTP 401/403 | Token, scope và quyền project |
| Không có Pact được trả về | Provider name, selectors, branch metadata và consumer publish |
| Không publish được verification | Publish permission, provider version và Broker endpoint |
| Verification không chạy | JUnit extension, test discovery và dependency version |
| Test không gọi đúng port | Spring random port và HttpTestTarget |
| State handler không được tìm thấy | Tên `@State` có khớp Pact không |

Khi Broker unavailable, pipeline không có cơ sở để kết luận compatibility. Chính sách thường nên dừng bước release gate hoặc chuyển sang quy trình sự cố có audit; không tự coi lỗi kết nối là PASS.

## 21. Branch/version metadata và kết quả lịch sử

Mỗi verification result phải gắn với provider version đã chạy. Ví dụ:

~~~text
P41, branch main:
  verify order-service C120 -> PASS

P42, branch main:
  verify order-service C121 -> FAIL
~~~

Kết quả P41 không tự chuyển sang P42 dù branch giống nhau. Khi provider code thay đổi, cần verification tương ứng nếu release workflow yêu cầu.

Provider branch cũng giúp selectors như `matchingBranch` chọn Pact từ nhánh consumer phù hợp. Không copy branch của consumer vào provider metadata. Nếu provider chạy `feature/inventory-v2`, đó là branch của provider repository đang được build.

### PR merge builds

Nếu CI kiểm tra merge commit tạm, phải xác định version và branch policy rõ:

- Version nên định danh commit/artifact thực sự được test.
- Branch metadata nên phản ánh source branch hoặc ref theo quy ước tổ chức.
- Không gắn target branch `main` một cách máy móc cho code feature chưa merge.
- Không publish kết quả dưới version của commit khác với artifact chạy verifier.

## 22. Pending và WIP trong provider CI

Pending/WIP có thể giúp provider nhận feedback về consumer contracts mới mà không chặn mọi provider build vì một Pact đang phát triển. Nhưng cần hiểu:

- WIP ảnh hưởng **tập Pact được chọn**.
- Pending ảnh hưởng **cách xử lý verification failures mới** theo policy.
- Verification result vẫn phải thể hiện mismatch.
- Release gate phải tiếp tục bảo vệ consumer versions đang deployed/released.

Ví dụ:

~~~text
order-service C120, main -> PASS
mobile-api M45, main     -> PASS
warehouse-batch B20, WIP -> FAIL (pending)

Provider CI:
  có thể xanh theo pending policy

Broker:
  vẫn cần giữ FAIL cho warehouse-batch B20
~~~

Không nói provider đã hỗ trợ B20 chỉ vì job xanh. Consumer B20 chưa nên deploy nếu provider versions ở target environment chưa có bằng chứng tương thích.

## 23. Từ provider verification đến can-i-deploy

Provider verification trả lời: **provider version này có đáp ứng các consumer contracts đã được chọn không?**

Trước khi deploy provider version vào một environment, release pipeline cần hỏi liệu version đó có tương thích với các consumer versions đang deployed ở environment đích.

Ví dụ:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Đây là ví dụ CLI, cần dùng đúng Broker CLI version và credentials. Nếu gate đạt và provider rollout thành công, ghi nhận deployment:

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Không record deployment trước rollout. Verification PASS không tự có nghĩa version đã chạy production. Tương tự, record deployment không thay thế verification result.

## 24. Liên hệ Spring Cloud Contract

Spring Cloud Contract (SCC) có workflow provider-side khác với Pact Broker:

- Contract DSL thường được quản lý trong provider source hoặc repository contract.
- Build plugin có thể sinh provider tests từ contract.
- Provider tests chạy trên ứng dụng Spring để xác minh behavior.
- Contract artifacts/stubs có thể được publish lên artifact repository để consumer sử dụng.

Trong pipeline SCC, bước provider test thường là generated tests và bước publish stub/contract artifact. Không tự động coi việc publish stub lên Maven repository là publish Pact verification result vào Pact Broker. Đây là hai workflow và hai loại artifact khác nhau.

Nếu tổ chức dùng cả Pact và SCC, phải xác định rõ service boundary nào dùng nguồn contract nào, provider evidence được tạo ra ở đâu và release gate đọc dữ liệu nào.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng version `main` | Nhiều builds bị gộp định danh | Dùng commit SHA/build ID bất biến |
| Thiếu provider branch | Matching branch selection không chính xác | Publish branch của provider build |
| Dùng branch consumer làm provider branch | Broker gắn metadata sai repository | Lấy branch từ provider CI |
| Chỉ verify Pact mới nhất main | Bỏ sót consumers đang deployed | Thêm deployed/released selectors |
| Chọn mọi Pact lịch sử | CI chậm, nhiều version không còn liên quan | Dùng selectors theo release policy |
| Provider state dùng dữ liệu chung | Test phụ thuộc thứ tự và fail ngẫu nhiên | Reset/seed fixture cho từng interaction |
| Verifier gọi mock thay vì provider | Không kiểm tra implementation thật | Trỏ HttpTestTarget tới Spring server |
| Không publish verification results | Broker không có bằng chứng | Bật publish và cấp quyền |
| Chỉ publish khi PASS | Mismatch không được lưu | Publish cả kết quả FAIL theo khả năng tool |
| CI xanh bị hiểu là tất cả Pact PASS | Pending failure bị che khuất | Đọc result theo từng Pact và policy |
| Không có interaction nhưng job xanh | Pipeline có thể không kiểm tra gì | Theo dõi số Pact/interaction và điều tra lượt rỗng |
| Broker lỗi bị xem là PASS | Thiếu dữ liệu bị hiểu thành tương thích | Dừng gate hoặc xử lý sự cố có audit |
| Test P41 nhưng publish P42 | Evidence gắn sai artifact | Truyền version từ chính build đang chạy |
| Publish token vào logs | Rò rỉ quyền truy cập Broker | Dùng CI secret store và masking |

## 26. Bài tập thực hành: provider pipeline cho inventory-service

**Bối cảnh:** `inventory-service` là Spring Boot provider. `order-service` và `mobile-api` đã publish Pact lên Broker. Provider team muốn xác minh version P41 trước khi release.

| Consumer | Version | Branch | Interaction |
|---|---|---|---|
| order-service | C120 | main | Đọc tồn kho SKU-42 |
| mobile-api | M45 | main | Xem số lượng tồn kho |
| warehouse-batch | B20 | feature/reconcile | Đọc tồn kho để đối soát |

Provider branch `main` đang build P41. Provider state cần chuẩn bị SKU-42 có quantity 5.

### Yêu cầu

1. Xác định các biến CI cần có để định danh provider build và kết nối Broker.
2. Đề xuất selectors bảo vệ main và consumer versions đang deployed.
3. Giải thích khi nào matching branch hữu ích và khi nào không.
4. Viết khung JUnit 5 provider test dùng `@Provider`, `@PactBroker` và `context.verifyInteraction()`.
5. Viết state handler nhận `sku` và `quantity` parameters, reset fixture trước khi seed.
6. Giải thích vì sao verifier phải gọi Spring Boot server thật trên random port.
7. Nêu cách publish verification result với provider version/branch P41.
8. Nếu Pact B20 là WIP và verification FAIL theo pending policy, CI xanh có nghĩa gì?
9. Nếu Broker không trả Pact nào, những nguyên nhân nào cần kiểm tra?
10. Trước khi deploy P41 vào production, viết lệnh `can-i-deploy` và giải thích deployment record cần ghi khi nào.
11. Nếu dùng SCC thay cho Pact ở một boundary, xác định bước sinh provider tests và publish stub artifact khác gì.

### Gợi ý khung test

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU exists with requested quantity")
    void seedSku(Map<String, Object> params) {
        fixture.reset();
        fixture.createSku(
            (String) params.get("sku"),
            ((Number) params.get("quantity")).intValue()
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là skeleton minh họa, không phải lớp test đã chạy. Cần thêm imports, fixture, dependencies, Broker authentication, selectors và cấu hình publish theo phiên bản Pact JVM của dự án.

## 27. Checklist trước khi bật provider pipeline

- [ ] Provider name ổn định và trùng pacticipant trong Pact.
- [ ] Provider version định danh chính xác artifact được build/test.
- [ ] Provider branch lấy từ provider CI, không lấy từ consumer.
- [ ] Broker URL/token được cấp qua secret store.
- [ ] Selectors bao gồm main và deployed/released consumers cần bảo vệ.
- [ ] Matching branch chỉ bật khi branch metadata đúng và có ý nghĩa.
- [ ] WIP/pending có cutoff và policy rõ ràng.
- [ ] Spring Boot provider khởi động trên test port và verifier gọi implementation thật.
- [ ] Test dependencies và provider states được cô lập.
- [ ] Mỗi interaction có fixture xác định, không phụ thuộc thứ tự.
- [ ] Test report lưu được request/response mismatch.
- [ ] Verification results được publish, kể cả failures nếu tool hỗ trợ.
- [ ] Broker không truy cập được hoặc selection rỗng không bị coi là PASS.
- [ ] CI outcome được phân biệt với từng verification result.
- [ ] Provider release dùng `can-i-deploy` trước deployment.
- [ ] Chỉ record deployment sau rollout thành công.
- [ ] Artifact được deploy đúng là artifact đã được verify.
- [ ] Nếu dùng SCC, phân biệt generated provider tests/stubs với Pact Broker results.

## 28. Tổng kết

**Pipeline provider: lấy hợp đồng, xác minh và công bố kết quả** là luồng đưa consumer contracts từ Pact Broker đến provider implementation, thực thi từng interaction và lưu bằng chứng verification theo đúng provider version.

Với Java/Spring, provider CI định danh commit/branch, kết nối Broker bằng credentials an toàn, chọn Pact qua selectors, khởi động Spring Boot cùng test dependencies, chuẩn bị provider state độc lập và dùng Pact JVM/JUnit 5 để verify request/response thật. Sau đó pipeline publish kết quả PASS/FAIL lên Broker để consumer/provider teams và release gates cùng sử dụng.

Một pipeline đáng tin phải **chọn đúng contracts, kiểm tra đúng artifact, cô lập dữ liệu, ghi cả mismatch và gắn result đúng version**. Pending/WIP có thể điều chỉnh cách xử lý build, nhưng không biến FAIL thành PASS. Trước deployment, provider vẫn cần can-i-deploy theo environment đích; chỉ sau rollout thành công mới record deployment. Khi giữ đúng thứ tự đó, contract testing trở thành bằng chứng có thể truy vết trong CI/CD thay vì một test job xanh nhưng không rõ đã kiểm tra những gì.
