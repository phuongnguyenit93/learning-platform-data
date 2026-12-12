# Khai báo nhánh chính cho từng pacticipant

Một hệ thống dùng Pact Broker thường có nhiều repository Java/Spring và nhiều cách đặt tên nhánh: `OrderService` dùng `main`, `InventoryService` vẫn dùng `master`, còn `ShippingService` chọn `trunk`. Nếu provider CI chỉ chọn “Pact mới nhất trên nhánh `main`” cho tất cả consumer, những contract mới nhất của `InventoryService` hoặc `ShippingService` có thể bị bỏ sót. Ngược lại, một tên nhánh được suy đoán sai có thể khiến pipeline không xác minh tương tác nào nhưng vẫn tạo cảm giác an toàn.

**Pact Broker cho phép xác định nhánh chính (main branch) riêng cho từng pacticipant.** Nhánh chính này là thông tin để Broker và các consumer version selectors xác định đường phát triển chính của **chính ứng dụng đó**; nó không phải một cài đặt Git toàn cục và không thay thế việc publish version/branch hoặc chạy provider verification.

Bài học giải thích cách khai báo, sử dụng, kiểm tra và bảo trì nhánh chính trong Pact Broker, với ví dụ Pact JVM/JUnit Jupiter, Spring Boot và CI/CD. Trọng tâm là tránh nhầm bốn lớp thông tin: **tên pacticipant, main branch của pacticipant, branch gắn với application version và môi trường đã triển khai**.

## 1. Pacticipant và main branch: ranh giới của cấu hình

**Pacticipant** là danh tính logic của một ứng dụng tham gia contract testing. Ví dụ:

- `OrderService`: consumer của Inventory API, cũng có thể là provider cho Billing API.
- `InventoryService`: provider của hợp đồng do OrderService hoặc ShippingService công bố.
- `ShippingService`: consumer của Inventory API.

Mỗi pacticipant có lịch sử application versions, branches, Pact content và verification results riêng trong Broker. **Main branch** là tên nhánh mà đội sở hữu ứng dụng coi là đường phát triển chính của ứng dụng ấy, chẳng hạn `main`, `master` hoặc `trunk`.

Ví dụ một chính sách hợp lệ:

| Pacticipant | Main branch khai báo trong Broker | Lý do minh họa |
|---|---|---|
| `OrderService` | `main` | Repository đã dùng nhánh mặc định mới |
| `InventoryService` | `master` | Repository vẫn duy trì nhánh chính cũ |
| `ShippingService` | `trunk` | Nhóm áp dụng trunk-based development |

Không cần, và thường **không nên**, ép mọi pacticipant dùng cùng tên nhánh chỉ để thuận tiện cho Broker. Điều quan trọng là Broker được thông báo đúng tên mà dự án thực sự dùng.

### 1.1. Cấu hình là theo ứng dụng, không theo cặp consumer–provider

Nếu OrderService vừa tiêu thụ Inventory API vừa cung cấp Order API cho BillingService, `OrderService` vẫn là **một pacticipant** có main branch của chính nó. Main branch không thay đổi theo việc OrderService đóng vai consumer hay provider ở từng interaction.

```mermaid
flowchart LR
    B[BillingService] -->|consumer của| O[OrderService]
    O -->|consumer của| I[InventoryService]
    S[ShippingService] -->|consumer của| I
```

Nếu các repository độc lập thật sự được phát hành cùng một artifact/service, cần thống nhất một tên pacticipant ổn định. Nếu chúng build và deploy độc lập, có thể là các pacticipant khác nhau. Main branch được cấu hình theo **ranh giới ứng dụng có vòng đời phiên bản riêng**, không theo số controller, topic hay đường dẫn API.

## 2. Phân biệt bốn khái niệm dễ bị nhập làm một

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Pacticipant** | `OrderService` | Ứng dụng nào? |
| **Main branch của pacticipant** | `main` | Nhánh nào được xem là nhánh phát triển chính của ứng dụng ấy? |
| **Branch của application version** | `feature/reservation-expiry` | Version cụ thể này được ghi nhận thuộc nhánh phát triển nào? |
| **Application version** | `6c91a2f...` | Commit/build bất biến nào? |
| **Pact content** | Các interaction OrderService cần ở InventoryService | Consumer version này yêu cầu provider đáp ứng những gì? |
| **Environment** | `production` | Version nào thực sự được triển khai/phát hành ở đâu? |

Main branch và branch của một version **không giống nhau**:

```text
Pacticipant: OrderService
Main branch: main

Version 7a... on branch main
Version 8b... on branch feature/reservation-expiry
Version 9c... on branch main
```

Tất cả các version vẫn thuộc `OrderService`. Chỉ những version có quan hệ branch thích hợp mới thuộc nhánh được chọn. Khai báo `main` là main branch không biến mọi version của ứng dụng thành version trên `main`.

### 2.1. Nhánh chính không phải application version

Sử dụng `main` làm application version là lỗi:

```text
SAI:
  consumer-app-version = main

ĐÚNG HƠN:
  consumer-app-version = <commit SHA hoặc build ID bất biến>
  branch               = main
```

Khi commit trên main thay đổi, version string `main` không xác định được nội dung build đã chạy test. Provider verification và `can-i-deploy` cần bằng chứng của đúng application version. Do đó branch và version phải được truyền như **hai thuộc tính khác nhau**.

### 2.2. Nhánh chính không phải môi trường production

Một version trên main có thể chưa từng deploy. Một version trên release branch lại có thể đang chạy production. Vì vậy:

- `mainBranch=true` cho biết cách chọn version trong lịch sử phát triển.
- `deployedOrReleased=true` hướng tới các version đang được ghi nhận deployed/released.
- `can-i-deploy --to-environment production` kiểm tra bằng chứng liên quan môi trường đích.

Ba ý nghĩa này có thể bổ sung cho nhau, nhưng **không thay thế nhau**.

## 3. Vì sao Broker cần biết nhánh chính?

Trong quy trình consumer-driven, provider thường muốn chạy verification với những Pact sau:

1. Contract mà consumer mới nhất trên **nhánh chính của consumer** yêu cầu.
2. Contract của các consumer versions đang deployed hoặc released mà provider phải giữ tương thích.
3. Contract mới của feature branch đang phối hợp với provider, nếu nhóm chủ động kiểm tra trước.
4. Contract WIP liên quan, tùy chính sách để nhận biết nhu cầu tương lai.

Nếu các ứng dụng dùng tên nhánh khác nhau, selector viết cứng `branch=main` cho mọi consumer không biểu diễn chính xác “nhánh chính của từng consumer”.

Ví dụ, InventoryService verification muốn chọn:

```text
OrderService   latest from main
ShippingService latest from trunk
BillingService latest from master
```

Đó là ý định theo **main branch của từng pacticipant**, không phải chọn cùng một string `main` cho tất cả.

Nhóm có thể dùng consumer version selector tương đương:

```json
{
  "mainBranch": true
}
```

Trong cách diễn giải selector này, Broker xác định main branch theo **metadata của từng consumer pacticipant**. Đây là lý do cần khai báo main branch chính xác, ngay cả khi provider repository của bạn luôn dùng `main`.

**Đừng đánh đồng:** `mainBranch: true` và `branch: "main"` chỉ có thể cho cùng kết quả trong một số trường hợp, không phải là hai cách viết có nghĩa như nhau cho mọi pacticipant.

## 4. Main branch trong Broker có tự đồng bộ từ Git không?

Không nên giả định. Git hosting (GitHub, GitLab, Azure Repos...) có khái niệm default branch của repository. Pact Broker giữ khái niệm main branch của **pacticipant**.

Các hệ thống có thể có cùng tên ban đầu, nhưng đó là sự thống nhất **do đội dự án cấu hình**, không phải một bảo đảm rằng Broker tự theo dõi mọi lần đổi default branch của Git.

Ví dụ:

```text
Git repository InventoryService:
  default branch = trunk

Pact Broker:
  pacticipant InventoryService
  main branch = master    <-- metadata đã cũ
```

Khi một provider selector yêu cầu “latest from main branch”, nó có thể tìm theo `master` đã cũ thay vì `trunk` đang phát triển. Điều này có thể khiến verification bỏ lỡ contract mới hoặc cho kết quả không đại diện.

**Nguyên tắc vận hành:** khi đổi default branch trong Git, kiểm tra và cập nhật main branch của pacticipant tương ứng trong Broker, đồng thời sửa pipeline publish/verify liên quan. Đừng chỉ đổi tên branch Git rồi cho rằng contract workflow tự di chuyển theo.

## 5. Chuẩn bị trước khi khai báo

Trước khi cập nhật Broker, hãy ghi rõ trong tài liệu vận hành của đội:

| Thông tin | Câu hỏi phải trả lời |
|---|---|
| Pacticipant name | Tên ứng dụng trong `@Pact`, `@Provider` và Broker có thống nhất không? |
| Main branch thật | Repository hiện phát triển chính trên `main`, `master` hay `trunk`? |
| Version identity | Dùng Git commit SHA, build ID hay release ID bất biến? |
| CI publish branch | Pipeline có truyền branch thực của từng build khi publish Pact không? |
| Provider version branch | Khi publish verification results, branch provider có được ghi nhận đúng không? |
| Contract selectors | Provider sẽ lấy latest consumer main branch, deployed/released, matching branch hay các selector khác? |
| Broker permissions | Identity CI nào được phép tạo/cập nhật metadata pacticipant? |
| Deployment recording | Pipeline nào ghi nhận version thực sự deployed hoặc released? |

Nếu không thống nhất pacticipant name trước, bạn có thể cập nhật main branch cho `InventoryService` nhưng application thực tế publish theo tên `inventory-service`, làm hai lịch sử không liên kết.

### 5.1. Không đổi tên pacticipant để sửa sai branch

Một cách sửa sai:

```text
InventoryService (mainBranch=master)
     |
Đổi thành InventoryServiceMain
     |
Hy vọng Broker dùng branch main mới
```

Cách này có thể tạo **một pacticipant khác**, tách lịch sử Pact và verification results. Cần giữ danh tính ứng dụng, cập nhật thuộc tính main branch của chính nó. Đổi tên pacticipant chỉ nên làm theo một quy trình migration danh tính thực sự được phê duyệt.

## 6. Khai báo main branch bằng Pact Broker CLI

Với Pact Broker CLI có hỗ trợ lệnh `create-or-update-pacticipant`, nhóm có thể tạo hoặc cập nhật metadata của pacticipant và chỉ rõ nhánh chính.

Ví dụ cho ba ứng dụng độc lập:

```bash
pact-broker create-or-update-pacticipant \
  --name "OrderService" \
  --main-branch "main"

pact-broker create-or-update-pacticipant \
  --name "InventoryService" \
  --main-branch "master"

pact-broker create-or-update-pacticipant \
  --name "ShippingService" \
  --main-branch "trunk"
```

Đây là **các lệnh minh họa** để đưa vào công cụ quản trị được đội dùng; không phải những lệnh đã được thực thi trong bài học. Tên flags/CLI version, xác thực, quyền và cách truy cập Broker cần đối chiếu với bản cài thực tế. Cách làm tương tự có thể thực hiện qua khả năng quản trị của Broker UI/API nếu tổ chức hỗ trợ.

Các lệnh trên không có nghĩa:

- Chúng tạo Git branch mới.
- Chúng chuyển code giữa các branch.
- Chúng tự tạo consumer Pact JSON.
- Chúng tạo application version mới.
- Chúng tự chạy provider verification.
- Chúng ghi nhận deployment lên production.

Chúng thay đổi **cấu hình nhánh chính của pacticipant trên Broker**, làm cơ sở cho những selector liên quan.

### 6.1. Đường kết nối và credential

Một cấu hình CI được ưu tiên:

```text
PACT_BROKER_BASE_URL = https://pact-broker.example.test
PACT_BROKER_TOKEN    = lấy từ CI secret store
```

Không lưu token thật trong repository, Pact artifact, command history hay ví dụ hiển thị trên màn hình. Đội có thể sử dụng biến môi trường hoặc tham số cấu hình phù hợp với CLI đã chốt. Identity thực hiện `create-or-update-pacticipant` cần quyền quản lý metadata pacticipant, nhưng consumer CI thông thường **không cần** quyền admin toàn Broker.

