# Nâng cấp công cụ và kiểm tra tương thích artifact

## 1. Mục tiêu và bối cảnh

Một nhóm có thể viết contract tests đúng nhưng vẫn gặp lỗi sau khi nâng cấp công cụ. Ví dụ Pact JVM mới sinh pact file dùng specification version mà provider verifier cũ chưa hỗ trợ; Spring Cloud Contract Maven plugin mới thay đổi cách sinh stub; Stub Runner cũ không đọc được metadata của stub artifact mới; hoặc Pact Broker được nâng cấp nhưng CLI trong pipeline dùng API không còn tương thích.

Nâng cấp công cụ contract testing vì thế cần được xem như một thay đổi có ảnh hưởng tới cả **toolchain**, **artifact** và **quy trình phát hành**. Không chỉ kiểm tra ứng dụng có compile hay không. Cần xác minh rằng artifact được tạo bởi phiên bản công cụ mới vẫn được các thành phần downstream đọc, xác minh và sử dụng đúng.

Bài thuộc chương **Vận hành và quản trị** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interactions đến provider verification và sinh stub; đồng thời quản lý phiên bản, cô lập dữ liệu, phát hiện thay đổi phá vỡ tích hợp và kết nối contract tests với CI/CD.

Sau bài học, bạn có thể:

1. Lập danh mục các công cụ và artifact chịu ảnh hưởng khi nâng cấp;
2. Phân biệt tương thích source, binary, wire format, metadata và behavior;
3. Xây dựng ma trận phiên bản producer/consumer/verifier/stub runner;
4. Nâng cấp Pact JVM, Pact Broker, Broker CLI và Spring Cloud Contract theo từng bước;
5. Kiểm tra pact files và stub artifacts bằng toolchain dự kiến dùng để tiêu thụ chúng;
6. Tổ chức CI để phát hiện incompatibility trước khi publish hoặc deploy;
7. Lập kế hoạch rollout, rollback và lưu bằng chứng nâng cấp.

## 2. Vì sao nâng cấp công cụ có thể làm hỏng artifact?

Contract testing có nhiều thành phần được phát triển và phát hành độc lập:

~~~text
Consumer source
    |
    v
Pact consumer library
    |
    v
Pact file ----------------------+
    |                           |
    v                           v
Pact Broker                Provider verifier
    |                           |
    +------ selected pact -------+
                                |
                                v
                         Verification result

Provider source
    |
    v
Spring Cloud Contract plugin
    |
    +--> Generated provider tests
    |
    +--> Stub mappings / stub JAR
                 |
                 v
          Stub Runner in consumer tests
~~~

Một lần nâng cấp có thể thay đổi:

- Cách consumer library tạo pact;
- Pact specification version hoặc matching rules được serialize;
- Cách verifier diễn giải interaction và provider states;
- API mà CLI dùng để publish pact hoặc truy vấn Broker;
- Cách SCC plugin parse contract DSL và sinh test;
- Cấu trúc stub mappings hoặc metadata trong JAR;
- Cách Stub Runner tìm artifact và khởi động stub server;
- Java, Spring Boot, Spring Cloud hoặc Maven/Gradle compatibility.

Do đó, một artifact chỉ thực sự tương thích khi mọi công cụ cần đọc hoặc thực thi nó đều hỗ trợ định dạng và semantics tương ứng.

## 3. Phân biệt công cụ, artifact và runtime

| Nhóm | Thành phần | Ví dụ |
| --- | --- | --- |
| Authoring tool | Thư viện tạo contract | Pact JVM consumer, SCC DSL |
| Build plugin | Plugin compile/generate/verify | Pact plugin, Spring Cloud Contract Maven plugin |
| Registry/Broker | Dịch vụ lưu contract và kết quả | Pact Broker, Schema Registry nếu có |
| CLI/API client | Công cụ gọi Broker | Pact Broker CLI, CI integration |
| Verifier | Công cụ kiểm tra provider | Pact provider verifier, SCC generated tests |
| Artifact | File được trao đổi | Pact JSON, stub JAR, generated test report |
| Runtime | Môi trường thực thi | Java, Spring Boot, Spring Cloud, servlet container |
| Repository | Nơi phân phối artifact | Maven repository, artifact store |

Nâng cấp Pact JVM không đồng nghĩa nâng cấp Pact Broker. Nâng cấp SCC plugin không đồng nghĩa stub artifact đã được tái tạo. Nâng cấp Spring Boot cũng có thể ảnh hưởng test runtime dù contract file không đổi.

Hãy xác định chính xác thành phần đang được nâng cấp và những thành phần tiêu thụ đầu ra của nó.

## 4. Các lớp tương thích cần kiểm tra

Một artifact có thể tương thích ở một lớp nhưng không tương thích ở lớp khác.

| Lớp | Câu hỏi |
| --- | --- |
| Source compatibility | Source code cũ có compile với API/library mới không? |
| Binary compatibility | Class/JAR đã compile có chạy được với dependency mới không? |
| File-format compatibility | Công cụ mới có đọc được artifact cũ và công cụ cũ có đọc được artifact mới không? |
| Protocol/API compatibility | CLI/plugin có giao tiếp được với Broker/API server không? |
| Runtime compatibility | Java/Spring/container có hỗ trợ phiên bản thư viện mới không? |
| Behavioral compatibility | Cùng contract có cho kết quả match/verify như trước không? |
| Operational compatibility | CI, credentials, repository, network và deployment flow còn hoạt động không? |

