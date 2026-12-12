# Thu thập báo cáo so khớp và tạo ví dụ tối thiểu tái hiện lỗi

Khi contract test thất bại, dòng thông báo như “expected 201 but was 200” hoặc “body did not match” chỉ là điểm bắt đầu. Để sửa đúng nguyên nhân, nhóm cần biết **interaction nào thất bại, contract version nào được dùng, matcher nào không khớp, provider build nào đang được xác minh, dữ liệu và trạng thái môi trường ra sao**. Nếu thiếu những thông tin này, developer dễ sửa nhầm contract, nới matcher quá rộng, thay đổi implementation theo phỏng đoán hoặc không thể tái hiện lỗi ngoài CI.

Bài học này trình bày một quy trình điều tra có thể lặp lại cho contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm gồm hai đầu ra:

- **Báo cáo so khớp (matching report):** ghi lại interaction, expected/actual, matcher, provider/consumer versions, trạng thái thực thi và bằng chứng liên quan.
- **Ví dụ tối thiểu tái hiện lỗi (minimal reproducible example, MRE):** tập hợp nhỏ nhất nhưng đầy đủ các contract inputs, request/message, fixture, cấu hình và lệnh chạy để một người khác tái tạo cùng lỗi.

Một report tốt giúp hiểu điều gì đã xảy ra. Một MRE tốt giúp kiểm chứng giả thuyết và xác nhận cách sửa. Hai thứ bổ trợ nhau: report giữ bằng chứng của lần thất bại ban đầu; MRE biến bằng chứng đó thành một ca kiểm thử nhỏ, ổn định và có thể chạy lại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định dữ liệu cần thu thập ngay khi Pact hoặc Spring Cloud Contract verification thất bại.
2. Phân biệt mismatch ở request, response, header, body, metadata, provider state và môi trường.
3. Đọc expected/actual values cùng matcher để hiểu chính xác assertion nào fail.
4. Gắn report với consumer version, provider version, contract artifact, commit và toolchain.
5. Phân biệt FAIL, SKIPPED, IGNORED, IN-PROGRESS và NOT GENERATED.
6. Thu thập JUnit/XML/HTML logs và verification results mà không làm mất context.
7. Tạo MRE từ một interaction thất bại bằng cách loại bỏ thành phần không liên quan.
8. Giữ nguyên điều kiện tái hiện quan trọng như matcher, serializer, provider state và concurrency.
9. Ẩn secrets/PII nhưng vẫn giữ dữ liệu đủ để chẩn đoán.
10. So sánh kết quả local với CI và phát hiện khác biệt về dependency, profile, stub version hoặc environment.
11. Viết báo cáo lỗi có cấu trúc để consumer/provider teams cùng điều tra.
12. Xác nhận bản sửa bằng cách chạy lại MRE và contract suite có phạm vi phù hợp.

## 2. Vì sao chỉ gửi dòng lỗi là chưa đủ?

Giả sử consumer gọi:

~~~http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "productId": "KB-42",
  "quantity": 2
}
~~~

Contract kỳ vọng:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "R-900",
  "status": "RESERVED"
}
~~~

Provider thực tế trả HTTP 200:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "reservationId": "R-900",
  "status": "RESERVED"
}
~~~

Thông báo “expected 201, got 200” chưa trả lời:
- Consumer đang verify provider build nào?
- Contract được publish từ consumer commit nào?
- 201 có phải yêu cầu thực sự của consumer hay chỉ là example chưa được thống nhất?
- Provider có chủ đích thay đổi semantics hay controller mapping bị sai?
- Có proxy/gateway nào rewrite status không?
- Local và CI có chạy cùng generated test không?
- Đây là test đã thực thi hay kết quả cũ được đọc từ cache?

Nếu chỉ sửa test để chấp nhận 200, nhóm có thể vô tình thay đổi contract mà không hỏi consumer. Nếu chỉ sửa controller để trả 201, nhóm có thể che một vấn đề lớn hơn như endpoint version hoặc error handling. Cần report đủ context trước khi quyết định.

**Một mismatch là bằng chứng về sự khác biệt giữa expectation và observation; nó chưa tự xác định bên nào phải thay đổi.**

## 3. Matching report cần trả lời những câu hỏi nào?

Một report có ích cần trả lời được sáu nhóm câu hỏi:

| Nhóm | Câu hỏi cần trả lời | Dữ liệu tối thiểu |
|---|---|---|
| Identity | Interaction nào fail? | Contract ID, description, method/path hoặc message label |
| Expectation | Contract yêu cầu gì? | Expected status, headers, body, matcher |
| Observation | Hệ thống thực tế trả gì? | Actual status, headers, body hoặc message |
| Context | Test chạy với phiên bản nào? | Consumer/provider versions, commit, artifact |
| Execution | Test có thực sự chạy không? | Task, test name, result, timestamp, exit code |
| Reproduction | Làm sao chạy lại? | Input, fixture, config, command và environment cần thiết |

Ngoài ra cần ghi:
- Framework/plugin versions.
- JDK và build tool version.
- Active Spring profiles.
- Provider state setup.
- Stub artifact coordinates hoặc Pact identity.
- Retry/timeout/concurrency settings nếu có.
- Link đến raw report/log đã được lưu an toàn.

Không phải report nào cũng phải chứa toàn bộ payload. Nếu body có dữ liệu nhạy cảm, lưu raw evidence trong nơi được phân quyền và đưa bản đã redacted vào ticket.

## 4. Thu thập evidence theo đúng thứ tự

Khi CI báo contract verification fail, hãy thu thập evidence trước khi rerun hoặc thay đổi cấu hình. Rerun có thể làm mất log, đổi dynamic stub version, tạo provider state khác hoặc khiến lỗi không còn tái hiện.

