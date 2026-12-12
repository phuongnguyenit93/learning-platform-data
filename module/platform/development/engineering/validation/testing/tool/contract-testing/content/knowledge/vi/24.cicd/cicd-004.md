# Tách kiểm thử contract trong vòng đời Maven theo nhu cầu

## Mục tiêu bài học

Trong dự án Java/Spring dùng **Pact, Pact Broker và Spring Cloud Contract**, các kiểm thử hợp đồng có mục đích và chi phí khác nhau. Consumer contract test thường chạy nhanh, cần phản hồi ngay khi client thay đổi. Provider verification có thể phải khởi động Spring Boot, database test, provider states và dependency giả lập; nó phù hợp với bước integration test có kiểm soát. Publish Pact, kiểm tra khả năng deploy và ghi nhận deployment thuộc các bước CI/CD riêng.

Nếu đặt mọi kiểm thử vào một nhóm mặc định, developer có thể phải chạy cả bộ provider verification nặng mỗi lần sửa UI. Ngược lại, pipeline release có thể bỏ qua provider verification vì chỉ chạy `mvn test`.

Bài học này hướng dẫn cách **tách contract tests theo nhu cầu trong Maven lifecycle**. Sau bài học, bạn có thể:

- Phân biệt consumer contract test, provider verification, generated contract test và các bước publish/deploy.
- Hiểu vai trò của Maven phases `test`, `integration-test`, `verify` và `deploy`.
- Dùng Maven Surefire cho test nhanh và Maven Failsafe cho integration/provider verification.
- Tổ chức Maven profiles để chạy consumer contract hoặc provider contract theo nhu cầu.
- Chọn test bằng tên class, property, profile hoặc CI job mà không bỏ qua kiểm tra bắt buộc.
- Kết nối Pact JVM và Spring Cloud Contract với Maven lifecycle.
- Thiết kế lệnh chạy local và pipeline CI cho pull request, provider build và release.
- Tránh lỗi như chạy Failsafe ở phase không đủ, publish Pact trước khi test pass hoặc nhầm Maven deploy với triển khai ứng dụng.

## 1. Vì sao cần tách contract tests?

Giả sử hệ thống có hai ứng dụng:

- **Checkout** là consumer, gọi API giá của **Pricing**.
- **Pricing** là provider Spring Boot, trả thông tin giá và tình trạng sản phẩm.
- **Pact Broker** lưu Pact do Checkout publish và kết quả Pricing xác minh.
- **Maven** quản lý build, test, đóng gói và các bước kiểm tra của từng dự án.

| Loại kiểm thử | Chạy ở đâu | Công việc chính | Chi phí thường gặp |
| --- | --- | --- | --- |
| Consumer contract test | Dự án Checkout | Chạy client với mock Pact server, tạo Pact file | Thấp đến trung bình |
| Provider verification | Dự án Pricing | Khởi động provider, chuẩn bị state, gọi endpoint thật và so khớp Pact | Trung bình đến cao |
| Generated contract test | Theo cấu hình Spring Cloud Contract | Chạy test được sinh từ contract | Tùy số contract và hạ tầng |
| Contract publication | CI step sau consumer tests | Publish Pact đã tạo lên Broker | Network/API call |
| Compatibility gate | CI trước deploy | Kiểm tra matrix bằng `can-i-deploy` | Network/API call |
| Deployment record | CI sau deploy thành công | Ghi version đã thực sự được triển khai | Network/API call |

Nếu Checkout chỉ sửa cách hiển thị giá, chạy provider verification đầy đủ trên Pricing có thể không cần thiết. Nhưng khi Pricing đổi response, provider verification với các consumer Pact liên quan là bằng chứng tích hợp quan trọng.

Tách kiểm thử giúp developer nhận phản hồi nhanh, CI vẫn chạy đủ kiểm tra bắt buộc, test hạ tầng nặng không lặp không cần thiết và kết quả được publish với version chính xác.

**Tách test không có nghĩa làm yếu quality gate.** Mỗi loại test phải có nơi chạy bắt buộc; pipeline release không được vô tình bỏ qua provider verification hoặc compatibility gate.

## 2. Maven lifecycle: phase nào chạy việc gì?

Khi gọi một Maven phase, Maven chạy các phase đứng trước nó trong cùng lifecycle theo thứ tự. Một phần các phase liên quan đến kiểm thử:

