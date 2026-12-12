# Dùng cấu hình chung mà giữ riêng danh tính từng consumer và provider

## 1. Mục tiêu và bối cảnh

Một repository Java/Spring có thể chứa nhiều ứng dụng độc lập: checkout-service, warehouse-ui, inventory-service, billing-service và các thư viện dùng chung. Các dự án này thường dùng chung JDK, Maven hoặc Gradle, Pact Broker, quy tắc CI, timeout và cách lưu report. Tuy nhiên, mỗi ứng dụng có thể là một consumer, một provider, hoặc đồng thời đóng cả hai vai trò trong những tích hợp khác nhau.

Nếu sao chép cấu hình contract testing vào từng module, cấu hình dễ lệch nhau: module này dùng Broker URL mới, module khác dùng token cũ; một nơi publish branch metadata, nơi khác bỏ qua; một nơi chạy verifier với timeout khác. Dùng cấu hình chung giúp giảm lặp lại và tạo quy trình thống nhất.

Rủi ro xuất hiện khi cấu hình chung vô tình dùng chung cả **danh tính tích hợp**. Ví dụ mọi module đều publish pact dưới tên consumer-app, hoặc mọi provider verifier đều tự nhận là provider-service. Pact Broker khi đó không thể phân biệt đúng ứng dụng nào tạo hợp đồng, ứng dụng nào cung cấp API và version nào đã được deploy. Kết quả là pact có thể bị nhóm nhầm, verification gắn sai participant, hoặc can-i-deploy đưa ra quyết định dựa trên dữ liệu không đúng ứng dụng.

Nguyên tắc của bài là: **dùng chung cơ chế, giữ riêng danh tính của từng deployable application**. Cấu hình chung có thể quản lý dependency versions, Broker endpoint, authentication mechanism, logging, retry, timeout, report và CI workflow. Từng consumer/provider vẫn phải khai báo participant name, version, branch, pact output, provider state và môi trường lifecycle theo chính ứng dụng đó.

Bài thuộc chương **Tích hợp nhiều dự án** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification, sinh stub, cô lập dữ liệu, quản lý version và kết nối CI/CD. Bài này tập trung vào tổ chức cấu hình dùng chung trong multi-project repository mà không làm mất danh tính consumer/provider.

Sau bài học, bạn có thể:

1. Phân biệt cấu hình dùng chung với danh tính pacticipant.
2. Xác định ranh giới ứng dụng nào cần có consumer/provider identity riêng.
3. Tổ chức Maven multi-module hoặc Gradle multi-project để tái sử dụng cấu hình.
4. Dùng helper và convention plugin mà vẫn khai báo consumer/provider cụ thể ở từng dự án.
5. Publish pact và provider verification với đúng participant name, version và branch.
6. Tránh dùng chung output directory, version metadata hoặc provider state giữa các ứng dụng.
7. Tích hợp Pact Broker và Spring Cloud Contract vào CI/CD cho nhiều dự án độc lập.

## 2. Danh tính consumer và provider là gì?

Trong Pact, một **pacticipant** là một ứng dụng tham gia vào contract. Ứng dụng đó có thể đóng vai consumer trong một pact và provider trong một pact khác. Tên pacticipant phải nhận diện ổn định cùng một ứng dụng qua các lần build và release.

~~~text
checkout-service  ---- consumes ----> inventory-service
warehouse-ui      ---- consumes ----> inventory-service
mobile-backend    ---- consumes ----> inventory-service
inventory-service ---- consumes ----> pricing-service
~~~

| Ứng dụng | Vai trò trong tích hợp | Pacticipant name |
| --- | --- | --- |
| checkout-service | Consumer của inventory | checkout-service |
| warehouse-ui | Consumer của inventory | warehouse-ui |
| mobile-backend | Consumer của inventory | mobile-backend |
| inventory-service | Provider cho ba consumer; consumer của pricing | inventory-service |
| pricing-service | Provider cho inventory | pricing-service |

inventory-service phải giữ cùng tên pacticipant trong cả hai vai trò. Không đặt tên riêng inventory-provider trong pact này và inventory-consumer trong pact khác nếu chúng thực sự là cùng một ứng dụng deployable. Vai trò được xác định bởi vị trí trong từng pact; danh tính là ứng dụng.

### Tên module không luôn là tên pacticipant

~~~text
platform/
  contract-test-support/
  checkout-service/
  warehouse-ui/
  inventory-service/
~~~

contract-test-support là thư viện dùng chung, không phải một ứng dụng giao tiếp với provider. Nó không cần pacticipant name chỉ vì chứa helper classes. Ngược lại, nếu checkout-service và warehouse-ui được deploy độc lập, mỗi ứng dụng cần danh tính riêng dù chúng dùng chung thư viện.

