# Lập hồ sơ gồm hợp đồng, phiên bản, kết quả xác minh và ma trận tương thích

## 1. Mục tiêu và bối cảnh

Một bài contract test chạy thành công chỉ tạo ra một phần bằng chứng. Khi cần quyết định có thể triển khai một phiên bản service hay không, nhóm còn phải biết:

- Hợp đồng nào đã được tạo và đang được áp dụng;
- Hợp đồng thuộc consumer/provider nào;
- Hợp đồng được tạo từ commit và branch nào;
- Provider version nào đã xác minh hợp đồng;
- Kết quả xác minh thuộc đúng build sắp triển khai hay không;
- Consumer/provider versions nào đang được deploy hoặc còn được hỗ trợ;
- Cặp phiên bản nào tương thích, chưa có bằng chứng hoặc đã xác minh thất bại.

Tập hợp các thông tin và artifact này tạo thành **hồ sơ contract (contract dossier)**. Hồ sơ giúp reviewer, release manager và pipeline truy nguyên quyết định tương thích thay vì dựa vào một dấu tick "tests passed".

Bài thuộc chương **Thực hành tổng hợp** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ viết consumer interactions đến provider verification và sinh stub. Người học cũng cần cô lập dữ liệu, quản lý phiên bản hợp đồng, phát hiện thay đổi phá vỡ tích hợp và kết nối kiểm thử với CI/CD.

Trong bài này, ta xây dựng hồ sơ cho hệ thống có catalog-service cung cấp thông tin sản phẩm và các consumer như order-service, checkout-service và reporting-service. Ta sẽ dùng Pact Broker để quản lý pact versions, provider verification results và deployment records; đồng thời lưu bằng chứng Spring Cloud Contract (SCC) khi dự án sử dụng workflow provider-owned contracts.

Sau bài học, bạn có thể:

1. Thiết kế cấu trúc hồ sơ contract có thể truy vết;
2. Phân biệt application version, contract content, pact version, provider verification và deployment record;
3. Tạo ma trận tương thích từ dữ liệu Pact Broker;
4. Phân tích trạng thái compatible, failed, unknown và stale;
5. Dùng can-i-deploy trước release/deploy;
6. Lưu bằng chứng SCC mà không nhầm với Pact Broker verification;
7. Tổ chức CI để publish đúng artifact, đúng version và đúng branch;
8. Viết release dossier đủ thông tin để audit một quyết định triển khai.

## 2. Vì sao cần một hồ sơ thay vì chỉ lưu file hợp đồng?

Một file pact mô tả interaction giữa một consumer và provider. Nhưng file đó không tự chứng minh provider build đang chạy đã đáp ứng interaction. Provider verification result mới là bằng chứng cho một cặp phiên bản cụ thể.

Ví dụ:

~~~text
order-service version 8f31a2c
       |
       | pact: GET /api/products/SKU-123
       v
catalog-service version 91bc7e0
       |
       | provider verification: PASS
       v
Pact Broker
       |
       v
Compatibility decision
~~~

Nếu chỉ lưu pact JSON, reviewer không biết:

- Pact được tạo từ order-service commit nào;
- catalog-service version nào đã verify;
- verification chạy trên application build nào;
- consumer version đó đang deployed hay chỉ là branch thử nghiệm;
- provider version sắp deploy có phải version đã được verify hay không.

Hồ sơ liên kết các artifact và sự kiện vòng đời thành một chuỗi bằng chứng. Nó trả lời được "ai yêu cầu behavior gì, build nào đã đáp ứng, phiên bản nào đang chạy và quyết định triển khai dựa trên dữ liệu nào".

## 3. Kiến trúc ví dụ và phạm vi hồ sơ

Giả sử có một provider và ba consumer:

| Participant | Vai trò | Interaction tiêu biểu |
| --- | --- | --- |
| catalog-service | Provider | Tra cứu sản phẩm theo SKU |
| order-service | Consumer | Đọc tên, giá, currency và trạng thái sản phẩm |
| checkout-service | Consumer | Kiểm tra sản phẩm có thể thanh toán |
| reporting-service | Consumer | Đọc danh sách sản phẩm để lập báo cáo |

Mỗi consumer có thể phụ thuộc một tập field/behavior khác nhau. order-service có thể cần giá và active; reporting-service chỉ cần SKU và tên; checkout-service còn cần currency. Không nên gộp các nhu cầu đó thành một "consumer version" chung.

Hồ sơ của catalog-service cần liên kết:

- Pact do từng consumer publish;
- Consumer version và branch;
- Provider version và branch;
- Provider verification result;
- Consumer/provider deployment records;
- Compatibility matrix;
- Quyết định can-i-deploy;
- SCC contract/stub artifact nếu provider dùng SCC;
- Thông tin build, commit và nguồn CI.

## 4. Các loại version phải phân biệt

Một trong những lỗi quản trị phổ biến là dùng từ "version" cho nhiều thứ khác nhau.

