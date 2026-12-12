# Lưu hợp đồng cùng provider hoặc trong repository riêng

Với Spring Cloud Contract (SCC), các contract thường được viết bằng Groovy DSL hoặc YAML và được dùng để sinh **provider verification tests** cùng **stub artifacts** cho consumer. Một quyết định kiến trúc quan trọng là đặt các file contract ở đâu: **cùng repository với provider** hay **trong một repository contract riêng**.

Hai mô hình đều có thể hoạt động tốt. Đặt contract cùng provider giúp code và cam kết API được review, version hóa và phát hành trong cùng một thay đổi. Đặt contract trong repository riêng tạo một nơi quản trị độc lập, hữu ích khi nhiều đội cùng đóng góp, có nhóm quản lý contract trung tâm hoặc cần điều phối vòng đời contract tách khỏi lịch phát hành provider. Đổi lại, mô hình riêng cần quản lý chặt version, branch, quyền truy cập và tính tái lập của build.

Bài học tập trung vào lựa chọn và vận hành hai cách lưu trữ trong hệ sinh thái Java/Spring. Cần phân biệt ba thứ: **repository chứa contract source**, **artifact stub được sinh ra từ contract**, và **hệ thống quản lý kết quả tương thích** như Pact Broker. Chúng liên quan nhưng không thay thế lẫn nhau.

## 1. Contract source được dùng ở đâu trong Spring Cloud Contract?

Một contract mô tả tương tác mà producer/provider cam kết cung cấp. Ví dụ Inventory Service có endpoint tạo reservation:

```http
POST /api/reservations
Content-Type: application/json

{"sku":"SKU-1601","quantity":2}
```

Consumer cần nhận response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-1601",
  "status": "RESERVED"
}
```

Trong SCC, contract source thường là một file Groovy DSL hoặc YAML. Từ contract, plugin có thể:

1. Tạo test ở phía provider để gọi implementation thật và so request/response với contract.
2. Tạo stub mapping để consumer test có thể gọi một mô phỏng provider.
3. Đóng gói stub mappings thành artifact để chia sẻ qua Maven repository hoặc cơ chế phân phối tương ứng.

Luồng khái quát:

```mermaid
flowchart TD
    A[Contract source: Groovy/YAML] --> B[SCC plugin]
    B --> C[Generated provider tests]
    B --> D[Stub mappings]
    C --> E[Run against provider implementation]
    D --> F[Package stub artifact]
    F --> G[Consumer tests with Stub Runner]
```

Contract source là đầu vào có tính quyết định cho các đầu ra. Nếu build dùng nhầm contract revision, provider tests và stub artifact có thể không phản ánh cùng một cam kết.

### 1.1. Ví dụ một contract Groovy

Một contract minh họa cho API giữ hàng:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Create a reservation for available stock"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }
        body(
            sku: "SKU-1601",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-1601",
            status: "RESERVED"
        )
    }
}
```

Đây là contract source, không phải test class và cũng không phải stub artifact. Những giá trị mẫu và matcher trong contract cần thể hiện cam kết consumer thực sự dùng. Nếu ID được sinh động, nhóm có thể sử dụng matcher phù hợp của SCC thay vì cố định một ID chỉ để test dễ chạy.

### 1.2. Generated provider test làm gì?

Plugin SCC đọc contract và sinh test. Test được sinh sẽ sử dụng base class do provider project cung cấp để khởi chạy ứng dụng, cấu hình request target hoặc MockMvc/WebTestClient và chuẩn bị trạng thái cần thiết.

Ví dụ base class cho provider Spring Boot:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
abstract class InventoryContractBase {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget() {
        RestAssured.baseURI = "http://localhost";
        RestAssured.port = port;
    }

    @BeforeEach
    void prepareContractState() {
        inventoryTestFixture.resetForContractTests();
    }
}
```

`inventoryTestFixture` là tiện ích test do dự án tự xây dựng. Base class thực tế có thể cần imports, dependency injection và provider state cụ thể. Mục tiêu là generated test chạy qua implementation provider thật trong môi trường kiểm thử cô lập, không chỉ so contract với một response hardcode.

## 2. Hai mô hình lưu contract source

| Tiêu chí | Cùng provider repository | Repository contract riêng |
|---|---|---|
| Vị trí file | Thường trong `src/test/resources/contracts` | Một Git repository hoặc nguồn contract riêng |
| Quyền sở hữu | Thường do provider team quản lý | Có thể do nhóm contract/platform hoặc nhiều đội cùng quản lý |
| Review code + contract | Trong cùng pull request | Có thể cần pull request hoặc version reference ở repo khác |
| Tính đồng bộ | Commit code và contract đi cùng nhau | Cần pin contract revision và phối hợp release |
| Reuse giữa nhiều provider | Khó nếu không có cấu trúc chia sẻ riêng | Thuận lợi hơn khi có governance phù hợp |
| Build độc lập | Đơn giản hơn, ít dependency ngoài | Cần fetch, xác thực và khóa revision |
| Lịch sử thay đổi | Một lịch sử repository | Contract có lịch sử riêng, độc lập với provider code |
| Nguy cơ lệch version | Thấp hơn nếu cùng commit | Cao hơn nếu build lấy branch trôi nổi |

Không có lựa chọn đúng cho mọi tổ chức. Câu hỏi cần trả lời là **ai chịu trách nhiệm về cam kết**, **ai được phép thay đổi nó**, và **provider build phải tái tạo đúng contract revision nào**.

```mermaid
flowchart LR
    A[Provider repository] -->|contracts local| C[SCC plugin]
    B[Contract repository] -->|revision pinned| C
    C --> D[Generated provider tests]
    C --> E[Stub mappings]
