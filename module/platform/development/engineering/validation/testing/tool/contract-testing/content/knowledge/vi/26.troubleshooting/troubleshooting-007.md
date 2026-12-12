# Xác minh cục bộ thành công nhưng công bố kết quả thất bại

Một tình huống dễ gây nhầm lẫn trong contract testing là provider verification chạy thành công trên máy developer hoặc trong CI, nhưng Pact Broker không ghi nhận kết quả xác minh. Log có thể cho thấy tất cả interactions đều PASS, trong khi bước publish trả về lỗi kết nối, xác thực hoặc metadata. Khi đó, **provider có thể đã đáp ứng hợp đồng trong lần chạy đó, nhưng Broker chưa có bằng chứng verification tương ứng**.

Đây là hai bước khác nhau:

1. **Verify**: lấy Pact, khởi chạy hoặc gọi provider, chạy từng interaction và so sánh request/response hoặc message với contract.
2. **Publish verification result**: gửi kết quả đã xác minh tới Pact Broker, gắn với đúng provider version và Pact/consumer version.

Nếu bước thứ hai thất bại, không nên coi kết quả cục bộ là bằng chứng đã được chia sẻ cho toàn đội hoặc có thể dùng trong compatibility gate. Bài học thuộc chương **Chẩn đoán sự cố** của module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập trung vào cách phân biệt lỗi verify với lỗi publish, kiểm tra provider identity/version, Broker URL, credentials, TLS/network, cấu hình JUnit/Maven/Gradle, đọc log và phục hồi an toàn trong CI/CD.

## 1. Hiểu rõ hai trạng thái: verification và publication

Luồng provider verification có thể hình dung:

```mermaid
flowchart TD
    A[Provider verification starts]
    B[Load Pact interactions]
    C[Prepare provider state]
    D[Call provider and compare interactions]
    E{All interactions pass?}
    F[Build verification result]
    G[Publish result to Pact Broker]
    H{Broker accepts result?}
    I[Verification PASS and result recorded]
    J[Verification FAIL]
    K[Local verification PASS, publication FAIL]
    A --> B --> C --> D --> E
    E -->|No| J
    E -->|Yes| F --> G --> H
    H -->|Yes| I
    H -->|No| K
```

Kết quả ở nhánh cuối có ý nghĩa cụ thể: test runner đã so sánh thành công trong môi trường hiện tại, nhưng Broker không xác nhận đã lưu verification result. Có thể Broker chưa nhận request, đã từ chối request, hoặc đã nhận nhưng client không nhận được response do lỗi mạng. Phải kiểm tra trạng thái lưu trữ trước khi kết luận.

| Verify local | Publish result | Ý nghĩa |
|---|---|---|
| PASS | PASS | Interactions đạt và Broker đã ghi nhận verification result |
| PASS | FAIL | Local evidence có, Broker evidence chưa được xác nhận |
| FAIL | Không chạy/FAIL | Provider chưa đáp ứng một hoặc nhiều interactions |
| Không chạy | PASS cũ | Broker có thể đang hiển thị kết quả từ lần build trước; không đại diện cho code hiện tại |

**Không được suy ra publication thành công chỉ từ dòng “all pact tests passed”.** Hãy tìm log xác nhận publish và kiểm tra result trong Broker bằng đúng provider version/Pact pair.

## 2. Phân biệt publish Pact với publish verification result

Hai thao tác có chiều dữ liệu và mục đích khác nhau:

| Thao tác | Ai thường thực hiện? | Dữ liệu gửi | Mục đích |
|---|---|---|---|
| Publish Pact | Consumer build | Consumer Pact file | Đưa hợp đồng consumer tạo ra lên Broker |
| Publish verification result | Provider verification build | Kết quả verify của provider đối với Pact | Ghi nhận provider version đã đáp ứng hay không đáp ứng Pact |
| Record deployment/release | Deployment pipeline | Participant version và environment | Cho Broker biết version nào đang được triển khai/phát hành |

Lệnh `pact-broker publish` thường dùng để publish Pact files do consumer tạo. Nó **không thay thế** việc provider verifier publish verification result. Provider verification trong Pact JVM có thể publish kết quả thông qua verifier configuration, chẳng hạn bật `pact.verifier.publishResults` và cung cấp provider version.

