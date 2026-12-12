# Lưu báo cáo, log và cấu hình đủ để tái hiện thất bại

Một contract test thất bại chỉ hữu ích khi nhóm xác định được **bản mã đã chạy, interaction đã lỗi và điều kiện cần để chạy lại**. Một dòng log “Pact verification failed” không cho biết test dùng commit nào, Pact revision nào, provider state nào, profile Spring nào hay dependency version nào. Khi CI kết thúc và container bị xóa, thiếu bằng chứng có thể khiến lỗi không thể tái hiện.

Trong Java/Spring với **Pact, Pact Broker và Spring Cloud Contract**, cần lưu một gói bằng chứng liên kết source commit, build ID, application version, toolchain, cấu hình test, contract artifact, test report, verifier log và test data identity. Gói này thường được gọi là **evidence bundle**. Nó cho phép người khác phân loại lỗi, tìm đúng test và tái tạo điều kiện trong môi trường an toàn.

Bài học trình bày cách thu thập báo cáo và log từ Maven/Gradle, ghi lại cấu hình hiệu lực, bảo toàn Pact/SCC revision, lưu thông tin container và provider state, upload bằng chứng kể cả khi CI fail, bảo vệ secrets/PII và viết hướng dẫn chạy lại chính xác. Mục tiêu là nối được chuỗi **source → build → test → contract → verification result → reproduction**.

## 1. Bằng chứng nào cần được lưu?

| Nhóm | Ví dụ | Câu hỏi trả lời |
|---|---|---|
| Source/build identity | Commit SHA, branch, build ID, artifact digest | Mã và artifact nào đã chạy? |
| Toolchain | JDK, Maven/Gradle, Pact JVM, Spring Boot, SCC plugin | Phiên bản công cụ nào đã tạo kết quả? |
| Test report | JUnit XML, Surefire/Failsafe, Gradle XML/HTML | Test nào pass, fail hoặc skip? |
| Runtime log | Spring startup, provider state, request/response, stack trace | Điều gì xảy ra trước khi lỗi xuất hiện? |
| Contract artifact | Pact JSON hoặc SCC contract revision | Kỳ vọng nào được kiểm tra? |
| Verification evidence | Participant versions, interaction, Broker result | Cặp consumer/provider nào đã được xác minh? |
| Configuration | Spring profile, selectors, test mode, feature flags | Test chạy với điều kiện nào? |
| Test data | Synthetic IDs, namespace, random seed, fixed clock | Dữ liệu nào tạo ra tình huống lỗi? |
| Infrastructure | Container image, DB migration, broker topology | Dependency test nào đã chạy? |
| Reproduction recipe | Lệnh, class/method, biến môi trường cần thiết | Người khác chạy lại ra sao? |

**Test report, log và contract artifact là ba thứ khác nhau.** Report ghi kết quả test runner; log ghi sự kiện theo thời gian; Pact/SCC contract ghi kỳ vọng được kiểm tra. Một file Pact không chứng minh provider đã verify; một report không cho biết môi trường nếu thiếu manifest; một dòng console không thay thế được kết quả đã publish lên Broker.

## 2. Evidence bundle theo build

Lưu bằng chứng theo service và build ID, không trộn output của nhiều lần chạy:

~~~text
evidence/
  order-service/
    build-1842/
      manifest.json
      toolchain/
        java-version.txt
        maven-version.txt
        dependency-summary.txt
      reports/
        surefire/
        failsafe/
      logs/
        provider-test.log
        pact-verifier.log
        testcontainers.log
      contracts/
        pact/
          checkout-service-order-service.json
        scc/
          contract-revision.txt
      config/
        test-profile-sanitized.yml
        selectors-sanitized.json
      infrastructure/
        image-digests.txt
        migration-version.txt
      reproduction/
        README.md
        commands.txt
~~~

Đây là cấu trúc minh họa. Consumer build thường lưu Pact output và consumer test report; provider build lưu verifier report, generated test report và provider configuration. Chỉ tạo các mục liên quan tới test thực tế.

### 2.1. Manifest nối các bằng chứng

Mỗi bundle nên có manifest chứa danh tính build và đường dẫn tương đối tới artifact:

~~~json
{
  "service": "order-service",
  "buildId": "1842",
  "applicationVersion": "93a4f2d7-full-commit-sha",
  "branch": "main",
  "artifactDigest": "sha256:example-digest",
  "javaVersion": "21",
  "buildTool": "Maven Wrapper",
  "pactJvmVersion": "pinned-project-version",
  "springBootVersion": "pinned-project-version",
  "testProfile": "contract-test",
  "result": "FAILED",
  "failedTest": "OrderProviderPactTest.verify",
  "evidence": {
    "testReport": "reports/surefire/TEST-OrderProviderPactTest.xml",
    "providerLog": "logs/provider-test.log",
    "verifierLog": "logs/pact-verifier.log",
    "pactArtifact": "contracts/pact/checkout-service-order-service.json",
    "reproduction": "reproduction/README.md"
  }
}
~~~

Giá trị là placeholder. Manifest không chứa token, password, connection string có credential hoặc dữ liệu thật. Đường dẫn tương đối giúp người nhận tải bundle vào thư mục khác vẫn tìm được file.

### 2.2. Version phải nhận diện đúng build

Ghi commit SHA đầy đủ hoặc build ID bất biến, branch riêng và artifact digest nếu có. Không gắn mọi log vào tên mutable như `main`, `latest` hoặc `SNAPSHOT` tái sử dụng. Nếu hai build từ cùng commit có dependency hay cấu hình khác nhau, manifest phải phân biệt build ID và artifact digest.

Pact Broker lưu participant versions và verification results. Manifest CI bổ sung provenance của job; nó không thay thế dữ liệu Broker và không chứng minh kết quả local đã được publish.

## 3. Lưu test report từ Maven và Gradle

Test report cho biết test class/method, thời gian chạy, số lần pass/fail/skip và stack trace.

### 3.1. Maven Surefire và Failsafe

Maven Surefire thường ghi unit/test-phase reports tại:

~~~text
target/surefire-reports/
~~~

Maven Failsafe thường ghi integration-test/verify reports tại:

~~~text
target/failsafe-reports/
~~~

Đường dẫn có thể đổi nếu POM cấu hình output directory riêng. Nếu Pact provider tests chạy trong Surefire, lưu XML và text report. Nếu integration verification chạy trong Failsafe, phải thu thập đúng thư mục đó. Chỉ upload Surefire có thể làm mất bằng chứng của test đã fail ở Failsafe.

XML hữu ích cho CI dashboard và truy vấn test cụ thể; text report hoặc console output bổ sung context. Không chỉ lưu số tổng “Tests run”; cần biết **test nào thất bại và mismatch đầu tiên là gì**.

### 3.2. Gradle

Gradle thường tạo:

~~~text
build/reports/tests/test/
build/test-results/test/
~~~

HTML report thuận tiện cho người đọc; XML phục vụ CI integration. Nếu dự án có nhiều test task hoặc source set, thu thập report của đúng task. Không giả định tất cả report đều nằm trong thư mục test mặc định.

### 3.3. Upload report kể cả khi test fail

Nếu bước upload chỉ chạy khi job thành công, bằng chứng quan trọng nhất sẽ bị bỏ mất. Ví dụ khung GitHub Actions:

~~~yaml
- name: Run tests
  run: ./mvnw -B clean verify

- name: Upload test evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: contract-evidence
    path: |
      target/surefire-reports/
      target/failsafe-reports/
      target/pacts/
      logs/
      evidence/
    if-no-files-found: warn
    retention-days: 14
~~~

Điều chỉnh paths theo dự án và pin action theo policy repository. `always()` giúp bước upload được xét ngay cả khi test fail, nhưng job vẫn phải giữ trạng thái thất bại để branch protection hoạt động. Upload artifact không phải cách làm xanh pipeline.

Nếu process bị kill trước khi flush log, report có thể chưa tồn tại. Lưu console output và runner diagnostics; ghi rõ report thiếu vì timeout/process termination thay vì tạo file giả.

## 4. Ghi log có thể điều tra

Log provider verification nên có các mốc:

