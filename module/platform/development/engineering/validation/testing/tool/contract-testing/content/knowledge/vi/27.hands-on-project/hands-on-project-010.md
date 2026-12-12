# Tích hợp kiểm tra trước triển khai vào pipeline thử nghiệm

Một pipeline có thể chạy unit tests, build thành công và vẫn triển khai một phiên bản service làm hỏng tích hợp với service khác. Lý do là kiểm thử riêng lẻ chỉ chứng minh một thành phần hoạt động theo test của chính nó; nó không tự chứng minh consumer và provider đang dùng những hợp đồng tương thích ở thời điểm rollout.

Bài thực hành này xây dựng một cổng kiểm tra trước triển khai cho hệ thống Java/Spring sử dụng Pact, Pact Broker và Spring Cloud Contract. Pipeline sẽ thu thập contract từ consumer, xác minh provider candidate, chạy consumer tests với stub version được ghim và đánh giá compatibility trước khi cho phép deploy. Kết quả phải gắn với đúng commit, artifact version và environment.

**Pre-deployment contract gate là một quyết định dựa trên bằng chứng đã được publish và liên kết với phiên bản sắp triển khai.** Nó không thay thế unit, integration, security hay smoke tests; nó bổ sung một lớp kiểm tra compatibility giữa các service.

Bài học thuộc chương **Thực hành tổng hợp**, trong phạm vi kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bạn sẽ đi từ thiết kế pipeline, cấu hình version/provenance, tích hợp các lệnh kiểm tra, xử lý trạng thái thiếu evidence, đến cập nhật deployment record sau khi triển khai thành công.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Phân biệt test stage với pre-deployment compatibility gate.
2. Xác định consumer/provider versions cần được kiểm tra trước rollout.
3. Thiết kế pipeline tạo và publish Pact từ consumer build.
4. Chạy provider verification và publish kết quả theo đúng provider version.
5. Dùng Pact Broker compatibility checks để đánh giá candidate với các phiên bản đang deployed trong environment đích.
6. Tích hợp Spring Cloud Contract generated tests và Stub Runner tests vào CI.
7. Ghim stub artifact và tránh dynamic latest trong release evidence.
8. Xử lý missing verification, skipped tests, pending/WIP pacts và stale deployment records.
9. Bảo vệ credentials và cô lập test data/resources.
10. Ghi nhận deployment chỉ sau khi rollout thực sự thành công.
11. Tạo pipeline có log, artifact và quyết định gate có thể audit.
12. Xử lý rollback và cập nhật lại trạng thái deployment.

## 2. Kịch bản thực hành

Giả sử có hai service:

- **order-service** là consumer, gọi API catalog để lấy thông tin sản phẩm trước khi tạo đơn.
- **catalog-service** là provider, cung cấp API sản phẩm.
- Cả hai được phát triển và deploy độc lập.
- Consumer tạo Pact trong test; Pact được publish lên Pact Broker.
- Provider pipeline xác minh các Pact được chọn bằng implementation thật.
- Trước khi deploy provider candidate, pipeline hỏi Broker xem candidate có tương thích với các consumer versions đang chạy trong production hay không.

Với Spring Cloud Contract, provider cũng có thể publish stub artifact để consumer chạy Stub Runner tests. Generated provider tests xác minh implementation provider theo contract DSL. Các evidence này được tích hợp vào pipeline nhưng cơ chế chọn version và deployment compatibility khác Pact Broker.

~~~mermaid
flowchart TD
    C["Consumer build: order-service"]
    P["Pact consumer tests"]
    B["Publish Pact to Pact Broker"]
    V["Provider build: catalog-service"]
    G["Provider verification"]
    R["Publish verification result"]
    Q["Pre-deployment compatibility gate"]
    D{"Can deploy?"}
    X["Block deployment and report"]
    U["Deploy candidate"]
    E["Record actual deployment"]

    C --> P --> B
    V --> G --> R
    B --> G
    R --> Q
    Q --> D
    D -->|"No"| X
    D -->|"Yes"| U --> E
~~~

Điểm cốt yếu là pipeline phải xác minh **đúng provider candidate version** với các Pact liên quan, rồi đánh giá candidate đó với trạng thái deployment thực tế của environment đích.

## 3. Phân biệt bốn loại kiểm tra

Không nên gộp mọi kết quả thành một nhãn “tests passed”.

| Loại kiểm tra | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Unit test | Logic nhỏ có đúng không? | Tính giá, validate input |
| Component/integration test | Service hoạt động với dependency test ra sao? | Spring context, database, broker |
| Contract verification | Provider có đáp ứng interactions đã được consumer mô tả không? | Pact provider verification, SCC generated tests |
| Pre-deployment compatibility gate | Candidate có tương thích với các phiên bản đang chạy ở environment đích không? | Pact Broker can-i-deploy |

Contract verification có thể PASS mà pre-deployment gate vẫn FAIL. Ví dụ provider candidate đã verify với Pact mới của consumer, nhưng production vẫn có một consumer cũ yêu cầu field hoặc status behavior khác. Ngược lại, pipeline có thể không có đủ verification records để đưa ra kết luận dù test source có vẻ đúng.

