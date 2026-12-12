# Tải stub từ Maven repository, Nexus hoặc Artifactory

## Mục tiêu bài học

Trong Spring Cloud Contract, provider có thể sinh stub từ contract source và phát hành stub thành một artifact có version. Consumer dùng **Stub Runner** để tải artifact từ Maven repository rồi khởi động HTTP stub server trong test. Nhờ vậy, consumer kiểm tra client/adapter với contract đã được provider công bố mà không cần tự dựng WireMock mapping hoặc chạy provider thật trong mọi lần test.

Để quy trình đáng tin cậy, cần hiểu artifact coordinates, classifier, repository endpoint, release/snapshot version, xác thực, cache và chế độ tải. Một URL Nexus hay Artifactory đơn lẻ không đủ để bảo đảm tải đúng stub: repository phải chứa đúng artifact, metadata phải nhất quán và consumer phải yêu cầu đúng version.

Bài học thuộc chương **Stub Runner** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module hướng dẫn tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification, sinh stub, cô lập dữ liệu và kết nối CI/CD.

Sau bài học, bạn có thể:

- Giải thích stub artifact được tạo từ Spring Cloud Contract và phân phối qua Maven repository như thế nào.
- Phân biệt tọa độ Maven thông thường với stub artifact có classifier.
- Cấu hình producer để phát hành stub lên Nexus hoặc Artifactory.
- Cấu hình consumer dùng Stub Runner ở chế độ REMOTE và tải đúng version.
- Chọn release, snapshot, version cố định hoặc version động theo mục đích.
- Quản lý repository URL, credentials, proxy, cache và quyền truy cập trong CI.
- Chẩn đoán lỗi không tìm thấy artifact, sai classifier, metadata, authentication và stale cache.
- Giữ provider verification là bằng chứng riêng, không nhầm consumer test với xác minh provider thật.
- Thiết kế quy trình promotion, retention và traceability cho stub artifacts.

## 1. Stub artifact là gì và được dùng để làm gì?

Giả sử có hai dịch vụ:

- **Pricing Service** là provider, công bố API lấy giá sản phẩm.
- **Checkout Service** là consumer, gọi Pricing qua HTTP.

Pricing có Spring Cloud Contract sources mô tả request/response. Plugin Spring Cloud Contract có thể sinh:

1. Provider-side tests để kiểm tra Pricing implementation.
2. Stub mappings để mô phỏng response mà consumer có thể nhận.

Các stub mappings được đóng gói thành artifact có thể phát hành lên Maven-compatible repository. Checkout dùng **Spring Cloud Contract Stub Runner** để tải artifact, khởi động stub server và hướng HTTP client tới server đó.

~~~text
Pricing Service repository
  Contract source
      |
      v
  Spring Cloud Contract plugin
      |
      +--> Generated provider tests
      |       |
      |       v
      |   Verify Pricing implementation
      |
      +--> Stub mappings
              |
              v
       Stub artifact (classifier: stubs)
              |
              v
       Maven repository manager
        Nexus / Artifactory
              |
              v
Checkout Service tests
  Stub Runner downloads artifact
              |
              v
  Local HTTP stub server
              |
              v
  Checkout HTTP client test
~~~

Stub artifact là **một bản mô phỏng có version của contract behavior**. Nó không phải Pricing service đang chạy, không chứa business logic thật và không chứng minh database/repository của Pricing hoạt động đúng.

### 1.1. Vì sao phân phối stub qua repository?

Một repository tập trung đem lại các lợi ích:

- Provider publish stub cùng version với contract/build.
- Consumer tải đúng artifact bằng tọa độ Maven.
- Nhiều consumer có thể dùng cùng một contract artifact.
- CI tái sử dụng version bất biến thay vì sao chép file mapping.
- Có thể áp dụng quyền publish/read, retention và audit.
- Có thể promotion artifact giữa repository hoặc repository group theo policy.

Việc lưu stub trong Nexus hoặc Artifactory giúp áp dụng cơ chế phân phối artifact quen thuộc của tổ chức. Tuy vậy, chất lượng stub vẫn phụ thuộc contract source và provider verification.

## 2. Hiểu tọa độ Maven của stub

Maven artifact thường được định danh bằng:

~~~text
groupId:artifactId:version[:classifier][:type]
~~~

Ví dụ:

~~~text
com.acme.pricing:pricing-service:1.4.2
~~~

Đây là tọa độ của artifact chính, chẳng hạn JAR ứng dụng hoặc POM. Stub Runner cần tải **stub artifact**, thường được phân biệt bằng classifier **stubs**:

~~~text
com.acme.pricing:pricing-service:1.4.2:stubs
~~~

Khi chỉ định port cho Stub Runner, dạng ID thường dùng là:

~~~text
groupId:artifactId:version:classifier:port
~~~

Ví dụ:

~~~text
com.acme.pricing:pricing-service:1.4.2:stubs:8080
~~~

Ý nghĩa từng phần:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| groupId | com.acme.pricing | Namespace của tổ chức/nhóm |
| artifactId | pricing-service | Tên artifact provider |
| version | 1.4.2 | Version stub cần tải |
| classifier | stubs | Chỉ định artifact stub thay vì artifact chính |
| port | 8080 | Cổng HTTP mà Stub Runner dùng cho stub server trong ví dụ |

Thứ tự các thành phần rất quan trọng. Nếu bỏ classifier hoặc đặt nhầm port vào vị trí version, Stub Runner có thể tìm artifact sai hoặc không tải được.

### 2.1. Artifact chính và stub artifact là hai nội dung khác nhau

Ví dụ trong repository có thể có:

~~~text
pricing-service-1.4.2.jar
pricing-service-1.4.2.pom
pricing-service-1.4.2-stubs.jar
~~~

Tên file cụ thể có thể khác theo packaging và plugin configuration, nhưng ý nghĩa Maven là:

- Artifact chính chứa ứng dụng/thư viện provider.
- POM mô tả tọa độ và dependency metadata.
- Artifact classifier **stubs** chứa các mappings cần cho Stub Runner.

Không nên tải JAR ứng dụng rồi đổi tên thành file có hậu tố stubs. Stub Runner cần cấu trúc artifact mà Spring Cloud Contract đã tạo.

### 2.2. Version phải đại diện đúng contract

Stub version cần gắn với một trạng thái contract/provider cụ thể. Ví dụ:

~~~text
pricing-service:1.4.2:stubs
~~~

Không nên ghi đè version bằng nội dung khác sau khi Checkout đã dùng nó. Nếu cùng version nhưng mappings thay đổi, một consumer CI có thể lấy bản cũ từ cache còn worker khác lấy bản mới từ repository.

Nguyên tắc quan trọng:

- Release versions là bất biến.
- Snapshot chỉ dùng cho quá trình phát triển có kiểm soát.
- Mỗi thay đổi contract quan trọng cần tạo version/build identity mới theo policy.
- Lưu commit SHA hoặc build metadata để truy vết source đã tạo stub.

## 3. Nexus và Artifactory đóng vai trò gì?

**Nexus Repository Manager** và **JFrog Artifactory** có thể quản lý Maven repositories để lưu artifact. Spring Cloud Contract Stub Runner tải stub từ một Maven-compatible repository endpoint; nó không cần biết bên dưới là sản phẩm nào nếu endpoint và repository metadata hoạt động theo chuẩn mà downloader hỗ trợ.

Một mô hình repository thường có:

| Repository role | Mục đích | Ai dùng |
| --- | --- | --- |
| Hosted/local releases | Lưu release artifacts bất biến | Producer publish; consumer read |
| Hosted/local snapshots | Lưu snapshot builds | Producer publish snapshot; CI/dev read |
| Group/virtual repository | Kết hợp nhiều repositories dưới một URL | Consumer read qua một endpoint |
| Proxy/remote repository | Cache artifacts từ upstream repository | Repository manager và consumer |

Tên gọi cụ thể trong Nexus và Artifactory khác nhau:

- Nexus thường có hosted repositories cho releases/snapshots, group repository để gom và proxy repository để cache nguồn khác.
- Artifactory thường có local repositories, remote repositories và virtual repositories.
- Consumer thường nên dùng một **read endpoint** ổn định (group/virtual) được quản trị tập trung.
- Producer publish tới **write endpoint** của hosted/local repository đúng loại version.

Không dùng endpoint giao diện quản trị web thay cho Maven repository URL. URL cần là endpoint Maven repository tương ứng, thường chứa cấu trúc artifact theo groupId/artifactId/version.

### 3.1. Chọn repository endpoint đúng

Ví dụ minh họa:

~~~text
Nexus releases:
https://nexus.example.test/repository/maven-releases/

Nexus snapshots:
https://nexus.example.test/repository/maven-snapshots/

Nexus group:
https://nexus.example.test/repository/maven-public/

Artifactory virtual:
https://artifactory.example.test/artifactory/maven-virtual/
~~~

Các URL trên chỉ minh họa cấu trúc; endpoint thật do tổ chức quản lý. Không sao chép domain ví dụ vào project.

Hãy phân biệt:

- Producer deploy stub vào hosted/local release hoặc snapshot repository.
- Consumer download stub từ group/virtual repository có quyền đọc artifact đó.
- Repository manager có thể proxy hoặc group nhiều nguồn, nhưng phải cho phép classifier/type và metadata cần thiết.
- Nếu consumer đọc từ repository group nhưng producer publish vào một repository không thuộc group, artifact sẽ không xuất hiện ở consumer endpoint.

### 3.2. Không trộn release và snapshot repository

Một số tổ chức tách snapshots và releases để có policy khác nhau:

- Release repository từ chối redeploy cùng version.
- Snapshot repository cho phép metadata trỏ tới timestamped snapshot builds.
- Group/virtual repository có thể tổng hợp cả hai nhưng thứ tự resolution có thể quan trọng.

Nếu consumer yêu cầu **1.5.0-SNAPSHOT**, repository read endpoint phải bao gồm snapshot repository. Nếu yêu cầu **1.4.2**, endpoint phải có release artifact tương ứng.

## 4. Producer: tạo và publish stub artifact

Trong Pricing project, contract source nằm trong thư mục được Spring Cloud Contract plugin cấu hình. Plugin sinh tests/stubs từ contract.

Một Maven plugin configuration minh họa:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <version>PROJECT_SCC_VERSION</version>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.acme.pricing.contract.BaseContractTest
        </baseClassForTests>
        <testMode>MOCKMVC</testMode>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

PROJECT_SCC_VERSION là placeholder; thay bằng version tương thích với Spring Boot/Spring Cloud release train và dependency management của dự án. Plugin configuration thực tế cần theo hướng dẫn của phiên bản đang dùng. Test mode chỉ ảnh hưởng cách chạy generated provider tests, không thay đổi ý nghĩa của việc publish stub artifact.

### 4.1. Khai báo nơi deploy artifact

Trong Maven, producer có thể cấu hình distributionManagement:

~~~xml
<distributionManagement>
  <repository>
    <id>company-releases</id>
    <url>https://nexus.example.test/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>company-snapshots</id>
    <url>https://nexus.example.test/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

