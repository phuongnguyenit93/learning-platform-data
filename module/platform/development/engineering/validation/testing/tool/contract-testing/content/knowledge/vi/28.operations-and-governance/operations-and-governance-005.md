# Theo dõi tích hợp thiếu xác minh và bằng chứng không còn phù hợp

Một tích hợp consumer/provider có thể đang chạy ổn nhưng vẫn không có đủ bằng chứng để phát hành an toàn. Consumer đã publish pact nhưng provider chưa xác minh; provider test đã PASS nhưng kết quả không được publish lên Pact Broker; hoặc verification từng PASS nhưng consumer vừa thay pact hay provider đã có build mới. Trạng thái “không thấy lỗi” không đồng nghĩa với “đã chứng minh tương thích”.

Vận hành contract testing cần theo dõi cả **sự tồn tại của bằng chứng** và **mức độ liên quan của bằng chứng với các phiên bản đang được cân nhắc triển khai**. Pact Broker lưu pact, version, branch, verification result và deployment/release records để kết nối các dữ kiện này. Nhóm phải gắn identity bất biến cho từng build, chọn đúng pact cần xác minh, kích hoạt lại provider verification khi có thay đổi và xử lý trạng thái thiếu bằng chứng theo release policy.

Bài thuộc chương **Vận hành và quản trị** của module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract (SCC), từ consumer interaction đến provider verification và sinh stub; đồng thời rèn luyện cô lập dữ liệu, quản lý version, phát hiện thay đổi phá vỡ tích hợp và kết nối CI/CD. Nội dung tập trung vào việc giám sát tích hợp chưa được xác minh, nhận diện bằng chứng cũ và thiết lập quy trình khôi phục trạng thái có thể kiểm chứng.

**Mục tiêu:** phân loại evidence gap; xác định vì sao verification không còn áp dụng cho candidate; quản lý version/branch/deployment metadata; tự động trigger provider verification; dùng Pact Broker và `can-i-deploy` làm release gate; theo dõi riêng bằng chứng SCC; và xây dựng dashboard, cảnh báo, SLA cho từng integration.

## 1. Bốn trạng thái vận hành cần phân biệt

Không nên chỉ gắn nhãn “verified” hoặc “not verified”. Cần phân loại cụ thể:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Chưa có contract | Broker chưa có pact cho consumer/provider pair cần theo dõi | Kiểm tra consumer test, publication và ownership |
| Có pact, chưa có verification | Contract đã publish nhưng chưa có provider result phù hợp | Kích hoạt provider verification |
| Verification FAIL | Provider đã xác minh và không đáp ứng pact | Đọc mismatch, sửa implementation hoặc phối hợp thay đổi contract |
| PASS nhưng không còn phù hợp | Result gắn với pact content/provider version khác candidate hiện tại | Xác minh lại candidate hoặc chứng minh artifact không đổi |
| PASS phù hợp | Có verification cho pact content và provider version liên quan quyết định | Tiếp tục đánh giá release theo policy |

“Chưa có contract” khác “có contract nhưng chưa verify”. Trường hợp đầu có thể do consumer chưa publish, sai provider name hoặc integration chưa đăng ký; trường hợp thứ hai là evidence gap sau publication.

**UNKNOWN không phải PASS.** Thiếu kết quả chỉ nói rằng chưa có bằng chứng được ghi nhận cho quyết định hiện tại. Nó không chứng minh provider tương thích, cũng không tự chứng minh provider không tương thích.

## 2. Bằng chứng phải gắn với đúng đối tượng

Một verification result có ý nghĩa khi trả lời được:

1. Consumer nào đã tạo pact?
2. Pact content/version nào được provider xác minh?
3. Provider application version nào đã chạy verification?
4. Kết quả có liên quan đến version đang triển khai hoặc candidate đang kiểm tra không?

Tên service một mình không đủ. “pricing-service đã PASS” là phát biểu thiếu thông tin. Cần biết pricing version P-204 đã xác minh pact của checkout version C-109, và pact content tương ứng là nội dung nào.

```mermaid
flowchart LR
    C[Consumer version C-109] --> P[Pact content]
    P --> V[Provider verification]
    S[Provider version P-204] --> V
    V --> R[PASS or FAIL result]
    R --> B[(Pact Broker)]
    D[Deployment records] --> B
    B --> G[Release decision]
```

