# Phân phối stub và hợp đồng giữa các repository độc lập

Trong kiến trúc nhiều repository, consumer và provider thường được phát triển, build và phát hành bởi các pipeline riêng. Consumer cần biết chính xác API hoặc message mà provider cam kết hỗ trợ; provider cần nhận được hợp đồng mới để xác minh trước khi phát hành; các bài integration test của consumer đôi khi cần một stub có thể tải xuống mà không phải checkout source của provider.

Nếu hai nhóm chia sẻ hợp đồng bằng cách gửi file qua chat, sao chép JSON vào repository khác hoặc dùng một artifact tên cố định có thể bị ghi đè, bằng chứng tương thích nhanh chóng mất độ tin cậy. Consumer có thể test với stub cũ trong khi provider đã đổi contract; provider có thể verify Pact mới nhưng consumer lại dùng stub từ build khác; CI không biết repository nào cần chạy lại khi hợp đồng thay đổi.

Bài thuộc chương **Tích hợp nhiều dự án**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là tổ chức nơi lưu trữ hợp đồng, phân phối stub giữa các repository độc lập, định danh phiên bản, kích hoạt pipeline liên dự án và bảo đảm consumer/provider dùng cùng một nguồn bằng chứng.

## 1. Vì sao cần một cơ chế phân phối chung?

Giả sử có ba repository:

- order-service: consumer gọi API của inventory.
- inventory-service: provider sở hữu endpoint tồn kho.
- order-acceptance-tests: repository chạy integration test cho luồng đặt hàng.

Mỗi repository có vòng đời riêng:

| Repository | Chủ sở hữu chính | Công việc liên quan contract |
|---|---|---|
| order-service | Nhóm Order | Viết consumer Pact, publish Pact và chạy consumer tests |
| inventory-service | Nhóm Inventory | Quản lý API, xác minh Pact, sinh stub nếu dùng Spring Cloud Contract |
| order-acceptance-tests | Nhóm Quality/Platform | Tải stub phù hợp, chạy test tích hợp theo phiên bản được chọn |

Các repository không nên cần đọc trực tiếp working tree của nhau để build thường ngày. Thay vào đó, hợp đồng và stub được trao đổi qua một hệ thống có định danh phiên bản:

- **Pact Broker** lưu Pact được consumer publish, verification results và dữ liệu phiên bản/branch/deployment để đánh giá tương thích.
- **Artifact repository** như Maven repository hoặc container/package registry phân phối artifact stub đã version hóa.
- **Git repository** lưu source contract và mã kiểm thử do nhóm sở hữu quản lý.
- **CI/CD** điều phối build, publish, verification, thông báo và deployment gate.

Mỗi công cụ có một vai trò khác nhau. Pact Broker là nơi quản lý Pact và bằng chứng xác minh; Maven repository là nơi phân phối stub JAR; Git là nơi review source contract. Không nên coi chúng là những kho có thể thay thế nhau.

## 2. Chọn mô hình phân phối theo công cụ

Pact và Spring Cloud Contract có workflow phân phối khác nhau.

| Khía cạnh | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nguồn hợp đồng | Consumer tạo Pact từ tương tác consumer thực sự cần | Contract DSL thường được quản lý trong repository của provider |
| Phân phối hợp đồng | Consumer publish Pact lên Broker | Contract source được build cùng provider hoặc lấy từ nguồn SCM được cấu hình |
| Xác minh provider | Provider tải Pact theo selectors rồi chạy verification | Plugin sinh provider tests từ contract và chạy trên ứng dụng provider |
| Phân phối stub | Pact mock server phục vụ consumer test; Pact file có thể được lấy từ Broker để dựng mock khi cần | Provider build sinh stubs và publish dưới dạng artifact, thường là stubs JAR |
| Bằng chứng tương thích | Verification results và Matrix trong Broker | Generated test results, artifact/version và pipeline policy |
| Quyết định deploy | can-i-deploy dựa trên Broker Matrix | Cổng CI/CD dựa trên test/artifact/version hoặc tích hợp thêm Pact Broker nếu tổ chức dùng cả hai |

**Không nên ép hai công cụ vào cùng một mô hình kho lưu trữ.** Nếu dự án dùng Pact, hãy để consumer publish Pact và provider xác minh Pact đó. Nếu dự án dùng Spring Cloud Contract, hãy quản lý contract source, generated tests và stubs theo artifact/version của SCC. Một tổ chức có thể dùng cả hai cho những boundary khác nhau, nhưng cần ghi rõ công cụ nào là nguồn sự thật cho từng giao tiếp.

## 3. Mô hình phân phối Pact giữa các repository

Trong Pact, consumer là bên tạo ra hợp đồng theo nhu cầu của mình. Consumer CI chạy test với Pact mock server, tạo Pact file rồi publish lên Pact Broker với consumer version bất biến.

Provider CI tải các Pact cần hỗ trợ dựa trên consumer version selectors, chạy verification với provider implementation và publish kết quả dưới provider version cụ thể.