**Ranh giới quan trọng là đơn vị có vòng đời triển khai/version riêng**, không phải số thư mục, Maven module hoặc Gradle subproject.

## 3. Vì sao không dùng một tên consumer/provider chung?

Giả sử cả checkout-service và warehouse-ui đều dùng:

~~~java
@Pact(consumer = "consumer-app", provider = "inventory-service")
~~~

Broker sẽ thấy pact được tạo bởi cùng một consumer name. Khi hai dự án publish pact với version/branch metadata không được quản lý riêng, chúng có thể trộn lẫn thành lịch sử của một ứng dụng tưởng tượng. Điều đó làm mất câu trả lời cho các câu hỏi:

- Consumer nào đang yêu cầu field legacyStockLabel?
- Consumer version nào đã được release/deploy?
- Có thể ngừng hỗ trợ contract cũ của warehouse-ui chưa?
- Verification nào chứng minh checkout-service tương thích?
- can-i-deploy đang kiểm tra version của ứng dụng nào?

Nếu tất cả provider modules cùng khai báo provider = provider-service, Broker có thể gắn kết quả verification vào một participant duy nhất dù API thực tế đến từ các dịch vụ khác nhau. Một provider pass không chứng minh provider khác pass.

| Cấu hình sai | Hậu quả |
| --- | --- |
| Nhiều consumer dùng cùng tên | Pact của các ứng dụng bị trộn dưới một participant. |
| Nhiều provider dùng cùng tên | Verification result có thể gắn nhầm provider identity. |
| Mọi module dùng chung version alias latest | Không truy vết được build nào tạo pact hoặc verification. |
| Mọi module publish cùng thư mục | Artifact có thể bị ghi đè hoặc publish lẫn nhau. |
| Shared helper tự gán tên mặc định | Module mới có thể publish dưới identity của ứng dụng khác. |
| CI chỉ truyền một consumer version cho cả matrix | Version metadata không phản ánh build riêng của từng participant. |

## 4. Quyết định ranh giới participant trong multi-project repository

Trước khi tạo cấu hình chung, lập bản đồ deployable applications:

| Project/module | Deploy độc lập? | Có API/event consumer? | Có API/event provider? | Pacticipant |
| --- | --- | --- | --- | --- |
| contract-test-support | Không, thư viện nội bộ | Không trực tiếp | Không trực tiếp | Không cần |
| checkout-service | Có | Có | Có thể có | checkout-service |
| warehouse-ui backend | Có | Có | Có thể có | warehouse-ui |
| inventory-service | Có | Có | Có | inventory-service |
| shared-domain-model | Không, thư viện | Không trực tiếp | Không trực tiếp | Không cần |

Một project có thể tiêu thụ nhiều provider. Ví dụ checkout-service gọi inventory và pricing; trong cả hai pact, consumer vẫn là checkout-service, còn provider thay đổi theo tích hợp.

Một project cũng có thể vừa consumer vừa provider:

~~~text
checkout-service
  consumer -> inventory-service
  provider -> mobile-checkout-api
~~~

Đây vẫn là một ứng dụng nếu hai vai trò cùng thuộc một deployable và cùng version lifecycle. Tách participant chỉ khi thực sự có hai ứng dụng với vòng đời độc lập.

## 5. Tách cấu hình thành ba lớp

### Lớp 1 — cấu hình nền tảng dùng chung

- Phiên bản JDK, Maven/Gradle và plugin.
- Pact JVM dependencies hoặc plugin versions.
- Pact Broker URL và cơ chế authentication.
- Logging, report format, timeout và retry policy.
- Cách lấy branch/commit từ CI.
- Quy tắc chạy contract tests và lưu artifact.

### Lớp 2 — cấu hình riêng của ứng dụng

- Consumer/provider participant name.
- Version/build identifier của ứng dụng.
- Provider base URL hoặc test target.
- Pact output directory.
- Provider state handlers và fixture namespace.
- Contract source directory hoặc stub artifact coordinates.
- Nhóm test và tags cần chạy.

### Lớp 3 — cấu hình theo lần chạy/môi trường

- Branch hiện tại.
- Commit SHA hoặc build number.
- Environment đích như staging/production.
- Broker token do CI secret store cấp.
- URL động từ Testcontainers hoặc service deployment.
- Feature flag của pipeline.