Verification là bằng chứng của một phép kiểm tra giữa pact content và provider implementation cụ thể. Nó không phải chứng nhận vĩnh viễn cho toàn bộ service.

## 3. Khi nào bằng chứng trở nên cũ hoặc không còn phù hợp?

Evidence gap có thể xuất hiện khi:

- Consumer publish pact content mới nhưng provider chưa verify nội dung đó.
- Provider có build mới nhưng chỉ build cũ từng chạy verification.
- Consumer đổi branch/version, còn provider selector vẫn lấy pact cũ.
- Provider verification PASS nhưng không publish result lên Broker.
- Build tái sử dụng version string cũ cho code khác, khiến identity không phản ánh implementation thực tế.
- Deployment record chỉ ra provider version khác version vừa được verify.
- Pact được verify từ Broker, environment hoặc selection policy khác pipeline release.
- Verification suite bị skip, không tải interaction nào hoặc chỉ verify một subset ngoài ý muốn.
- Candidate version hoặc pact content được chọn không đúng.

Phân biệt “cũ theo thời gian” với “không còn phù hợp”. Verification vài tháng tuổi vẫn có thể hữu ích nếu pact content và provider version không đổi, identity bất biến và policy cho phép tái sử dụng. Ngược lại, verification chạy hôm qua có thể không phù hợp nếu consumer vừa publish pact mới hoặc provider đã build version mới.

## 4. Ma trận consumer/provider versions

Pact Broker liên kết pact versions và verification results để nhóm xem những cặp consumer/provider nào đã được xác minh.

Ví dụ minh họa:

| Consumer version | Pact content | Provider version | Kết quả | Diễn giải |
|---|---|---|---|---|
| C-109 | Q-109 | P-204 | PASS | Cặp này đã verify |
| C-110 | Q-110 | P-204 | Chưa có | Consumer mới, thiếu provider verification |
| C-109 | Q-109 | P-205 | FAIL | Provider candidate mới không đáp ứng pact |
| C-110 | Q-110 | P-206 | PASS | Cặp candidate mới đã verify |

Các mã Q-109/Q-110 là nhãn minh họa cho nội dung pact, không phải trường version chuẩn bắt buộc của Broker.

Không suy luận P-206 đã xác minh mọi pact của checkout chỉ vì nó PASS với C-110. Cũng không suy luận C-110 tương thích với P-204 vì C-109/P-204 từng PASS. Mỗi quyết định phải dựa trên pact content và provider version mà Broker dùng để đánh giá.

## 5. Thiết lập identity bất biến cho mỗi build

Pact Broker cần biết version nào đại diện cho application build nào. Git commit SHA là lựa chọn tốt vì nhận diện source revision bất biến. Build number duy nhất cũng có thể dùng nếu mapping về commit được lưu đầy đủ.

Consumer pipeline:

```bash
export CHECKOUT_VERSION="$(git rev-parse HEAD)"
export CHECKOUT_BRANCH="$(git branch --show-current)"
export PACT_BROKER_URL="http://localhost:9292"
```

Provider pipeline:

```bash
export PRICING_VERSION="$(git rev-parse HEAD)"
export PRICING_BRANCH="$(git branch --show-current)"
```

Không dùng version chung như `dev`, `latest`, `main` hoặc `local` cho nhiều build khác nhau. Branch là metadata mô tả dòng phát triển; nó không thay thế version identity.

Nếu hai build khác nhau cùng publish dưới một version string, Broker có thể không phân biệt đúng code đã verify với code đang deploy. Quy tắc immutable version phải được thực thi trong pipeline.

### 5.1. Lưu mapping build với commit

Ngoài version gửi lên Broker, build metadata nên lưu application name/version, Git commit SHA, branch, build URL/ID, pact artifact identifier, provider verification report, tool versions, test suite revision và deployment record nếu có. Các metadata này giúp điều tra result sau nhiều tháng.

## 6. Branch metadata và lựa chọn pact

Branch metadata cho Broker biết pact được publish từ nhánh nào. Nó hỗ trợ lựa chọn pact theo nhánh phát triển và tránh provider chỉ verify một tập pact không liên quan đến candidate.

Quy trình phổ biến:

- Consumer pipeline publish pact với consumer version và branch.
- Provider pipeline xác minh pact từ branch tương ứng hoặc tập pact do policy chọn.
- Main branch được cấu hình đúng để provider theo dõi hợp đồng đang phát triển chính.
- Release pipeline kiểm tra versions đã deploy/released trong environment liên quan.

Không mặc định branch name có semantics giống nhau ở mọi repository. Consumer có thể dùng `main` còn provider dùng `trunk`; mỗi pacticipant cần cấu hình main branch phù hợp. Nếu branch metadata thiếu hoặc sai, selector có thể bỏ sót pact mới hoặc chọn pact ngoài phạm vi.

Khi Broker có pact mới nhưng provider verification không chạy, kiểm tra consumer version/branch đã publish chưa; provider selector lấy pact từ branch/tag/environment nào; pact có đúng provider name không; consumer list/tag filter có cũ không; pipeline có dùng đúng Broker URL và credentials không. Không sửa state handler khi verifier chưa chọn interaction chứa state đó.

## 7. Trigger verification khi có pact mới

Consumer publication là trigger tự nhiên để yêu cầu provider xác minh pact vừa xuất hiện. Có thể thực hiện bằng webhook/event của Broker hoặc pipeline orchestration.

```mermaid
flowchart TD
    A[Consumer test passes] --> B[Publish pact with version and branch]
    B --> C[Broker receives new pact]
    C --> D[Trigger provider verification]
    D --> E[Provider selects relevant pact]
    E --> F[Run state setup and HTTP verification]
    F --> G[Publish result with provider version]
    G --> H[Update compatibility evidence]
    H --> I{Evidence complete and PASS?}
    I -->|Yes| J[Continue release evaluation]
    I -->|No| K[Create evidence gap or failure alert]
```

Trigger có thể gọi CI pipeline provider bằng webhook, event listener hoặc orchestration job. Không thông báo verification đã hoàn tất chỉ vì pipeline được trigger. Cần chờ provider job kết thúc và xác nhận result đã publish.

Nếu nhiều consumer publish liên tục, có thể gom trigger theo cửa sổ ngắn hoặc để provider pipeline chọn tất cả pact phù hợp. Phải ghi lại commit/pact version đã được chọn để tránh một job xác minh nhầm nội dung vừa thay đổi.

## 8. Trigger verification khi provider có build mới

Provider build mới có thể thay đổi behavior dù consumer pact không đổi. Vì vậy provider pipeline cần xác minh các pact liên quan trước release.

1. Build provider candidate với version bất biến.
2. Resolve pact set theo branch/environment policy.
3. Chạy provider verification trên candidate.
4. Chuẩn bị provider states độc lập và deterministic.
5. Publish verification result gắn provider version.
6. Kiểm tra candidate với Broker.
7. Chỉ chuyển tiếp release khi evidence đáp ứng policy.

Nếu provider build mới không thay đổi code liên quan API, vẫn cần quyết định dựa trên policy. Có thể tái sử dụng verification khi version/artifact identity thực sự giống nhau; không tự đánh dấu PASS cho build mới chỉ vì build cũ đã PASS.

## 9. Thiếu verification khác với verification FAIL

| Tình huống | Ý nghĩa | Cách xử lý |
|---|---|---|
| Không có result | Chưa có bằng chứng | Trigger/retry verification hoặc điều tra publication |
| Result FAIL | Đã có bằng chứng mismatch | Phân tích request/response/state và sửa thay đổi |
| PASS cho pact cũ | Nội dung cũ đã verify | Kiểm tra pact mới có cần verify không |
| PASS cho provider cũ | Build cũ đáp ứng pact | Verify provider candidate mới nếu khác version |
| Không có pact | Chưa đăng ký contract hoặc selection sai | Kiểm tra consumer publication và pacticipant names |
| Verification bị skip | Suite không cung cấp bằng chứng đầy đủ | Sửa filter/selector/test configuration rồi chạy lại |

Không retry mãi một verification FAIL do mismatch thực sự. Retry chỉ hữu ích khi lỗi hạ tầng tạm thời như Broker không truy cập được, database test chưa sẵn sàng hoặc provider test environment bị gián đoạn.

## 10. Kiểm tra result có thực sự được publish

Provider test có thể PASS local nhưng Broker không có result. Khi đó release pipeline vẫn thiếu evidence.