~~~mermaid
flowchart TD
    A["Failure signal"]
    B["Freeze run identity and artifacts"]
    C["Collect raw report and logs"]
    D["Identify exact interaction"]
    E["Capture expected and actual"]
    F["Capture versions, state and environment"]
    G["Build minimal reproducer"]
    H["Re-run and compare"]
    I["Record root cause and fix evidence"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

### Bước 1 — Giữ nguyên run identity

Ghi build URL/ID, commit SHA, branch, job name, timestamp và attempt number. Nếu CI hỗ trợ artifact retention, tải report ngay trong cùng build.

Không chỉ ghi “CI sáng nay fail”. Nhiều lần chạy có thể dùng dependency cache, stub version hoặc provider deployment khác nhau.

### Bước 2 — Lưu raw report

Giữ bản report gốc, không chỉ copy một dòng stack trace. Với JUnit, lưu XML report và log liên quan. Với Pact provider verification, lưu verification output/result và metadata liên kết Pact/provider version. Với Spring Cloud Contract, lưu generated test result và build log có contract/test name.

### Bước 3 — Khoanh đúng interaction

Xác định contract ID, file/description, Pact interaction description hoặc generated test class/method. Nếu một suite có 80 interactions và chỉ một interaction fail, MRE nên bắt đầu từ interaction đó.

### Bước 4 — Chụp expected/actual

Giữ nguyên kiểu dữ liệu và vị trí field. JSON number 2 khác string "2"; field vắng mặt khác explicit null; HTTP header khác JSON body property.

### Bước 5 — Ghi version và trạng thái

Ghi consumer/provider version, stub artifact version, plugin version, branch/deployment metadata và provider state. Không suy ra version từ tên branch.

### Bước 6 — Tạo MRE

Thu gọn input và setup nhưng vẫn giữ nguyên điều kiện tạo ra mismatch. Không xóa matcher, header, state hoặc serializer đang nghi ngờ chỉ để test chạy xanh.

## 5. Báo cáo từ Pact provider verification

Pact verification kiểm tra một provider version với các Pact interactions do consumer publish. Khi mismatch xảy ra, report cần giữ được quan hệ giữa:

- Consumer/pacticipant name và version.
- Pact document hoặc Pact Broker identity.
- Interaction description.
- Provider/pacticipant name và version.
- Provider branch/build metadata nếu có.
- Provider state setup.
- Request/response expected và actual.
- Matching rule/path cụ thể bị fail.
- Verification result và thời điểm chạy.

Một report minh họa:

~~~text
Pact verification
consumer: order-service
consumerVersion: 4.8.0+abc123
provider: catalog-service
providerVersion: 2.4.2+def456
interaction: Fetch product by identifier
providerState: product KB-42 exists
request: GET /api/products/KB-42
result: FAILED
mismatch: $.available
expected: boolean true
actual: string "true"
verificationRun: build-1842
~~~

Đây là định dạng tóm tắt do nhóm tự tổ chức, không phải output chuẩn duy nhất của Pact. Giữ raw verification output để có đường dẫn và cấu trúc mismatch đầy đủ.

### Đừng chỉ lưu trạng thái tổng thể

Một Pact file có thể có nhiều interactions. Nếu một interaction fail, report nên chỉ rõ:
- Interaction description.
- Request đã gửi.
- Response nhận được.
- Body path/header/status mismatch.
- Provider state đã được gọi hay chưa.
- Setup lỗi trước khi request chạy hay assertion fail sau response.

Nếu provider state handler không thực thi, lỗi có thể nằm ở state setup chứ không phải endpoint. Phân biệt hai trường hợp trước khi thay đổi contract.

### Pact Broker bổ sung context gì?

Khi dùng Pact Broker, thu thập:
- Pacticipant names.
- Consumer/provider versions.
- Pact revision/content identity.
- Branch/tag metadata theo workflow.
- Verification result tương ứng provider version.
- Link tới Pact/verification record.
- Deployment/release metadata nếu điều tra compatibility gate.

Broker giúp liên kết các versions và bằng chứng, nhưng không tự cung cấp mọi chi tiết runtime. Raw test logs và provider state logs vẫn cần được lưu trong CI artifacts.

## 6. Báo cáo từ Spring Cloud Contract provider verification

Spring Cloud Contract thường sinh provider tests từ contract DSL. Generated tests chạy trong test runtime và kết quả thường xuất hiện qua JUnit/Surefire/Gradle test reports.

Report nên ghi:
- Contract source identity/description.
- Generated test class và method.
- Provider module/build/commit.
- SCC plugin và verifier dependency versions.
- JUnit engine/version.
- HTTP test mode hoặc messaging adapter.
- Provider base class/configuration.
- Provider state/fixture.
- Expected và actual request/response hoặc message.
- Test result: passed, failed, skipped.
- Task/goal đã thực thi và report path.

Một ví dụ:

~~~text
Spring Cloud Contract verification
providerModule: catalog-service
contract: get-product-by-id
generatedTest: ContractVerifierTest.validate_getProductById
providerCommit: def456
springCloudContractPlugin: pinned-version
testFramework: JUnit Jupiter
httpMode: MockMvc
providerState: product KB-42 exists
result: FAILED
mismatch: response JSON $.available
expected: boolean true
actual: string "true"
report: build/test-results/test/TEST-...xml
~~~

Các tên class/path trong ví dụ là minh họa. Tên generated class, output directory và task phụ thuộc plugin/build configuration. Hãy lấy đường dẫn thật từ build log/test report, không mặc định mọi project có cùng folder.

### Phân biệt generated test không chạy với test fail

| Trạng thái | Ý nghĩa | Report cần ghi |
|---|---|---|
| PASS | Test đã chạy và assertion đạt | Test identity, build/version, result |
| FAIL | Test đã chạy và có lỗi | Stack trace, mismatch, expected/actual |
| SKIPPED/IGNORED | Test được nhận diện nhưng không thực thi bình thường | Lý do skip/ignore và source |
| NOT GENERATED | Không có provider test tương ứng | Contract flag/filter/generation evidence |
| NOT DISCOVERED | Source có thể tồn tại nhưng runner không tìm thấy | Source set, engine, test task |
| NOT EXECUTED | Task không chạy hoặc bị bỏ qua | CI task/command và exit status |

Một build có zero failures nhưng zero tests executed không phải là provider verification PASS. Tương tự, một contract in-progress có thể sinh stub nhưng không sinh provider test tương ứng; phải ghi rõ evidence chưa có.

## 7. Thu thập expected/actual mà không làm mất semantics

Khi copy request/response vào report, giữ nguyên:
- HTTP method.
- Path và query string.
- Header names và values.
- Content-Type.
- Status code.
- Body JSON/XML và kiểu dữ liệu.
- Encoding nếu có ảnh hưởng.
- Message destination, key, headers và payload với messaging.
- gRPC service/method, metadata, status và Protobuf fields nếu boundary là gRPC.

Ví dụ JSON mismatch:

~~~json
{
  "expected": {
    "available": true,
    "quantity": 2
  },
  "actual": {
    "available": "true",
    "quantity": "2"
  }
}
~~~

Hai field trong actual là string, trong khi expected là boolean/number. Nếu serializer hoặc DTO đổi type, matcher type có thể phát hiện. Đừng chuyển actual thành string representation trong ticket rồi quên ghi kiểu gốc.

### Field vắng mặt và null

Expected:

~~~json
{
  "description": null
}
~~~

Actual:

~~~json
{}
~~~

Đây có thể là mismatch thực sự. description:null biểu thị field hiện diện với giá trị null; {} biểu thị field vắng mặt. Nếu consumer PATCH logic phân biệt hai trạng thái này, report phải giữ đúng khác biệt. Không chuẩn hóa hai payload thành một khi thu thập evidence.

### Array và thứ tự

Nếu matcher báo array mismatch, giữ:
- Expected array order.
- Actual array order.
- Số lượng phần tử.
- Matcher áp dụng theo index hay theo type/contents.
- Fixture tạo dữ liệu.

Đừng sắp xếp array trước khi đưa vào report trừ khi contract semantics xác định order không quan trọng và bạn ghi rõ đó là bản trình bày đã normalize. Raw evidence phải được giữ nguyên.

## 8. Đọc mismatch path và matcher

Matching report thường xác định đường dẫn tới field bị lỗi. Một số dạng path dễ gặp:

~~~text
$.available
$.items[0].sku
$.customer.address.postalCode
header.Content-Type
status
request.query.page
~~~

Path giúp khoanh vùng nhưng không tự giải thích matcher. Hãy tìm:
- Expected literal hay type matcher?
- Regex có ràng buộc format không?
- Field required hay optional?
- Null có được chấp nhận?
- Array có yêu cầu thứ tự?
- Header có so sánh case-insensitive theo HTTP semantics không?
- Query có được encode/normalize không?
- Numeric comparison có exact value hay range?

Ví dụ matcher:

~~~groovy
bodyMatchers {
    jsonPath('$.id', byRegex('[A-Z]{2}-[0-9]+'))
    jsonPath('$.available', byType())
}
~~~

Nếu actual available là string "true", matcher type có thể fail vì expected contract yêu cầu boolean. Không sửa report để thay actual thành boolean; hãy sửa serializer/contract nếu quyết định rằng wire type phải là boolean.

### Expected example và matching rule là hai thứ khác nhau

Một example có thể dùng giá trị cụ thể để minh họa, trong khi matcher cho phép một tập giá trị rộng hơn. Report cần ghi cả:
- Example value.
- Matcher/rule thực sự được áp dụng.
- Actual value.
- Kết quả matcher.

Chỉ ghi example và actual có thể dẫn tới kết luận sai về độ nghiêm ngặt của contract.

## 9. Xác định lỗi thuộc consumer, provider hay test setup

Một mismatch không mặc định là lỗi provider. Dùng ma trận sau để đặt câu hỏi:

| Dấu hiệu | Có thể thuộc | Evidence cần kiểm tra |
|---|---|---|
| Consumer gửi sai method/path | Consumer hoặc contract expectation | Request captured, consumer code, Pact interaction |
| Header thiếu | Consumer, interceptor hoặc contract | Raw headers, client config |
| Provider trả sai status | Provider hoặc contract đã lỗi thời | Controller/service, consumer expectation, API decision |
| JSON field sai type | Provider serializer/DTO hoặc contract | Raw response, schema, generated DTO |
| Provider state không chuẩn bị được | Test setup | State handler log, fixture, transaction |
| Test không tìm thấy contract | Build/plugin config | Discovery log, include/exclude patterns |
| Test không được JUnit phát hiện | Test infrastructure | Generated source, engine, test task |
| Stub version khác local/CI | Artifact resolution | Coordinates, repository, cache |
| Request tới nhầm provider | Environment/network config | Base URL, port, service discovery |
| Timeout không ổn định | Runtime/test environment | Timing, resource contention, deadline |

### Một quy tắc ra quyết định

1. Xác minh contract được consumer và provider thống nhất chưa.
2. Xác minh đúng artifact/version được load.
3. Xác minh request thực tế có đúng expectation không.
4. Xác minh provider state và environment có hợp lệ không.
5. Chỉ sau đó mới quyết định sửa consumer, provider, contract hay test setup.

Nếu contract expectation sai, sửa contract source và review với các bên liên quan. Nếu provider vi phạm contract đã thống nhất, sửa provider. Nếu test setup không phản ánh production boundary, sửa test setup. Không sửa generated test hoặc report để làm mismatch biến mất.

## 10. Tạo MRE: nguyên tắc thu gọn

MRE không phải là “một file test nhỏ nhất bằng mọi giá”. Đó là **tập hợp nhỏ nhất vẫn tái tạo cùng failure mechanism**.

Một MRE cần giữ các yếu tố có thể ảnh hưởng kết quả:
- Contract/Pact interaction hoặc SCC DSL liên quan.
- Consumer/provider code tối thiểu cần thiết.
- Matcher và serialization rules.
- Provider state/fixture.
- Stub artifact/version hoặc Pact file.
- Framework/plugin/runtime versions.
- Messaging destination/headers nếu có.
- Active profile/configuration.
- Cách khởi động test và assertion thất bại.

Có thể bỏ:
- Endpoint khác không liên quan.
- Business modules không tham gia call path.
- Dữ liệu fixture không được request truy cập.
- Logging/debug UI không ảnh hưởng behavior.
- Integration dependencies có thể thay bằng fake ở ngoài boundary cần xác minh.

Không bỏ chính provider method đang được kiểm tra, serializer liên quan, matcher fail hoặc adapter cần thiết. Nếu bỏ chúng mà lỗi biến mất, bạn có thể đã loại bỏ nguyên nhân thay vì thu nhỏ ví dụ.

## 11. Quy trình rút gọn từ failure ban đầu

~~~mermaid
flowchart TD
    A["Original failing suite"]
    B["Select one failing interaction"]
    C["Freeze exact versions and input"]
    D["Remove unrelated tests and services"]
    E["Keep matcher, state and adapter"]
    F["Run isolated test"]
    G{"Same failure?"}
    H["MRE candidate"]
    I["Restore last removed dependency"]
    J["Document missing condition"]

    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I --> J --> E
~~~

Một cách thực hành:

1. Chọn một interaction fail duy nhất.
2. Copy exact contract/Pact artifact và report.
3. Pin stub/provider/consumer/tool versions.
4. Chạy đúng generated test hoặc Pact verification tương ứng.
5. Tắt test cases không liên quan, nhưng giữ fixture và base setup cần thiết.
6. Nếu vẫn fail, loại từng dependency không liên quan.
7. Nếu lỗi biến mất, thêm lại dependency gần nhất để xác định yếu tố cần thiết.
8. Ghi một lệnh chạy duy nhất có thể tái tạo.
9. Chạy lại từ clean workspace hoặc CI-like environment.
10. Đảm bảo report mới có cùng mismatch path/reason như report ban đầu.

Nếu lỗi chỉ xảy ra khi nhiều tests chạy song song, không thể rút MRE thành một test đơn chạy tuần tự rồi tuyên bố đã tái hiện. Khi đó điều kiện concurrency/resource sharing là một phần của MRE.

## 12. MRE cho lỗi HTTP contract

Giả sử Pact interaction yêu cầu:

~~~http
GET /api/products/KB-42
Accept: application/json
~~~

Expected:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "KB-42",
  "available": true
}
~~~