| Loại version | Ví dụ | Nó nhận diện điều gì? |
| --- | --- | --- |
| Application version | catalog-service 5.8.0 | Bản build/phát hành ứng dụng |
| Source revision | Git SHA 91bc7e0 | Trạng thái source code cụ thể |
| Pacticipant version | catalog-service / 91bc7e0 | Phiên bản participant được Broker ghi nhận |
| Pact content/version | Pact giữa order-service và catalog-service | Nội dung contract được tạo bởi consumer version |
| Provider verification version | catalog-service / 91bc7e0 | Provider build đã chạy verification |
| SCC artifact version | com.acme:catalog-service:5.8.0:stubs | Artifact contract/stub được publish |
| Schema version | Avro subject version 4 | Phiên bản schema dưới subject |
| Deployment record | 91bc7e0 deployed to production | Sự kiện một participant version được triển khai |

Các version này có thể liên hệ nhưng không tự động đồng nhất. Ví dụ application release 5.8.0 có thể được build từ Git SHA 91bc7e0; Pact Broker thường dùng SHA làm participant version để truy nguyên chính xác. SCC stub artifact có thể dùng version 5.8.0 nhưng phải có metadata nối nó với cùng source revision.

Không dùng tag latest làm định danh duy nhất cho bằng chứng. Tag có thể di chuyển; version bất biến giúp tái tạo quyết định.

## 5. Hồ sơ contract gồm những gì?

Một hồ sơ đầy đủ thường có sáu nhóm:

1. **Contract artifacts:** Pact files, SCC contract sources, OpenAPI/schema nếu thuộc phạm vi;
2. **Provenance:** participant, version, commit, branch, build URL và thời điểm tạo;
3. **Verification evidence:** provider verification result, test report, verifier version và logs đã lọc dữ liệu nhạy cảm;
4. **Compatibility matrix:** các consumer/provider version pairs và trạng thái của từng cặp;
5. **Deployment state:** version đang deployed/released ở từng environment;
6. **Decision record:** kết quả can-i-deploy, policy áp dụng, người/pipeline quyết định và ngoại lệ được phê duyệt.

Ví dụ cấu trúc lưu hồ sơ nội bộ:

~~~text
contract-dossier/
  participants/
    catalog-service/
      versions/
        91bc7e0/
          build-metadata.json
          provider-verification-summary.json
          scc-stub-coordinate.txt
  contracts/
    order-service/
      8f31a2c/
        pact-reference.json
    checkout-service/
      1a7d92b/
        pact-reference.json
  decisions/
    production/
      catalog-service-91bc7e0.json
  reports/
    compatibility-matrix.csv
~~~

Đây là cấu trúc minh họa để tổ chức hồ sơ/report. Pact Broker vẫn là nguồn dữ liệu chuyên biệt cho Pact versions, verification results, branches và deployments nếu nhóm dùng Broker; không nên tự xây một kho thứ hai rồi để hai nơi trở thành nguồn sự thật cạnh tranh.

## 6. Pacticipant, pact và provider verification

Trong Pact Broker:

- **Pacticipant** là ứng dụng tham gia quan hệ contract, ví dụ order-service hoặc catalog-service.
- **Pact** là contract giữa consumer và provider.
- **Consumer version** nhận diện build đã tạo/publish pact.
- **Provider version** nhận diện build đã chạy provider verification.
- **Verification result** ghi nhận provider version đã pass/fail một pact version cụ thể.

Một pact có thể được publish từ nhiều consumer versions. Nội dung pact có thể giống nhau hoặc thay đổi. Broker lưu các version và quan hệ giữa chúng để chọn contract cần verify và tính compatibility.

Provider verification phải chạy trên provider application thực của build đang xét. Một test chỉ chạy mock provider không chứng minh provider implementation đã đáp ứng pact.

## 7. Tạo định danh participant version ổn định

Version identifier nên:

- Bất biến;
- Có thể truy về source revision;
- Được dùng nhất quán trong publish pact, provider verification và deployment record;
- Không phụ thuộc tên máy developer;
- Không bị tái sử dụng cho hai build có source khác nhau.

Git commit SHA thường phù hợp:

~~~text
PACT_CONSUMER_VERSION=8f31a2c
PACT_PROVIDER_VERSION=91bc7e0
GIT_BRANCH=main
~~~

Nếu tổ chức dùng application version như 5.8.0, cần bảo đảm mỗi version chỉ đại diện một artifact bất biến. Không build lại cùng version với code khác sau khi đã publish verification.

Nên lưu đồng thời:

~~~json
{
  "application": "catalog-service",
  "applicationVersion": "5.8.0",
  "sourceRevision": "91bc7e0",
  "branch": "main",
  "buildNumber": "1842",
  "artifactDigest": "sha256:example-digest",
  "builtAt": "2026-12-12T09:00:00Z"
}
~~~

Digest ở đây là ví dụ về provenance metadata. Không đưa token, password hoặc secret vào hồ sơ.

## 8. Branch, tag, release và deployment khác nhau thế nào?

Branch biểu thị dòng phát triển; tag thường đánh dấu một mốc source/release; deployment record biểu thị version đã được triển khai tới environment. Chúng không thể thay thế nhau.