Nên tách:

- **Bootstrap/admin pipeline:** khai báo danh tính pacticipant và main branch.
- **Consumer CI:** chạy consumer contract test, publish Pact với version/branch.
- **Provider CI:** đọc Pact, chạy verification và publish kết quả.
- **Deploy CI:** đánh giá `can-i-deploy` và record deployment/release.

Việc tách quyền giúp tránh một pipeline ứng dụng vô tình đổi main branch của ứng dụng khác.

## 7. Khai báo không đủ: phải gắn branch khi publish Pact

Giả sử Broker đã có:

```text
OrderService:
  main branch = main
```

Nhưng consumer CI publish Pact chỉ với version:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "6c91a2f" 
```

Nếu workflow không cung cấp hoặc không xác định được branch cho consumer version, các selector dựa trên branch có thể **không tìm được** version như dự kiến. Thiết lập `mainBranch=main` trên pacticipant không tự biến một version chưa được ghi branch thành version thuộc main.

Ví dụ publish đúng thông tin:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "6c91a2f" \
  --branch "main"
```

Ví dụ này giả định thư mục `build/pacts` chứa Pact được tạo từ **chính commit 6c91a2f**; Broker URL/token được cấu hình riêng. Với Maven, đường dẫn output có thể là `target/pacts`; với Gradle plugin, nhóm cũng có thể dùng tác vụ publish riêng. Điều quan trọng là **version bất biến và branch gắn đúng cùng build**.

### 7.1. Trường hợp publish một feature branch

OrderService có bản thử nghiệm trên `feature/reservation-expiry`:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "a27f3d1" \
  --branch "feature/reservation-expiry"
```

Sau lệnh này:

- Application version `a27f3d1` thuộc OrderService và branch tương ứng.
- Main branch của OrderService **vẫn là `main`**.
- Pact content của feature branch có thể mới và cần provider verification theo workflow branch thử nghiệm.
- Selector `mainBranch=true` không có nghĩa tự chọn mọi feature branch có Pact mới hơn.

Để kiểm tra feature contract, provider CI có thể dùng matching-branch selector hoặc chọn branch cụ thể tùy quy trình. Không nên thay main branch của cả pacticipant thành `feature/reservation-expiry` chỉ để chạy một thử nghiệm.

### 7.2. Tránh dùng branch thay cho commit SHA

Một lỗi phổ biến:

```text
consumer-app-version = feature/reservation-expiry
branch               = feature/reservation-expiry
```

Branch là nhãn di chuyển khi có commit mới; nếu dùng làm application version, nhiều bản build có thể bị trộn. Dùng version bất biến (commit/build ID) rồi gắn branch thực của nó.

## 8. Một bản ứng dụng có thể gắn nhiều thông tin nhánh

Trong Git, cùng commit có thể nằm trên nhiều branch sau merge. Cách ghi branch cho application version tùy workflow của Broker và pipeline publish; quan hệ branch là metadata phát triển, **không thay thế định danh commit**.

Ví dụ một commit `8f22aa9` được cherry-pick hoặc build lại trên release branch. Cần xem mã build và provenance thực sự thay vì tự gán phiên bản release cùng string chỉ vì source có vẻ tương tự. Nếu hai binary không tương đương, chính sách version phải phân biệt chúng.

Các điều cần quyết định:

- Branch nào được ghi khi chạy job từ pull request?
- Nếu pipeline CI chạy tại detached HEAD, branch nguồn được xác định thế nào?
- Khi merge squash, Pact của commit feature có tương đương Pact của merge commit không?
- Có cần publish Pact lại từ merge commit trên main không?
- Nếu một build được phát hành từ tag, làm sao truy vết branch gốc và artifact tương ứng?

Tập trung vào **tính chính xác của metadata**, không cố làm mọi branch/version trông giống main.

## 9. Các consumer version selectors và ý nghĩa của main branch

Provider verification có thể yêu cầu Broker chọn contract theo những tiêu chí khác nhau. Cấu hình có thể được diễn đạt ở mức logic như sau:

```json
{
  "consumerVersionSelectors": [
    {"mainBranch": true},
    {"deployedOrReleased": true}
  ]
}
```

Đây là **biểu diễn ý tưởng selector**, không phải tuyên bố mọi bản Pact JVM, file YAML hoặc annotation đều nhận nguyên object JSON này ở cùng một vị trí. Tùy Pact JVM/JUnit 5/Broker CLI, nhóm phải dùng API/annotation/system property thực tế mà phiên bản đang cài hỗ trợ.

Ý nghĩa:

- `mainBranch: true`: chọn Pact của phiên bản consumer được xác định theo **nhánh chính đã cấu hình cho từng consumer pacticipant**.
- `deployedOrReleased: true`: xem những consumer versions đã được ghi nhận deployed hoặc released, giúp bảo vệ client còn thực sự được dùng.
- Các selector có thể phối hợp để vừa phát hiện nhu cầu mới trên main vừa giữ tương thích với các version đang hoạt động.

Lưu ý: selector không tạo contract, không sửa code provider và không “chứng minh tương thích” bằng chính thao tác chọn. Nó chỉ quyết định **Pact nào được đưa vào verification**.

### 9.1. So sánh mainBranch, branch, matchingBranch

| Selector/ý niệm | Dùng khi nào | Cẩn thận |
|---|---|---|
| `mainBranch: true` | Verify latest contract trên nhánh chính được khai báo **theo từng consumer** | Sai main branch metadata có thể chọn sai hoặc thiếu Pact |
| `branch: "main"` | Chỉ đích danh nhánh có tên `main` | Không phù hợp với consumer có main branch là `master`/`trunk` |
| `matchingBranch: true` | Provider feature branch muốn kiểm tra Pact ở consumer branch **cùng tên** trong workflow phối hợp | Cần provider version branch được xác định; không phải “branch nào cũng match” |
| `deployedOrReleased: true` | Giữ tương thích với consumer versions đang sử dụng | Cần môi trường/deployment/release được record |
| WIP-related selection | Nhận biết những Pact mới cần xử lý | Không đồng nghĩa đã compatible; phải đọc outcome/pending policy |

Ví dụ provider ở branch `feature/reservation-expiry` và consumer OrderService cũng có branch cùng tên: `matchingBranch` có thể giúp provider xác minh contract mới khi cả hai nhóm phát triển đồng thời. Nhưng khi không có branch trùng tên, hệ thống cần chiến lược fallback rõ (ví dụ thêm main branch selector) chứ không được mặc định “không chọn gì” là pass.

### 9.2. Cần main branch ở provider hay chỉ ở consumer?

Cần khai báo main branch cho **mọi pacticipant** theo chính sách, vì một pacticipant có thể làm consumer trong quan hệ này và provider trong quan hệ khác. Selector `mainBranch:true` dùng khi lấy consumer versions; trong tương lai một provider hiện tại cũng có thể publish Pact với vai trò consumer.

Ví dụ InventoryService đang là provider cho OrderService nhưng cũng gọi PricingService. Khi InventoryService publish Pact của mình với PricingService, main branch `master` của InventoryService sẽ có ý nghĩa trong selector của PricingService provider CI.

Do đó khai báo main branch cho từng pacticipant là một công việc quản trị danh tính ứng dụng, không chỉ “định nghĩa cho những service đang đóng vai consumer hôm nay”.

## 10. Luồng kiểm thử minh họa trong Java/Spring

Ở phía OrderService, một Pact JVM consumer test khai báo danh tính hai ứng dụng:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "OrderService",
        provider = "InventoryService"
    )
    RequestResponsePact reserve(PactDslWithProvider pact) {
        return pact
            .given("SKU-1304 has at least two units available")
            .uponReceiving("a reservation for available stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-1304")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-1304")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserve")
    void shouldReserve(MockServer server) {
        InventoryClient client =
            new InventoryClient(server.getUrl());

        ReservationResponse response =
            client.reserve("SKU-1304", 2);

        assertEquals("RESERVED", response.status());
    }
}
```