ID phải khớp với server entry tương ứng trong Maven settings khi Maven deploy cần authentication. Với Artifactory, URL trỏ tới local repository phù hợp, hoặc endpoint deploy do tổ chức cung cấp.

Ví dụ settings entry (không chứa secret trực tiếp trong POM):

~~~xml
<settings>
  <servers>
    <server>
      <id>company-releases</id>
      <username>CI_REPOSITORY_USER</username>
      <password>INJECTED_SECRET</password>
    </server>
    <server>
      <id>company-snapshots</id>
      <username>CI_REPOSITORY_USER</username>
      <password>INJECTED_SECRET</password>
    </server>
  </servers>
</settings>
~~~

Các chuỗi CI_REPOSITORY_USER và INJECTED_SECRET là placeholder minh họa. Trong CI, credentials nên được inject bằng secret store, masked variables hoặc cơ chế mã hóa Maven settings được tổ chức phê duyệt. Không commit mật khẩu, access token hay settings chứa credential vào source repository.

### 4.2. Build và deploy stub

Một quy trình producer điển hình:

~~~text
1. Checkout provider commit.
2. Resolve dependencies/plugin versions.
3. Compile provider.
4. Generate contract tests and stubs.
5. Run generated provider tests.
6. Run required unit/integration tests.
7. Package application and stub artifact.
8. Deploy artifacts to the selected Maven repository.
9. Record coordinates, commit SHA and build URL.
~~~

Lệnh Maven thường dùng trong CI:

~~~bash
mvn clean deploy
~~~

Lệnh này chạy lifecycle tới phase deploy, nhưng chỉ publish stub classifier nếu Spring Cloud Contract plugin/packaging configuration của project thực sự tạo và attach stub artifact. Sau build cần kiểm tra deployment log hoặc repository artifact list để chắc chắn classifier stubs đã được upload. Không coi việc POM/JAR ứng dụng được publish là bằng chứng stub JAR cũng đã có.

### 4.3. Provider tests phải PASS trước khi phát hành stub

Stub là output của contract source, nhưng provider implementation có thể không tuân thủ source. Nếu publish stub trước khi generated provider tests chạy thành công, consumer có thể test với behavior lý tưởng mà provider thật không đáp ứng.

Release pipeline nên:

- Sinh generated provider tests.
- Chạy chúng trên implementation và provider state phù hợp.
- Fail build khi contract verification fail.
- Chỉ publish release stub sau khi các kiểm tra bắt buộc PASS.
- Gắn artifact với cùng provider version/commit được kiểm thử.

Trong quá trình phát triển, snapshot stub có thể được publish theo policy để consumer thử nghiệm. Nhưng không được nhầm snapshot availability với release compatibility đã được chấp thuận.

## 5. Consumer: tải stub bằng Stub Runner ở chế độ REMOTE

Trong Checkout project, thêm dependency Spring Cloud Contract Stub Runner phù hợp với phiên bản Spring Cloud của ứng dụng. Dependency thường được quản lý qua Spring Cloud dependency BOM hoặc dependency management của dự án.

Ví dụ Maven dependency (tọa độ/version minh họa):

~~~xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
  <scope>test</scope>
</dependency>
~~~

Stub Runner có thể được cấu hình để tìm stub artifact từ remote repository:

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:1.4.2:stubs:8080"
  stubs-mode: REMOTE
  repository-root: "https://nexus.example.test/repository/maven-public/"
~~~

Trong đó:

- ids chỉ định tọa độ stub artifact và port.
- stubs-mode REMOTE yêu cầu Stub Runner lấy stubs từ remote repository.
- repository-root là Maven repository root mà downloader dùng để tìm artifact.

Tên property và cơ chế binding có thể thay đổi theo Spring Cloud Contract release train. Hãy xác nhận property prefix, defaults và cấu hình credentials theo đúng version dự án. Không suy ra rằng Maven dependency repository tự động là repository endpoint mà Stub Runner downloader sẽ dùng.

### 5.1. Cấu hình trong test bằng annotation

Một ví dụ dùng annotation:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme.pricing:pricing-service:1.4.2:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://nexus.example.test/repository/maven-public/"
)
class CheckoutPricingClientIT {

    @Autowired
    PricingClient pricingClient;

    @Test
    void readsPriceFromPricingStub() {
        PriceResponse response = pricingClient.getPrice("sku-42");

        assertThat(response.priceMinor()).isEqualTo(199000L);
        assertThat(response.currency()).isEqualTo("VND");
    }
}
~~~

Đây là ví dụ khung; tên package/import, property support và annotation attributes cần theo phiên bản Stub Runner đang dùng. Nếu annotation version không hỗ trợ một thuộc tính cụ thể, cấu hình qua application properties hoặc test properties theo tài liệu phiên bản đó.

Điều cần giữ là test gọi **PricingClient thật của Checkout**. Stub Runner chỉ thay thế Pricing HTTP endpoint bằng stub server. Nếu mock luôn PricingClient, test không còn kiểm tra HTTP adapter và việc tải stub không mang lại giá trị.

### 5.2. Dùng port động khi không cần port cố định

Port cố định như 8080 dễ xung đột khi nhiều tests chạy song song hoặc nhiều worker cùng chạy trên CI. Stub Runner hỗ trợ cấu hình port động theo phiên bản và cách khai báo IDs tương ứng. Khi dùng port động, consumer test cần lấy port do Stub Runner cấp thay vì hardcode URL.

Ví dụ về ý tưởng:

~~~java
@StubRunnerPort("pricing-service")
int pricingPort;
~~~