1. Bắt đầu build/test và application version.
2. Provider participant, Broker source và selectors đã chọn; không in token.
3. Pact revision và interaction được xử lý.
4. Provider state bắt đầu và hoàn tất.
5. HTTP target/port hoặc message provider method được thiết lập.
6. Request và response status/header/body đã redacted.
7. Matching result và mismatch path.
8. Verification result được publish hay chưa.
9. Test teardown và resource cleanup.

### 4.1. Dùng correlation ID theo build

Mỗi log line quan trọng nên có build ID hoặc test run ID. Request/response có thể dùng correlation ID synthetic để nối log consumer, provider và fake dependency. Không dùng một ID cố định cho nhiều job song song.

Ví dụ:

~~~text
2026-12-12T10:15:02Z build=1842 testRun=ct-1842
  provider=order-service version=93a4... branch=main
  interaction="a request for a paid order"
  state="order TEST-ORD-42 is paid"

2026-12-12T10:15:03Z build=1842 testRun=ct-1842
  request.method=GET
  request.path=/v1/orders/TEST-ORD-42
  response.status=200
  response.contentType=application/json

2026-12-12T10:15:03Z build=1842 testRun=ct-1842
  verification=FAILED
  mismatch=$.body.totalCents
  expected=integer
  actual=string
~~~

Chỉ log field cần thiết để giải thích mismatch. Dùng synthetic fixtures và redaction; không dump nguyên response chứa dữ liệu thật vào CI log.

### 4.2. Chọn log level

| Level | Dùng cho | Tránh |
|---|---|---|
| ERROR | Mismatch, exception, không publish được result | Chỉ ghi “test failed” |
| WARN | Retry, cleanup chưa hoàn tất, cấu hình thiếu | Cảnh báo lặp không actionable |
| INFO | Build/version, interaction, provider state, summary | In payload đầy đủ mỗi request |
| DEBUG | Matcher details, request mapping, dependency diagnostics | Bật toàn cục thường xuyên |
| TRACE | Chi tiết nội bộ sâu khi điều tra có kiểm soát | Lưu lâu hoặc chia sẻ rộng không lọc |

Có thể bật DEBUG/TRACE trong một rerun có kiểm soát. Không bật mặc định cho mọi job nếu log có thể chứa request headers hoặc body nhạy cảm.

## 5. Bảo toàn Pact artifact và verification evidence

Khi consumer/provider interaction fail, giữ đúng Pact file được dùng trong lần verification đó. Metadata hữu ích:

- Consumer/provider participant và application versions.
- Pact content revision/version hoặc identifier từ Broker.
- Consumer branch và provider branch nếu workflow dùng branch metadata.
- Interaction description và provider state.
- Pact Specification version.
- Matching rules và plugin/content type liên quan.
- Broker source/selector hoặc tham chiếu revision, không chứa credentials.
- Verification result và thời điểm publish.
- Mismatch path, expected và actual đã được redacted.

**Không sửa Pact JSON sau khi lấy từ Broker để làm test pass.** Nếu cần bản chia sẻ đã loại dữ liệu nhạy cảm, sửa nguồn fixture rồi tạo Pact mới. Bản artifact gốc cần được bảo vệ theo quyền truy cập phù hợp; biến đổi nó sẽ làm mất liên hệ giữa nội dung đã verify và nội dung Broker lưu.

### 5.1. Consumer output

Pact JVM thường được cấu hình để ghi Pact files vào thư mục build, ví dụ Maven `target/pacts/` hoặc Gradle `build/pacts/`. Xác nhận output path thực tế. Không publish file cũ từ cache hoặc một thư mục rỗng.

Nếu consumer test fail, có thể giữ Pact output để debug nhưng phải ghi rõ nó không được publish làm contract chính thức nếu policy yêu cầu test pass.

### 5.2. Provider verification

Một job có thể verify nhiều pact. Lưu summary theo từng consumer/pact/interaction, không chỉ kết quả tổng. Nếu interaction A pass và B fail, report phải chỉ ra đúng cặp nào.

Nếu matching pass nhưng Broker publication fail do network/token, ghi riêng hai kết quả: **matching result** và **publication result**. Không tuyên bố Broker đã ghi nhận verification khi chỉ có local report.