~~~text
validate
  -> compile
  -> test-compile
  -> test
  -> package
  -> pre-integration-test
  -> integration-test
  -> post-integration-test
  -> verify
  -> install
  -> deploy
~~~

- `test` là phase phổ biến để chạy unit test và consumer contract test qua Maven Surefire.
- `integration-test` thường chạy integration test qua Maven Failsafe.
- `verify` kiểm tra kết quả integration test và các điều kiện xác minh bổ sung.
- `install` cài artifact vào local Maven repository.
- `deploy` của Maven publish artifact lên remote Maven repository.

### 2.1. `mvn test` không chạy provider integration tests

~~~bash
mvn test
~~~

Lệnh này chạy lifecycle tới phase `test`. Nó không đi tiếp tới `integration-test` hoặc `verify`. Vì vậy, nếu provider verification được cấu hình bằng Failsafe ở integration-test/verify, `mvn test` không chạy provider verification. Đây là hành vi có chủ đích để giữ vòng lặp test nhanh.

### 2.2. Vì sao dùng Failsafe?

Maven Surefire thường chạy unit test ở phase `test`. Maven Failsafe có hai goal chính:

- `failsafe:integration-test` chạy test ở phase `integration-test`.
- `failsafe:verify` kiểm tra kết quả và làm build thất bại nếu integration test thất bại.

Failsafe thường ghi nhận lỗi trong integration-test và báo kết quả cuối ở verify, giúp các bước chuẩn bị/thu dọn sau integration test vẫn có cơ hội chạy.

Thông lệ là gọi:

~~~bash
mvn verify
~~~

**Không chỉ gọi `mvn integration-test` rồi cho rằng Failsafe đã hoàn tất.** Lệnh này có thể chạy test nhưng chưa chạy goal `failsafe:verify` để kiểm tra kết quả cuối.

### 2.3. Maven `deploy` không phải application deployment

Phân biệt:

- `mvn deploy`: đẩy artifact Maven (JAR, POM, v.v.) lên repository.
- Application deployment: đưa container/image hoặc package vào staging/production.

Maven phase `deploy` chạy sau `verify` và có thể publish artifact. Nó **không chứng minh** ứng dụng đã chạy trong production và không thay thế `record-deployment` của Pact Broker.

## 3. Đặt tên test để Maven chọn đúng nhóm

Ví dụ cấu trúc:

~~~text
src/test/java/
  com/example/checkout/
    PriceClientTest.java
    CheckoutConsumerPactTest.java

src/test/java/
  com/example/pricing/
    PricingServiceTest.java
    PricingProviderPactIT.java
    PricingRepositoryIT.java
~~~

Một quy ước phổ biến:

- Test nhanh có hậu tố `Test`, `Tests` hoặc tên Surefire mặc định nhận diện.
- Integration test có hậu tố `IT` hoặc `ITCase` theo include patterns của Failsafe.
- Consumer Pact test có thể đặt tên `CheckoutConsumerPactTest` và chạy với Surefire.
- Provider Pact test có thể đặt tên `PricingProviderPactIT` và chạy với Failsafe.

Tên class không tự quyết định ý nghĩa test; plugin include/exclude patterns mới quyết định Maven chọn class nào.

### 3.1. Tránh một provider test chạy hai lần

Nếu provider test mang tên `PricingProviderPactTest`, Surefire có thể nhận diện theo pattern mặc định, đồng thời Failsafe cũng có thể include nó. Để tránh:

- Dùng hậu tố `IT` cho provider integration tests.
- Đặt include patterns rõ ràng cho Failsafe.
- Kiểm tra Surefire không include các class `IT`.
- Tránh include quá rộng như `**/*Pact*.java` ở cả hai plugin.

Phân loại test theo **vai trò và chi phí**, không chỉ theo từ khóa Pact trong tên.

## 4. Cấu hình Surefire cho consumer contract test