```mermaid
flowchart LR
    subgraph C["Repository: order-service"]
      CT[Consumer tests] --> PF[Generate Pact]
      PF --> PUB[Publish Pact]
    end
    PUB --> B[(Pact Broker)]
    B --> SEL[Provider selectors]
    subgraph P["Repository: inventory-service"]
      SEL --> PV[Provider verification]
      PV --> RES[Publish verification result]
    end
    RES --> B
    B --> G[Compatibility Matrix]
    G --> D[can-i-deploy]
```

Luồng này không yêu cầu provider checkout repository consumer. Provider chỉ cần tải Pact đã publish, cùng metadata cần thiết để xác định consumer version và branch.

Consumer CI chịu trách nhiệm checkout commit cụ thể, chạy test, tạo Pact, publish với consumer version bất biến, gắn branch metadata và lưu build/report link. Provider CI chịu trách nhiệm build implementation, lấy Pact theo selectors, chuẩn bị provider states, chạy verification trên target thật, publish result với provider version và lưu report.

Pact Broker là điểm trao đổi hợp đồng giữa hai repository; consumer và provider vẫn giữ quyền sở hữu code và pipeline của mình.

## 4. Pact Broker không phải Maven repository chứa stub JAR

Một nhầm lẫn thường gặp là cho rằng publish Pact lên Broker đồng nghĩa đã publish một stub artifact để mọi repository có thể tải như dependency Maven.

Pact Broker lưu Pact documents và verification/deployment metadata. Nó hỗ trợ workflow consumer-driven contract testing và compatibility Matrix. Nó không tự động biến mỗi Pact thành một dependency Maven có tọa độ groupId:artifactId:version.

Nếu consumer test dùng Pact mock server, mock server được tạo từ Pact trong consumer test. Nếu một repository integration riêng cần mô phỏng provider, có thể lấy Pact file phù hợp rồi chạy mock server hoặc dùng cơ chế phù hợp của Pact tooling. Cần cố định Pact version/URL và không tải một Pact mới nhất tùy ý.

Đối với Spring Cloud Contract, stubs JAR có thể được publish như artifact để consumer test tải bằng Stub Runner. Đây là mô hình artifact repository riêng.

## 5. Mô hình phân phối Spring Cloud Contract giữa các repository

Với Spring Cloud Contract, source contract thường nằm trong repository của provider, vì provider chịu trách nhiệm duy trì các hợp đồng và generated tests xác minh implementation của mình.

Ví dụ, inventory-service chứa contract DSL trong src/test/resources/contracts. SCC plugin sinh provider tests và stubs từ contract; build provider chạy generated tests, đóng gói stubs JAR và publish cùng version. order-service hoặc order-acceptance-tests khai báo stub dependency và dùng Stub Runner để tải artifact.

```mermaid
flowchart TD
    subgraph P["Repository: inventory-service"]
      DSL[Contract DSL] --> GEN[Generate provider tests and stubs]
      GEN --> TEST[Run generated provider tests]
      TEST --> JAR[Build stubs JAR]
      JAR --> PUB[Publish versioned artifact]
    end
    PUB --> R[(Maven artifact repository)]
    subgraph C["Repository: order-service / acceptance tests"]
      DEP[Declare stub coordinate] --> SR[Stub Runner]
      SR --> R
      SR --> MOCK[Start stub server]
      MOCK --> CT[Run consumer/integration tests]
    end
```

Provider build là nơi kiểm tra contract source với implementation. Consumer build chỉ cần tải stub version đã chọn và chạy test. Nhóm consumer không phải tự sao chép contract DSL từ provider.

Một cấu trúc repository minh họa:

```text
inventory-service/
  src/
    main/java/
    test/java/
    test/resources/
      contracts/
        stock/
          get-stock.groovy
          reserve-stock.groovy
  build.gradle
```

Contract DSL được review như code: có owner, lịch sử thay đổi, pull request và kiểm tra CI. Không sửa generated provider test hoặc stub bằng tay. Sửa source contract hoặc implementation, sau đó chạy lại generation để artifact phản ánh đúng nguồn.

## 6. Publish stubs JAR lên artifact repository

Spring Cloud Contract plugin có thể tạo stubs artifact từ contract source. Cách publish phụ thuộc Maven/Gradle, plugin version và cấu hình repository của dự án. Mô hình tọa độ artifact thường gồm:

```text
groupId    = com.example.inventory
artifactId = inventory-service
version    = 2.8.0
classifier = stubs
extension  = jar
```

Tọa độ này giúp consumer repository khai báo rõ stub cần tải:

```text
com.example.inventory:inventory-service:2.8.0:stubs
```

Đây là minh họa về tọa độ Maven; cách khai báo classifier và repository URL cụ thể phải khớp artifact thực tế mà SCC plugin publish.

Một project có thể dùng Maven Publish để publish artifact đã được plugin SCC tạo ra. Phần repository và credential configuration có thể có dạng:

```kotlin
publishing {
    repositories {
        maven {
            name = "internalReleases"
            url = uri(
                providers.gradleProperty("releasesRepositoryUrl").get()
            )
            credentials {
                username = providers.gradleProperty("repoUser").orNull
                password = providers.gradleProperty("repoPassword").orNull
            }
        }
    }
}
```

Đoạn trên chỉ minh họa repository và credential configuration; nó không tự tạo stubs JAR. Cần khai báo publication trỏ đúng artifact classifier stubs do SCC plugin tạo. Không commit username/password thật vào source control; CI cấp credential qua secret store.

Consumer có thể khai báo dependency:

```kotlin
dependencies {
    testImplementation(
        "com.example.inventory:inventory-service:2.8.0:stubs"
    )
}
```

Consumer cần repository nội bộ tương ứng trong cấu hình dependency resolution. Nếu dùng Stub Runner remote mode, không nhất thiết phải khai báo stubs JAR như dependency compile-time; Stub Runner có thể tải artifact theo tọa độ đã cấu hình.

## 7. Tải stub bằng Spring Cloud Contract Stub Runner

Stub Runner giúp consumer test khởi chạy stub server từ artifact đã publish. Một test có thể khai báo:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.inventory:inventory-service:2.8.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryIntegrationTest {
    // Consumer gọi stub server do Stub Runner khởi chạy.
}
```

Chuỗi ids trong ví dụ minh họa group, artifact, version, classifier và port. Cú pháp/port mapping cần khớp phiên bản SCC đang dùng. REMOTE yêu cầu Stub Runner tải artifact từ repository được cấu hình; LOCAL dùng artifact đã có ở local repository, còn CLASSPATH dùng stub có sẵn trên classpath trong các cấu hình phù hợp.

Consumer test có thể inject URL/port do Stub Runner cung cấp, sau đó cấu hình HTTP client của consumer trỏ tới stub. Không hard-code URL của provider production.

Dùng version cụ thể trong CI release/reproducible test. Chỉ dùng dynamic version như dấu cộng nếu workflow chủ động muốn lấy bản mới nhất và chấp nhận tính không tái lập. Ghi version stub đã tải vào test report; không để local cache che khuất việc artifact trên remote repository đã được cập nhật.

## 8. Contract source và stub artifact phải có quan hệ truy nguyên

Một stub JAR nên truy ngược được về repository chứa source contract, commit SHA, provider version, build run, SCC plugin version, artifact coordinate/checksum và kết quả generated provider tests.

Ví dụ provenance manifest:

```json
{
  "provider": "inventory-service",
  "providerVersion": "2.8.0",
  "sourceRepository": "https://git.example.com/platform/inventory-service",
  "sourceCommit": "8f3a1c9d4b2e7a6f",
  "contractPath": "src/test/resources/contracts",
  "buildRun": "run-842",
  "plugin": "spring-cloud-contract",
  "stubArtifact": {
    "coordinate": "com.example.inventory:inventory-service:2.8.0:stubs",
    "sha256": "4c91..."
  }
}
```

Đây là manifest minh họa do CI tạo, không phải định dạng mặc định của SCC. Lưu nó cạnh artifact hoặc trong build metadata để khi consumer test thất bại, nhóm biết chính xác stub được tạo từ contract revision nào.

## 9. Quản lý version để tránh ghi đè stub

Stub là artifact được consumer dùng để mô phỏng provider. Nếu cùng tọa độ version bị publish lại với nội dung khác, kết quả test sẽ khó tái lập.

Không nên publish nhiều nội dung khác nhau dưới một version release như 2.8.0. Dùng version release bất biến cho contract/stub đã phát hành; version snapshot hoặc build version có quy tắc rõ cho nhánh phát triển; commit SHA hoặc CI build ID trong metadata; artifact digest; và repository policy cấm overwrite release artifacts.

| Artifact | Dùng cho | Quy tắc |
|---|---|---|
| 2.8.0 | Consumer release regression | Bất biến |
| 2.9.0-rc.1 | Kiểm thử candidate release | Bất biến sau khi publish |
| 2.9.0-SNAPSHOT | Tích hợp phát triển liên tục | Có thể thay đổi theo repository policy; không dùng làm bằng chứng release |
| 2.9.0-build.842 | Build cụ thể | Bất biến, gắn run ID |
| 8f3a1c9d | Version theo source commit | Chỉ tái sử dụng nếu artifact tương ứng thực sự giống nhau |

Một dynamic version tiện để cập nhật stub tự động nhưng làm giảm khả năng tái lập. Với CI của pull request, có thể dùng version từ branch/build. Với release, hãy pin version hoặc digest.

## 10. Branch và môi trường khi phân phối stub

Repository độc lập có thể có nhiều nhánh phát triển song song. Consumer order-service có feature branch cần thử API mới; provider inventory-service có feature branch thay đổi response; main branch vẫn phải giữ tương thích với các consumer đang chạy production.

Không nên để consumer feature branch tải ngẫu nhiên stub mới nhất từ provider main rồi kết luận hai feature branch tương thích. Hãy xác định rõ quan hệ giữa hai nhánh:

| Consumer branch | Stub/provider branch | Mục đích |
|---|---|---|
| main | main hoặc release stub | Bảo vệ tích hợp đang phát triển chính |
| feature/order-v2 | Stub từ feature/stock-v2 đã publish | Kiểm tra thay đổi phối hợp |
| release/2.8 | Stub version 2.8.x | Regression trên release line |
| Consumer production version | Provider version deployed | Bảo vệ compatibility đang chạy |

Với Pact, branch metadata và selectors giúp chọn Pact phù hợp. Với SCC, artifact version/repository path hoặc snapshot channel cần biểu diễn đúng branch/build. Không coi tên branch là bằng chứng compatibility; provider verification hoặc test result mới là bằng chứng.

Một artifact được build từ branch feature/stock-v2 không có nghĩa nó đã được deploy lên staging. Branch, version và environment là ba thuộc tính riêng. Deployment record cần phản ánh trạng thái thực tế của môi trường.

## 11. Pipeline provider: tạo, xác minh và publish stub

Một pipeline provider có thể thực hiện:

1. Checkout source commit cụ thể.
2. Compile và chạy unit tests.
3. Generate provider tests/stubs từ contract source.
4. Chạy generated provider tests trên Spring Boot.
5. Build JAR/container provider.
6. Package stubs JAR.
7. Publish provider artifact và stubs artifact với version bất biến.
8. Tạo provenance manifest.
9. Publish test reports/build links.
10. Thông báo consumer repositories hoặc phát event khi stub version mới sẵn sàng.

Không publish stub release nếu generated provider tests thất bại. Nếu artifact được publish trước khi test hoàn tất vì tối ưu pipeline, hãy để nó ở staging/quarantine repository và không đánh dấu là release-ready cho tới khi các cổng đạt.

Có thể tách thành các job contract-check, package, publish và announce. Job publish cần phụ thuộc vào kết quả kiểm thử và artifact đúng từ build. Không tự build lại ở job publish nếu điều đó có thể tạo nội dung khác.

## 12. Pipeline consumer: lấy đúng stub và chạy kiểm thử

Consumer repository có thể checkout commit consumer, chọn stub version theo cấu hình release/branch, tải artifact, xác minh checksum/metadata, khởi chạy Stub Runner, cấu hình consumer base URL tới stub, chạy integration/consumer tests và lưu version stub đã dùng trong report.

Nếu test consumer chạy trên Pact mock server, không cần tải SCC stub cho cùng interaction. Hãy chọn một cơ chế mô phỏng nhất quán để tránh hai nguồn dữ liệu trả response khác nhau.

Có thể truyền version qua Gradle property:

```kotlin
val inventoryStubVersion =
    providers.gradleProperty("inventoryStubVersion")
        .orElse("2.8.0")