Actual:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "KB-42",
  "available": "true"
}
~~~

MRE có thể gồm:

~~~text
mre/
  README.md
  contract/
    product-interaction.json
  provider/
    ProductController.java
    ProductResponse.java
  test/
    ProductContractReproductionTest.java
  fixtures/
    product-KB-42.json
  versions.txt
~~~

Không nhất thiết phải có đủ mọi file nếu dependency đã có thể lấy từ artifact bất biến. README cần ghi:
- JDK/build tool versions.
- Plugin/framework versions.
- Lệnh chạy.
- Expected mismatch.
- Actual mismatch.
- Contract/stub/provider version.
- Profile/config cần thiết.

Ví dụ command minh họa:

~~~bash
./gradlew test --tests "*ProductContractReproductionTest"
~~~

Tên test và task phải khớp project thực tế. Nếu dùng Maven, ghi goal/profile chính xác của module provider. Không gửi một command tổng quát như mvn test nếu nó chạy hàng trăm tests và không chỉ ra failure cần tái hiện.

## 13. MRE cho Spring Cloud Contract generated provider test

Với SCC, bắt đầu từ một generated test cụ thể. Giữ:
- Contract DSL source.
- Provider base class.
- Provider controller/handler đang được gọi.
- Provider state fixture.
- Test dependencies và plugin versions.
- HTTP mode (MockMvc, WebTestClient hoặc explicit target).
- Generated test report.