Consumer contract test thường chạy cùng test suite nhanh của consumer. Ví dụ cấu hình Surefire:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <includes>
      <include>**/*ConsumerPactTest.java</include>
    </includes>
  </configuration>
</plugin>
~~~

Đây là ví dụ cấu hình; pin và cập nhật plugin version theo policy của dự án. Nếu project có nhiều unit tests, không đặt include hẹp như trên mà vô tình loại các test khác. Có thể dùng naming convention, tags hoặc execution riêng để giữ cả unit tests và consumer Pact tests.

Chạy:

~~~bash
mvn -Pconsumer-contract test
~~~

Kết quả mong đợi:

- Consumer client được gọi qua mock Pact server.
- Request/response được so khớp với interaction.
- Pact file được tạo tại thư mục output cấu hình của Pact JVM.
- Build thất bại nếu consumer behavior không còn khớp expectation.

**Consumer Pact test phải gọi client thật của consumer**, không nên chỉ tạo Pact JSON thủ công rồi coi đó là bằng chứng client hoạt động.

### 4.1. Chạy nhanh một class

~~~bash
mvn -Pconsumer-contract -Dtest=CheckoutConsumerPactTest test
~~~

`-Dtest` là cơ chế chọn test của Surefire. Lệnh này phù hợp cho developer loop; CI bảo vệ branch vẫn cần chạy tập consumer tests được quy định.

## 5. Cấu hình Failsafe cho provider verification

Provider verification thường cần Spring Boot application context, database test, provider states và Pact Broker access.

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <includes>
      <include>**/*ProviderPactIT.java</include>
    </includes>
    <systemPropertyVariables>
      <pact.provider.version>\${project.version}</pact.provider.version>
      <pact.provider.branch>\${env.GIT_BRANCH}</pact.provider.branch>
      <pactbroker.url>\${env.PACT_BROKER_URL}</pactbroker.url>
    </systemPropertyVariables>
  </configuration>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Đây là cấu hình minh họa. Trong CI, provider version nên là commit SHA hoặc build ID bất biến; branch là metadata bổ sung. Broker URL và token cần được cấp qua secret/configuration của CI; không commit token vào POM.

Chạy:

~~~bash
mvn -Pprovider-contract verify
~~~

Failsafe thực hiện provider integration tests và kiểm tra kết quả ở phase verify.

### 5.1. Provider version phải bất biến

Pact Broker cần biết chính xác provider build nào đã được xác minh. Dùng branch name như `main` làm provider version sẽ không phân biệt được hai build khác nhau trên cùng branch.

Nên dùng commit SHA, build ID hoặc artifact version bất biến. Branch là metadata bổ sung để selectors lựa chọn version phù hợp.

~~~text
provider name: pricing
provider version: 8c2e9f1...
provider branch: main
image digest: sha256:...
~~~

Provider verification result phải gắn với đúng provider version thực sự được test. Không dùng version của artifact khác với code đang chạy trong test.

### 5.2. Provider test phải kiểm tra implementation thật

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactIT {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has an available VND price")
    void seedPrice() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND", true)
        );
    }

    @AfterEach
    void cleanup() {
        repository.deleteBySku("sku-42");
    }
}
~~~

Đây là khung minh họa, cần bổ sung imports, Pact JVM JUnit 5 dependency, datasource test, provider state setup và cấu hình Broker theo phiên bản dự án.

Test gọi HTTP vào ứng dụng Pricing thực đang chạy trên random port. Có thể stub downstream dependency ngoài contract boundary, nhưng không mock controller/service chính đến mức test chỉ xác minh response dựng sẵn.

## 6. Dùng Maven profiles để chạy theo nhu cầu

Một dự án có thể định nghĩa hai profile riêng:

- `consumer-contract`: chạy consumer Pact tests nhanh ở Surefire.
- `provider-contract`: chạy provider verification ở Failsafe.

~~~xml
<profiles>
  <profile>
    <id>consumer-contract</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <configuration>
            <includes>
              <include>**/*ConsumerPactTest.java</include>
            </includes>
          </configuration>
        </plugin>
      </plugins>
    </build>
  </profile>

  <profile>
    <id>provider-contract</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-failsafe-plugin</artifactId>
          <configuration>
            <includes>
              <include>**/*ProviderPactIT.java</include>
            </includes>
          </configuration>
          <executions>
            <execution>
              <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
              </goals>
            </execution>
          </executions>
        </plugin>
      </plugins>
    </build>
  </profile>
</profiles>
~~~

Plugin versions nên được quản lý tập trung ở `pluginManagement` hoặc khai báo rõ theo quy ước dự án. Profile chỉ nên chứa khác biệt cần thiết; tránh sao chép toàn bộ cấu hình plugin vào nhiều nơi.