```

## 3. Mô hình A: lưu contract cùng provider

Đây là cách tổ chức phổ biến khi provider team sở hữu API và dùng SCC để sinh provider tests/stubs.

Cấu trúc minh họa:

```text
inventory-service/
  src/
    main/
      java/
        com/example/inventory/
    test/
      java/
        com/example/inventory/contracts/
          InventoryContractBase.java
      resources/
        contracts/
          reservation/
            createReservation.groovy
            cancelReservation.groovy
          stock/
            getAvailability.groovy
  build.gradle
  settings.gradle
```

Contract nằm trong test resources của provider repository. Plugin SCC được cấu hình đọc thư mục này và sinh test/artifact trong quá trình build.

### 3.1. Ưu điểm

**Một pull request cho một thay đổi API.** Khi đổi response field, provider developer có thể cập nhật contract và implementation trong cùng PR. Reviewer thấy được cả cam kết lẫn code đáp ứng cam kết.

**Commit là nguồn provenance rõ ràng.** Contract source và implementation được checkout từ cùng commit. Khi build provider version I-160, có thể truy vết contract nào đã được dùng để sinh tests/stubs.

**Provider verification dễ tái lập.** CI không cần tải thêm một branch contract riêng. Chỉ cần checkout đúng provider commit và chạy plugin với cấu hình đã khóa.

**Quyền sở hữu rõ.** Đội sở hữu Inventory Service có thể kiểm soát review, versioning và quy tắc tương thích cho API của mình.

**Refactor có thể được phát hiện ngay.** Nếu DTO/serializer đổi mà contract chưa được cập nhật có chủ đích, generated provider tests có thể phát hiện mismatch.

### 3.2. Hạn chế

- Consumer teams có thể không có quyền review hoặc đề xuất thay đổi contract trong repository provider.
- Nếu nhiều consumer cùng cần tham gia định nghĩa cam kết, quy trình cross-team review có thể phụ thuộc quyền truy cập repository.
- Contract source khó được quản trị như một sản phẩm độc lập nếu vòng đời của nó khác code provider.
- Monorepo hoặc provider repository rất lớn có thể khiến quyền review và release bị gắn chặt với các thay đổi không liên quan.
- Nhiều provider không nên vô tình chia sẻ một contract file chỉ vì tiện copy/paste; mỗi contract phải có provider owner rõ ràng.

Cách lưu cùng provider phù hợp khi **provider là chủ sở hữu contract source** và thay đổi contract thường được phát hành cùng thay đổi provider.

### 3.3. Cấu hình Gradle ở mức cơ bản

Ví dụ dự án dùng plugin SCC Gradle:

```groovy
plugins {
    id "java"
    id "org.springframework.boot" version "3.x.y"
    id "org.springframework.cloud.contract" version "4.x.y"
}

dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.cloud:spring-cloud-starter-contract-verifier"
}

contracts {
    contractsDslDir = file("src/test/resources/contracts")
    baseClassForTests =
        "com.example.inventory.contracts.InventoryContractBase"
}
```

`3.x.y` và `4.x.y` là placeholder, không phải version literal nên copy vào build sẽ không chạy. Chọn Spring Cloud Contract plugin version tương thích với Spring Boot, Spring Cloud release train, JDK và Gradle của dự án. DSL `contractsDslDir`/`baseClassForTests` minh họa các cấu hình thường gặp; tên extension và cú pháp cần đối chiếu với plugin version đang dùng.

Một số dự án Maven cấu hình cùng ý tưởng bằng `spring-cloud-contract-maven-plugin` trong `pom.xml`, chỉ định thư mục contracts và base test class. Dù dùng Gradle hay Maven, nguồn contract local vẫn được quản lý cùng provider source tree.

### 3.4. Base class và provider state

Generated tests cần biết cách đưa provider vào trạng thái mà contract mô tả. Ví dụ contract cần SKU còn hàng:

```groovy
Contract.make {
    description "Reserve available stock"

    request {
        method POST()
        url "/api/reservations"
        body(sku: "SKU-1601", quantity: 2)
    }

    response {
        status CREATED()
        body(status: "RESERVED")
    }
}
```

Trong provider test, base class hoặc cơ chế setup được tích hợp sẽ seed fixture cho tình huống đó. Cách ánh xạ state phụ thuộc conventions và cấu hình SCC của dự án. Dữ liệu cần cô lập, lặp lại được, không dùng production database.

Đừng biến base class thành một nơi mock toàn bộ controller/service để luôn trả đúng response mẫu. Khi mục tiêu là provider contract verification, test phải đi qua phần implementation thực sự thuộc ranh giới provider cần bảo vệ.

## 4. Mô hình B: lưu contract trong repository riêng

Một nhóm có thể tạo repository riêng, ví dụ `inventory-contracts`, chứa các contract do provider và consumer stakeholders cùng review.

Cấu trúc minh họa:

```text
inventory-contracts/
  inventory-service/
    reservation/
      createReservation.groovy
      cancelReservation.groovy
    stock/
      getAvailability.groovy
  README.md
  ownership.yml
```

Provider repository vẫn chứa implementation và base class, nhưng build lấy contract source từ repository riêng theo một branch, tag, commit hoặc revision đã xác định.

Luồng:

```mermaid
flowchart LR
    A[Contract repository] -->|revision được pin| B[Inventory Service build]
    B --> C[SCC plugin]
    C --> D[Generated provider tests]
    C --> E[Stub mappings]
    D --> F[Run against provider implementation]
    E --> G[Publish stub artifact]
