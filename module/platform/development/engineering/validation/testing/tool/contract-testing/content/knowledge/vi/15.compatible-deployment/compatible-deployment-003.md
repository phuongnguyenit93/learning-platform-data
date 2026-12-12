# Kiểm tra consumer trước khi đưa vào một environment

## 1. Vì sao phải kiểm tra consumer trước deployment?

Giả sử `order-service` (consumer) chuẩn bị phát hành phiên bản `C120` lên `staging`. Service này gọi `inventory-service` để đọc tồn kho và `pricing-service` để tính giá. Consumer tests của C120 đã chạy xanh với Pact Mock Server, nhưng điều đó chỉ chứng minh client hoạt động theo response mẫu trong pact. Nó **chưa chứng minh** những phiên bản provider đang chạy ở staging có đáp ứng các hợp đồng đó.

Ở staging hiện có:

~~~text
inventory-service  -> P41
pricing-service    -> P18
order-service      -> C119
~~~

Consumer C120 có thể cần một field mới từ inventory hoặc một response mới từ pricing. Nếu C120 được triển khai trước khi xác minh tương thích với P41 và P18, request thực tế có thể lỗi dù consumer test vẫn PASS.

Pact Broker cung cấp lệnh **`can-i-deploy`** để pipeline hỏi liệu một pacticipant version có thể được triển khai vào một environment dựa trên các phiên bản đã được ghi nhận và kết quả verification tương ứng hay không.

Với trường hợp **đưa consumer vào environment**, câu hỏi cần trả lời là:

> Phiên bản consumer sắp triển khai có tương thích với các phiên bản provider hiện đang được ghi nhận là deployed trong environment đích không?

Đây là một bước kiểm soát trước deployment trong workflow Pact JVM, Pact Broker và Java/Spring CI/CD. Bài này tập trung vào **consumer deployment gate**, không phải toàn bộ quy trình phát hành provider.

## 2. Phân biệt version, branch và environment

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Pacticipant | Ứng dụng tham gia hợp đồng | `order-service` |
| Version | Một bản dựng cụ thể, bất biến | `c120a8f...` hoặc build ID |
| Branch | Nhánh Git tạo ra bản dựng | `main`, `feature/new-pricing` |
| Environment | Nơi một version thực sự được triển khai | `staging`, `production` |

**Branch không phải environment.** Consumer version được build từ `main` chưa chắc đã chạy production. Một version có thể được kiểm thử trên staging, sau đó được triển khai production; mỗi môi trường phải có deployment record tương ứng.

**Environment cũng không phải version.** `staging` là tên môi trường, không thể dùng làm `--version`. Nếu pipeline publish mọi build với version `latest`, Broker không thể phân biệt C120 với C121.

Nên định danh version bằng commit SHA hoặc build/artifact ID bất biến, gắn branch bằng metadata riêng, và dùng tên environment thống nhất giữa các pipeline.

## 3. Pact Broker cần dữ liệu gì để trả lời?

`can-i-deploy` không chạy consumer test, không khởi động provider và không gửi request HTTP tới staging. Nó **truy vấn dữ liệu hợp đồng và lịch sử triển khai/verification đã được publish**.

Để kiểm tra consumer C120 trước khi deploy staging, Broker cần biết:

1. Consumer pacticipant là `order-service`.
2. Consumer version chính xác là C120.
3. Các pact của C120 mô tả những provider nào và những interaction nào.
4. Phiên bản provider nào hiện được ghi nhận là deployed trong `staging`.
5. Các provider versions đó đã có kết quả verification phù hợp với pact của C120 hay chưa.
6. Metadata version/deployment/verification có thuộc cùng hệ thống Broker và đúng pacticipants không.

Ví dụ ma trận:

| Consumer version | Provider version | Environment đang dùng provider | Verification với consumer pact |
|---|---|---|---|
| C120 | inventory P41 | staging | PASS |
| C120 | pricing P18 | staging | FAIL |

Vì `pricing-service P18` chưa đáp ứng pact của C120, **không nên đưa C120 vào staging** theo chính sách gate này. Việc inventory PASS không bù cho pricing FAIL.

### Tại sao phải ghi nhận provider deployment?

Nếu Broker không biết staging đang chạy provider version nào, nó không có đủ dữ liệu để xác định phiên bản nào cần đối chiếu. Kết quả provider verification với P42 không chứng minh P41 tương thích; kết quả với P18 không chứng minh P19 tương thích.