### 6.1. Chạy từng nhóm

~~~bash
mvn -Pconsumer-contract test
mvn -Pprovider-contract verify
mvn -Pconsumer-contract,provider-contract verify
~~~

Khi chạy cả hai profile, bảo đảm Surefire và Failsafe chọn các class không chồng lấn. Lệnh cuối đi tới verify nên chạy cả test phase lẫn integration-test/verify theo cấu hình.

### 6.2. Profile không phải công tắc bỏ quality gate

Profile cho phép chọn **nhóm công việc**, không phải cách để release bỏ qua test.

- Developer có thể chạy consumer contract nhanh khi sửa client.
- Pull request của provider phải chạy provider verification với tập Pact theo policy.
- Release candidate phải chạy các kiểm tra bắt buộc và compatibility gate.
- Job deploy không được bỏ qua provider verification chỉ vì profile mặc định không được kích hoạt.

Ghi rõ trong pipeline job nào bắt buộc bật profile nào. Build xanh vì profile provider-contract không chạy không phải bằng chứng provider tương thích.

## 7. Chọn test theo nhu cầu mà vẫn giữ kiểm soát

| Cơ chế | Mục đích | Ví dụ |
| --- | --- | --- |
| Maven profile | Chọn một nhóm plugin/config | `-Pprovider-contract` |
| Surefire `-Dtest` | Chọn class/method nhanh | `-Dtest=CheckoutConsumerPactTest` |
| Failsafe `-Dit.test` | Chọn integration test | `-Dit.test=PricingProviderPactIT` |
| JUnit tags/categories | Phân loại test theo annotation | `@Tag("contract")` |
| Plugin includes/excludes | Chọn class theo pattern | `**/*ProviderPactIT.java` |
| Maven property | Bật/tắt một nhóm có chủ đích | `-DskipITs=true` trong local workflow |

Không nên tạo quá nhiều cách chọn chồng chéo. Một quy ước đơn giản thường dễ vận hành hơn: profile xác định nhóm test, naming convention xác định class, CI job xác định thời điểm chạy.

### 7.1. Skip flags cần được kiểm soát

- `-DskipTests` thường bỏ chạy test nhưng vẫn có thể biên dịch test source tùy plugin/config.
- `-Dmaven.test.skip=true` bỏ cả biên dịch và chạy test trong nhiều plugin.
- `-DskipITs` là property thường được Failsafe dùng để bỏ integration tests.
- `-Dtest` chọn test của Surefire.
- `-Dit.test` chọn integration test của Failsafe.

Không truyền skip flag vào release job trừ khi có ngoại lệ được phê duyệt và kiểm soát. Local command dùng để debug không được sao chép nguyên xi vào pipeline release.

### 7.2. Không bật provider profile mặc định ngoài ý muốn

Nếu profile provider-contract được activateByDefault, một lệnh `mvn test` có thể kéo theo cấu hình khó hiểu hoặc làm local build cần Broker/database dù phase chưa chạy tới Failsafe. Thông thường nên kích hoạt profile rõ ràng qua CI/local command.

Nếu profile phụ thuộc environment variable, cần xử lý khi biến không tồn tại. Tránh để local machine vô tình trỏ tới Broker production hoặc dùng credential production.

## 8. Kết nối Pact publication với Maven

Consumer Pact test thường tạo file Pact trong build output. Việc **publish lên Pact Broker** nên chạy sau khi consumer test thành công.

~~~text
Checkout CI:
  mvn -Pconsumer-contract test
       |
       +-- fail -> stop, do not publish
       |
       +-- pass -> Pact file generated
                    |
                    v
               Publish Pact to Broker
                    |
                    v
               record consumer version/branch metadata
~~~

Pact Broker CLI có thể được gọi trong một CI step riêng:

~~~bash
pact-broker publish target/pacts --consumer-app-version "$GIT_COMMIT" --branch "$GIT_BRANCH"
~~~

Đây là lệnh minh họa; cần cấu hình Broker URL, credential và đường dẫn output đúng với dự án. Cú pháp CLI và tùy chọn branch có thể phụ thuộc phiên bản. Consumer version nên bất biến, ví dụ commit SHA; branch metadata được truyền riêng để selectors sử dụng.

**Không publish Pact trước khi consumer tests pass.** Nếu Pact được publish từ build test fail, Broker có thể nhận contract artifact không đại diện cho build đã được chấp nhận.