Kiểm tra verifier đã chạy đúng pact interactions; publication flag được bật; provider version được truyền vào test process; Broker URL đúng; token có quyền publish; test runner không nuốt lỗi publication; report có số interactions được verify; và Broker hiển thị result gắn với provider version cần thiết.

Ví dụ cấu hình Pact JVM thường dùng các system properties tương ứng version đã pin:

```bash
mvn -pl pricing-service test \
  -Dpactbroker.url="$PACT_BROKER_URL" \
  -Dpact.provider.version="$PRICING_VERSION" \
  -Dpact.provider.branch="$PRICING_BRANCH" \
  -Dpact.verifier.publishResults=true
```

Tên property và cách forward vào forked test JVM cần được xác nhận theo Pact JVM version của dự án. Nếu Surefire/Failsafe fork JVM, bảo đảm properties được truyền vào test runtime.

Không coi console output PASS là bằng chứng Broker đã lưu kết quả. Kiểm tra cả provider report và Broker record.

## 11. Đọc can-i-deploy như một release decision

`can-i-deploy` kiểm tra liệu một application version có thể triển khai vào environment theo pact/verification và deployment records mà Broker biết.

```bash
pact-broker can-i-deploy \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --to-environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Kết quả chỉ có ý nghĩa khi Broker có đủ thông tin về versions đang được triển khai trong environment và pact liên quan. Nếu deployment records chưa được ghi, Broker không thể tự biết chính xác version consumer/provider nào đang chạy.

Phân biệt candidate có PASS với pact được policy chọn; candidate có FAIL với consumer pact; candidate thiếu result cho pact liên quan; và candidate không có deployment context cần thiết. Pipeline phải lưu command output, exit code, candidate version, target environment và Broker URL đã dùng.

### 11.1. Ghi deployment sau khi deploy thành công

```bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Ghi record sau khi deployment hoàn tất và đã xác định version thực tế đang chạy. Không ghi trước deploy hoặc dùng candidate version nếu deploy rollback sang version khác. Khi rollback, cập nhật deployment state theo đúng version thực tế.

## 12. Evidence freshness: thời gian không phải tiêu chí duy nhất

Để đánh giá evidence còn phù hợp, xét ba trục:

| Trục | Câu hỏi |
|---|---|
| Contract content | Pact content đã thay đổi kể từ lần verification chưa? |
| Provider implementation | Provider version candidate có đúng version đã verify không? |
| Deployment context | Consumer/provider versions được kiểm tra có tương ứng environment cần release không? |

Timestamp hữu ích để phát hiện pipeline treo lâu hoặc result bất thường, nhưng không thay thế identity. Một result mới có thể gắn nhầm provider version; một result cũ có thể vẫn phù hợp nếu contract và provider artifact không đổi.

Freshness policy có thể đặt ngưỡng tuổi tối đa cho hệ thống cần verification định kỳ, nhưng ngưỡng này là governance rule của tổ chức, không phải quy luật kỹ thuật mặc định của Pact. Không buộc reverify mọi pact chỉ vì qua một số ngày nếu artifact không đổi và policy cho phép reuse; cũng không giữ PASS vô thời hạn khi code/version đã đổi.

## 13. Phát hiện bằng chứng lỗi thời sau consumer pact change

Consumer có thể publish pact mới vì thêm interaction; đổi request method/path/header/body; thay matcher hoặc required response field; thay provider state/parameters; hoặc xóa interaction mà provider từng verify.

Khi pact content thay đổi, verification result trước đó không tự chứng minh nội dung mới tương thích. Cần xác nhận Broker có result cho pact content mà candidate selection sử dụng.

Ví dụ C-109 yêu cầu response có amount; C-110 bổ sung currency. P-204 từng PASS với C-109. Điều đó không tự xác minh P-204 trả currency đúng theo pact C-110.

Quy trình: xác nhận pact C-110 đã publish; xem content/branch mới trong Broker; trigger provider verification trên provider version phù hợp; kiểm tra result được publish; giữ trạng thái evidence gap nếu chưa có result; và cập nhật release decision theo cặp version/content mới.

## 14. Phát hiện bằng chứng lỗi thời sau provider build change

Provider version mới có thể chứa thay đổi controller mapping/status code, DTO/Jackson serialization, security filter, exception handler, database migration/query, feature flag hoặc downstream integration ảnh hưởng response.