**Bằng chứng phải gắn đúng version.** Test xanh trên một commit khác không thay thế verification cho artifact đang chạy trong environment.

## 4. Luồng dữ liệu từ publish pact đến consumer deployment

~~~mermaid
flowchart TD
    A["Consumer C120: Pact JVM tests"] --> B["Publish pact + consumer version"]
    B --> C["Pact Broker"]
    D["Provider CI: Spring Boot verification"] --> E["Verify interaction trên provider thật"]
    E --> F["Publish result với provider version"]
    F --> C
    G["Provider deployment P41/P18 vào staging"] --> H["Record deployment"]
    H --> C
    C --> I["Consumer release CI: can-i-deploy C120 to staging"]
    I --> J{"Tương thích với provider versions đang deployed?"}
    J -->|Có đủ bằng chứng PASS| K["Triển khai consumer C120"]
    J -->|FAIL hoặc thiếu bằng chứng| L["Dừng gate, điều tra"]
    K --> M["Record deployment C120 vào staging"]
    M --> C
~~~

Các bước có thứ tự:

1. Consumer CI chạy Pact tests và publish pact cho C120.
2. Provider CI xác minh pact liên quan trên provider implementation thật và publish kết quả.
3. Khi provider versions được deploy vào staging, pipeline ghi nhận deployment của từng version.
4. Consumer release pipeline hỏi `can-i-deploy` cho C120 tới staging.
5. Chỉ khi gate đạt yêu cầu, pipeline mới triển khai C120.
6. Sau khi consumer rollout thành công, pipeline ghi nhận deployment C120 vào staging.

Việc **publish pact**, **verify provider**, **record provider deployment**, **can-i-deploy consumer**, **deploy consumer** và **record consumer deployment** là các hoạt động riêng. Không thể thay thế lẫn nhau.

## 5. Bước 1 — chạy consumer tests và publish đúng version

Ví dụ consumer `order-service` sử dụng Spring `RestClient`:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("order reads available inventory")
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

Đây là đoạn Pact DSL minh họa; dự án cần cấu hình Pact JVM/JUnit 5, test gọi HTTP client thật qua Pact Mock Server và assertion trên dữ liệu client đọc. Khi test thành công, pact artifact đại diện cho kỳ vọng của consumer version đang build.

Ví dụ publish bằng Pact Broker CLI:

~~~bash
# Ví dụ Bash trong CI; các biến do pipeline cung cấp.
pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch "$GIT_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Trong đó:

- `GIT_SHA` phải định danh đúng code/artifact đã chạy consumer tests.
- `GIT_BRANCH` là branch của consumer, không phải environment đích.
- `./target/pacts` là thư mục chứa pact artifacts thực tế; tùy cấu hình Maven/Gradle.
- URL và credential phải được cấp từ CI secrets/configuration; không hard-code token vào repository.

Không publish pact cũ còn sót trong thư mục build sau khi consumer test thất bại. Hãy bảo đảm artifact thuộc **chính build C120** và test đã pass.

## 6. Bước 2 — provider verification phải có bằng chứng cho đúng provider version

Provider `inventory-service` có thể chạy Pact verification trong Spring Boot/JUnit 5:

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
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Đây là **khung mã minh họa**, cần imports, Pact JVM/JUnit 5 dependencies, Broker URL/auth/selectors và lớp `InventoryFixture` do dự án cung cấp. Provider test phải chạy trên Spring application thật và test database cô lập.

Kết quả verification cần được publish với provider version đang được kiểm tra. Ví dụ ý nghĩa metadata:

~~~text
provider pacticipant = inventory-service
provider version     = P41
provider branch      = main
verification result  = PASS/FAIL for order-service C120 pact
~~~

Nếu provider verification chỉ chạy local hoặc CI không publish kết quả, Broker không có bằng chứng tương ứng để consumer release gate dựa vào. **JUnit PASS và Broker biết PASS là hai việc khác nhau.**

Tương tự, nếu provider P42 được verify nhưng staging đang chạy P41, không thể mặc định P41 đã tương thích.

## 7. Bước 3 — ghi nhận provider versions đã deployed trong environment

Giả sử `inventory-service P41` đã rollout thành công vào staging. Pipeline provider cần ghi nhận:

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Tương tự, khi `pricing-service P18` đã được triển khai:

~~~bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây là lệnh CLI minh họa, chưa chạy; flags và cách xác thực cần khớp phiên bản Pact Broker CLI đang dùng.

**Chỉ record sau khi deployment thành công.** Nếu ghi P41 deployed staging trước khi rollout thực sự hoàn tất, consumer gate có thể kiểm tra version khác với provider đang phục vụ request.

Khi có canary/blue-green hoặc nhiều replica/version cùng tồn tại, hãy ghi nhận trạng thái environment theo mô hình deployment thực tế và khả năng Broker hỗ trợ. Không đơn giản chọn version mới nhất trong Git rồi coi đó là version đang chạy.

### Deployment record không phải verification result

Hai dữ liệu khác nhau:

| Dữ liệu | Ý nghĩa |
|---|---|
| Verification P41 với C120 = PASS | Provider P41 đáp ứng pact của consumer C120 trong lần test tương ứng |
| Deployment P41 vào staging | Provider version P41 đã được ghi nhận đang chạy ở staging |

Một version có thể được verify nhưng chưa deploy. Một version có thể đang deploy nhưng chưa có verification cho pact mới của C120. Consumer gate cần **cả thông tin version được triển khai và bằng chứng tương thích**.

## 8. Bước 4 — hỏi can-i-deploy cho consumer version

Khi consumer C120 chuẩn bị vào staging, lệnh có dạng:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --to-environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây là lệnh **consumer deployment check**:

- `--pacticipant order-service`: consumer đang chuẩn bị deploy.
- `--version`: version consumer chính xác, ví dụ C120.
- `--to-environment staging`: environment đích.
- Broker dùng deployment records để xác định provider versions hiện được ghi nhận ở staging và xem có bằng chứng tương thích với C120 hay không.

Không truyền branch name vào `--version`. `CONSUMER_VERSION` phải trùng version đã dùng khi publish pact. Nếu publish pact C120 nhưng hỏi `can-i-deploy` với chuỗi `main`, Broker đang được hỏi về một version khác.

### Gate kiểm tra điều gì?

Với consumer C120, Broker cần xem xét các provider pacticipants mà C120 phụ thuộc và những provider versions đang deployed trong environment đích. Với mỗi quan hệ cần thiết, phải có bằng chứng verification phù hợp. Một provider version mới chỉ được verify với consumer version khác không tự động chứng minh quan hệ này PASS.

Kết quả có thể thể hiện:

- **PASS:** các quan hệ liên quan có bằng chứng tương thích cần thiết theo dữ liệu Broker và chính sách gate.
- **FAIL:** có verification mismatch hoặc bằng chứng cho thấy không tương thích.
- **Unknown/không đủ dữ liệu hoặc lỗi truy vấn:** thiếu deployment record, thiếu pact/version/verification, sai tên environment hoặc lỗi kết nối/quyền.

Tên và exit code chi tiết phụ thuộc CLI/Broker version. Điều quan trọng là **không diễn giải thiếu dữ liệu thành PASS**.

## 9. Ví dụ ma trận: consumer có hai provider

Consumer C120 dùng:

- `inventory-service` P41 ở staging.
- `pricing-service` P18 ở staging.

Kết quả verification:

| Provider đang deployed trong staging | Kết quả với C120 | Ý nghĩa |
|---|---|---|
| inventory-service P41 | PASS | Provider tồn kho đáp ứng hợp đồng |
| pricing-service P18 | FAIL | Provider giá không đáp ứng hợp đồng |

Kết luận: **C120 chưa nên được triển khai vào staging** theo release policy, dù một trong hai provider đã PASS.

Sau khi nhóm pricing sửa lỗi và phát hành P19:

| Provider version | Deployment staging | Verification với C120 |
|---|---|---|
| inventory-service P41 | Đã deployed | PASS |
| pricing-service P19 | Đã deployed sau rollout | PASS |

Lúc này có thể hỏi lại `can-i-deploy` cho C120. Nếu tất cả quan hệ cần thiết có bằng chứng PASS và không có dữ liệu liên quan còn thiếu, gate có thể cho phép triển khai.

Lưu ý: ví dụ giả định provider P19 đã được verify với **đúng pact C120**. PASS với consumer C119 hoặc pact cũ không thay thế bằng chứng cho C120.

## 10. Consumer deployment gate khác provider deployment gate

Pact Broker hỗ trợ kiểm tra tương thích cho cả hai hướng, nhưng câu hỏi và tập phiên bản môi trường khác nhau:

| Hoạt động | Version sắp triển khai | Các version môi trường cần đối chiếu |
|---|---|---|
| Deploy consumer | Consumer C120 | Provider versions đang deployed ở environment |
| Deploy provider | Provider P50 | Consumer versions đang deployed ở environment |

Ví dụ:

- Khi deploy `order-service C120`, kiểm tra C120 với provider versions hiện đang chạy.
- Khi deploy `inventory-service P50`, kiểm tra P50 với các consumer versions đang chạy và phụ thuộc inventory.

Đừng nhầm hai hướng. Một provider P50 đã tương thích với C120 không có nghĩa consumer C120 tương thích với tất cả provider versions khác đang deployed. Cũng không vì consumer C120 pass với P41 mà P50 có thể được triển khai an toàn mà không chạy gate dành cho provider.

## 11. Bước 5 — triển khai consumer và ghi nhận deployment

Nếu `can-i-deploy` trả kết quả đạt yêu cầu:

1. Pipeline mới tiếp tục triển khai artifact C120 đã được kiểm tra.
2. Theo dõi rollout/health checks theo chính sách hệ thống.
3. Chỉ khi deployment thực sự thành công, ghi nhận version C120 vào staging:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Không ghi deployment ngay sau khi `can-i-deploy` PASS nhưng trước khi artifact được rollout. **Gate PASS là quyền tiếp tục**, không phải bằng chứng deployment đã hoàn tất.

### Nếu deployment thất bại giữa chừng?

Nếu rollout C120 thất bại và hệ thống tiếp tục chạy C119, không ghi C120 như version đang deployed thành công. Environment record phải phản ánh version thực tế. Nếu một phần replica đã chạy C120 trong khi phần còn lại vẫn là C119, cần xử lý theo chính sách rollout và khả năng mô tả environment của tổ chức; đừng ghi một trạng thái đơn giản không phản ánh thực tế.

### Nếu rollback?

Khi rollback về C119, hãy cập nhật deployment record theo công cụ/quy trình Broker hiện hành để environment phản ánh lại version thực tế. Không xóa pact hoặc verification history của C120 chỉ vì rollback; chúng vẫn có giá trị điều tra và quản lý phát hành.

## 12. Thiết kế consumer release pipeline

~~~mermaid
flowchart TD
    A["Checkout consumer commit C120"] --> B["Build + unit tests"]
    B --> C["Pact JVM consumer tests"]
    C --> D["Publish Pact C120"]
    D --> E["Build/deploy candidate to release workflow"]
    E --> F["can-i-deploy order-service C120 to staging"]
    F --> G{"Gate PASS?"}
    G -->|Không / Unknown| H["Dừng rollout, điều tra Broker evidence"]
    G -->|Có| I["Deploy consumer artifact C120"]
    I --> J{"Rollout/health checks thành công?"}
    J -->|Không| K["Rollback hoặc giữ version đang chạy; không record C120"]
    J -->|Có| L["record-deployment order-service C120 staging"]
    L --> M["Theo dõi environment và chuẩn bị release tiếp"]
~~~

Các bước cần bảo đảm:

- Artifact deploy là artifact đã build/test; không build lại một code khác sau gate rồi deploy mà vẫn dùng version cũ.
- Pact publish sử dụng đúng consumer version.
- Provider deployments trong Broker phản ánh môi trường đích.
- Gate chạy trước deployment.
- Deployment record chạy sau rollout thành công.
- Khi có lỗi, pipeline giữ lại log và mã trả về để phân biệt FAIL với lỗi kết nối/thiếu dữ liệu.

## 13. Ví dụ Bash trong CI với fail-fast

~~~bash
set -euo pipefail

if [ -z "$PACT_BROKER_BASE_URL" ]; then exit 1; fi
if [ -z "$CONSUMER_VERSION" ]; then exit 1; fi

# Consumer tests và publish pact phải hoàn tất trước bước này.
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --to-environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"

# Chỉ chạy deploy nếu gate trả thành công.
./deploy-order-service.sh "$CONSUMER_VERSION" staging

# Chỉ record sau khi deploy script/rollout thành công.
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Đây là **mẫu Bash minh họa**, không phải script đã chạy trong repository. `deploy-order-service.sh` là placeholder của tổ chức. Cần cấu hình authentication, CLI version, logging, retries có kiểm soát và health checks. `set -euo pipefail` giúp pipeline dừng khi gate hoặc deployment command thất bại, nhưng vẫn cần xử lý riêng trường hợp rollback và ghi nhận deployment thực tế.