Ví dụ: Pact JSON vẫn parse được nhưng matcher semantics thay đổi hoặc verifier cũ không hỗ trợ một feature mới. Đây là trường hợp file-format parsing có thể thành công nhưng behavioral compatibility chưa được chứng minh.

## 5. Lập danh mục toolchain trước khi nâng cấp

Trước khi thay version, ghi lại phiên bản đang dùng ở mỗi service và pipeline.

Ví dụ:

| Thành phần | Consumer CI | Provider CI | Broker |
| --- | --- | --- | --- |
| Java | 21 | 21 | Theo runtime của Broker |
| Spring Boot | 3.x | 3.x | Không áp dụng |
| Pact JVM | consumer module version A | provider module version B | Không áp dụng |
| Pact Broker | Client chỉ gọi API | Client chỉ gọi API | Server version C |
| Pact Broker CLI | Version D | Version D | Không áp dụng |
| Spring Cloud Contract | Stub Runner version E | Plugin/verifier version E | Không áp dụng |
| Maven | Wrapper version M | Wrapper version M | Không áp dụng |

Các ký hiệu A/B/C/D/E/M chỉ là placeholder. Hãy ghi version thực tế của repository và môi trường, không dùng bảng ví dụ làm khuyến nghị version.

Danh mục cần có:

- Dependency trực tiếp và dependency bắc cầu;
- Plugin Maven/Gradle;
- Java toolchain;
- Spring Boot và Spring Cloud release train;
- Pact Broker server và CLI;
- Pact specification versions được tạo/đọc;
- SCC contract DSL, generated test và stub format;
- Artifact coordinates và repository;
- CI image/container và build cache;
- Những consumer/provider versions còn được hỗ trợ.

## 6. Xác định mục tiêu nâng cấp và lý do

Không nâng cấp chỉ vì một dependency có version mới. Ghi rõ mục tiêu:

- Vá security vulnerability;
- Hỗ trợ Java hoặc Spring Boot mới;
- Sửa lỗi verifier hoặc serializer;
- Hỗ trợ Pact specification feature cần thiết;
- Cải thiện Broker API hoặc authentication;
- Nâng SCC để tương thích Spring Cloud release train;
- Loại bỏ dependency đã deprecated;
- Chuẩn hóa build plugin và reproducibility.

Mỗi mục tiêu phải nối với một tiêu chí chấp nhận. Ví dụ:

~~~text
Goal:
  Upgrade provider verifier library

Reason:
  Current verifier cannot process the pact feature used by consumer CI

Acceptance:
  - Reads existing pact artifacts
  - Verifies current consumer pact set
  - Publishes results to the configured Broker
  - Does not change expected provider behavior
  - Runs on the supported Java/Spring baseline
~~~

Nếu không thể nêu behavior hoặc rủi ro nào được giải quyết, hoãn nâng cấp và bổ sung đánh giá trước.

## 7. Đọc release notes và migration guide theo phạm vi

Với mỗi component, kiểm tra:

1. Breaking changes;
2. Deprecated APIs hoặc configuration keys;
3. Java/Spring/Maven/Gradle baseline;
4. Thay đổi artifact format hoặc default behavior;
5. Thay đổi network/API authentication;
6. Thay đổi plugin goals hoặc lifecycle;
7. Thay đổi test annotations, extension hoặc generated code;
8. Security fixes và yêu cầu cấu hình mới.

Không chỉ đọc release notes của thư viện trực tiếp. Ví dụ nâng Spring Boot có thể buộc đổi Spring Cloud release train; nâng SCC plugin có thể yêu cầu Java/Maven mới; nâng Pact JVM có thể yêu cầu cập nhật JUnit integration.

Lập bảng trước/sau:

| Component | Current | Target | Migration action | Evidence |
| --- | --- | --- | --- | --- |
| Java | Current baseline | Target LTS | Update toolchain and CI image | Build report |
| Pact JVM | Pinned version | Approved version | Align consumer/provider modules | Pact regression |
| Broker CLI | Pinned version | Approved version | Validate CLI/API calls | Broker smoke test |
| SCC plugin | Pinned version | Approved version | Review plugin config and generated tests | Provider test + stub test |

## 8. Không nâng cấp nhiều lớp cùng lúc nếu chưa cô lập được lỗi

Nếu đồng thời đổi Java, Spring Boot, Pact JVM, Broker CLI và SCC plugin, khi build fail sẽ khó xác định nguyên nhân.

Một thứ tự thực tế:

1. Cố định baseline và artifact mẫu;
2. Nâng Java/build tool nếu đó là prerequisite;
3. Nâng thư viện Pact consumer/provider;
4. Kiểm tra pact format và verifier;
5. Nâng Broker server/CLI theo kế hoạch vận hành riêng;
6. Nâng SCC plugin và Stub Runner;
7. Nâng Spring Boot/Cloud nếu cần;
8. Chạy lại toàn bộ compatibility matrix;
9. Rollout theo môi trường.

Có thể cần thay đổi thứ tự nếu release notes quy định prerequisite cụ thể. Điều quan trọng là mỗi bước có thể được kiểm chứng và quy nguyên nhân.

## 9. Quản lý version trong Maven

Ghim version tập trung giúp consumer/provider dùng bộ dependency có thể tái tạo.