Tên artifact/port mapping và injection cần khớp với Stub Runner version. Một lựa chọn khác là cấu hình một port riêng theo CI job hoặc dùng dynamic port nếu test framework hỗ trợ. Tránh nhiều test suites cùng bind một port cố định trên cùng agent.

## 6. Cấu hình remote repository root

Stub Runner cần biết nơi tìm artifact. Trong môi trường doanh nghiệp, repository root thường là một endpoint Maven group/virtual để gom nhiều repositories.

~~~yaml
stubrunner:
  ids:
    - com.acme.pricing:pricing-service:1.4.2:stubs:8080
    - com.acme.inventory:inventory-service:2.1.0:stubs:8081
  stubs-mode: REMOTE
  repository-root: https://artifactory.example.test/artifactory/maven-virtual/
~~~

Có thể dùng một repository root cho nhiều stubs nếu tất cả artifacts đều được resolve từ endpoint đó. Nếu một stub ở repository riêng không nằm trong group/virtual, cần cấu hình endpoint phù hợp hoặc điều chỉnh repository manager group.

### 6.1. Repository root khác repository của Maven project

Đừng nhầm:

- repositories trong POM: Maven dùng để resolve project dependencies.
- distributionManagement: Maven dùng để deploy project artifacts.
- stubrunner.repository-root: nơi Stub Runner downloader tìm stub artifacts trong remote mode.

Một dự án có thể dùng cùng URL cho các mục đích này, nhưng điều đó phải được cấu hình rõ. Stub Runner không nên được giả định tự đọc mọi repository trong POM hoặc tự dùng toàn bộ settings của Maven như Maven dependency resolver.

### 6.2. Dùng group/virtual repository cho consumer

~~~text
Checkout tests
   |
   v
Nexus group / Artifactory virtual
   |
   +--> pricing releases
   +--> pricing snapshots (nếu policy cho phép)
   +--> inventory releases
   +--> shared stubs
~~~

Ưu điểm:

- Consumer không cần biết từng hosted/local repository.
- Repository admin có thể thay đổi backend mà không sửa mọi consumer.
- Có thể áp dụng quyền read thống nhất.
- Dễ cấu hình proxy/cache cho CI agents.

Cần bảo đảm group/virtual repository thực sự bao gồm repo chứa classifier stubs, và không có rule chặn artifact do type/classifier hoặc release policy.

## 7. Xác thực và bảo mật khi tải từ Nexus/Artifactory

Stub artifact thường không public. Stub Runner downloader cần credentials nếu repository yêu cầu authentication.

Các nguyên tắc:

1. Tạo service account chỉ có quyền **read** stub repositories cho consumer CI.
2. Dùng account riêng có quyền deploy cho producer CI.
3. Inject username/password/token từ CI secret store.
4. Không đưa credentials vào contract, source code, annotation literal hoặc log.
5. Dùng TLS và certificate trust phù hợp.
6. Rotate credentials theo policy tổ chức.
7. Không dùng tài khoản admin repository cho test jobs.
8. Hạn chế quyền đọc snapshot/release theo nhu cầu.

### 7.1. Maven settings.xml có tự động được dùng không?

Maven settings.xml thường chứa server credentials gắn với repository ID để Maven deploy hoặc resolve dependencies. Nhưng Stub Runner downloader có cơ chế riêng và cấu hình xác thực phụ thuộc phiên bản, downloader implementation và cách dự án tích hợp.

Vì vậy:

- Không giả định chỉ cần thêm server entry vào settings.xml là mọi phiên bản Stub Runner tự dùng credential đó.
- Kiểm tra tài liệu/version đang chạy về username/password Stub Runner, repository authentication hoặc cơ chế tương ứng.
- Nếu downloader hỗ trợ cấu hình username/password qua properties, inject các giá trị đó từ secrets runtime.
- Nếu dự án dùng cơ chế credential riêng của repository manager, xác nhận downloader hỗ trợ và test với một artifact protected.
- Không log request Authorization, token hoặc settings có secret.

Ví dụ cấu hình properties theo ý tưởng (tên key cần xác minh với version cụ thể):

~~~yaml
stubrunner:
  username: ENV_STUB_REPOSITORY_USER
  password: ENV_STUB_REPOSITORY_TOKEN
~~~

Các biến môi trường phải được cấp trong CI. Không đặt giá trị thật trong YAML commit.

### 7.2. Quyền read và write nên tách

| Identity | Quyền | Dùng bởi |
| --- | --- | --- |
| Producer CI | Deploy release/snapshot stub theo policy | Pricing build |
| Consumer CI | Read stub artifacts | Checkout tests |
| Developer local | Read artifacts được phép | Developer workstation |
| Repository admin | Quản trị repo/permissions | Platform team |

Không dùng chung một credential có cả quyền deploy và read/write rộng cho mọi consumer. Nếu consumer test bị compromise, token read-only giới hạn thiệt hại.

## 8. Chọn release, snapshot và version động

Stub Runner cần biết version cần tải. Có ba lựa chọn phổ biến.

### 8.1. Release version cố định

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:1.4.2:stubs:8080"
  stubs-mode: REMOTE
~~~

Ưu điểm:

- Tái lập được.
- Dễ truy vết về provider build.
- Phù hợp với CI ổn định và release verification.

Nhược điểm: consumer phải cập nhật version khi muốn thử contract mới.

### 8.2. Snapshot version

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:1.5.0-SNAPSHOT:stubs:8080"
  stubs-mode: REMOTE
~~~

Snapshot hữu ích trong phát triển phối hợp khi provider đang thay đổi. Tuy nhiên snapshot có thể được cập nhật nhiều lần và repository thường lưu timestamped snapshots cùng metadata.