## 6. Ghi lại cấu hình đủ để tái hiện

Lỗi có thể chỉ xuất hiện với một tổ hợp Spring profile, timezone, locale, feature flag, migration, broker version hoặc selector. Cấu hình cần được ghi theo cách an toàn.

### 6.1. Toolchain và dependency

Lưu:

- JDK vendor/version và Java runtime.
- Maven Wrapper hoặc Gradle Wrapper version.
- Spring Boot và Spring Cloud Contract version.
- Pact JVM modules/version và Pact Specification version nếu biết.
- JUnit/Test engine, Surefire/Failsafe hoặc Gradle test plugin.
- Testcontainers version và container image tags/digests.
- Dependency lockfile hoặc dependency summary.
- OS/architecture nếu có ảnh hưởng.

Với Maven, lưu output của `./mvnw -version` và dependency summary đã lọc phù hợp. Với Gradle, lưu wrapper version và dependency lock/report. Cần biết chính xác dependency đã resolve; chỉ ghi version khai báo trong POM chưa chắc đủ nếu có transitive conflict.

### 6.2. Cấu hình ứng dụng và test

Ghi các giá trị không nhạy cảm có thể ảnh hưởng hành vi:

- Spring profile active.
- Web stack và test mode: MockMvc, WebTestClient, HTTP target hoặc message target.
- Provider base URL/port của test instance.
- Feature flags và config switches liên quan.
- Locale, timezone và clock strategy.
- Random seed nếu test dùng dữ liệu ngẫu nhiên.
- Database engine/version, migration revision và isolation strategy.
- Broker type/version, topic/queue namespace nếu test transport.
- Pact Broker selectors, pending/WIP options và provider branch.
- Provider state names/parameters.
- Timeout, retry và concurrency settings.

Không dump toàn bộ Spring Environment hoặc Actuator /env vào artifact. Nguồn đó có thể chứa password, token, endpoint nội bộ hoặc secret. Tạo **sanitized configuration snapshot** chỉ từ allowlist property cần thiết.

### 6.3. Cấu hình hiệu lực và nguồn override

File application-contract-test.yml không đủ nếu CI override bằng environment variables hoặc command-line properties. Nên ghi profile/file cấu hình được nạp, property liên quan sau khi resolve, nguồn override và giá trị động như random port/container endpoint.

Ví dụ snapshot:

~~~yaml
spring:
  profiles:
    active: contract-test

contractTest:
  targetMode: HTTP_RANDOM_PORT
  database:
    engine: PostgreSQL
    image: postgres:16-alpine
    migrationRevision: V42
  clock:
    mode: FIXED
    instant: "2026-12-12T10:00:00Z"
  data:
    namespace: "ct-order-1842"
  broker:
    mode: DISABLED
~~~

Đây là cấu hình minh họa. Không đưa URL có username/password, secret hoặc dữ liệu production vào snapshot.

## 7. Lưu hạ tầng ephemeral và test data identity

Provider verification có thể dùng Testcontainers, database schema tạm, Kafka topic riêng hoặc WireMock. Khi container bị xóa, metadata giúp người khác dựng lại cùng loại dependency.

| Thành phần | Bằng chứng |
|---|---|
| PostgreSQL/MySQL | Image tag/digest, engine version, migration revision |
| Kafka/RabbitMQ | Broker image/version, topic/queue namespace, consumer group |
| Redis | Image/version, key prefix, cấu hình liên quan |
| WireMock/fake HTTP | Mapping revision, port động, request journal summary |
| Test data | Synthetic IDs, namespace, seed, provider state |
| Clock | Fixed instant/timezone hoặc clock mode |
| Docker/Testcontainers | Runtime version, image digest, container logs đã lọc |

Không cần lưu mọi dòng log của mọi container cho mọi build. Khi test fail, giữ log dependency liên quan; với job pass có thể dùng retention ngắn hơn.

### 7.1. Test data tái tạo được

Nếu provider state tạo order, manifest ghi state name và synthetic identifier, ví dụ `order TEST-ORD-42 is paid`. Nếu dữ liệu được sinh ngẫu nhiên, lưu seed và version của data builder. Không dùng ID cố định trong database dùng chung nếu job khác có thể sửa bản ghi đó.