### 8.1. Publish không thay thế verification

Sau khi Checkout publish Pact, Pricing cần được kiểm tra theo webhook hoặc provider CI. Publish chỉ nói rằng consumer đã công bố kỳ vọng, không nói Pricing đáp ứng kỳ vọng đó.

Provider verification PASS cũng cần được publish result về Broker với đúng provider version. Nếu test chạy thành công nhưng không có verification result, compatibility matrix có thể thiếu bằng chứng.

## 9. Kết nối Spring Cloud Contract với Maven lifecycle

Spring Cloud Contract có Maven plugin để làm việc với contract DSL, sinh test hoặc stub theo cấu hình dự án. Workflow cụ thể phụ thuộc phiên bản plugin và loại contract, nhưng thường gồm:

1. Đọc contract nguồn.
2. Sinh test source hoặc artifact cần thiết.
3. Biên dịch test source được sinh.
4. Chạy generated contract tests.
5. Đóng gói/publish stub artifact nếu quy trình yêu cầu.

~~~xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <version>@@SCC_VERSION@@</version>
  <extensions>true</extensions>
  <configuration>
    <testFramework>JUNIT5</testFramework>
    <baseClassForTests>
      com.example.contract.BaseContractTest
    </baseClassForTests>
  </configuration>
</plugin>
~~~

`@@SCC_VERSION@@` là placeholder; dùng version tương thích với Spring Cloud release train và dependency management của ứng dụng. Không nâng riêng plugin lên version bất kỳ mà không kiểm tra compatibility matrix.

Một số project bind goal generate tests vào phase generate-test-sources và để Surefire chạy generated tests ở phase test. Project khác có thể tách generated integration tests sang Failsafe. **Điểm quyết định là loại test và hạ tầng mà nó cần**, không phải chỉ vì test được sinh tự động.

### 9.1. Contract source và generated tests phải được quản lý rõ

- Contract là nguồn mô tả tương tác được review.
- Generated tests là kết quả build, thường không cần commit nếu project policy không yêu cầu.
- Base test class cung cấp setup server, database hoặc fixture.
- Generated stubs có thể được publish như artifact để consumer dùng.
- Provider verification hoặc generated tests cần chạy trên implementation phù hợp với mục đích.

Không chỉnh sửa generated source bằng tay để sửa failure; thay đổi contract hoặc base class rồi regenerate.

## 10. Thiết kế CI jobs theo vai trò consumer/provider

### 10.1. Consumer pull request

~~~text
1. Compile Checkout.
2. Run unit tests.
3. Run CheckoutConsumerPactTest via Surefire.
4. Verify Pact files were generated.
5. Publish Pact from trusted CI context after tests pass.
6. Trigger/notify provider verification through Broker workflow.
~~~

Mục tiêu là xác minh consumer client tạo đúng request và xử lý response như contract. Consumer PR không nhất thiết tự khởi động Pricing production-like nếu Pact mock server đã đủ cho test consumer.

### 10.2. Provider pull request

~~~text
1. Compile Pricing.
2. Run unit tests via Surefire.
3. Start test infrastructure if required.
4. Run PricingProviderPactIT via Failsafe.
5. Verify selected Pact versions from Broker.
6. Publish provider verification results with immutable provider version.
7. Fail PR when required consumer compatibility is broken.
~~~

Tập Pact được chọn phải phản ánh policy, chẳng hạn consumer versions đang deployed/released và branch chính. Không chỉ chọn Pact của consumer main mới nhất nếu consumer cũ vẫn còn được hỗ trợ.

### 10.3. Release candidate

~~~text
1. Build immutable provider artifact.
2. Run unit + integration + provider contract tests.
3. Publish verification results.
4. Run can-i-deploy for target environment.
5. If allowed, deploy exact artifact.
6. Wait for rollout/readiness/smoke criteria.
7. Record deployment in Pact Broker after success.
8. Monitor and reconcile Broker metadata if needed.
~~~

Release pipeline phải kiểm tra đúng artifact sắp triển khai. Không xác minh commit A rồi deploy image từ commit B.

### 10.4. Ma trận trigger