Ví dụ rút gọn imports và giả định `InventoryClient`, `ReservationResponse` là lớp HTTP adapter/DTO thực của consumer. Trong dự án cần đăng ký JUnit Platform và Pact JVM consumer JUnit 5 extension phù hợp.

Code này xác định:

- Pacticipant consumer = `OrderService`.
- Pacticipant provider = `InventoryService`.
- Nội dung hợp đồng: tương tác `POST /api/reservations` và response cần thiết.

**Code này không khai báo main branch hoặc application version.** Hai thuộc tính ấy thuộc công việc publish/version metadata tại CI/Broker. Nhánh Git hiện tại cũng không phải thành phần mặc định của annotation `@Pact`.

### 10.1. Provider verification dùng selectors được cấu hình

InventoryService Spring Boot có thể chạy Pact provider test với JUnit Jupiter:

```java
@Provider("InventoryService")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setup(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-1304 has at least two units available")
    void available() {
        inventoryTestFixture.replaceAvailable("SKU-1304", 5);
    }
}
```

Đoạn ví dụ tập trung vào cơ chế verification; **còn thiếu cấu hình nguồn Pact từ Broker** và các imports/test fixtures của dự án. `inventoryTestFixture` là tiện ích tự xây, không phải API của Pact. Khi đưa vào môi trường thực, dùng tích hợp Broker của Pact JVM phiên bản tương ứng để khai báo selectors main branch/deployed/matching branch và cung cấp provider version/branch.

Tránh đoán một annotation constructor hoặc overload selector nếu phiên bản Pact JVM đang dùng chưa được chốt. Điều không thay đổi là verifier phải tải đúng Pact, thiết lập provider state, gọi ứng dụng thật, so response theo matching rules và publish result cho đúng provider version.

## 11. Luồng từ khai báo main branch đến kết quả verification

```mermaid
sequenceDiagram
    participant A as Nhóm sở hữu pacticipant
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    A->>B: Khai báo OrderService.mainBranch = main
    C->>C: Build OrderService commit 6c91a2f
    C->>C: Chạy Pact consumer tests
    C->>B: Publish Pact + version 6c91a2f + branch main
    P->>B: Chọn latest consumer main branch
    B-->>P: Pact từ OrderService/main
    P->>P: Setup provider states
    P->>P: Verify trên InventoryService build I-22
    P->>B: Publish verification result + provider version I-22
    Note over B: Có bằng chứng phiên bản / nội dung contract
```

Trong workflow này có ba thao tác khác nhau:

1. **Khai báo main branch**: xác định nhánh chuẩn cho pacticipant, được thực hiện khi bootstrap hoặc đổi chính sách.
2. **Publish Pact với version và branch**: cập nhật hợp đồng của từng build consumer.
3. **Provider verification và publish result**: kiểm tra implementation provider với những Pact đã chọn.

Nếu bước 1 đúng nhưng bước 2 không gắn branch, selector có thể thiếu dữ liệu. Nếu hai bước đầu đúng nhưng provider không chạy verification, Broker vẫn chưa có bằng chứng tương thích. Nếu provider chạy nhưng không gắn đúng version, `can-i-deploy` có thể không sử dụng được kết quả cho build sắp triển khai.

## 12. Ví dụ nhiều pacticipant với các nhánh chính khác nhau

Hãy xét dữ liệu giả định:

```text
OrderService
  mainBranch = main
  version O-1, branch main, Pact P1
  version O-2, branch feature/expire, Pact P2

InventoryService
  mainBranch = master
  version I-1, branch master
  version I-2, branch feature/expire

ShippingService
  mainBranch = trunk
  version S-1, branch trunk, Pact S1
  version S-2, branch feature/label, Pact S2
```

Nếu InventoryService provider CI chọn `mainBranch: true` cho các consumer của nó, ví dụ OrderService và ShippingService, kỳ vọng logic là chọn các hợp đồng có ý nghĩa từ:

```text
OrderService / main  -> P1
ShippingService / trunk -> S1
```

Không phải:

```text
OrderService / main   -> P1
ShippingService / main -> (không có)
```

Giả định quan trọng: các Pact version đã được publish có branch đúng và Broker/selector đang dùng hỗ trợ ý nghĩa `mainBranch` như mô tả. Nếu ShippingService chưa từng publish Pact từ `trunk`, việc khai báo `trunk` không tự sinh Pact `S1`.