Dùng namespace theo build/test run và ghi namespace vào bundle. Không cần lưu dữ liệu khách hàng thật để mô phỏng schema hoặc business state.

### 7.2. Không ghi production credentials

Tái hiện thất bại không có nghĩa dùng lại credential production. Hãy dùng database/container riêng, test account, broker namespace, fake credentials và Pact Broker token quyền tối thiểu khi cần. Trong README, chỉ ghi tên biến cần có và cách lấy từ secret store, không ghi giá trị.

## 8. Tái hiện Pact consumer failure

Consumer Pact test thường chạy độc lập với provider thật. Lưu commit/version consumer, JDK/build tool, Pact JVM/JUnit version, test class/method, pact method, mock server configuration, output directory, test data/seed, profile, report và command.

Ví dụ Maven:

~~~bash
./mvnw -B -Dtest=OrderClientPactTest test
~~~

Ví dụ Gradle:

~~~bash
./gradlew test --tests "com.acme.checkout.OrderClientPactTest"
~~~

Tên class/package phải lấy từ report của build fail. Checkout đúng commit, dùng wrapper của repository và dependency lock/versions đã lưu. Nếu test phụ thuộc timezone hoặc clock, đặt cùng cấu hình.

Sau rerun, so sánh Pact JSON mới với artifact của lần fail. Nếu khác, kiểm tra fixture, matcher, dependency, locale/timezone và commit. Không chỉnh tay Pact file để làm hai bản giống nhau; tìm nguồn tạo khác biệt.

## 9. Tái hiện provider verification failure

Provider verification cần thêm thông tin vì nó chạy implementation thật và có thể tải Pact từ Broker. Lưu provider commit/version và artifact digest, participant names, pact revision, provider branch, consumer selectors, provider states, HTTP/message target, profile, fixture, mismatch details và publication status.

Ví dụ Maven:

~~~bash
./mvnw -B -Dtest=OrderProviderPactTest test
~~~

Nếu provider test lấy pact từ Broker, rerun có thể chọn pact mới nhất thay vì revision cũ. Để tái hiện chính xác, xác định **pact revision đã được dùng trong lần fail**. Có thể lưu Pact artifact đã tải cùng metadata Broker theo policy, hoặc dùng selector/version cụ thể nếu tooling hỗ trợ. Không dùng selector “latest” khi điều tra một lỗi lịch sử.

### 9.1. Phân loại lỗi provider

| Lớp | Dấu hiệu |
|---|---|
| Pact fetch | Broker/network/authentication/selector; chưa có interaction để verify |
| Provider startup | Spring context, profile, database hoặc bean lỗi |
| Provider state | Fixture không chuẩn bị được điều kiện |
| Request execution | Target, port, endpoint hoặc transport lỗi |
| Matching | Status/header/body/metadata không khớp |
| Publish result | Matching đã chạy nhưng Broker không nhận kết quả |

Báo cáo cần chỉ ra bước cuối cùng thành công và bước đầu tiên thất bại. Không gộp mọi trường hợp thành “Pact failed”.

## 10. Tái hiện Spring Cloud Contract failure

SCC provider build có thể tạo generated tests từ Groovy/YAML contract. Để tái hiện, giữ contract source revision hoặc dependency coordinates/version, SCC Maven/Gradle plugin version, Spring Boot/Cloud alignment, test framework/test mode, base class, generated test source hoặc thông tin để sinh lại, Surefire/Failsafe report và stub mapping output nếu liên quan.

Ví dụ:

~~~bash
./mvnw -B clean verify
~~~

Nếu cần debug một generated test, lấy class/method từ report và chạy theo cấu hình Surefire phù hợp. Tránh chỉnh generated source; sửa contract hoặc base class rồi sinh lại. Lưu contract revision và plugin version để biết code được tạo từ đầu vào nào.

### 10.1. Consumer Stub Runner failure

Nếu consumer không resolve được stub, ghi stub coordinates (groupId, artifactId, version, classifier), repository/mode, Stub Runner version và resolve log. Không lưu repository password/token. Pin stub version khi tái hiện; tránh version động. Ghi checksum/artifact metadata nếu repository hỗ trợ.