~~~xml
<properties>
  <java.version>21</java.version>
  <pact.version>REPLACE_WITH_APPROVED_PACT_VERSION</pact.version>
  <spring-cloud-contract.version>REPLACE_WITH_APPROVED_SCC_VERSION</spring-cloud-contract.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>au.com.dius.pact</groupId>
      <artifactId>pact-jvm-consumer-junit5</artifactId>
      <version>REPLACE_WITH_APPROVED_PACT_VERSION</version>
    </dependency>
    <dependency>
      <groupId>au.com.dius.pact</groupId>
      <artifactId>pact-jvm-provider-junit5</artifactId>
      <version>REPLACE_WITH_APPROVED_PACT_VERSION</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Đoạn XML minh họa cách tập trung version; artifact IDs và BOM strategy cần theo Pact JVM release đang chọn. Không copy version/property placeholder vào build mà không thay bằng version đã được tổ chức phê duyệt.

Với SCC, dùng Spring Cloud BOM/release train được hỗ trợ cùng Spring Boot version. Tránh ép một SCC plugin version không thuộc compatibility matrix của Spring Cloud project.

## 10. Quản lý plugin Maven/Gradle

Dependency và build plugin có lifecycle khác nhau. Nâng dependency test không nhất thiết nâng Maven plugin; nâng plugin có thể đổi generated source, test names, stub packaging hoặc execution phases.

Ví dụ SCC Maven plugin:

~~~xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <version>REPLACE_WITH_APPROVED_SCC_VERSION</version>
  <extensions>true</extensions>
  <configuration>
    <baseClassForTests>
      com.acme.catalog.CatalogContractBase
    </baseClassForTests>
  </configuration>
</plugin>
~~~

Sau nâng cấp, kiểm tra:

- Plugin có được resolve đúng version không;
- Goal/execution phase có thay đổi không;
- Contract files có được phát hiện đúng không;
- Generated tests có compile không;
- Base class và test framework còn tương thích không;
- Stub JAR có được tạo với classifier/metadata mong đợi không.

Không đánh giá plugin chỉ qua việc Maven kết thúc exit code 0. Kiểm tra artifact đầu ra và test reports.

## 11. Nâng cấp Pact JVM consumer library

Pact consumer library tạo pact file từ interactions. Khi nâng cấp, cần xem:

- API DSL và annotations;
- JUnit 4/JUnit 5 integration;
- Pact specification version được sinh;
- Matching rules và generators;
- JSON serialization;
- Provider state parameters;
- Plugin/transport support nếu sử dụng;
- Cách đặt output directory và tên pacticipant.

Một số phiên bản Pact hỗ trợ nhiều specification versions. Pact V3/V4 có khả năng biểu diễn khác nhau; verifier downstream phải hỗ trợ features thực tế mà pact sử dụng. Không giả định file JSON tạo thành công đồng nghĩa verifier cũ có thể xử lý mọi feature.

### Giữ lại pact mẫu trước khi nâng cấp

Chọn một bộ pact đại diện:

- Interaction success;
- Error response;
- Optional field;
- Matching rule;
- Provider state;
- Message interaction hoặc plugin interaction nếu hệ thống dùng.

Lưu artifact baseline bất biến. Sau nâng cấp, tạo pact mới và so sánh:

- Consumer/provider names;
- Pact specification version;
- Request/response structure;
- Matching rules;
- Generators;
- Provider state;
- Metadata.

Khác biệt không tự động là lỗi. Nhưng mỗi khác biệt phải được giải thích và provider verifier phải đọc được artifact mới.

## 12. Nâng cấp Pact provider verifier

Provider verifier tiêu thụ pact artifact và gọi provider application. Khi nâng cấp, kiểm tra:

- Có đọc được mọi pact specification version đang publish không;
- Có hỗ trợ matching rules/generators được consumer tạo không;
- Có xử lý provider state setup đúng không;
- Có hỗ trợ authentication và target configuration không;
- Có publish verification result về đúng Broker không;
- Có thay đổi mặc định về pending pact hoặc selectors không;
- Có thay đổi cách xử lý interaction failure không.

Chạy provider verifier mới trên pact artifact cũ trước. Sau đó chạy verifier mới trên pact artifact mới. Hai phép thử này phân biệt khả năng đọc dữ liệu lịch sử với khả năng đọc dữ liệu được tạo bởi consumer library mới.

Nếu verifier mới chỉ pass pact mới mà không đọc được pact cũ còn được hỗ trợ, cần migration hoặc giữ compatibility window.

## 13. Pact specification version và Broker compatibility

Pact file là artifact có cấu trúc và khai báo specification version. Một consumer library mới có thể tạo file dùng feature mà provider verifier cũ không hiểu.

| Producer of pact | Pact format/features | Consumer of pact | Kết quả cần xác minh |
| --- | --- | --- | --- |
| Consumer library cũ | Format/features cũ | Verifier mới | Verifier mới đọc được artifact cũ |
| Consumer library mới | Format/features mới | Verifier mới | Cặp toolchain mới hoạt động |
| Consumer library mới | Format/features mới | Verifier cũ | Có đọc được không; không giả định |
| Broker cũ | Stored pact/metadata | CLI mới | API/metadata interaction có tương thích không |
| Broker mới | Stored pact/metadata | CLI cũ | CLI cũ còn hoạt động trong migration window không |

Broker lưu và phục vụ pact artifacts; nó không làm cho một verifier thiếu feature tự hiểu được pact specification mới. Cần kiểm tra producer library, Broker và verifier riêng biệt.

## 14. Nâng cấp Pact Broker server

Pact Broker là dịch vụ vận hành, có database, API, authentication, webhooks và dữ liệu lịch sử. Nâng cấp server cần kế hoạch riêng:

1. Ghi lại version server và deployment configuration;
2. Kiểm tra release notes và migration notes;
3. Backup database và cấu hình;
4. Thử nâng cấp trên staging với bản sao dữ liệu phù hợp;
5. Kiểm tra login/token và permissions;
6. Publish pact test version vào staging Broker;
7. Chạy provider verification và publish result;
8. Chạy can-i-deploy với dữ liệu test;
9. Kiểm tra webhook, UI/API và query selectors;
10. Lập rollback/restore plan trước production upgrade.

Không chỉ kiểm tra Broker UI mở được. CI thường phụ thuộc API, token scope, version endpoints, webhook và các truy vấn compatibility.

### Dữ liệu Broker là dữ liệu vận hành quan trọng

Broker có thể chứa pact history, verification results, branch/tag metadata và deployment records. Backup phải bao gồm database và các cấu hình/secret references cần để khôi phục service. Một Broker mới không có lịch sử có thể trả kết quả unknown dù application code không thay đổi.

## 15. Nâng cấp Pact Broker CLI và client integrations

CLI là client của Broker API. Khi nâng cấp CLI:

- Kiểm tra CLI version với Broker server version;
- Kiểm tra command names/options;
- Kiểm tra authentication method;
- Kiểm tra exit codes mà pipeline dựa vào;
- Kiểm tra JSON output/report format;
- Kiểm tra branch/deployment commands;
- Kiểm tra can-i-deploy behavior và environment naming.

Các thao tác thường có trong pipeline:

~~~text
publish pact artifact
record consumer version/branch
verify selected pacts
publish provider verification
query can-i-deploy
record deployment after success
~~~

Tên option và API chi tiết có thể khác giữa CLI releases. Dùng CLI version được pin, kiểm tra help/release notes và chạy smoke tests trong Broker staging. Không thay binary global trên agent build mà không kiểm soát version.

## 16. Nâng cấp Spring Cloud Contract plugin

SCC có nhiều phần liên quan:

- Contract DSL parser;
- Maven/Gradle plugin;
- Contract Verifier;
- Generated provider tests;
- Stub mappings;
- Stub JAR packaging;
- Stub Runner;
- Spring Cloud BOM/release train.

Khi nâng cấp, không chỉ kiểm tra contract file parse được. Cần so sánh generated tests và stub artifacts trước/sau:

| Artifact/output | Kiểm tra |
| --- | --- |
| Generated test source | Imports, base class, annotations và assertions |
| Test execution | Generated tests chạy với provider app |
| Stub mappings | Request matcher, response, headers và body |
| Stub JAR | Classifier, file layout và metadata |
| Stub Runner | Tìm artifact và khởi động đúng mappings |
| Maven metadata | Group, artifact, version và dependency resolution |

Nếu generated test thay đổi do plugin upgrade, review diff để phân biệt thay đổi format với thay đổi semantics.

## 17. Tương thích của stub artifact

Stub artifact là một artifact được consumer test tải và thực thi. Nó thường bao gồm stub mappings cùng metadata để Stub Runner nhận diện.

Ví dụ Maven coordinate:

~~~text
com.acme:catalog-service:5.8.0:stubs
~~~

Các yếu tố cần tương thích:

- GroupId/artifactId/classifier;
- Version và repository metadata;
- Cấu trúc file bên trong JAR;
- Stub mapping format;
- Metadata về provider/contract;
- Stub Runner version;
- Dynamic port behavior;
- HTTP matching semantics;
- Java/Maven repository access.

Không giả định mọi SCC Stub Runner version đều đọc mọi stub artifact do plugin version bất kỳ tạo ra. Hãy kiểm tra bằng consumer test thực tế.

### Không ghi đè artifact đã publish

Nếu stub artifact version 5.8.0 đã được publish, không build lại và thay nội dung dưới cùng version. Consumer có thể nhận nội dung khác nhau tùy cache/repository mirror. Dùng version mới hoặc build identity bất biến cho artifact mới.

## 18. Kiểm tra stub artifact từ đầu tới cuối

Quy trình:

1. Build provider bằng SCC plugin version mới;
2. Chạy generated provider tests;
3. Package stub JAR;
4. Inspect JAR để xác nhận mappings và metadata có mặt;
5. Publish vào test Maven repository;
6. Dùng Stub Runner version dự kiến trong consumer CI;
7. Resolve đúng GAV/classifier/version;
8. Lấy dynamic URL/port từ StubFinder;
9. Gọi endpoint bằng HTTP client thật;
10. Xác minh status, headers và body.

Ví dụ consumer test:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {"com.acme:catalog-service:5.8.0:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CatalogStubCompatibilityTest {

    @Autowired
    StubFinder stubFinder;

    @Test
    void startsCatalogStub() {
        URL baseUrl = stubFinder.findStubUrl(
            "com.acme", "catalog-service"
        );
        assertNotNull(baseUrl);

        // Configure the real HTTP client with baseUrl.
        // Send a request and assert the contract response.
    }
}
~~~

Ví dụ minh họa API Stub Runner; imports và configuration phải theo SCC version đã pin. Không hard-code port. Test phải lấy URL sau khi stub được khởi động.

## 19. Java, Spring Boot và Spring Cloud compatibility

Nâng cấp contract tooling có thể kéo theo thay đổi runtime:

- Java baseline hoặc bytecode target;
- Spring Boot APIs/autoconfiguration;
- Spring Cloud release train;
- JUnit Platform;
- Jackson;
- HTTP client;
- Servlet/Jakarta namespace;
- Maven/Gradle version.