Tương tự, việc publish stub artifact từ Spring Cloud Contract hoặc chạy generated SCC provider tests không tự tạo Pact verification result trong Pact Broker. Hai hệ sinh thái có thể cùng tồn tại trong một module, nhưng evidence và artifact của chúng cần được phân biệt.

## 3. Triệu chứng và phạm vi lỗi

Các dấu hiệu thường gặp:

- JUnit báo các provider verification invocations đều PASS.
- Log xuất hiện thông báo bắt đầu publish, sau đó là HTTP 401/403, 404, timeout hoặc TLS error.
- Build process kết thúc với exit code khác 0 sau khi test assertions đã PASS.
- Pact Broker không hiển thị verification result mới cho provider version vừa chạy.
- `can-i-deploy` vẫn báo thiếu verification result hoặc dùng kết quả cũ.
- Máy developer publish được, nhưng CI runner không publish được.
- Một số Pact result đã được publish, một số khác thiếu do job bị ngắt giữa chừng.

Trước khi sửa cấu hình, ghi lại bốn dữ kiện: provider name, provider version, Pact/consumer version và Broker URL. Nếu thiếu một trong các dữ kiện đó, rất dễ kiểm tra nhầm một result cũ hoặc một provider khác.

## 4. Kiểm tra provider name và provider version

Broker gắn verification result với participant và version. Một lần verify local có thể PASS nhưng publication không có đủ metadata để Broker xác định kết quả thuộc về phiên bản nào.

Ví dụ:

```text
Provider name:    inventory-service
Provider version: 4f83a21... (immutable commit/build identity)
Consumer name:    checkout-app
Consumer version: b12c7d9...
Broker:           https://pact.example.com
```

Các lỗi cấu hình thường gặp:

- Provider name trong test khác tên participant đã dùng trong Pact/Broker.
- Provider version bị bỏ trống.
- Dùng chuỗi cố định như `local`, `dev` hoặc `latest` cho mọi build.
- Dùng nhầm Maven artifact version của một module thay vì version của provider artifact thực sự được verify.
- Hai build khác nhau publish kết quả dưới cùng một provider version.
- Branch metadata bị đặt nhầm vào version hoặc tag.

### Dùng version bất biến

Provider version nên nhận diện chính xác artifact/commit được xác minh, thường là commit SHA hoặc build identity không tái sử dụng. Không dùng `SNAPSHOT` chung cho mọi commit nếu nhiều build có thể thay đổi nội dung nhưng cùng version. Broker cần phân biệt được provider implementation nào đã tạo ra verification result.

Nếu build xác minh một artifact đã đóng gói, hãy gắn provider version với chính artifact đó. Nếu verify source checkout, bảo đảm commit được ghi nhận trùng với source thực sự được test.

### Branch và build URL là metadata bổ sung

Provider branch giúp Broker hiểu version thuộc nhánh nào khi áp dụng branch-aware selectors. Build URL giúp developer mở đúng job tạo ra kết quả. Chúng không thay thế provider version. Cấu hình branch phải phản ánh nhánh thật của build; không gán một giá trị chung cho mọi nhánh.

Một số phiên bản Pact JVM có property riêng cho provider branch, provider build URL và provider version. Kiểm tra tên property của thư viện đang dùng; không nhầm branch với tag legacy hoặc với application version.

## 5. Bật publish verification result trong Pact JVM

Trong Pact JVM, provider verifier cần được cấu hình để publish result. Một cấu hình phổ biến dùng system properties:

```properties
pact.verifier.publishResults=true
pact.provider.version=4f83a21
pact.provider.branch=main
pact.provider.buildUrl=https://ci.example.com/job/inventory/482
pactbroker.url=https://pact.example.com
```

Các property trên minh họa tên cấu hình phổ biến trong Pact JVM. Tùy phiên bản và cách khởi tạo verifier (JUnit 4/5, Spring integration, Maven/Gradle plugin), cách truyền property và hỗ trợ metadata có thể khác. Điều quan trọng là xác nhận verifier thực sự nhận được `publishResults=true`, provider version và Broker URL trong process chạy test.

Nếu không bật publish results, provider verification có thể chạy hoàn toàn local và không gửi kết quả tới Broker. Đây là trường hợp đặc biệt dễ gây hiểu nhầm vì test xanh nhưng Broker không có record mới.