Một cấu trúc rút gọn:

~~~text
mre-scc/
  README.md
  contracts/
    get-product.groovy
  src/
    main/java/
      ProductController.java
    test/java/
      ContractVerifierBase.java
      ProductStateSetup.java
  build.gradle
~~~

Generated source có thể được tái tạo trong build output. Không cần commit một generated Java file đã bị sửa tay. README có thể ghi task/goal generate và test task để người nhận tái tạo source từ contract.

Nếu failure chỉ xảy ra trong generated test, report cần ghi class/method do plugin sinh. Nếu test không được generate, đó là một MRE khác: giữ contract file, include/exclude configuration và plugin discovery log; không dựng một Java assertion giả thay cho lỗi discovery.

## 14. MRE cho Pact consumer/provider verification

Pact MRE cần giữ:
- Pact file hoặc immutable Pact Broker identity.
- Consumer version.
- Provider version đang verify.
- Interaction description.
- Provider state.
- Plugin/driver version nếu dùng Pact plugin.
- Provider test harness và base URL/transport.
- Raw verification mismatch.

Một cấu trúc:

~~~text
mre-pact/
  README.md
  pacts/
    order-service-catalog-service.json
  provider/
    CatalogProviderApplication.java
    ProductStateHandler.java
  verification/
    CatalogPactVerificationTest.java
  versions.txt
~~~

Nếu dùng Pact Broker, không nhất thiết export một bản Pact rồi bỏ metadata. Ghi cả Pact identity/revision và version/branch metadata đã được verifier chọn. Khi cần tái hiện offline, lưu artifact được phép lưu cùng provenance; bảo đảm không vi phạm retention/access policy của Broker.

### Đừng tự sửa Pact JSON

Pact document là artifact được sinh từ consumer tests và được publish theo version. Nếu request expectation sai, sửa consumer test và publish Pact mới. Nếu provider implementation sai, sửa provider. Không chỉnh JSON trực tiếp rồi gọi nó là Pact được consumer tạo; điều đó phá traceability.

## 15. MRE cho messaging contract

Với event/message, ngoài payload cần giữ:
- Label hoặc interaction identifier.
- Destination/topic/queue.
- Message headers.
- Key/partition metadata nếu liên quan.
- Serialization/content type.
- Consumer group/binding.
- Provider state hoặc producer trigger nếu verification phía provider.
- Correlation/event ID.
- Async wait/timeout.
- Retry/ack behavior nếu đó là nguyên nhân.

Một MRE cho listener không nhận message cần phân biệt:
1. Stub trigger không tìm thấy label.
2. Trigger tìm thấy nhưng adapter không phát.
3. Adapter phát vào destination khác.
4. Listener không subscribe hoặc group/offset không nhận.
5. Listener nhận nhưng deserialize fail.
6. Listener xử lý nhưng side effect assertion chạy quá sớm.

Chỉ ghi “message timeout” sẽ không phân biệt được các tầng này. Hãy lưu trigger result, destination, received event/correlation ID và consumer log ở cùng timeline.

Nếu lỗi chỉ xảy ra khi queue có backlog hoặc consumer group rebalance, phải giữ broker/test-container configuration tương ứng. Thay broker thật bằng in-memory channel có thể làm lỗi biến mất và không còn là MRE của sự cố ban đầu.

## 16. MRE cho gRPC/Protobuf

Với gRPC, cần giữ:
- .proto source hoặc descriptor đúng version.
- Service/package/method.
- Request/response Protobuf fields.
- gRPC metadata.
- Status code/error details.
- Deadline và streaming mode.
- Pact plugin version nếu dùng plugin.
- grpc-java/protobuf runtime versions.
- Provider state và server test setup.

Một lỗi NOT_FOUND có thể do fixture thiếu; UNIMPLEMENTED có thể do server không đăng ký method hoặc chạy schema/service version cũ. Một lỗi parse có thể đến từ Protobuf field numbers/type chứ không phải JSON body.

MRE nên gọi đúng generated client stub hoặc Pact plugin transport tương ứng. Không thay native gRPC call bằng HTTP endpoint giả nếu lỗi xảy ra trên gRPC channel.

## 17. Giữ nguyên matcher khi rút gọn