| Khái niệm | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Branch | main, release/5.x | Version thuộc dòng phát triển nào? |
| Tag | v5.8.0 | Mốc source/release nào được đánh dấu? |
| Pacticipant version | 91bc7e0 | Build cụ thể nào được kiểm tra? |
| Release record | catalog 5.8.0 released | Version nào đã được phát hành? |
| Deployment record | catalog 91bc7e0 deployed to production | Version nào đang chạy ở environment? |

Một commit trên main chưa chắc đã được deploy. Một version đã được deploy staging chưa chắc đã được release production. Broker selectors và deployment records cần phản ánh trạng thái thật để ma trận tương thích có ý nghĩa.

## 9. Publish pact với version và branch

Consumer pipeline chạy Pact tests và publish artifact cùng version/branch. Ví dụ lệnh minh họa với Pact Broker CLI:

~~~bash
pact-broker publish ./target/pacts \
  --consumer-app-version=8f31a2c \
  --branch=main \
  --broker-base-url=https://pact-broker.example.internal \
  --broker-token="$PACT_BROKER_TOKEN"
~~~

Tên option và cách xác thực cần đối chiếu phiên bản Pact Broker CLI đang pin. Mục tiêu của bước này là:

- Publish pact được tạo từ đúng build;
- Gắn consumer version bất biến;
- Gắn branch tương ứng;
- Gửi tới Broker đúng environment;
- Không ghi token vào command history/log công khai.

Không publish pact cũ còn sót trong thư mục build. Consumer pipeline phải bảo đảm artifact được tạo từ source revision hiện tại.

## 10. Publish verification result từ provider

Provider CI cần:

1. Chọn pact versions cần verify;
2. Khởi động provider application đúng build;
3. Chuẩn bị provider states;
4. Chạy verifier;
5. Publish verification result với provider version/branch tương ứng.

Ví dụ cấu hình minh họa trong Pact JVM provider verification:

~~~java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CatalogProviderVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

Provider version, branch, Broker URL, token, selectors và tùy chọn publish result cần được cấu hình theo Pact JVM version của dự án. Đừng chỉ publish kết quả test dưới một version khác với artifact sắp deploy.

## 11. Provider state và bằng chứng có thể tái tạo

Provider state mô tả điều kiện dữ liệu cần có trước khi verify một interaction. Ví dụ:

~~~text
Given: SKU-123 exists and is active
When: GET /api/products/SKU-123
Then: 200 with product response
~~~

Hồ sơ verification nên ghi:

- State name;
- Fixture dataset/version;
- Cách setup/cleanup;
- Database/container profile;
- Provider build version;
- Test execution ID;
- Kết quả interaction.

Không cần lưu dữ liệu production thật vào dossier. Có thể lưu fixture identifier hoặc seed version, miễn đủ để tái tạo và không lộ thông tin nhạy cảm.

Nếu provider state phụ thuộc một interaction trước đó, kết quả có thể phụ thuộc thứ tự chạy. Mỗi state nên tự chuẩn bị dữ liệu cần thiết và có thể chạy độc lập.

## 12. Verification result không chỉ là PASS/FAIL

Một kết quả verification cần được hiểu theo ít nhất các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Verified success | Provider version đã xác minh pact version và pass |
| Verified failure | Provider version đã chạy verification nhưng có interaction fail |
| Not verified / unknown | Chưa có bằng chứng verification cho cặp version cần xét |
| Pending | Verification đang chạy hoặc chưa được publish |
| Stale evidence | Có kết quả nhưng thuộc provider/consumer version cũ, không đại diện build hiện tại |

Tên trạng thái hiển thị cụ thể tùy Broker/API/CLI. Về quyết định release, **unknown không đồng nghĩa pass**. Một cặp version chưa có verification result không thể được xem là đã chứng minh tương thích.

Verification result gắn với cặp consumer pact version và provider version. Nếu provider code thay đổi sau khi verify, kết quả cũ không tự động chứng minh build mới.

## 13. Cấu trúc một verification record trong dossier

Ví dụ summary nội bộ:

~~~json
{
  "provider": "catalog-service",
  "providerVersion": "91bc7e0",
  "providerBranch": "main",
  "consumer": "order-service",
  "consumerVersion": "8f31a2c",
  "consumerBranch": "main",
  "pactPublishedAt": "2026-12-12T08:10:00Z",
  "verifiedAt": "2026-12-12T09:12:00Z",
  "result": "success",
  "interactionCount": 2,
  "buildUrl": "https://ci.example.internal/build/1842",
  "sourceRevision": "91bc7e0"
}
~~~

Đây là bản tóm tắt cho audit, không phải schema chuẩn của Pact Broker. Không sửa trực tiếp dữ liệu Broker để tạo record như trên; lấy dữ liệu từ Broker API/report rồi lưu reference hoặc export theo policy.

## 14. Ma trận tương thích là gì?

Ma trận tương thích biểu diễn quan hệ giữa consumer versions và provider versions. Mỗi ô trả lời: provider version này đã được xác minh với pact do consumer version kia tạo chưa, và kết quả là gì?

Ví dụ:

| Consumer version | catalog 5.7.0 | catalog 5.8.0 | catalog 5.9.0-rc1 |
| --- | --- | --- | --- |
| order 8f31a2c | PASS | PASS | UNKNOWN |
| checkout 1a7d92b | PASS | FAIL | UNKNOWN |
| reporting 2bc88f1 | PASS | PASS | PASS |

Diễn giải:

- order 8f31a2c đã pass với catalog 5.7.0 và 5.8.0; chưa có bằng chứng cho 5.9.0-rc1.
- checkout 1a7d92b đã pass với 5.7.0 nhưng fail với 5.8.0; provider change có thể phá interaction checkout cần.
- reporting 2bc88f1 đã pass với cả ba provider versions.

Ma trận không phải một bảng do developer tự điền bằng tay. Với Pact, Pact Broker có dữ liệu pact, verification và deployment để truy vấn các cặp version liên quan. Báo cáo nội bộ có thể hiển thị ma trận, nhưng nên lấy từ Broker để tránh sai lệch.

## 15. PASS, FAIL và UNKNOWN trong ma trận

| Trạng thái | Bằng chứng | Ý nghĩa cho deployment |
| --- | --- | --- |
| PASS | Có provider verification thành công cho cặp version | Có bằng chứng tương thích theo pact đã kiểm tra |
| FAIL | Có provider verification thất bại | Không tương thích theo interaction đã kiểm tra |
| UNKNOWN | Không có kết quả hợp lệ | Chưa chứng minh được tương thích |

Một cặp UNKNOWN có thể do:

- Consumer chưa publish pact;
- Provider chưa chạy verification;
- Provider version chưa được publish;
- Pact selector không chọn đúng consumer version;
- Verification result publish dưới sai provider version;
- Broker không có deployment/release metadata cần thiết;
- Pipeline đang chạy hoặc publish bị lỗi.

Không chuyển UNKNOWN thành PASS bằng cách đánh dấu thủ công trong report. Hãy bổ sung bằng chứng hoặc xử lý theo policy release.

## 16. Ma trận phụ thuộc tập consumer versions nào?

Một provider thường không cần tương thích với mọi consumer version từng tồn tại. Nó cần tương thích với các versions còn deployed hoặc được tổ chức cam kết hỗ trợ.

Ví dụ:

~~~text
Consumer order-service:
  8f31a2c -> deployed production
  7c9d112 -> deployed staging
  4ab00d1 -> retired

Consumer checkout-service:
  1a7d92b -> deployed production
  0d9c111 -> retired
~~~

Nếu provider chuẩn bị deploy production, selector/policy cần bao phủ order 8f31a2c và checkout 1a7d92b. order 7c9d112 có thể cần nếu cùng provider version cũng phải tương thích staging. Các versions retired có thể được loại khỏi deployment gate sau khi support window kết thúc.

Việc loại một version khỏi selector là quyết định support lifecycle, không phải cách làm cho build pass. Phải có deployment/retirement evidence.

## 17. Consumer version selectors

Pact Broker hỗ trợ chọn pact versions theo branch, deployed/released status và các quy tắc khác tùy phiên bản. Mục tiêu là chọn đúng tập consumer versions mà provider cần xác minh.

Ví dụ policy ở mức ý tưởng:

~~~text
For catalog-service verification:
  include consumer versions currently deployed
  include consumer main branch version
  include supported release branches
  exclude retired versions after support window
~~~

Không mặc định "latest pact" là pact duy nhất cần verify. Consumer production có thể chạy một version cũ hơn main branch. Nếu provider chỉ verify main branch, deployment có thể phá consumer đang hoạt động.

Selector phải được review cùng release policy. Ghi rõ branch nào là release branch, ai đánh dấu version deployed/released và thời điểm retire.

## 18. can-i-deploy là quyết định dựa trên dữ liệu Broker

can-i-deploy hỏi Pact Broker liệu một participant version có thể được triển khai tới environment hay không, dựa trên pact versions, verification results và deployment records liên quan.

Ví dụ:

~~~bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version 91bc7e0 \
  --to-environment production \
  --broker-base-url=https://pact-broker.example.internal \
  --broker-token="$PACT_BROKER_TOKEN"
~~~

Lệnh cụ thể cần theo version Pact Broker CLI được pin. Ý nghĩa:

- Participant là catalog-service;
- Version là build cụ thể sắp triển khai;
- Environment là production;
- Broker đánh giá các consumer versions đang được ghi nhận deployed/released và các verification evidence phù hợp.

Nếu cần deploy consumer, participant/version sẽ là order-service và consumer version đó. Không thay version bằng tag latest.

## 19. can-i-deploy không tự biết deployment thực tế

Broker chỉ có thể ra quyết định đúng nếu pipeline cập nhật deployment records chính xác. Sau khi deploy thành công, cần ghi nhận version và environment.

Ví dụ:

~~~bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version 91bc7e0 \
  --environment production \
  --broker-base-url=https://pact-broker.example.internal \
  --broker-token="$PACT_BROKER_TOKEN"
~~~

Nếu deployment thành công nhưng không record, Broker có thể tiếp tục coi version cũ là deployed. Nếu record trước khi deploy thật và deploy thất bại, Broker có thể tin nhầm version mới đang chạy.