```

### 4.1. Khi nào repository riêng hữu ích?

- Có nhóm API/architecture governance chịu trách nhiệm contract chung.
- Nhiều đội consumer cần review cam kết trước khi provider implementation hoàn tất.
- Contract có vòng đời phát hành độc lập với code provider.
- Một số provider/consumer cần cùng tham gia thay đổi một bộ contract.
- Cần audit, approval hoặc quyền ghi khác với quyền trong provider repository.
- Nhiều provider được quản lý bởi một platform group và muốn áp dụng conventions chung.

Repository riêng không tự làm contract “độc lập với provider” về mặt ownership. Phải chỉ rõ provider nào chịu trách nhiệm thực thi từng contract, ai approve breaking change và ai phát hành revision được dùng trong build.

### 4.2. Chi phí phải chấp nhận

**Một thay đổi cần phối hợp hai repository.** Nếu contract đổi mà provider chưa có implementation, build provider có thể fail; nếu implementation đổi trước nhưng contract repository chưa cập nhật, generated tests có thể phản ánh cam kết cũ.

**Phải pin revision.** Nếu provider build luôn clone branch mới nhất, hai lần build cùng một commit provider có thể sinh tests khác nhau.

**Quyền truy cập phức tạp hơn.** CI cần credential đọc repository contract, quản lý rotation và không để token xuất hiện trong logs.

**Khó xác định trách nhiệm khi mismatch.** Một bên có thể nghĩ lỗi thuộc contract repository, bên khác nghĩ thuộc provider. Cần owner và review policy rõ.

**Cần quản lý compatibility giữa các consumer.** Một thay đổi contract có thể làm một số consumer cũ không còn tương thích, kể cả khi provider build xanh với contract mới nhất.

Repository riêng phù hợp khi lợi ích governance/reuse lớn hơn chi phí điều phối và nhóm có thể đảm bảo provenance của từng revision.

## 5. Cấu hình remote contract repository trong SCC

SCC có khả năng lấy contract từ một repository ngoài provider project trong những workflow được hỗ trợ. Với Maven plugin, cấu hình thường xoay quanh chế độ contract remote và URL/revision của contract repository. Tên thuộc tính cụ thể có thể khác giữa các release; hãy kiểm tra tài liệu của **đúng phiên bản plugin** trước khi đưa vào build.

Ví dụ cấu hình Maven mang tính minh họa:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>4.x.y</version>
    <extensions>true</extensions>
    <configuration>
        <contractsMode>REMOTE</contractsMode>
        <contractsRepositoryUrl>
            https://git.example.test/platform/inventory-contracts.git
        </contractsRepositoryUrl>
        <contractsRepositoryBranch>release/2.x</contractsRepositoryBranch>
        <contractsRepositoryPath>inventory-service</contractsRepositoryPath>
        <baseClassForTests>
            com.example.inventory.contracts.InventoryContractBase
        </baseClassForTests>
    </configuration>
</plugin>
```

Đây là ví dụ định hướng cấu hình, không bảo đảm mọi plugin version dùng đúng tên hoặc cùng cách diễn giải các phần tử XML. Trong dự án thật:

- Dùng URL repository đã được phê duyệt.
- Chọn branch/tag/commit theo chính sách phát hành contract.
- Chỉ định path tương ứng với contract của provider.
- Cấu hình xác thực qua secret store hoặc cơ chế credential của CI.
- Bảo đảm plugin checkout đúng revision và đưa contract vào generation phase.
- Ghi lại revision đã dùng như build provenance.

Nếu plugin version của dự án dùng thuộc tính khác hoặc hỗ trợ remote repository qua cơ chế khác, hãy chuyển cùng các khái niệm này sang cấu hình thực tế; không copy nguyên ví dụ khi chưa kiểm tra.

### 5.1. Branch trôi nổi và commit pin

Cấu hình:

```xml
<contractsRepositoryBranch>main</contractsRepositoryBranch>
```

có thể tiện cho phát triển liên tục, nhưng `main` thay đổi theo thời gian. Build provider commit P-100 hôm nay có thể lấy contract revision C-20; build lại P-100 tuần sau lại lấy C-24. Kết quả không còn tái lập.

Có ba lựa chọn thường gặp:

| Cách tham chiếu | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Branch phát triển | Luôn nhận contract mới | Không bất biến; build lại có thể đổi đầu vào |
| Tag/release | Dễ hiểu theo đợt phát hành | Phải tạo và quản trị tag |
| Commit SHA | Bất biến và truy vết chính xác | Cần cập nhật reference khi chấp nhận revision mới |

Đối với release/production build, pin tag bất biến hoặc commit SHA thường dễ audit hơn. Trong nhánh phát triển, có thể theo dõi branch nhưng nên lưu lại resolved commit SHA trong build metadata/logs.

### 5.2. Không commit credential vào XML

Không đặt username/password thật trực tiếp trong `pom.xml` hoặc Gradle build file. CI nên inject credential từ secret store thông qua cơ chế environment/configuration phù hợp với Maven/Gradle và plugin version. Ví dụ minh họa các giá trị được cấp từ môi trường:

```xml
<contractsRepositoryUsername>CI_SECRET_INJECTED_USER</contractsRepositoryUsername>
<contractsRepositoryPassword>CI_SECRET_INJECTED_TOKEN</contractsRepositoryPassword>
```

Đây là placeholder, không phải username/token thật. Tên thuộc tính và cách interpolate phụ thuộc plugin/Maven configuration. Secret phải có quyền đọc đúng repository, có thời hạn/rotation và được redacted khỏi logs. Nếu repository công khai nội bộ qua read-only access, vẫn nên đánh giá quyền và network boundary.

## 6. Contract repository riêng không phải Stub Repository