**Gate không chạy lại toàn bộ tests; gate đánh giá bằng chứng đã được gắn với các versions và environment liên quan.**

## 4. Xác định version identity trước khi viết pipeline

Pipeline phải dùng định danh ổn định. Không dùng tên branch hoặc nhãn latest làm version duy nhất.

Một cách phổ biến:
- Consumer version = commit SHA hoặc immutable build version.
- Provider version = commit SHA hoặc immutable build version.
- Docker image tag = commit SHA/build ID.
- Artifact digest = checksum/image digest.
- Branch metadata = tên branch được ghi riêng.
- Environment = production, staging hoặc tên environment đã đăng ký.

Ví dụ:

~~~text
consumer: order-service
consumerVersion: 8f31c2a
consumerBranch: main

provider: catalog-service
providerVersion: a72d911
providerBranch: main

image: registry.example.test/catalog-service:a72d911
targetEnvironment: production
~~~

Version của participant trong Pact Broker cần khớp với version mà provider verification và deployment record sử dụng. Nếu consumer publish Pact dưới version 8f31c2a nhưng pipeline deploy image order-service:build-184 rồi record một version khác, Broker không thể nối chính xác verification với deployment.

### Không dùng version mutable

Tránh dùng:
- latest.
- dev.
- staging.
- main.
- SNAPSHOT dùng chung bị ghi đè.

Các giá trị này có thể trỏ tới nội dung khác qua thời gian. Có thể ghi branch/tag metadata riêng, nhưng participant version nên bất biến và ánh xạ được tới build artifact cụ thể.

## 5. Thiết kế pipeline theo các stage

Một pipeline triển khai provider có thể chia thành các stage:

1. Checkout source và xác định immutable version.
2. Compile và chạy unit tests.
3. Chạy component/integration tests.
4. Generate contract tests/stubs nếu dùng Spring Cloud Contract.
5. Chạy provider contract verification.
6. Publish verification result và artifact provenance.
7. Đóng gói image/artifact bất biến.
8. Chạy pre-deployment compatibility gate.
9. Deploy candidate.
10. Smoke/health checks sau deploy.
11. Record deployment vào Pact Broker hoặc deployment inventory.
12. Lưu logs, reports và decision evidence.