Thứ tự an toàn thường là:

1. Chạy can-i-deploy trước;
2. Deploy artifact đúng version;
3. Xác nhận deployment thành công;
4. Record deployment cho environment;
5. Giám sát health và rollback nếu cần.

Nếu deployment bị rollback, cập nhật deployment records theo cơ chế của Broker/version đang dùng để trạng thái phản ánh version thực tế.

## 20. Release record và deployment record

Deployment record nói version đang chạy trong một environment. Release record có thể biểu thị một version được phát hành theo quy trình release của tổ chức dù deployment topology có thể khác.

Không gộp hai sự kiện:

- Một artifact được phát hành không có nghĩa đã chạy ở production;
- Một version có thể được deploy staging mà chưa được release;
- Một rollback cần cập nhật trạng thái deployed;
- Một version retired không nên tiếp tục được chọn như consumer đang hoạt động.

Quy ước dùng record deployment/release phải nhất quán giữa pipeline. Nếu nhóm không dùng một loại record, cần ghi rõ policy và không giả định Broker có dữ liệu đó.

## 21. Hồ sơ cho một release provider

Ví dụ release dossier cho catalog-service 5.8.0:

~~~text
Participant: catalog-service
Application version: 5.8.0
Source revision: 91bc7e0
Branch: main
Artifact digest: sha256:...
Target environment: production

Consumer versions selected:
  order-service: 8f31a2c
  checkout-service: 1a7d92b
  reporting-service: 2bc88f1

Verification:
  order-service: PASS
  checkout-service: PASS
  reporting-service: PASS

can-i-deploy:
  result: allowed
  checked-at: build-generated

Deployment:
  result: pending
~~~

Sau khi deploy thành công, dossier cập nhật deployment result và record reference. Trước deploy, không ghi trước trạng thái production deployed.

## 22. Hồ sơ cho một release consumer

Consumer release dossier cho order-service:

~~~text
Participant: order-service
Version: 8f31a2c
Branch: main
Provider dependency:
  catalog-service
Pact:
  published: yes
  pact version: broker reference
Provider verification:
  catalog-service 5.8.0: PASS
can-i-deploy:
  target: production
  result: allowed
Deployment:
  not yet recorded
~~~

Consumer cần bằng chứng provider version tương thích trước khi deploy nếu policy yêu cầu. Sau khi deploy, pipeline record order-service version vào production để các provider releases tiếp theo biết consumer version nào đang chạy.

## 23. Phân biệt ma trận Pact với ma trận SCC

Pact Broker có mô hình participant versions, pact versions, provider verification results và deployment records để tạo compatibility matrix.

Spring Cloud Contract có workflow khác:

- Provider sở hữu contract files;
- Maven/Gradle plugin sinh provider tests;
- Build có thể publish stub artifact;
- Consumer dùng Stub Runner để lấy stub theo tọa độ/version;
- CI lưu test reports và artifact metadata.

SCC stub artifact không tự trở thành Pact Broker pact hoặc verification result. Không thể lấy một Maven coordinate rồi giả định Broker sẽ tự thêm một ô PASS vào Pact matrix.

Nếu dự án dùng cả hai:

| Bằng chứng | Nơi quản lý chính |
| --- | --- |
| Pact consumer pact | Pact Broker |
| Pact provider verification | Pact Broker |
| Pact deployment records | Pact Broker |
| SCC contract source | Repository provider |
| SCC generated test report | CI artifact/report |
| SCC stub JAR | Maven/Artifact repository |
| SCC compatibility summary | CI/release dossier do pipeline tổng hợp |

Hồ sơ có thể liên kết các nguồn này bằng application version, Git SHA, build URL và artifact digest. Không giả vờ rằng chúng là cùng một protocol hoặc cùng một compatibility engine.

## 24. Quản lý SCC stub artifact version

Ví dụ tọa độ stub artifact:

~~~text
com.acme:catalog-service:5.8.0:stubs
~~~

Trong đó:

- groupId nhận diện tổ chức/module;
- artifactId nhận diện provider artifact;
- version gắn với release/build contract;
- classifier stubs nhận diện nội dung stub.

Hồ sơ cần nối stub artifact với:

- Git SHA của catalog-service;
- SCC contract source revision;
- Generated provider test result;
- Maven repository location;
- Build ID;
- Thời điểm publish.

Consumer tests nên pin version rõ ràng. Dùng version động hoặc latest có thể khiến cùng một commit consumer chạy với stub khác nhau ở hai lần build.

## 25. Một dossier có thể tổng hợp nhiều nguồn nhưng không tạo nguồn sự thật thứ hai

Hồ sơ release có thể chứa link/reference tới:

- Pact Broker pact page;
- Provider verification result;
- Pacticipant version;
- Deployment record;
- SCC build report;
- Stub artifact coordinate;
- Git commit;
- CI run;
- Artifact digest.

Không cần copy toàn bộ pact JSON, log và schema vào một spreadsheet duy nhất nếu Broker và artifact repository đã lưu chúng. Hãy lưu reference bền vững và snapshot các thông tin cần cho audit.