~~~text
Shared build conventions
       |
       +---- Broker, dependencies, reports, test defaults
       |
       +---- checkout-service
       |       +-- identity: checkout-service
       |       +-- version: commit/build riêng
       |       +-- consumer contracts
       |
       +---- warehouse-ui
       |       +-- identity: warehouse-ui
       |       +-- version: commit/build riêng
       |       +-- consumer contracts
       |
       +---- inventory-service
               +-- identity: inventory-service
               +-- version: commit/build riêng
               +-- provider verification
~~~

**Lớp nền tảng được kế thừa; lớp identity phải được khai báo rõ ở project sở hữu ứng dụng.** Lớp runtime được pipeline cấp cho đúng project đang build.

## 6. Quản lý participant identity và version riêng

Mỗi participant cần tên ổn định, version bất biến có thể truy vết về source/build, branch metadata đúng với branch đã build và output artifact tách biệt với project khác.

~~~text
checkout-service:
  pacticipant = checkout-service
  version     = 4.8.1+commit.a13f9c2
  branch      = main

warehouse-ui:
  pacticipant = warehouse-ui
  version     = 2.6.0+commit.5b9d031
  branch      = release/2.6

inventory-service:
  pacticipant = inventory-service
  version     = 7.3.0+commit.1d80f4a
  branch      = main
~~~

Version string không bắt buộc phải có cùng format giữa các dự án, nhưng phải bất biến trong cùng một participant. Dùng commit SHA hoặc build ID duy nhất là lựa chọn phù hợp cho CI. Không tái sử dụng version string cho code khác vì Broker cần phân biệt bằng chứng verification của từng build.

Nếu một monorepo dùng chung commit SHA cho nhiều ứng dụng, cùng SHA có thể xuất hiện ở nhiều pacticipants khác nhau vì identity đã tách. Tuy vậy, CI vẫn nên publish version cho đúng participant và không giả định build một module có nghĩa mọi module trong repository đã được build/release.

## 7. Maven multi-module: dùng parent POM cho phần chung

~~~text
platform-contracts/
  pom.xml
  contract-test-support/
    pom.xml
  checkout-service/
    pom.xml
  warehouse-ui/
    pom.xml
  inventory-service/
    pom.xml
~~~

Parent POM có thể quản lý plugin versions và cấu hình chung:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <surefire.version>3.5.4</surefire.version>
    <failsafe.version>3.5.4</failsafe.version>
    <pact.version>4.6.17</pact.version>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${surefire.version}</version>
                <configuration>
                    <useModulePath>false</useModulePath>
                    <systemPropertyVariables>
                        <spring.profiles.active>contract-test</spring.profiles.active>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>${failsafe.version}</version>
                <configuration>
                    <systemPropertyVariables>
                        <spring.profiles.active>contract-test</spring.profiles.active>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

Đoạn parent minh họa cách quản lý phiên bản và test defaults. Các module chỉ kích hoạt plugin mà chúng thực sự cần. Cấu hình chung không gán pacticipant name thành một literal dùng cho tất cả child modules.

### Khai báo identity ở từng module

Trong checkout-service/pom.xml:

~~~xml
<properties>
    <pact.participant.name>checkout-service</pact.participant.name>
    <pact.output.dir>${project.build.directory}/pacts</pact.output.dir>
</properties>
~~~

Trong warehouse-ui/pom.xml:

~~~xml
<properties>
    <pact.participant.name>warehouse-ui</pact.participant.name>
    <pact.output.dir>${project.build.directory}/pacts</pact.output.dir>
</properties>
~~~

Mỗi module có target riêng nên pact output không ghi đè nhau. Khi publish, pipeline dùng identity của module hiện tại. Không đặt output vào một thư mục target/pacts ở repository root cho tất cả modules nếu các job có thể chạy song song hoặc ghi cùng tên file.

## 8. Maven: tái sử dụng test support mà không chia sẻ identity

Một module contract-test-support có thể chứa JSON fixtures/builders, hàm tạo request/response body, test utilities cho Clock và test database, helper kiểm tra Broker connectivity và base classes không chứa participant name cố định.

Ví dụ helper tạo JSON body:

~~~java
public final class PactBodyExamples {
    private PactBodyExamples() {}

    public static PactDslJsonBody stockResponse() {
        return new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7);
    }
}
~~~

Mỗi consumer test khai báo identity riêng:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact checkoutStockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 còn hàng")
        .uponReceiving("Checkout tra cứu tồn kho")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(PactBodyExamples.stockResponse())
        .toPact();
}
~~~

Consumer khác có thể dùng chung body helper nhưng vẫn khai báo tên riêng:

~~~java
@Pact(consumer = "warehouse-ui", provider = "inventory-service")
RequestResponsePact warehouseStockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 còn hàng")
        .uponReceiving("Warehouse UI hiển thị tồn kho")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(PactBodyExamples.stockResponse())
        .toPact();
}
~~~

Hai interaction hiện có thể dùng chung body shape, nhưng chúng thuộc hai consumer khác nhau. Khi warehouse-ui cần thêm warehouseName, chỉ pact của warehouse-ui cần thay đổi. Helper chung không nên ép mọi consumer có cùng nhu cầu.

## 9. Gradle multi-project: convention plugin dùng chung

~~~text
platform/
  settings.gradle.kts
  build-logic/
    convention/
  contract-test-support/
  checkout-service/
  warehouse-ui/
  inventory-service/
~~~

Gradle convention plugin phù hợp để chuẩn hóa JUnit Platform, test logging/report, dependency constraints, Broker URL mapping, common test tags và JVM defaults. Nó không nên tự đặt cùng consumer/provider name cho mọi subproject.

Ví dụ convention plugin Kotlin DSL (phần chung):

~~~kotlin
class ContractTestConventionPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        project.tasks.withType<Test>().configureEach {
            useJUnitPlatform()
            systemProperty(
                "spring.profiles.active",
                "contract-test"
            )
            systemProperty(
                "contract.broker.url",
                project.providers.gradleProperty("contractBrokerUrl")
                    .orElse("https://pact-broker.example.test")
                    .get()
            )
        }
    }
}
~~~

Convention plugin trên chỉ cấu hình test environment. Identity của participant được cung cấp riêng ở mỗi subproject hoặc từ pipeline của subproject.

Trong checkout-service/build.gradle.kts:

~~~kotlin
extra["pactParticipantName"] = "checkout-service"
~~~

Trong warehouse-ui/build.gradle.kts:

~~~kotlin
extra["pactParticipantName"] = "warehouse-ui"
~~~

Khi viết task publish, đọc property của project hiện tại và fail nếu thiếu. Không đặt fallback chung như consumer-app, vì fallback đó khiến project mới có thể publish nhầm mà vẫn chạy xanh.

Một cách an toàn hơn là yêu cầu property qua Gradle project property:

~~~kotlin
val pactParticipantName =
    providers.gradleProperty("pactParticipantName")
        .orElse(providers.provider {
            error("Missing pactParticipantName for this project")
        })
~~~

Trong build logic thực tế, cần tránh gọi provider quá sớm nếu task chưa cần giá trị. Có thể kiểm tra khi cấu hình publish task hoặc trong task action theo convention của Gradle. Ý tưởng là **identity thiếu phải làm pipeline dừng rõ ràng**, không được tự dùng tên mặc định.

## 10. Tách consumer test task và provider verification task

Một project có thể có cả consumer tests và provider verification. Không nên gộp hai nhiệm vụ vào một task dùng chung identity.

~~~text
checkout-service
  consumerContractTest
    -> tạo pact checkout-service -> inventory-service
    -> publish dưới checkout-service version

inventory-service
  providerContractTest
    -> verify pact của checkout-service, warehouse-ui, mobile-backend
    -> publish verification dưới inventory-service version
~~~

Consumer task sinh pact từ code consumer và phải gắn consumer version. Provider task chạy implementation provider và phải gắn provider version. Chúng có thể dùng chung Broker URL và token mechanism, nhưng không dùng chung participant name/version.

| Thuộc tính | Consumer publish | Provider verification |
| --- | --- | --- |
| Participant | Consumer hiện tại | Provider hiện tại |
| Version | Consumer build version | Provider build version |
| Branch | Consumer branch | Provider branch |
| Artifact input | Pact vừa sinh | Pact được chọn từ Broker |
| Test target | Consumer client/adapter | Provider application |
| Kết quả | Pact artifact | Verification result |

## 11. Dùng cùng một provider cho nhiều consumer

~~~text
checkout-service  --\
warehouse-ui       ---+--> inventory-service
mobile-backend    --/
~~~

Mỗi consumer publish pact với provider name inventory-service. Provider verifier của inventory-service tải các pact phù hợp theo consumer version selectors và verify trên cùng implementation.

Điều này **không có nghĩa** các consumer cần cùng tên hoặc cùng version. Mỗi consumer có lịch release, branch và support window riêng. Inventory provider có thể deploy version 7.3.0 sau khi verification với các consumer versions cần hỗ trợ đều đạt.

| Consumer | Consumer version | Pact cần bảo vệ |
| --- | --- | --- |
| checkout-service | 4.8.1 | GET stock, POST reservation |
| warehouse-ui | 2.6.0 | GET stock, warehouse label |
| mobile-backend | 5.1.2 | GET stock, availability status |