## 11. README tái hiện thất bại

README trong evidence bundle nên trả lời:

1. Failure summary: test class/method, interaction và mismatch đầu tiên.
2. Build identity: service, commit, application version, branch, build ID.
3. Toolchain: JDK, Maven/Gradle, Pact/SCC/JUnit versions.
4. Required configuration: profile, timezone, selectors, test mode, container images.
5. Required secrets: chỉ tên biến và cách lấy qua secret store.
6. Exact command: lệnh đã chạy và cách chạy test riêng.
7. Expected outcome: lỗi mong đợi và artifact/log cần đối chiếu.
8. Evidence map: report, log, Pact/contract và manifest ở đâu.
9. Limitations: Broker revision hoặc dependency nào không còn khả dụng.

Ví dụ:

~~~text
Service: order-service
Commit: full SHA is recorded in manifest
Build: 1842
Test: OrderProviderPactTest.verify
Interaction: a request for a paid order
Failure: $.body.totalCents expected integer, actual string

Toolchain:
  JDK: 21
  Build: Maven Wrapper version recorded in toolchain/
  Profile: contract-test
  Database: PostgreSQL image recorded in manifest

Reproduce:
  1. Checkout the recorded commit.
  2. Use the repository Maven Wrapper.
  3. Obtain test-only Broker read credentials from the approved secret store if needed.
  4. Run the command in commands.txt.
  5. Compare the new report with reports/surefire/.

Secrets: no secret values are stored in this bundle.
~~~

README phải mô tả đúng những gì đã chạy. Nếu Broker revision đã bị dọn theo retention hoặc dependency không còn truy cập, ghi rõ giới hạn; đừng tuyên bố tái hiện đầy đủ khi đầu vào đã mất.

## 12. Upload evidence kể cả khi CI thất bại

~~~mermaid
flowchart TD
  A["Checkout + record build identity"] --> B["Run consumer/provider tests"]
  B --> C{"Test result"}
  C -->|"Pass"| D["Collect reports, logs, contracts"]
  C -->|"Fail"| E["Collect partial reports, logs, contracts"]
  D --> F["Sanitize + write manifest"]
  E --> F
  F --> G["Upload evidence artifact"]
  G --> H{"Contract gate"}
  H -->|"Pass"| I["Continue release policy"]
  H -->|"Fail"| J["Keep job failed; create actionable report"]
~~~

Upload evidence và quyết định pass/fail là hai việc riêng. Bước thu thập nên chạy bất kể test outcome; sau đó job vẫn giữ exit status phù hợp. Nếu artifact upload thất bại, báo rõ việc mất bằng chứng và giữ nguyên lỗi gốc của test.

Nếu runner bị kill hoặc timeout, report XML có thể chưa được tạo. Thu thập console log và runner diagnostics; ghi trong manifest rằng report thiếu vì process bị dừng trước khi flush.

## 13. Redaction, quyền truy cập và retention

Evidence bundle có thể chứa source path nội bộ, payload, stack trace, endpoint test và fixture. Nó cần chính sách truy cập phù hợp.

Không đưa vào bundle:

- Pact Broker token, password, private key hoặc client secret.
- Authorization header thật, cookie hoặc session ID.
- PII và giao dịch production.
- Database URL có username/password.
- Nội dung email/SMS riêng tư.
- Cloud credentials hoặc signed URL còn hiệu lực.
- Toàn bộ environment dump chưa lọc.

Dùng allowlist để ghi property cần thiết. Nếu log gốc có thể chứa secret, không upload trước khi lọc an toàn. Redaction không được xóa mất bằng chứng quan trọng: nếu mismatch là Content-Type, giữ media type; nếu mismatch là JSON field type, giữ field và kiểu synthetic; nếu lỗi liên quan Authorization scheme, có thể ghi scheme và sự hiện diện của header nhưng che credential.

Retention phụ thuộc nhu cầu điều tra và chính sách dữ liệu:

| Artifact | Chính sách tham khảo |
|---|---|
| Report/log build pass | Thời hạn ngắn |
| Evidence bundle build fail | Giữ lâu hơn trong thời gian ticket được xử lý |
| Pact đã publish | Theo governance/retention của Broker |
| Source/build provenance | Theo chính sách release/audit |
| Secret | Không lưu trong bundle |
| Container logs | Giữ khi cần hoặc khi suite fail |

Không có một số ngày phù hợp mọi tổ chức. Cân bằng khả năng điều tra, chi phí lưu trữ, quyền truy cập và chính sách dữ liệu.

## 14. Tái hiện trong môi trường an toàn

Quy trình tái hiện:

1. Checkout đúng commit/build source.
2. Dùng JDK và Maven/Gradle Wrapper đã ghi.
3. Khôi phục dependency và contract revision theo version đã pin.
4. Dùng profile test và synthetic fixture.
5. Khởi động database/broker/container riêng hoặc fake services.
6. Dùng test-only credentials nếu cần truy cập Pact Broker.
7. Chạy đúng test class/method và provider state.
8. So sánh report, mismatch path và log đã redacted.
9. Ghi nhận nếu kết quả khác do dependency hoặc Broker history đã thay đổi.

Không lấy database dump production, token production hoặc endpoint production để tái hiện. Nếu lỗi chỉ xuất hiện ở production do cấu hình, tạo cấu hình test đại diện đã được phê duyệt và loại bỏ secrets; nếu không thể mô phỏng, ghi rõ giới hạn.

## 15. Phân loại thất bại trước khi gửi ticket

| Loại lỗi | Dấu hiệu | Bằng chứng cần đính kèm |
|---|---|---|
| Consumer behavior | Client gửi sai method/path/header hoặc deserialize sai | Consumer report, Pact file, client log |
| Contract mismatch | Provider response khác status/header/body/metadata | Pact revision, verifier mismatch, provider version |
| Provider state | Fixture/setup không tạo được dữ liệu | State name/parameters, setup log, DB/container log |
| Environment/config | Profile, timezone, feature flag, endpoint khác | Sanitized config snapshot, toolchain |
| Dependency/toolchain | JDK, plugin, library hoặc generated code khác | Wrapper version, dependency lock/tree |
| Infrastructure | Broker, DB, Kafka, Docker hoặc fake server không sẵn sàng | Container logs, health/startup timestamps |
| Broker publication | Test pass/fail nhưng result không được publish | CLI output, Broker response, version metadata |
| Non-determinism | Cùng commit lúc pass lúc fail | Seed, namespace, timestamps, parallel job IDs |
| Artifact provenance | Test chạy binary nhưng report gắn version khác | Commit, digest, build manifest |

Ticket tốt nêu một nguyên nhân đã xác định hoặc một giả thuyết có bằng chứng. Nếu chưa biết nguyên nhân, ghi bước cuối cùng thành công và bước đầu tiên thất bại.

## 16. Ví dụ điều tra mismatch totalCents

~~~text
Consumer: checkout-service
Consumer version: C102
Provider: order-service
Provider version: P204
Interaction: a request for a paid order
Provider state: order TEST-ORD-42 is paid

Mismatch:
  path: $.body.totalCents
  expected: integer
  actual: string
~~~

Evidence bundle cần Pact JSON đúng revision C102, provider report/log, commit SHA và digest P204, provider state setup log, test profile, JDK/dependency versions, migration version nếu endpoint đọc DB, cùng lệnh tái hiện.

Nếu DTO dùng String cho totalCents thay vì kiểu số, sửa DTO/mapper để JSON trả number, chạy lại test và publish verification result mới với provider version mới. Không sửa Pact matcher từ integer thành string nếu consumer cần số để tính toán.

## 17. Ví dụ lỗi CI do timezone

Consumer test tạo timestamp và exact-match giá trị mẫu. Local dùng UTC, CI dùng timezone khác nên assertion hoặc Pact output thay đổi.

Bằng chứng cần OS/runner image, Java timezone/locale, clock strategy, timestamp synthetic, Pact artifact, test report và lệnh tái hiện. Cách khắc phục có thể inject fixed Clock, chuẩn hóa UTC và dùng matcher theo format nếu consumer không cần timestamp tuyệt đối. Không sửa Pact file thủ công để thay timestamp.