Nếu export ma trận để báo cáo, ghi:

- Thời điểm snapshot;
- Broker/environment nguồn;
- Bộ consumer versions được chọn;
- Provider version được đánh giá;
- Selector policy;
- Trạng thái unknown/fail/pass;
- Link tới evidence gốc.

Ma trận là ảnh chụp tại một thời điểm. Sau khi pact mới được publish hoặc deployment record thay đổi, ma trận cần được truy vấn lại.

## 26. CI pipeline: consumer publish

Consumer pipeline:

~~~text
Checkout order-service commit
        |
        v
Build + unit tests
        |
        v
Run Pact consumer tests
        |
        v
Generate pact files
        |
        v
Publish pact with version + branch
        |
        v
Store build metadata + artifact reference
        |
        v
Query can-i-deploy before consumer deployment
~~~

Các điều kiện quan trọng:

- Pact files được tạo từ test của commit hiện tại;
- Consumer version bất biến;
- Branch metadata chính xác;
- Broker endpoint đúng environment;
- Token lấy từ secret store;
- Build report giữ lại publish result/reference;
- Không publish pact từ thư mục stale.

## 27. CI pipeline: provider verify

Provider pipeline:

~~~text
Checkout catalog-service commit
        |
        v
Build application + test fixture
        |
        v
Resolve selected consumer pacts
        |
        v
Start provider application
        |
        v
Prepare provider states
        |
        v
Run provider verification
        |
        v
Publish result with provider version + branch
        |
        v
Run can-i-deploy for target environment
        |
        v
Deploy exact verified artifact
~~~

Provider version được publish phải khớp artifact digest/version deploy. Nếu build lại sau verification, phải xem đó là build mới và tạo bằng chứng mới, trừ khi quy trình bảo đảm artifact bất biến và deploy đúng artifact đã verify.

## 28. Tránh race condition giữa publish, verify và deploy

Nhiều pipeline có thể chạy đồng thời:

- order-service publish pact mới;
- catalog-service verify pacts;
- checkout-service deploy;
- catalog-service release.

Nếu provider query Broker trước khi consumer publish pact, verification run có thể bỏ sót contract vừa được tạo. Nếu deployment decision chạy trước khi verification result được publish, kết quả có thể là unknown.

Giải pháp:

1. Publish pact trước khi trigger provider verification hoặc có cơ chế re-trigger khi pact mới xuất hiện;
2. Chờ verification job hoàn thành và xác nhận result đã được publish;
3. Chạy can-i-deploy sau khi Broker có đủ dữ liệu;
4. Deploy đúng artifact version đã được kiểm tra;
5. Record deployment sau khi rollout thành công.

Không dùng sleep cố định làm đồng bộ. Dùng pipeline dependency, job status hoặc truy vấn Broker có timeout/retry có giới hạn.

## 29. Ma trận nhiều consumer và một provider

Ví dụ catalog-service 5.8.0:

| Consumer | Version | Pact verification | Đang deployed? | Có cần hỗ trợ? |
| --- | --- | --- | --- | --- |
| order-service | 8f31a2c | PASS | Yes | Yes |
| checkout-service | 1a7d92b | PASS | Yes | Yes |
| reporting-service | 2bc88f1 | FAIL | No | Yes, main branch |
| legacy-batch | 4d0c9a0 | UNKNOWN | No | No, retired |

Cách diễn giải:

- order và checkout đang production, cả hai pass;
- reporting main branch fail, dù chưa deployed, vẫn có thể là gate nếu policy yêu cầu provider giữ main branch consumer;
- legacy-batch đã retired và được loại khỏi selector sau khi support window kết thúc.

Không kết luận catalog 5.8.0 tương thích chỉ vì hai consumer đang deployed pass nếu release policy còn yêu cầu reporting main branch.

## 30. Ma trận nhiều provider versions và rollout

Một consumer có thể cần so sánh với provider versions khác nhau trong các environment:

| Consumer version | Catalog staging | Catalog production | Catalog candidate |
| --- | --- | --- | --- |
| order 8f31a2c | PASS | PASS | PASS |
| checkout 1a7d92b | PASS | PASS | FAIL |

Candidate provider fail checkout. Dù candidate pass order, nó không đủ điều kiện triển khai nếu checkout vẫn deployed production và được hỗ trợ.

Ma trận giúp phát hiện:

- Provider change làm một consumer fail;
- Candidate chưa có verification;
- Consumer version mới đã pass nhưng consumer production cũ chưa;
- Staging đã chạy version khác production;
- Rollback target không còn tương thích với consumer mới.

Khi rollback, cũng cần đánh giá compatibility theo version sẽ chạy sau rollback; không giả định version cũ luôn an toàn với consumer mới.

## 31. Stale verification và artifact mismatch

Một provider verification result có thể pass nhưng không đại diện artifact sắp deploy:

~~~text
Verification:
  provider version = 91bc7e0
  artifact digest = sha256:AAA

Deployment candidate:
  provider version = 91bc7e0
  artifact digest = sha256:BBB
~~~