Rủi ro:

- Hai lần chạy cùng cấu hình có thể tải hai snapshot builds khác nhau.
- Cache cũ có thể giữ mapping cũ.
- Test local và CI có thể khác nhau nếu snapshot được publish giữa hai lần chạy.
- Khó tái hiện lỗi nếu không lưu timestamped version hoặc build identity.

Không dùng snapshot mutable làm bằng chứng cuối cùng cho release compatibility.

### 8.3. Version động hoặc latest selector

Một số cấu hình Stub Runner hỗ trợ version selector như dấu cộng để chọn version phù hợp theo quy tắc của downloader. Ví dụ:

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:+:stubs:8080"
  stubs-mode: REMOTE
~~~

Đây là cách tiện để thử stub mới nhất trong developer workflow, nhưng không nên dùng tùy tiện trong pipeline release. Latest có thể thay đổi theo repository metadata, cache và thời điểm chạy.

Khi dùng version động:

- Ghi lại version thực tế được resolve trong test log/artifact metadata.
- Không coi hai build với cùng cấu hình là đã dùng cùng contract.
- Có thể dùng để smoke thử integration branch, nhưng phải pin version khi cần reproducibility.
- Đảm bảo repository policy không trả nhầm snapshot/release theo thứ tự không mong muốn.

### 8.4. Bảng chọn version

| Mục đích | Version phù hợp | Lý do |
| --- | --- | --- |
| Developer thử nhanh stub mới | Dynamic/latest hoặc snapshot có kiểm soát | Nhanh, dễ phối hợp |
| Pull request consumer cần tái lập | Version release hoặc build version bất biến | Cùng input, cùng stub |
| Contract migration giữa hai team | Version candidate bất biến | Có thể truy vết |
| Release verification | Version pin theo provider candidate đã kiểm tra | Không bị đổi ngầm |
| Debug một CI failure cũ | Version/commit/timestamp cụ thể | Tái tạo đúng artifact |

## 9. Cache và tính nhất quán của stub

Stub Runner có thể cache downloaded artifacts để giảm thời gian tải. Cache là tối ưu hiệu năng, không nên trở thành nguồn sự thật.

Các vấn đề có thể gặp:

- Repository đã có version mới nhưng local cache vẫn dùng artifact cũ.
- Snapshot metadata thay đổi nhưng resolver cache chưa refresh.
- Nhiều CI workers dùng cache độc lập nên resolve khác nhau.
- Một version release bị ghi đè trái policy.
- Stub artifact đã bị xóa theo retention policy.

Cách quản lý:

- Dùng immutable release versions.
- Không redeploy nội dung khác dưới cùng release version.
- Có cơ chế refresh/clear cache theo downloader/version nếu debug.
- Không xóa cache trên mọi test run nếu không cần.
- Lưu resolved artifact coordinates và checksum/build metadata.
- Có retention policy đủ dài cho artifacts mà consumer versions đang cần.

### 9.1. Không sửa lỗi bằng cách luôn xóa cache

Nếu test chỉ pass sau khi xóa cache, hãy tìm nguyên nhân:

- Version động đang được dùng?
- Snapshot metadata chưa refresh?
- Repository group có thứ tự resolution không mong muốn?
- Release version bị redeploy?
- Artifact checksum khác nhau giữa agents?
- Cache đang chứa một artifact khác classifier?

Xóa cache có thể giúp chẩn đoán, nhưng không thay thế việc quản lý version và repository immutability.

## 10. Maven repository layout và kiểm tra artifact

Một Maven repository thường lưu artifact theo đường dẫn dựa trên groupId, artifactId và version.

Với:

~~~text
groupId:    com.acme.pricing
artifactId: pricing-service
version:    1.4.2
classifier: stubs
~~~

đường dẫn tương ứng có cấu trúc:

~~~text
com/acme/pricing/pricing-service/1.4.2/
  pricing-service-1.4.2.pom
  pricing-service-1.4.2.jar
  pricing-service-1.4.2-stubs.jar
  maven-metadata.xml (ở các cấp phù hợp nếu repository có metadata)
~~~

Tên file và metadata chính xác phụ thuộc packaging/deploy plugin, nhưng repository phải có artifact classifier đúng để downloader resolve.

### 10.1. Kiểm tra theo từng lớp

Khi Stub Runner không tải được:

1. **Repository URL:** endpoint có phải Maven repository root không?
2. **Group membership:** repository group/virtual có chứa repository đã publish stub không?
3. **Artifact path:** groupId/artifactId/version có đúng không?
4. **Classifier:** artifact stubs có tồn tại không?
5. **POM/metadata:** Maven metadata có thể resolve version đó không?
6. **Permissions:** service account có quyền đọc path không?
7. **TLS/proxy:** CI agent có trust certificate và truy cập được host không?
8. **Cache:** resolver có đang dùng metadata/artifact cũ không?
9. **Stub format:** artifact có mappings được tạo bởi tool/version tương thích không?

### 10.2. Đừng kiểm tra chỉ bằng cách tải JAR ứng dụng

Nếu repository có JAR ứng dụng pricing-service-1.4.2 nhưng thiếu JAR classifier stubs, ứng dụng provider có thể được publish thành công trong khi Stub Runner vẫn fail.

Cần xác nhận classifier stubs đã được attach và deploy. Nếu artifact bị publish nhưng không chứa mappings ở định dạng Stub Runner hiểu, download thành công vẫn chưa đủ.

## 11. Tổ chức consumer tests với Stub Runner

Một consumer test cần gọi HTTP client thật của Checkout đến stub server.