Một điểm dễ nhầm là SCC có thể dùng **repository chứa contract source** và **artifact repository chứa stub được sinh ra**. Đây là hai giai đoạn khác nhau:

```mermaid
flowchart TD
    A[Git: contract source Groovy/YAML] --> B[SCC plugin]
    B --> C[Generated provider tests]
    B --> D[Stub mappings]
    D --> E[Stub JAR]
    E --> F[Maven/Artifact repository]
    F --> G[Consumer Stub Runner]
```

**Contract source repository** lưu file định nghĩa hợp đồng có thể chỉnh sửa/review.

**Stub artifact repository** lưu đầu ra build (thường là stub JAR) để consumer test tải và chạy.

Một repository Git riêng chứa `createReservation.groovy` không tự động là nơi consumer dùng Stub Runner tải stubs. Consumer thường cần stub artifact đã được provider build/package/publish theo tọa độ artifact và version phù hợp.

Ví dụ consumer test với Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderServiceInventoryIntegrationTest {
    // Test gọi stub server được khởi chạy từ stub artifact.
}
```

Consumer test sử dụng stub server được Stub Runner khởi chạy, sau đó gọi client thực của Order Service. Ví dụ tọa độ artifact là minh họa; group/artifact/version/classifier phải khớp cách provider publish stubs. Với build tái lập, pin version cụ thể hoặc dùng cơ chế version resolution có kiểm soát.

Không nhầm:

- SCC remote contracts mode: provider build lấy **contract source** từ nơi khác.
- Stub Runner remote mode: consumer test lấy **stub artifact** từ artifact repository.
- Pact Broker: lưu Pact contracts và provider verification/deployment metadata theo mô hình Pact.

Ba cơ chế giải quyết các vấn đề liên quan nhưng khác nhau về dữ liệu và lifecycle.

## 7. So sánh hai mô hình theo ownership

Đặt contract cùng provider thường thể hiện **provider-owned contract**: provider team định nghĩa và phát hành cam kết, consumer teams dùng stub để kiểm thử. Repository riêng có thể tạo **shared governance model**: contract được review độc lập, nhưng provider vẫn chịu trách nhiệm thực thi và xác minh.

| Câu hỏi governance | Cùng provider repo | Contract repo riêng |
|---|---|---|
| Ai tạo contract? | Provider team hoặc contributor theo PR policy | Contract owner/group hoặc contributor được cấp quyền |
| Ai approve thay đổi? | CODEOWNERS/reviewers của provider | Contract owners và provider/consumer representatives |
| Ai chịu trách nhiệm generated tests fail? | Provider team cùng contract reviewer | Provider owner, contract owner và consumer liên quan |
| Ai version hóa contract? | Cùng commit/release provider | Contract repository release/revision policy |
| Consumer đề xuất breaking change thế nào? | PR phối hợp tới provider repo | PR tới contract repo, sau đó phối hợp implementation |
| Ai kiểm soát quyền truy cập? | Provider repository maintainers | Contract repository maintainers |
| Ai publish stub artifact? | Provider build | Provider build sau khi lấy đúng revision |
| Ai xác nhận compatibility? | Generated provider tests + consumer tests | Tương tự; vị trí lưu source không thay đổi yêu cầu xác minh |

**Repository riêng không làm mất trách nhiệm provider.** Dù contract được viết ở đâu, generated tests vẫn cần chạy trên implementation provider và kết quả phải gắn với build/version thực tế.

### 7.1. Tránh contract không có owner

Nếu contract repository được dùng chung nhưng không có owner cho từng provider, các file có thể tồn tại lâu mà không ai duy trì. Mỗi nhóm contract nên có tối thiểu:

- Provider/pacticipant sở hữu implementation.
- Team/nhóm chịu trách nhiệm contract source.
- Consumer hoặc domain owners cần được tham vấn.
- Người duyệt thay đổi breaking.
- Version/revision được provider build sử dụng.
- Chính sách deprecation/removal.

Có thể dùng CODEOWNERS hoặc review rules tương đương để đảm bảo thay đổi đúng người chịu trách nhiệm xem xét.

## 8. Quy trình thay đổi khi contract nằm cùng provider

Giả sử Inventory Service cần đổi response reservation:

1. Developer tạo branch trong provider repository.
2. Cập nhật contract source và implementation trong cùng thay đổi.
3. Chạy generated provider tests.
4. Chạy unit/integration tests phù hợp.
5. Review contract diff: status, headers, body, matchers và ý nghĩa nghiệp vụ.
6. Xác minh consumer compatibility hoặc phối hợp consumer owners nếu thay đổi breaking.
7. Merge và build provider artifact.
8. Publish stub artifact từ chính commit đã merge.
9. Consumer tải stub version tương ứng và chạy tests.
10. Triển khai theo compatibility gate của tổ chức.

Ưu điểm là PR chứa cả contract và implementation. Reviewer có thể nhìn thấy cả cam kết và code thực thi. Contract diff nên được xem như thay đổi API, không phải một file test nội bộ có thể sửa tùy ý.

## 9. Quy trình thay đổi khi contract nằm repository riêng

Với contract repo riêng, cần điều phối hai luồng:

```mermaid
sequenceDiagram
    participant C as Contract repository
    participant P as Provider repository/CI
    participant A as Artifact repository
    participant U as Consumer CI
    C->>C: Review và merge contract revision
    P->>C: Lấy revision đã pin
    P->>P: Sinh provider tests
    P->>P: Verify implementation
    P->>A: Publish provider/stub artifacts
    A->>U: Consumer tải stub version
    U->>U: Chạy consumer integration tests