Khi provider xóa field warehouseName, chỉ pact của warehouse-ui có thể phát hiện nếu đó là consumer duy nhất sử dụng field. Nếu mọi consumer bị gộp dưới một tên, team sẽ khó xác định ai còn phụ thuộc.

## 12. Một ứng dụng có thể vừa consumer vừa provider

~~~text
mobile-api -> checkout-service -> inventory-service
                              \-> pricing-service
~~~

checkout-service tiêu thụ inventory và pricing, đồng thời cung cấp API cho mobile-api. Nó có một identity checkout-service:

- Trong pact với inventory, checkout-service là consumer.
- Trong pact với pricing, checkout-service là consumer.
- Trong pact với mobile-api, checkout-service là provider.

Không tạo checkout-consumer và checkout-provider chỉ để phân biệt vai trò nếu cả hai là cùng deployable application/version lifecycle. Điều quan trọng là tên provider/consumer ở mỗi pact được đặt đúng chiều, còn participant identity giữ ổn định.

## 13. Version và branch không được lấy từ module khác

Monorepo thường có một commit chứa thay đổi ở nhiều modules. Không phải mọi module đều cần phát hành version mới trong cùng build.

~~~text
commit 5b9d031:
  checkout-service changed
  inventory-service unchanged
  warehouse-ui unchanged
~~~

Pipeline có thể build/test checkout-service và publish pact version 5b9d031 cho participant checkout-service. Không nên tự publish version mới cho inventory-service chỉ vì repository commit SHA thay đổi nếu provider code/build artifact không đổi và workflow versioning không yêu cầu.

Nếu tổ chức dùng commit SHA làm version cho mọi module, đó vẫn là định danh hợp lệ miễn mỗi participant chỉ dùng SHA tương ứng với code được build. Nhưng CI cần biết module nào thực sự được build và artifact nào đã được publish.

Branch metadata cũng phải đúng với branch được build. Nếu pipeline chạy matrix, mỗi matrix entry cần mang theo:

~~~text
project_path
pacticipant_name
version
branch
artifact_directory
test_role
~~~

Không dùng một biến CONSUMER_NAME chung cho toàn matrix. Mỗi entry phải chỉ ra identity của ứng dụng cụ thể.

## 14. Publish pact theo đúng consumer identity

Ví dụ publish từ thư mục pact của checkout-service:

~~~bash
pact-broker publish checkout-service/target/pacts \
  --consumer-app-version "$CHECKOUT_VERSION" \
  --branch "$CHECKOUT_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Với warehouse-ui:

~~~bash
pact-broker publish warehouse-ui/target/pacts \
  --consumer-app-version "$WAREHOUSE_VERSION" \
  --branch "$WAREHOUSE_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Token được cung cấp qua cơ chế xác thực an toàn của CLI/CI theo phiên bản đang dùng; không ghi token literal vào script hoặc log. Ví dụ trên minh họa hai lần publish độc lập, không phải một lần publish một thư mục chung.

Trước khi publish, kiểm tra:

- Output directory chứa pact của đúng consumer.
- Tên consumer/provider trong pact đúng ứng dụng.
- Version là build version bất biến của consumer.
- Branch metadata đúng branch.
- Không có pact cũ còn sót trong thư mục output từ build trước.

## 15. Provider verification giữ đúng danh tính provider

Provider verification của inventory-service có thể tải nhiều consumer pacts, nhưng kết quả phải được publish dưới provider version của inventory-service.

~~~text
Provider verifier:
  provider = inventory-service
  provider version = 7.3.0+commit.1d80f4a
  provider branch = main
  consumers selected:
    checkout-service
    warehouse-ui
    mobile-backend
~~~

Provider name trong verifier phải khớp pact provider name đã được consumer publish. Nếu module đổi tên verifier thành inventory-provider trong khi pact khai báo inventory-service, Broker không thể nối đúng quan hệ.

Provider version phải nhận diện implementation thực sự đang verify. Không dùng một giá trị chung như local, latest hoặc provider-build cho tất cả provider projects. Khi provider có nhiều build, kết quả verification cần truy vết được tới build tương ứng.

## 16. Consumer version selectors vẫn áp dụng theo từng consumer

Provider verification có thể chọn:

- mainBranch của từng consumer.
- deployedOrReleased consumer versions được Broker ghi nhận.
- matchingBranch khi hai đội phối hợp branch.
- Branch/tag cụ thể theo release workflow.