### 12.1. Provider master không bắt consumer cũng phải master

InventoryService có main branch `master`. Điều đó không có nghĩa nó chỉ được verify consumer branch `master`. Provider version branch và consumer selectors đóng vai trò khác nhau.

Một InventoryService build trên `master` có thể cần verify:

- OrderService latest from `main`.
- ShippingService latest from `trunk`.
- Những consumer versions đang deployed/released tại production.
- Pact mới trên branch feature phối hợp, nếu quy trình có yêu cầu riêng.

Tên main branch của provider **không phải quy tắc chọn main branch của consumer**. Mỗi pacticipant tự mang metadata nhánh chính của nó.

## 13. Trường hợp không khai báo hoặc khai báo sai main branch

Có ba lỗi phổ biến:

### 13.1. Broker chưa biết main branch chính xác

```text
OrderService default branch trên Git = main
OrderService mainBranch trên Broker = (chưa thiết lập rõ)
```

Không nên dựa vào giả định về **giá trị mặc định của một phiên bản Broker cụ thể**. Nếu chính sách cần chọn main branch, hãy cấu hình minh thị, kiểm tra metadata đã lưu và xác nhận selector chọn đúng Pact sau khi publish. Các bản Broker hoặc quy trình migration có thể có behavior mặc định khác nhau.

### 13.2. Metadata vẫn trỏ tên nhánh cũ

```text
Git default branch: main
Broker mainBranch: master
Latest Pact publication: branch main
```

Verifier có thể nhìn contract trên `master` nếu còn lịch sử, hoặc không tìm được Pact phù hợp. Rủi ro lớn hơn lỗi rõ ràng là **chạy một tập Pact cũ nhưng CI vẫn xanh**.

Cách xử lý: sửa main branch metadata, bảo đảm consumer publish branch mới, rồi xem lại danh sách interaction được verifier tải. Không chỉ thay tên branch trong CI provider.

### 13.3. Có mainBranch nhưng version không có branch

```text
Pacticipant mainBranch = main
Consumer version O-3 được publish không có branch
```

Selector branch-based không có đủ liên kết để nhận diện O-3 là phiên bản trên main. Cần cập nhật workflow publish/metadata bằng API/CLI hỗ trợ ở version hiện tại và bảo đảm các build mới luôn ghi branch chính xác. Không nên sửa lịch sử một cách tùy tiện làm version bất biến bị gán sai provenance.

### Dấu hiệu nhận biết

- Provider CI thông báo tải 0 Pact/0 interaction.
- Consumer vừa publish hợp đồng mới nhưng provider verifier không chạy interaction mới.
- Broker UI hiển thị main branch khác default branch của repository.
- `mainBranch:true` chọn một version cũ hơn mong đợi.
- Feature Pact được verify, nhưng latest main Pact lại bị bỏ sót.
- `can-i-deploy` nói thiếu verification mặc dù một pipeline cũ từng chạy xanh.

Trước khi sửa code, kiểm tra **pacticipant name → main branch → consumer version → branch → Pact content → verification result**.

## 14. Đổi nhánh chính từ master sang main

Đây là tình huống thực tế khi repository đổi default branch.

Giả sử ban đầu:

```text
InventoryService:
  Git default branch = master
  Broker main branch = master
```

Nhóm quyết định dùng `main`. Một trình tự có kiểm soát:

1. **Thống nhất thời điểm và phạm vi đổi tên.** Cập nhật branch protection, build triggers, release automation và repository policies.
2. **Đổi Git default branch** theo quy trình của hệ thống quản lý source.
3. **Cập nhật CI branch detection**, không dùng string `master` cố định ở nơi publish Pact hoặc verification results.
4. **Cập nhật Broker main branch** của pacticipant `InventoryService` thành `main`.
5. **Publish contract hoặc gắn branch cho application version mới đúng provenance**, đặc biệt nếu InventoryService có vai trò consumer của service khác.
6. **Chạy lại provider CI** với selectors mong đợi và kiểm tra có những Pact thực sự được nạp.
7. **Kiểm tra can-i-deploy và environment records** để chắc các phiên bản đang chạy vẫn được tính.
8. **Giữ lịch sử branch cũ** cho các build/version cũ, không xóa hoặc đổi tên toàn bộ Pact content trước đây chỉ vì nhánh Git mới.

CLI minh họa khi cập nhật main branch:

```bash
pact-broker create-or-update-pacticipant \
  --name "InventoryService" \
  --main-branch "main"
```

Lệnh này sửa metadata của pacticipant; không tự chuyển các application versions từng thuộc `master` sang `main`. Nếu pipeline không publish hoặc ghi branch mới, chỉ gọi lệnh này có thể khiến selector chưa tìm được Pact cần thiết.

### 14.1. Thời điểm đổi tên ảnh hưởng contract selectors

Trong giai đoạn chuyển đổi, một số phiên bản vẫn có branch `master`, các phiên bản mới có branch `main`. Nếu provider pipeline cần kiểm tra cả hợp đồng mới và các consumer đang hoạt động, hãy kết hợp các selectors phù hợp với deploy/release state, thay vì giả định main branch mới tự bao phủ toàn bộ lịch sử.

**Đừng xóa Pact cũ** của consumer chỉ vì nó thuộc `master`: bản ứng dụng đã được triển khai có thể vẫn đang sử dụng contract đó.

## 15. Tạo pacticipant mới từ đầu

Một dự án Spring Boot mới tên `PricingService` dự kiến triển khai độc lập, repository dùng `main`. Trình tự bootstrap:

```text
1. Chọn pacticipant name ổn định: PricingService.
2. Chọn main branch thật: main.
3. Tạo/cập nhật PricingService trong Pact Broker.
4. Chạy Pact consumer test từ commit cụ thể nếu PricingService tiêu thụ API.
5. Publish Pact JSON cùng consumer app version và branch.
6. Nếu PricingService là provider, cấu hình Pact provider verification.
7. Ghi provider version/branch khi publish verification results.
8. Tích hợp can-i-deploy và record deployment/release.
```

Ví dụ CLI:

```bash
pact-broker create-or-update-pacticipant \
  --name "PricingService" \
  --main-branch "main"
```