Một sai lầm thường gặp là đơn giản hóa MRE bằng cách bỏ matcher khiến test fail. Ví dụ ban đầu:

~~~groovy
bodyMatchers {
    jsonPath('$.available', byType())
    jsonPath('$.id', byRegex('[A-Z]{2}-[0-9]+'))
}
~~~

Nếu MRE bỏ bodyMatchers và chỉ assert HTTP 200, test có thể pass. Nhưng nó không còn tái hiện lỗi type/format ban đầu.

Khi thu gọn, giữ:
- Matcher type/regex/equality.
- Required/optional field semantics.
- Header matchers.
- Query parameter matchers.
- Array ordering/multiplicity.
- Null/absent semantics.
- Content type/encoding rules.

Nếu matcher chính là nghi vấn, tạo một biến thể thử nghiệm riêng để so sánh, nhưng giữ bản MRE gốc bất biến để có baseline.

## 18. Giữ nguyên provider state và fixture tối thiểu

Một provider state có thể thiết lập database record, mock external dependency hoặc trạng thái domain. Khi rút gọn:
- Giữ đúng state handler được interaction gọi.
- Chỉ tạo dữ liệu mà request cần.
- Dùng ID ổn định và riêng.
- Commit transaction nếu server thread cần đọc.
- Không dùng fixture toàn cục phụ thuộc test khác.
- Ghi rõ cleanup.
- Nếu state handler gọi service ngoài, xác định service đó là một phần của failure hay có thể thay bằng fake.

Ví dụ state:

~~~java
@State("product KB-42 exists")
void productExists() {
    productRepository.save(
        new ProductEntity("KB-42", "Mechanical Keyboard", true)
    );
}
~~~

Ví dụ cần transaction/cleanup phù hợp. Nếu server xử lý request trên thread khác, transaction chưa commit trong test thread có thể làm fixture không nhìn thấy. MRE cần giữ transaction boundary tạo ra lỗi đó nếu đây là nguyên nhân.

## 19. Tạo MRE mà không tạo false failure

Một MRE quá nhỏ có thể fail vì setup bị thiếu chứ không phải lỗi ban đầu. Ví dụ:
- Bỏ security filter làm request đi qua khác production.
- Bỏ serializer custom làm JSON type thay đổi.
- Bỏ provider state làm endpoint trả 404.
- Dùng mock controller thay implementation.
- Thay HTTP adapter bằng gọi method trực tiếp.
- Chạy một test tuần tự trong khi lỗi cần concurrency.
- Bỏ header bắt buộc.
- Dùng stub artifact khác version.

Sau mỗi lần rút gọn, xác nhận:
- Mismatch path/reason có còn giống ban đầu?
- Expected/actual có cùng kiểu và giá trị không?
- Provider/consumer version có còn đúng?
- Test vẫn đi qua boundary cần kiểm tra không?
- Failure xảy ra ở cùng phase không?

Nếu không, bạn đang tạo một failure mới, không phải tái hiện failure cũ.

## 20. Phân biệt deterministic và flaky failure

Một lỗi deterministic lặp lại với cùng inputs. Flaky failure chỉ xuất hiện theo timing, scheduling, concurrency hoặc trạng thái môi trường.

Để phân loại:
- Chạy MRE nhiều lần với cùng version và fixture.
- Ghi duration và phase.
- Chạy tuần tự rồi chạy song song.
- Thử clean workspace và warm cache riêng biệt.
- Ghi port, consumer group, queue/offset hoặc database namespace.
- So sánh provider state setup/cleanup.
- Ghi retry count và timeout.

Không nên tăng timeout vô hạn để che flaky behavior. Nếu lỗi do race, cần MRE bảo toàn concurrency và log timeline.

### Ví dụ race condition

Hai tests cùng tạo order O-901:
- Test A trigger OrderConfirmed.
- Test B trigger OrderCancelled.
- Cùng listener cập nhật một projection.
- Assertion của A có thể đọc trạng thái CANCELLED.

Một MRE đúng cần hai triggers và shared resource nếu đó là điều kiện tạo race. Nếu đổi mỗi test thành ID riêng, lỗi biến mất; đó là một fix có thể hợp lý, nhưng trước khi fix cần chứng minh nguyên nhân bằng reproducer giữ shared ID.

## 21. Thu thập logs theo timeline

Khi nhiều service tham gia, sắp xếp evidence theo thời gian:

~~~text
10:15:01.120 consumer build started
10:15:02.044 pact interaction selected
10:15:02.181 provider state setup: product KB-42 exists
10:15:02.310 request sent: GET /api/products/KB-42
10:15:02.344 provider response received: 200
10:15:02.345 response matcher failed at $.available
10:15:02.351 verification marked FAILED
~~~

Đây là timeline minh họa. Trong thực tế, cần timezone/clock source nhất quán; đồng hồ các container có thể lệch nhau. Correlation ID, trace ID và build/run ID giúp liên kết logs đáng tin cậy hơn timestamp đơn thuần.

Không thu thập toàn bộ debug logs nếu chứa authorization tokens, cookies, PII hoặc secrets. Lọc và redacted có chủ đích; giữ bản raw ở storage có access control nếu cần cho incident response.

## 22. Bảo vệ secrets và dữ liệu nhạy cảm

Matching reports và MRE thường chứa request/response payload. Trước khi chia sẻ:
- Xóa hoặc thay Authorization/Bearer tokens.
- Xóa cookies/session IDs.
- Thay email, phone, address và personal identifiers bằng fixture giả.
- Không đưa private keys, certificates hoặc passwords vào archive.
- Không chia sẻ database dumps thật.
- Không log customer payload đầy đủ nếu không cần.
- Giữ field names/types và quan hệ dữ liệu để vẫn tái hiện behavior.
- Ghi rõ giá trị nào đã được redacted.

Ví dụ redaction:

~~~http
Authorization: Bearer <REDACTED>
X-Tenant-Id: tenant-test-17
X-Correlation-Id: corr-mre-001
~~~

Dùng dữ liệu tổng hợp thay vì chỉ che một phần token thật. Nếu cần giữ tính duy nhất, thay bằng một ID giả ổn định và cập nhật mọi tham chiếu liên quan.

### Redaction không được phá semantics

Nếu lỗi phụ thuộc vào độ dài token, claim, tenant mapping hoặc format ID, thay bằng REDACTED có thể làm mất failure. Hãy tạo synthetic value có cùng cấu trúc/đặc tính nhưng không chứa secret thật, và ghi lại phép biến đổi trong MRE README.