Các selector được đánh giá trên pacticipant tương ứng. Vì vậy, giữ tên consumer riêng giúp Broker biết version nào thuộc checkout-service, version nào thuộc warehouse-ui.

~~~text
inventory provider verification:
  checkout-service:
    mainBranch + deployedOrReleased
  warehouse-ui:
    mainBranch + deployedOrReleased
  mobile-backend:
    deployedOrReleased
~~~

Đây là cách diễn đạt policy ở mức khái niệm; cấu hình selector cụ thể phụ thuộc API Pact JVM/plugin phiên bản dự án đang dùng. Không giả định một selector cho một consumer tự động bảo vệ mọi consumer khác.

## 17. Spring Cloud Contract: chia sẻ plugin nhưng giữ riêng contract source

Nếu multi-project repository dùng Spring Cloud Contract (SCC), parent POM hoặc Gradle convention plugin có thể quản lý SCC plugin version, JDK/Java compatibility, test framework và base test dependencies, Stub Runner defaults, naming conventions và report settings.

Mỗi provider project vẫn có contract source và generated artifacts riêng:

~~~text
inventory-service/
  src/test/resources/contracts/
  src/test/java/.../InventoryBase.java

pricing-service/
  src/test/resources/contracts/
  src/test/java/.../PricingBase.java
~~~

Inventory contracts mô tả inventory API; pricing contracts mô tả pricing API. Không đưa cả hai vào một contract directory chung nếu chúng thuộc provider khác nhau và không có quy trình ownership rõ ràng.

### Generated stub artifact phải có coordinates riêng

~~~text
com.example:inventory-service-stubs:7.3.0
com.example:pricing-service-stubs:5.2.1
~~~

Consumer dùng đúng stub artifact của provider cần kiểm thử. Không phát hành cả hai dưới một artifactId chung service-stubs nếu version lifecycle và nội dung độc lập; điều đó dễ làm consumer kéo nhầm stub.

Base class có thể dùng chung cấu hình MockMvc, JSON comparison, test data hoặc setup Spring. Nhưng provider-specific setup, base URL, state, contract directory và stub artifact phải thuộc project tương ứng. Nếu SCC dùng baseClassForTests, từng provider cần mapping đúng base class của nó; không để một base class dùng chung vô tình trỏ tới endpoint/state của service khác.

## 18. Dùng chung fixture library có giới hạn

Thư viện fixture dùng chung có thể chứa giá trị test an toàn, ổn định; builder cho kiểu dữ liệu domain thực sự chung; Clock cố định; JSON helper; Testcontainers setup; và hàm reset database.

Nhưng cần tránh:

- Một provider state handler dùng cho mọi provider.
- Một bộ ID dùng chung gây xung đột giữa database/schema.
- Một DTO dùng chung cho các API có semantics khác nhau.
- Một pacticipant name được hard-code trong helper.
- Một URL provider mặc định được áp dụng cho mọi service.

Ví dụ helper nhận state namespace rõ ràng:

~~~java
public final class StockFixtures {
    private final StockRepository repository;

    public StockFixtures(StockRepository repository) {
        this.repository = repository;
    }

    public void replaceStock(
            String sku,
            String warehouseId,
            int quantity) {
        repository.deleteBySkuAndWarehouseId(sku, warehouseId);
        repository.save(new StockEntity(
            sku, warehouseId, quantity
        ));
    }
}
~~~

Inventory provider có thể dùng helper này. Pricing provider không nên dùng StockFixtures chỉ vì hai service cùng cần một fixture library; chỉ chia sẻ abstraction thực sự có chung semantics.

## 19. Tách provider state và dữ liệu giữa các dự án

~~~text
checkout pact verification ----\
warehouse pact verification -----+--> inventory-service test environment
mobile pact verification -------/
~~~

Nếu mỗi verifier reset cùng database hoặc dùng cùng ID, chúng có thể phá state của nhau. Có thể chọn:

1. Mỗi verifier có database/schema riêng.
2. Namespace fixture theo test run và consumer interaction.
3. Dùng container riêng cho từng job.
4. Chạy tuần tự nếu test environment không hỗ trợ isolation.

Dữ liệu dùng chung không có nghĩa trạng thái dùng chung. Provider state phải tái tạo được và chỉ tác động vào phạm vi mà verifier sở hữu.

## 20. CI matrix cho nhiều consumer/provider projects

~~~yaml
strategy:
  matrix:
    include:
      - project: checkout-service
        pacticipant: checkout-service
        role: consumer
      - project: warehouse-ui
        pacticipant: warehouse-ui
        role: consumer
      - project: inventory-service
        pacticipant: inventory-service
        role: provider
~~~