### JUnit 5 provider test

Một test class có thể có cấu trúc như sau:

```java
@Provider("inventory-service")
@PactBroker
@ExtendWith(PactVerificationInvocationContextProvider.class)
class InventoryProviderPactTest {

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @TestTemplate
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-42 has sufficient stock")
    void stockExists() {
        fixture.prepareStock("SKU-42", 5);
    }
}
```

Đây là skeleton minh họa; imports, target, state handler và cách cấu hình Pact Broker phải theo Pact JVM version của dự án. `@Provider` định danh provider được verify; `@PactBroker` cho biết Pact được lấy từ Broker; provider verification context thực thi từng interaction. Việc có các annotation này chưa chứng minh publish result đã bật.

## 6. Truyền cấu hình qua Maven Surefire

Nếu provider tests chạy qua Maven Surefire, system properties phải đến đúng JVM test fork. Ví dụ:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <systemPropertyVariables>
            <pact.verifier.publishResults>true</pact.verifier.publishResults>
            <pact.provider.version>${env.GIT_COMMIT}</pact.provider.version>
            <pact.provider.branch>${env.GIT_BRANCH}</pact.provider.branch>
            <pact.provider.buildUrl>${env.BUILD_URL}</pact.provider.buildUrl>
            <pactbroker.url>${env.PACT_BROKER_URL}</pactbroker.url>
        </systemPropertyVariables>
    </configuration>
