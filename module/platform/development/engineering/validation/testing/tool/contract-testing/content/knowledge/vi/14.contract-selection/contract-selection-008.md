# Phân biệt lượt xác minh thường với lượt được webhook kích hoạt

Khi làm contract testing giữa hai ứng dụng Java/Spring, nhóm `checkout-service` có thể publish một Pact mới lên Pact Broker lúc 10:00. Nhưng CI của `catalog-api` có thể chỉ chạy khi provider thay đổi mã hoặc chạy theo lịch; tới 10:00 ngày hôm sau provider mới biết consumer cần thêm trường `availability.inStock`. Cấu hình **webhook** cho Pact Broker giúp gọi pipeline provider ngay khi một sự kiện hợp đồng phù hợp xuất hiện.

Vấn đề là **một lượt xác minh thường** (*normal/scheduled/change-driven provider verification*) và **một lượt do webhook kích hoạt** (*webhook-triggered verification*) có thể dùng cùng Pact JVM verifier, nhưng khác **nguồn kích hoạt, cách chọn Pact, mục đích phản hồi, thông tin version và cách đánh giá kết quả**. Không phân biệt chúng dễ gây ra “CI xanh giả”: webhook nhận HTTP 200 nhưng không có Pact nào được verify, hoặc lượt webhook đã PASS với một provider build trên `main` nhưng pipeline dùng nhầm kết quả đó để triển khai một binary khác.

Bài thuộc chương **Chọn hợp đồng** trong module Java/Spring về Pact, Pact Broker, Spring Cloud Contract và CI/CD. Trọng tâm là cách suy nghĩ chính xác về sự kiện Broker, selectors, Pact URL, provider verification, pending/WIP contracts, publication, release gate và bảo mật webhook. Đích đến là thiết kế **hai đường kiểm chứng bổ trợ**, thay vì biến webhook thành bản thay thế không kiểm soát cho verification của provider release.

## 1. Hai loại lượt chạy: cùng verifier, khác trigger và mục tiêu

**Lượt xác minh thường** do vòng đời **provider** quyết định: push/PR vào repository provider, merge vào `main`, build release, lịch chạy hoặc một tác vụ thủ công có kiểm soát. Pipeline chọn **tập Pact liên quan** bằng cấu hình Pact source và consumer version selectors, chạy provider thật và publish results theo provider build.

**Lượt xác minh do webhook kích hoạt** bắt đầu từ một **sự kiện ở Pact Broker**, thường khi consumer công bố Pact mới và Broker thấy có hợp đồng cần provider xem xét. Broker gửi một HTTP request tới endpoint tích hợp CI/provider; CI xác nhận sự kiện rồi chạy provider verification cho **Pact/quan hệ mà sự kiện muốn phản hồi**, hoặc chạy một tập Pact do workflow tổ chức chọn.

| Chiều so sánh | Lượt xác minh thường | Lượt do webhook kích hoạt |
|---|---|---|
| Ai khởi động? | CI của provider, lịch hoặc người vận hành | Broker phát webhook event, CI nhận và khởi chạy job |
| Thời điểm | Provider thay code hoặc theo lịch/release | Consumer Pact/verification lifecycle phát sinh sự kiện được cấu hình |
| Câu hỏi chính | “Provider candidate này có đáp ứng tập consumer cần bảo vệ không?” | “Provider hiện có đáp ứng hợp đồng consumer vừa được công bố/cần verify không?” |
| Phạm vi Pact | Selector set: main, matching branch, deployed/released, WIP... | Thường ưu tiên Pact được event chỉ định; có thể mở rộng theo chính sách |
| Provider version | Chính build đang test/release | Chính build provider mà webhook job đã thực sự chạy; cần xác định rõ |
| Feedback | Phản hồi hồi quy của provider | Phản hồi nhanh cho nhóm consumer và cập nhật Broker |
| Vai trò của pending | Theo cấu hình selector/verifier và Broker | Cũng có thể áp dụng; không biến mismatch thành PASS |
| Ý nghĩa PASS | Những Pact đã chọn đã PASS trên build đó | Những Pact webhook job đã chạy đã PASS trên build đó |
| Bảo vệ production | Cần chọn đầy đủ deployed/released consumer versions | Không đủ nếu chỉ test một Pact mới |
| Vùng rủi ro | Selector lỗi, Pact stale, 0 interactions | Event lặp, sự kiện sai/giả, build khác, retry, 200≠PASS |

Hai kiểu lượt chạy **không nhất thiết là hai bộ annotation hoặc hai bộ matching rules khác nhau**. Khác biệt quan trọng nhất nằm ở **orchestration và phạm vi hợp đồng**.

## 2. Một tình huống xuyên suốt với ba phiên bản

Giả sử `checkout-service` gọi `catalog-api` để lấy giá sản phẩm:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Hợp đồng consumer đang ở production yêu cầu:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

Nhóm checkout thêm hiển thị tồn kho trong feature branch. Pact mới đòi hỏi:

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

Các phiên bản tại thời điểm đó:

| Đối tượng | Phiên bản | Nhánh/môi trường | Tình trạng |
|---|---|---|---|
| `checkout-service` đang chạy | `c100` | production | Pact cũ không cần availability |
| `checkout-service` feature | `c101` | `feature/show-stock` | Pact mới cần availability |
| `catalog-api` đang chạy | `p200` | production | Chưa trả availability |
| `catalog-api` đang phát triển | `p201` | `feature/add-stock` | Dự kiến hỗ trợ Pact c101 |

Lúc consumer publish `c101`, webhook có thể kích hoạt provider pipeline chạy với `catalog-api@p200` hoặc một build cụ thể được chọn. Nếu `p200` chưa hỗ trợ trường mới, **verification FAIL là phản hồi sớm rất có giá trị**. Điều đó không nhất thiết có nghĩa provider production vừa bị regression: `checkout-service@c100` đang chạy vẫn tương thích `p200`.

Ngược lại, `catalog-api@p201` có thể verify Pact `c101` PASS trên feature branch, nhưng **checkout c101 vẫn không được deploy** vào production khi production còn dùng provider `p200`. Cần đối chiếu **đúng cặp versions và môi trường đích** ở release gate.