Đây là dữ liệu minh họa cho CI matrix; cú pháp job cụ thể tùy nền tảng CI. Mỗi entry chọn task và artifact directory phù hợp với role. Shared pipeline có thể cài JDK, restore cache, inject Broker URL/token và upload reports. Nhưng publish/verify step phải dùng identity/version của entry hiện tại.

### Pipeline consumer

~~~text
checkout-service job
  -> run consumer contract tests
  -> generate target/pacts
  -> publish as checkout-service + checkout version

warehouse-ui job
  -> run consumer contract tests
  -> generate target/pacts
  -> publish as warehouse-ui + warehouse version
~~~

### Pipeline provider

~~~text
inventory-service job
  -> run provider verification
  -> select pacts for required consumers
  -> publish verification as inventory-service + inventory version
  -> can-i-deploy inventory version to target environment
~~~

Một pipeline chung điều phối các job nhưng không thay identity. Nếu pipeline chạy matrix, không dùng chung một output directory writable cho tất cả entries.

## 21. can-i-deploy phải nhắm đúng participant và environment

Trước khi deploy checkout-service:

~~~bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Trước khi deploy inventory-service:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Không dùng một biến APP_NAME có giá trị cố định trong reusable workflow rồi gọi can-i-deploy cho mọi module. Mỗi job phải truyền participant và version của chính ứng dụng được deploy.

can-i-deploy kiểm tra bằng chứng tương thích đã được publish trên Broker cho version/environment đích. Nó không thay thế việc chạy consumer tests hoặc provider verification, và không tự phát hiện module nào đã thay đổi trong monorepo.

## 22. Những lỗi cấu hình dùng chung thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Pact của hai consumer xuất hiện dưới một tên | Hard-code consumer name trong shared test helper | Khai báo consumer identity tại từng project/test class. |
| Provider verification không tìm thấy pact | Provider name khác tên trong consumer pact | Đồng bộ tên provider theo deployable application. |
| Một provider pass nhưng service khác cũng được đánh dấu pass | Nhiều provider dùng chung identity | Tách provider participant names và versions. |
| Pact output bị thiếu hoặc lẫn file | Dùng chung output directory | Dùng build directory riêng theo project và clean trước khi publish. |
| CI publish sai version | Một biến version chung cho cả matrix | Tạo version theo participant/build entry. |
| Consumer cũ bị bỏ qua | Selector policy hoặc lifecycle data không đầy đủ | Kiểm tra deployed/released versions cho từng consumer. |
| SCC kéo nhầm stub | Nhiều provider dùng chung artifact coordinates | Dùng artifactId/version riêng cho từng provider. |
| Provider state flake | Shared database/fixture collision | Tách schema/container hoặc namespace state. |
| Module mới publish dưới tên mặc định | Convention plugin fallback identity | Fail-fast nếu project không khai báo participant name. |
| Shared base class trỏ sai service | Provider-specific URL/state bị đặt ở lớp dùng chung | Đưa cấu hình endpoint và state về project sở hữu provider. |
| Branch metadata sai | Pipeline dùng branch của repository root hoặc job khác | Truyền branch của build hiện tại. |
| Một module không chạy contract test nhưng vẫn publish | CI matrix dùng task chung không phân biệt role | Tách consumer publish và provider verify tasks. |

## 23. Checklist thiết kế cấu hình multi-project

- [ ] Đã xác định deployable application boundaries.
- [ ] Mỗi ứng dụng độc lập có pacticipant name ổn định.
- [ ] Thư viện nội bộ không bị gán participant identity chỉ vì là module.
- [ ] Một ứng dụng vừa consumer vừa provider vẫn giữ một identity thống nhất.
- [ ] Consumer name và provider name trong pact khớp ứng dụng thực tế.
- [ ] Dependency versions, JDK và test defaults được quản lý chung.
- [ ] Broker URL/auth mechanism dùng chung theo môi trường.
- [ ] Broker token được lấy từ CI secret store.
- [ ] Participant name không có fallback chung gây publish nhầm.
- [ ] Version và branch metadata thuộc đúng project/build.
- [ ] Pact output directory tách biệt giữa các module.
- [ ] Consumer test task và provider verification task có trách nhiệm riêng.
- [ ] Provider verifier chọn pact của từng consumer cần hỗ trợ.
- [ ] Provider state và test database được cô lập giữa jobs.
- [ ] Shared fixtures không chứa participant name hoặc endpoint mặc định sai.
- [ ] SCC contract directories và base test classes thuộc đúng provider.
- [ ] Stub artifact coordinates phân biệt từng provider.
- [ ] CI matrix truyền project, role, identity và version cho từng entry.
- [ ] can-i-deploy dùng participant/version/environment đúng ứng dụng.
- [ ] Không publish hoặc deploy chỉ vì module khác trong monorepo đã build.
- [ ] Logs không chứa Broker token hoặc credentials.