</plugin>
```

Đây là ví dụ Maven; cần xác nhận biến môi trường được CI cung cấp, Maven có interpolate giá trị đúng và Surefire thực sự truyền property tới forked test JVM. Không ghi token trực tiếp vào POM. Credentials có thể được cung cấp qua secret environment variables hoặc cơ chế auth Pact Broker tương ứng.

Một lỗi hay gặp là cấu hình property trong `MAVEN_OPTS` của shell chạy Maven nhưng Surefire fork test JVM không nhận được như kỳ vọng, hoặc profile Maven chứa cấu hình không active trong CI. Hãy kiểm tra property tại test runtime bằng cách log giá trị không nhạy cảm (provider version, branch, Broker host) và xác minh cờ publish đã bật; không log token.

## 7. Truyền cấu hình qua Gradle

Với Gradle, cần chuyển system properties vào test task:

```groovy
tasks.withType(Test).configureEach {
    systemProperty "pact.verifier.publishResults", "true"
    systemProperty "pact.provider.version",
        System.getenv("GIT_COMMIT") ?: "local"
    systemProperty "pact.provider.branch",
        System.getenv("GIT_BRANCH") ?: "local"
    systemProperty "pact.provider.buildUrl",
        System.getenv("BUILD_URL") ?: ""
    systemProperty "pactbroker.url",
        System.getenv("PACT_BROKER_URL") ?: ""
}
```

Đây là cấu hình minh họa cho Groovy Gradle DSL; Kotlin DSL có cú pháp khác. Trong release/CI job, không nên fallback sang chuỗi `local` nếu thiếu `GIT_COMMIT`: hãy fail sớm hoặc lấy commit SHA từ CI environment theo cách chính thức. Giá trị fallback chỉ phù hợp cho local verification không publish.

Đừng giả định mọi task `Test` đều nên publish. Nếu build có unit tests, integration tests và provider Pact tests, chỉ task provider verification cần publish results. Có thể cấu hình task riêng hoặc filter để không vô tình publish metadata từ một test suite không chạy provider verification.

## 8. Kiểm tra Broker URL và nguồn Pact được verify

Provider verifier có thể lấy Pact từ Broker hoặc từ một thư mục/file cục bộ. Hai cách này không mang cùng metadata:

| Nguồn Pact | Điều cần xác nhận |
|---|---|
| Pact Broker | URL Broker, provider/consumer selectors, credentials đọc Pact và consumer version được chọn |
| Pact file cục bộ | File đúng, participant names đúng, và có cách liên kết với Pact/version đã publish nếu muốn gửi result về Broker |

Nếu chạy với `@PactBroker` hoặc Broker source configuration, kiểm tra URL đang trỏ tới đúng Broker instance/environment. Nếu test chạy với `@PactFolder` hoặc local Pact file, đừng giả định rằng việc đọc được file local có nghĩa Broker đã biết đúng Pact version đó. Verification result cần được liên kết với contract đã publish; kiểm tra Broker có Pact tương ứng và verifier có đủ thông tin để ghi nhận result.

### URL sai hoặc bị reverse proxy đổi path

Một Broker có thể được expose sau reverse proxy với base path. Các lỗi thường gặp:

- Dùng URL của UI thay vì Broker API base URL.
- Trỏ nhầm staging Broker khi CI đang dùng production contract.
- Thiếu base path do reverse proxy cấu hình.
- DNS resolve tới một instance khác với instance được xem trên trình duyệt.
- Certificate/TLS termination khác nhau giữa local và CI.

Ghi log host, scheme và base path (không ghi credentials) từ đúng test JVM. Đối chiếu với Broker URL của team và kiểm tra HTTP response body để biết lỗi đến từ Broker, proxy hay gateway.

## 9. Credentials và quyền ghi verification result

Đọc Pact từ Broker và ghi verification result có thể cần quyền khác nhau. Consumer/provider test runner thường cần:

- Quyền đọc các Pact được chọn để verify.
- Quyền publish verification result cho provider participant tương ứng.
- Có thể cần quyền đọc participant/version metadata tùy workflow.

Một token chỉ có quyền đọc có thể tải Pact và chạy verification thành công, nhưng bị từ chối khi gửi result. Đây là nguyên nhân điển hình của **local verification PASS, publication 401/403**.

### Kiểm tra theo HTTP status

| HTTP response | Hướng điều tra |
|---|---|
| 401 Unauthorized | Token thiếu, sai, hết hạn, không được truyền vào test JVM hoặc scheme auth không đúng |
| 403 Forbidden | Token hợp lệ nhưng thiếu quyền publish/write cho participant hoặc endpoint |
| 404 Not Found | Broker URL/base path sai, Pacticipant/Pact version không tồn tại, hoặc proxy route sai |
| 400 Bad Request | Payload/metadata không hợp lệ; xem response body và provider/consumer version |
| 5xx | Broker, proxy hoặc dependency phía server có sự cố |
| Timeout/no response | Network, DNS, firewall, proxy hoặc Broker quá tải; chưa biết server có ghi result hay chưa |

Không suy luận chỉ từ status code nếu proxy có thể trả lỗi riêng. Đọc response body và correlation/request ID nếu Broker cung cấp.

### Cấp quyền tối thiểu

Token dùng trong provider verification CI chỉ nên có quyền cần thiết để đọc Pact và publish verification results cho đúng participant/repository. Không dùng admin token rộng quyền nếu pipeline chỉ cần ghi verification. Lưu token trong secret store của CI, truyền qua environment/system properties được bảo vệ và không in ra log.

Ví dụ property name thường gặp trong Pact JVM:

```properties
pactbroker.auth.token=REDACTED_TOKEN_FROM_SECRET_STORE
```

Một số setup dùng username/password hoặc cơ chế auth khác; cấu hình phụ thuộc Broker và Pact JVM version. Nếu token không đến test fork, việc đặt secret ở shell environment đơn thuần chưa chắc đã đủ; kiểm tra cách build task truyền property.

## 10. TLS, proxy và network: local khác CI

Developer laptop có thể tin certificate nội bộ, dùng VPN hoặc đọc proxy config của máy; CI runner thì không. Provider verification vẫn chạy với Pact đã cache/local nhưng publish request thất bại khi kết nối Broker.

Kiểm tra:

1. DNS của Broker hostname có resolve từ runner không?
2. Runner có route/egress tới Broker port không?
3. Firewall/network policy có cho phép HTTPS outbound không?
4. Java test process có trust CA/certificate chain của Broker không?
5. Proxy environment có được truyền vào forked JVM không?
6. Reverse proxy có giới hạn body size hoặc timeout cho API request không?
7. Broker health và dependency phía server có ổn định trong thời điểm publish không?

Một lỗi `PKIX path building failed` thường liên quan trust chain của Java, không phải Pact mismatch. `UnknownHostException` gợi ý DNS; `Connect timed out` gợi ý network route/firewall hoặc server không phản hồi; HTTP 502/503 có thể đến từ proxy/gateway.

Không tắt TLS verification để làm pipeline xanh. Cài CA phù hợp vào trust store của runner hoặc cấu hình network theo chính sách tổ chức. Không nhúng certificate/private key hoặc token vào repository.

## 11. Kiểm tra provider version và branch metadata được truyền tới đúng JVM

Một lỗi phổ biến là property có trong Maven/Gradle configuration nhưng test process không nhận. Cần kiểm tra tại đúng process chạy Pact provider verification:

```text
provider.name    = inventory-service
provider.version = <commit-sha>
provider.branch  = <actual-branch>
broker.host      = pact.example.com
publish.enabled  = true
build.url        = <CI-job-url>
```

Giá trị trong ví dụ là những metadata không nhạy cảm; không in token/password. Nếu provider version hiển thị rỗng hoặc `local`, sửa wiring của CI variables trước khi publish.

### Branch name có thể khác nhau giữa CI providers

Một số CI đặt branch variable là `GIT_BRANCH`, số khác dùng `BRANCH_NAME`, `CI_COMMIT_REF_NAME` hoặc biến tương đương. Pull request builds có thể trả branch ref đặc biệt hoặc merge ref. Hãy ánh xạ về branch thực theo CI provider và giữ nguyên commit SHA làm version identity.

Đừng lấy chuỗi branch làm provider version nếu nhiều commit trên cùng branch có thể được verify. Branch metadata giúp Broker chọn versions theo nhánh; version cần nhận diện một build cụ thể.

## 12. Xác nhận Pact tương ứng đã có trong Broker

Nếu provider verifier tải Pact từ Broker, kiểm tra:

- Consumer participant name có chính xác không?
- Consumer version đã publish Pact chưa?
- Pact file thuộc provider participant mà test đang verify không?
- Pact version/content trong Broker có đúng với interaction local đã PASS không?
- Provider version được publish có phải commit/artifact hiện tại không?

Một tình huống dễ nhầm: developer chạy local với file Pact mới trong workspace, nhưng consumer build chưa publish file đó lên Broker. Local test PASS chỉ nói provider đáp ứng file local. Nó không chứng minh Broker có Pact version tương ứng hoặc có thể liên kết result với đúng contract revision.

Nếu Broker đang chứa Pact cũ, provider verification có thể lấy nhầm interaction cũ và publish PASS cho consumer version không như mong đợi. Hãy kiểm tra version/branch selectors và timestamp publication, không chỉ kiểm tra tên consumer/provider.

## 13. Phân biệt publish result thất bại với result đã lưu nhưng client timeout

Network timeout sau khi gửi request tạo ra trạng thái không chắc chắn:

1. Provider verifier gửi verification result.
2. Broker có thể đã nhận và lưu result.
3. Response trên đường về bị mất hoặc quá thời gian.
4. Client báo publish failed dù Broker có thể đã ghi nhận.

Do đó, **không retry mù quáng ngay lập tức**. Trước tiên:

- Mở Broker và tìm đúng provider version cùng Pact/consumer version.
- Kiểm tra thời điểm result và build URL.
- Xác nhận result thuộc lần chạy hiện tại, không phải một build trước dùng trùng version.
- Nếu chưa có result, kiểm tra Broker/server logs hoặc request ID nếu có.
- Sau khi xác định trạng thái, chạy lại publish/verification theo quy trình của team.

Provider version bất biến và build URL giúp tránh nhầm kết quả từ build khác. Nếu hai build cùng dùng một version, việc xác định result mới/cũ khó hơn và có thể làm mất ý nghĩa truy vết.

### Tránh chạy lại toàn bộ test khi chỉ cần khôi phục publication

Một số workflow cho phép publish lại result từ verification run, một số yêu cầu chạy verifier lại để tạo request hợp lệ. Không tự dựng JSON result hoặc gọi API nội bộ bằng payload đoán. Dùng cơ chế chính thức của Pact JVM/CI đang sử dụng; nếu cần verify lại, dùng cùng provider artifact/version và cùng Pact set.

## 14. Một số nguyên nhân đặc thù trong JUnit/Maven/Gradle

| Cấu hình | Vấn đề | Cách xử lý |
|---|---|---|
| JUnit 5 | `@PactBroker` tải Pact được nhưng publish chưa bật | Kiểm tra verifier publish flag và provider version |
| JUnit 4 | Rule/runner dùng config riêng | Kiểm tra cách property được đọc bởi đúng runner |
| Maven Surefire | Property đặt ở Maven JVM nhưng không đến forked test JVM | Truyền qua `systemPropertyVariables` hoặc cấu hình fork phù hợp |
| Maven Failsafe | Provider tests chạy ở integration-test phase nhưng config chỉ đặt cho Surefire | Cấu hình đúng plugin/task chạy integration tests |
| Gradle | Property chỉ áp dụng cho `test` nhưng provider tests ở custom task | Cấu hình custom `Test` task tương ứng |
| Multi-module Maven | Module provider không nhận env/property từ root như dự kiến | Kiểm tra effective configuration của module chạy tests |
| CI matrix | Mỗi shard publish cùng provider version nhưng tập Pact khác nhau | Dùng cùng version và đảm bảo result đầy đủ, tránh xung đột |
| Parallel tests | Nhiều process cùng publish một provider version | Tránh ghi đè/metadata mơ hồ; điều phối job hoặc dùng version identity theo artifact |

Không giả định `mvn test` và `mvn verify` luôn chạy cùng provider test task. Kiểm tra phase/lifecycle và report của đúng plugin. Tương tự, Gradle custom task có thể không kế thừa system properties của task `test`.

## 15. Log cần giữ và cách đọc

Để phân biệt verify với publish, CI log nên cho thấy:

```text
[provider] name=inventory-service
[provider] version=4f83a21
[provider] branch=main
[pact] source=broker
[pact] consumer=checkout-app
[pact] consumerVersion=b12c7d9
[verify] interactions=12 passed=12 failed=0
[publish] enabled=true
[publish] broker=https://pact.example.com
[publish] response=...
```

Đây là mẫu log mong muốn, không phải output thực tế. Cần tránh ghi token, password, private headers hoặc payload nhạy cảm. Log response status/body có thể chứa thông tin hệ thống; giữ ở mức phù hợp với chính sách bảo mật.

### Phân loại log

- Không có dòng publish: có thể verifier chưa bật publication hoặc test runner không thực hiện bước publish.
- Dòng publish skipped: kiểm tra cờ publish, thiếu provider version hoặc cấu hình local mode.
- Publish started rồi 401/403: kiểm tra credentials/permission.
- Publish started rồi timeout: kiểm tra network và trạng thái result trong Broker trước retry.
- Publish success nhưng Broker UI chưa thấy: kiểm tra filter/version/branch, refresh hoặc query đúng participant; không kết luận ngay là upload mất.
- Build đỏ sau publish: đọc assertion và lifecycle riêng; có thể test task khác fail sau khi result đã ghi.

## 16. Kiểm tra verification result trong Broker

Sau khi verifier báo publish thành công, hãy kiểm tra Broker theo đúng cặp:

- Provider participant: đúng tên provider.
- Provider version: đúng commit/build vừa xác minh.
- Consumer participant: đúng consumer có Pact được kiểm tra.
- Consumer version/Pact revision: đúng contract được chọn.
- Verification status: PASS hoặc FAIL theo lần chạy.
- Build URL/branch metadata: trỏ tới job và branch hiện tại nếu có cấu hình.

Đừng chỉ tìm theo provider name. Một provider có thể có nhiều versions, nhiều consumer và nhiều Pact revisions. Broker UI có thể lọc theo branch/environment; nếu nhìn sai filter, result mới có thể không xuất hiện trong danh sách đang xem.

### Kết quả mới không có nghĩa deployment đã được record

Verification result và deployment record là hai loại metadata riêng. Publish verification result chỉ cho Broker biết provider version đã verify Pact nào. Để `can-i-deploy` đánh giá trạng thái trong environment, deployment pipeline còn phải record version đã deploy/release theo workflow của tổ chức.

Nếu Broker có verification result nhưng compatibility gate vẫn không đạt, kiểm tra:

1. Provider version được record trong environment có phải version vừa verify không?
2. Consumer version đang deployed có Pact tương ứng không?
3. Branch selectors có chọn đúng consumer/provider versions không?
4. Có Pact mới nào chưa được verify không?
5. Deployment/release records có cập nhật đúng sau deploy không?

Không giải quyết thiếu deployment metadata bằng cách publish lại cùng một verification result.

## 17. Partial publication khi provider verify nhiều Pact

Một provider có thể verify Pact từ nhiều consumers. Nếu job bị ngắt hoặc một request publish lỗi sau khi một số interactions đã hoàn tất, Broker có thể chỉ ghi nhận một phần kết quả.

Ví dụ:

| Consumer | Pact được verify | Local result | Broker result |
|---|---|---|---|
| checkout-app | Pact A | PASS | PASS đã ghi |
| warehouse-app | Pact B | PASS | Chưa có result |
| returns-app | Pact C | PASS | Publish bị timeout |

Không kết luận provider đã có evidence đầy đủ chỉ vì một consumer result xuất hiện. Hãy đối chiếu danh sách Pact mà provider verifier đã chọn với danh sách verification results trong Broker.

### Chia shard có kiểm soát

Nếu provider verification được chia thành nhiều CI jobs:

- Mỗi job phải ghi nhận tập Pact/consumer versions mà nó verify.
- Provider version phải nhận diện đúng artifact được test; không gắn cùng version cho những artifact khác nhau.
- Không để các shard publish kết quả cạnh tranh với metadata không nhất quán.
- Release gate cần chờ tất cả shard bắt buộc và xác nhận không có Pact nào bị bỏ sót.
- Khi một shard retry, dùng đúng provider artifact và Pact set ban đầu.

Nếu nhiều shard verify cùng một provider artifact/version nhưng mỗi shard xử lý một tập Pact khác nhau, có thể dùng cùng provider version khi version thật sự là một artifact identity duy nhất; tuy nhiên cần điều phối để Broker có đủ result và không tạo nhầm lẫn giữa các build. Lưu build URL riêng cho từng job nếu metadata hỗ trợ.

## 18. Không biến lỗi publish thành kết quả PASS giả

Một cách xử lý nguy hiểm là bắt exception khi publish và chỉ log warning để build xanh:

```java
try {
    publishVerificationResult();
} catch (Exception ex) {
    log.warn("Could not publish verification result", ex);
    // Build continues as if Broker had recorded PASS.
}
```

Nếu pipeline dùng Broker làm nguồn compatibility evidence, cách này làm mất bảo đảm: local verification PASS nhưng Broker không biết kết quả. Các consumer/provider teams có thể tiếp tục deploy dựa trên trạng thái cũ hoặc thiếu dữ liệu.

Nên phân loại hai trạng thái riêng:

- **Verification result**: PASS/FAIL theo interactions.
- **Publication result**: PUBLISHED/FAILED/UNKNOWN.

Release gate cần yêu cầu publication thành công hoặc một bước xác nhận độc lập chứng minh Broker đã có đúng record. Nếu publication không bắt buộc cho một tác vụ local exploratory, hãy đánh dấu rõ tác vụ đó là local-only và không dùng nó để cấp phép deploy.

Không sửa Pact hoặc đổi provider version để né lỗi publish. Sửa đúng endpoint, credentials, metadata hoặc network; nếu contract verification thực sự fail, xử lý mismatch theo luồng riêng.

## 19. Quy trình phục hồi từ local PASS, Broker publish FAIL

```mermaid
flowchart TD
    A[Local provider verification PASS]
    B[Check publish flag and test task]
    C{Publish enabled in test JVM?}
    D[Set verifier publish configuration]
    E[Check provider name/version and Broker URL]
    F[Check Pact source/version in Broker]
    G[Check token permission and TLS/network]
    H[Retry or rerun using same artifact/version]
    I[Verify result appears in Broker]
    J[Allow compatibility gate to evaluate]
    A --> B --> C
    C -->|No| D --> E
    C -->|Yes| E
    E --> F --> G --> H --> I --> J