## 23. So sánh local và CI

Một MRE có thể pass local nhưng fail CI do:
- JDK hoặc timezone khác.
- Locale/encoding khác.
- Spring profile khác.
- Dependency/plugin version khác.
- Stub artifact/Pact revision khác.
- Test order/concurrency khác.
- Port conflict.
- Broker/database state khác.
- Cache hoặc repository metadata khác.
- CI skip/filter task khác local.

Tạo bảng so sánh:

| Thuộc tính | Local | CI |
|---|---|---|
| Commit | SHA | SHA |
| JDK | version | version |
| Build tool | version | version |
| SCC/Pact version | version | version |
| Consumer/provider version | version | version |
| Stub/Pact identity | coordinate/revision | coordinate/revision |
| Spring profiles | list | list |
| Test task | exact command | job command |
| Parallelism | forks/workers | forks/workers |
| Environment | local/test container | CI service/container |
| Result | PASS/FAIL | PASS/FAIL |

Đừng ghi “same code” rồi bỏ qua các cột còn lại. Code giống nhau không có nghĩa inputs và runtime giống nhau.

### Chạy lại trên clean workspace

Nếu có thể, chạy MRE từ checkout sạch với dependency lock/cache policy được ghi rõ. Nếu lỗi biến mất khi clean, điều đó gợi ý generated outputs, stale local artifacts hoặc untracked configuration. Ghi lại sự khác biệt thay vì xóa cache mà không lưu evidence.

## 24. Đọc JUnit XML và test reports

JUnit XML thường chứa:
- Suite/class name.
- Testcase name.
- Time/duration.
- Failure/error message.
- Stack trace.
- Skipped marker.

Khi trích report:
1. Xác định đúng test case.
2. Ghi suite/class/method.
3. Copy failure message và stack trace liên quan.
4. Giữ test duration và skipped state.
5. Liên kết với build/task.
6. Không chỉ copy tổng số tests.

Một report summary minh họa:

~~~text
tests: 42
passed: 40
failed: 1
skipped: 1
errors: 0
duration: 18.4s

failed:
  class: ContractVerifierTest
  method: validate_getProduct
  reason: JSON mismatch at $.available
~~~

Nếu test bị skipped, ghi lý do. Đừng gộp skipped vào passed hoặc chỉ nói “1 failure” mà bỏ mất một test chưa được thực thi.

## 25. Báo cáo mismatch theo từng loại

### 25.1. Status mismatch

Ghi expected/actual HTTP status, endpoint, response headers và provider version. Xác minh status là một phần consumer contract hay một example cũ.

### 25.2. Header mismatch

Ghi tên header, expected/actual value, case/normalization, media type và interceptor behavior. Redact auth data.

### 25.3. Body mismatch

Ghi JSON path, expected/actual type/value, matcher và serializer. Giữ absent/null distinction và array ordering.

### 25.4. Request mismatch

Ghi method/path/query/headers/body mà consumer thực sự gửi. Nếu provider verification nhận request từ generated test, ghi contract source identity và generated test method.

### 25.5. Provider state failure

Ghi state name, setup handler, fixture ID, transaction/commit behavior và exception. Không gán lỗi state setup thành response mismatch nếu request chưa được gửi.

### 25.6. Message mismatch

Ghi label/interaction, destination, headers, payload, key, consumer group, trigger/producer source và processing result. Nếu timeout, ghi từng mốc trigger/sent/received/handled.

### 25.7. gRPC mismatch

Ghi fully qualified service/method, request/response fields, metadata, gRPC status, error details, deadline và plugin/runtime version. Đừng chỉ ghi HTTP/2 transport status.

## 26. MRE có thể chứa nhiều biến thể, nhưng một baseline phải rõ

Đôi khi muốn kiểm tra giả thuyết:
- Matcher exact so với type matcher.
- Header có mặt so với header vắng.
- Provider state committed so với uncommitted.
- Stub version cũ so với mới.
- Test tuần tự so với parallel.

Giữ một baseline reproducer tái hiện lỗi ban đầu. Các biến thể nên được đặt tên và mô tả riêng:

~~~text
mre/
  baseline/
  variants/
    exact-vs-type-matcher/
    old-vs-new-stub/
    sequential-vs-parallel/
~~~

Không thay đổi baseline trong khi điều tra mà không lưu snapshot. Nếu mỗi lần sửa MRE lại khác, nhóm sẽ không biết giả thuyết nào đã được kiểm chứng.

## 27. Xác nhận fix bằng cùng reproducer

Sau khi có fix:
1. Chạy lại MRE ban đầu với inputs cố định.
2. Xác nhận mismatch đã biến mất.
3. Kiểm tra không xuất hiện một mismatch khác bị che bởi matcher quá rộng.
4. Chạy test ở mức module/suite phù hợp.
5. Chạy provider verification hoặc consumer Pact verification theo boundary bị ảnh hưởng.
6. Ghi commit chứa fix.
7. Lưu report PASS mới và liên kết với report FAIL ban đầu.
8. Xác nhận CI dùng đúng artifact/version.
9. Nếu fix thay contract, publish contract artifact mới và verify consumer/provider versions cần hỗ trợ.
10. Đóng incident/ticket với nguyên nhân và bằng chứng.

**MRE PASS chỉ chứng minh failure cụ thể đã được sửa trong điều kiện MRE.** Nó không tự chứng minh toàn bộ module hoặc mọi consumer tương thích. Cần chạy phạm vi regression phù hợp.

## 28. Ví dụ đầy đủ: JSON boolean bị serialize thành string

### Failure ban đầu

Contract:

~~~json
{
  "id": "KB-42",
  "available": true
}
~~~

Provider response:

~~~json
{
  "id": "KB-42",
  "available": "true"
}
~~~

Matching report:

~~~text
interaction: Fetch product by identifier
path: $.available
expected type: boolean
actual type: string
provider state: product KB-42 exists
provider version: catalog-2.4.2
consumer version: order-4.8.0
result: FAILED
~~~

### MRE

Chỉ giữ:
- Một contract interaction.
- Product DTO/serializer.
- Một provider state cho KB-42.
- Một generated provider test hoặc Pact verification test.
- Các dependency versions đã pin.

### Giả thuyết

DTO field có thể được khai báo là String hoặc serializer custom biến boolean thành string. Kiểm tra actual response trước khi kết luận.

### Fix và xác minh