Ví dụ:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme.pricing:pricing-service:1.4.2:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://nexus.example.test/repository/maven-public/"
)
class CheckoutPricingClientTest {

    @Autowired
    PricingClient pricingClient;

    @Test
    void mapsPricingResponse() {
        PriceResponse price = pricingClient.getPrice("sku-42");

        assertThat(price.sku()).isEqualTo("sku-42");
        assertThat(price.priceMinor()).isEqualTo(199000L);
        assertThat(price.currency()).isEqualTo("VND");
        assertThat(price.available()).isTrue();
    }
}
~~~

Test này chứng minh client của Checkout tương tác được với stub behavior đã publish. Nó có thể phát hiện URL/path/method sai, header/query không phù hợp với mapping, JSON deserialization lỗi, client mapping sai field và consumer logic xử lý response không đúng.

Nó không chứng minh Pricing implementation thật đáp ứng contract. Bằng chứng đó đến từ provider generated tests hoặc Pact provider verification chạy trên Pricing.

### 11.1. Stub server port phải khớp client base URL

Nếu PricingClient đang cấu hình base URL là localhost port 8080, stub cần chạy ở port đó hoặc test cần override base URL theo port mà Stub Runner cấp.

Không để client gọi hostname service trong container trong khi stub server chỉ chạy trên localhost, trừ khi test networking/container setup thực sự định tuyến hostname đó tới stub.

### 11.2. Nhiều stubs trong cùng test

Checkout có thể phụ thuộc Pricing và Inventory. Stub Runner có thể tải nhiều stub IDs:

~~~yaml
stubrunner:
  ids:
    - com.acme.pricing:pricing-service:1.4.2:stubs:8080
    - com.acme.inventory:inventory-service:2.1.0:stubs:8081
  stubs-mode: REMOTE
  repository-root: https://nexus.example.test/repository/maven-public/
~~~

Mỗi client phải được cấu hình tới đúng port/stub. Tránh dùng cùng port cho hai artifact. Nếu dùng port động, lấy port tương ứng theo stub identity và inject vào client configuration.

### 11.3. Dùng stub đúng mục tiêu

Không nên dùng stub cho mọi loại test:

- Consumer adapter/client tests: stub phù hợp.
- Provider contract verification: chạy provider implementation thật.
- Repository tests: dùng database phù hợp.
- Business/domain tests: kiểm tra logic trực tiếp.
- Deployed smoke/E2E: gọi environment thật ở phạm vi được chọn.

Một test suite chỉ dùng stub có thể xanh dù provider đang lỗi hoàn toàn.

## 12. Tích hợp Nexus hoặc Artifactory vào CI

Một quy trình hai pipeline:

~~~text
Pricing provider CI
  |
  +--> Generate SCC tests and stubs
  +--> Run provider tests
  +--> Package artifact + stubs classifier
  +--> Deploy to Nexus/Artifactory
  +--> Publish build metadata
                 |
                 v
Checkout consumer CI
  |
  +--> Resolve exact stub coordinates
  +--> Stub Runner downloads from read endpoint
  +--> Start local stub server(s)
  +--> Run consumer client tests
  +--> Publish test reports
~~~

### 12.1. Producer pipeline

- Dùng release/snapshot repository đúng policy.
- Chỉ publish release stub khi generated provider tests và quality gates bắt buộc PASS.
- Dùng version bất biến hoặc snapshot build identity được ghi lại.
- Xác nhận cả artifact chính và classifier stubs được deploy.
- Lưu commit SHA, contract revision, plugin version và build URL.
- Không cho pipeline consumer phải truy cập provider CI workspace để lấy file tạm.

### 12.2. Consumer pipeline

- Dùng read-only credentials.
- Chọn repository group/virtual endpoint.
- Pin version stub cho release/PR reproducibility.
- Có timeout/retry hợp lý khi repository tạm unavailable.
- Ghi resolved coordinates trong report.
- Không bỏ qua test chỉ vì không tải được stub; fail rõ ràng hoặc dùng policy fallback được phê duyệt.
- Không silently fallback từ REMOTE sang một stub CLASSPATH cũ vì điều đó có thể tạo false green.

### 12.3. Promotion giữa môi trường repository

Một số tổ chức dùng staging repository hoặc repository promotion:

1. Producer deploy artifact vào staging repository.
2. Pipeline xác minh artifact, checksum, generated tests và metadata.
3. Artifact được promote/copy sang release repository mà không thay đổi nội dung.
4. Consumer release tests đọc từ release/group endpoint.
5. Repository manager lưu audit trail cho thao tác promotion.

Promotion không được tái build stub dưới cùng version rồi thay nội dung. Artifact được promote nên giữ checksum để bảo đảm consumer nhận đúng bytes đã được xác minh.