dependencies {
    testImplementation(
        "com.example.inventory:inventory-service:" +
            inventoryStubVersion.get() + ":stubs"
    )
}
```

Đây là ví dụ minh họa cách truyền version qua Gradle property. CI có thể pin giá trị trong pipeline hoặc version catalog; không để local developer và release pipeline vô tình dùng các giá trị khác nhau mà không ghi lại.

## 13. Phân phối contract source qua Git submodule hoặc checkout trực tiếp

Một số nhóm cân nhắc để consumer checkout repository provider rồi đọc contract source trực tiếp. Cách này có thể phù hợp cho tooling hoặc một monorepo, nhưng có nhược điểm trong các repository độc lập:

- Consumer build bị phụ thuộc vào availability và quyền truy cập Git của provider repository.
- Branch/revision của provider phải được pin riêng.
- Consumer có thể đọc source contract chưa được publish hoặc chưa được provider test.
- Checkout source không cung cấp stub artifact đã build.
- CI phải quản lý nhiều credential và checkout strategy.

Git submodule hoặc multi-repo checkout có thể dùng trong workflow phát triển phối hợp, nhưng không nên là cơ chế phân phối runtime stub duy nhất cho pipeline release.

Nếu dùng Git để chia sẻ contract source, pin commit cụ thể và lưu commit đó trong provenance. Với SCC, artifact stubs JAR thường thuận tiện hơn cho consumer test vì đã đóng gói stub và có thể tải qua Maven repository.

## 14. Không gửi file Pact hoặc stub thủ công qua chat

Copy file Pact JSON từ máy developer sang repository provider có thể hữu ích khi điều tra nhanh, nhưng không tạo workflow phân phối đáng tin:

- Không rõ file được tạo từ consumer commit nào.
- Có thể bị chỉnh sửa sau khi tạo.
- Không có consumer version/branch metadata.
- Không tự động kích hoạt provider verification.
- Không có verification result gắn với provider version.
- Dễ dùng nhầm file cũ.

Hãy publish Pact từ consumer CI lên Broker. Nếu cần trao đổi một bản để debug, giữ nguyên Pact file và metadata, ghi rõ đó là bản điều tra, không coi nó là nguồn contract chính thức.

Tương tự, không đính kèm stub JAR vào email/chat như cách phát hành. Publish artifact vào repository có version và digest, sau đó consumer tải theo tọa độ.

## 15. Kích hoạt pipeline liên repository

Khi consumer publish Pact mới hoặc provider publish stub mới, repository liên quan cần biết để chạy test phù hợp. Các cơ chế thường gặp gồm webhook từ Pact Broker, pipeline trigger giữa các project, repository dispatch/event bus, scheduled compatibility checks, consumer pipeline chủ động tải version stub đã pin và release orchestration theo dependency graph.

### Với Pact

Consumer publish Pact mới lên Broker. Broker webhook có thể kích hoạt provider verification pipeline. Provider CI tải Pact theo selectors, verify và publish result. Consumer/provider deployment pipeline sau đó dùng can-i-deploy để đánh giá candidate version.

Webhook chỉ là tín hiệu bắt đầu công việc, không phải bằng chứng verification đã xong. Consumer/provider pipeline cần theo dõi trạng thái thực và giữ deployment gate đóng khi Broker chưa có result.

### Với Spring Cloud Contract

Provider publish stubs JAR version mới. CI có thể trigger các consumer repository cần kiểm tra stub mới. Consumer tải artifact version cụ thể, chạy test, sau đó báo kết quả về pipeline orchestration hoặc status dashboard.

Không nên trigger mọi consumer cho mọi thay đổi nếu dependency graph cho phép xác định các consumer thực sự dùng provider. Nhưng với thay đổi shared API, cần có danh sách consumer owner và chính sách test coverage rõ.

## 16. Webhook và event phải idempotent

Một event có thể được gửi lại do timeout, retry hoặc broker delivery semantics. Pipeline trigger cần xử lý event trùng lặp:

- Dùng event ID hoặc kết hợp Pact version/build ID làm khóa idempotency.
- Nếu cùng event đã có provider verification job đang chạy, không tạo hàng loạt job trùng.
- Nếu job trước thất bại vì hạ tầng, cho phép retry có kiểm soát.
- Lưu event payload đã nhận và job ID được tạo.
- Không đánh dấu event hoàn tất trước khi verification result/artifact publish thành công.

Với stub publication, nếu cùng artifact version đã tồn tại nhưng digest khác, dừng và báo lỗi version collision. Không overwrite để sửa event cũ.

## 17. Tổ chức artifact repository và quyền truy cập

Repository chứa stub cần chính sách tương tự artifact production: tách release repository và snapshot/development repository; cấm overwrite release version; cấp read-only credential cho consumer CI; chỉ provider release pipeline có quyền publish artifact provider/stub; dùng TLS và secret manager của CI; lưu checksum và metadata; thiết lập retention phù hợp; audit ai publish hoặc xóa artifact.

| Actor | Quyền tối thiểu |
|---|---|
| Provider build | Đọc dependency, publish provider/stub artifact |
| Consumer build | Đọc stub artifact; publish Pact lên Broker nếu dùng Pact |
| Provider verification | Đọc Pact Broker, publish verification result |
| Deployment pipeline | Đọc compatibility data; ghi deployment record khi deploy thành công |
| Developer local | Đọc artifact phù hợp; không cần quyền overwrite release |

Nếu Pact Broker dùng token riêng, không tái sử dụng credential Maven repository. Tách secret theo dịch vụ để thu hồi quyền độc lập. Consumer CI không nên có quyền publish đè stub của provider.

## 18. Versioning và retention khi nhiều consumer dùng cùng stub

Một provider có thể có nhiều consumer với chu kỳ release khác nhau. Không thể xóa stub cũ ngay khi stub mới được publish nếu consumer cũ vẫn cần chạy regression hoặc hỗ trợ release line.

Nên có chính sách retention dựa trên consumer versions còn được triển khai, release branches còn được hỗ trợ, thời gian audit/reproduce build, artifact promotion/rollback requirements và chi phí lưu trữ.

Một version cũ có thể không còn là lựa chọn mặc định nhưng vẫn cần được giữ để tái lập một incident hoặc chạy test release branch.

Với Pact Broker, cần retention policy cho Pact versions và verification results nhưng phải cẩn thận không xóa dữ liệu đang được selectors/deployment records cần. Việc dọn dẹp Broker và Maven artifacts là hai quy trình riêng.

## 19. Thay đổi contract: publish trước, consume sau

Khi provider thay đổi contract, quy trình cần tránh consumer tải stub mới trước khi provider implementation và generated tests sẵn sàng.

Một thứ tự thường phù hợp cho thay đổi mở rộng tương thích:

1. Provider cập nhật contract source.
2. Provider generated tests và implementation được cập nhật.
3. Provider CI chạy tests.
4. Provider publish stub/artifact version mới.
5. Consumer CI được trigger hoặc chủ động nâng stub version.
6. Consumer tests chạy và xác nhận code xử lý response/request mới.
7. Provider/consumer phát hành theo thứ tự tương thích.

Với Pact, thứ tự khác ở điểm consumer tạo Pact trước: consumer publish Pact; provider verification xác minh Pact; Broker lưu kết quả; deployment gate đánh giá compatibility.

Nếu provider muốn xóa field hoặc đổi semantics, hãy xác định consumer versions đang chạy, tạo giai đoạn provider hỗ trợ cả cũ và mới nếu có thể, chuyển consumer, xác minh các versions cần hỗ trợ và chỉ bỏ behavior cũ khi consumer cũ đã ngừng sử dụng hoặc API version mới được phát hành theo kế hoạch.

Stub mới có thể giúp consumer phát hiện thay đổi, nhưng nó không thay thế quyết định tương thích trong Pact Broker hoặc release orchestration.

## 20. Consumer cần biết stub nào đang được sử dụng

Một test report chỉ ghi integration tests passed là chưa đủ nếu không biết test chạy với stub version nào.

Nên ghi stub group/artifact/version/classifier, artifact URI và digest, provider source commit, build URL tạo stub, thời điểm tải artifact, consumer commit/build URL, test report URL và profile/environment test.

Ví dụ report:

```text
consumer=order-service
consumerCommit=c71d2e...
consumerBuild=run-901
provider=inventory-service
stubCoordinate=com.example.inventory:inventory-service:2.8.0:stubs
stubDigest=sha256:4c91...
stubSourceCommit=8f3a1c9d...
testResult=PASS
```

Nếu consumer test thất bại, nhóm có thể xác định nó dùng stub version nào và so sánh với provider contract source. Nếu test pass nhưng production lỗi, report cho biết stub có thể đã cũ so với provider đang chạy.

## 21. Phân biệt stub test với provider verification

Stub test và provider verification trả lời hai câu hỏi khác nhau:

- **Consumer test với stub:** consumer có gửi request/đọc response đúng theo stub/contract đã chọn không?
- **Provider verification:** provider implementation thật có đáp ứng contract không?

Một consumer test pass với stub không chứng minh provider thật đang trả response đó. Một provider verification pass không chứng minh consumer code đã tích hợp stub đúng hoặc xử lý response đúng trong mọi luồng nghiệp vụ.

```mermaid
flowchart LR
    A[Contract source or Pact] --> B[Stub]
    B --> C[Consumer test]
    A --> D[Provider verification]
    D --> E[Provider implementation]
    C --> F[Consumer compatibility evidence]
    D --> G[Provider compatibility evidence]