```

Quy trình thao tác:

1. Lưu log local verification và provider artifact identity.
2. Xác nhận publish flag bật trong đúng JVM chạy provider tests.
3. Xác nhận provider name/version, branch, build URL và Broker URL.
4. Kiểm tra Pact đã được publish và provider verifier đang chọn đúng Pact version.
5. Kiểm tra credentials có quyền publish result; xác minh token được truyền tới test process.
6. Kiểm tra DNS/TLS/proxy/firewall từ CI runner.
7. Nếu request timeout, tra Broker trước khi retry để tránh nhầm result đã lưu.
8. Nếu chưa có result, chạy lại cơ chế verifier chính thức với cùng artifact/version/Pact set.
9. Xác nhận result mới trong Broker theo đúng participant/version pair.
10. Chỉ sau đó mới để compatibility/deployment gate đánh giá candidate.

### Ghi lại bằng chứng phục hồi

Một incident record tối thiểu nên có:

```text
Provider: inventory-service
Provider version: 4f83a21
Consumer/Pact: checkout-app / b12c7d9
Local verification: PASS
Publication attempt: HTTP 403
Cause: CI token lacked verification-result write permission
Correction: read + verification publish scope granted to CI identity
Broker confirmation: result visible for the expected pair
```

Đây là mẫu minh họa. Không lưu token hoặc response body chứa secret trong incident record.

## 20. Phân biệt lỗi Pact Broker với Spring Cloud Contract publication

Module này thực hành cả Pact/Pact Broker và Spring Cloud Contract. Cần xác định loại kết quả đang cố publish:

| Kết quả | Đích công bố | Bằng chứng tạo ra |
|---|---|---|
| Consumer Pact | Pact Broker | Consumer contract file và consumer version |
| Provider verification result của Pact | Pact Broker | Kết quả provider verify cho Pact/version pair |
| Spring Cloud Contract stub artifact | Maven-compatible artifact repository | Stub JAR/mappings có coordinates/classifier |
| Spring Cloud Contract generated provider test result | Build/test reporting của provider CI | Test report từ generated tests |

Nếu SCC generated provider tests PASS nhưng upload stub JAR lên Nexus/Artifactory thất bại, đó là lỗi artifact publication, không phải Pact Broker verification result. Ngược lại, nếu Pact JVM provider verification PASS nhưng `pact.verifier.publishResults` chưa bật hoặc Broker từ chối request, đó là lỗi Pact verification-result publication.

Hai lỗi có thể có nguyên nhân hạ tầng giống nhau (credentials, TLS, network), nhưng endpoint, artifact và metadata khác nhau. Chẩn đoán đúng hệ thống đích trước khi sửa.

## 21. Checklist trước khi đóng sự cố

- [ ] Đã phân biệt local verification PASS với Broker publication PASS.
- [ ] Đã xác nhận `pact.verifier.publishResults` được bật trong đúng test JVM.
- [ ] Provider name khớp participant trong Broker.
- [ ] Provider version là identity bất biến của artifact/commit thực sự được test.
- [ ] Branch/build URL metadata phản ánh đúng build nếu được sử dụng.
- [ ] Broker URL/base path trỏ đúng instance và API endpoint.
- [ ] Pact source và consumer/Pact version được chọn đúng.
- [ ] CI token có quyền đọc Pact và publish verification result cần thiết.
- [ ] Token được truyền tới test fork và không xuất hiện trong log.
- [ ] TLS trust, DNS, proxy, firewall và network egress hoạt động từ CI runner.
- [ ] Đã đọc response status/body hoặc request ID khi publish thất bại.
- [ ] Với timeout, đã kiểm tra Broker trước khi retry.
- [ ] Partial results đã được đối chiếu với toàn bộ Pact set bắt buộc.
- [ ] Broker hiển thị result mới cho đúng provider/consumer version pair.
- [ ] Deployment records và `can-i-deploy` được kiểm tra riêng nếu release gate cần.
- [ ] Không coi SCC stub artifact hoặc generated test report là Pact verification result.
- [ ] CI không nuốt lỗi publish rồi đánh dấu pipeline PASS khi Broker evidence là bắt buộc.

**Ghi nhớ:** provider verification PASS chứng minh các interactions đã chạy thành công trong lần test; publish verification result PASS chứng minh Pact Broker đã nhận và gắn kết quả với đúng provider version và Pact. Khi publication thất bại, hãy kiểm tra cờ publish, provider identity/version, nguồn Pact, Broker URL, credentials và network trong đúng test JVM. Xác minh result trong Broker trước khi chạy lại hoặc mở deployment gate. Giữ hai trạng thái tách biệt giúp đội ngũ không nhầm test xanh cục bộ với bằng chứng compatibility đã được chia sẻ.