## 18. Ví dụ publish Pact thành công nhưng provider result thiếu

Consumer pipeline publish Pact C102 thành công. Provider CI chạy verification nhưng Broker không có result mới vì token thiếu quyền.

Ghi hai kết quả riêng:

~~~text
Consumer Pact publication:
  result = SUCCESS
  consumer version = C102

Provider matching:
  result = SUCCESS
  provider version = P204

Provider verification publication:
  result = FAILED
  reason = Broker authorization denied
~~~

Không kết luận Broker đã ghi nhận P204 tương thích chỉ vì local provider test pass. Sửa quyền token/participant, publish result bằng đúng provider version đã chạy test và xác nhận Broker nhận kết quả. Không đưa token vào evidence bundle.

## 19. Checklist evidence bundle cho Pact/SCC CI

### Build và provenance
- [ ] Service, full commit SHA, branch, build ID và application version được ghi.
- [ ] Artifact digest/checksum có nếu đã build JAR/container.
- [ ] JDK, Maven/Gradle Wrapper và runner image được ghi.
- [ ] Pact JVM, JUnit, Spring Boot/Cloud và SCC plugin versions được ghi.
- [ ] Dependency lock/report đủ để biết version đã resolve.

### Test và contract
- [ ] JUnit XML, Surefire/Failsafe hoặc Gradle reports được lưu.
- [ ] Log có interaction, provider state và mismatch cụ thể.
- [ ] Pact artifact hoặc SCC contract revision đúng với lần chạy được lưu/tham chiếu.
- [ ] Verification result được phân biệt với publication status.
- [ ] Generated SCC test/stub output được giữ khi liên quan.
- [ ] Test data, namespace, seed, clock và provider state có thể tái tạo.

### Configuration và infrastructure
- [ ] Spring profile, test mode, selectors và feature flags liên quan được ghi.
- [ ] Property snapshot đã lọc secrets.
- [ ] DB/broker/container version và image digest được ghi khi được dùng.
- [ ] Migration revision, topic/queue namespace hoặc fake mapping được ghi khi cần.
- [ ] Endpoint và port động được lưu dưới dạng thông tin test an toàn.

### Reproduction và bảo mật
- [ ] README có test class/method và exact command.
- [ ] Hướng dẫn chỉ dùng synthetic data và test credentials.
- [ ] Token, password, PII và production payload không nằm trong bundle.
- [ ] Artifact được upload kể cả khi test fail.
- [ ] Retention/access policy phù hợp.
- [ ] Bằng chứng thiếu được ghi rõ; không tuyên bố tái hiện đầy đủ khi thiếu input.

## 20. Tài liệu tham khảo theo công cụ

- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Gradle test reporting](https://docs.gradle.org/current/userguide/java_testing.html)
- [Pact JVM consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact JVM provider JUnit 5](https://docs.pact.io/implementation_guides/jvm/provider/junit5)
- [Pact Broker provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Spring Cloud Contract producer](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Testcontainers for Java](https://java.testcontainers.org/)

Tên property và cấu hình cụ thể phụ thuộc Pact JVM, Pact Broker CLI, Spring Cloud Contract, Maven/Gradle và CI provider. Khóa toolchain và ghi phiên bản thực tế của build; không dựa vào tài liệu của release khác mà không kiểm tra.

**Kết luận:** Muốn tái hiện một contract test failure, cần giữ mối liên hệ giữa **source/build identity, test report, log, contract revision, cấu hình và test data**. Consumer pipeline lưu Pact artifact cùng version/branch; provider pipeline lưu verifier report, provider state và publication result; cả hai ghi toolchain và cấu hình đã lọc secrets. Upload evidence ngay cả khi test fail, cung cấp lệnh chạy lại chính xác và dùng synthetic data trong môi trường cô lập. Khi có đủ bằng chứng, nhóm có thể phân biệt mismatch thật với lỗi môi trường, xác định đúng phiên bản gây lỗi và tái tạo kết quả mà không dựa vào production data hoặc phỏng đoán.