## 13. Lỗi thường gặp khi tải stub

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Artifact not found | Sai groupId/artifactId/version | Đối chiếu tọa độ producer đã deploy |
| Tìm thấy JAR chính nhưng không có stub | Classifier stubs chưa được attach/deploy | Kiểm tra packaging/plugin output |
| 401 Unauthorized | Credential thiếu/sai hoặc downloader chưa được cấu hình | Kiểm tra secret injection và auth mechanism |
| 403 Forbidden | Account không có quyền read | Cấp quyền read tối thiểu |
| 404 trên repository group | Repo chứa artifact không nằm trong group/virtual | Kiểm tra membership và endpoint |
| Snapshot resolve version cũ | Metadata/cache chưa refresh | Kiểm tra snapshot metadata và cache |
| Local pass, CI fail | Máy local có cache/credentials khác | Kiểm tra resolved artifact, settings và network |
| SSL handshake fail | CA/certificate trust hoặc proxy TLS | Cấu hình truststore đúng policy |
| Connection timeout | Firewall, DNS, proxy hoặc repository manager | Kiểm tra network route và health |
| Stub tải được nhưng không khởi động | Artifact sai định dạng/phiên bản không tương thích | Kiểm tra stub mappings và SCC version |
| Client gọi nhầm port | Port cấu hình không khớp Stub Runner | Dùng port injection hoặc override URL |
| Hai stub xung đột port | Nhiều IDs dùng cùng port | Gán port riêng hoặc dùng dynamic port |
| Test xanh với stub cũ | Dynamic version/cache/CLASSPATH fallback | Pin version và log resolved coordinates |
| Consumer test pass, provider thật fail | Chỉ kiểm tra stub | Chạy provider verification bắt buộc |
| Maven deploy pass nhưng Stub Runner không tìm thấy | Deploy chỉ upload artifact chính | Kiểm tra classifier stubs và repository path |

## 14. Cấu hình chế độ LOCAL, REMOTE và CLASSPATH

Stub Runner có các mode tải stub khác nhau. Tên và hành vi chi tiết cần đối chiếu phiên bản, nhưng ý nghĩa thường gặp:

| Mode | Nguồn stub | Dùng khi |
| --- | --- | --- |
| REMOTE | Maven-compatible remote repository | CI hoặc integration test dùng artifact đã publish |
| LOCAL | Local Maven repository/cache | Developer chạy thử artifact đã cài/tải cục bộ |
| CLASSPATH | Stub mappings nằm trong classpath | Test bundle stub cùng ứng dụng/test resources |

### 14.1. REMOTE

REMOTE phù hợp khi muốn test đúng artifact do provider đã publish lên Nexus/Artifactory. Nó kiểm tra cả repository resolution, quyền truy cập và artifact coordinates.

Đây thường là mode phù hợp cho consumer CI, với điều kiện version được pin và endpoint/credentials ổn định.

### 14.2. LOCAL

LOCAL hữu ích khi developer đang tạo stub ở local Maven repository để thử nhanh. Tuy nhiên local repository có thể chứa artifacts cũ, được cài thủ công hoặc không phản ánh CI. Không coi kết quả LOCAL là bằng chứng consumer CI đã tải đúng artifact release.

### 14.3. CLASSPATH

CLASSPATH phù hợp khi stub mappings được đóng gói trong test resources hoặc dependency trên classpath theo cấu hình. Nó giảm phụ thuộc repository trong test, nhưng không kiểm tra quy trình publish/download từ Nexus/Artifactory.

Nếu mục tiêu của bài test là chứng minh repository distribution hoạt động, CLASSPATH không thay thế REMOTE.

### 14.4. Không để fallback làm sai mục tiêu test

Chọn mode theo câu hỏi cần trả lời:

- “Consumer client có xử lý response contract không?” — CLASSPATH hoặc REMOTE có thể phù hợp.
- “Artifact đã publish có thể tải từ repository doanh nghiệp không?” — cần REMOTE.
- “Developer đang thử stub mới trên máy?” — LOCAL có thể tiện.
- “Provider implementation có tuân contract không?” — chạy provider verification, không dựa vào mode stub consumer.

## 15. Versioning và traceability giữa stub và provider

Mỗi stub artifact cần được truy ngược về:

- Provider name và artifact coordinates.
- Provider version/commit SHA.
- Contract source revision.
- Spring Cloud Contract plugin version.
- Generated stub checksum.
- Build pipeline URL và thời gian tạo.
- Kết quả provider verification tương ứng.

Ví dụ metadata trong build record:

~~~text
provider: pricing-service
artifact: com.acme.pricing:pricing-service:1.4.2:stubs
commit: 8c2e9f1...
contract-revision: 8c2e9f1...
scc-version: PROJECT_SCC_VERSION
repository: company-releases
checksum: SHA256_VALUE
provider-tests: PASS
~~~

Các giá trị placeholder cần được điền từ build thực tế. Không nhất thiết mọi metadata nằm bên trong stub JAR; có thể lưu trong build provenance, repository properties hoặc CI artifacts.

### 15.1. Không ghi đè release version

Giả sử 1.4.2 đã được Checkout sử dụng. Nếu Pricing publish lại nội dung khác dưới 1.4.2, consumer CI có thể dùng cache cũ hoặc tải nội dung mới. Hai kết quả test cùng version không còn so sánh được.

Quy tắc:

- Release version không redeploy nội dung khác.
- Mỗi thay đổi contract phát hành release version mới theo versioning policy.
- Snapshot chỉ dùng cho phát triển và phải ghi lại resolved timestamp/build.
- Nếu repository manager cho phép redeploy release, policy cần khóa hành vi đó.

### 15.2. Stub version không đồng nghĩa provider đã deploy

Stub artifact 1.4.2 có thể đã publish nhưng provider application 1.4.2 chưa được triển khai. Artifact publication chỉ nói stub đã được lưu trong repository.

Nếu cần ghi nhận version provider đang chạy, dùng deployment system hoặc Pact Broker deployment records theo workflow đã chọn. Không suy ra deployment từ việc Maven repository có stub JAR.

## 16. Kết hợp Stub Runner với Pact như thế nào?

Pact Broker và Spring Cloud Contract stub repository phục vụ các workflow khác nhau.

- Pact Broker quản lý consumer/provider Pact relationships, versions và verification results.
- Spring Cloud Contract tạo provider-owned contracts, generated tests và stub artifacts.
- Stub Runner tải SCC stub artifact từ Maven-compatible repository.
- Không thể đưa SCC YAML/Groovy source lên Pact Broker và mong Broker coi nó là Pact JSON.
- Không thể dùng stub JAR như provider verification result của Pact.