```

Với Pact, consumer test tạo Pact qua mock server, còn provider verification chạy trên provider thật. Với SCC, cùng contract source có thể sinh provider tests và stubs. Dù công cụ nào, cần chạy cả phía consumer và provider theo vai trò của từng bằng chứng.

## 22. Kiểm soát cache để tránh dùng stub cũ

Maven/Gradle cache và Stub Runner cache có thể khiến consumer tiếp tục dùng artifact cũ dù version mới đã publish.

Một số biện pháp:

- Dùng version bất biến và tăng version khi contract thay đổi.
- Không tái sử dụng release version cho nội dung khác.
- Với snapshot, hiểu rõ metadata/update policy và cache TTL.
- Ghi tọa độ/version/digest thực tế trong report.
- Khi điều tra, xác nhận artifact đến từ local cache hay remote repository.
- Không xóa toàn bộ cache trong mọi build nếu không cần; thay vào đó pin version và kiểm tra metadata.

Nếu artifact cùng version nhưng digest khác giữa local và remote, coi đó là lỗi repository immutability/provenance. Không chấp nhận test xanh từ một artifact không thể xác định nguồn.

## 23. Phối hợp nhiều consumer repository

Khi một provider có nhiều consumer, cần catalog quan hệ dependency:

| Provider | Consumer | Cách phân phối | Owner |
|---|---|---|---|
| inventory-service | order-service | Pact Broker hoặc SCC stubs | Inventory + Order |
| inventory-service | warehouse-dashboard | Pact Broker hoặc SCC stubs | Inventory + Warehouse |
| pricing-service | inventory-service | Contract riêng theo boundary | Pricing + Inventory |

Catalog có thể được duy trì trong service registry, Backstage catalog hoặc tài liệu kiến trúc. Bài học ở đây là cần biết ai tiêu thụ contract để trigger test, thông báo breaking change và giữ artifact cần thiết.

Không suy ra consumer chỉ từ tên repository. Một service có thể dùng nhiều provider; một provider có thể có consumer ngoài tổ chức. Owner và dependency mapping cần được quản lý rõ.

## 24. Xử lý khi consumer tải stub thất bại

Một lỗi tải stub không phải contract mismatch.

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| 401/403 | Credential hoặc permission | Kiểm tra token read-only và repository ACL |
| 404 | Sai tọa độ/version/classifier hoặc artifact chưa publish | Kiểm tra build provider và tọa độ |
| Timeout | Repository/network unavailable | Retry có giới hạn, giữ test blocked |
| Checksum mismatch | Artifact bị thay đổi hoặc cache lỗi | Dừng, kiểm tra digest/provenance |
| Stub Runner không tìm thấy port | Cấu hình ids/port sai | Kiểm tra classifier và port mapping |
| Consumer gọi nhầm provider URL | Base URL không trỏ tới stub | Kiểm tra test profile/client config |
| Stub trả response cũ | Version/cache không đúng | Ghi version thực tế, pin version mới |
| Stub không khớp request | Contract/stub mismatch hoặc consumer gửi sai request | Đọc mapping report và test request |

Không biến lỗi tải artifact thành test PASS bằng cách fallback sang production provider. Nếu repository không sẵn sàng, consumer test cần báo lỗi hạ tầng và giữ nguyên bằng chứng thiếu.

## 25. Xử lý khi provider verification không nhận Pact mới

Với Pact, consumer publish Pact nhưng provider CI có thể chưa tải được Pact mới vì webhook chưa kích hoạt, selector bỏ feature branch, consumer version/branch metadata thiếu, provider job dùng cache/Pact URL cũ, Broker token thiếu quyền đọc hoặc verification result được publish cho provider version khác.

Quy trình:

1. Xác nhận consumer CI publish Pact thành công.
2. Mở Pact Broker để xác định consumer version/branch và Pact revision.
3. Kiểm tra provider selectors có chọn version đó không.
4. Kiểm tra provider job tải đúng Pact content.
5. Chạy verification và lưu report.
6. Publish result với provider version đúng.
7. Kiểm tra Broker Matrix cập nhật.
8. Chạy lại can-i-deploy khi cần.

Không suy ra provider đã xác minh Pact mới chỉ vì pipeline provider gần đây có màu xanh. Phải đối chiếu đúng consumer version và provider version trong Broker.

## 26. Pipeline minh họa cho hai repository độc lập

Một luồng SCC có thể được mô tả bằng pseudocode:

```yaml
# Repository: inventory-service
jobs:
  verify-and-publish-stubs:
    steps:
      - checkout:
          revision: exact-commit
      - generate_contract_tests_and_stubs: true
      - run_provider_contract_tests: true
      - package_stubs:
          classifier: stubs
      - publish_immutable_artifact:
          coordinate: com.example.inventory:inventory-service
          version: build-version
      - publish_provenance:
          source_commit: exact-commit
          build_url: current-run-url
          artifact_digest: calculated-digest
      - notify_consumers:
          event: inventory-stub-published