```

Một trình tự an toàn:

1. Consumer/provider stakeholders thống nhất thay đổi contract.
2. Contract PR được review theo ownership policy.
3. Merge và tạo revision/tag hoặc commit SHA được phê duyệt.
4. Provider build cập nhật reference đến revision đó.
5. Provider CI tải contract, sinh tests và chạy trên implementation thật.
6. Nếu verification fail, không publish stub artifact như thể implementation đã đáp ứng.
7. Nếu pass, publish stub artifact cùng version/provenance.
8. Consumer CI tải đúng stub version và chạy tests.
9. Khi deploy, dùng compatibility evidence và rollout policy phù hợp.

Trong một số tổ chức, contract repository merge trước rồi provider implementation theo sau. Trong tổ chức khác, provider implementation và contract PR được phối hợp qua release train. Dù chọn trình tự nào, cần có trạng thái rõ ràng như **proposed**, **accepted**, **implemented/verified**, **released** ở quy trình quản trị; không để một commit tồn tại mà mọi bên đều nghĩ bên khác đã xử lý.

## 10. Tính tái lập của provider build

Với contract cùng provider repo, checkout provider commit thường đủ để lấy đúng contract. Với repo riêng, phải ghi lại contract revision đã resolve.

Ví dụ build provenance:

```text
Provider: InventoryService
Provider commit: 4f2c301a...
Contract repository: platform/inventory-contracts
Contract revision: 82d9b17c...
SCC plugin version: 4.x.y
JDK: 21
Generated provider tests: completed
Stub artifact version: 4f2c301a...
```

Đây là báo cáo minh họa. Build log/provenance thực nên lưu các version đã sử dụng mà không ghi credential.

Một build tái lập cần đảm bảo:

- Provider source commit cố định.
- Contract source revision cố định.
- SCC plugin/dependency versions cố định.
- Java/Gradle/Maven toolchain có kiểm soát.
- Test configuration và base class nhất quán.
- Stub artifact được tạo từ đúng contract revision và provider build.
- Không tải ngầm contract mới nhất giữa chừng khi build đang chạy.

Nếu contract source repo thay đổi trong khi provider build đang fetch, cần checkout một commit cụ thể thay vì dùng working tree mutable.

## 11. Branch strategy cho contract repository riêng

Nếu contract source được lưu riêng, branch policy cần được thống nhất với provider/consumer workflow.

Ví dụ:

```text
inventory-contracts:
  main
  release/2.x
  feature/reservation-expiry

inventory-service:
  main
  release/2.x
  feature/reservation-expiry
```

Có thể dùng matching branch names để phát triển song song, nhưng không bắt buộc mọi repository phải có cấu trúc branch giống nhau. Quan trọng là provider build biết chính xác contract revision nào được dùng.

| Chiến lược | Khi phù hợp | Rủi ro |
|---|---|---|
| Một main branch contract | Contract thay đổi theo một dòng chính | Provider release cũ có thể bị lấy contract mới nếu không pin |
| Release branches | Duy trì contract cho nhiều provider release lines | Cần merge/cherry-pick và retire branch có kiểm soát |
| Feature branches | Phát triển contract song song với provider/consumer | Nhiều nhánh dễ bị bỏ quên |
| Tag/commit pin | Build tái lập và audit | Cần quy trình nâng revision |
| Contract version độc lập | Contract có lifecycle thực sự riêng | Mapping sang provider artifact cần rõ ràng |

Không dùng branch name làm artifact version. Branch có thể đổi nội dung; commit/tag bất biến mới xác định đúng source đã build.

## 12. Consumer lấy stub từ đâu?

Dù contract source nằm cùng provider hay ở repository riêng, consumer thường không nên phải clone toàn bộ provider repository chỉ để test client. Provider build sinh stub artifact và publish vào Maven-compatible repository hoặc cơ chế phân phối được SCC hỗ trợ.

Một ví dụ consumer test:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderServiceContractConsumerTest {
}
```

Consumer test sử dụng stub server được Stub Runner khởi chạy, sau đó gọi client thực của Order Service. Ví dụ tọa độ artifact là minh họa; group/artifact/version/classifier phải khớp cách provider publish stubs.

Lợi ích:

- Consumer không phụ thuộc source layout của provider.
- Consumer dùng đúng stub version đã được build/publish.
- Provider có thể thay đổi cách tổ chức contract source mà không bắt consumer clone repository mới.
- Artifact repository cung cấp version history và khả năng tải lại stub.

Tuy nhiên, stub test xanh **không chứng minh provider runtime đang chạy đúng**. Generated provider tests vẫn cần chạy ở provider CI. Consumer integration test cũng cần kiểm tra adapter thực sự dùng stub đúng version.

## 13. Version stub artifact khác contract source revision

Một contract revision có thể sinh stub artifact ở một provider build cụ thể. Ví dụ:

```text
Contract source revision: C-82d9b17
Provider build: I-4f2c301
Stub artifact:
  com.example:inventory-service:4f2c301:stubs
```

Stub artifact version thường cần nối với provider application version/build để consumer biết đang kiểm tra stub nào. Nhưng contract repository revision là một đầu vào riêng. Một provider build có thể giữ nguyên code nhưng nâng contract revision, tạo ra một kết quả verification/stub khác; vì vậy cần ghi provenance.

Không dùng cùng string version một cách mơ hồ cho:

- Git contract revision.
- Provider application version.
- Maven stub artifact version.
- Business API version.
- Spring Cloud Contract plugin version.

Các giá trị này có thể được ánh xạ, nhưng không tự động đồng nghĩa.

## 14. Repository riêng có thể là Git, không phải Pact Broker

Một Git repository riêng có thể lưu contract DSL và được provider plugin checkout. Nó là **nguồn file**.