Một hệ thống có thể dùng cả hai nếu có lý do rõ ràng, ví dụ một số boundaries theo Pact consumer-driven, một số boundaries theo Spring Cloud Contract provider-owned. Khi đó phải ghi rõ contract boundary nào dùng Pact, boundary nào dùng SCC, ai sở hữu source of truth, artifact được publish ở đâu, provider verification bằng công cụ nào và release gate lấy bằng chứng từ hệ nào.

Không nhân đôi contract cho cùng một boundary nếu hai bộ sẽ dễ drift và không có quy trình đồng bộ.

## 17. Checklist review trước khi dùng stub remote

### Producer

- [ ] Contract source nằm đúng thư mục plugin discovery.
- [ ] Spring Cloud Contract version được pin.
- [ ] Generated provider tests được tạo và chạy.
- [ ] Stub artifact được package với classifier đúng.
- [ ] Version gắn với commit/build cụ thể.
- [ ] Release/snapshot repository được chọn đúng.
- [ ] Deploy log xác nhận artifact stub đã được upload.
- [ ] Producer CI dùng credential deploy riêng.
- [ ] Release artifact không bị ghi đè.

### Repository manager

- [ ] Endpoint là Maven repository root, không phải UI URL.
- [ ] Consumer read endpoint có chứa repo nơi stub được publish.
- [ ] Release/snapshot policies đúng.
- [ ] Classifier stubs được lưu và resolve bình thường.
- [ ] Read/write permissions tách biệt.
- [ ] TLS/proxy và repository health được kiểm tra.
- [ ] Retention đủ dài cho consumers còn cần version đó.

### Consumer

- [ ] Stub Runner dependency tương thích Spring Cloud version.
- [ ] ids có đúng groupId, artifactId, version, classifier và port.
- [ ] stubs-mode là REMOTE khi cần kiểm tra remote distribution.
- [ ] repository-root trỏ đúng group/virtual endpoint.
- [ ] Credentials được inject an toàn theo downloader version.
- [ ] HTTP client gọi đúng stub port.
- [ ] Tests gọi client adapter thật, không mock chính adapter.
- [ ] Resolved coordinates được ghi nhận.
- [ ] Test fail rõ ràng nếu artifact không tải được.
- [ ] Provider verification vẫn chạy riêng trong pipeline provider.

## 18. Bài tập thực hành

Bạn có hai Maven projects:

- pricing-service: Spring Boot provider, sở hữu contract source và sinh stub.
- checkout-service: Spring Boot consumer, dùng PricingClient để gọi API.

Repository manager là Nexus hoặc Artifactory.

### Phần A — Publish stub

1. Cấu hình Spring Cloud Contract Maven plugin cho Pricing.
2. Viết contract GET price và contract SKU not found.
3. Cấu hình base class cho generated provider tests.
4. Chạy provider generated tests và bảo đảm implementation PASS.
5. Cấu hình distributionManagement cho release và snapshot repositories.
6. Deploy artifact lên repository manager.
7. Kiểm tra tọa độ chính xác của artifact classifier stubs.
8. Lưu commit SHA và checksum của stub artifact.

### Phần B — Consumer tải stub

9. Thêm Stub Runner dependency vào Checkout test scope.
10. Cấu hình REMOTE mode và repository-root tới Nexus/Artifactory read endpoint.
11. Chỉ định com.acme.pricing:pricing-service:1.4.2:stubs:8080.
12. Cấu hình PricingClient trỏ tới port của stub server.
13. Chạy consumer test gọi PricingClient thật.
14. Cố ý đổi path hoặc field trong client để quan sát test fail.
15. Chạy hai stub IDs với hai ports khác nhau nếu Checkout phụ thuộc nhiều service.

### Phần C — CI, version và bảo mật

16. Tách credential deploy của Pricing và credential read của Checkout.
17. Thử tải một release version đã pin.
18. Thử snapshot version và ghi nhận resolved build/metadata.
19. Cố ý dùng sai classifier để nhận diện lỗi artifact resolution.
20. Cố ý loại repository khỏi group/virtual endpoint để chẩn đoán 404.
21. Xác minh consumer pipeline fail khi remote repository unavailable thay vì silently dùng stub cũ.
22. Kiểm tra release version không thể bị ghi đè theo repository policy.
23. Gắn provider verification result và stub coordinates vào build provenance.
24. Xác định pipeline release cần bằng chứng nào ngoài consumer test dùng stub.

**Tiêu chí đạt:** Pricing tạo và publish đúng stub classifier; Checkout tải đúng artifact/version từ Nexus/Artifactory ở REMOTE mode; client adapter được kiểm tra với stub server; credentials và repository policies an toàn; provider implementation vẫn được verify riêng.

## Tổng kết

**Tải stub từ Maven repository, Nexus hoặc Artifactory là quy trình phân phối artifact có version, không chỉ là cấu hình một URL.** Provider cần sinh stub từ Spring Cloud Contract, chạy generated provider tests, đóng gói đúng classifier và publish artifact lên release/snapshot repository. Consumer dùng Stub Runner REMOTE với tọa độ chính xác và read endpoint phù hợp, đồng thời cấu hình credentials theo downloader/version. Hãy pin release version cho CI có thể tái lập, quản lý snapshot/cache có chủ đích, tách quyền read/write và ghi lại provenance. Consumer test với stub chứng minh client tương tác đúng với contract artifact; provider verification vẫn phải chạy trên implementation thật để xác nhận provider đáp ứng contract.