Nếu Pact Broker hỗ trợ tự tạo pacticipant ở lần publish đầu tiên, quy trình bootstrap vẫn nên **xác minh main branch được đặt đúng**, không ỷ lại cấu hình mặc định không được quản trị. Việc tạo pacticipant thành công **không có nghĩa** contract đã được publish hoặc provider đã verify.

## 16. Main branch trong monorepo

Trong monorepo, nhiều service có thể dùng chung Git default branch `main` nhưng vẫn cần **pacticipant riêng** nếu build/deploy độc lập:

```text
repository platform-services/
  apps/order-service/
  apps/inventory-service/
  apps/shipping-service/

Git default branch: main

Pact Broker:
  OrderService       mainBranch=main
  InventoryService   mainBranch=main
  ShippingService    mainBranch=main
```

Việc dùng cùng tên `main` không có nghĩa ba pacticipant là một ứng dụng. Mỗi service có:

- Build artifact hoặc image riêng.
- Application version chính xác.
- Pact content mà nó publish với vai trò consumer.
- Verification results mà nó publish với vai trò provider.
- Deployment records theo service.

Nếu một monorepo có cùng Git commit SHA cho các service nhưng mỗi service build độc lập, pacticipant + version vẫn phân biệt những ứng dụng khác nhau. Có thể thêm build ID hoặc artifact digest để truy vết chính xác hơn.

### 16.1. CI chỉ build service bị ảnh hưởng

Monorepo thường áp dụng path filters để tránh chạy mọi test khi một module không thay đổi. Điều này hữu ích, nhưng không nên làm Broker tin rằng một build chưa chạy Pact test đã có contract publication mới.

Cần bảo đảm khi service thực sự được deploy, version triển khai có đủ bằng chứng tương ứng. Nếu dùng reuse/skip có chủ đích, việc đó phải dựa vào artifact/provenance rõ, không phải suy “không đổi folder nên chắc Pact cũ vẫn đúng”.

## 17. Release branch, hotfix branch và nhánh chính

Có hệ thống dùng `main` làm nhánh phát triển chính nhưng phát hành từ `release/2.4`. Khi đó:

```text
OrderService:
  mainBranch = main

Versions:
  O-40 branch main
  O-41 branch release/2.4
  O-42 branch hotfix/payment-timeout
```

Đặt main branch là `main` không có nghĩa bản `O-41` hoặc `O-42` không cần được verify. Nếu chúng được deploy, chúng vẫn tham gia ma trận tương thích.

Tách hai nhóm kiểm tra:

- **Development compatibility:** latest main branch Pact giúp provider chuẩn bị cho yêu cầu mới.
- **Runtime compatibility:** các Pact của consumer versions đã deployed/released giúp provider không phá client còn đang chạy.

Nếu tổ chức xem `release/2.4` là đường ổn định chính của **một pacticipant riêng**, có thể cần chính sách riêng; nhưng không nên thay main branch của cùng pacticipant liên tục theo mỗi đợt release để làm selector “đuổi theo” bản sắp deploy.

## 18. MainBranch selector không thay thế matchingBranch và WIP

Một số team chạy hai loại provider verification:

**Nhánh chính của provider:** xác minh các consumer main branch contracts và các deployed/released contracts liên quan.

**Nhánh tính năng của provider:** ngoài những hợp đồng cơ bản, xác minh consumer feature branch có **tên khớp** nếu hai nhóm cùng làm một thay đổi.

Ví dụ:

```text
OrderService branch feature/expiry-field
InventoryService branch feature/expiry-field
```

Matching-branch selection có thể giúp InventoryService kiểm tra kỳ vọng mới của OrderService trước khi hai nhánh merge. Nếu không có consumer branch matching, provider vẫn nên kiểm tra các baseline contracts đã được chọn theo chính sách; đó là lý do nhiều workflow kết hợp main branch/deployed selectors.

WIP/pending mechanism, nếu bật, có thể giúp provider nhìn thấy Pact mới chưa hỗ trợ mà không chặn mọi phát triển thường nhật. **Pending không biến verification FAIL thành tương thích PASS.** Khi deployment gate chạy, vẫn cần bằng chứng thực cho những version liên quan.

### 18.1. Một selector có thể làm CI “xanh giả” nếu không có Pact nào được chọn

Giả sử provider CI dùng mỗi selector matching branch, còn consumer chưa publish branch tương ứng. Kết quả là không có interaction để verify. Nếu pipeline chỉ nhìn exit code mà không kiểm tra tập Pact, có thể đưa ra kết luận quá mức.

Nên có:

- Kiểm tra ít nhất tập hợp Pact/interaction mong đợi được tải khi có quan hệ consumer–provider.
- Báo cáo pacticipant, consumer version và Pact content đã verify.
- Phân biệt “không có Pact phù hợp” với “Pact đã verify pass”.
- Không publish một verification result thành công giả khi verifier chưa thực thi interaction thực.
- Kết hợp selectors phù hợp với môi trường triển khai và chính sách pipeline.

## 19. Cách xác nhận khai báo main branch đã có tác dụng

Sau khi cập nhật Broker, nên **quan sát metadata và hành vi lựa chọn**:

1. **Kiểm tra pacticipant đúng tên** trong Broker UI hoặc API mà tổ chức sử dụng.
2. **Xác nhận main branch field** của pacticipant đúng giá trị đã khai báo.
3. **Kiểm tra application versions**: version từ CI có branch đúng, không phải một version không rõ nhánh.
4. **Kiểm tra Pact publication**: Pact content được gắn đúng consumer/version/branch.
5. **Kiểm tra selector**: provider CI chọn Pact mới nhất mong đợi từ main branch của consumer.
6. **Kiểm tra verification count**: thật sự có interaction được chạy.
7. **Kiểm tra result version**: provider verification gắn với build cụ thể đang được xác minh.
8. **Kiểm tra deployment gate**: `can-i-deploy` đánh giá đúng pacticipant/version/environment.

Không phải kiểm tra nào cũng tự động thấy trên một màn hình Broker duy nhất; có thể cần xem lịch sử publish, build logs và selector configuration. Việc này là **quy trình vận hành tham khảo**, không phải lời khẳng định một phiên bản UI cố định có tất cả các trường ở cùng vị trí.