Nếu P-204 PASS nhưng candidate P-205 khác source/build identity, kết quả P-204 không phải verification của P-205. Chạy provider verification trên P-205 để có bằng chứng trực tiếp.

Nếu nhóm muốn bỏ qua reverify cho thay đổi được đánh giá không ảnh hưởng contract, quyết định cần nằm trong policy có thể audit: phạm vi code, dependency impact, risk classification, người phê duyệt và lý do. Không đổi version string để làm Broker tưởng P-205 chính là P-204.

## 15. Tích hợp bằng chứng Spring Cloud Contract vào governance

Spring Cloud Contract và Pact có thể cùng bảo vệ tích hợp, nhưng evidence được tạo theo cơ chế khác nhau:

- Pact consumer test tạo pact, publish lên Pact Broker và provider verifier publish verification result.
- SCC contract thường nằm trong source/artifact của producer; plugin sinh provider tests và stubs.
- SCC generated provider tests chạy trong provider build; stub artifact có version riêng để consumer integration test sử dụng.
- Kết quả SCC thường được lưu qua CI test report/build artifact và stub artifact repository.

Không giả định Pact Broker tự động tổng hợp SCC generated test results thành cùng một pact matrix. Nếu tổ chức dùng cả hai, tạo evidence index chung ở CI/release dashboard:

| Evidence | Source of truth | Metadata cần lưu |
|---|---|---|
| Pact content | Pact Broker | Consumer version, provider, branch, pact content |
| Pact provider verification | Pact Broker | Provider version, pact content, result |
| SCC generated provider tests | CI test report | Producer version, contract revision, suite result |
| SCC stub artifact | Maven/Gradle artifact repository | Group/artifact/version, checksum |
| Consumer test against SCC stub | CI test report | Consumer version, stub version/checksum |
| Deployment state | Pact Broker/environment platform | Application version, environment, deployment time |

Release gate có thể yêu cầu cả Pact và SCC evidence khi architecture sử dụng cả hai, mà không gán nhầm nguồn hoặc ý nghĩa của từng result.

## 16. Dashboard và cảnh báo tích hợp

Dashboard nên hiển thị một hàng cho mỗi consumer/provider pair:

| Consumer | Provider | Consumer candidate | Provider candidate | Pact status | Verification | Deployment context |
|---|---|---|---|---|---|---|
| checkout-service | pricing-service | C-110 | P-205 | Có pact mới | Missing | test đang chạy P-204 |
| order-service | inventory-service | O-81 | I-34 | Có pact | FAIL | staging đang chạy I-33 |
| billing-service | account-service | B-55 | A-92 | Có pact | PASS | versions khớp candidate |
| portal-service | profile-service | W-19 | PR-21 | Chưa có pact | UNKNOWN | Chưa xác định |

Đây là dữ liệu ví dụ để thiết kế dashboard, không phải output thực từ Broker.

Chỉ số hữu ích gồm số pact mới chưa verify; số provider candidates chưa verify pact set; số FAIL đang mở; số integration UNKNOWN trước release; tuổi evidence theo pact/provider version; số lần publication thất bại; số pipeline verification bị skip; tỷ lệ release bị chặn do thiếu evidence; và thời gian từ pact publication đến provider verification.

Cảnh báo nên gắn với hành động cụ thể: pact mới chưa verify sau SLA; provider candidate FAIL pact của deployed consumer; result publication thất bại; branch metadata thiếu; deployment record không khớp version thực tế; verification bị skip; evidence vượt freshness policy; hoặc Broker/database không sẵn sàng. Gom cảnh báo theo integration, version và root cause; tự động đóng khi evidence phù hợp được publish. Không đóng mismatch thực chỉ vì retry.

## 17. Quy trình xử lý một evidence gap

Khi dashboard phát hiện checkout-service/pricing-service thiếu verification, làm theo trình tự:

1. **Xác định candidate:** ghi consumer version, provider version và environment đang xét.
2. **Kiểm tra pact:** xác nhận pact tồn tại và đúng branch/content.
3. **Kiểm tra publication:** consumer publish thành công chưa?
4. **Kiểm tra provider selection:** provider pipeline có chọn pact này không?
5. **Kiểm tra test execution:** provider verification có thực sự chạy interactions?
6. **Kiểm tra state setup:** state handlers và fixtures có hoàn tất không?
7. **Kiểm tra HTTP result:** provider response có mismatch không?
8. **Kiểm tra result publication:** Broker đã nhận result đúng provider version chưa?
9. **Đánh giá deployment context:** Broker biết versions đang chạy ở environment không?
10. **Cập nhật release decision:** PASS phù hợp, FAIL hoặc UNKNOWN theo policy.

