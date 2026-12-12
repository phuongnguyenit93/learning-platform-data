# Gắn tên nhánh khi công bố pact và kết quả xác minh

## 1. Tại sao Pact Broker cần biết tên nhánh?

Trong kiến trúc microservices, `order-service` (consumer) và `inventory-service` (provider) có repository, pull request và lịch phát hành riêng. Một thay đổi trên nhánh `feature/reservation` của consumer chưa chắc đã được triển khai; một thay đổi trên nhánh `feature/inventory-v2` của provider cũng chưa thể thay thế bản đang chạy production. Nếu các lần publish chỉ mang một tên chung như `latest`, rất khó trả lời: **hợp đồng này đến từ nhánh nào và provider đã kiểm tra phiên bản nào?**

Pact Broker tổ chức dữ liệu quanh *pacticipant* (tên service), **phiên bản bất biến** và những quan hệ khác như **branch**, verification result và deployment. Khi gắn thông tin branch đúng cách, nhóm có thể:

- Phân biệt pact được tạo trên `main` với pact của pull request hoặc feature branch.
- Chọn những hợp đồng liên quan cho provider verification, thay vì vô tình bỏ sót nhánh đang phát triển.
- Gắn kết quả provider verification với **đúng provider version và branch** đã được test.
- Theo dõi quan hệ tương thích khi hai service cùng làm trên một nhánh, hoặc khi consumer đã deploy còn provider đang thay đổi.
- Dùng `can-i-deploy` để đánh giá khả năng triển khai dựa trên phiên bản, environment và bằng chứng verification đã có.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, nội dung này kết nối các bước viết Pact JVM consumer test, verify Spring provider và publish kết quả lên Pact Broker với CI/CD. Đây là chương **Phiên bản và nhánh**, tập trung đúng một kỹ năng: **gắn tên nhánh đúng phía, đúng phiên bản, đúng thời điểm khi công bố pact và kết quả xác minh**.

**Thông điệp chính:** tên nhánh là **metadata giúp chọn và theo dõi phiên bản**; nó không được dùng thay cho version ID của bản dựng.

## 2. Hiểu ba định danh dễ bị đánh đồng

| Thuộc tính | Câu hỏi trả lời | Ví dụ | Điều cần lưu ý |
|---|---|---|---|
| **Pacticipant** | Đây là ứng dụng nào? | `order-service` | Tên phải thống nhất giữa consumer test, provider test và Broker |
| **Version** | Đây là bản dựng chính xác nào? | `c0ffee1234abcd` | Nên là commit SHA đầy đủ hoặc build ID bất biến, không dùng `latest` |
| **Branch** | Phiên bản này được xây từ dòng phát triển nào? | `main`, `feature/reservation` | Có thể chứa dấu `/`, có thể bị đổi tên/xóa và có nhiều version |
| **Environment/deployment** | Phiên bản nào thực sự đã chạy ở đâu? | `production` đang có provider P12 | Không suy ra từ tên branch `main` |

### Version không phải branch

Ví dụ hai lần commit trên `main`:

~~~text
order-service:
  version C1 = 27a2b6e..., branch main
  version C2 = 9f3420a..., branch main
~~~

Hai version **khác nhau** vẫn cùng thuộc một branch. Nếu publish cả hai bằng `--consumer-app-version main`, bạn đã làm mất khả năng phân biệt những bản dựng khác nhau. Cách đúng là gắn **version = commit SHA**, và **branch = main** bằng trường metadata riêng.

### Branch không phải environment

~~~text
inventory-service:
  version P17, branch main, hiện deployed production
  version P18, branch main, chỉ mới build, chưa deploy
~~~

Không thể vì P18 gắn branch `main` mà kết luận production đang chạy P18. `record-deployment` (hoặc workflow ghi nhận môi trường tương đương theo phiên bản Broker/CLI) phải phản ánh **thực tế rollout**. Branch giúp lựa chọn pact để xác minh; environment giúp quyết định deploy dựa trên các phiên bản hiện diện ở đích.

### Version thuộc pacticipant, không thuộc riêng một file Pact

Một consumer version có thể có nhiều pact với nhiều provider. Cùng commit `C2` của `order-service` có thể publish:

~~~text
order-service C2, branch feature/reservation
  ├── pact với inventory-service
  └── pact với pricing-service
~~~

Branch gắn với **phiên bản của pacticipant** trong mô hình Broker; không nên xem mỗi cặp consumer/provider là một Git branch độc lập phải đặt tên khác nhau nếu chúng được build từ cùng một commit.

## 3. Dữ liệu đi qua Pact Broker như thế nào?

Một workflow consumer-driven Pact trong Java/Spring:

~~~mermaid
flowchart TD
    A["Consumer Git commit + branch"] --> B["JUnit Pact consumer test"]
    B --> C["Sinh pact JSON"]
    C --> D["Publish pact với consumer version + branch"]
    D --> E["Pact Broker"]
    E --> F["Provider chọn pact bằng branch/version selectors"]
    G["Provider Git commit + branch"] --> H["Spring Boot provider verification"]
    F --> H
    H --> I["Publish verification với provider version + branch"]
    I --> E
    E --> J["Compatibility matrix và can-i-deploy"]
    J --> K["Release gate; record deployment sau deploy thành công"]
~~~

Cần phân biệt hai đường ghi metadata:

1. **Consumer CI → Broker:** publish pact với **consumer version** và **consumer branch**.
2. **Provider CI → Broker:** publish **verification result** với **provider version** và **provider branch**.

Branch của consumer **không được sao chép máy móc** vào trường branch của provider. Hai repository có thể đặt tên khác nhau, build ở thời điểm khác nhau hoặc hoàn toàn không dùng chung chiến lược Git branch.