Không dùng:

~~~bash
# Sai: bỏ qua gate nhưng vẫn tiếp tục deployment.
pact-broker can-i-deploy ... || true
./deploy-order-service.sh ...
~~~

Nếu nhóm muốn một cơ chế exception/override, nó phải là quy trình được phê duyệt, có audit và không giả mạo kết quả Broker thành PASS.

## 14. Tại sao consumer tests xanh chưa đủ?

Consumer Pact test thường chạy với **Pact Mock Server**. Mock Server trả response theo interaction đã khai báo, giúp kiểm tra:

- Client dựng đúng HTTP method/path/header/body.
- Client parse response và xử lý dữ liệu đúng.
- Những nhánh lỗi được mô tả trong consumer contract được xử lý.

Nhưng Mock Server không phải provider đang chạy trong staging. Nó không cho biết:

- Provider version đang deployed có field cần thiết không.
- Provider có thay đổi status/header/body gây breaking change không.
- Một provider dependency khác có cùng đáp ứng contract không.
- Broker có verification record cho version hiện tại hay không.

`can-i-deploy` bổ sung một câu hỏi về **khả năng tương thích giữa version chuẩn bị deploy và các version đang được ghi nhận trong environment**. Nó dựa vào bằng chứng đã publish, không thay thế các test tạo bằng chứng đó.

## 15. Vì sao không dùng “latest main” làm đại diện cho provider trong staging?

~~~text
inventory-service:
  P41 branch main -> deployed staging
  P42 branch main -> build mới nhất, chưa deployed
~~~

Nếu release gate dùng P42 chỉ vì đó là version mới nhất trên main, nó có thể cho kết quả PASS trong khi staging thực tế vẫn chạy P41. Ngược lại, P42 có thể PASS nhưng P41 chưa được verify với C120.

**Deployment records** trả lời phiên bản thực tế đang chạy. Branch selectors giúp chọn pact để provider verification, nhưng không thay thế thông tin môi trường. Không dùng các khái niệm sau như thể chúng tương đương:

- Consumer/provider version mới nhất.
- Version trên main branch.
- Version được verify gần nhất.
- Version đang deployed trong staging/production.

## 16. Thiếu dữ liệu thì xử lý thế nào?

| Tình huống | Rủi ro | Hành động |
|---|---|---|
| Chưa record provider deployment vào staging | Broker không biết version nào cần đối chiếu | Sửa pipeline provider deployment để ghi nhận đúng version |
| Provider version đã deploy nhưng chưa verify C120 | Chưa có bằng chứng tương thích | Chạy provider verification cho pact C120 và publish result |
| Consumer publish bằng SHA C120 nhưng gate hỏi C119 | Gate kiểm tra nhầm artifact | Dùng đúng consumer version đã publish |
| Pact publish ở Broker khác với Broker gate truy vấn | Dữ liệu không cùng nguồn | Chuẩn hóa endpoint/credentials/tenant |
| Environment ghi `stg` nhưng gate hỏi `staging` | Có thể truy vấn sai environment | Chuẩn hóa tên environment |
| Provider deploy mới nhưng deployment record cũ | Gate có thể xét version không còn chạy | Record deployment sau rollout thành công |
| Chưa có provider pacticipant/version | Không đủ dữ liệu dependency | Kiểm tra consumer pact và quy trình provider onboarding |
| Broker không truy cập được | Không thể xác định compatibility | Dừng gate hoặc áp dụng quy trình sự cố có kiểm soát |

Không diễn giải `Unknown` hoặc lỗi kết nối như PASS. Một release gate chỉ có giá trị khi có đủ dữ liệu để trả lời đúng câu hỏi.

### Môi trường mới chưa có deployment records

Khi onboarding `qa-blue` hoặc `staging` lần đầu, cần:

1. Xác định provider versions thực sự đang chạy trong environment.
2. Ghi nhận deployment của từng provider version sau khi rollout đã thành công.
3. Bảo đảm các pact cần thiết và verification records đã có.
4. Sau đó mới dùng consumer `can-i-deploy` như gate.

Không tạo deployment record giả cho tất cả provider chỉ để làm release gate pass. Nếu môi trường mới chưa có dữ liệu, cần một quy trình bootstrap minh bạch.