Mỗi bước phải ghi nhận bằng chứng hoặc kết luận. Không sửa pact, đổi version hay bỏ gate chỉ để làm dashboard chuyển sang xanh.

## 18. Retry, ownership và SLA

Có thể retry khi lỗi là hạ tầng tạm thời: Broker không sẵn sàng; PostgreSQL restart/timeout; CI worker bị gián đoạn; token hết hạn; provider test environment chưa healthy; hoặc publish result bị lỗi mạng.

Phân biệt test execution với result publication. Nếu provider test PASS nhưng publish thất bại, retry publication theo cơ chế được hỗ trợ hoặc chạy lại verification để tạo evidence mới. Không tự tạo PASS record bằng tay mà không có test report xác nhận. Nếu result đã publish, kiểm tra Broker trước khi retry; giữ logs, build ID, pact selection và provider version.

Mỗi integration cần có owner:

- Consumer owner: tạo/publish pact đúng version.
- Provider owner: chạy verification và sửa mismatch.
- Platform owner: Broker availability, credentials và event delivery.
- Release owner: áp dụng gate và xác nhận deployment records.

SLA có thể định nghĩa thời gian tối đa từ pact publication đến provider verification, thời gian xử lý FAIL và thời gian phục hồi Broker. Production có thể yêu cầu verification trước release; feature branch có thể cho phép pending trong thời gian ngắn. Con số phải do tổ chức đặt theo rủi ro, không hardcode thành quy tắc chung của Pact.

## 19. Tránh các cách làm tạo bằng chứng giả

Những anti-pattern làm mất độ tin cậy:

- Dùng version string cố định cho nhiều commit.
- Publish pact mới nhưng không chạy provider verification.
- Xem provider test PASS là đủ dù result không lên Broker.
- Xem result cũ là bằng chứng cho provider build mới.
- Xem PASS của pact cũ là bằng chứng cho pact content mới.
- Cho phép release khi UNKNOWN mà không có policy/approval rõ.
- Bỏ qua interaction bị skip hoặc provider state setup fail.
- Ghi deployment record trước khi deploy thành công.
- Dùng deployment record giả trong Broker dùng chung.
- Thay matcher để che breaking change.
- Đổi provider/consumer name để tránh mismatch.
- Dùng tag mutable cho tool/container trong pipeline quan trọng.
- Coi Pact Broker là nơi tự chạy test hoặc tự biết trạng thái production.
- Gộp SCC generated test result vào Pact matrix khi chưa có integration thực sự.

Governance process phải giữ được mối liên hệ giữa source revision, pact content, provider build, test result và deployed version.

## 20. Ví dụ release gate cho pricing-service

Một pipeline release provider có thể thực hiện:

```bash
export PRICING_VERSION="$(git rev-parse HEAD)"
export PRICING_BRANCH="$(git branch --show-current)"

mvn -pl pricing-service test \
  -Dpactbroker.url="$PACT_BROKER_URL" \
  -Dpact.provider.version="$PRICING_VERSION" \
  -Dpact.provider.branch="$PRICING_BRANCH" \
  -Dpact.verifier.publishResults=true

pact-broker can-i-deploy \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --to-environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Pipeline thực tế cần dừng khi provider verification fail, khi result publication thất bại hoặc khi can-i-deploy không đáp ứng policy. Bảo đảm Maven test failure không bị bỏ qua và properties được truyền vào đúng forked test JVM.

Sau deploy thành công:

```bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment test \
  --broker-base-url="$PACT_BROKER_URL"