### 19.1. Báo cáo có thể hành động

Một provider CI log hữu ích nên có dạng:

```text
Provider pacticipant: InventoryService
Provider app version: 4f2c301
Provider version branch: master

Selected consumers:
  OrderService / main / version 6c91a2f / Pact content P7
  ShippingService / trunk / version 8b27e10 / Pact content S3

Interactions executed: 7
Verification outcome: PASS
```

Đây là ví dụ format báo cáo của nhóm, **không** phải log nguyên văn Pact JVM hoặc Pact Broker. Nó cho người đọc biết cả **nguồn contract được chọn** và **bằng chứng đã chạy**, thay vì chỉ thấy dòng “Pact verification passed”.

## 20. Kết hợp main branch với Pact Broker can-i-deploy

Main branch hỗ trợ việc **lựa chọn** contract cho verification. `can-i-deploy` trả lời câu hỏi khác: một **application version cụ thể** có đủ bằng chứng tương thích để triển khai vào môi trường đích không?

Giả sử:

```text
OrderService mainBranch=main
OrderService O-1 on main -> Pact P1
OrderService O-2 on main -> Pact P2

InventoryService I-5:
  verifies P1 = PASS
  verifies P2 = FAIL
```

Provider verification của I-5 với latest OrderService main Pact P2 sẽ báo FAIL. Nhưng giả sử production vẫn chạy OrderService O-1, chỉ nhìn P2 fail chưa đủ để diễn giải toàn bộ tình huống triển khai. Cổng `can-i-deploy` cần biết những version thực sự liên quan tới target environment và kết quả verification đã ghi nhận.

Với một ứng dụng mới trên main, cần xét các provider versions mà nó phải giao tiếp ở môi trường triển khai. Với provider mới, cần xét consumer versions vẫn còn chạy. Nếu thiếu bằng chứng, không được tự coi đó là PASS.

Một lệnh minh họa:

```bash
pact-broker can-i-deploy \
  --pacticipant "InventoryService" \
  --version "4f2c301" \
  --to-environment "production"
```

Cú pháp cần phù hợp Pact Broker CLI version; URL/credential được cung cấp qua cấu hình CI. Điều quan trọng không phải lệnh có chữ `main` hay không, mà là Broker đã biết **version nào ở môi trường production** và có verification results phù hợp.

### 20.1. Record deployment/release ở đúng thời điểm

Sau khi triển khai thành công một version, pipeline mới nên ghi nhận deployment:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "4f2c301" \
  --environment "production"