Một dependency có thể compile nhưng không chạy khi application context khởi động vì autoconfiguration hoặc namespace đã thay đổi.

Lập matrix:

| Java | Spring Boot | Spring Cloud/SCC | Pact JVM | Kết quả |
| --- | --- | --- | --- | --- |
| Current | Current | Current | Current | Baseline |
| Target | Current | Current | Current | Java compatibility |
| Target | Target | Target | Current | Spring/plugin compatibility |
| Target | Target | Target | Target | Full target stack |

Không cần thử mọi tổ hợp có thể. Chọn baseline, từng bước chuyển tiếp và tổ hợp mục tiêu; ghi rõ tổ hợp nào được support.

## 20. Artifact compatibility matrix

Một ma trận tối thiểu cho một lần nâng cấp:

| Artifact producer | Artifact version/format | Reader/consumer | Kiểm tra |
| --- | --- | --- | --- |
| Pact consumer library cũ | Pact cũ | Provider verifier mới | Đọc và verify pact cũ |
| Pact consumer library mới | Pact mới | Provider verifier mới | Đọc và verify pact mới |
| Pact consumer library mới | Pact mới | Provider verifier cũ | Xác định có support hay cần migration |
| SCC plugin cũ | Stub JAR cũ | Stub Runner mới | Resolve và chạy stub |
| SCC plugin mới | Stub JAR mới | Stub Runner mới | Resolve và chạy stub |
| SCC plugin mới | Stub JAR mới | Stub Runner cũ | Kiểm tra compatibility window |
| Broker server mới | Broker API mới | CLI/CI client đã pin | Publish, verify, can-i-deploy |

Ma trận phải phản ánh tool versions thực tế. Không ghi PASS chỉ vì file tồn tại hoặc JAR tải được; cần chạy reader/verifier trên artifact.

## 21. Kiểm tra regression bằng artifact mẫu

Giữ một bộ artifact mẫu được version hóa:

- Pact success interaction;
- Pact error interaction;
- Pact với matching rules;
- Pact message interaction nếu có;
- SCC stub JAR;
- Generated provider test report;
- Schema/contract metadata nếu project dùng.

Mỗi lần nâng cấp:

1. Dùng toolchain mới đọc artifact cũ;
2. Tạo artifact mới bằng toolchain mới;
3. Dùng toolchain mục tiêu đọc artifact mới;
4. So sánh semantics;
5. Chạy provider/consumer regression;
6. Lưu report và digest.

Artifact mẫu không nên chứa dữ liệu production hoặc secrets. Dùng fixture giả lập và giá trị ổn định.

## 22. So sánh artifact trước và sau nâng cấp

So sánh raw file có thể tạo noise vì JSON order, timestamps, generated metadata hoặc file timestamps. Hãy so theo cấu trúc và semantics:

### Pact

- Consumer/provider identity;
- Pact specification version;
- Request method/path/query/headers/body;
- Response status/headers/body;
- Matching rules;
- Generators;
- Provider states;
- Metadata và plugins.

### SCC stub

- Request method/path/query/headers/body matchers;
- Response status/headers/body;
- Priority/ordering nếu có;
- Mapping metadata;
- Artifact coordinates;
- Stub Runner behavior.

### Build metadata

- Source revision;
- Dependency versions;
- Plugin versions;
- Artifact digest;
- Build environment.

Nếu diff chỉ có metadata timestamp thay đổi, có thể không ảnh hưởng behavior. Nếu matching rule đổi từ type matcher sang equality matcher, đây là thay đổi semantics cần review.

## 23. Tách kiểm tra tương thích file với kiểm tra behavior

Hai câu hỏi:

1. Công cụ có đọc/parse được artifact không?
2. Khi chạy artifact đó, kết quả contract có đúng không?

Ví dụ Stub Runner có thể tải JAR và đọc mappings, nhưng request matcher có thể không match URL mà consumer gửi. Tương tự, provider verifier có thể parse Pact JSON nhưng provider interaction vẫn fail.

| Kiểm tra | Chứng minh | Không chứng minh |
| --- | --- | --- |
| JAR resolves | Repository và coordinates hoạt động | Stub response đúng |
| Pact parses | Verifier đọc được cấu trúc | Provider đáp ứng interaction |
| Generated tests compile | Code generation và compile hoạt động | Runtime behavior đúng |
| Provider verification passes | Provider đáp ứng pact được chọn | Mọi consumer/version đều tương thích |
| can-i-deploy allowed | Broker policy và evidence cho target scope cho phép | Production rollout chắc chắn không lỗi |

Mỗi tầng cần evidence riêng.

## 24. Quy trình nâng cấp theo giai đoạn

Một quy trình an toàn:

### Giai đoạn A — baseline

1. Ghi toolchain inventory;
2. Chọn pact và stub artifacts đại diện;
3. Lưu kết quả consumer/provider tests hiện tại;
4. Ghi Broker version, CLI version, selectors và deployment state;
5. Ghi artifact digest và build revision.

### Giai đoạn B — thử nghiệm

1. Tạo branch nâng cấp;
2. Thay một nhóm version có quan hệ trực tiếp;
3. Build và chạy tests;
4. Tạo artifact mới;
5. Kiểm tra artifact cũ bằng reader mới;
6. Kiểm tra artifact mới bằng reader mục tiêu;
7. Chạy regression trên Broker/staging repository.

### Giai đoạn C — rollout

1. Publish toolchain mới lên CI thử nghiệm;
2. Chạy song song với pipeline cũ nếu cần;
3. So sánh artifact và verification results;
4. Chuyển một service/nhóm consumer trước;
5. Theo dõi lỗi parse/verify/stub resolution;
6. Mở rộng sang provider và các service còn lại.