~~~mermaid
flowchart TD
    A["Checkout + immutable version"]
    B["Compile + unit tests"]
    C["Component/integration tests"]
    D["Generate contract tests and stubs"]
    E["Provider contract verification"]
    F["Publish verification evidence"]
    G["Build immutable artifact"]
    H["Pre-deployment gate"]
    I{"Gate PASS?"}
    J["Deploy"]
    K["Post-deploy smoke checks"]
    L["Record deployment"]
    X["Stop and report"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|"No"| X
    I -->|"Yes"| J --> K --> L
~~~

Một số stage có thể chạy song song sau khi version identity đã được xác định. Tuy nhiên, provider verification result phải được publish trước khi gate dựa vào result đó.

## 6. Consumer pipeline: tạo và publish Pact

Consumer pipeline thường:
1. Chạy consumer tests với Pact mock/provider interaction.
2. Tạo Pact files.
3. Publish Pact lên Broker với consumer version bất biến.
4. Gắn branch metadata.
5. Lưu Pact test report và link build.

Ví dụ lệnh publish qua Pact Broker CLI:

~~~bash
pact-broker publish build/pacts \
  --consumer-app-version "$GIT_COMMIT" \
  --branch "$GIT_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-username "$PACT_BROKER_USERNAME" \
  --broker-password "$PACT_BROKER_PASSWORD"
~~~

Tên thư mục Pact, biến môi trường và cách publish phụ thuộc Pact JVM/build integration đang dùng. Một số project publish bằng plugin/task thay vì CLI. Dù chọn cách nào, cần bảo đảm:
- Pact được tạo từ test đã thực thi.
- Consumer version là immutable.
- Branch metadata phản ánh branch thực tế.
- Publish thất bại làm pipeline báo lỗi rõ.
- Broker credentials lấy từ secret store.
- Không publish Pact bằng version dùng chung bị ghi đè.

### Vì sao publish Pact từ consumer test?

Broker cần biết consumer version nào tạo ra interaction. Nếu chỉ upload một file không có version/provenance rõ, verification và deployment compatibility khó được liên kết với build thực tế.

Không tự sửa Pact JSON sau khi test tạo ra. Khi consumer expectation thay đổi, sửa consumer test, chạy lại và publish Pact mới theo version mới.

## 7. Provider pipeline: verify đúng consumer contracts

Provider pipeline cần lấy các Pact liên quan và chạy verifier trên provider implementation thật. Với Pact JVM, cấu hình provider verification phải gắn provider version và branch metadata phù hợp với build đang chạy. Cú pháp DSL/task tùy Pact JVM release; hãy pin plugin/dependency versions và dùng cấu hình chính thức của version đó.

Luồng tổng quát:

~~~text
1. Checkout catalog-service commit a72d911.
2. Khởi động provider trong verification test context.
3. Lấy Pact interactions được chọn từ Pact Broker.
4. Chuẩn bị provider state cho từng interaction.
5. Gửi request tới provider thật.
6. So khớp response với Pact.
7. Publish verification result gắn với provider version a72d911.
8. Lưu raw report và logs.
~~~

Một provider verification result chỉ có ý nghĩa khi nó gắn đúng:
- Provider participant.
- Provider version.
- Pact revision/consumer version.
- Interaction result.
- Build/commit đã được verify.

### Không verify trên mock implementation

Nếu provider verifier gọi một mock controller hoặc stub response thay cho application đang triển khai, pipeline chỉ kiểm tra mock. Provider verification cần chạy implementation/provider adapter mà candidate artifact sẽ mang theo. Có thể mock dependency bên ngoài, nhưng boundary được xác minh phải là provider thật.

## 8. Chọn Pact versions cần verify

Provider không nên verify ngẫu nhiên một Pact file. Cần xác định selector policy phù hợp với workflow.

Các nhóm Pact có thể cần xem xét:
- Pact từ consumer branch đang phát triển.
- Pact từ main branch.
- Pact thuộc consumer version đang deployed ở production.
- Pact thuộc consumer version đã release nhưng chưa deploy.
- Pact mới đang được xem là work in progress.
- Pact đang pending theo provider verification policy.

Pact Broker hỗ trợ branch/deployment-aware selectors và WIP/pending behavior. Tên selector và cách cấu hình tùy Pact verifier/CLI version. Mục tiêu của policy là provider candidate được kiểm tra với các consumer versions có ý nghĩa đối với rollout, đặc biệt là các phiên bản đang chạy ở environment đích.

### WIP và pending không phải PASS

Pending Pact có thể giúp provider team nhận mismatch mới mà không làm hỏng build theo cùng cách với một contract đã được chấp nhận. Nhưng một interaction pending hoặc WIP chưa được verify thành công không phải bằng chứng tương thích. Gate release phải áp dụng policy rõ ràng và không diễn giải “được phép pending” thành “đã pass”.

## 9. Pre-deployment gate với Pact Broker

Sau khi provider verification result đã được publish, pipeline có thể gọi Pact Broker can-i-deploy để hỏi candidate có tương thích với versions đang deployed/released trong environment đích hay không.

Ví dụ:

~~~bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version "$GIT_COMMIT" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-username "$PACT_BROKER_USERNAME" \
  --broker-password "$PACT_BROKER_PASSWORD"
~~~

Đây là ví dụ dùng Pact Broker CLI. Cần bảo đảm:
- Provider version trong lệnh là đúng version đã verify.
- Environment production tồn tại trong Broker và được dùng nhất quán.
- Deployment records của consumer versions đang chạy được cập nhật.
- Verification results cần thiết đã được publish.
- Credentials có quyền đọc compatibility data.
- CLI/Broker versions tương thích.

**can-i-deploy là compatibility query, không phải lệnh chạy tests và cũng không deploy artifact.** Nó dựa trên Pact documents, verification records và deployment/release metadata trong Broker.

### Gate PASS khi nào?

Thông thường, candidate chỉ được phép triển khai khi Broker có đủ evidence để chứng minh candidate tương thích với các consumer versions được policy chọn cho environment. Nếu thiếu Pact, thiếu verification result hoặc metadata deployment sai, gate có thể từ chối hoặc không thể đưa ra quyết định an toàn.

### Gate FAIL và gate UNKNOWN

Hãy phân biệt:
- **FAIL:** có bằng chứng mismatch giữa provider candidate và một consumer Pact cần hỗ trợ.
- **UNKNOWN/MISSING EVIDENCE:** Broker không có đủ record/version/deployment metadata để chứng minh compatibility.
- **PASS:** policy được chọn và evidence hiện có cho thấy candidate tương thích.

Không chuyển UNKNOWN thành PASS chỉ vì unit tests xanh. Xử lý missing evidence như một lỗi pipeline cần điều tra hoặc một ngoại lệ được phê duyệt rõ ràng.

## 10. Ghi deployment record sau khi deploy thành công

Trình tự rất quan trọng:

1. Chạy can-i-deploy trước khi triển khai.
2. Nếu PASS, deploy đúng immutable artifact đã được kiểm tra.
3. Chạy health/smoke checks.
4. Chỉ khi rollout thành công, record deployment version vào Pact Broker.

Ví dụ:

~~~bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version "$GIT_COMMIT" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-username "$PACT_BROKER_USERNAME" \
  --broker-password "$PACT_BROKER_PASSWORD"
~~~

Tên lệnh/flags cần đối chiếu Pact Broker CLI version đang sử dụng. Deployment record phải phản ánh version thực sự đang chạy, không phải version dự định deploy hoặc build candidate chưa được rollout.

Nếu deploy thất bại trước khi traffic chuyển sang candidate, không record candidate như thể đã deployed. Nếu rollback về version cũ, cập nhật deployment metadata theo workflow của tổ chức để Broker phản ánh version thực tế sau rollback.

## 11. Spring Cloud Contract trong cùng pipeline

Spring Cloud Contract cung cấp một luồng contract testing khác:
- Provider viết contract DSL.
- Plugin sinh provider tests và stub mappings.
- Provider tests chạy trên implementation thật.
- Stub artifact được publish vào Maven repository.
- Consumer dùng Stub Runner để tải/chạy stub và kiểm tra client.

Một provider pipeline có thể thực hiện các bước khái niệm:

~~~text
Generate provider tests from contract DSL
Generate stub mappings
Run generated provider tests
Package stub artifact
Publish immutable stub artifact
Publish test reports and provenance
~~~

Task names cụ thể phụ thuộc plugin version và Gradle/Maven configuration. Một số project tích hợp generated tests vào test source set thông thường; project khác dùng task/source set riêng. Hãy kiểm tra build configuration của chính project và đảm bảo pipeline thực sự thực thi generated tests.

### SCC không có cùng can-i-deploy workflow với Pact Broker

Spring Cloud Contract stub artifacts thường được resolve từ classpath, local hoặc remote Maven repository. SCC generated provider tests chứng minh provider implementation đáp ứng contract DSL; Stub Runner tests chứng minh consumer hoạt động với stub được sinh.

Không gọi Pact Broker can-i-deploy rồi coi nó tự hiểu SCC stub artifacts nếu các artifacts/evidence đó không được publish theo Pact format. Với SCC, cần một compatibility gate dựa trên:
- Stub coordinates/version.
- Provider verification report.
- Consumer versions đang deployed.
- Artifact/deployment inventory.
- Policy tương thích do pipeline hoặc hệ thống release của tổ chức thực hiện.

Nếu tổ chức dùng cả Pact và SCC, mỗi luồng giữ evidence riêng rồi tổng hợp trong một release decision.

## 12. Chạy consumer Stub Runner tests với exact stub version

Ví dụ consumer test configuration:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:2.4.2:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CatalogClientContractTest {
    // Tests call the real consumer HTTP client.
}
~~~

Cấu hình trên minh họa exact stub version. Trong CI:
- Stub artifact phải được publish lên repository dùng chung.
- Consumer test phải resolve đúng coordinates.
- Report cần ghi version được resolve.
- Repository không được overwrite release version.
- Không dùng + hoặc latest làm release evidence duy nhất.

Nếu dùng CLASSPATH mode, pin stub dependency trong build graph. Nếu dùng LOCAL mode, hiểu rằng local Maven repository không phải nguồn chia sẻ của CI. REMOTE mode thường phù hợp pipeline dùng artifact repository chung.

### Consumer test PASS không chứng minh provider đã deploy

Stub artifact có thể được publish trước khi provider rollout. Consumer test với stub mới chỉ chứng minh client tương tác đúng với contract được mô phỏng. Để deploy consumer an toàn, cần xác minh provider version đang chạy hoặc candidate provider đã đáp ứng contract tương ứng.

## 13. Tích hợp Gradle tasks

Trong một Gradle project, có thể gom các bước thành lifecycle tasks dễ gọi từ CI. Tên task minh họa sau là do project định nghĩa; task thực tế của Spring Cloud Contract/Pact plugin tùy version.

~~~kotlin
tasks.register("contractVerification") {
    dependsOn("test")
    // Add the generated provider verification task or source set
    // used by this project's Spring Cloud Contract configuration.
}

tasks.register("preDeployChecks") {
    dependsOn("check")
    dependsOn("contractVerification")
}
~~~

Một số điểm cần kiểm tra:
- Generated provider tests có thực sự là dependency của task không?
- Task có chạy JUnit Jupiter engine phù hợp không?
- Tests có bị skip qua profile/property không?
- Build report có được upload khi task fail không?
- Consumer Pact tests có tạo Pact artifact mới không?
- Publish verification step có chạy sau tests và dùng cùng build version không?

Không nên tạo một task tên contractVerification chỉ phụ thuộc vào unit test rồi coi đó là provider verification. Task graph phải chứa đúng generated tests/verifier.

Ví dụ command trong CI:

~~~bash
./gradlew clean check preDeployChecks
~~~

Đây chỉ là command minh họa nếu project đã khai báo các task trên. Nếu dùng Maven, dùng lifecycle goals/profiles tương đương và lưu chính xác command đã chạy.

## 14. Ví dụ pipeline stage có điều kiện

Một pipeline có thể mô tả logic như sau:

~~~yaml
stages:
  - compile
  - unit-tests
  - integration-tests
  - contract-generation
  - provider-verification
  - publish-evidence
  - build-artifact
  - compatibility-gate
  - deploy
  - post-deploy-checks
  - record-deployment

compatibility-gate:
  command: pact-broker can-i-deploy
  requires:
    - provider-verification-result
    - immutable-provider-version
    - target-environment
    - deployment-records

deploy:
  when: compatibility-gate == PASS

record-deployment:
  when: deploy == SUCCESS and smoke-tests == PASS
~~~

Đây là pseudoconfiguration để thể hiện dependency và điều kiện; mỗi CI system có cú pháp YAML riêng. Không copy nguyên block này thành workflow GitHub Actions/GitLab/Jenkins mà không chuyển đổi theo runner thực tế.

Điều quan trọng là pipeline không chạy deploy nếu gate thất bại hoặc thiếu evidence theo policy. Record deployment chạy sau rollout và smoke check.

## 15. Xử lý khi Pact verification thất bại

Khi provider verification fail:
1. Giữ raw report và build ID.
2. Xác định consumer version/Pact revision.
3. Đọc mismatch path và expected/actual.
4. Kiểm tra provider state.
5. Xác nhận đúng provider version đang chạy trong verifier.
6. Phân loại lỗi do consumer contract, provider implementation hay test setup.
7. Không publish PASS giả hoặc thay matcher chỉ để qua pipeline.
8. Sửa đúng source of truth và chạy lại.
9. Publish verification result mới gắn với provider version mới.
10. Chạy lại compatibility gate.

Nếu provider version đã được publish và bất biến, không ghi đè cùng version bằng nội dung khác. Tạo build/version mới để report và deployment provenance không mâu thuẫn.

### Không bỏ qua một consumer cũ đang deployed

Nếu provider candidate fail với consumer version cũ nhưng pass với main branch Pact mới, vẫn có thể gây outage cho production. Consumer cũ chỉ được loại khỏi gate khi đã thực sự undeploy/retire và deployment metadata phản ánh điều đó.

## 16. Xử lý khi thiếu Pact hoặc verification result

Một số tình huống:
- Consumer test chưa publish Pact.
- Provider verifier không chọn Pact vì selector sai.
- Verification result publish lên version khác với image candidate.
- Pact Broker credentials thiếu quyền.
- Broker URL/environment sai.
- Pact revision bị retire nhưng consumer vẫn đang deployed.
- Consumer deployment record chưa được ghi.

Đây là missing evidence, không tự động là compatibility PASS.

Checklist điều tra:
- Participant name có chính xác không?
- Version có đúng immutable build không?
- Pact revision có tồn tại không?
- Provider verifier có chạy không?
- Result có được publish không?
- Result có gắn đúng provider version không?
- Environment có đúng tên không?
- Deployment record có phản ánh trạng thái thực tế không?

Nếu thiếu evidence, gate nên dừng và chỉ rõ record còn thiếu để team bổ sung. Không chuyển sang deploy chỉ vì lệnh can-i-deploy không chạy được hoặc Broker tạm thời không truy cập được.

## 17. Pending và WIP trong provider pipeline

Pact Broker có thể hỗ trợ pending pacts và WIP pacts để provider team tích hợp contract mới mà không làm mọi mismatch mới trở thành blocker theo cùng policy.

Dùng đúng mục đích:
- WIP selector giúp provider thử verify Pact mới trong quá trình phát triển.
- Pending behavior giúp xử lý mismatch mới theo policy được cấu hình.
- Verification result vẫn cần được publish.
- Một Pact pending chưa pass không được coi là bằng chứng tương thích đã hoàn tất.
- Release gate cần xác định consumer versions nào bắt buộc phải pass.

Không dùng WIP để bỏ qua Pact của consumer đang deployed. Selector policy cần bảo vệ deployed/released consumers trước khi provider candidate được rollout.

## 18. Deployment records phải luôn phản ánh thực tế

Pact Broker compatibility query dựa vào metadata versions đang deployed/released. Nếu record không cập nhật:
- Broker có thể đánh giá candidate với consumer version đã ngừng chạy.
- Broker có thể bỏ sót consumer version mới đã deployed.
- Một rollback không được phản ánh.
- Gate có thể pass hoặc fail dựa trên trạng thái cũ.

Vì vậy, deployment automation phải quản lý record như một phần của rollout lifecycle:
- Record sau khi deploy thành công.
- Không record candidate khi rollout thất bại.
- Record version mới sau rollout thành công.
- Cập nhật metadata khi rollback.
- Retire/undeploy versions theo workflow phù hợp.
- Audit định kỳ các environment records với inventory thực tế.

Một deployment record không phải log tùy chọn; nó là input của compatibility decision.

## 19. Tích hợp nhiều consumer và provider

Một provider có thể có nhiều consumers. Ví dụ catalog-service được dùng bởi order-service, search-service và recommendation-service.

Gate cần xét tất cả consumer versions đang deployed hoặc nằm trong support policy cho environment đích. Không chỉ verify Pact từ consumer team đang phát triển mới nhất.

~~~mermaid
flowchart TD
    O["order-service deployed version"]
    S["search-service deployed version"]
    R["recommendation-service deployed version"]
    B["Pact Broker"]
    P["catalog-service candidate"]
    G["can-i-deploy gate"]

    O --> B
    S --> B
    R --> B
    B --> G
    P --> G
~~~

Nếu một consumer không publish Pact, Broker không thể tự suy ra dependency contract. Tổ chức cần policy đảm bảo mỗi consumer boundary được quản lý hoặc có integration evidence thay thế. Không thể coi “không có Pact” là “không có consumer”.

## 20. Test data và resource isolation trong pipeline

Contract tests có thể chạy song song trong CI. Nếu nhiều jobs dùng chung database, queue, topic, port hoặc provider state, kết quả có thể flaky hoặc nhiễm chéo.

Thiết kế:
- Database/schema riêng theo job hoặc test suite.
- Queue/topic namespace riêng.
- Consumer group riêng.
- Port động hoặc container network riêng.
- Fixture IDs gắn với build/run.
- Cleanup theo ownership.
- Không dùng dữ liệu production.
- Timeout rõ và asynchronous assertions.
- Không chia sẻ mutable stub artifacts giữa jobs.

Với provider verification, provider state setup phải idempotent và có thể chạy độc lập. Một interaction không được phụ thuộc test khác chạy trước để tạo dữ liệu.

## 21. Quản lý credentials và quyền truy cập

Pipeline cần credentials cho:
- Publish Pact.
- Fetch Pact/verification data.
- Publish verification results.
- Publish stub artifacts.
- Deploy application.
- Record deployment.

Nguyên tắc:
- Dùng CI secret store hoặc workload identity.
- Tách quyền publish, read và deploy theo job.
- Không ghi token vào build logs.
- Không commit broker credentials vào repository.
- Rotate secret theo policy.
- Giới hạn quyền theo environment.
- Không dùng credential production trong local test.

Nếu gate không truy cập được Broker do auth/network, kết quả là gate không hoàn tất. Không được diễn giải thành PASS.

## 22. Artifact provenance và tính bất biến

Mỗi evidence phải gắn với artifact cụ thể:
- Git commit.
- Build ID.
- Image digest.
- Pact participant version.
- Stub artifact coordinates.
- Contract source revision.
- Plugin/tool versions.
- Verification report.
- Environment/deployment record.

Release artifacts nên immutable. Nếu image tag hoặc stub version có thể bị overwrite, report PASS cũ có thể không còn mô tả artifact hiện tại.

Một manifest minh họa:

~~~yaml
service: catalog-service
version: a72d911
commit: a72d911
image: registry.example.test/catalog-service:a72d911
imageDigest: sha256:example-digest
contractTool: Pact
pactPluginVersion: pinned-version
providerVerification: PASS
stubArtifact:
  group: com.example
  artifact: catalog-service
  version: 2.4.2
  classifier: stubs
~~~

Các giá trị digest/version là ví dụ. Manifest nên được tạo từ build metadata thật và lưu cùng release artifacts.

## 23. Phân biệt provider verification với smoke test sau deploy

Provider verification chạy trước deploy trên candidate implementation/test environment. Smoke test sau deploy kiểm tra ứng dụng đã khởi động và một số behavior cơ bản trong environment thật.

| Kiểm tra | Thời điểm | Mục tiêu |
|---|---|---|
| Provider contract verification | Trước deploy | Candidate đáp ứng consumer contract |
| can-i-deploy | Trước deploy | Candidate tương thích với versions đã deployed trong target environment |
| Deployment health check | Sau deploy | Instance/container healthy |
| Smoke test | Sau deploy | Một số request thực tế hoạt động |
| Deployment record | Sau rollout thành công | Broker biết version đang chạy |

Smoke test PASS không thay thế contract verification. Contract verification PASS cũng không chứng minh network, DNS, credentials hoặc environment deployment đã đúng.

## 24. Rollback và compatibility gate

Nếu deploy candidate xong nhưng smoke tests fail:
- Dừng rollout hoặc rollback theo deployment strategy.
- Xác nhận version thực sự đang chạy sau rollback.
- Cập nhật deployment record để Broker phản ánh version thực tế.
- Giữ report của candidate fail và rollback.
- Không xóa verification history.
- Điều tra nguyên nhân môi trường/runtime.

Nếu rollback về provider version cũ, candidate mới vẫn có thể có verification PASS nhưng không còn là deployed version. Compatibility query tiếp theo phải dùng deployment state đúng.

## 25. Cấu trúc báo cáo gate

Một gate report có thể gồm:

~~~yaml
gate:
  id: "predeploy-catalog-1842"
  environment: "production"
  decision: "PASS"
  timestamp: "2026-12-12T10:30:00Z"

candidate:
  participant: "catalog-service"
  version: "a72d911"
  imageDigest: "sha256:example-digest"

verification:
  pactBroker: "https://pact.example.test"
  providerVerification: "PASS"
  verifiedConsumerVersions:
    - "order-service:8f31c2a"
    - "search-service:2c19d88"

checks:
  unitTests: "PASS"
  integrationTests: "PASS"
  providerContracts: "PASS"
  compatibility: "PASS"

deployment:
  attempted: false
  recorded: false
~~~

Nếu gate FAIL, ghi participant/version và Pact interaction liên quan. Nếu UNKNOWN, ghi record còn thiếu hoặc Broker error. Không chỉ ghi một boolean để người review không biết tại sao pipeline dừng.

## 26. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Deploy ngay sau unit tests | Không kiểm tra consumer/provider compatibility | Thêm contract verification và gate |
| Dùng latest làm participant version | Không truy nguyên build | Dùng commit/build version bất biến |
| Verify Pact nhưng không publish result | Broker không có evidence cho gate | Publish result theo provider version |
| Chạy can-i-deploy trước khi có verification | Gate thiếu dữ liệu | Đặt dependency stage đúng thứ tự |
| Record deployment trước khi deploy | Broker phản ánh trạng thái giả | Record sau rollout và smoke checks |
| Bỏ qua consumer cũ | Production consumer có thể hỏng | Xét versions đang deployed |
| Coi pending/WIP là PASS | Thiếu evidence bị che giấu | Áp dụng policy rõ cho release |
| Dùng Pact Broker cho SCC stub như Maven repo | Nhầm hai artifact workflows | Dùng Maven repo cho stub, Broker cho Pact |
| Dùng Stub Runner test thay provider verification | Chỉ test consumer với mock | Chạy generated provider tests |
| Dynamic stub version trong release | Test input thay đổi | Pin exact stub version |
| Thiếu deployment records | Compatibility query sai | Đồng bộ record với environment inventory |
| Broker outage được coi là PASS | Fail-open nguy hiểm | Gate UNKNOWN phải dừng theo policy |
| Publish cùng version với nội dung khác | Provenance mất hiệu lực | Artifact immutable |
| Chỉ smoke test sau deploy | Phát hiện lỗi muộn | Chặn trước deploy bằng gate |

## 27. Checklist review pipeline trước triển khai

- [ ] Consumer tests tạo Pact từ client behavior thật.
- [ ] Pact được publish với consumer version bất biến.
- [ ] Branch metadata được ghi chính xác.
- [ ] Provider verification chạy trên implementation thật.
- [ ] Provider version trong verifier trùng candidate artifact.
- [ ] Verification results được publish lên Broker.
- [ ] Selector policy xét consumer versions cần hỗ trợ.
- [ ] Consumer versions đang deployed có deployment records đúng.
- [ ] can-i-deploy chạy trước deployment.
- [ ] PASS/FAIL/UNKNOWN được xử lý riêng.
- [ ] Missing evidence không tự động thành PASS.
- [ ] Pending/WIP không bị diễn giải thành verified.
- [ ] SCC generated provider tests thực sự được thực thi.
- [ ] SCC stub artifacts được publish immutable.
- [ ] Consumer Stub Runner tests pin exact stub version.
- [ ] SCC compatibility evidence được tổng hợp theo policy riêng.
- [ ] Build/image/stub provenance được lưu.
- [ ] Credentials dùng secret store và quyền tối thiểu.
- [ ] Test data, ports, queues và databases được cô lập.
- [ ] Report và raw logs được lưu ngay cả khi pipeline fail.
- [ ] Deployment record chỉ được cập nhật sau rollout thành công.
- [ ] Rollback cập nhật lại deployment metadata.
- [ ] Smoke tests chạy sau deploy.
- [ ] Gate decision có lý do và link tới evidence.

## 28. Bài tập thực hành

### Phần A — Chuẩn bị consumer

1. Chạy consumer tests của order-service.
2. Xác nhận Pact file được tạo.
3. Publish Pact với version là commit SHA.
4. Ghi branch metadata.
5. Mở Broker record và xác nhận consumer/version đúng.
6. Lưu link Pact revision vào build report.

### Phần B — Chuẩn bị provider

1. Checkout một commit catalog-service cụ thể.
2. Chạy unit và integration tests.
3. Chạy Pact provider verification với Pact selector policy phù hợp.
4. Publish verification result theo cùng provider commit SHA.
5. Kiểm tra Broker hiển thị provider version và result.
6. Build immutable image và lưu digest.

### Phần C — Chạy pre-deployment gate

1. Chọn target environment production.
2. Xác nhận Broker deployment records của consumers đang chạy đã được cập nhật.
3. Chạy can-i-deploy cho provider candidate version.
4. Lưu exit status và raw output.
5. Nếu PASS, cho phép stage deploy tiếp tục.
6. Nếu FAIL, xác định consumer Pact/interaction gây mismatch.
7. Nếu UNKNOWN, tìm record hoặc verification evidence còn thiếu.
8. Không deploy khi gate chưa có quyết định PASS theo policy.

### Phần D — Hoàn tất rollout

1. Deploy đúng image digest đã qua gate.
2. Chạy health check và smoke tests.
3. Nếu thành công, record deployment provider version vào Broker.
4. Xác nhận Broker phản ánh đúng version production.
5. Nếu rollback, cập nhật record theo version thực tế.
6. Lưu deployment report và gate evidence.

### Phần E — Thử với Spring Cloud Contract

1. Tạo provider contract DSL cho một endpoint.
2. Generate provider tests và stub mappings.
3. Chạy generated provider tests trên provider implementation.
4. Publish stub artifact version bất biến vào Maven repository.
5. Cấu hình consumer Stub Runner dùng exact coordinates.
6. Chạy consumer tests.
7. Tổng hợp provider test report, stub provenance và consumer test result vào release gate.
8. Ghi rõ SCC evidence không phải Pact Broker verification record.

## 29. Tình huống và cách xử lý

### Tình huống A — Unit tests xanh nhưng can-i-deploy FAIL

Provider candidate vượt unit/integration tests, nhưng Broker báo incompatibility với order-service đang chạy production.

**Phân tích:** Unit tests không kiểm tra consumer contract. Xem Pact interaction mismatch và consumer version đang deployed. Giữ provider candidate lại cho đến khi fix hoặc có migration/rollout plan được chấp thuận.

### Tình huống B — Provider verification PASS nhưng gate UNKNOWN

Provider tests đã chạy xanh, nhưng can-i-deploy không đủ evidence.

**Phân tích:** Kiểm tra verification result có publish đúng provider version không, Broker URL/environment có đúng không và consumer deployment records có tồn tại không. Không tự kết luận tương thích từ test log local.

### Tình huống C — Gate PASS nhưng deploy nhầm image

Pipeline kiểm tra version a72d911 nhưng deployment job kéo tag latest trỏ tới image khác.

**Phân tích:** Gate và deployment không cùng artifact identity. Truyền immutable digest từ build sang deploy; không resolve lại latest sau gate.

### Tình huống D — Consumer cũ không có Pact trong Broker

Một consumer production vẫn chạy nhưng team chưa publish Pact hoặc deployment record.

**Phân tích:** Broker không thể đánh giá dependency chưa được khai báo. Bổ sung contract evidence hoặc một policy kiểm soát consumer boundary thay thế; không coi thiếu Pact là không có consumer.

### Tình huống E — Verification result gắn nhầm provider version

Provider verifier chạy candidate commit mới nhưng cấu hình publish result dưới version của build trước.

**Phân tích:** Gate có thể đọc nhầm evidence. Đồng bộ provider version từ cùng biến build identity được dùng để tag artifact/image; lưu version trong logs và report.

### Tình huống F — Pact pending làm pipeline xanh

Provider mismatch với Pact mới được đánh dấu pending, test job không fail.

**Phân tích:** Pending behavior là cơ chế quản lý feedback, không phải compatibility PASS. Kiểm tra release policy và bảo đảm Pact của consumers đang deployed vẫn được xét nghiêm ngặt.

### Tình huống G — SCC Stub Runner PASS nhưng provider chưa deploy

Consumer test dùng stub version mới và pass, trong khi production provider vẫn chạy version cũ.

**Phân tích:** Stub test kiểm tra consumer với artifact mô phỏng. Đối chiếu provider verification và deployment inventory; không suy ra provider production đã hỗ trợ behavior mới.

### Tình huống H — Broker không truy cập được

can-i-deploy không thể kết nối Broker trong giờ release.

**Phân tích:** Kết quả là UNKNOWN, không phải PASS. Dừng theo policy, khôi phục connectivity hoặc dùng quy trình exception có người chịu trách nhiệm và bằng chứng thay thế được ghi nhận.

### Tình huống I — Deployment record ghi candidate trước rollout

Deploy job ghi version mới vào Broker rồi health check thất bại và rollback.

**Phân tích:** Broker đang phản ánh sai trạng thái. Record phải được cập nhật theo version thực sự đang chạy sau rollback; giữ lại lịch sử gate/deploy failure.

### Tình huống J — Hai consumers cùng deploy song song

order-service và search-service cùng thay đổi version trong một đợt release; gate chạy khi chỉ một deployment record đã cập nhật.

**Phân tích:** Compatibility decision phụ thuộc thứ tự và trạng thái environment. Xác định rollout unit, ghi record sau từng deployment thành công và chạy gate lại cho candidate tiếp theo với state mới.

## 30. Kết luận

Pipeline trước triển khai đáng tin cậy cần nối được **consumer Pact, provider verification, immutable versions, deployment records và compatibility decision**. Pact Broker can-i-deploy đánh giá candidate với các consumer versions đang được ghi nhận trong environment; nó không chạy tests và không thay thế deploy/health checks. Spring Cloud Contract bổ sung generated provider tests và Stub Runner consumer tests, nhưng stub artifacts cần được quản lý qua artifact repository và compatibility evidence riêng.

Hãy publish Pact và verification results theo đúng participant versions, chạy gate trước deploy, chỉ record deployment sau rollout thành công và giữ trạng thái UNKNOWN khi thiếu evidence. Với Spring Cloud Contract, pin stub versions và lưu provider/consumer test reports. Khi pipeline dùng cùng một artifact identity từ verification đến deployment, team có thể phát hiện incompatibility trước rollout và truy nguyên chính xác quyết định release.