## 17. Consumer mới phụ thuộc nhiều provider

Ví dụ C120 gọi ba provider:

| Provider | Version đang deployed ở staging | Kết quả với C120 |
|---|---|---|
| inventory-service | P41 | PASS |
| pricing-service | P18 | PASS |
| customer-service | P32 | Không có verification |

Không thể kết luận C120 hoàn toàn tương thích chỉ vì hai quan hệ đầu PASS. Quan hệ customer-service đang thiếu bằng chứng. Pipeline cần xác định:

- C120 có thực sự chứa pact với customer-service không?
- Pact đã được publish đúng version chưa?
- Provider P32 đã được xác minh với pact đó chưa?
- Có vấn đề selector, provider deployment record hoặc Broker data không?

Nếu consumer pacticipant không có dependency tới một service, release gate không cần tự tạo một quan hệ giả. Ngược lại, nếu có dependency thực mà thiếu dữ liệu, phải xử lý khoảng trống thay vì bỏ qua.

## 18. Staging PASS có nghĩa production cũng PASS không?

**Không tự động.** Staging và production có thể đang chạy những provider versions khác nhau:

~~~text
staging:
  inventory P41
  pricing P19

production:
  inventory P39
  pricing P18
~~~

C120 pass khi kiểm tra với provider versions trong staging không chứng minh nó tương thích với các versions ở production. Khi triển khai consumer lên production, phải chạy lại `can-i-deploy` với `--to-environment production`, dựa trên deployment records của production.

Ví dụ:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Environment là **đối số quyết định phạm vi version đang được đối chiếu**. Không dùng kết quả staging thay cho production gate.

## 19. Phân biệt deployment, release và branch

Trong Pact Broker, các khái niệm deployment và release records có vai trò khác nhau theo workflow:

- **Deployment:** version đã được triển khai vào environment cụ thể.
- **Release:** version được phát hành theo quy ước release của tổ chức, có thể không giống việc triển khai một environment nhất định.
- **Branch:** version được xây từ nhánh Git nào.

Nếu tổ chức dùng môi trường và lệnh `record-deployment`, hãy ghi nhận deployment thật. Nếu dùng workflow release record, hiểu rõ cách Broker và CLI version đang vận hành chọn versions theo trạng thái released. Không thay tất cả deployment bằng tag `prod` hoặc tên branch `main`.

Tên environment cần nhất quán, ví dụ `staging` và `production`. Nếu mỗi repository dùng `stage`, `stg`, `preprod` khác nhau cho cùng một hệ thống, consumer gate có thể truy vấn một environment chưa được ghi nhận.

## 20. Quan hệ với branch selectors và WIP pacts

Branch selectors và WIP pacts thường hữu ích trong **provider CI**, nơi cần chọn những consumer contracts cần xác minh khi provider thay đổi. Consumer `can-i-deploy` lại hỏi một câu khác: **consumer version này có tương thích với provider versions đang deployed ở environment đích không?**

Do đó:

- `mainBranch` giúp provider chọn pact từ main branch.
- `matchingBranch` giúp provider chọn pact từ branch liên quan khi phù hợp.
- WIP giúp provider nhận phản hồi sớm về pact mới ngoài tập explicit selectors.
- `deployedOrReleased` và deployment records giúp xác định consumer versions đang được sử dụng.
- Consumer `can-i-deploy` dùng environment để biết provider versions nào đang được triển khai.

Không dùng WIP như cách thay thế deployment records; không dùng branch selector như cách thay thế `can-i-deploy`.

## 21. Pending pact không tự động cho phép consumer deploy

Giả sử provider CI có một WIP pact của consumer C120. Verification FAIL nhưng pact đang được xử lý theo pending semantics, nên provider build main vẫn có thể tiếp tục.

Điều này chỉ nói rằng **provider branch hiện tại không nhất thiết bị chặn bởi một kỳ vọng mới đang phát triển**. Nó không chứng minh provider version deployed trong staging đã đáp ứng C120.

Khi consumer release CI hỏi `can-i-deploy` cho C120, Broker phải đánh giá những provider versions đang deployed trong environment. Nếu chúng chưa có bằng chứng tương thích, consumer deployment gate không nên coi pending FAIL là PASS.

**Pending giúp provider phát triển có nhịp độ; can-i-deploy bảo vệ deployment thực tế.** Không gộp hai mục tiêu.