### Giai đoạn D — kết thúc migration

1. Xác nhận không còn build dùng toolchain cũ ngoài support window;
2. Cập nhật version catalog và documentation;
3. Gỡ cấu hình tạm thời;
4. Lưu migration report;
5. Xác nhận rollback path không còn cần hoặc đã được thay thế.

## 25. Dual-run và canary cho toolchain

Với thay đổi rủi ro cao, có thể chạy pipeline cũ và mới song song trên cùng source revision và cùng fixture.

~~~text
Same source revision
       |
       +--> Old toolchain --> old pact/stub/report
       |
       +--> New toolchain --> new pact/stub/report
                              |
                              v
                       Compare semantics
~~~

So sánh:

- Build pass/fail;
- Artifact format;
- Pact specification version;
- Provider verification outcomes;
- Stub mappings behavior;
- Runtime duration và resource usage;
- Broker API responses;
- Exit codes và deployment decisions.

Canary có thể bắt đầu với một consumer/provider không critical hoặc một CI branch. Không dùng canary để bỏ qua kiểm tra compatibility với consumer production.

## 26. CI pipeline cho artifact compatibility

~~~mermaid
flowchart TD
    A["Resolve pinned toolchain"] --> B["Build with target Java/Spring"]
    B --> C["Read previous Pact artifacts"]
    C --> D["Generate new Pact artifacts"]
    D --> E["Verify provider with target verifier"]
    E --> F["Generate SCC tests and stub JAR"]
    F --> G["Run Stub Runner compatibility tests"]
    G --> H["Publish reports and immutable artifacts"]
    H --> I["Check Broker/API and deployment gate"]
    I --> J["Approve staged rollout"]
~~~

CI nên fail khi:

- Artifact không parse được;
- Reader/verifier không hỗ trợ format cần thiết;
- Generated tests không compile/run;
- Provider verification fail;
- Stub Runner không resolve hoặc response không match;
- Broker publish/verification API thất bại;
- Version/digest không khớp build được deploy.

Warning có thể dùng cho thay đổi metadata không ảnh hưởng semantics, nhưng phải được review và ghi rõ. Không chuyển mọi lỗi thành warning để pipeline xanh.

## 27. Bảo đảm tính bất biến và provenance của artifact

Mỗi artifact nên gắn:

- Application/service;
- Source revision;
- Toolchain versions;
- Build ID;
- Artifact coordinates;
- Artifact digest;
- Contract/pact version;
- Thời điểm tạo;
- Test report reference.

Không overwrite pact/stub artifact dưới cùng version nếu nội dung đã thay đổi. Artifact bất biến giúp rollback, cache và audit có thể tin cậy.

Ví dụ metadata:

~~~json
{
  "service": "catalog-service",
  "sourceRevision": "91bc7e0",
  "buildId": "1842",
  "sccPluginVersion": "approved-version",
  "stubCoordinate": "com.acme:catalog-service:5.8.0:stubs",
  "artifactDigest": "sha256:example",
  "verification": "passed"
}
~~~

Các giá trị version trong ví dụ chỉ là minh họa. Dùng version và digest thực tế của build.

## 28. Rollback toolchain và rollback artifact

Rollback toolchain không giống rollback application:

- Rollback toolchain: quay lại Pact/SCC/CLI/plugin version cũ;
- Rollback artifact: dùng lại pact/stub artifact đã phát hành trước;
- Rollback application: deploy lại service binary/container cũ;
- Rollback Broker: khôi phục server/database/configuration theo backup và migration plan.

Một số nâng cấp Broker có database migration không thể downgrade bằng cách chỉ đổi container image. Cần kiểm tra rollback/restore support trước production upgrade.

Nếu toolchain mới đã publish artifact mới, không nhất thiết xóa artifact đó. Có thể giữ cả hai và pin consumer/provider vào artifact version tương thích trong migration window.

## 29. Bảo mật và supply chain khi nâng cấp

Tooling chạy trong CI có quyền truy cập source, artifact repository, Broker token và đôi khi environment secrets. Nâng cấp dependency/plugin cần kiểm tra:

- Artifact đến từ repository tin cậy;
- Dependency/plugin version được pin;
- Checksum/signature theo policy tổ chức;
- Không kéo dependency snapshot không kiểm soát vào release build;
- Broker token có scope tối thiểu;
- Secret không in ra log;
- Maven/Gradle settings không chứa credential commit vào Git;
- Build image và plugin không chạy với quyền dư thừa;
- Dependency vulnerability scan và license policy được áp dụng.

Không tải một CLI binary mới từ nguồn không được phê duyệt chỉ vì nó giải quyết lỗi build. Dùng repository/tool installation path được tổ chức kiểm soát.

## 30. Quan sát sau nâng cấp

Sau rollout, theo dõi:

- Tỷ lệ pact publish thành công;
- Provider verification pass/fail/unknown;
- Thời gian chạy verifier;
- Tỷ lệ Stub Runner resolution failure;
- Build failures liên quan generated tests;
- Broker API errors và latency;
- Consumer deserialization/HTTP integration errors;
- can-i-deploy unknown hoặc denied;
- Artifact repository download failures.

Một lần nâng cấp được coi là ổn định khi pipeline và service consumers hoạt động qua nhiều build/release cycles, không chỉ một lần smoke test.