Nếu contract yêu cầu JSON boolean và consumer phụ thuộc kiểu này, sửa provider DTO/serializer. Regenerate/run tests, xác nhận actual JSON có boolean true, rồi chạy regression suite. Không sửa contract matcher thành “any string or boolean” nếu không có quyết định API change.

## 29. Ví dụ đầy đủ: 404 do provider state không commit

### Failure ban đầu

Generated provider test gửi GET đúng path nhưng nhận 404. State setup log cho thấy product được tạo trong transaction test.

### MRE cần giữ

- State handler.
- Repository/database test setup.
- HTTP mode và server thread.
- Generated test.
- Transaction boundaries.

### Giả thuyết

Nếu HTTP request chạy trên thread khác, transaction chưa commit trong test thread có thể khiến provider endpoint không thấy fixture.

### Điều tra

1. Xác nhận state handler chạy trước request.
2. Xác nhận fixture được persist.
3. Kiểm tra transaction commit.
4. Kiểm tra datasource/profile mà server dùng.
5. Kiểm tra ID và tenant.
6. Quan sát query log nếu cần.

### Fix và xác minh

Điều chỉnh state setup/transaction để fixture visible đúng thời điểm, đồng thời cleanup dữ liệu do test sở hữu. Không đổi expected status thành 404 và không tạo fixture toàn cục phụ thuộc thứ tự test.

## 30. Ví dụ đầy đủ: message trigger có nhưng consumer timeout

### Failure ban đầu

Stub Runner trigger label order-confirmed trả thành công, nhưng consumer projection không được cập nhật trong timeout.

Report cần có:
- Stub artifact/version.
- Label.
- Destination.
- Message headers/body.
- Trigger timestamp.
- Adapter publish evidence.
- Listener receive evidence.
- Consumer group/binding.
- Handler exception hoặc deserialize log.
- Timeout value.

### Thu gọn

Giữ một label, một message, một listener, một fixture và một assertion. Nếu lỗi chỉ xảy ra với broker container, giữ broker test container thay vì thay bằng in-memory channel.

### Các giả thuyết

- Destination mismatch.
- Listener không subscribe.
- Consumer group/offset đã đọc message trước đó.
- Content-Type/schema không đúng.
- Handler fail trước side effect.
- Assertion timeout quá ngắn.
- Message bị xử lý nhưng fixture ID khác.

MRE nên giúp phân biệt các giả thuyết bằng log/correlation ID và observable side effect, không chỉ tăng timeout.

## 31. Ví dụ đầy đủ: Pact verification local pass, CI fail

### Failure ban đầu

Local dùng provider stub/implementation version A; CI dùng provider version B hoặc Pact revision khác. Một mismatch xuất hiện dù consumer commit giống nhau.

### Evidence cần khóa

- Consumer version và Pact revision.
- Provider version.
- Branch/tag/deployed metadata nếu selector dùng chúng.
- Plugin/driver version.
- Provider state.
- JDK/build tool.
- CI job selection/selector configuration.
- Raw verification mismatch.

### MRE

Tải đúng Pact revision và chạy provider verification với exact provider artifact/build. Nếu exact pair vẫn fail trên CI nhưng pass local, so sánh runtime/profile/fixtures. Nếu pair khác nhau, kết quả có thể là do CI chọn đúng một Pact/provider combination mà local chưa kiểm tra.

Không đổi Pact selector để bỏ interaction fail chỉ nhằm làm CI xanh. Xác định consumer/provider version nào cần hỗ trợ và áp dụng compatibility policy.

## 32. Template matching report

Có thể dùng template sau trong issue hoặc CI artifact summary. Đây là format do nhóm định nghĩa, không phải output mặc định của Pact hay Spring Cloud Contract.

~~~yaml
failure:
  id: "CT-1842"
  timestamp: "2026-12-12T10:15:02Z"
  pipeline:
    name: "provider-verification"
    run: "build-1842"
    commit: "def456"
    branch: "main"

contract:
  tool: "Pact"
  interaction: "Fetch product by identifier"
  artifact_or_revision: "pact-revision-or-artifact-id"
  consumer:
    name: "order-service"
    version: "4.8.0+abc123"
  provider:
    name: "catalog-service"
    version: "2.4.2+def456"

execution:
  result: "FAILED"
  test: "CatalogPactVerificationTest"
  provider_state: "product KB-42 exists"
  runtime:
    jdk: "17"
    build_tool: "Gradle"
    profile: "contractTest"

mismatch:
  location: "$.available"
  matcher: "type"
  expected:
    type: "boolean"
    value: true
  actual:
    type: "string"
    value: "true"

evidence:
  raw_report: "artifact://verification-report"
  logs: "artifact://provider-test-log"
  reproducer: "artifact://mre.zip"
  redacted: true
~~~

Giá trị là ví dụ. Không đưa credentials, token hoặc customer data vào template. Nếu report có nhiều mismatches, biểu diễn thành danh sách riêng thay vì chỉ giữ mismatch đầu tiên.

## 33. Template MRE README

~~~markdown
# Minimal reproducer

## Failure
- Ticket:
- First failing build:
- Interaction:
- Exact mismatch:

## Versions
- Consumer commit/version:
- Provider commit/version:
- Contract/Pact revision:
- Stub artifact coordinates:
- JDK:
- Build tool:
- Pact/SCC plugin and runtime versions:

## Preconditions
- Active profile:
- Provider state:
- Fixture:
- Messaging destination or HTTP target:
- Required environment variables (names only):

## Reproduce
1. Checkout/pull the exact MRE revision.
2. Resolve the pinned artifacts.
3. Run the single test command below.

Command:
<exact command>

## Expected
<expected result>

## Actual
<actual result>

## Evidence
- Raw report:
- Relevant logs:
- Redaction notes:

## Fix verification
- Fix commit:
- MRE result after fix:
- Broader regression result:
~~~

Một MRE README nên chạy được bởi người chưa tham gia incident. Nếu cần biến môi trường, ghi tên và cách cung cấp synthetic value; không ghi secret value.

## 34. Những điều không nên làm khi thu thập report