Pact Broker là một ứng dụng lưu Pact interactions, application versions, verification results, branch/environment metadata và compatibility relationships. Nó không đơn giản là Git server chứa Groovy files.

| Thành phần | Dữ liệu chính | Vai trò |
|---|---|---|
| Provider Git repo | Java/Spring implementation, base classes | Build ứng dụng provider |
| Contract Git repo | Groovy/YAML contract source | Version hóa và review contract source |
| Maven/Artifact repository | Stub JAR, application artifacts | Phân phối đầu ra build |
| Pact Broker | Pact content, verification, versions, deployments | Điều phối consumer-driven compatibility evidence |
| CI system | Build/test/publish/deploy workflow | Kết nối các bước và kiểm soát gates |

Không cấu hình SCC remote contract repository bằng URL Pact Broker trừ khi có một integration cụ thể được thiết kế để làm việc đó. Cơ chế truy xuất contract DSL của SCC và Pact Broker API là hai giao thức/mô hình khác nhau.

## 15. Cùng provider repository trong monorepo

Một monorepo có thể chứa nhiều service:

```text
platform/
  services/
    inventory-service/
      src/main/
      src/test/resources/contracts/
    order-service/
      src/main/
      src/test/
    shipping-service/
      src/main/
      src/test/
```

Nếu mỗi service có thể build/deploy độc lập, đặt contract cùng provider subproject có thể rất rõ ràng. Mỗi plugin SCC trỏ vào thư mục contract riêng và sinh tests cho đúng provider.

Cần tránh:

- Dùng chung một thư mục contract cho nhiều provider mà không phân định owner.
- Build OrderService vô tình sinh tests từ contract của InventoryService.
- Publish stub artifact từ source revision không phải commit của service tương ứng.
- Path filters bỏ qua contract tests khi contract/provider code thay đổi.
- Dùng base class test chung nhưng seed dữ liệu hoặc target sai provider.

Monorepo không bắt buộc phải có contract repository riêng. Quyết định dựa trên ownership và lifecycle, không chỉ vì các service ở cùng Git repository.

## 16. Shared contract repository và quyền sở hữu nhiều consumer

Một contract có thể được nhiều consumer quan tâm. Ví dụ Inventory Service trả reservation response cho OrderService và ShippingService. Repository riêng có thể giúp các nhóm cùng review, nhưng **không có nghĩa mọi consumer đều cần đúng cùng một stub mapping**.

Nên chia contract theo provider và interaction rõ ràng:

```text
inventory-contracts/
  inventory-service/
    reservation/
      createReservation.groovy
      getReservation.groovy
    stock/
      getAvailability.groovy
```

Mỗi file nên có:

- Provider owner.
- Mục đích nghiệp vụ/consumer cần.
- Request/response hoặc message interaction.
- Provider state cần thiết.
- Matching rules rõ ràng.
- Version/deprecation policy nếu cần.
- Reviewers đại diện cho nhóm bị ảnh hưởng.

Nếu consumer có nhu cầu khác nhau, không ép một contract khổng lồ bao gồm mọi trường của mọi consumer. Contract cần bảo vệ những tương tác được công bố, giữ đủ rõ để provider biết cam kết nào đang được kiểm tra.

## 17. Contract repository và API governance

Repository riêng thường kéo theo governance nhiều hơn. Cần quy định:

**Ai có quyền tạo contract?** Consumer team có thể đề xuất thay đổi nhưng provider owner phải được tham gia.

**Ai có quyền approve?** Những thay đổi breaking hoặc thay đổi ngữ nghĩa cần người chịu trách nhiệm API/domain review.

**Khi nào contract được coi là accepted?** Pull request được merge có thể chỉ là trạng thái đề xuất được chấp thuận, chưa chứng minh provider implementation đã pass.

**Khi nào được phát hành?** Khi provider generated tests pass và stub artifact được build/publish theo version policy.

**Khi nào được loại bỏ?** Khi consumer không còn dùng interaction cũ và quá trình deprecation đã hoàn tất.

Một workflow có thể dùng trạng thái trong PR/issue/project management; không nhất thiết thêm field tùy ý vào SCC DSL. Giữ contract format tập trung vào mô tả tương tác, còn trạng thái quản trị có thể nằm trong metadata/review system phù hợp.

### 17.1. Breaking change cần có migration plan

Ví dụ xóa response field `reservationId` và thay bằng `id`. Trước khi merge:

1. Xác định consumer nào đang dùng `reservationId`.
2. Giữ field cũ trong giai đoạn tương thích nếu có thể.
3. Bổ sung field mới và cho consumer migration.
4. Kiểm tra stubs/generated tests với consumer versions liên quan.
5. Theo dõi adoption/deployment.
6. Chỉ xóa field cũ khi các consumer cần nó đã được nâng cấp.

Một contract repo riêng không tự làm breaking change an toàn. Nó chỉ giúp review/version hóa; quyết định rollout vẫn cần compatibility evidence và kế hoạch triển khai.

## 18. Security và supply chain cho remote contracts

Khi provider build tải contract từ Git repository khác, build phụ thuộc vào một nguồn đầu vào ngoài provider source. Cần bảo vệ:

- Chỉ đọc repository cần thiết, không cấp token ghi nếu build chỉ fetch.
- Dùng credential từ CI secret store.
- Pin revision và kiểm tra nguồn branch/tag theo policy.
- Bảo vệ branch/tag khỏi force push hoặc thay đổi ngoài review.
- Không execute script tùy ý lấy từ contract repository trong build.
- Kiểm tra contract DSL như code vì Groovy DSL có thể có khả năng thực thi trong quá trình build tùy cách plugin evaluate.
- Hạn chế quyền của build runner và tách secret production khỏi test job.
- Lưu resolved commit SHA và artifact provenance.
- Review thay đổi dependency/plugin version độc lập với contract changes.