## 22. Bảo đảm cùng một artifact được test và deploy

Một lỗi CI nghiêm trọng là:

~~~text
Build C120 -> publish pact
Test C120 -> PASS
can-i-deploy C120 -> PASS
Build lại từ main mới -> artifact C121
Deploy artifact C121 nhưng record-deployment C120
~~~

Broker sẽ tin rằng C120 đang chạy dù artifact thật là C121. Khi có sự cố, compatibility matrix và deployment history không còn đáng tin.

Nên:

1. Build artifact một lần theo version C120.
2. Chạy unit/consumer tests và publish pact gắn C120.
3. Dùng cùng artifact C120 qua các bước kiểm thử/gate.
4. Chỉ deploy đúng artifact C120 sau khi gate PASS.
5. Record deployment C120 sau rollout thành công.

Nếu build artifact phụ thuộc biến môi trường, profile hoặc bước đóng gói sau gate, phải định danh đúng artifact thực tế. Version không chỉ là một nhãn Git nếu artifact có thể khác nhau với cùng commit.

## 23. Điều tra khi consumer gate thất bại

~~~text
Can I deploy order-service version C120 to staging?
Result: not allowed
Reason: inventory-service version P41 has no successful verification
       for the relevant order-service pact
~~~

Đây là **ví dụ output khái niệm**, không phải chuỗi chính xác mà mọi CLI version in ra.

Trình tự điều tra:

1. Xác minh `order-service C120` có đúng version đã publish pact.
2. Xác minh consumer pact có dependency tới `inventory-service` như dự kiến.
3. Kiểm tra staging có record deployment của `inventory-service P41`.
4. Kiểm tra provider verification có chạy trên P41, không phải P42.
5. Kiểm tra verification result gắn đúng pact version/content của C120.
6. Nếu không có result, chạy provider verification thích hợp và publish.
7. Nếu FAIL, đọc request/response mismatch, provider state và matching rules.
8. Chỉ hỏi lại gate sau khi dữ liệu được sửa/cập nhật chính xác.

Không chỉnh pact JSON hoặc tạo verification record giả để vượt gate. Nếu cần exception khẩn cấp, quy trình override phải có quyền, lý do, thời hạn và audit riêng.

## 24. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ chạy consumer Pact tests rồi deploy | Không kiểm tra provider versions đang chạy | Chạy consumer `can-i-deploy` trước deployment |
| Không publish provider verification | Broker không có bằng chứng tương thích | Publish result với đúng provider version |
| Không record provider deployments | Broker không biết versions của environment | Ghi nhận sau mỗi provider rollout thành công |
| Dùng branch làm version | Không phân biệt các build | Version bất biến, branch metadata riêng |
| Gate hỏi `latest` thay vì C120 | Kiểm tra nhầm consumer artifact | Dùng chính version đã publish/build |
| Dùng staging PASS cho production | Bỏ qua provider versions khác nhau | Gate riêng theo từng environment |
| Ghi consumer deployment trước rollout | Broker ghi trạng thái không thật | Record sau khi rollout thành công |
| Gate trả Unknown nhưng cho deploy | Thiếu bằng chứng bị hiểu thành tương thích | Dừng hoặc xử lý theo quy trình exception minh bạch |
| Nuốt exit code `can-i-deploy` | CI tiếp tục dù gate FAIL | Fail-fast và lưu lý do |
| Provider P42 PASS nhưng staging đang chạy P41 | Bằng chứng không khớp version thực | Record và verify đúng provider version |
| Chỉ chọn main pact trong provider CI | Có thể bỏ qua consumer đang deployed version cũ | Dùng selectors/deployment metadata phù hợp |
| Pending WIP FAIL được xem là PASS | Consumer mới có thể deploy vào provider chưa hỗ trợ | Phân biệt pending với deployment compatibility |

## 25. Bài tập: gate consumer C120 vào staging

**Bối cảnh:** `order-service` chuẩn bị đưa C120 vào staging. Nó sử dụng:

- `inventory-service` P41 đang deployed staging.
- `pricing-service` P18 đang deployed staging.

Broker có kết quả:

| Quan hệ | Verification với C120 |
|---|---|
| C120 ↔ inventory P41 | PASS |
| C120 ↔ pricing P18 | FAIL |

### Yêu cầu