```

Consumer repository:

```yaml
# Repository: order-service
jobs:
  test-with-inventory-stub:
    steps:
      - checkout:
          revision: exact-commit
      - resolve_stub:
          coordinate: com.example.inventory:inventory-service
          version: pinned-version
          classifier: stubs
      - verify_artifact_digest: true
      - start_stub_runner: true
      - run_consumer_integration_tests: true
      - record_stub_version_in_report: true
```

Đây là pseudocode mô tả phụ thuộc công việc, không phải file YAML chạy trực tiếp trên một CI vendor. Tên task, biến và syntax phải được chuyển sang nền tảng CI thực tế.

Với Pact, thay bước publish stubs bằng consumer publish Pact lên Broker; provider pipeline được trigger để verify Pact mới và publish result. Hai mô hình có thể cùng tồn tại nhưng cần định danh rõ loại artifact/evidence.

## 27. Release và promotion giữa các môi trường

Stub artifact thường không cần build lại cho từng environment. Một stubs JAR được tạo từ contract version cụ thể có thể được dùng trong local, CI và acceptance test nếu test profile không phụ thuộc environment-specific data.

Provider artifact cũng nên được build một lần và promote qua các môi trường. Không rebuild stub hoặc provider artifact ở staging rồi dùng version đó cho production nếu nội dung thay đổi.

Với Pact Broker, verification results gắn provider version; deployment records gắn version với environment. Sau khi deploy thành công, record deployment để selector biết version thực tế đang chạy. Không record trước deployment.

Với SCC stubs, consumer test có thể pin stub version từ release provider. Nếu provider candidate chưa release, dùng build version riêng ở repository snapshot/staging và không nhầm nó với version đang deployed.

## 28. Bảo mật và quyền sở hữu hợp đồng

Contract và stub có thể chứa dữ liệu ví dụ, endpoint nội bộ hoặc metadata. Dù payload test không phải dữ liệu production, vẫn cần kiểm soát:

- Không dùng thông tin cá nhân hoặc token thật trong fixture.
- Không nhúng credential vào Pact metadata, stub mapping hoặc repository URL.
- Giới hạn quyền publish Pact và verification result.
- Consumer chỉ cần quyền đọc stubs artifact.
- Provider sở hữu quyền publish stubs của mình.
- Giữ audit log cho việc publish/xóa artifact.
- Không dùng production data để tạo provider state.
- Không public Broker hoặc Maven repository nếu tổ chức yêu cầu truy cập nội bộ.

Một repository không nên có quyền sửa contract/stub của service khác mà không qua owner review. Quyền đọc artifact có thể rộng hơn quyền thay đổi contract source.

## 29. Các lỗi thiết kế cần tránh

**1. Copy contract bằng tay giữa repository.** Dễ lệch revision và mất metadata. Dùng Broker hoặc artifact repository theo công cụ.

**2. Dùng latest cho release test.** Không biết chính xác stub/Pact nào đã được dùng. Pin version bất biến.

**3. Ghi đè stub release version.** Làm kết quả test cũ không thể tái lập. Cấm overwrite và dùng digest.

**4. Cho consumer sửa stub của provider.** Tạo hai nguồn sự thật. Consumer yêu cầu thay đổi qua contract source/consumer Pact và review với provider owner.

**5. Nhầm Pact Broker với Maven repository.** Pact file và stubs JAR có vòng đời/phân phối khác nhau. Chọn đúng kho.

**6. Chỉ test consumer với stub.** Không chứng minh provider implementation thật đáp ứng contract. Chạy provider verification/generated tests.

**7. Chỉ test provider generated contract.** Không chứng minh consumer đã xử lý stub/response đúng. Chạy consumer tests.

**8. Không lưu stub version trong report.** Khi lỗi xảy ra không biết consumer test đã tải artifact nào. Ghi tọa độ, version và digest.

**9. Webhook không idempotent.** Một Pact publish có thể tạo nhiều provider jobs trùng. Lưu event/job ID và deduplicate.

**10. Xóa artifact cũ quá sớm.** Release branch hoặc consumer production cũ không thể tái lập test. Áp dụng retention theo support policy.

**11. Publish stub trước khi generated tests pass.** Consumer tải artifact chưa được provider xác minh. Chỉ promote sau khi cổng provider đạt.

**12. Fallback sang provider thật khi stub tải lỗi.** Test thay đổi mục tiêu và có thể tạo side effect. Báo lỗi dependency, giữ test blocked.

## 30. Checklist trước khi tích hợp repository mới

| Câu hỏi | Điều kiện chấp nhận |
|---|---|
| Ai sở hữu contract source? | Có provider/consumer owner rõ |
| Dùng Pact hay Spring Cloud Contract? | Mô hình nguồn sự thật được xác định |
| Pact được publish ở đâu? | Broker URL, participant/version rõ |
| SCC stubs được publish ở đâu? | Maven repository và tọa độ rõ |
| Version có bất biến không? | Release version không bị overwrite |
| Consumer biết tải version nào? | Pin version hoặc selector có chủ đích |
| Provider tests có chạy trước publish không? | Pipeline có gate |
| Consumer test có chạy với stub đúng không? | Report lưu version/digest |
| Provider verification có gắn version không? | Kết quả gắn đúng provider artifact |
| Branch/feature workflow có rõ không? | Selector hoặc snapshot channel được quy định |
| Webhook có idempotent không? | Có event key và deduplication |
| Credential có tách theo vai trò không? | Read/write permission tối thiểu |
| Artifact cũ được giữ bao lâu? | Retention đáp ứng release/audit |
| Có link truy nguyên không? | Source commit, build URL và report |
| Deployment record được cập nhật khi nào? | Sau khi deploy thành công |

## 31. Ghi nhớ

Giữa các repository độc lập, hợp đồng và stub cần được phân phối như **artifact có chủ sở hữu, phiên bản và nguồn gốc rõ ràng**:

- Với Pact, consumer publish Pact lên Pact Broker; provider tải theo selectors, xác minh implementation và publish kết quả.
- Với Spring Cloud Contract, provider quản lý contract source, sinh provider tests và stubs JAR; consumer tải stub qua artifact repository/Stub Runner.
- Pact Broker lưu hợp đồng và bằng chứng compatibility; Maven repository phân phối stubs JAR. Hai kho có nhiệm vụ khác nhau.
- Consumer test với stub và provider verification là hai loại bằng chứng bổ sung, không thay thế nhau.
- Version bất biến, digest, provenance và report giúp tái lập test giữa các repository.
- Webhook/pipeline trigger cần idempotent; thiếu artifact hoặc thiếu verification evidence phải giữ cổng ở trạng thái chưa đạt.
- Breaking change cần migration theo consumer versions đang được hỗ trợ, không chỉ publish stub mới rồi giả định mọi consumer đã nâng cấp.

Trong Java/Spring, tổ chức provider build để kiểm tra contract trước khi publish stubs JAR, dùng Stub Runner để consumer tải đúng artifact, và lưu version/digest vào test report. Nếu dùng Pact, duy trì luồng consumer publish → provider verify → Broker Matrix → can-i-deploy. Cách tổ chức này cho phép các nhóm phát triển độc lập mà vẫn biết chính xác consumer đã kiểm tra contract nào, provider đã xác minh phiên bản nào và artifact nào được phép đi tiếp qua pipeline.