## 31. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Verifier không parse pact mới | Pact spec feature không được hỗ trợ | Kiểm tra pact specification version và verifier support |
| Pact cũ không verify sau upgrade | Regression reader hoặc matching behavior | Chạy artifact cũ bằng verifier cũ/mới và so report |
| Broker publish trả lỗi API | CLI/server API mismatch hoặc auth | Kiểm tra server/CLI versions, token và endpoint |
| can-i-deploy đổi kết quả bất ngờ | Selector/deployment metadata thay đổi | Kiểm tra versions được chọn và Broker records |
| SCC generated test không compile | Plugin, Spring/JUnit/API incompatibility | Xem generated source và dependency tree |
| Stub JAR tải được nhưng request không match | Mapping semantics hoặc URL khác | Chạy HTTP request qua Stub Runner và xem mismatch |
| Stub Runner không tìm artifact | GAV/classifier/repository sai | Kiểm tra Maven coordinates và metadata |
| Build pass local nhưng fail CI | Java/Maven/plugin hoặc repository khác | So sánh toolchain inventory và build image |
| Artifact cùng version có nội dung khác | Version bị overwrite | Dùng version mới và digest bất biến |
| Provider verify pass nhưng deploy vẫn fail | Deploy artifact khác build đã verify | So sánh participant version và artifact digest |
| Broker mới mất lịch sử | Database migration/restore không đầy đủ | Kiểm tra backup, migration và deployment records |
| Consumer fail sau nâng cấp Jackson | Serialization/deserialization behavior đổi | Chạy wire-format regression với payload đại diện |

## 32. Ví dụ thực hành: nâng cấp Pact verifier

Giả sử consumer CI vừa nâng Pact JVM và bắt đầu tạo pact dùng feature mới. Provider CI vẫn dùng verifier cũ.

### Hiện trạng

~~~text
Consumer library: new
Pact artifact: new specification/features
Provider verifier: old
Pact Broker: unchanged
~~~

Consumer test pass và publish thành công. Provider verification fail trước khi gửi request tới application vì verifier không hỗ trợ feature trong pact.

### Cách xử lý

1. Xác nhận failure xảy ra ở bước parse/interpret pact hay do provider response mismatch;
2. Đọc release notes và compatibility của verifier;
3. Nâng provider verifier trong branch thử nghiệm;
4. Chạy verifier mới trên pact artifacts cũ còn được hỗ trợ;
5. Chạy verifier mới trên pact mới;
6. Publish verification result dưới provider build version mới;
7. Chạy can-i-deploy với consumer/provider versions thực tế;
8. Rollout verifier mới lên provider CI.

Không sửa provider API để khắc phục một lỗi parser của verifier. Phải xác định lớp gây lỗi trước khi thay đổi contract.

## 33. Ví dụ thực hành: nâng SCC plugin và Stub Runner

Giả sử catalog-service nâng Spring Cloud Contract plugin. Provider generated tests pass, stub JAR được publish, nhưng order-service dùng Stub Runner cũ không tìm thấy mapping.

Điều tra theo lớp:

1. Xác nhận stub JAR được tạo và có đúng classifier;
2. Kiểm tra artifact coordinates và Maven metadata;
3. Kiểm tra layout bên trong JAR;
4. Kiểm tra Stub Runner version có hỗ trợ layout/metadata mới;
5. Chạy consumer test với Stub Runner version mục tiêu;
6. Gửi HTTP request và kiểm tra matching behavior;
7. Nếu cần, nâng Stub Runner đồng bộ hoặc giữ artifact format tương thích trong migration window.

Provider generated test pass chỉ chứng minh provider đáp ứng SCC contract. Nó không tự chứng minh consumer có thể tải và chạy stub artifact.

## 34. Acceptance criteria cho một lần nâng cấp

Một lần nâng cấp contract toolchain chỉ nên được đánh dấu hoàn tất khi có bằng chứng:

| Hạng mục | Tiêu chí |
| --- | --- |
| Inventory | Current/target versions được ghi đầy đủ |
| Migration review | Breaking changes và prerequisite đã được xử lý |
| Build | Java/Spring/Maven/Gradle build thành công |
| Pact old artifacts | Verifier mục tiêu đọc và xử lý artifact cũ còn hỗ trợ |
| Pact new artifacts | Verifier mục tiêu đọc và xác minh artifact mới |
| Broker | Publish, verify, selectors và can-i-deploy hoạt động |
| SCC | Generated tests chạy và stub JAR được tạo |
| Stub Runner | Consumer tải và gọi stub artifact thành công |
| Provenance | Version, branch, commit, build và digest được nối đúng |
| Rollback | Có đường quay lại toolchain/artifact trước |
| Security | Credentials và dependency sources tuân theo policy |
| Observability | Có metrics/logs để phát hiện lỗi sau rollout |

Không đánh dấu PASS chỉ vì dependency resolution thành công.

## 35. Checklist trước và sau nâng cấp

### Trước nâng cấp

- [ ] Ghi toolchain inventory và version hiện tại.
- [ ] Xác định mục tiêu và tiêu chí chấp nhận.
- [ ] Đọc release notes/migration guides của từng component.
- [ ] Kiểm tra Java, Spring Boot, Spring Cloud và build tool compatibility.
- [ ] Chọn pact/stub artifacts mẫu bất biến.
- [ ] Ghi Broker server/CLI version và selector policy.
- [ ] Backup Broker database/configuration nếu nâng server.
- [ ] Xác định consumer/provider versions còn được hỗ trợ.
- [ ] Có staging environment và rollback plan.

### Trong nâng cấp