```

Chỉ ghi deployment record sau khi deployment platform xác nhận version thực tế đã chạy. Nếu rollout thất bại hoặc rollback, record phải phản ánh trạng thái thực tế.

## 21. Bài tập: phát hiện verification đã lỗi thời

Giả sử Broker đang có checkout-service C-109 đã publish pact Q-109; pricing-service P-204 đã verify Q-109 và kết quả PASS; environment test đang chạy checkout C-109 và pricing P-204.

Sau đó có hai thay đổi:

1. Checkout C-110 bổ sung yêu cầu response field `currency` và publish pact Q-110.
2. Pricing P-205 thay đổi serializer nhưng chưa chạy provider verification.

### 21.1. Nhiệm vụ

1. Xác nhận Q-110 được publish từ C-110.
2. Kiểm tra P-204 có verification result cho Q-110 chưa.
3. Gắn nhãn cặp C-110/P-204 là missing evidence nếu chưa có result.
4. Chạy provider verification trên P-204 cho Q-110 nếu policy yêu cầu.
5. Tạo provider candidate P-205 với version mới.
6. Chạy verification cho pact set mà release policy chọn.
7. Publish result với P-205.
8. Chạy can-i-deploy cho P-205 vào test.
9. So sánh deployment records với version thực tế đang chạy.
10. Ghi lại lý do release được tiếp tục hoặc bị chặn.

### 21.2. Câu hỏi phân tích

- PASS của C-109/P-204 có chứng minh C-110/P-204 tương thích không? Vì sao?
- PASS của P-204 có thể được dùng cho P-205 không?
- Nếu provider test PASS nhưng Broker không có result, release gate nên xử lý thế nào?
- Nếu pact mới được publish nhưng selector không lấy nó, dashboard có thể phát hiện bằng cách nào?
- Nếu environment test đang chạy P-204 nhưng deployment record ghi P-203, cần xác minh điều gì trước khi tin can-i-deploy?
- Nếu verification result cũ nhưng hai artifact không đổi, freshness policy có cần bắt buộc chạy lại không?

Câu trả lời phải dựa trên pact content, provider version, selector và deployment evidence; không chỉ dựa vào timestamp hoặc màu xanh của pipeline.

## 22. Checklist quản trị tích hợp

- [ ] Mỗi consumer/provider pair có owner và release policy.
- [ ] Consumer pact được publish với version bất biến và branch metadata.
- [ ] Provider build có version bất biến gắn commit SHA.
- [ ] Dashboard phân biệt chưa có pact, chưa verify, FAIL, UNKNOWN và PASS phù hợp.
- [ ] Verification result được publish lên đúng Pact Broker.
- [ ] Provider result gắn với provider version và pact content liên quan.
- [ ] Pact mới tạo trigger hoặc lịch re-verification phù hợp.
- [ ] Provider build mới chạy verification cho pact set theo policy.
- [ ] Selector chọn đúng branch, version và environment.
- [ ] Test count/interaction count được kiểm tra để phát hiện suite bị skip.
- [ ] Publication failure được theo dõi riêng với test failure.
- [ ] Deployment records được ghi sau deploy thành công.
- [ ] Rollback cập nhật trạng thái version đang chạy.
- [ ] can-i-deploy chạy trước release và output được lưu.
- [ ] UNKNOWN không mặc định được coi là PASS.
- [ ] Freshness policy xét pact content, provider version và deployment context.
- [ ] SCC generated tests/stubs có evidence riêng và truy vết được.
- [ ] Broker/CLI/JVM dependencies được pin version.
- [ ] Retry chỉ dùng cho lỗi tạm thời, không che mismatch.
- [ ] Alert có owner, SLA và điều kiện tự đóng rõ ràng.
- [ ] Không tái sử dụng version string cho code khác nhau.
- [ ] Không tạo verification/deployment record giả để làm xanh gate.
- [ ] Evidence artifacts có retention và access control phù hợp.

**Kết luận:** theo dõi tích hợp đáng tin cậy đòi hỏi biết pact nào được publish, provider version nào đã verify, result có được lưu và versions nào đang chạy trong environment. Bằng chứng chỉ phù hợp khi khớp pact content, provider implementation và deployment context mà release decision đang xét. Pact Broker cung cấp registry và compatibility evidence; pipeline cùng governance policy phải kích hoạt verification, phát hiện trạng thái UNKNOWN/FAIL, cập nhật deployment records và xử lý evidence gap. Với identity bất biến, selector đúng, dashboard có owner và release gate không mặc định UNKNOWN là PASS, nhóm có thể phát hiện sớm tích hợp chưa được xác minh hoặc đã mất bằng chứng phù hợp trước khi triển khai.