| Sai lầm | Vì sao gây hại | Cách làm đúng |
|---|---|---|
| Chỉ chụp dòng stack trace cuối | Mất interaction và expected/actual | Lưu raw report và context |
| Chỉ ghi “contract mismatch” | Không xác định path/matcher | Ghi interaction và mismatch location |
| Rerun trước khi lưu artifacts | Có thể mất evidence ban đầu | Freeze run identity và tải report trước |
| Dùng latest stub khi tái hiện | Đầu vào có thể đã đổi | Pin exact artifact/revision |
| Sửa generated test để pass | Mất source of truth | Sửa contract/config/implementation |
| Bỏ matcher trong MRE | Không còn cùng failure | Giữ matcher ban đầu |
| Thay provider thật bằng mock | Loại bỏ implementation đang nghi ngờ | Giữ boundary cần xác minh |
| Bỏ provider state | Tạo 404 giả | Giữ state tối thiểu |
| Chạy tuần tự khi lỗi cần concurrency | Không tái hiện race | Giữ điều kiện song song |
| Copy payload có secret | Rò rỉ dữ liệu | Synthetic fixture và redaction |
| Chỉ lưu bản redacted đã biến đổi | Có thể mất semantics | Giữ raw có kiểm soát và redacted copy |
| Gộp SKIPPED vào PASS | Tạo false confidence | Báo từng trạng thái |
| Chỉ chạy MRE rồi đóng toàn bộ issue | MRE không bao phủ suite | Chạy regression scope phù hợp |

## 35. Checklist trước khi gửi report cho team khác

- [ ] Có build/run ID, commit và timestamp.
- [ ] Có consumer/provider versions.
- [ ] Có Pact revision hoặc SCC contract identity.
- [ ] Có stub artifact coordinates nếu dùng Stub Runner.
- [ ] Có plugin/framework/JDK/build tool versions.
- [ ] Xác định chính xác interaction và test name.
- [ ] Có expected và actual nguyên kiểu dữ liệu.
- [ ] Có mismatch path và matcher.
- [ ] Có provider state/fixture evidence.
- [ ] Có active profile, HTTP mode hoặc messaging adapter.
- [ ] Có raw report và logs liên quan.
- [ ] Phân biệt FAIL/SKIPPED/NOT GENERATED.
- [ ] Có link đến MRE hoặc command tái hiện.
- [ ] MRE giữ matcher và failure mechanism ban đầu.
- [ ] MRE pin dependencies/stub/Pact versions.
- [ ] Secrets/PII đã được redacted an toàn.
- [ ] Ghi rõ phần nào đã biến đổi để redaction.
- [ ] Local/CI differences được ghi nếu có.
- [ ] Không chỉnh trực tiếp generated artifacts hoặc Pact documents.
- [ ] Người khác có thể chạy lại và quan sát cùng mismatch.

## 36. Bài tập tình huống

### Tình huống A — Expected boolean, actual string

Report chỉ ghi “body mismatch”. Consumer và provider không thống nhất lỗi ở field nào.

**Phân tích:** Thu thập JSON path, expected/actual types, matcher, serializer và provider version. Tạo MRE một endpoint/interaction và DTO liên quan; giữ nguyên matcher type.

### Tình huống B — 404 chỉ xảy ra trên CI

Local pass, CI fail. Provider state setup tạo record nhưng test request không tìm thấy.

**Phân tích:** Thu thập datasource/profile, transaction boundaries, server mode, tenant và fixture ID. MRE cần giữ provider state và thread boundary; kiểm tra commit/visibility thay vì đổi status expectation.

### Tình huống C — Pact mismatch biến mất khi rerun

Build đầu tiên fail, build thứ hai pass. CI dùng dynamic provider selector.

**Phân tích:** Lưu report trước rerun, exact Pact revision/provider version và resolved artifact. So sánh pair versions; pin pair để tái hiện.

### Tình huống D — Consumer message test timeout

Stub trigger trả thành công nhưng projection không đổi.

**Phân tích:** Report phải phân biệt trigger, dispatch, receive, deserialize và handler completion. MRE giữ label, destination, consumer group, correlation ID và async timeout.

### Tình huống E — Một generated test bị skipped

Build báo 0 failures nên nhóm kết luận provider đã verified.

**Phân tích:** Thu thập test report và trạng thái skipped/ignored/in-progress. Không tính skipped thành PASS. Kiểm tra contract inventory và release policy.

### Tình huống F — MRE pass sau khi bỏ matcher

Developer bỏ type matcher để test chạy xanh.

**Phân tích:** MRE đã mất failure mechanism ban đầu. Khôi phục matcher, giữ baseline reproducer và tạo biến thể riêng nếu cần chứng minh matcher là nguyên nhân.

### Tình huống G — Report chứa Authorization token

Log CI có raw request header và được đính kèm ticket công khai.

**Phân tích:** Thu hồi/rotate credential theo quy trình incident, hạn chế quyền truy cập artifact và thay token bằng synthetic value. Giữ raw evidence trong nơi bảo vệ nếu còn cần.

### Tình huống H — MRE không tái hiện lỗi concurrency

Original suite chạy 8 workers và fail; MRE chạy một test tuần tự và pass.

**Phân tích:** Concurrency là một phần điều kiện lỗi. Giữ shared resource, scheduling hoặc parallelism tối thiểu đủ tái hiện; ghi test IDs và timeline.

### Tình huống I — Pact Broker chọn Pact khác local

Local verify một Pact revision, CI verify revision mới hơn do branch selector.

**Phân tích:** Ghi Pact identity/revision, consumer version, branch metadata và selector policy. Tái hiện với exact revision/provider pair; không thay selector để né mismatch.

### Tình huống J — MRE dùng stub artifact stale

Provider đã sửa contract nhưng consumer MRE vẫn tải stub cũ từ local repository.

**Phân tích:** Ghi resolved coordinates/digest và mode CLASSPATH/LOCAL/REMOTE. Publish/pin artifact mới, tái chạy và giữ cả report cũ lẫn mới để thấy input change.

## Kết luận

Báo cáo so khớp tốt phải nối được **interaction, expectation, observation, version, provider state và execution result**. MRE tốt phải giữ đúng matcher, adapter, fixture và điều kiện môi trường tạo ra lỗi, đồng thời loại bỏ phần không liên quan để người khác có thể tái hiện bằng một lệnh rõ ràng.

Trong workflow Java/Spring contract testing, hãy lưu raw Pact/SCC reports trước khi rerun, ghi chính xác consumer/provider/stub versions, phân biệt test fail với skipped hoặc not generated, và redact payload theo cách vẫn giữ semantics. Sau khi sửa, chạy lại cùng MRE rồi chạy regression scope phù hợp. Nhờ đó nhóm có thể chuyển từ một thông báo CI mơ hồ sang bằng chứng cụ thể, một ví dụ tái lập và một quyết định sửa đổi có thể review.