## 3. Sơ đồ hai đường chạy bổ trợ

```mermaid
flowchart TD
    A["Consumer CI publish Pact c101"] --> B["Pact Broker lưu contract/version"]
    B --> C["Broker webhook event"]
    C --> D["Webhook receiver xác thực/kiểm tra sự kiện"]
    D --> E["Enqueue provider verification job"]
    E --> F["Chọn Pact được event chỉ định"]
    F --> G["Verify trên provider build đã xác định"]
    G --> H["Publish result + provider version"]

    I["Provider commit / PR / release CI"] --> J["Chọn Pact theo selectors"]
    J --> K["Verify tập Pact bảo vệ build"]
    K --> L["Publish results + provider version"]

    H --> M["Pact Broker compatibility records"]
    L --> M
    M --> N["can-i-deploy cho target environment"]
    N --> O["Deploy và record-deployment khi đạt"]
```

Một tổ chức có thể chạy cả hai:

- **Webhook-triggered verification** cho phản hồi nhanh khi consumer thay đổi hợp đồng.
- **Regular provider verification** cho bảo vệ mọi consumer cần hỗ trợ khi provider thay đổi hoặc chuẩn bị deploy.

Nếu chỉ dùng webhook mà không kiểm tra lại provider build mới, có thể **bỏ lọt regression do provider code change**. Nếu chỉ dùng provider CI theo lịch mà không có webhook, consumer feature branch có thể **chờ phản hồi chậm**.

## 4. Trong Pact Broker, webhook là gì?

Webhook là cấu hình để **Broker gửi HTTP request** đến hệ thống khác khi xuất hiện một event phù hợp. Endpoint đích có thể là CI server, workflow dispatcher hoặc một dịch vụ adapter nội bộ có trách nhiệm chuyển event thành job.

Một webhook có thể bao gồm:

- **Event subscription**: ví dụ sự kiện nội dung Pact thay đổi, hợp đồng mới cần verification hoặc event liên quan kết quả verification — tập event cụ thể tùy Broker version/tính năng.
- **HTTP request**: method, URL, headers, body/template chứa thông tin cần thiết.
- **Authentication**: secret/token hoặc cơ chế an toàn mà Broker và receiver hỗ trợ.
- **Target**: job của provider hoặc workflow thích hợp với cặp consumer-provider.

Ví dụ **webhook payload minh họa do tổ chức tự định nghĩa**, không phải schema mặc định của Pact Broker:

```json
{
  "event": "contract_requiring_verification",
  "consumer": "checkout-service",
  "consumerVersion": "c101",
  "consumerBranch": "feature/show-stock",
  "provider": "catalog-api",
  "pactUrl": "https://broker.example.internal/pacts/example-id",
  "deliveryId": "delivery-abc-123"
}
```

**Đừng copy payload trên và giả định Broker tự phát đúng những field này.** Pact Broker cho phép cấu hình webhook request/template ở các phiên bản/tính năng phù hợp; tên event, template variables, authentication options và dữ liệu có sẵn phải theo **cấu hình và phiên bản thực tế**. Khi đọc một webhook event, hệ thống nhận phải phân biệt **field do Broker cung cấp** với **field do pipeline tự bổ sung**.

### 4.1. Các loại sự kiện dễ bị nhầm

Hai ý tưởng khác nhau:

1. **Contract content changed:** nội dung hợp đồng của một cặp đã thay đổi so với nội dung đã biết. Đây là tín hiệu về **nội dung**.
2. **Contract requiring verification published:** một Pact/version mới cần provider đưa ra verification theo quy tắc sự kiện. Đây là tín hiệu về **nhu cầu tạo bằng chứng verification**.

Một consumer version mới có thể publish Pact **cùng nội dung** với version trước. Nếu webhook chỉ nghe *content changed*, có thể không có thông báo dù có một **version ứng dụng mới** cần được đánh giá theo chính sách. Ngược lại, event *requiring verification* có thể phù hợp hơn cho feedback consumer, nhưng chi tiết khi nào phát event tùy metadata Broker, kết quả hiện hữu và cấu hình.

Không nên đánh đồng hai event rồi kết luận “không có webhook nghĩa là mọi phiên bản đã được verify”. Khi thiết kế trigger, trước hết xác định **muốn phản hồi thay đổi nội dung** hay **muốn phản hồi thiếu bằng chứng cho version**.

## 5. Luồng xác minh thường: chọn Pact bằng selectors

Trong provider CI thông thường, `catalog-api` có thể muốn kiểm tra:

- Pact của **các consumer versions đang deployed hoặc released** ở những môi trường mà provider phải bảo vệ.
- Pact mới trên **consumer main branch** để phát hiện nhu cầu sắp triển khai.
- Pact có **branch trùng provider feature branch**, khi hai repo có naming convention chung.
- Một số **work-in-progress pacts** nếu tổ chức bật tính năng hỗ trợ.

Đó là bài toán **chọn một tập hợp hợp đồng**, không phải mặc định “chọn file mới nhất”. Mục tiêu phụ thuộc job.

| Provider job | Pact selectors nên cân nhắc | Mục đích |
|---|---|---|
| `main` on every commit | Consumer main và những versions hiện hoạt; WIP khi phù hợp | Chặn hồi quy và nhận feedback về yêu cầu mới |
| Provider feature branch | Deployed/released consumers + matching/explicit feature branch | Đảm bảo code mới không phá consumer cũ và hỗ trợ candidate |
| Release candidate | Những consumer versions cần bảo vệ ở target environments | Bằng chứng trước triển khai |
| Scheduled reconciliation | Tập selection được định nghĩa rõ, có thể rộng hơn | Bù lượt chạy bị bỏ lỡ hoặc thay đổi metadata |
| Manual debugging | Một Pact version cụ thể và provider build xác định | Tái hiện mismatch, không thay thế release gate |

Ví dụ pseudo-configuration **chỉ diễn tả ý định**, không phải JSON Pact JVM chấp nhận trực tiếp:

```json
{
  "provider": "catalog-api",
  "providerVersion": "p201",
  "providerBranch": "feature/add-stock",
  "selectPacts": [
    {"deployedOrReleased": true},
    {"mainBranch": true},
    {"branch": "feature/show-stock"}
  ],
  "includeWipWhenSupported": true
}
```

Trong công cụ thực, selectors có API/annotation/CLI khác nhau theo Pact JVM/Broker version. Cần xem **Pact versions thực sự được tải** và số interaction được thực thi. Provider job exit 0 trong khi không chọn được Pact nào **không đủ để chứng minh tương thích**.

## 6. Luồng webhook: xác minh chính Pact được sự kiện nhắc tới

Khi Pact Broker thông báo có consumer contract mới cần verification, một thiết kế đơn giản là **targeted verification**:

1. Receiver nhận event, xác nhận nguồn và kiểm tra payload.
2. Xác định provider participant thuộc job nào.
3. Trích tham chiếu **Pact cụ thể** (ví dụ Pact URL/contract identifier do event hợp lệ cung cấp).
4. Xác định **provider build/version** sẽ dùng làm target.
5. Chạy Pact provider verifier với **Pact được chỉ định**, hoặc chế độ selection được thiết kế cho event.
6. Publish verification result gắn với **Pact và provider version thực sự đã kiểm tra**.
7. Trả kết quả job tới nơi quan sát của nhóm, không nhầm với response HTTP ban đầu.

### 6.1. Pact URL khác tên Pact và tên branch

Webhook có thể gửi một Pact URL/contract reference cụ thể. Cách chọn này giúp tránh việc CI nhận event cho `checkout@c101` nhưng vì selector `latest(main)` lại verify Pact của `checkout@c100`.

Ví dụ:

```text
Event claims:
  consumer = checkout-service
  consumer version = c101
  provider = catalog-api
  contract reference = Pact for c101 -> catalog-api

Wrong webhook job:
  selects latest Pact from consumer main
  runs 7 old interactions
  reports PASS

Correct targeted job:
  resolves intended Pact c101 -> catalog-api
  runs availability interaction
  detects p200 missing availability
```

Tuy vậy, **không tự suy đoán một JVM property cố định như `pactbroker.pactUrl` sẽ hoạt động ở mọi bản Pact JVM**. API chọn Pact theo URL, contract source annotation, provider Gradle/Maven plugin hoặc invocation mechanism khác nhau theo phiên bản. Thiết kế nên được mô tả theo **chức năng target contract**, sau đó ánh xạ sang công cụ hỗ trợ trong dự án.

### 6.2. Chọn Pact cụ thể không đồng nghĩa chỉ có một interaction

Một Pact URL theo cặp consumer-provider có thể chứa **nhiều interactions**, không chỉ interaction vừa thay đổi. Lượt webhook có thể verify toàn Pact được tham chiếu, hoặc workflow tổ chức chọn một tập interactions nếu công cụ hỗ trợ. Không được mặc định mỗi webhook event = đúng một JUnit test.

### 6.3. Webhook có thể khởi chạy một verification rộng hơn

Một số team chọn webhook chỉ để **trigger provider CI thông thường**, vẫn dùng selectors đã cấu hình và verify cả tập Pact. Đây cũng là một thiết kế hợp lệ nếu muốn tránh duy trì hai kiểu cấu hình Pact source.

Đổi lại, kết quả job phải được phân tích: Pact consumer vừa gửi đã được chọn hay chưa? Nếu không, webhook chỉ giúp CI chạy sớm hơn chứ **chưa hoàn thành mục tiêu feedback cho Pact mới**. Vì vậy, ngay cả khi chạy full suite, nên xác nhận contract reference/version từ event có nằm trong selected set.

## 7. Tích hợp Pact provider JUnit 5 trong Spring Boot