```

Không ghi deployment trước khi việc deploy thực sự hoàn tất, cũng không gắn branch name thay cho application version. Khi tổ chức phân phối phần mềm kiểu release thay vì deploy trực tiếp, dùng cơ chế ghi nhận release phù hợp.

Nếu không record deployments/releases chính xác, selectors và `can-i-deploy` dựa trên environment có thể thiếu hoặc sai thông tin, dù main branch của từng pacticipant được khai báo đúng.

## 21. Quyền hạn và tính an toàn của cấu hình

Quyền sửa main branch của pacticipant có thể ảnh hưởng việc provider CI chọn hợp đồng nào. Vì vậy đây không nên là một thao tác vô tình xảy ra trong mọi job build.

Gợi ý phân quyền:

| Danh tính | Quyền cần thiết | Quyền không nên tự cấp |
|---|---|---|
| Bootstrap/pacticipant admin | Tạo pacticipant, cập nhật main branch theo quy trình | Quyền production DB hoặc secret ngoài phạm vi |
| Consumer CI | Publish Pact cho đúng ứng dụng/version/branch | Đổi main branch mọi pacticipant |
| Provider CI | Đọc Pact, chạy và publish verification results | Chỉnh sửa contract của consumer khác |
| Deployment CI | Hỏi can-i-deploy, ghi môi trường triển khai | Tự thay main branch để vượt gate |
| Developer/read-only | Xem Pact, versions, matrix và metadata | Publish kết quả giả hoặc xóa lịch sử |

Các role cụ thể phụ thuộc Pact Broker deployment và hệ thống xác thực. Dù Broker chạy nội bộ, nên dùng credential từ secret store, tránh token admin dùng chung và kiểm tra audit của những thay đổi main branch ngoài dự kiến.

Một sự thay đổi main branch không được review có thể khiến pipeline “xanh” vì chọn thiếu contract. Đây không chỉ là sai cấu hình; nó có thể trở thành rủi ro phát hành.

## 22. Bộ tình huống chẩn đoán

### Tình huống A — ShippingService main branch là trunk

```text
ShippingService default Git branch: trunk
ShippingService Broker mainBranch: main
ShippingService publish Pact: branch trunk
Provider selector: mainBranch = true
```

**Triệu chứng:** provider CI không thấy Pact mới từ ShippingService.

**Phân tích:** metadata nhánh chính của pacticipant sai. Sửa main branch của `ShippingService` thành `trunk`, xác nhận publication gắn branch `trunk` và xem lại Pact được lựa chọn.

### Tình huống B — Main branch đúng nhưng version không có branch

```text
OrderService mainBranch = main
Consumer app version = 7d9f0a1
Publish: không truyền branch
```

**Triệu chứng:** version có Pact content nhưng selector theo main branch không chọn như mong đợi.

**Phân tích:** khai báo main branch không tự gắn mọi version vào nhánh ấy. Cập nhật CI publish branch đúng, bảo toàn version/content provenance.

### Tình huống C — Dùng branch làm version

```text
consumer-app-version = main
branch = main
```

**Triệu chứng:** nhiều commits mang cùng version và khó phân biệt Pact contents.

**Phân tích:** thay application version bằng SHA/build ID bất biến; giữ branch `main` ở thuộc tính riêng.

### Tình huống D — Provider feature branch cần Pact thử nghiệm

```text
OrderService/main -> P1
OrderService/feature/expiry -> P2
InventoryService/feature/expiry
```

**Triệu chứng:** provider feature CI chỉ chọn P1 nên không phát hiện yêu cầu `expiresAt` từ P2.

**Phân tích:** thêm selector phù hợp feature branch/matching branch theo policy, **không** đổi main branch của OrderService thành `feature/expiry`.

### Tình huống E — Main Pact xanh nhưng deployment gate chưa đủ

```text
InventoryService I-6 verifies latest OrderService main Pact: PASS
ShippingService deployed version still requires Pact S2: not verified
```

**Triệu chứng:** `can-i-deploy` không cho phép triển khai I-6.

**Phân tích:** main branch selector không bao phủ tất cả runtime consumers. Cần xác minh các deployed/released consumer contracts liên quan hoặc khắc phục thiếu dữ liệu môi trường.

### Tình huống F — Đổi tên default branch nhưng không đổi Broker

```text
Trước migration: InventoryService mainBranch = master
Sau migration: Git default branch = main
Broker vẫn mainBranch = master
```

**Triệu chứng:** selector lấy bản cũ từ master hoặc không có contract gần đây.

**Phân tích:** cập nhật Pact Broker main branch, publish đúng branch của những version mới và xác minh lại selection/reporting.

## 23. Bài thực hành mô phỏng theo ba pacticipant

Mô hình:

```text
Pacticipant           Main branch      Latest consumer contract
OrderService          main             O-P1
ShippingService       trunk            S-P2
InventoryService      master           I-P3 (với PricingService)
```

**Bước 1 — Khai báo đúng ba main branches** bằng quyền quản trị đã cấp, sử dụng lệnh `create-or-update-pacticipant` tương ứng và không làm thay đổi application names.

**Bước 2 — Mô phỏng publish từ OrderService.** Sinh Pact với JUnit Jupiter từ một commit có định danh bất biến, publish với `--consumer-app-version` và `--branch main`.

**Bước 3 — Mô phỏng publish từ ShippingService.** Sinh Pact từ commit khác, publish với `--branch trunk`.

**Bước 4 — Chọn Pact cho InventoryService verification.** Dùng selector ý nghĩa `mainBranch: true`. Kiểm tra tập contract dự kiến gồm OrderService/latest-main và ShippingService/latest-trunk.

**Bước 5 — Thêm một feature Pact.** OrderService publish Pact mới trên `feature/expiry`. Xác nhận main branch metadata vẫn là `main`; feature Pact cần selector phù hợp nếu muốn verify.

**Bước 6 — Ghi nhận version và kết quả provider.** InventoryService verify những Pact đã chọn, gắn verification result với provider application version và provider version branch thích hợp.

**Bước 7 — Đánh giá triển khai.** Chạy `can-i-deploy` với provider version và môi trường đích; phân biệt trường hợp PASS, FAIL do incompatibility và thiếu verification/deployment metadata.

Kết quả học tập mong đợi: người học trả lời được **“Pact nào được chọn, vì sao được chọn, ứng dụng nào sở hữu nhánh đó và phiên bản nào đã thực sự được verify?”** mà không suy đoán từ tên repository.

## 24. Checklist triển khai trong nhóm Java/Spring

- [ ] Mỗi service có tên pacticipant nhất quán giữa `@Pact`, `@Provider` và Pact Broker.
- [ ] Mỗi pacticipant đã được khai báo **main branch riêng**, đúng branch thực trong repository.
- [ ] Không lấy main branch của provider làm branch mặc định cho mọi consumer.
- [ ] Không dùng tên branch, `latest` hoặc environment làm application version.
- [ ] Consumer app version được gắn với commit/build bất biến.
- [ ] Consumer CI publish Pact với đúng `--consumer-app-version` và `--branch`.
- [ ] Pact artifact được sinh từ test thật của cùng source commit, không lấy file cũ.
- [ ] Provider CI biết provider application version và branch tương ứng.
- [ ] `mainBranch:true` chỉ được dùng với ý nghĩa chọn main branch **theo từng consumer**.
- [ ] Selector hardcode `branch:"main"` chỉ dùng khi thực sự cần đúng tên đó.
- [ ] Matching-branch selection được cấu hình riêng cho workflow feature branch.
- [ ] Deployed/released selectors được xét để bảo vệ các consumer versions còn hoạt động.
- [ ] Pact đang pending/WIP không bị nhầm với verification PASS.
- [ ] Broker UI/API xác nhận main branch metadata đã lưu.
- [ ] CI logs thể hiện các Pact/versions thực sự được nạp và số interactions đã chạy.
- [ ] “0 interactions verified” không được coi như đã có bằng chứng tương thích.
- [ ] Khi rename `master` → `main`, cập nhật cả Git, CI và Pact Broker theo kế hoạch.
- [ ] Không xóa lịch sử Pact cũ chỉ vì thay main branch.
- [ ] Không đổi tên pacticipant chỉ để sửa branch metadata.
- [ ] Monorepo không làm các service deploy độc lập bị nhập thành một pacticipant.
- [ ] Release/hotfix versions vẫn được xét khi đang deployed, dù không nằm trên main.
- [ ] `can-i-deploy` được hỏi bằng pacticipant + application version + môi trường đích.
- [ ] Deployment/release được ghi nhận sau khi hoàn tất, theo đúng version thực.
- [ ] Quyền đổi main branch được giới hạn và audit, không dùng Broker admin token ở mọi job.
- [ ] Không đưa secret Broker hoặc PII vào Pact JSON, source code hay CI logs.
- [ ] Các tương tác HTTP/message và provider states vẫn phải được test đúng; khai báo branch không tự chứng minh chất lượng hợp đồng.

**Kết luận:** khai báo nhánh chính trong Pact Broker là thao tác **xác định đường phát triển chuẩn của từng pacticipant**, không phải đổi tên nhánh Git hoặc gắn mọi application version vào `main`. Mỗi service có thể dùng `main`, `master` hay `trunk` theo thực tế của mình; Broker cần metadata chính xác để selector `mainBranch:true` lấy đúng contract của từng consumer. Kết hợp khai báo này với **version bất biến, publish branch đúng, provider verification có thật, selectors cho deployed/released versions và `can-i-deploy`** sẽ giúp CI/CD đánh giá tương thích theo những bằng chứng phù hợp, tránh phát hành dựa vào tập Pact bị chọn thiếu hoặc một job “xanh” nhưng không xác minh tương tác nào.