Cùng version string nhưng digest khác là dấu hiệu nguy hiểm: có thể build lại cùng version từ source/dependency khác. Dossier nên nối version với artifact digest và CI run.

Các nguyên tắc:

- Không tái sử dụng participant version cho code khác;
- Không publish verification từ một build rồi deploy artifact build lại không xác minh;
- Pin dependency và build environment;
- Giữ artifact bất biến;
- Nếu có rebuild, phát hành version/build identity mới và chạy lại verification.

## 32. Quản lý unknown và pending

Unknown thường xuất hiện trong lần đầu onboarding consumer/provider, khi Broker mới được dựng hoặc khi pipeline chưa publish đủ metadata.

Không nên:

- Coi unknown là pass;
- Bỏ selector để né contract fail;
- Publish verification result giả;
- Dùng version placeholder;
- Ghi deployment trước khi deploy.

Nên:

1. Xác định vì sao thiếu bằng chứng;
2. Chạy consumer test và publish pact;
3. Chạy provider verification;
4. Kiểm tra version/branch/participant names;
5. Chạy lại can-i-deploy;
6. Nếu cần ngoại lệ khẩn cấp, dùng quy trình approval riêng, có owner, lý do và thời hạn.

Ngoại lệ không thay đổi sự thật kỹ thuật rằng compatibility chưa được chứng minh.

## 33. Lưu trữ bằng chứng và audit trail

Một hồ sơ có ích cần trả lời được:

- Ai/CI job tạo contract?
- Contract thuộc commit nào?
- Provider build nào đã verify?
- Có bao nhiêu interactions?
- Có interaction nào bị bỏ qua hoặc pending?
- Selector chọn consumer versions theo policy nào?
- Ai/CI job quyết định can-i-deploy?
- Artifact digest nào được deploy?
- Deployment record được tạo lúc nào?
- Có rollback hoặc override không?

Lưu metadata và links, không cần lưu secrets hoặc payload nhạy cảm. Nếu cần giữ test logs, hãy mask Authorization, cookie, PII, payment information và dữ liệu bí mật.

## 34. Mẫu release dossier

Ví dụ mẫu có thể dùng trong pull request/release ticket:

~~~markdown
# Contract release dossier

## Candidate
- Participant: catalog-service
- Application version: 5.8.0
- Source revision: 91bc7e0
- Branch: main
- Artifact digest: sha256:...
- Target environment: production

## Consumer versions in scope
- order-service: 8f31a2c (deployed)
- checkout-service: 1a7d92b (deployed)
- reporting-service: 2bc88f1 (supported main)

## Pact verification
| Consumer | Version | Result | Evidence |
| --- | --- | --- | --- |
| order-service | 8f31a2c | PASS | Broker link |
| checkout-service | 1a7d92b | PASS | Broker link |
| reporting-service | 2bc88f1 | PASS | Broker link |

## SCC evidence
- Contract source revision: 91bc7e0
- Generated test result: PASS
- Stub coordinate: com.acme:catalog-service:5.8.0:stubs

## Deployment decision
- can-i-deploy: allowed
- Broker snapshot time: build-generated
- Decision job: CI run 1842
- Deployment record: pending
~~~

Sau khi deploy:

- Ghi deployment record reference;
- Ghi artifact digest thực tế;
- Ghi environment;
- Ghi thời điểm rollout hoàn tất;
- Nếu rollback, ghi version mới trở thành version active.

## 35. Checklist review một hồ sơ

- [ ] Participant names thống nhất giữa code, Broker và pipeline.
- [ ] Consumer version bất biến và truy về commit được.
- [ ] Provider version bất biến và truy về commit được.
- [ ] Branch metadata đúng.
- [ ] Pact artifact được tạo từ build hiện tại.
- [ ] Pact được publish lên Broker đúng environment.
- [ ] Provider verification chạy trên application thật.
- [ ] Provider states độc lập và tái tạo được.
- [ ] Verification result publish dưới đúng provider version.
- [ ] Verification report chỉ rõ interaction pass/fail.
- [ ] Consumer selectors bao phủ versions deployed/được hỗ trợ.
- [ ] Ma trận phân biệt PASS, FAIL và UNKNOWN.
- [ ] Unknown không bị coi là pass.
- [ ] Deployment records phản ánh trạng thái environment thực.
- [ ] can-i-deploy chạy trước deploy.
- [ ] Artifact deploy là artifact đã verify.
- [ ] Artifact digest/build metadata được lưu.
- [ ] SCC contract source và stub artifact có version riêng rõ ràng.
- [ ] SCC evidence không bị nhầm với Pact Broker verification.
- [ ] Secrets và dữ liệu nhạy cảm không xuất hiện trong dossier.
- [ ] Ngoại lệ có owner, lý do và thời hạn.
- [ ] Snapshot ma trận có timestamp và selector policy.
- [ ] Rollback target cũng được đánh giá compatibility.

## 36. Bài tập: đọc ma trận trước khi deploy

Provider catalog-service candidate 6.0.0 có các kết quả:

| Consumer | Version | Result | Deployment |
| --- | --- | --- | --- |
| order-service | a11b220 | PASS | production |
| checkout-service | b32c110 | UNKNOWN | production |
| reporting-service | c88d020 | PASS | main branch |
| legacy-import | d00aa91 | FAIL | retired |

### Nhiệm vụ A — có thể deploy production không?

**Đáp án định hướng:** Chưa thể kết luận allowed. checkout-service đang deployed production nhưng UNKNOWN, nghĩa là thiếu bằng chứng. legacy-import FAIL đã retired có thể không thuộc selector nếu retirement được ghi nhận và support window kết thúc. Cần kiểm tra policy có yêu cầu reporting main branch hay không; kết quả của reporting đang PASS.

### Nhiệm vụ B — xử lý checkout UNKNOWN

Kiểm tra:

1. checkout version b32c110 đã publish pact chưa;
2. Pact có được provider selector chọn không;
3. catalog 6.0.0 đã chạy verification chưa;
4. Kết quả có publish dưới đúng provider version không;
5. Broker có ghi đúng deployment record cho checkout production không.

Sau khi tìm nguyên nhân, bổ sung verification evidence và chạy can-i-deploy lại.

### Nhiệm vụ C — xử lý legacy FAIL

Không xóa kết quả FAIL. Xác minh legacy-import đã retired thực sự, không còn deployment hoặc support obligation. Nếu còn batch job đang chạy, nó chưa thể được loại khỏi compatibility scope chỉ vì tên có chữ legacy.

### Nhiệm vụ D — ghi quyết định

Release dossier cần ghi:

- Consumer versions in scope;
- Kết quả mỗi cặp;
- Selector policy;
- Lý do loại legacy-import nếu được phép;
- can-i-deploy result;
- Provider artifact digest;
- Deployment record sau rollout.

## 37. Bài tập: tìm sai lệch provenance

CI ghi:

~~~text
Pact provider verification:
  provider version = 91bc7e0
  build = 1842
  artifact digest = sha256:AAA

Deployment:
  provider version = 91bc7e0
  build = 1847
  artifact digest = sha256:BBB
~~~

**Vấn đề:** cùng participant version nhưng build và digest khác. Không thể dựa vào verification của build 1842 để khẳng định artifact build 1847 đã được xác minh.

**Cách sửa:** dùng version identity bất biến cho mỗi build/artifact, hoặc bảo đảm deployment lấy đúng artifact digest của build 1842. Nếu build 1847 là artifact mới, chạy provider verification và can-i-deploy với version mới.

## 38. Bài tập: phân biệt Pact và SCC evidence

Một release dossier có:

~~~text
Pact:
  order-service pact published
  catalog-service verification PASS

SCC:
  generated provider tests PASS
  stub artifact com.acme:catalog-service:5.8.0:stubs published
~~~

Các kết quả này chứng minh điều gì?

- Pact PASS chứng minh provider version đã đáp ứng pact version được xác minh.
- SCC generated tests PASS chứng minh provider build đáp ứng SCC contracts đã chạy.
- Stub artifact cho consumer test một response được định nghĩa trong SCC contract.
- Stub artifact publish không tự chứng minh consumer Pact tương thích.
- SCC test pass không tự tạo Pact Broker verification result.

Hồ sơ có thể tổng hợp cả hai nhưng phải giữ nguồn và ý nghĩa riêng.

## 39. Tổng kết

**Một quyết định triển khai an toàn cần nối được hợp đồng, participant version, verification result, deployment state và compatibility matrix.** Pact Broker cung cấp dữ liệu trung tâm cho Pact versions, provider verification và deployment records; can-i-deploy dùng dữ liệu đó để đánh giá candidate version theo consumer versions còn liên quan. Spring Cloud Contract bổ sung provider-owned contracts, generated tests và stub artifacts với lifecycle riêng.

~~~mermaid
flowchart TD
    A["Consumer build + Pact tests"] --> B["Publish pact with version/branch"]
    B --> C["Pact Broker"]
    D["Provider build"] --> E["Verify selected pacts"]
    E --> F["Publish verification result"]
    F --> C
    G["Deployment records"] --> C
    C --> H["Compatibility matrix"]
    H --> I["can-i-deploy"]
    I --> J{"Allowed?"}
    J -->|Yes| K["Deploy exact verified artifact"]
    K --> L["Record deployment"]
    L --> C
    J -->|No or unknown| M["Investigate / verify / migrate"]
~~~

Ba nguyên tắc cần nhớ:

1. **Version phải truy nguyên được.** Dùng identity bất biến và nối nó với source revision, build và artifact digest.
2. **Verification phải gắn đúng cặp version.** PASS của một provider build cũ không chứng minh build mới; UNKNOWN không phải PASS.
3. **Ma trận phải phản ánh thực tế deployment.** Consumer selectors và deployment records cần đúng để can-i-deploy đánh giá đúng tập consumer đang được hỗ trợ.

Khi hồ sơ có provenance, contract artifacts, verification evidence và deployment state rõ ràng, nhóm Java/Spring có thể review release có căn cứ, điều tra nhanh mismatch và giữ lịch sử quyết định tương thích xuyên suốt CI/CD.