| Sự kiện | Consumer tests | Provider verification | Publish Pact | can-i-deploy |
| --- | --- | --- | --- | --- |
| Consumer PR | Bắt buộc | Có thể trigger provider qua Broker | Sau test pass trong CI tin cậy | Thường ở bước release consumer |
| Provider PR | Theo thay đổi client nếu có | Bắt buộc theo policy | Không publish Pact consumer trừ khi có consumer artifact | Có thể dùng gate trước môi trường |
| Consumer publish Pact mới | Consumer tests đã chạy | Trigger provider cần xác minh | Đã publish | Không thay thế provider verify |
| Provider release | Theo policy | Bắt buộc | Không nhất thiết | Bắt buộc trước deploy theo policy |
| Deploy thành công | Không | Không chạy lại chỉ để ghi nhận | Không | Đã kiểm tra trước deploy |

## 11. Tối ưu thời gian mà không làm mất bằng chứng

- Chạy Surefire tests song song khi test độc lập và fixture an toàn.
- Dùng Failsafe cho test cần server/database setup.
- Tái sử dụng Testcontainers hoặc infrastructure lifecycle khi phù hợp nhưng vẫn reset dữ liệu giữa interactions.
- Chọn một Pact test cụ thể khi debug local, rồi chạy đầy đủ selector set trên CI.
- Cache Maven dependencies và build artifacts; không cache trạng thái test hoặc dữ liệu database không kiểm soát.
- Chia CI jobs consumer/provider theo dependency để có thể chạy song song.
- Tránh chạy provider verification trùng ở nhiều job khi cùng kiểm tra một provider version và Pact set, trừ khi có mục đích riêng.

### 11.1. Parallel execution cần dữ liệu cô lập

Nếu Failsafe chạy nhiều provider tests song song, hai test có thể cùng seed `sku-42` và xóa dữ liệu của nhau. Trước khi bật parallel:

- Dùng database/schema riêng hoặc namespace fixture.
- Không chia sẻ ID cố định nếu test dùng chung store.
- Đảm bảo provider state idempotent.
- Reset cache và downstream stubs.
- Không phụ thuộc thứ tự interactions.

Thời gian nhanh hơn không có ý nghĩa nếu kết quả test không deterministic.

### 11.2. Không giảm selectors chỉ để CI nhanh

Nếu provider verification mất thời gian vì nhiều Pact versions, có thể tối ưu bằng caching, shard hoặc chọn tập Pact theo policy rõ. Không loại consumer version đang deployed/released chỉ để giảm số test.

Các selector như main branch, deployed/released versions, WIP/pending cần được cấu hình có chủ đích trong Pact Broker/Pact JVM. Pipeline xanh với selector thiếu là bằng chứng không đầy đủ.

## 12. Chẩn đoán khi Maven không chạy đúng nhóm test

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `mvn test` xanh nhưng provider contract lỗi | Provider tests nằm ở Failsafe | Chạy profile provider với `mvn verify` |
| `mvn integration-test` không làm build fail như mong đợi | Chưa chạy Failsafe verify goal | Chạy tới phase `verify` |
| Provider test chạy hai lần | Surefire và Failsafe include chồng lấn | Kiểm tra naming và include/exclude |
| Consumer Pact không tạo file | Test không được chọn hoặc mock server/client chưa thực thi interaction | Kiểm tra Surefire reports và Pact output directory |
| Pact file được publish dù test fail | Publish step không phụ thuộc test result | Đặt publish sau test, dùng fail-fast |
| Provider verification không lấy Pact mới | Broker URL, selectors, branch hoặc credential sai | Log selectors và Pact identities được chọn |
| Verification PASS nhưng Broker không thấy result | Chưa publish verification result hoặc provider version sai | Kiểm tra provider verification publisher |
| Local pass, CI fail | Profile/property/environment khác nhau | So sánh active profiles, Java/Maven và env vars |
| `-DskipTests` làm release xanh | Skip flag bị truyền vào job release | Loại skip flags khỏi protected pipeline |
| Failsafe test không được phát hiện | Class không khớp include pattern | Kiểm tra hậu tố IT và plugin includes |
| Generated SCC tests không chạy | Plugin goal không bind hoặc generated source chưa compile | Kiểm tra Maven execution và generated-test-sources |
| Test chạy nhưng không có provider state | State name mismatch hoặc extension/configuration sai | So khớp state name giữa Pact và provider test |
| `can-i-deploy` FAIL dù provider tests PASS | Thiếu result cho version khác hoặc Pact consumer khác FAIL | Kiểm tra matrix, không chỉ Surefire/Failsafe report |