Cả lượt thường và lượt webhook đều có thể dùng cùng provider verification code. Ví dụ skeleton:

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
    void setupTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 has stock")
    void productHasStock() {
        // Chỉ seed database test cô lập, không chạm production.
        products.deleteAll();
        products.save(productFixture("sku-42", 12));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là **mã khung**, cần imports, repository, factory `productFixture`, selectors, Broker connection và dependencies đúng Pact JVM version. `@PactBroker` ở đây thể hiện **cấu hình nguồn Pact dạng thông thường**. Trong một workflow webhook-targeted, phần Pact source/selection có thể cần được cấu hình khác khi công cụ thực sự nhận tham chiếu từ event; không phải cứ thêm biến môi trường `PACT_URL` là annotation tự hiểu nó.

Các phần không nên thay đổi giữa hai kiểu trigger:

- `@Provider("catalog-api")` là participant name ổn định.
- `@State` chuẩn bị đúng dữ liệu theo `given` của Pact đang verify.
- `HttpTestTarget` trỏ tới **Spring Boot provider HTTP runtime** được kiểm thử, không phải mock consumer.
- `context.verifyInteraction()` so request/response với Pact matching rules.
- Test target phải là build candidate có danh tính rõ, không phải server tình cờ chạy ở localhost.
- Mỗi verification thực sự phải chạy các interactions mong đợi, không phải 0 test.
- Cách publish verification result phải gắn đúng provider application version.

### 7.1. Cùng mã test, hai kiểu nguồn đầu vào

Có thể tổ chức hai job wrapper:

```text
provider-verification-regular
  trigger: provider push/PR/release/schedule
  pact selection: selectors cho tập consumer versions
  provider build: SHA của commit provider đang kiểm thử
  publish: results theo provider version

provider-verification-webhook
  trigger: authenticated Broker webhook
  pact selection: Pact được event chỉ định hoặc set có xác minh bao gồm nó
  provider build: SHA/artifact được webhook job chọn và test
  publish: results theo provider version
```

Sự khác nhau nằm ở **orchestration**, không bắt buộc tạo hai implementation `@State` hoặc hai Spring Boot controller tests. Nếu test runner cho phép tham số nguồn Pact qua build profile, hãy giữ một nguồn chân lý cho fixture và matching behavior, đồng thời ghi log selection mode để điều tra.

## 8. Provider version của webhook job: bẫy quan trọng nhất

Một webhook thường do **consumer event** kích hoạt, nhưng verification vẫn phải chạy trên một **provider build cụ thể**.

Ví dụ:

```text
Event:
  checkout-service@c101 published Pact

Webhook job runs:
  catalog-api main HEAD = p205

Result:
  Pact c101 verified against provider p205 -> PASS
```

Điều này **không** chứng minh `catalog-api@p200` đang chạy production hỗ trợ `c101`. Kết quả chỉ áp dụng cho `p205` nếu job thực sự kiểm tra binary `p205` và publish đúng version đó.

Những tình huống cần tách:

| Nguồn provider build | Kết quả có thể dùng để trả lời | Không được khẳng định |
|---|---|---|
| Provider `main` HEAD hiện tại | Main mới nhất có hỗ trợ Pact mới không? | Production đang hỗ trợ nếu đang chạy build khác |
| Provider feature build | Tính năng hai phía đang phát triển có tương thích không? | Main/release build đã tương thích |
| Provider build đã deploy production | Bản đang chạy có đáp ứng Pact mới trong test env tương đương không? | Mọi ứng dụng tương lai đều tương thích |
| Provider release candidate artifact | Release candidate có đáp ứng Pact đã chọn không? | Build khác chưa verify có cùng kết quả |
| Build không có immutable identity | Kết luận khó truy vết | Không nên publish PASS làm bằng chứng release |

Lý tưởng, job biết **commit SHA, build ID và/hoặc artifact digest** tương ứng provider test target. Không lấy consumer SHA từ webhook rồi dùng làm `pact.provider.version`: đó là hai ứng dụng khác nhau.

### 8.1. Bằng chứng cũ và bằng chứng mới

Giả sử webhook event mới tạo Pact `c101` còn provider verification result của `p200` với `c100` vẫn PASS. Broker không được suy ra `p200` tương thích `c101` chỉ vì cặp participant giống nhau. Cần một kết quả verification cho đúng Pact content/consumer version theo mô hình Broker.

Ngược lại, nếu consumer version mới có Pact content không đổi, Broker có thể tái sử dụng quan hệ dựa trên cùng contract content theo cơ chế được hỗ trợ; điều đó khác với giả định một verification bất kỳ áp dụng cho mọi nội dung mới. Quy tắc chi tiết tùy Broker version và dữ liệu bản ghi.

## 9. Publish verification result: phản hồi HTTP webhook không phải kết quả test

**Có ba mốc độc lập** trong lượt webhook:

1. Broker gửi webhook; endpoint CI trả HTTP `2xx` nghĩa là request đã được nhận/chấp thuận xử lý ở tầng HTTP.
2. CI job khởi chạy Pact provider verification và kết luận `PASS`/`FAIL`/`ERROR`.
3. CI/verifier publish verification result lên Broker với provider version và Pact đã được xác minh.

Một webhook nhận `200 OK` có thể xảy ra **trước khi job bắt đầu**. Nếu CI job sau đó fail do `@State` hoặc Pact mismatch, HTTP response 200 lúc nhận webhook **không trở thành verification PASS**.

Một flow minh họa:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant W as Webhook receiver / CI
    participant P as Provider verifier
    C->>B: Publish new Pact c101
    B->>W: HTTP webhook (contract event)
    W-->>B: 202 Accepted (event queued)
    W->>W: Validate and enqueue provider job
    W->>P: Run provider p205 against intended Pact
    P-->>W: Verification PASS / FAIL
    W->>B: Publish result with provider version p205
    B-->>W: Result publication acknowledgment
```

`202 Accepted` ở đây là **mã phản hồi minh họa** của receiver, không phải Pact Broker yêu cầu chính xác 202. Điều cần nhớ: **delivery acknowledgment, CI execution và Broker result publication** là ba phép kiểm tra riêng.

### 9.1. Các JVM properties minh họa

Ở những dòng Pact JVM hỗ trợ, provider CI thường bật result publication bằng các properties như:

```text
pact.verifier.publishResults=true
pact.provider.version=<immutable-provider-build>
pact.provider.branch=<provider-branch>
```

Cần đối chiếu tên property, Broker auth và cách chọn Pact theo **phiên bản Pact JVM/CI plugin thực**. Không bật publish mặc định trên laptop có code chưa commit nhưng lấy version của build đã release.

### 9.2. Verification FAIL cũng là tín hiệu hữu ích

Nếu `catalog-api@p200` không có field `availability`, webhook job nên ghi nhận mismatch rõ ràng. Nó có thể publish verification result FAIL theo cơ chế hỗ trợ và gửi phản hồi cho team checkout. **Không sửa matcher để chuyển FAIL thành PASS** nếu consumer thật sự cần boolean.

Quan trọng hơn, cách CI quyết định **đánh dấu job đỏ hay cho phép tiếp tục** có thể chịu tác động của pending Pact semantics. Điều đó **không sửa nội dung của kết quả verification**.

## 10. Pending và WIP: áp dụng khác với trigger webhook

Trong môi trường nhiều team, hai cơ chế thường xuất hiện gần webhook:

- **Pending pacts:** ngữ nghĩa xác định mismatch của một Pact chưa được provider branch/bối cảnh liên quan chấp nhận thành công có nên làm fail build provider theo chính sách hay không.
- **WIP pacts:** cơ chế bổ sung Pact mới vào tập selection theo quy tắc Broker/verifier hỗ trợ, để provider nhận feedback sớm.

Các khái niệm độc lập:

| Yếu tố | Câu hỏi nó trả lời |
|---|---|
| Webhook trigger | Vì sao job bắt đầu **ngay lúc này**? |
| Version selector | Job này **chọn Pact nào**? |
| WIP selection | Có bổ sung Pact mới chưa có trong selectors không? |
| Pending semantics | Nếu Pact được chọn mismatch, **CI build xử lý failure** thế nào? |
| Verification result | Provider thực sự **PASS hay FAIL** đối với Pact nào? |
| can-i-deploy | Candidate version có **đủ tương thích với môi trường đích** không? |

Một webhook event đưa Pact `c101` vào job, `p200` verify FAIL nhưng pending handling có thể không chặn provider main CI. Đó vẫn là một **không tương thích thực tế giữa c101 và p200**, không phải deploy authorization.

### 10.1. Một cảnh báo về WIP và targeted webhook

Nếu webhook job đã chọn **Pact cụ thể** từ event, không nhất thiết phải bật WIP selection; thêm WIP vào lượt targeted có thể làm job kéo theo nhiều Pact khác, kéo dài feedback và khó xác định sự kiện nào gây lỗi. Nếu webhook được thiết kế để chạy **regular suite**, WIP có thể hợp lý, nhưng cần tách kết quả Pact đích và các Pact bổ sung.

Tính năng pending/WIP và điều kiện hoạt động thay đổi theo Pact Broker, CLI và Pact JVM versions. Không suy ra chỉ cần set tên biến `PENDING=true` là tính năng được kích hoạt; dùng cấu hình được công cụ hỗ trợ và đọc kết quả thực.

## 11. Khi nào webhook không thay thế được verification thường?

Có ít nhất bốn tình huống:

### 11.1. Provider thay code nhưng consumer không publish Pact mới

`catalog-api` sửa serializer làm `price.amount` từ number thành string. Nếu không có Pact mới, **không có webhook consumer publish** để đánh thức provider verification. Chỉ provider CI thường chạy trên commit mới mới phát hiện regression.

### 11.2. Một Pact feature mới không đại diện mọi consumer production

Webhook kiểm tra Pact checkout feature `c101` nhưng không kiểm tra Pact `shipping-service@s50` đang dùng `catalog-api` ở production. Provider candidate có thể support checkout nhưng phá shipping. Release pipeline vẫn cần verify **tập consumer versions còn hoạt động**.

### 11.3. Webhook job chạy build không phải release candidate

Webhook có thể chạy provider main `p205`; sau đó release build `p206` thay đổi dependency hoặc feature flag. PASS của `p205` không tự áp dụng cho `p206`.

### 11.4. Delivery thất bại hoặc event bị bỏ lỡ

Webhook có thể không tới CI do DNS, proxy, network, quota, expired token hoặc receiver outage. Không nên để **khả năng deploy an toàn phụ thuộc hoàn toàn vào việc mọi webhook được nhận một lần**. Regular verification, scheduled reconciliation và release-time `can-i-deploy` giúp bù thiếu sót.

**Kết luận:** webhook tối ưu cho *fast feedback*, còn provider CI/release verification bảo vệ *candidate build và tập hợp phụ thuộc thực tế*.

## 12. Bảo mật webhook: không biến Pact URL thành đầu vào tùy ý

Receiver được webhook gọi là một ranh giới an ninh. Một request từ Internet hoặc mạng nội bộ **không đáng tin** nếu chưa được xác thực và kiểm tra. Nó có thể chứa URL, tên branch, provider name hoặc các trường gây thay đổi command.

### 12.1. Những rủi ro cụ thể

- **Giả mạo trigger:** kẻ khác gọi endpoint và tiêu tốn tài nguyên CI.
- **SSRF:** receiver lấy một `pactUrl` do request cung cấp rồi để job truy cập địa chỉ nội bộ không được phép.
- **Command injection:** ghép `branch`, URL hoặc tên participant trực tiếp vào shell command không escape/validate.
- **Secret leakage:** CI log URL chứa token, header Authorization hoặc body event có credential.
- **Privilege escalation:** webhook từ consumer không đáng tin có thể khởi chạy provider pipeline với quyền deploy hoặc repository write.
- **Resource exhaustion:** nhiều event/retries làm tạo hàng trăm provider jobs đồng thời.
- **Replay:** cùng request được gửi lại gây công việc thừa hoặc publish result sai khi target build đổi.

### 12.2. Kiểm soát tối thiểu

1. Xác thực nguồn bằng secret, token, chữ ký hoặc cơ chế supported của Broker/receiver; xác thực TLS.
2. Giới hạn endpoint cho đúng provider/pair và các loại event mà workflow cần.
3. Không dùng URL tùy ý từ request làm fetch target. Nếu có Pact URL, kiểm tra scheme, host allowlist, path và nguồn Broker tin cậy; tốt hơn dùng API contract reference đáng tin thay vì arbitrary URL.
4. Validate participant, version, branch và event identifiers; không ghép chuỗi raw thành shell command.
5. Cấp CI token chỉ đủ quyền đọc Pact và publish verification result; tránh quyền deploy/secrets production ở job feedback.
6. Không log credential; dùng secret store và masking.
7. Áp dụng rate limit, deduplication và concurrency control.
8. Nếu webhook payload không hợp lệ, từ chối không khởi chạy job; log sự kiện có giới hạn dữ liệu.

Một endpoint webhook **không nên tự động deploy provider** chỉ vì nhận Pact mới. Nó nên enqueue **verification job**, còn triển khai đi qua release gate riêng.

## 13. Retry, idempotency và chạy đồng thời

Webhooks thường được xử lý theo hướng **at-least-once hoặc có retry tùy hệ thống**: trong thực tế receiver phải chịu được cùng một event được gửi lại và cả event đến ngoài thứ tự mong muốn.

### 13.1. Định danh việc kiểm chứng

Một khóa idempotency khái niệm có thể gồm:

```text
provider participant
provider build version
Pact contract reference/content digest
verification mode (targeted or regular)
```

Nếu cùng dữ liệu này đã có job đang chạy hoặc đã hoàn tất có bằng chứng đầy đủ, receiver có thể tránh lặp vô ích theo chính sách. Nhưng cẩn thận: nếu một event đến sau nhưng provider build đã đổi, đó là **một cặp version khác** và phải được kiểm tra riêng; không dùng consumer version đơn lẻ làm dedupe key duy nhất.

### 13.2. Nhiều sự kiện tới liên tiếp

`checkout-service` publish `c101` rồi `c102` trong thời gian ngắn. Có thể:

- Giữ cả hai lượt nếu c101/c102 có ý nghĩa triển khai riêng.
- Gom lượt nếu mục tiêu là feedback cho *latest branch version*, nhưng phải ghi rõ đã bỏ bản nào và có chấp nhận điều đó theo release policy không.
- Chạy nối tiếp trên provider test environment dùng chung để tránh fixture xung đột.
- Dùng isolated test environment/container để chạy song song khi có đủ tài nguyên.

Không để job cũ `c101` publish result dưới provider SHA mới `p206` chỉ vì đến lúc chạy, branch HEAD đã thay đổi; job phải **pin provider artifact/version tại thời điểm bắt đầu**.

### 13.3. Thất bại giữa chừng

Ví dụ:

```text
T0: Broker gửi webhook, receiver trả 202.
T1: CI job bắt đầu và tải Pact c101.
T2: Provider verifier PASS với p205.
T3: Publish verification result lỗi 503.
T4: Job bị đánh dấu failed hoặc retry.
```

Ở T3, local PASS đã có nhưng Broker **chưa có bằng chứng**. Cần retry bước publish hoặc chạy lại job có kiểm soát, không báo compatibility PASS cho release gate. Nếu webhook bị gửi lại sau một kết quả đã publish, idempotency cần hạn chế workload nhưng không thay đổi lịch sử result một cách sai lệch.

## 14. Thiết kế CI job cho hai trigger rõ ràng

Một cách dễ vận hành là cùng **provider verification implementation** nhưng có hai **entrypoint** với policy khác nhau:

```text
REGULAR JOB
  trigger = provider commit / PR / release / schedule
  input = provider commit SHA + branch + selector policy
  pact selection = approved selector set
  validation = every required Pact/version selected, interactions > 0
  output = verification results + provider version
  gate = CI/release policy for this build

WEBHOOK JOB
  trigger = authenticated event from Pact Broker
  input = contract reference, consumer/provider identity, optional event id
  provider build = pinned SHA or artifact selected by policy
  pact selection = targeted Pact or suite proven to include it
  validation = intended contract actually verified; interactions > 0
  output = result associated with actual provider version and Pact
  gate = fast feedback; NOT an automatic production deployment
```

### 14.1. Pseudo-CI workflow cho webhook

```yaml
name: verify-pact-on-webhook
trigger:
  source: trusted-pact-broker-event
inputs:
  provider: catalog-api
  contract_reference: verified-reference-from-broker
  provider_build: immutable-provider-build
steps:
  - validate_source_and_event
  - pin_provider_artifact
  - resolve_contract_from_trusted_broker
  - run_spring_boot_provider_verifier
  - assert_target_contract_and_interactions_were_run
  - publish_verification_result_with_provider_version
  - confirm_broker_record
  - notify_consumer_and_provider_teams
```

Đây là **pseudo-YAML để mô tả kiến trúc**, không phải file GitHub Actions, GitLab CI hoặc Jenkins hợp lệ. Không copy vào CI mà không ánh xạ event authentication, dependency install và API Pact thực tế.

### 14.2. Pseudo-CI workflow thường

```yaml
name: verify-provider-on-change
trigger:
  source: provider-push-pr-release-or-schedule
inputs:
  provider_commit: immutable-provider-build
  provider_branch: actual-git-branch
steps:
  - build_and_test_provider
  - select_pacts_for_deployed_released_main_or_matching_branch
  - run_spring_boot_provider_verifier
  - assert_required_contracts_were_run
  - publish_results_for_provider_build
  - confirm_broker_records
  - if_release: can_i_deploy_for_target_environment
```

Đường thường có tiêu chí **coverage của tập Pact được chọn**; đường webhook có tiêu chí **đúng contract event cần kiểm chứng**. Cả hai cần đúng version và kiểm tra publication.

## 15. Một trường hợp webhook FAIL nhưng provider main vẫn xanh

Giả sử:

```text
Production:
  checkout-service@c100
  catalog-api@p200

Feature Pact:
  checkout-service@c101 requires availability.inStock

Webhook run on provider p200:
  Pact c101: FAIL (missing availability)

Provider main regular run:
  Pact c100: PASS
  WIP/pending c101: FAIL but job not blocked by pending policy
  Overall build: may be green under its policy
```

Không có gì mâu thuẫn khi **lượt webhook FAIL** và **provider CI tổng thể vẫn xanh** nếu job thường cấu hình pending semantics. Cần đọc rõ:

- **Verification result của c101 trên p200:** FAIL.
- **Provider CI exit status:** có thể 0 do pending handling.
- **Khả năng deploy checkout c101 với catalog p200:** không được chứng minh, có mismatch.
- **Khả năng deploy catalog p200 với checkout c100:** có thể vẫn an toàn nếu các Pact khác đều đạt.

Nếu nhóm bỏ qua chữ FAIL vì chỉ nhìn màu xanh của provider CI, sẽ hiểu sai mục đích của pending: pending giảm áp lực khi thử một hợp đồng mới, **không phải bằng chứng tương thích giả**.

## 16. Một trường hợp webhook PASS nhưng release gate vẫn chặn

`catalog-api` feature branch `p201` đã bổ sung availability và webhook verify Pact checkout `c101` PASS. Tuy nhiên:

```text
Verified pair:
  checkout-service@c101 <-> catalog-api@p201 = PASS

Production:
  checkout-service@c100
  catalog-api@p200

Candidate release:
  checkout-service@c101
  target environment: production
```

Webhook feedback cho thấy **p201 có hỗ trợ c101**. Nhưng production hiện chưa chạy p201. Nếu không có bằng chứng `p200` hỗ trợ c101, `can-i-deploy checkout-service@c101 --to-environment production` có thể chặn hoặc báo thiếu thông tin.

Quy trình có căn cứ:

1. Provider p201 hoặc bản main release tương đương phải được kiểm tra với **các consumer versions đang hoạt động**, không chỉ c101.
2. Release gate provider đánh giá `catalog-api` candidate trước khi deploy.
3. Deploy provider bản tương thích ngược, ghi nhận deployment thành công.
4. Consumer c101 hoặc main build mới được kiểm tra khả năng deploy với provider version thực tế ở production.
5. Deploy consumer và ghi nhận deployment.

**Webhook PASS không đồng nghĩa production đang chạy đúng provider build đã được verify.**

## 17. Quan hệ với can-i-deploy và record-deployment

Pact Broker lưu các Pact/verification records theo participant/version. Release pipeline có thể hỏi:

```bash
pact-broker can-i-deploy --pacticipant catalog-api --version "$PROVIDER_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Sau khi deployment provider thành công, có thể ghi nhận:

```bash
pact-broker record-deployment --pacticipant catalog-api --version "$PROVIDER_SHA" --environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Đây là ví dụ CLI cần version CLI/Broker hỗ trợ đúng flags; không chạy trực tiếp khi đọc bài. `PACT_BROKER_TOKEN` phải được cấp từ secret store của CI.

Không được nhầm ba điều:

1. Webhook delivery success.
2. Provider verification result recorded for a pair of versions.
3. Release gate allowed deployment and deployment actually completed.

Một webhook có thể giúp **điền thêm verification evidence**, còn `can-i-deploy` kiểm tra **đủ evidence liên quan với environment** và `record-deployment` cập nhật **thực trạng sau triển khai**.

## 18. Lỗi thực tế: đọc log để biết pipeline đang đi sai đường

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| Consumer publish Pact nhưng không có webhook | Event subscription sai, nội dung không đổi, webhook chưa active, policy event không khớp | Kiểm tra loại event và điều kiện phát của Broker |
| Broker báo webhook gửi thành công, không có CI job | Receiver chỉ trả 200 mà không enqueue hoặc queue lỗi | Kiểm tra receiver/dispatch logs, không kết luận PASS |
| Webhook CI chạy nhưng verify Pact main cũ | Job dùng selectors thông thường không bao gồm event Pact | Kiểm tra exact contract/version và selected Pact list |
| Webhook job PASS với 0 tests | JUnit không khám phá test hoặc Pact selector rỗng | Kiểm tra interaction count, fail job khi không có Pact đích |
| Webhook verify FAIL, provider main CI xanh | Pending handling hoặc selector set khác nhau | Tách verification result với CI exit policy |
| Webhook PASS, can-i-deploy UNKNOWN | Result không publish, version sai hoặc thiếu deployed-consumer evidence | Kiểm tra Broker matrix, publish đúng version |
| Webhook PASS với main p205, production p200 | Job verify nhầm mục tiêu cho release decision | Dùng đúng provider candidate/môi trường; không suy diễn |
| Webhook chạy nhiều lần cho cùng Pact | Retry, duplicate event, nhiều subscriptions | Dedupe theo provider build + Pact reference |
| Lượt webhook nhận Pact URL bất thường | URL không được validate, nguồn giả mạo | Authentication và allowlist; tránh SSRF |
| Publish result bị 401/403 | Secret thiếu/quyền sai | Kiểm tra quyền CI token |
| Publish result vào provider name khác | `@Provider` hoặc metadata sai | Giữ participant name ổn định |
| Job bắt đầu từ webhook nhưng gọi provider source branch HEAD khác | Race giữa event và checkout provider code | Pin provider SHA/artifact ở job start |
| Regular run chậm hoặc overload vì WIP | Quá nhiều Pact được chọn/fixture nặng | Phân nhóm, theo dõi coverage, tối ưu selection |
| Không bắt được breaking change do provider commit | Chỉ chạy webhook consumer events | Bổ sung provider commit/release verification |
| Webhook nhận dữ liệu nhạy cảm bị log | Log toàn bộ headers/body hoặc URL token | Redact và hạn chế retention/permissions |

### 18.1. Runbook điều tra theo lớp

```text
Event thực sự xảy ra trên Pact Broker?
  |
  +-- Không -> xem consumer publish/version/content
  |
  +-- Có -> webhook subscription có gửi đến CI?
                |
                +-- Không -> kiểm tra event config/network
                |
                +-- Có -> receiver xác thực và enqueue job?
                            |
                            +-- Không -> sửa auth/dispatch
                            |
                            +-- Có -> job dùng đúng provider build?
                                       |
                                       +-- Không -> pin SHA/artifact
                                       |
                                       +-- Có -> chọn đúng Pact của event?
                                                  |
                                                  +-- Không -> sửa selection/URL resolution
                                                  |
                                                  +-- Có -> interactions được verify?
                                                             |
                                                             +-- Không -> sửa test discovery
                                                             |
                                                             +-- Có -> publish result đúng version?
                                                                        |
                                                                        +-- Không -> sửa metadata/auth
                                                                        |
                                                                        +-- Có -> xem compatibility/release gate
```

Runbook này tách lỗi **delivery**, **dispatch**, **selection**, **test execution**, **publication** và **deployability**. Không nên sửa code provider khi nguyên nhân là webhook URL bị chặn firewall.

## 19. Đối chiếu với Spring Cloud Contract

Trong hệ sinh thái Java/Spring, Spring Cloud Contract (SCC) thường dùng DSL để sinh provider tests/stubs, có thể dùng artifact repository và CI để phản hồi thay đổi ở contract.

Nhưng **Pact Broker webhook** là cơ chế sự kiện xoay quanh **Pact contract/version và verification records**. Không được giả định một SCC stub JAR mới được publish lên Maven repository sẽ tự sinh Pact Broker webhook event.

| Vấn đề | Pact + Broker webhook | Spring Cloud Contract |
|---|---|---|
| Hợp đồng | Consumer Pact JSON theo participant pair | Groovy/YAML DSL hoặc contract source được cấu hình |
| Event nguồn | Broker event về Pact/version/verification | CI/artifact repository event tùy hệ thống |
| Trigger | Broker webhook tới provider CI | Pipeline tự cấu hình từ Git/build/artifact events |
| Provider verification | Pact verifier tải Pact được chọn | SCC Verifier sinh provider tests từ DSL |
| Result publication | Pact verification records gắn provider version | Không tự tạo Pact Broker result nếu không có tích hợp |
| Selectors/pending/WIP | Cơ chế Pact Broker/verifier khi được hỗ trợ | Không mặc định có cùng semantics |
| Release gate | `can-i-deploy` theo Broker + environment records | Cần CI/artifact/release policy phù hợp |

Có thể dùng SCC cho stub testing nội bộ và Pact cho tích hợp cross-team. Nhưng phải xác định source of truth, tránh duy trì hai hợp đồng khác nhau trên cùng endpoint mà không đồng bộ. Một SCC test PASS không thay thế bằng chứng Pact provider verification đã publish vào Broker.

## 20. Bài tập: phân loại năm lượt chạy

### Tình huống A — provider push lên main

`catalog-api@p300` đổi Jackson serializer, CI chạy verifier với Pact của deployed consumers và main branch. Đây là **lượt xác minh thường**. Mục tiêu là chặn regression trên **provider build p300**. Nếu tất cả Pact cần bảo vệ PASS và results publish đúng version, đây là bằng chứng phù hợp cho provider release gate.

### Tình huống B — consumer feature publish Pact mới

`checkout-service@c400` publish Pact thêm `availability.inStock`; Broker webhook gọi job catalog. Job chỉ verify Pact c400 trên `catalog-api@p300` và báo FAIL.

Đây là **lượt webhook**. Nó cung cấp feedback sớm về nhu cầu mới; không tự nói p300 vừa phá cũ. Nếu c400 chưa deploy và p300 vẫn tương thích các consumer production, main release policy có thể khác với yêu cầu của c400.

### Tình huống C — webhook 200 nhưng không có verification

Broker gửi webhook và receiver trả 200. Queue dispatcher bị lỗi nên không tạo job; Broker không có result mới.

Đây **không phải lượt provider verification thành công**. Phải điều tra receiver/queue và retry an toàn; thông báo delivery OK chỉ phản ánh HTTP acceptance.

### Tình huống D — webhook test pass trên feature build, release candidate khác

`catalog-api@p301` trên feature branch verify c400 PASS. Merge main tạo `p302` với dependency khác. Release gate muốn deploy p302.

Không được dùng PASS của p301 làm bằng chứng cho p302 khi p302 là artifact khác. Cần verify p302 với Pact liên quan và publish result gắn p302 trước khi hỏi `can-i-deploy`.

### Tình huống E — WIP Pact thất bại nhưng provider job xanh

Provider regular CI tải Pact của production (PASS) cộng một WIP Pact (FAIL). Pending policy cho phép job tiếp tục thành công.

**Kết luận đúng:** feedback WIP là FAIL, không có compatibility cho candidate consumer đó trên provider build hiện tại; CI pass policy chỉ nói release checks cho các hợp đồng đã cam kết chưa bị chặn. Khi consumer muốn deploy, phải có provider version phù hợp.

## 21. Checklist xây dựng hai đường xác minh đáng tin

- [ ] Đã phân biệt trigger provider commit/PR/release với trigger Pact Broker webhook.
- [ ] Đã xác định mục tiêu của từng job: bảo vệ deployed consumers hay feedback Pact mới.
- [ ] Pact Broker webhook subscription chọn đúng loại event và provider pair.
- [ ] Không nhầm `contract content changed` với mọi application version mới cần verification.
- [ ] Receiver xác thực nguồn, chỉ chấp nhận event/participant hợp lệ.
- [ ] Pact reference/URL từ webhook được kiểm tra domain/nguồn; không cho tùy ý fetch nội bộ.
- [ ] Webhook job chỉ enqueue verification; không tự động deploy.
- [ ] Provider build/version được pin rõ, không dùng HEAD thay đổi giữa job.
- [ ] Consumer SHA từ event không bị dùng nhầm làm provider version.
- [ ] Job webhook chọn đúng Pact được event nhắc tới hoặc chứng minh suite bao gồm nó.
- [ ] Job regular chọn đúng tập Pact theo selectors và target environment.
- [ ] Hai job kiểm tra số Pact/interactions; 0 interactions không được coi là PASS.
- [ ] Provider state/fixture độc lập và cô lập, không sử dụng production database.
- [ ] Matching rules giữ đúng nhu cầu consumer, không nới matcher để ép test xanh.
- [ ] Pending/WIP semantics được ghi rõ và phân biệt với verification outcome.
- [ ] Publish results bật đúng nơi có immutable build identity và quyền truy cập thích hợp.
- [ ] Broker đã ghi nhận result cho đúng Pact, provider name/version và branch.
- [ ] Webhook HTTP 2xx, CI result và Broker verification record được theo dõi riêng.
- [ ] Có retry/deduplication cho event lặp và xử lý event out-of-order.
- [ ] Có giới hạn concurrency/rate limit để tránh quá tải provider CI.
- [ ] Consumer feature feedback không thay thế regression checks của provider commits.
- [ ] Release pipeline chạy `can-i-deploy` với đúng participant/version/environment.
- [ ] Sau khi deploy thành công, Broker nhận deployment record đúng version.
- [ ] Có reconciliation/scheduled verification khi webhook bị bỏ lỡ.
- [ ] Secrets không xuất hiện trong Pact payload, webhook body, URL logs hoặc CI output.
- [ ] Nếu dùng SCC, đã phân biệt SCC artifact events với Pact Broker webhook events.

## Kết luận

**Lượt xác minh thường** bắt nguồn từ vòng đời provider và trả lời khả năng tương thích của **một provider build với tập hợp những consumer versions cần bảo vệ**. **Lượt được webhook kích hoạt** bắt nguồn từ sự kiện hợp đồng ở Pact Broker và tối ưu cho **phản hồi sớm về Pact consumer mới**, thường hướng tới hợp đồng mà sự kiện chỉ định. Hai đường có thể chạy cùng Pact JVM provider verifier và cùng provider state logic, nhưng phải quản lý riêng **trigger, contract selection, provider build identity và kết quả cần chứng minh**.

Một luồng CI/CD đáng tin là: consumer publish Pact với version bất biến → Broker phát sự kiện thích hợp → receiver xác thực và chạy verification thật → result được publish đúng provider version → provider CI thường vẫn bảo vệ regression theo selectors → `can-i-deploy` đánh giá môi trường đích → ghi nhận deployment sau khi thực sự triển khai. Đặc biệt, **webhook nhận 2xx không phải test PASS; CI xanh do pending không phải Pact tương thích; và một PASS trên provider build khác không phải bằng chứng deploy**. Giữ được ba ranh giới đó giúp nhóm Java/Spring phát hiện breaking change sớm mà không tạo cảm giác an toàn giả từ những lượt chạy không đúng mục tiêu.