1. Viết lệnh `pact-broker can-i-deploy` cho `order-service C120` tới `staging`.
2. Giải thích tại sao consumer tests pass không cho phép bỏ qua provider verification.
3. Nhóm pricing phát hành P19 và deploy vào staging. Liệt kê những bước cần có để Broker biết P19 đang chạy và tương thích với C120.
4. Sau khi cả hai provider versions có bằng chứng PASS, mô tả thứ tự deploy C120 và `record-deployment`.
5. Giả sử C120 đã pass staging nhưng production đang chạy inventory P39/pricing P17. Gate nào phải chạy trước production?
6. Nếu Broker không có deployment record cho pricing P18, tại sao không thể coi trạng thái này là PASS?
7. Nếu pipeline deploy artifact C121 nhưng ghi nhận C120, hậu quả đối với release gate và audit là gì?
8. Phân biệt consumer deployment gate với provider deployment gate.
9. Giải thích vì sao WIP pending FAIL không chứng minh C120 tương thích với provider versions trong staging.

### Gợi ý thứ tự xử lý khi pricing P18 FAIL

~~~text
1. Giữ C120 chưa deploy vào staging.
2. Điều tra mismatch C120 <-> P18.
3. Sửa provider pricing và tạo version P19.
4. Chạy provider verification trên đúng P19 với pact C120.
5. Publish verification P19/C120.
6. Deploy P19 vào staging.
7. Record deployment pricing-service P19 staging.
8. Chạy lại can-i-deploy order-service C120 to staging.
9. Nếu gate PASS, deploy C120.
10. Sau rollout thành công, record deployment order-service C120 staging.
~~~

Đây là một luồng ví dụ; trong thực tế, thứ tự provider deploy và verification có thể được tổ chức khác tùy quy trình. Điểm bắt buộc là **gate phải xét đúng provider versions sẽ có mặt ở environment khi consumer được triển khai**.

## 26. Checklist trước khi triển khai consumer vào environment

- [ ] Consumer tests chạy thành công trên đúng source/artifact.
- [ ] Pact artifacts được publish với đúng consumer version và branch.
- [ ] Provider verification đã chạy trên các provider versions liên quan.
- [ ] Verification results được publish, gắn đúng provider version.
- [ ] Broker có deployment records của provider versions thực sự đang chạy trong environment đích.
- [ ] Tên environment trong gate trùng với tên đã được dùng để ghi nhận deployment.
- [ ] Lệnh `can-i-deploy` dùng đúng consumer pacticipant và version đã publish.
- [ ] Gate chạy **trước** khi triển khai consumer.
- [ ] FAIL/Unknown hoặc lỗi kết nối không bị biến thành PASS.
- [ ] Artifact triển khai đúng là artifact đã được kiểm tra/gate.
- [ ] Health checks/rollout xác nhận deployment thành công.
- [ ] Chỉ sau thành công mới record consumer deployment vào environment.
- [ ] Rollback/partial rollout được phản ánh đúng trong deployment metadata.
- [ ] Production có gate riêng; không tái sử dụng kết quả staging.
- [ ] Pending/WIP không bị hiểu nhầm thành tương thích cho consumer deployment.
- [ ] Có log version, environment và kết quả gate để điều tra/audit.

## 27. Tổng kết

**Kiểm tra consumer trước khi đưa vào một environment** là bước hỏi Pact Broker xem consumer version sắp triển khai có tương thích với những provider versions đang được ghi nhận là deployed ở môi trường đích hay không. Consumer Pact tests tạo hợp đồng; provider verification tạo bằng chứng provider đáp ứng hợp đồng; deployment records cho biết version nào thực sự đang chạy; `can-i-deploy` kết hợp các dữ liệu đó để hỗ trợ quyết định trước rollout.

Với Java/Spring, consumer có thể dùng Pact JVM để kiểm tra HTTP client, provider dùng Pact verification với Spring Boot/JUnit 5 để xác minh implementation thật, còn CI/CD gọi Broker CLI trước và sau deployment. **Dùng version bất biến, ghi nhận deployment đúng thời điểm, hỏi đúng environment và không coi thiếu bằng chứng là PASS.** Sau khi gate cho phép, triển khai đúng artifact đã kiểm tra và chỉ ghi nhận consumer deployment khi rollout thành công. Đây là cách biến contract testing từ một tập test riêng lẻ thành một điều kiện phát hành có thể truy vết giữa các service phát hành độc lập.