## 4. Bước 1 — tạo Pact từ đúng consumer version

Ví dụ `order-service` sử dụng Spring `RestClient` gọi `GET /v1/inventory/SKU-42`. Trong Pact JVM, interaction có thể như sau:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact inventoryAvailable(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("a request for SKU-42 inventory")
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

Đây là Pact DSL minh họa; project thật cần dependencies/import đúng phiên bản, Pact JUnit extension và một test gọi **HTTP client thật** vào Pact Mock Server, rồi assert dữ liệu client đã đọc. Không chạy consumer test hoặc không sinh pact artifact thì `publish` không thể tự tạo hợp đồng chính xác chỉ từ tên nhánh.

**Thời điểm lấy version/branch** phải là bản code thực sự chạy test:

~~~text
Commit dùng để checkout/build: c0ffee1234abcd
Branch của commit/build:      feature/reservation
Pact file sinh từ commit đó:  order-service--inventory-service.json
~~~

Nếu pipeline checkout commit C1 nhưng biến môi trường `GIT_SHA` lại trỏ C2, kết quả publish sẽ bị gắn sai version. Trước khi xuất bản, cần kiểm tra metadata của runner tương ứng chính xác với code đã build.

## 5. Bước 2 — publish pact và khai báo consumer branch

Với Pact Broker CLI tương thích, quy trình publish thường dùng:

~~~bash
# Ví dụ shell Bash trong CI, không phải lệnh đã được thực thi.
# Các biến GIT_SHA/CI_BRANCH/Pact Broker URL phải do pipeline đặt đúng.
pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch "$CI_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Các thành phần:

- `./target/pacts`: thư mục pact artifacts **đã sinh từ consumer tests**; đường dẫn thực tế tùy Maven/Gradle và cấu hình dự án.
- `--consumer-app-version`: phiên bản consumer bất biến, ví dụ commit SHA.
- `--branch`: tên nhánh của **consumer version** đang được publish.
- `--broker-base-url`: URL Broker hoặc endpoint nền tảng tương thích, được CI cấu hình.

CLI có thể nhận authentication token bằng biến môi trường/option phù hợp; không hard-code token trong YAML, shell script được commit hay pact file. Các option cụ thể phải khớp với **phiên bản Pact Broker CLI** đang sử dụng, đặc biệt ở những pipeline còn dùng cách gắn tag cũ.

### Ví dụ dữ liệu đúng sau khi publish

~~~text
Pacticipant: order-service
Version:     c0ffee1234abcd
Branch:      feature/reservation
Provider:    inventory-service
Pact:        GET /v1/inventory/SKU-42
~~~

Một lần publish khác từ `main`:

~~~text
Pacticipant: order-service
Version:     d00df00d2345
Branch:      main
Provider:    inventory-service
Pact:        GET /v1/inventory/SKU-42
~~~

Chúng có thể có cùng interaction nhưng vẫn là **hai consumer versions** khác nhau. Broker có thể tối ưu lưu pact content trùng nhau; không vì nội dung trùng mà được gộp version thành một ID chung.

### Không có `--branch` thì điều gì xảy ra?

Khi không gửi branch metadata, Broker có thể lưu được pact/version nhưng không có đủ dữ liệu để coi version đó thuộc một nhánh cụ thể theo workflow branch-aware. Khi đó các selector như `matchingBranch` hoặc `mainBranch` có thể không chọn được điều bạn mong đợi.

Không nên cố đoán branch từ hậu tố của version string hoặc tên pact file. Hãy **công bố branch một cách tường minh**, đồng nhất với Git checkout trên runner.

## 6. Lấy branch từ CI sao cho không nhầm

Với Git, một số tình huống khác nhau:

| Tình huống | Branch muốn ghi cho pact/version | Rủi ro |
|---|---|---|
| Push trên `main` | `main` | CI dùng tên environment thay branch |
| Push trên `feature/reservation` | `feature/reservation` | Runner ở detached HEAD và lệnh hỏi branch trả `HEAD` |
| Pull request từ feature vào main | **Source/head branch** nếu build source code của feature | Dùng target/base branch `main` rồi publish nhầm |
| Build merge commit tạm cho PR | Branch phải phản ánh chính sách của nhóm với **commit thực sự được test** | Gắn source branch nhưng version là merge commit không nằm trên source branch |
| Tag release | Branch gốc theo quy ước có nguồn xác thực; tag giữ vai trò tag/release | Lấy tag name làm branch |
| Scheduled job dùng commit cố định | Branch metadata phải có cơ sở từ checkout/event | Dùng biến rỗng hoặc `detached` làm branch thật |

### Vấn đề detached HEAD

Nhiều CI checkout một commit SHA, không checkout symbolic branch:

~~~bash
git rev-parse --abbrev-ref HEAD
~~~

Lệnh này có thể trả `HEAD`. Vì vậy, **không nên** mặc định giá trị trên là branch chính xác. Pipeline cần lấy source branch từ biến đáng tin của hệ thống CI và hiểu rõ đang build commit nào. Các biến môi trường GitHub Actions, GitLab CI, Jenkins hoặc hệ thống khác không có cùng tên.

### Ví dụ GitHub Actions theo hai ngữ cảnh

GitHub Actions có thể cung cấp:

~~~text
Push:
  GITHUB_REF_NAME = feature/reservation
  GITHUB_HEAD_REF = (rỗng)

Pull request:
  GITHUB_HEAD_REF = feature/reservation
  GITHUB_BASE_REF = main
~~~

Đây là minh họa ngữ nghĩa của event variables, không phải giá trị từ một runner đang chạy. Với PR, `GITHUB_REF_NAME` có thể biểu diễn ref của PR chứ không phải source branch. Do đó, một lựa chọn tham khảo trong Bash:

~~~bash
CI_BRANCH="$GITHUB_HEAD_REF"
if [ -z "$CI_BRANCH" ]; then
  CI_BRANCH="$GITHUB_REF_NAME"
fi
~~~

**Quan trọng:** GitHub Actions có thể checkout merge ref của PR theo mặc định. Nếu `GIT_SHA` là merge commit tạm nhưng `CI_BRANCH` là head branch, hai metadata có thể không phản ánh cùng một commit trên source branch. Cần quyết định rõ chính sách:

1. Checkout **source commit** và publish pact mang source version + source branch; hoặc
2. Build merge commit để kiểm tra tích hợp, nhưng **không âm thầm** publish nó như version của source branch nếu quy tắc tổ chức không thừa nhận điều đó; hoặc
3. Áp dụng một quy trình version/ref chuyên biệt cho PR merge builds đã được nhóm thống nhất.

Không dùng cách thay tên branch bằng `main` để tránh xử lý trường hợp PR; nó khiến pact chưa merge bị thể hiện như phiên bản consumer chính.

## 7. Tên nhánh có dấu gạch chéo, ký tự đặc biệt và quy tắc đặt tên

Tên branch Git thường có dấu `/`:

~~~text
main
develop
feature/reservation
bugfix/inventory-quantity
release/2026-12
~~~

Không cần đổi `feature/reservation` thành `feature-reservation` nếu Broker/CLI và pipeline hỗ trợ tên gốc. Khi viết shell, **quote** biến:

~~~bash
--branch "$CI_BRANCH"
~~~

Tránh ghép branch trực tiếp vào URL hoặc tên file mà không encode/escape phù hợp; slash có ý nghĩa đường dẫn và ký tự đặc biệt có thể thay đổi cách parse.

Nhóm nên thống nhất:

- Dùng đúng case: `Main` và `main` không nhất thiết được coi như nhau.
- Không thêm tiền tố `refs/heads/` vào metadata nếu quy ước branch chỉ dùng `main`.
- Không dùng tên environment (`production`, `staging`) làm branch nếu không phải tên Git branch thật.
- Không dùng `unknown`, `HEAD` hoặc chuỗi rỗng một cách lặng lẽ khi CI không xác định được branch.
- Ghi rõ quy tắc với fork/PR hoặc repo dùng trunk-based development.

## 8. Bước 3 — provider chọn pact nào để verify?

Provider `inventory-service` có thể nhận pact từ nhiều consumer branches. Trước khi chạy test, verifier cần **chọn đúng tập hợp tương tác**.

Một số ý tưởng selector thường gặp trong Pact Broker:

| Selector | Ý nghĩa khái niệm | Khi nào hữu ích |
|---|---|---|
| **Main branch** | Chọn pact từ main branch của từng consumer liên quan | Bảo vệ đường phát triển ổn định |
| **Matching branch** | Chọn pact từ consumer branch có tên khớp provider branch đang verify, khi có | Phối hợp thay đổi trên branch cùng tên ở hai repository |
| **Deployed or released** | Chọn các consumer versions đang deployed hoặc released theo dữ liệu Broker | Bảo vệ các consumer đang thực sự được sử dụng |
| **Explicit branch** | Chọn một branch cụ thể theo chính sách | Pilot hoặc nhóm có quy tắc branch riêng |

Trong những phiên bản Pact Broker hỗ trợ *consumer version selectors*, cấu hình khái niệm có thể có các key như:

~~~json
[
  { "mainBranch": true },
  { "matchingBranch": true },
  { "deployedOrReleased": true }
]
~~~

Đây là **mẫu JSON minh họa về ý định lựa chọn**, không phải yêu cầu copy cả mảng vào mọi file cấu hình Pact JVM. Cách khai báo bằng annotation, JVM system properties, Maven/Gradle plugin hoặc API thay đổi theo phiên bản; trường `matchingBranch` còn cần biết provider branch hiện tại.

### Tại sao tên nhánh provider cũng quan trọng cho selection?

Giả sử:

~~~text
Consumer order-service:
  C10 trên feature/reservation

Provider inventory-service:
  P20 trên feature/reservation
~~~

Nếu provider verification dùng `matchingBranch`, thông tin provider branch hiện tại giúp selector tìm hợp đồng của consumer cùng branch. Nếu provider CI không cung cấp branch, workflow có thể chỉ chọn main branch hoặc thiếu pact feature cần xác minh.

Nhưng **cùng tên branch không tạo ra tính tương thích**. Nó chỉ giúp **chọn ứng viên** để test. Phải chạy verification và publish kết quả của P20 với C10 để biết chúng có phù hợp hay không.

### Khi hai repository không dùng cùng tên branch

Ví dụ consumer dùng `feature/cart-reservation`, provider dùng `feat/stock-api`. `matchingBranch` sẽ không tự suy ra chúng liên quan. Nhóm cần:

- Một quy tắc branch phối hợp chung khi có nhu cầu; hoặc
- Chọn explicit consumer branch trong pipeline thử nghiệm; hoặc
- Giữ fallback main/deployed consumers và chạy test tích hợp cần thiết với hai version cụ thể.

Không sửa tên branch giả trong Pact Broker chỉ để làm một selector có vẻ chạy được. Cần ghi đúng branch và điều chỉnh **selection policy**.

## 9. Bước 4 — chạy provider verification cho đúng code provider

Trong Spring Boot + Pact JVM/JUnit 5, một khung provider test:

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
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là **khung mã minh họa**: cần thêm imports, dependencies, cấu hình Broker URL/auth, consumer selectors và lớp `InventoryFixture` thuộc project. Cần dùng chính cơ chế chọn Pact mà phiên bản Pact JVM hiện tại hỗ trợ.

Workflow thực tế:

1. Checkout **provider commit P20** từ branch đã xác định.
2. Khởi chạy Spring provider test ở cổng ngẫu nhiên; chuẩn bị test database.
3. Pact verifier chọn những pact liên quan qua selectors.
4. `@State` tạo dữ liệu mà interaction cần.
5. `verifyInteraction()` gửi request đến provider thật và đối chiếu status/header/body.
6. Test thất bại nếu có mismatch cần báo; không nuốt exception.
7. Nếu workflow sử dụng Broker, publish verification kèm provider version và provider branch của **P20**.

**Không dùng Pact Broker như Mock Server của provider verification:** Broker lưu hợp đồng và kết quả. Bài verification phải thực sự gửi request đến `inventory-service` đang được kiểm tra.

## 10. Bước 5 — gắn provider branch khi publish verification result

Tại bước này, tên branch phải là **branch của provider**, không phải của consumer.

Trong những phiên bản Pact JVM hỗ trợ system properties tương ứng, các thuộc tính thường được dùng để công bố verification results:

~~~text
pact.provider.version      = commit SHA/build version của provider
pact.provider.branch       = branch của provider version
pact.verifier.publishResults = true
~~~

Ví dụ minh họa cách truyền tới JVM test qua Maven (cần xác nhận Surefire/Failsafe và Pact JVM version đang dùng):

~~~bash
# Ví dụ Bash/CI: các biến đã được cấp từ checkout provider.
PROVIDER_VERSION="b4c20de5678"
PROVIDER_BRANCH="feature/reservation"

mvn test \
  -Dtest=InventoryProviderPactTest \
  -Dpact.provider.version="$PROVIDER_VERSION" \
  -Dpact.provider.branch="$PROVIDER_BRANCH" \
  -Dpact.verifier.publishResults=true
~~~

Điểm cần làm rõ:

- `pact.provider.version` xác định **bản dựng provider được verify**.
- `pact.provider.branch` gắn branch với **provider version**, không thay tên consumer branch.
- `pact.verifier.publishResults=true` yêu cầu publish verification qua khả năng Broker integration, nếu cấu hình và quyền cho phép.
- Broker URL, authentication và selector cần được cấu hình ở test/CI; ví dụ không đưa credential.

**Cú pháp có tính phụ thuộc phiên bản:** tên thuộc tính/khả năng publish branch có thể khác giữa Pact JVM modules và phiên bản cũ; lệnh mẫu chỉ minh họa luồng, không phải cam kết tương thích với mọi build. Với Gradle, phải truyền thuộc tính vào **JVM thực thi test task**, không đơn giản cho rằng mọi `-D` gắn vào lệnh Gradle tự động được chuyển tới test worker. Hãy kiểm tra cấu hình build đang dùng.

### Điều gì xảy ra nếu không publish verification?

JUnit có thể báo PASS trên máy hoặc CI, nhưng Broker **không biết** P20 đã xác minh pact C10. Không được diễn giải việc test local PASS thành một ô PASS trong compatibility matrix khi chưa publish được kết quả gắn version.

### Điều gì xảy ra nếu quên provider branch?

Broker có thể nhận kết quả với provider version, nhưng các workflow branch-aware hoặc `matchingBranch` sẽ thiếu thông tin về provider branch (hoặc phụ thuộc vào metadata đã được ghi ở bước khác). Điều này khác với việc Pact verification về HTTP thất bại; nó là **lỗi metadata khiến selection/compatibility khó tin cậy**.

### Đừng tạo provider version mới cho mỗi lần chạy lại cùng artifact

Nếu build của P20 được chạy lại mà code/artifact không đổi, sử dụng version bất biến đại diện P20 có thể giúp kết quả được gắn đúng bản dựng. Ngược lại, nếu dependency hoặc cấu hình đóng gói làm artifact thay đổi ngoài commit SHA, chính sách version phải định danh đúng artifact được kiểm thử (ví dụ build ID/digest). Không chọn version chỉ vì một chuỗi trông giống SHA; phải tương ứng với bản chạy thật.

## 11. Minh họa cả hai branch trong cùng một lượt CI

Một sơ đồ dữ liệu:

~~~text
Consumer repository: order-service
  Git branch: feature/reservation
  Commit:     C10
  Published:
    consumer=order-service
    version=C10
    branch=feature/reservation
    pact=order-service--inventory-service

Provider repository: inventory-service
  Git branch: feature/reservation
  Commit:     P20
  Selected:   consumer Pact C10
  Verified:   PASS
  Published:
    provider=inventory-service
    version=P20
    branch=feature/reservation
    result(C10,P20)=PASS
~~~

Điểm cần nhớ: **C10 và P20 là hai version IDs độc lập**. Tên branch trùng nhau chỉ biểu diễn quan hệ phát triển; chúng không biến hai commit thành “một version chung”.

Nếu ngày mai provider build P21 trên cùng branch, cần một verification mới cho P21 và những pact liên quan. Kết quả PASS của P20 **không tự động** chuyển thành PASS cho P21 nếu chưa có quy trình xác minh/xác định tương thích phù hợp.

## 12. Một ma trận ví dụ khi có nhiều branch

Giả sử:

- Consumer C1 trên `main` cần `sku` và `quantity`.
- Consumer C2 trên `feature/reservation` cần thêm `available`.
- Provider P1 trên `main` chỉ trả `sku` và `quantity`.
- Provider P2 trên `feature/reservation` có thêm `available`.

Kết quả minh họa:

| Consumer | Provider P1 (main) | Provider P2 (feature/reservation) |
|---|---|---|
| C1 (main) | PASS | PASS |
| C2 (feature/reservation) | FAIL | PASS |

Những ô này là **kịch bản giả định** sau khi đã chạy provider verification trên các cặp cần thiết, không phải điều Broker tự suy ra chỉ từ branch. Ý nghĩa:

1. C2 chưa nên triển khai vào môi trường vẫn dùng P1 nếu consumer thật phụ thuộc `available`.
2. P2 có thể đáp ứng C2, nhưng cần thêm những điều kiện tương thích khác trước khi rollout.
3. Khi P2 định thay P1 ở production, provider cần kiểm tra các consumer **đang triển khai**, không chỉ C2 đang làm tính năng mới.
4. Khi C2 merge vào `main`, consumer version mới trên `main` phải được publish theo branch thực tế; không tự sửa lịch sử C2 thành “đã sinh từ main” nếu không có bản build tương ứng.

### Mismatch là bằng chứng chứ không phải lỗi của branch

Ví dụ provider P1 trả `404` khi C2 đòi `200`. Branch metadata chỉ giúp biết **C2 đến từ feature branch** và P1 là phiên bản hiện tại. Mismatch HTTP vẫn cần được xử lý bằng cập nhật provider, điều chỉnh consumer expectation hợp lệ hoặc kế hoạch triển khai phối hợp.

## 13. Consumer version selectors: chọn đủ nhưng không chọn bừa

Lựa chọn pact là bước quyết định **phạm vi bằng chứng**. Những chiến lược phổ biến:

| Provider CI đang chạy | Lựa chọn nên cân nhắc | Rủi ro nếu thiếu |
|---|---|---|
| Build trên `main` | Consumer main branches và consumers đang deployed/released phù hợp | Làm gãy consumer production nhưng test vẫn xanh |
| Build trên feature branch | Matching branch khi có + main/deployed fallback | Chỉ kiểm feature pact, quên consumer hiện hữu |
| Release candidate | Những consumer versions đang deployed và sắp triển khai theo chính sách | Xác minh một pact cũ rồi tự tin deploy |
| Hotfix provider | Consumer production hiện dùng + các contracts liên quan | Hotfix phá nhánh đang chạy |
| Provider mới chưa có consumer | Xác định rõ chưa có pact nào, không coi “0 tests” là PASS đầy đủ | Build xanh giả vì không có interaction |

### `mainBranch` không đồng nghĩa `main` hard-coded cho mọi repository

Một consumer có thể dùng `master`, `trunk` hoặc branch chính khác. Selector `mainBranch` dựa vào cách Broker hiểu branch chính của pacticipant theo metadata/cấu hình tương ứng. **Đừng mặc định** mọi service đều có branch tên đúng `main`.

### `matchingBranch` cần metadata provider branch chính xác

Nếu provider build trên `feature/reservation` nhưng publish/verify với `pact.provider.branch=main`, selector có thể tìm nhầm pact của consumer. Đây là lỗi metadata, không nhất thiết là một bug ở Spring controller.

### Deployed/released là bổ sung quan trọng

Consumer đã deploy có thể là C1 trên một commit của branch `main` trong khi branch hiện tại đã đi tới C2. Chọn chỉ “latest on main” chưa chắc bảo vệ đúng C1 đang chạy. Broker cần có deployment/release records đáng tin và selector phù hợp để kiểm tra những consumer versions thực tế đang ảnh hưởng provider.

## 14. Pending pacts và WIP pacts không thay thế branch metadata

Một số workflow Pact Broker hỗ trợ khái niệm **pending** và **work-in-progress (WIP) pacts** giúp phối hợp thay đổi giữa các nhóm.

Ở mức khái niệm:

- **Pending pact:** trạng thái cho phép diễn giải việc một contract mới chưa được provider hỗ trợ theo workflow, tránh khóa cứng mọi thay đổi consumer chưa tích hợp ngay lập tức; test vẫn có thể ghi nhận **mismatch**.
- **WIP pacts:** cơ chế giúp provider bổ sung những pact liên quan mới theo chính sách, thay vì chỉ kiểm tra các pact được chỉ định tường minh.

Điều cực kỳ quan trọng:

1. **Một mismatch không trở thành compatible chỉ vì pending.** Pending ảnh hưởng cách báo/trả kết quả build theo chính sách; nó không biến FAIL thành bằng chứng provider tương thích.
2. **WIP không sửa được version/branch sai.** Nó dựa trên metadata và quy tắc chọn pact.
3. **Can-i-deploy cần kết quả tương thích đủ tin cậy.** Không suy từ job xanh nhờ pending rằng deployment chắc chắn an toàn.
4. Cấu hình pending/WIP, khả năng theo branch và cách xử lý build status tùy phiên bản Pact Broker/JVM; không tự áp dụng mọi ví dụ cho một pipeline chưa kiểm tra.

Sử dụng chúng như công cụ phối hợp thay đổi, **không** như cách bỏ qua verification failures hoặc công khai một pact chưa được provider hỗ trợ.

## 15. Branch, tag và deployment: ba dạng metadata khác nhau

Hệ sinh thái Pact Broker từng sử dụng **tags** cho nhiều workflow; các cách làm hiện đại có branch metadata và environment/deployment records rõ ràng hơn.

| Metadata | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| Branch | Version được phát triển trên nhánh nào? | `feature/reservation` |
| Tag | Nhãn do quy trình gắn với version, có thể là quy ước lịch sử | `release-candidate` |
| Deployment record | Version nào đã được triển khai tới environment nào? | C10 deployed staging |
| Release record | Version nào được phát hành theo mô hình release đang dùng? | `mobile-api` v2 released |

Không gán nhãn `prod` cho một version rồi mặc định coi đó là dữ liệu triển khai chính xác nếu quy trình đã chuyển sang environment records. Khi dùng `can-i-deploy --to-environment production`, dữ liệu environment có vai trò riêng. Tùy CLI/Broker version, cách cấu hình tags và branch có thể tương tác khác nhau; tránh sao chép cờ `--tag` của tutorial cũ thay cho `--branch` mà không hiểu hậu quả.

### Branch đổi tên

Khi nhóm đổi `master` thành `main`, những version cũ vẫn từng được publish từ `master`. Cần xác nhận metadata/cấu hình main branch, selectors và pipeline mới. Không sửa tay lịch sử version nhằm xóa bỏ mọi dấu vết branch cũ nếu việc đó khiến audit, reproduction hoặc khả năng chọn pact không chính xác.

### Branch bị xóa sau merge

Việc xóa Git branch không đồng nghĩa mọi pact hoặc verification records tương ứng phải bị xóa ngay. Các version đã publish có thể còn cần cho audit hoặc tương thích với một build đã được release. Chính sách cleanup/retention phải xem xét vòng đời phiên bản, không chỉ sự tồn tại của tên nhánh trên Git.

## 16. Ghi nhận deployment đúng thời điểm

Branch metadata giúp xác định nguồn version, còn **triển khai** là sự kiện riêng:

~~~text
Consumer C10
  branch feature/reservation
  pact published: YES
  deployed production: NO

Consumer C11
  branch main
  pact published: YES
  deployed production: YES
~~~

Nếu provider P20 muốn deploy production, phải cân nhắc consumer C11 đang chạy. Chỉ verify C10 vì matching branch có thể bỏ sót rủi ro đối với C11.

Ví dụ luồng CLI tham khảo:

~~~bash
# Kiểm tra TRƯỚC deployment, với version thực sẽ được triển khai.
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"

# Chỉ sau khi rollout thực sự thành công:
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Lệnh chỉ minh họa cấu trúc workflow Pact Broker CLI; chưa chạy và cần phiên bản/credentials thực tế. Không gọi `record-deployment` trước rollout; không tự động xem mọi version trên `main` là đang deployed. Nếu có canary/blue-green hoặc nhiều versions cùng chạy, dữ liệu deployment cần phản ánh mô hình thực tế.

## 17. Ví dụ pipeline consumer theo thứ tự đúng

Giả sử CI consumer dùng Java 21 và Maven, có Pact JVM consumer tests. Các bước logic:

~~~text
1. Checkout đúng commit C10 và xác định source branch Bc.
2. Chạy consumer Pact tests với Mock Server.
3. Xác nhận tests thực sự chạy và pact artifacts được sinh.
4. Lấy version C10 bất biến từ checkout/build.
5. Publish pact: consumer version C10 + branch Bc.
6. Lưu/log metadata không nhạy cảm: consumer, C10, Bc, Broker URL.
7. Khi đủ verification result cho các counterparts liên quan,
   release CI mới dùng can-i-deploy trước deployment.
~~~

Một ví dụ Bash mang tính định hướng:

~~~bash
set -eu

# CI_BRANCH và GIT_SHA được lấy từ sự kiện/checkout đúng,
# không tự đoán từ HEAD khi runner ở detached mode.
: "$CI_BRANCH"
: "$GIT_SHA"
: "$PACT_BROKER_BASE_URL"

mvn test

pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch "$CI_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây **không phải shell script đã thực thi** và không bảo đảm chính xác đường dẫn pact cho mọi dự án. Cần kiểm tra tập test thực sự gồm consumer Pact tests, không chỉ unit tests khác. Các biến trên là placeholders; `: "$VAR"` chỉ kiểm tra biến được set trong Bash cùng `set -u`, chưa xác minh giá trị branch không rỗng hoặc không phải `HEAD`. Trong pipeline thật hãy có bước validation riêng trước khi publish.

### Tránh publish khi test thất bại

Khi consumer test không khớp request hoặc client đọc response sai, artifact có thể chưa hoàn chỉnh hoặc không đại diện cho code hiện tại. Publish pact từ một lần chạy cũ chỉ vì thư mục còn JSON sẽ tạo bằng chứng sai. Phải bảo đảm **test của build này pass và artifact thuộc build này**.

## 18. Ví dụ pipeline provider theo thứ tự đúng

~~~text
1. Checkout đúng provider commit P20 và xác định provider branch Bp.
2. Khởi động test dependencies, Spring provider thật và fixture cô lập.
3. Chọn pact liên quan bằng main/matching/deployed selectors.
4. Kiểm tra có tương tác cần verify; không lấy "0 interactions" làm đủ.
5. Chạy JUnit 5 @TestTemplate + verifyInteraction().
6. Publish verification result với provider version P20 + branch Bp.
7. Đọc mismatches theo từng interaction.
8. Trước deploy, dùng can-i-deploy với môi trường đích.
9. Sau rollout thành công, record-deployment.
~~~

Trong Java/Spring, có hai lớp metadata:

- Pact provider test dùng `@Provider("inventory-service")` để xác định pacticipant và `@PactBroker`/cấu hình selectors để lấy hợp đồng.
- CI/JVM property dùng **provider version** và **provider branch** để công bố bằng chứng đúng phiên bản.

Không gắn branch bằng cách đổi `@Provider("inventory-service")` thành `@Provider("inventory-service-feature")`. Làm vậy tạo ra **pacticipant khác**, không phải branch của cùng service. Tên provider phải ổn định qua các branch.

### Đừng publish trên local mà dùng nhầm metadata CI

Nếu developer chạy lại Pact verification trên máy cá nhân, cần quyết định có publish hay chỉ chạy local. Publish một result mang `PROVIDER_VERSION` của CI nhưng thực tế chạy trên working tree có thay đổi chưa commit sẽ gắn kết quả với bản dựng không được kiểm tra. Với bài local development, có thể tắt publish results; CI chỉ publish sau khi checkout/build version xác định.

## 19. Sự cố thường gặp khi gắn tên nhánh

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| Consumer Pact đã publish nhưng matching branch không thấy | Thiếu hoặc sai consumer branch | Xác minh `--branch` và source Git branch thực |
| Provider không chọn Pact feature | Chưa truyền provider branch hoặc branch names không khớp | Kiểm tra selector/pacticipant/provider branch, cân nhắc explicit selector |
| Broker hiển thị version `main` lặp lại | Dùng branch name thay version ID | Dùng commit SHA/build ID bất biến |
| Pact của PR bị đưa vào main trước merge | Lấy `GITHUB_BASE_REF` làm branch của source | Phân biệt source/head và target/base |
| Branch hiển thị `HEAD` | CI ở detached HEAD | Dùng metadata của CI event, kiểm tra checkout commit |
| Provider verification PASS nhưng Broker chưa có result | Tắt publish hoặc thiếu auth/version | Kiểm tra `pact.verifier.publishResults`, provider version và Broker access |
| Result gắn nhầm branch main | Dùng consumer branch hoặc default main ở provider CI | Lấy branch từ **provider repository** |
| `can-i-deploy` không có dữ liệu | Version/deployment metadata thiếu; selected pact không được verify | Kiểm tra matrix, publish và record-deployment |
| Build provider xanh nhưng một interaction fail | Pending có thể ảnh hưởng build status | Kiểm tra verification outcome và policy, không suy xanh là compatible |
| Chỉ kiểm pact mới nhất trên main | Bỏ sót consumer đang chạy version cũ | Dùng deployed/released selectors phù hợp |
| Đổi `master` → `main` làm selection lệch | Main branch metadata và CI không đồng bộ | Cập nhật chính sách branch và selectors |
| Cùng version được publish từ hai code khác nhau | Version không bất biến hoặc build artifact bị thay | Sửa chính sách identity trước khi tin matrix |
| Version có branch nhưng không có kết quả verification | Provider chưa chạy hoặc chưa publish | Đừng biến trạng thái thiếu bằng chứng thành PASS |

## 20. Một lỗi quan trọng: ghép consumer branch vào provider verification

Giả sử:

~~~text
order-service:
  consumer branch = feature/cart-ui
  consumer version = C30

inventory-service:
  provider branch = bugfix/stock-check
  provider version = P40
~~~

Provider CI tải pact C30 vì có công việc phối hợp. Nếu nó publish verification với:

~~~text
pact.provider.branch = feature/cart-ui
~~~

thì Broker sẽ gắn **provider version P40** vào nhánh **không tồn tại hoặc không đúng** của repository provider. Khi những lần verify khác dựa trên matching branch, hệ thống có thể chọn pact sai.

Giá trị đúng:

~~~text
pact.provider.branch = bugfix/stock-check
~~~

**Đừng nhầm “branch của pact tôi đang verify” với “branch của code provider tạo ra kết quả verification”.** Một provider verification có thể kiểm tra pact từ nhiều consumer branches nhưng vẫn chỉ có **một provider version và branch** ứng với code đang chạy.

## 21. Khi merge và phát hành: không đổi metadata lịch sử tùy tiện

Ví dụ workflow:

~~~text
Consumer:
  C10, branch feature/reservation -> Pact mới yêu cầu available
  C11, branch main, sau merge     -> Pact được build lại từ main

Provider:
  P20, branch feature/reservation -> PASS với C10
  P21, branch main, sau merge     -> cần bằng chứng tương thích tương ứng
~~~

Không nên:

- Đổi branch của C10 thành `main` sau merge chỉ để “dọn lịch sử”.
- Giả định PASS(C10,P20) tự suy ra PASS(C11,P21) vì tên branch đều đã chuyển sang main.
- Publish C11 và P21 bằng cùng một version string chung `release-1` khi đây là **hai pacticipants** có vòng đời riêng.
- Ghi nhận P21 deployed production ngay khi merge PR.

Nên:

1. Build và publish version mới đúng từ branch/commit sau merge.
2. Chạy provider verification theo selection policy mới và ghi kết quả.
3. Hỏi `can-i-deploy` cho các version và environment liên quan.
4. Ghi nhận deployment sau khi rollout thực sự hoàn tất.

Điều này tạo lịch sử có thể kiểm toán: thay đổi nào đến từ nhánh nào, được kiểm trên provider version nào và thực sự deploy vào đâu.

## 22. Liên hệ PactFlow và Spring Cloud Contract

**PactFlow:** là nền tảng thương mại có workflow tương thích với hệ sinh thái Pact và khả năng mở rộng như bi-directional contract testing theo sản phẩm/gói. Khi làm consumer-driven Pact, các khái niệm **consumer/provider version, branch metadata, verification result và quyết định deploy** vẫn quan trọng. Đừng suy một nền tảng managed tự biết Git branch của mọi build nếu pipeline không truyền đúng thông tin.

**Spring Cloud Contract:** có cách định nghĩa/sinh provider tests và consumer stubs riêng; không tự biến kết quả build SCC thành Pact Broker verification result chỉ vì hai công cụ cùng được gọi là contract testing. Nếu tổ chức kết hợp SCC với Pact Broker/PactFlow theo một workflow hỗ trợ, cần làm rõ:

- Artifact hợp đồng nào đang được publish?
- Version và branch thuộc service nào?
- Bằng chứng provider test nào được công bố theo định dạng nền tảng hỗ trợ?
- Release gate lấy version/branch/deployment metadata ở đâu?

Không dùng cùng một tên branch để thay thế mối liên hệ giữa hai loại artifact khi chưa có cơ chế liên kết chính thức trong workflow.

## 23. Bài tập: xác định branch đúng cho mỗi kết quả

Giả sử tổ chức có:

~~~text
order-service repository
  branch feature/cart-reservation
  commit C100
  pact: GET /v1/inventory/{sku}

inventory-service repository
  branch feature/stock-availability
  commit P200
  provider test: Pact JVM JUnit 5

production:
  order-service C090 (đã deploy)
  inventory-service P190 (đã deploy)
~~~

Các yêu cầu:

1. Xác định `consumer-app-version` và `--branch` khi publish Pact của C100.
2. Xác định `pact.provider.version` và `pact.provider.branch` khi publish verification của P200.
3. Giải thích tại sao `matchingBranch` sẽ **không tự động chọn** C100 từ P200 khi hai branch names khác nhau.
4. Đề xuất cách chọn hợp đồng C100 có chủ đích cho đợt pilot mà **không đổi metadata branch giả**.
5. Chọn thêm những pact cần bảo vệ trước khi P200 thay P190 ở production.
6. Trình bày khi nào chạy `can-i-deploy` và khi nào gọi `record-deployment`.
7. Cho tình huống Pact C100 có matcher type cho `quantity` với example 5; provider trả integer 4. Phân biệt mismatch hợp đồng với assertion consumer hay invariant nghiệp vụ.
8. Mô tả một lỗi do PR CI ở detached HEAD và cách pipeline phải xử lý.
9. Giả sử developer verify local code chưa commit nhưng publish dưới P200; chỉ ra vì sao kết quả đó không đáng tin.
10. Giải thích vì sao P200 PASS với C100 chưa tự chứng minh P200 tương thích với C090 đang deployed.

### Gợi ý đáp án cho câu 1 và câu 2

~~~text
Consumer publish:
  pacticipant = order-service
  version     = C100
  branch      = feature/cart-reservation

Provider verification publish:
  pacticipant = inventory-service
  version     = P200
  branch      = feature/stock-availability
~~~

**Không cần hai branch trùng tên để publish kết quả hợp lệ.** Khả năng chọn pact và quan hệ tương thích phải được cấu hình theo thực tế; metadata không nên bị bẻ cong để phù hợp một selector duy nhất.

## 24. Checklist trước khi đưa branch-aware contract testing vào CI

- [ ] Consumer tests thật sự chạy và pact artifacts được sinh từ đúng commit.
- [ ] Consumer publish bằng **consumer version bất biến** và **consumer branch đúng**.
- [ ] Tên `consumer`/`provider` trong Pact DSL ổn định giữa các nhánh.
- [ ] PR pipeline phân biệt source branch và target branch; biết có checkout merge commit hay không.
- [ ] Không publish `HEAD`, `unknown` hoặc giá trị rỗng làm branch mà không phát hiện.
- [ ] Không dùng tên branch `main` thay cho version ID.
- [ ] Provider test chạy trên đúng Spring Boot artifact và test database độc lập.
- [ ] Provider chọn pact bằng selectors phù hợp với main/matching/deployed/released consumers.
- [ ] Provider publication gắn **provider version** và **provider branch** của repository provider.
- [ ] `verifyInteraction()` thực sự chạy với các interaction được chọn; không coi 0 tests là đủ.
- [ ] Provider verification result được publish thành công trước khi tin compatibility matrix.
- [ ] Pending/WIP được hiểu đúng; không coi mismatch là compatible chỉ vì CI job xanh.
- [ ] Không suy version trên main đồng nghĩa đang deployed production.
- [ ] Release pipeline hỏi `can-i-deploy` cho môi trường đích và version chính xác.
- [ ] Chỉ `record-deployment` sau rollout thành công, có xử lý rollback nếu cần.
- [ ] Không dùng token Broker thật trong pact file hoặc log không che thông tin nhạy cảm.
- [ ] Khi đổi tên branch hoặc đổi công cụ CI, cập nhật quy tắc mapping metadata và selectors.

## 25. Tổng kết

**Gắn tên nhánh khi công bố pact và kết quả xác minh** là bước quan trọng để Pact Broker hiểu **nguồn của các phiên bản**, hỗ trợ lựa chọn hợp đồng theo nhánh và đặt bằng chứng verification đúng vào ma trận tương thích.

Ở phía **consumer**, publish pact với `--consumer-app-version` là version bất biến và `--branch` là nhánh của consumer commit đã tạo ra pact. Ở phía **provider**, chạy `verifyInteraction()` trên ứng dụng Spring thật và publish kết quả với `pact.provider.version` cùng `pact.provider.branch` của chính bản dựng provider đang được kiểm tra. **Không trộn branch của hai repository và không dùng branch thay version.**

Branch metadata giúp chọn đúng thứ cần xác minh, nhưng không tự làm response tương thích; verification mới tạo bằng chứng, còn deployment records mới phản ánh phiên bản thực sự đang chạy. Khi kết hợp cả ba — **version bất biến, branch chính xác và trạng thái triển khai đáng tin cậy** — Pact Broker/PactFlow mới hỗ trợ CI/CD phát hiện sớm những thay đổi phá vỡ tích hợp giữa consumer và provider phát hành độc lập.