## 13. POM tham khảo

Đoạn sau minh họa cấu trúc chung. Plugin versions, dependencies, Pact JVM settings, Broker properties và profile details phải được điều chỉnh theo project; đây không phải POM hoàn chỉnh để copy vào mọi dự án.

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>pricing</artifactId>
  <version>1.0.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <surefire.version>3.5.2</surefire.version>
    <failsafe.version>3.5.2</failsafe.version>
  </properties>

  <build>
    <pluginManagement>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <version>\${surefire.version}</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-failsafe-plugin</artifactId>
          <version>\${failsafe.version}</version>
        </plugin>
      </plugins>
    </pluginManagement>
  </build>

  <profiles>
    <profile>
      <id>consumer-contract</id>
      <build>
        <plugins>
          <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
              <includes>
                <include>**/*ConsumerPactTest.java</include>
              </includes>
            </configuration>
          </plugin>
        </plugins>
      </build>
    </profile>

    <profile>
      <id>provider-contract</id>
      <build>
        <plugins>
          <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <configuration>
              <includes>
                <include>**/*ProviderPactIT.java</include>
              </includes>
            </configuration>
          </plugin>
        </plugins>
      </build>
    </profile>
  </profiles>
</project>
~~~

Trong ví dụ, plugin versions được quản lý tập trung ở properties. POM thực tế cần thêm executions của Failsafe gắn goal integration-test và verify; profile consumer cũng cần bảo đảm các unit tests khác không bị vô tình loại bởi includes.

Nếu dự án đã có plugin configuration ở parent POM hoặc pluginManagement, tránh khai báo trùng và kiểm tra effective POM để biết cấu hình cuối cùng Maven áp dụng.

### 13.1. Dùng effective POM để hiểu cấu hình thực tế

~~~bash
mvn help:active-profiles
mvn help:effective-pom
~~~

Hai lệnh giúp kiểm tra profile nào đang active và plugin configuration cuối cùng. Đây là công cụ chẩn đoán cấu hình Maven; không thay thế test report hoặc kiểm tra Pact Broker.

## 14. Quy ước lệnh cho developer và CI

| Nhu cầu | Lệnh | Kỳ vọng |
| --- | --- | --- |
| Test nhanh Checkout consumer | `mvn -Pconsumer-contract test` | Surefire chạy consumer Pact tests |
| Debug một consumer Pact | `mvn -Pconsumer-contract -Dtest=CheckoutConsumerPactTest test` | Chỉ test được chọn |
| Provider verification đầy đủ | `mvn -Pprovider-contract verify` | Failsafe chạy và kiểm tra integration tests |
| Debug một provider Pact | `mvn -Pprovider-contract -Dit.test=PricingProviderPactIT verify` | Chọn integration test |
| Chạy toàn bộ contract groups | `mvn -Pconsumer-contract,provider-contract verify` | Cả hai nhóm theo cấu hình |
| Xem profile active | `mvn help:active-profiles` | Danh sách profile thực tế |
| Xem cấu hình plugin cuối | `mvn help:effective-pom` | Effective configuration |

Không dùng lệnh debug một class làm command mặc định của release pipeline. CI phải chạy đầy đủ tập test được quy định và fail khi thiếu kết quả.

## 15. Checklist thiết kế Maven contract lifecycle

### Phân loại test

- [ ] Consumer Pact tests được tách khỏi provider integration tests.
- [ ] Test nhanh chạy qua Surefire ở phase test.
- [ ] Provider verification chạy qua Failsafe ở integration-test và verify.
- [ ] Naming conventions không làm một class chạy hai lần.
- [ ] Generated Spring Cloud Contract tests được bind vào phase phù hợp.

### Profile và lựa chọn

- [ ] Profile names mô tả vai trò test rõ ràng.
- [ ] Profile không activate mặc định ngoài ý muốn.
- [ ] CI job bắt buộc bật đúng profile.
- [ ] Skip flags chỉ được dùng cho local/debug có kiểm soát.
- [ ] Release job không dùng `-DskipTests`, `-Dmaven.test.skip` hoặc `-DskipITs` để né quality gate.
- [ ] Include/exclude patterns không bỏ sót unit tests khác.

### Pact và Broker