Groovy DSL là code-like contract definition; không nên coi repository đó chỉ chứa dữ liệu thuần vô hại. Người có quyền sửa contract source có thể ảnh hưởng provider tests/stub generation. Hãy áp dụng code review, protected branches và quyền CI phù hợp.

### 18.1. Không dùng secret để truy cập Git trong build output

Nếu Maven/Gradle in debug logs hoặc exception chứa URL có embedded token, credential có thể bị lộ. Dùng credential helper/CI integration phù hợp, bật redaction, không đặt token trực tiếp trong URL đã commit và rotate khi nghi ngờ rò rỉ.

## 19. Tính nhất quán giữa provider tests và stub artifacts

Một build tốt phải bảo đảm provider tests và stub artifacts được sinh từ **cùng contract revision**. Nếu provider tests lấy contract C-10 nhưng stub package lại lấy C-11, consumer có thể test trên stub mà provider chưa chứng minh tương thích.

Quy trình mong muốn:

```mermaid
flowchart TD
    A[Resolve contract revision C-10] --> B[Generate provider tests from C-10]
    A --> C[Generate stub mappings from C-10]
    B --> D[Run tests against provider]
    D --> E{Provider verification PASS?}
    E -->|No| F[Do not publish as verified release]
    E -->|Yes| G[Package stub artifact from C-10]
    G --> H[Publish artifact with provider build provenance]
    H --> I[Consumer downloads exact stub version]
```

Đây là nguyên tắc provenance; task/goal thực tế có thể có plugin phases khác nhau, nhưng phải xác minh cùng đầu vào contract được dùng. Không để một job fetch branch remote lần thứ hai sau khi branch đã thay đổi và lấy một revision khác.

### 19.1. Generated test pass nhưng stub không khớp?

Các nguyên nhân có thể:

- Hai build phases lấy hai contract revisions khác nhau.
- Một plugin configuration ghi đè contracts directory.
- Stub artifact cũ còn trong cache hoặc Maven repository.
- Artifact version bị ghi đè bằng nội dung khác.
- Consumer tải version không đúng.
- Generated tests hoặc stubs được tùy biến không nhất quán.

Cần lưu contract revision, provider build version và stub artifact version để điều tra. Tránh tái sử dụng cùng Maven version cho nội dung stub đã thay đổi; artifact version nên bất biến.

## 20. Lựa chọn mô hình theo tình huống

| Tình huống | Lựa chọn thường hợp lý | Vì sao |
|---|---|---|
| Một provider team sở hữu API, thay đổi contract cùng code | Cùng provider repository | Review và version hóa trong một commit |
| Contract chỉ dùng cho một provider và không có governance trung tâm | Cùng provider repository | Ít bước phối hợp |
| Nhiều nhóm cùng review contract trước implementation | Repository riêng | Tách quyền và lifecycle review |
| Contract là sản phẩm dùng chung của platform/API team | Repository riêng | Ownership và policy độc lập |
| Nhiều provider deploy độc lập nhưng một repository monorepo | Contract theo từng provider subproject hoặc repo riêng theo ownership | Tránh nhập lẫn ranh giới |
| Cần audit contract revision riêng với provider release | Repository riêng hoặc artifact version riêng | Có provenance rõ |
| Nhóm chưa có CI pin revision và credential management | Cùng provider repository trước | Tránh tạo dependency ngoài khó tái lập |
| Provider và contract có vòng đời release độc lập rõ ràng | Repository riêng | Có thể quản lý release line riêng |

Không nên chuyển contract sang repo riêng chỉ vì “tách file test cho sạch”. Nếu không có nhu cầu ownership/reuse/audit thực sự, chi phí phối hợp có thể lớn hơn lợi ích.

## 21. Một lộ trình chuyển từ cùng repo sang repo riêng

Nếu provider đang lưu contract tại `src/test/resources/contracts` và muốn tách ra:

1. **Kiểm kê contract hiện tại.** Xác định provider ownership, interaction, base class, matcher và generated outputs.
2. **Chốt cấu trúc repository mới.** Giữ layout theo provider và domain để dễ ánh xạ.
3. **Di chuyển giữ nguyên nội dung trước.** Tránh đồng thời thay đổi contract semantics trong lần tách.
4. **Thiết lập quyền truy cập.** Provider CI có read access, contract maintainers có write/review access.
5. **Pin revision trong provider build.** Bắt đầu với commit/tag cụ thể để tái lập.
6. **Chạy generated provider tests từ repo mới.** So sánh với kết quả trước khi di chuyển.
7. **Sinh stub artifacts và kiểm tra consumer.** Đảm bảo mappings không thay đổi ngoài ý muốn.
8. **Cập nhật ownership/review policy.** Xác định ai approve thay đổi contract.
9. **Chuyển CI sang nguồn mới.** Có thể giữ một giai đoạn đối chiếu đầu vào cũ/mới.
10. **Xóa bản contract cũ sau khi xác nhận.** Tránh hai nguồn cùng được chỉnh sửa song song.

Trong giai đoạn chuyển tiếp, tuyệt đối tránh để provider plugin đọc một số contracts từ thư mục local và một số từ remote mà không có quy tắc rõ. Hai nguồn có thể chứa cùng interaction với nội dung khác nhau.

### 21.1. Tránh dual source of truth

Nếu một contract tồn tại cả trong provider repository và contract repository riêng, cần chỉ định một nguồn authoritative. Bản copy còn lại chỉ nên là generated snapshot hoặc mirror có quy trình đồng bộ. Nếu cả hai đều có thể chỉnh sửa, sớm muộn chúng sẽ lệch nhau.