## 24. Bài tập tình huống

Một monorepo có ba ứng dụng deploy độc lập:

| Project | Vai trò |
| --- | --- |
| checkout-service | Consumer của inventory-service |
| warehouse-ui | Consumer của inventory-service |
| inventory-service | Provider của cả hai |

Nhóm tạo convention plugin để mọi project dùng Pact JVM cùng version, Broker URL và test logging. Tuy nhiên, plugin cũng đặt:

~~~text
PACTICIPANT_NAME=consumer-app
PACT_OUTPUT_DIR=build/pacts
PACT_VERSION=latest
~~~

Sau một pipeline, Broker chỉ hiển thị một consumer participant consumer-app; pact của checkout và warehouse không còn phân biệt rõ. Provider verification cũng báo thiếu pact của warehouse-ui.

### Nhiệm vụ A — phân loại cấu hình

- Pact JVM version, Broker URL và test logging: có thể dùng chung.
- Participant name: phải riêng checkout-service và warehouse-ui.
- Pact output directory: phải nằm trong build directory riêng của từng project.
- Pact version: phải là version bất biến của từng participant/build, không dùng latest.

### Nhiệm vụ B — sửa identity

~~~text
checkout-service:
  consumer = checkout-service
  provider = inventory-service

warehouse-ui:
  consumer = warehouse-ui
  provider = inventory-service

inventory-service:
  provider verification identity = inventory-service
~~~

### Nhiệm vụ C — sửa CI

Tạo hai consumer jobs để publish pact với version/branch riêng. Provider job của inventory-service tải pact từ cả hai consumer theo selector policy, verify implementation và publish kết quả dưới inventory-service version.

### Nhiệm vụ D — deployment gate

Khi deploy inventory-service, chạy can-i-deploy với participant inventory-service, version build đang deploy và environment production. Không chạy gate dưới tên consumer hoặc tên module dùng chung.

### Câu hỏi tự kiểm tra

1. Một shared test support library có cần pacticipant name không?
2. Hai consumer độc lập có thể dùng chung provider name không?
3. Một ứng dụng vừa consumer vừa provider có cần hai identity riêng không?
4. Vì sao shared convention plugin không nên tự đặt participant name?
5. Nếu hai modules publish vào cùng output directory, rủi ro nào xuất hiện?

**Đáp án:** (1) Không, nếu nó chỉ là thư viện hỗ trợ không giao tiếp độc lập. (2) Có, nếu cùng gọi một provider deployable. (3) Không, nếu vẫn là cùng một deployable application; vai trò thay đổi theo pact. (4) Vì identity phụ thuộc ứng dụng cụ thể, không phải convention chung. (5) Pact có thể bị ghi đè hoặc trộn trước khi publish.

## 25. Tổng kết

**Cấu hình chung giúp nhiều dự án chạy contract tests theo cùng một chuẩn; danh tính riêng giúp Pact Broker hiểu đúng ứng dụng nào tiêu thụ và cung cấp API.** Ranh giới identity đi theo deployable application và vòng đời version, không đi theo số lượng thư mục hay module build.

~~~text
Shared conventions
  - JDK / build plugins / Pact dependencies
  - Broker URL / authentication mechanism
  - test logging / reports / timeouts
  - common CI workflow

Each deployable project
  - explicit pacticipant name
  - own version and branch
  - own pact output / contract source
  - own provider states and fixtures
  - own deploy/release lifecycle
~~~

Ba nguyên tắc cần nhớ:

1. **Chia sẻ cơ chế, không chia sẻ participant identity.** Mỗi ứng dụng deploy độc lập cần tên và version có thể truy vết.
2. **Tái sử dụng helper nhưng để consumer/provider khai báo nhu cầu riêng.** Một thư viện chung không nên áp đặt cùng interaction, endpoint hoặc state cho mọi service.
3. **Giữ CI/CD theo đúng project đang build/deploy.** Publish pact, provider verification và can-i-deploy phải dùng đúng participant, version, branch và environment.

Khi tổ chức multi-project theo cách này, nhóm có thể duy trì cấu hình Java/Spring thống nhất, giảm sao chép trong Maven/Gradle và vẫn biết chính xác consumer nào yêu cầu contract, provider nào đã xác minh, version nào đang được hỗ trợ và ứng dụng nào đủ điều kiện triển khai.