- [ ] Consumer Pact test gọi client thực của consumer.
- [ ] Pact chỉ publish sau khi consumer tests pass.
- [ ] Consumer version là định danh bất biến và branch được truyền riêng.
- [ ] Provider verification chạy implementation thật ở contract boundary.
- [ ] Provider state và test data cô lập, deterministic.
- [ ] Provider verification result được publish với provider version đúng.
- [ ] Selectors bao gồm các consumer versions cần bảo vệ.
- [ ] `can-i-deploy` chạy trước application deployment theo policy.
- [ ] `record-deployment` chỉ chạy sau khi deployment thành công.

### CI/CD và vận hành

- [ ] Consumer PR, provider PR và release có test matrix rõ.
- [ ] Maven deploy phase không bị nhầm với application deployment.
- [ ] Broker credentials được cấp qua secret management.
- [ ] Test report và Pact identities có thể truy vết từ CI job.
- [ ] Có cách debug riêng một test nhưng release vẫn chạy full required suite.
- [ ] Có cảnh báo nếu test bị skip hoặc provider verification không được thực thi.

## 16. Bài tập thực hành

Bạn có hai Maven modules:

- `checkout-client`: consumer Spring Boot, tạo Pact với Pricing.
- `pricing-service`: provider Spring Boot, xác minh Pact từ Broker.

### Phần A — Tách lifecycle

1. Đặt tên consumer test là `CheckoutConsumerPactTest`.
2. Đặt tên provider test là `PricingProviderPactIT`.
3. Cấu hình Surefire để chạy consumer Pact ở phase test.
4. Cấu hình Failsafe để chạy provider Pact ở integration-test và verify.
5. Tạo hai profile `consumer-contract` và `provider-contract`.
6. Chạy `mvn -Pconsumer-contract test`, quan sát Pact file được tạo.
7. Chạy `mvn -Pprovider-contract verify`, quan sát provider verification report.
8. Chạy thử `mvn -Pprovider-contract integration-test` và giải thích vì sao cần phase verify để hoàn tất Failsafe result check.

### Phần B — Nối Pact Broker

9. Publish Pact Checkout chỉ sau khi consumer test pass.
10. Dùng consumer version bất biến và branch metadata riêng.
11. Cấu hình Pricing provider verification lấy Pact theo selectors đã thống nhất.
12. Publish verification result với đúng provider version.
13. Cố ý làm provider trả thiếu một field consumer yêu cầu; xác nhận Failsafe làm build fail ở verify.
14. Kiểm tra `can-i-deploy` dùng dữ liệu version và environment phù hợp.

### Phần C — Thiết kế CI

15. Tạo job consumer PR chạy consumer profile.
16. Tạo job provider PR chạy provider profile.
17. Tạo release job chạy đầy đủ kiểm tra bắt buộc trước deploy.
18. Thử truyền `-DskipITs` vào local debug và xác định cách ngăn flag này xuất hiện trong protected release job.
19. Thêm test report, Pact identity, provider version và commit SHA vào thông tin truy vết.
20. Mô phỏng Broker unavailable khi publish/verification; định nghĩa retry và trạng thái job rõ ràng.

**Tiêu chí đạt:** developer có thể chạy nhóm test cần thiết nhanh chóng; CI chạy đúng consumer/provider suites ở các phase tương ứng; provider verification được kiểm tra hoàn tất ở verify; Pact/verification được publish đúng version; release gate không bị bỏ qua vì profile hoặc skip flag.

## Tổng kết

**Tách kiểm thử contract trong Maven theo nhu cầu là cách tổ chức vòng đời kiểm thử, không phải giảm số bằng chứng cần có.** Dùng Surefire cho consumer contract tests nhanh ở phase test; dùng Failsafe cho provider verification và integration tests qua integration-test/verify; dùng Maven profiles để chọn nhóm công việc có chủ đích. Publish Pact chỉ sau khi consumer test pass, công bố provider verification gắn đúng version, và dùng `can-i-deploy` trước khi triển khai ứng dụng. Cuối cùng, phân biệt rõ Maven `deploy` (publish artifact lên repository) với application deployment và `record-deployment` sau triển khai thành công. Khi các bước này được gắn đúng vào CI, developer nhận phản hồi nhanh trong lúc làm việc còn release pipeline vẫn bảo vệ compatibility.