- [ ] Thay đổi theo từng nhóm dependency có quan hệ.
- [ ] Ghim version dependency và plugin.
- [ ] Build bằng Java/Spring target.
- [ ] Kiểm tra đọc artifact cũ.
- [ ] Tạo và kiểm tra artifact mới.
- [ ] Chạy Pact consumer/provider regression.
- [ ] Chạy SCC generated tests.
- [ ] Kiểm tra stub JAR bằng Stub Runner.
- [ ] Kiểm tra Broker publish/verification/can-i-deploy.
- [ ] So sánh artifact semantics trước/sau.

### Sau nâng cấp

- [ ] Publish artifact bất biến với version mới.
- [ ] Ghi provenance và digest.
- [ ] Rollout canary/staged theo service.
- [ ] Theo dõi verification, Broker và stub resolution metrics.
- [ ] Xác nhận deploy đúng artifact đã verify.
- [ ] Cập nhật version catalog và documentation.
- [ ] Đóng migration window và gỡ cấu hình tạm.
- [ ] Lưu report và bằng chứng rollback.

## 36. Bài tập: đánh giá ma trận artifact

Một nhóm chuẩn bị nâng cấp toolchain và có ma trận:

| Artifact | Producer | Reader hiện tại | Reader mục tiêu | Kết quả ban đầu |
| --- | --- | --- | --- | --- |
| Pact JSON cũ | Pact JVM A | Verifier B | Verifier C | Chưa thử |
| Pact JSON mới | Pact JVM C | Verifier B | Verifier C | Verifier B không hỗ trợ một feature |
| SCC stub cũ | Plugin D | Stub Runner E | Stub Runner F | Chưa thử |
| SCC stub mới | Plugin F | Stub Runner E | Stub Runner F | Stub Runner E không resolve metadata |

### Nhiệm vụ A — xác định migration cần thiết

**Đáp án định hướng:** Cần kiểm tra Verifier C đọc được Pact JSON cũ và mới; không nên triển khai consumer Pact JVM C khi provider verifier vẫn là B nếu B không hỗ trợ feature. Cần kiểm tra Stub Runner F đọc được stub cũ và mới; không thể giả định E đọc được metadata mới do plugin F tạo.

### Nhiệm vụ B — xác định artifact cần tái tạo

Tạo pact mới bằng Pact JVM C, giữ pact cũ làm regression input. Build stub mới bằng plugin F và giữ stub cũ để kiểm tra backward consumption. Không ghi đè artifact cũ dưới cùng version.

### Nhiệm vụ C — quyết định rollout

Chạy verifier C và Stub Runner F trong CI staging trước. Khi matrix pass, nâng provider/consumer pipelines theo từng service, sau đó theo dõi Broker và artifact repository.

### Nhiệm vụ D — bằng chứng cần lưu

Lưu tool versions, source revision, artifact digest, compatibility test reports, Broker verification references, stub coordinates và deployment decision. Ghi rõ các tổ hợp cũ đã hết support để không vô tình dùng lại.

## 37. Bài tập: phân biệt lỗi tool với lỗi contract

Provider verification fail. Log cho thấy:

~~~text
Could not parse interaction matching rule
No HTTP request was sent to provider
~~~

Đây là dấu hiệu lỗi ở lớp verifier/artifact compatibility, chưa phải bằng chứng provider API vi phạm contract. Cần kiểm tra pact specification, matching rule và verifier version.

Nếu log cho thấy:

~~~text
Request sent: GET /api/products/SKU-123
Expected status: 200
Actual status: 404
~~~

thì verifier đã chạy interaction và phát hiện behavior mismatch. Lúc này kiểm tra provider state, fixture và application response.

**Bài học:** đọc điểm failure trong pipeline trước khi sửa API hoặc contract. Parser failure và interaction mismatch có cách xử lý khác nhau.

## 38. Tổng kết

**Nâng cấp công cụ contract testing là bài toán tương thích giữa artifact producer, artifact format, reader/verifier và runtime.** Pact consumer library tạo pact; provider verifier đọc và thực thi pact; Pact Broker lưu versions, verification và deployment evidence; SCC plugin tạo generated tests và stub artifacts; Stub Runner tiêu thụ stub trong consumer tests. Mỗi mối quan hệ cần được kiểm tra bằng artifact thật.

~~~text
Inventory current toolchain
          |
          v
Review target versions and migration notes
          |
          v
Keep immutable old Pact/stub artifacts
          |
          v
Build with target toolchain
          |
          v
Read old artifacts + generate new artifacts
          |
          v
Verify provider / run Stub Runner
          |
          v
Check Broker API and compatibility decisions
          |
          v
Roll out in stages and monitor
          |
          v
Record provenance, digest and migration evidence
~~~

Ba nguyên tắc cần nhớ:

1. **Kiểm tra cả hai chiều artifact.** Tool mới phải đọc được artifact cũ còn hỗ trợ; reader/verifier mục tiêu phải đọc được artifact mới.
2. **Phân biệt parse với behavior.** File parse được chưa chứng minh provider pass; stub tải được chưa chứng minh request match.
3. **Giữ version và provenance bất biến.** Nối source revision, toolchain, build, artifact digest và deployment để quyết định release có thể truy nguyên.

Khi có inventory, compatibility matrix, regression artifacts, CI gates và rollback plan, nhóm Java/Spring có thể nâng cấp Pact, Pact Broker, Spring Cloud Contract và Stub Runner có kiểm soát mà vẫn giữ bằng chứng tương thích xuyên suốt vòng đời phát triển và triển khai.