## 22. Các anti-pattern cần tránh

**Fetch branch mới nhất không pin revision trong release build.** Build lại cùng commit có thể sinh test/stub khác.

**Dùng contract repository như nơi lưu mọi thứ không phân loại.** File cần được nhóm theo provider, domain và owner để tránh nhầm ranh giới.

**Cho consumer sửa contract source mà không có provider review.** Consumer có thể đề xuất nhu cầu, nhưng provider phải tham gia chấp thuận cam kết mà implementation phải đáp ứng.

**Tạo stub artifact trước khi provider verification pass rồi gọi đó là verified.** Stub là đầu ra contract; provider pass là bằng chứng implementation.

**Coi consumer stub test xanh là provider production compatible.** Consumer test chỉ chứng minh client xử lý stub; generated provider tests phải chạy trên implementation.

**Dùng một repository riêng nhưng không có release policy.** Contract revision thay đổi liên tục mà provider builds không pin được.

**Để stub artifact version mutable.** Consumer có thể tải nội dung khác nhau với cùng tọa độ/version.

**Nhầm remote contract repository với Pact Broker.** SCC contract source và Pact Broker có mô hình lưu trữ/verification khác nhau.

**Mock toàn bộ provider trong generated tests.** Có thể làm test xanh mà không kiểm tra controller/serializer/business path cần bảo vệ.

**Đặt credential trong build file.** Dễ lộ token qua Git history và logs.

## 23. Chẩn đoán khi provider build không tìm thấy contract

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy contract files | Sai contracts directory/path | Xác nhận plugin source path hoặc remote repository path |
| Remote checkout thất bại | URL, network, credential hoặc quyền | Kiểm tra read access và secret injection |
| Checkout được branch nhưng thiếu contract mới | Branch/revision sai hoặc chưa merge | Kiểm tra resolved commit và branch policy |
| Generated tests bằng 0 | Contract path rỗng hoặc cấu hình plugin không được áp dụng | Kiểm tra plugin execution/contract count |
| Generated tests không compile | Base class/package/import hoặc DSL mismatch | Xem generated source và cấu hình base class |
| Tests fail sau khi tách repo | Nội dung/revision khác hoặc state setup sai | So contract revision, matcher và provider fixture |
| Consumer stub không được tải | Stub artifact chưa publish hoặc tọa độ sai | Kiểm tra group/artifact/version/classifier |
| Consumer dùng stub cũ | Cache/version mutable hoặc dependency resolution | Pin version, refresh có kiểm soát, kiểm tra artifact provenance |
| Provider test pass nhưng consumer fail | Stub khác revision hoặc consumer dùng adapter khác | So contract revision, generated mapping và client |
| Build local pass nhưng CI fail | Credential, network, branch hoặc plugin version khác | So môi trường và resolved inputs |

Không nên chỉ tăng retry cho lỗi checkout nếu nguyên nhân là permission denied hoặc branch không tồn tại. Báo lỗi sớm với contract repository URL (đã redacted), revision, path và plugin version sẽ giúp điều tra.

## 24. Checklist chọn và vận hành nơi lưu contract

- [ ] Mỗi contract có provider owner và mục đích tương tác rõ ràng.
- [ ] Đã quyết định contract source thuộc provider repository hay repository riêng dựa trên ownership/lifecycle.
- [ ] Nếu cùng provider repo, plugin trỏ đúng `src/test/resources/contracts` hoặc path được cấu hình.
- [ ] Nếu repo riêng, provider build có read access tối thiểu và revision được pin.
- [ ] Không dùng branch trôi nổi làm nguồn duy nhất cho release build tái lập.
- [ ] Lưu contract revision trong build provenance.
- [ ] SCC plugin/dependency versions được khóa và tương thích với Java/Spring/Gradle/Maven.
- [ ] Groovy/YAML contract được review như mã có ảnh hưởng tới generated tests/stubs.
- [ ] Generated provider tests chạy trên implementation thật và provider states được cô lập.
- [ ] Provider build chỉ publish stub artifact sau quy trình verification phù hợp.
- [ ] Stub artifact được version hóa bất biến và truy vết tới provider build/contract revision.
- [ ] Consumer dùng Stub Runner tải đúng stub artifact/version.
- [ ] Không nhầm contract source repo, stub artifact repository và Pact Broker.
- [ ] Không có hai nguồn authoritative cùng chỉnh sửa một contract.
- [ ] Breaking changes có consumer/provider review và migration plan.
- [ ] Credential remote repository nằm trong secret store, không commit/log.
- [ ] CI báo rõ resolved contract revision, số generated tests và stub artifact được tạo.
- [ ] Build không âm thầm pass khi zero contract/test được tìm thấy.
- [ ] Monorepo tách contract theo provider độc lập, không nhập lẫn ownership.
- [ ] Khi migrate repository, đối chiếu generated tests và stub output trước khi bỏ nguồn cũ.

**Kết luận:** lưu hợp đồng cùng provider giúp **contract, implementation và lịch sử build đi cùng nhau**, thường là lựa chọn đơn giản và tái lập tốt khi provider team sở hữu API. Repository riêng hữu ích khi cần **quản trị, review, reuse hoặc vòng đời contract độc lập**, nhưng phải bổ sung quy tắc ownership, pin revision, credential và provenance. Dù chọn mô hình nào, SCC vẫn cần sinh provider tests từ đúng contract source, chạy chúng trên implementation thật và phát hành stub artifacts từ cùng revision. Hãy phân biệt contract source repository với stub artifact repository và Pact Broker để mỗi thành phần cung cấp đúng loại bằng chứng mà provider/consumer CI cần.
